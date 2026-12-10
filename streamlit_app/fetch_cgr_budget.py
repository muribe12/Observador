"""Refresh CGR-SIPP budget totals and account detail through its public UI."""

from __future__ import annotations

import argparse
import json
import logging
from datetime import date
from decimal import Decimal
from pathlib import Path

import pandas as pd
from playwright.sync_api import Page, TimeoutError as PlaywrightTimeoutError, sync_playwright


BASE_URL = "https://cgrweb.cgr.go.cr/apex/f?p=150220:2::::::"
DATA_DIR = Path(__file__).resolve().parent / "data"
RAW_DIR = DATA_DIR / "cgr_detail_raw"
AGGREGATE_CSV = DATA_DIR / "cgr_budget_execution_2020_2026.csv"
AGGREGATE_PARQUET = AGGREGATE_CSV.with_suffix(".parquet")
SOURCE_URL = "https://cgrweb.cgr.go.cr/apex/f?p=150220:2::::::"
NAVIGATION_TIMEOUT_MS = 60_000

INSTITUTIONS = {
    "3014042048": "Municipalidad de Desamparados",
    "3014042051": "Municipalidad de Goicoechea",
    "3014042052": "Municipalidad de León Cortés",
    "3014042053": "Municipalidad de Montes de Oca",
    "3014042055": "Municipalidad de Moravia",
    "3014042056": "Municipalidad de Pérez Zeledón",
    "3014042058": "Municipalidad de San José",
    "3014042090": "Municipalidad de Belén",
    "3014042092": "Municipalidad de Heredia",
}

log = logging.getLogger(__name__)


def parse_sipp_amount(value: str) -> Decimal:
    """Convert SIPP's Spanish-formatted millions of CRC to Decimal."""
    normalized = value.strip().replace("\xa0", "").replace(".", "").replace(",", ".")
    return Decimal(normalized)


def _largest_table_rows(page: Page) -> list[list[str]]:
    tables = page.locator("table")
    candidates: list[list[list[str]]] = []
    for index in range(tables.count()):
        rows = tables.nth(index).locator("tr").evaluate_all(
            """
            rows => rows.map(row =>
                Array.from(row.querySelectorAll("td")).map(cell => cell.innerText.trim())
            ).filter(cells => cells.length)
            """
        )
        candidates.append(rows)
    return max(candidates, key=len, default=[])


def _summary_values(page: Page, expected_count: int) -> list[str]:
    page.wait_for_function(
        """
        expected => Array.from(document.querySelectorAll("tr")).some(
            row => row.querySelectorAll("td").length >= expected
        )
        """,
        arg=expected_count,
    )
    rows = page.locator("tr").evaluate_all(
        """
        rows => rows.map(row =>
            Array.from(row.querySelectorAll("td")).map(cell => cell.innerText.trim())
        ).filter(cells => cells.length)
        """
    )
    for row in rows:
        values = row[:expected_count]
        if len(values) < expected_count:
            continue
        try:
            for value in values:
                parse_sipp_amount(value)
        except (ValueError, ArithmeticError):
            continue
        return values
    raise ValueError(f"No summary row found on {page.url}")


def _absolute_href(page: Page, selector: str) -> str:
    locator = page.locator(selector)
    if locator.count() != 1:
        raise ValueError(
            f"Expected one link matching {selector!r} on {page.url}; "
            f"found {locator.count()}"
        )
    return locator.evaluate("(element) => element.href")


def _wait_for_report(page: Page) -> None:
    page.wait_for_load_state("domcontentloaded")
    page.locator("body").wait_for(state="visible")
    if "Violación de la protección del estado de la sesión" in page.locator("body").inner_text():
        raise RuntimeError(f"CGR-SIPP rejected the public session state for {page.url}")


def _show_all_rows(page: Page) -> None:
    row_select = page.locator('select[id$="_row_select"]')
    if row_select.count() != 1:
        raise ValueError(f"Could not identify the report row selector on {page.url}")
    row_select.select_option(label="Todo")
    page.wait_for_timeout(1_000)


