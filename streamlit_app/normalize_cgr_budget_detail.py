"""Normalize and validate CGR-SIPP account-level budget execution data."""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

import pandas as pd


DATA_DIR = Path(__file__).resolve().parent / "data"
RAW_DIR = DATA_DIR / "cgr_detail_raw"
AGGREGATE_PATH = DATA_DIR / "cgr_budget_execution_2020_2026.csv"
OUTPUT_CSV = DATA_DIR / "cgr_budget_execution_detail_2020_2026.csv"
OUTPUT_PARQUET = OUTPUT_CSV.with_suffix(".parquet")
EXPECTED_INSTITUTION_COUNT = 9
RECONCILIATION_TOLERANCE = Decimal("0.02")
FLOAT_COMPARISON_EPSILON = 1e-9


def parse_sipp_amount(value: str) -> Decimal:
    """Convert SIPP's Spanish-formatted millions of CRC to Decimal."""
    return Decimal(value.replace(".", "").replace(",", "."))


def account_level(flow: str, code: str) -> int:
    """Return the classifier hierarchy level represented by an account code."""
    parts = code.split(".")
    if flow == "EGRESO" and len(parts) == 3:
        if parts[1:] == ["00", "00"]:
            return 1
        if parts[2] == "00":
            return 2
        return 3

    last_nonzero = 0
    for index, part in enumerate(parts):
        if int(part or "0") != 0:
            last_nonzero = index
    return last_nonzero + 1


def load_raw_rows() -> list[dict]:
    paths = sorted(RAW_DIR.glob("cgr_budget_detail_*.json"))
    if not paths:
        raise FileNotFoundError(f"No raw CGR detail batches found in {RAW_DIR}")

    rows: list[dict] = []
    for path in paths:
        rows.extend(json.loads(path.read_text(encoding="utf-8")))
    return rows


def normalize(rows: list[dict], aggregate: pd.DataFrame) -> pd.DataFrame:
    current_fiscal_year = max(int(row["fiscal_year"]) for row in rows)
    retrieval_dates = {
        (str(row["institution_id"]), int(row["fiscal_year"])): str(
            row["retrieval_date"]
        )
        for _, row in aggregate.iterrows()
    }
    normalized = []
    for row in rows:
        budgeted = parse_sipp_amount(row["budgeted"])
        executed = parse_sipp_amount(row["executed"])
        balance = parse_sipp_amount(row["balance"])
        execution_percentage = (
            (executed / budgeted * 100).quantize(Decimal("0.01"))
            if budgeted != 0
            else None
        )
        flow = row["flow"]
        page = 5 if flow == "INGRESO" else 7

        normalized.append(
            {
                "institution_id": row["institution_id"],
                "institution_name": row["institution_name"],
                "fiscal_year": int(row["fiscal_year"]),
                "flow": flow,
                "account_code": row["account_code"],
                "account_description": row["account_description"],
                "account_level": account_level(flow, row["account_code"]),
                "budgeted_million_crc": float(budgeted),
                "executed_million_crc": float(executed),
                "balance_million_crc": float(balance),
                "budgeted_crc": int(budgeted * 1_000_000),
                "executed_crc": int(executed * 1_000_000),
                "balance_crc": int(balance * 1_000_000),
                "execution_percentage": (
                    float(execution_percentage)
                    if execution_percentage is not None
                    else None
                ),
                "period_status": (
                    "current_year_to_date"
                    if int(row["fiscal_year"]) == current_fiscal_year
                    else "completed_year"
                ),
                "data_source": "CGR-SIPP",
                "source_report": (
                    "Cuentas de ingresos"
                    if flow == "INGRESO"
                    else "Cuentas de egresos"
                ),
                "source_url": f"https://cgrweb.cgr.go.cr/apex/f?p=150220:{page}",
                "retrieval_date": retrieval_dates[
                    (str(row["institution_id"]), int(row["fiscal_year"]))
                ],
            }
        )

    return pd.DataFrame(normalized)


def validate(detail: pd.DataFrame, aggregate: pd.DataFrame) -> None:
    expected_years = set(range(2020, int(aggregate["fiscal_year"].max()) + 1))
    key = ["institution_id", "fiscal_year", "flow", "account_code"]
    if detail.duplicated(key).any():
        raise ValueError("Duplicate institution/year/flow/account records found")

    if set(detail["fiscal_year"]) != expected_years:
        raise ValueError("Detailed data does not cover every requested fiscal year")

    if detail["institution_id"].nunique() != EXPECTED_INSTITUTION_COUNT:
        raise ValueError("Detailed data does not cover all requested institutions")

    coverage = detail.groupby(["institution_id", "fiscal_year"])["flow"].nunique()
    if len(coverage) != EXPECTED_INSTITUTION_COUNT * len(expected_years):
        raise ValueError("An institution-year combination is missing")
    if not coverage.eq(2).all():
        raise ValueError("An institution-year combination is missing a flow")

    line_delta = (
        detail["budgeted_million_crc"]
        - detail["executed_million_crc"]
        - detail["balance_million_crc"]
    ).abs()
    if (
        line_delta.max()
        > float(RECONCILIATION_TOLERANCE) + FLOAT_COMPARISON_EPSILON
    ):
        raise ValueError("A detailed line does not reconcile within display precision")

    income_top = detail[
        (detail["flow"] == "INGRESO") & (detail["account_level"] == 1)
    ]
    expense_top = detail[
        (detail["flow"] == "EGRESO") & (detail["account_level"] == 1)
    ]

    for flow, top, aggregate_prefix in (
        ("INGRESO", income_top, "income"),
        ("EGRESO", expense_top, "expense"),
    ):
        totals = (
            top.groupby(["institution_id", "fiscal_year"], as_index=False)[
                ["budgeted_million_crc", "executed_million_crc"]
            ]
            .sum()
        )
        compared = aggregate.merge(
            totals,
            on=["institution_id", "fiscal_year"],
            how="left",
            validate="one_to_one",
        )
        for detail_column, aggregate_column in (
            ("budgeted_million_crc", f"{aggregate_prefix}_presupuestado_million_crc"),
            ("executed_million_crc", f"{aggregate_prefix}_ejecutado_million_crc"),
        ):
            delta = (
                compared[detail_column] - compared[aggregate_column]
            ).abs().max()
            if (
                delta
                > float(RECONCILIATION_TOLERANCE) + FLOAT_COMPARISON_EPSILON
            ):
                raise ValueError(
                    f"{flow} top-level totals differ from aggregate data by {delta}"
                )


def main() -> None:
    aggregate = pd.read_csv(AGGREGATE_PATH, dtype={"institution_id": str})
    detail = normalize(load_raw_rows(), aggregate)
    validate(detail, aggregate)
    detail.to_csv(OUTPUT_CSV, index=False, encoding="utf-8")
    detail.to_parquet(OUTPUT_PARQUET, index=False)

    flow_counts = detail.groupby("flow").size().to_dict()
    print(
        f"Wrote {len(detail)} rows for "
        f"{detail['institution_id'].nunique()} institutions and "
        f"{detail['fiscal_year'].nunique()} fiscal years"
    )
    print(f"Flow counts: {flow_counts}")
    print(f"CSV: {OUTPUT_CSV}")
    print(f"Parquet: {OUTPUT_PARQUET}")


if __name__ == "__main__":
    main()
