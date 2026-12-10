"""Download awarded suppliers from SICOP final-award pages."""

import argparse
import html
import logging
import re
import time
from pathlib import Path

import pandas as pd
import requests

try:
    import data_manifest
except ModuleNotFoundError:  # imported as part of the streamlit_app package
    from streamlit_app import data_manifest


FINAL_AWARD_URL = "https://www.sicop.go.cr/moduloOferta/search/EP_SEJ_COQ623.jsp"
DATA_DIR = Path(__file__).parent / "data"
INSTITUTIONS = {
    "3014042048": "Municipalidad de Desamparados",
    "3014042056": "Municipalidad de Pérez Zeledón",
    "3014042090": "Municipalidad de Belén",
    "3014042092": "Municipalidad de Heredia",
    "3014042051": "Municipalidad de Goicoechea",
    "3014042052": "Municipalidad de León Cortés",
    "3014042053": "Municipalidad de Montes de Oca",
    "3014042055": "Municipalidad de Moravia",
    "3014042058": "Municipalidad de San José",
}
RETRYABLE_STATUSES = {403, 429, 500, 502, 503, 504}

logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(levelname)-8s  %(message)s")
log = logging.getLogger(__name__)


def row_texts(page: str) -> list[str]:
    rows = re.findall(r"<tr\b.*?</tr>", page, flags=re.IGNORECASE | re.DOTALL)
    return [
        " ".join(
            html.unescape(re.sub(r"<[^>]+>", " ", row)).replace("&nbsp;", " ").split()
        )
        for row in rows
    ]


def parse_sicop_amount(value: str) -> float:
    return float(value.replace(".", "").replace(",", ".").strip())


def is_valid_cartel_no(value: object) -> bool:
    return bool(re.fullmatch(r"\d{11}", str(value).strip()))


def parse_awarded_suppliers(
    page: str, procedure_total_crc: float | None = None
) -> list[dict[str, str | float | bool | None]]:
    supplier_blocks = []
    current = None
    reported_totals = {}

    def finish_current() -> None:
        nonlocal current
        if not current or not current.get("cédula proveedor"):
            current = None
            return
        amounts = current.pop("amounts")
        if current.pop("annulled", False):
            current = None
            return
        if amounts:
            for currency, amount in amounts:
                supplier_blocks.append({**current, "moneda": currency, "monto adjudicado": amount})
        else:
            supplier_blocks.append({**current, "moneda": None, "monto adjudicado": None})
        current = None

    for text in row_texts(page):
        if text.startswith("Adjudicatario "):
            finish_current()
            current = {
                "nombre proveedor": text.removeprefix("Adjudicatario ").strip(),
                "amounts": [],
            }
        elif text.startswith("[Partida") and "Anulada absoluta" in text and current:
            current["annulled"] = True
        elif text.startswith("Identificación del adjudicatario ") and current:
            current["cédula proveedor"] = text.removeprefix(
                "Identificación del adjudicatario "
            ).strip()
        elif text.startswith("SUB TOTAL ") and current:
            match = re.fullmatch(r"SUB TOTAL ([A-Z]{3}) \1 (.+)", text)
            if match:
                current["amounts"].append((match.group(1), parse_sicop_amount(match.group(2))))
        elif text.startswith("MONTO TOTAL "):
            match = re.fullmatch(r"MONTO TOTAL ([A-Z]{3}) \1 (.+)", text)
            if match:
                reported_totals[match.group(1)] = parse_sicop_amount(match.group(2))
    finish_current()

    exchange_rates = {"CRC": 1.0}
    foreign_totals = {
        currency: amount
        for currency, amount in reported_totals.items()
        if currency != "CRC" and amount > 0
    }
    if procedure_total_crc is not None and len(foreign_totals) == 1:
        currency, foreign_total = next(iter(foreign_totals.items()))
        crc_remainder = float(procedure_total_crc) - reported_totals.get("CRC", 0.0)
        if crc_remainder > 0:
            inferred_rate = crc_remainder / foreign_total
            if currency == "USD" and 100 <= inferred_rate <= 1000:
                exchange_rates[currency] = inferred_rate

    aggregated = {}
    for row in supplier_blocks:
        key = (row["cédula proveedor"], row["nombre proveedor"], row["moneda"])
        if key not in aggregated:
            aggregated[key] = row
        elif row["monto adjudicado"] is not None:
            previous = aggregated[key]["monto adjudicado"] or 0.0
            aggregated[key]["monto adjudicado"] = previous + row["monto adjudicado"]

    suppliers = []
    for row in aggregated.values():
        amount = row["monto adjudicado"]
        rate = exchange_rates.get(row["moneda"])
        suppliers.append({
            **row,
            "monto adjudicado crc": amount * rate if amount is not None and rate else None,
            "monto consultado": True,
        })
    return suppliers