def _extract_detail(
    page: Page,
    detail_url: str,
    institution_id: str,
    institution_name: str,
    fiscal_year: int,
    flow: str,
) -> list[dict]:
    page.goto(detail_url, wait_until="domcontentloaded")
    _wait_for_report(page)
    _show_all_rows(page)
    rows = _largest_table_rows(page)
    detail = []
    for row in rows:
        if len(row) < 5:
            continue
        detail.append(
            {
                "institution_id": institution_id,
                "institution_name": institution_name,
                "fiscal_year": fiscal_year,
                "flow": flow,
                "account_code": row[0],
                "account_description": row[1],
                "budgeted": row[2],
                "executed": row[3],
                "balance": row[4],
            }
        )
    if not detail:
        raise ValueError(
            f"No {flow.lower()} account rows found for {institution_name} {fiscal_year}"
        )
    return detail


def _extract_institution(
    page: Page,
    institution_url: str,
    institution_id: str,
    institution_name: str,
    fiscal_year: int,
    retrieval_date: str,
) -> tuple[dict, list[dict]]:
    page.goto(institution_url, wait_until="domcontentloaded")
    _wait_for_report(page)
    executed_income, executed_expense, surplus_deficit = _summary_values(page, 3)
    income_url = _absolute_href(page, 'a[href*="150220:4"]')
    expense_url = _absolute_href(page, 'a[href*="150220:6"]')

    page.goto(income_url, wait_until="domcontentloaded")
    _wait_for_report(page)
    income_budget, income_executed, income_difference = _summary_values(page, 3)
    income_detail_url = _absolute_href(page, 'a[href*="150220:5"]')
    income_rows = _extract_detail(
        page,
        income_detail_url,
        institution_id,
        institution_name,
        fiscal_year,
        "INGRESO",
    )

    page.goto(expense_url, wait_until="domcontentloaded")
    _wait_for_report(page)
    expense_budget, expense_executed, expense_available = _summary_values(page, 3)
    expense_detail_url = _absolute_href(page, 'a[href*="150220:7"]')
    expense_rows = _extract_detail(
        page,
        expense_detail_url,
        institution_id,
        institution_name,
        fiscal_year,
        "EGRESO",
    )

    if parse_sipp_amount(income_executed) != parse_sipp_amount(executed_income):
        raise ValueError(f"Income summaries do not reconcile for {institution_name}")
    if parse_sipp_amount(expense_executed) != parse_sipp_amount(executed_expense):
        raise ValueError(f"Expense summaries do not reconcile for {institution_name}")

    aggregate = {
        "institution_id": institution_id,
        "institution_name": institution_name,
        "fiscal_year": fiscal_year,
        "income_presupuestado_million_crc": float(parse_sipp_amount(income_budget)),
        "income_ejecutado_million_crc": float(parse_sipp_amount(income_executed)),
        "income_difference_million_crc": float(parse_sipp_amount(income_difference)),
        "expense_presupuestado_million_crc": float(parse_sipp_amount(expense_budget)),
        "expense_ejecutado_million_crc": float(parse_sipp_amount(expense_executed)),
        "expense_available_million_crc": float(parse_sipp_amount(expense_available)),
        "surplus_deficit_million_crc": float(parse_sipp_amount(surplus_deficit)),
        "period_status": (
            "current_year_to_date"
            if fiscal_year == date.today().year
            else "completed_year"
        ),
        "data_source": "CGR-SIPP",
        "source_url": SOURCE_URL,
        "retrieval_date": retrieval_date,
    }
    return aggregate, income_rows + expense_rows


def _institution_links(page: Page, fiscal_year: int) -> dict[str, str]:
    page.goto(BASE_URL, wait_until="domcontentloaded")
    _wait_for_report(page)
    page.locator("#P2_ANO").wait_for(state="visible")
    page.locator("#P2_ANO").select_option(str(fiscal_year))
    page.locator("#P2_SUB_TIPO").select_option(label="GOBIERNOS LOCALES")
    page.wait_for_timeout(1_500)
    _show_all_rows(page)

    links = {}
    for institution_id in INSTITUTIONS:
        selector = f'a[href*="P3_INST:{fiscal_year},{institution_id}"]'
        links[institution_id] = _absolute_href(page, selector)
    return links


