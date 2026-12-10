"""Request and download email-verified exports from the current SICOP portal."""

import argparse
import json
import os
import time
from pathlib import Path

from refresh_data import session


BASE = "https://prod-api.sicop.go.cr/"
REPORT_TYPES = {
    "detalle_pliego": "SV_CONT_0009",
    "ofertas": "SV_CONT_0012",
    "adjudicatarios": "SV_CONT_0013",
    "contratos": "SV_CONT_0014",
    "ordenes_pedido": "SV_CONT_0015",
}
OUTPUT = Path(__file__).parent.parent / "data" / "sicop_3014042058" / "new_portal"


def payload(fields: dict, size: int = 100) -> dict:
    return {
        "pageNumber": 0, "pageSize": size,
        "tableSorter": {"sorter": "", "order": "desc"}, "tableFilters": [],
        "formFilters": [{"field": key, "value": value} for key, value in fields.items()],
    }


def post_json(endpoint: str, body: dict) -> dict:
    response = session.post(BASE + endpoint, json=body, timeout=120)
    response.raise_for_status()
    if "json" not in response.headers.get("Content-Type", "").lower():
        raise RuntimeError("SICOP returned non-JSON instead of report metadata")
    result = response.json()
    if not isinstance(result, dict):
        raise ValueError("SICOP report metadata must be an object")
    return result


def request_export(dataset: str, year: int, email: str, all_institutions: bool = False) -> dict:
    # Match the original requested cutoff, including the whole last day in Costa Rica.
    end = f"{year + 1}-01-01T05:59:59.000Z" if year < 2026 else "2026-11-15T05:59:59.000Z"
    fields = {
        "startDt": f"{year}-01-01T06:00:00.000Z", "endDt": end,
        "downloadFormat": "csv", "typeFile": "csv", "reportType": REPORT_TYPES[dataset],
    }
    if not all_institutions:
        fields["instRegNo"] = "3014042058"
    result = post_json(
        "pcont/api/v1/public/ceOpenDataPublicController/requestDownload", payload(fields)
    )
    if result.get("status") != "V" or not isinstance(result.get("reportId"), int):
        raise ValueError("Unexpected SICOP report response; verification was not requested")
    verification = post_json("bid/api/v1/public/coConfirmCodeProc/reqCode", payload({
        "email": email, "processId": result["reportId"],
        "processType": REPORT_TYPES[dataset],
    }, 10))
    if not verification.get("confirmId"):
        raise ValueError("SICOP did not return a confirmation identifier")
    job = {
        "report_id": result["reportId"], "confirm_id": verification["confirmId"],
        "report_type": REPORT_TYPES[dataset], "dataset": dataset, "year": year,
        "filters": fields, "scope": "national" if all_institutions else "3014042058",
        "status": "awaiting_verification",
    }
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / f"{job['report_id']}_request.json").write_text(
        json.dumps(job, indent=2), encoding="utf-8"
    )
    return job


def confirm_and_download(job: dict, code: str | None) -> Path:
    base = BASE + "bid/api/v1/public/"
    report_id = job["report_id"]
    if code is not None:
        response = session.post(base + "coConfirmCodeProc/confirmCode", json=payload({
            "code": code, "processId": report_id, "processType": job["report_type"],
            "confirmId": job["confirm_id"],
        }, 10), timeout=120)
        response.raise_for_status()
        if response.text.strip():
            raise RuntimeError("Unexpected SICOP confirmation response; inspect status before retrying")
        job["status"] = "verified_pending_generation"
        (OUTPUT / f"{report_id}_request.json").write_text(
            json.dumps(job, indent=2), encoding="utf-8"
        )
    for attempt in range(60):
        response = session.post(
            base + "coReport/checkDownload", params={"reportId": report_id}, timeout=60
        )
        response.raise_for_status()
        message = response.text.strip()
        if not message:
            break
        if message != "msg_not_builded_report":
            raise RuntimeError(f"SICOP report {report_id}: {message[:150]}")
        if attempt == 59:
            raise RuntimeError(f"Report {report_id} not ready; resume without confirming again")
        time.sleep(5)
    response = session.get(base + "coReport/download", params={"reportId": report_id}, timeout=600)
    response.raise_for_status()
    content = response.content
    content_type = response.headers.get("Content-Type", "").lower()
    if not content or "html" in content_type or "json" in content_type:
        raise RuntimeError("SICOP returned no report, HTML, or an API error instead of export data")
    if not content.startswith(b"PK") and b";" not in content[:1000]:
        raise ValueError("SICOP export is neither a ZIP nor a semicolon-delimited CSV")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    target = OUTPUT / f"{report_id}_{job['dataset']}_{job['year']}.download"
    target.write_bytes(content)
    job["status"] = "downloaded"
    job["download"] = str(target)
    (OUTPUT / f"{report_id}_request.json").write_text(
        json.dumps(job, indent=2), encoding="utf-8"
    )
    return target


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    request = commands.add_parser("request")
    request.add_argument("--dataset", choices=REPORT_TYPES, required=True)
    request.add_argument("--year", type=int, choices=range(2020, 2027), required=True)
    request.add_argument("--all-institutions", action="store_true")
    download = commands.add_parser("download")
    download.add_argument("--report-id", type=int, required=True)
    download.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    if args.command == "request":
        email = os.environ.get("SICOP_EMAIL")
        if not email:
            parser.error("Set SICOP_EMAIL for the authorized verification request")
        result = request_export(args.dataset, args.year, email, args.all_institutions)
        print(json.dumps(result, indent=2))
    else:
        code = None if args.resume else os.environ.get("SICOP_CODE")
        if code is None and not args.resume:
            parser.error("Set SICOP_CODE, or use --resume after a successful confirmation")
        job = json.loads((OUTPUT / f"{args.report_id}_request.json").read_text(encoding="utf-8"))
        print(confirm_and_download(job, code))


if __name__ == "__main__":
    main()