def fetch_awarded_suppliers(
    session: requests.Session, cartel_no: str, procedure_total_crc: float | None = None
) -> list[dict[str, str | float | bool | None]]:
    params = {
        "cartelNo": cartel_no,
        "cartelSeq": "00",
        "ByCartel": "Y",
        "isPopUp": "Y",
        "isViewExamResult": "Y",
    }
    for attempt in range(1, 6):
        response = session.get(FINAL_AWARD_URL, params=params, timeout=180)
        if response.status_code not in RETRYABLE_STATUSES:
            response.raise_for_status()
            return parse_awarded_suppliers(response.text, procedure_total_crc)
        if attempt == 5:
            response.raise_for_status()
        delay = min(5 * (2 ** (attempt - 1)), 60)
        log.warning("HTTP %d for cartel %s; retrying in %ds", response.status_code, cartel_no, delay)
        time.sleep(delay)
    return []


def download_institution(
    cedula: str,
    delay: float = 0.25,
    refresh_amounts: bool = False,
    max_procedures: int | None = None,
    since: str | None = None,
) -> Path:
    adjudications_path = DATA_DIR / f"{cedula}_adjudicaciones.parquet"
    output_path = DATA_DIR / f"{cedula}_adjudicatarios.parquet"
    adjudications = pd.read_parquet(adjudications_path)
    if since:
        cutoff = pd.to_datetime(since, format="%Y-%m-%d", errors="raise")
        awarded_at = pd.to_datetime(
            adjudications["fecha adj firme"], errors="coerce", format="mixed"
        )
        adjudications = adjudications[awarded_at >= cutoff]
    procedures = (
        adjudications[["número de procedimiento", "no sicop", "monto adjudicado api"]]
        .dropna(subset=["número de procedimiento", "no sicop"])
        .drop_duplicates()
    )
    valid_cartel = procedures["no sicop"].map(is_valid_cartel_no)
    if invalid_count := int((~valid_cartel).sum()):
        log.warning("%s: skipping %d records with invalid SICOP cartel identifiers", cedula, invalid_count)
    procedures = procedures[valid_cartel]

    if output_path.exists():
        existing = pd.read_parquet(output_path)
    else:
        existing = pd.DataFrame(columns=[
            "número de procedimiento", "no sicop", "cédula proveedor", "nombre proveedor",
            "monto adjudicado", "moneda", "monto adjudicado crc", "monto consultado",
        ])
    if "monto consultado" not in existing.columns:
        existing["monto consultado"] = False
    if refresh_amounts:
        completed_mask = existing["monto consultado"].fillna(False)
    else:
        completed_mask = (
            existing["cédula proveedor"].notna()
            | existing["monto consultado"].fillna(False)
        )
    completed = set(existing.loc[completed_mask, "número de procedimiento"].dropna())

    session = requests.Session()
    session.headers.update({
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 Chrome/140.0.0.0 Safari/537.36"
        ),
        "Referer": "https://www.sicop.go.cr/",
    })

    rows = []
    processed = set()
    pending = procedures[~procedures["número de procedimiento"].isin(completed)]
    if max_procedures is not None:
        pending = pending.head(max_procedures)
    for index, procedure in enumerate(pending.itertuples(index=False), start=1):
        procedure_number, cartel_no, procedure_total_crc = procedure
        try:
            suppliers = fetch_awarded_suppliers(
                session, str(cartel_no), float(procedure_total_crc)
            )
        except requests.RequestException as ex:
            log.error(
                "%s: could not retrieve suppliers for %s (%s): %s",
                cedula,
                procedure_number,
                cartel_no,
                ex,
            )
            continue
        if suppliers:
            rows.extend({
                "número de procedimiento": procedure_number,
                "no sicop": str(cartel_no),
                **supplier,
            } for supplier in suppliers)
        else:
            rows.append({
                "número de procedimiento": procedure_number,
                "no sicop": str(cartel_no),
                "cédula proveedor": pd.NA,
                "nombre proveedor": pd.NA,
                "monto adjudicado": pd.NA,
                "moneda": pd.NA,
                "monto adjudicado crc": pd.NA,
                "monto consultado": True,
            })
        processed.add(procedure_number)
        if index % 25 == 0 or index == len(pending):
            retained = existing[~existing["número de procedimiento"].isin(processed)]
            combined = pd.concat([retained, pd.DataFrame(rows)], ignore_index=True).drop_duplicates()
            combined.to_parquet(output_path, index=False)
            data_manifest.stamp(output_path)
            log.info(
                "%s: %d/%d procedures checked, %d supplier links saved",
                cedula, index, len(pending), len(combined),
            )
        if index < len(pending):
            time.sleep(delay)
    return output_path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cedula", choices=INSTITUTIONS, action="append")
    parser.add_argument("--delay", type=float, default=0.25)
    parser.add_argument(
        "--refresh-amounts",
        action="store_true",
        help="Backfill supplier subtotals from SICOP final-award acts",
    )
    parser.add_argument(
        "--max-procedures",
        type=int,
        help="Limit each institution to a resumable batch",
    )
    parser.add_argument(
        "--since",
        help="Only process awards on or after this date (YYYY-MM-DD)",
    )
    args = parser.parse_args()
    cedulas = args.cedula or list(INSTITUTIONS)
    for cedula in cedulas:
        log.info("Downloading awarded suppliers for %s (%s)", INSTITUTIONS[cedula], cedula)
        download_institution(
            cedula,
            args.delay,
            refresh_amounts=args.refresh_amounts,
            max_procedures=args.max_procedures,
            since=args.since,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())