def _write_aggregate(rows: list[dict], selected_ids: set[str], fiscal_year: int) -> None:
    existing = pd.read_csv(AGGREGATE_CSV, dtype={"institution_id": str})
    keep = ~(
        existing["institution_id"].isin(selected_ids)
        & existing["fiscal_year"].eq(fiscal_year)
    )
    combined = pd.concat([existing[keep], pd.DataFrame(rows)], ignore_index=True)
    combined = combined.sort_values(["fiscal_year", "institution_id"]).reset_index(drop=True)
    combined.to_csv(AGGREGATE_CSV, index=False, encoding="utf-8")

    parquet = combined.copy()
    million_columns = [
        column
        for column in combined.columns
        if column.endswith("_million_crc")
    ]
    for column in million_columns:
        parquet[column.replace("_million_crc", "_crc")] = (
            parquet[column] * 1_000_000
        ).round().astype("int64")
    parquet["income_execution_percentage"] = (
        parquet["income_ejecutado_million_crc"]
        / parquet["income_presupuestado_million_crc"]
        * 100
    )
    parquet["expense_execution_percentage"] = (
        parquet["expense_ejecutado_million_crc"]
        / parquet["expense_presupuestado_million_crc"]
        * 100
    )
    parquet.to_parquet(AGGREGATE_PARQUET, index=False)


def _write_raw_detail(rows: list[dict], selected_ids: set[str], fiscal_year: int) -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    path = RAW_DIR / f"cgr_budget_detail_{fiscal_year}.json"
    existing = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    retained = [
        row
        for row in existing
        if str(row["institution_id"]) not in selected_ids
    ]
    combined = retained + rows
    path.write_text(
        json.dumps(combined, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--year", type=int, default=date.today().year)
    parser.add_argument("--cedula", choices=sorted(INSTITUTIONS), action="append")
    parser.add_argument("--headed", action="store_true")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    selected_ids = set(args.cedula or INSTITUTIONS)
    retrieval_date = date.today().isoformat()
    aggregate_rows: list[dict] = []
    detail_rows: list[dict] = []

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=not args.headed)
        context = browser.new_context(
            locale="es-CR",
            user_agent=(
                "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                "Chrome/128 Safari/537.36"
            ),
        )
        parent_page = context.new_page()
        parent_page.set_default_timeout(NAVIGATION_TIMEOUT_MS)
        links = _institution_links(parent_page, args.year)

        for institution_id in sorted(selected_ids):
            institution_name = INSTITUTIONS[institution_id]
            log.info("Refreshing %s for %s", institution_name, args.year)
            page = context.new_page()
            page.set_default_timeout(NAVIGATION_TIMEOUT_MS)
            try:
                aggregate, detail = _extract_institution(
                    page,
                    links[institution_id],
                    institution_id,
                    institution_name,
                    args.year,
                    retrieval_date,
                )
            except PlaywrightTimeoutError as exc:
                raise RuntimeError(
                    f"Timed out while refreshing {institution_name}"
                ) from exc
            finally:
                page.close()
            aggregate_rows.append(aggregate)
            detail_rows.extend(detail)
            log.info("Extracted %s account rows", len(detail))
        browser.close()

    if {row["institution_id"] for row in aggregate_rows} != selected_ids:
        raise ValueError("The aggregate refresh did not cover every selected institution")
    detail_coverage = {
        (row["institution_id"], row["flow"])
        for row in detail_rows
    }
    expected_coverage = {
        (institution_id, flow)
        for institution_id in selected_ids
        for flow in ("INGRESO", "EGRESO")
    }
    if detail_coverage != expected_coverage:
        raise ValueError("The detail refresh did not cover both flows for every institution")

    _write_aggregate(aggregate_rows, selected_ids, args.year)
    _write_raw_detail(detail_rows, selected_ids, args.year)
    log.info(
        "Refreshed %s institutions and %s account rows",
        len(aggregate_rows),
        len(detail_rows),
    )


if __name__ == "__main__":
    main()
