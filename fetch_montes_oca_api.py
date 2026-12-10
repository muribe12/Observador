"""Download firm adjudications for Municipalidad de Montes de Oca from SICOP."""

import argparse
import csv
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import requests


API_URL = (
    "https://prod-api.sicop.go.cr/bid/api/v1/public/"
    "epAdjuFirmAwarded/listPage"
)
INSTITUTION_ID = "3014042053"
DEFAULT_OUTPUT = (
    Path(__file__).parent
    / "data"
    / f"sicop_{INSTITUTION_ID}"
    / "adjudicaciones_api.csv"
)
PAGE_SIZE = 50


def one_year_ago(value: date) -> date:
    """Return the same calendar day one year earlier, handling leap day."""
    try:
        return value.replace(year=value.year - 1)
    except ValueError:
        return value.replace(year=value.year - 1, day=28)


def api_datetime(value: date) -> str:
    """Serialize a Costa Rica midnight as the UTC instant used by SICOP."""
    return f"{value.isoformat()}T06:00:00.000Z"


def page_request(page_number: int, start_date: date, end_date: date) -> dict[str, Any]:
    return {
        "pageNumber": page_number,
        "pageSize": PAGE_SIZE,
        "tableSorter": {"sorter": "", "order": "desc"},
        "tableFilters": [],
        "formFilters": [
            {"field": "instRegNo", "value": INSTITUTION_ID},
            {"field": "bgnYmd", "value": api_datetime(start_date)},
            {"field": "endYmd", "value": api_datetime(end_date)},
        ],
    }


def fetch_adjudications(start_date: date, end_date: date) -> tuple[list[dict[str, Any]], int]:
    session = requests.Session()
    session.headers.update(
        {
            "Accept": "application/json",
            "Origin": "https://www.sicop.go.cr",
            "Referer": "https://www.sicop.go.cr/",
            "User-Agent": "SICOP-ETL/3.0 (Municipalidad de Montes de Oca)",
        }
    )

    rows: list[dict[str, Any]] = []
    page_number = 0
    total_elements = 0

    while True:
        response = session.post(
            API_URL,
            json=page_request(page_number, start_date, end_date),
            timeout=120,
        )
        response.raise_for_status()
        payload = response.json(parse_float=Decimal)

        page_rows = payload.get("content", [])
        if not isinstance(page_rows, list):
            raise ValueError("SICOP response does not contain a content list")

        rows.extend(page_rows)
        total_elements = int(payload.get("totalElements", len(rows)))
        print(
            f"Page {page_number + 1}/{payload.get('totalPages', 1)}: "
            f"{len(page_rows)} rows ({len(rows)}/{total_elements})"
        )

        if payload.get("last", True):
            break
        page_number += 1

    return rows, total_elements


def write_csv(rows: list[dict[str, Any]], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        output_path.write_text("", encoding="utf-8")
        return

    fieldnames = list(rows[0])
    for row in rows[1:]:
        fieldnames.extend(key for key in row if key not in fieldnames)

    with output_path.open("w", encoding="utf-8-sig", newline="") as output_file:
        writer = csv.DictWriter(output_file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def parse_args() -> argparse.Namespace:
    today = date.today()
    parser = argparse.ArgumentParser(
        description="Download SICOP firm adjudications for Montes de Oca."
    )
    parser.add_argument(
        "--start-date",
        type=date.fromisoformat,
        default=one_year_ago(today),
        metavar="YYYY-MM-DD",
    )
    parser.add_argument(
        "--end-date",
        type=date.fromisoformat,
        default=today,
        metavar="YYYY-MM-DD",
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.start_date > args.end_date:
        raise SystemExit("--start-date must be on or before --end-date")
    if one_year_ago(args.end_date) > args.start_date:
        raise SystemExit("SICOP accepts a maximum date range of one year")

    rows, total_elements = fetch_adjudications(args.start_date, args.end_date)
    if len(rows) != total_elements:
        raise RuntimeError(
            f"Incomplete download: received {len(rows)} of {total_elements} rows"
        )

    write_csv(rows, args.output)
    print(f"Saved {len(rows)} rows to {args.output}")


if __name__ == "__main__":
    main()