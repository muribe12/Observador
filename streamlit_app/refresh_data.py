"""
Standalone SICOP data refresh — downloads recent data and merges into parquet files.
No database required. Designed for CI (GitHub Actions) or local execution.

Usage:
    python refresh_data.py              # incremental (last 90 days)
    python refresh_data.py --full       # full reload (last 5 years)
    python refresh_data.py --san-jose-history --start-date 01/01/2020
"""

import sys
import os
import time
import calendar
import zipfile
import io
import logging
import argparse
import json
import shutil
from datetime import datetime, timedelta
from pathlib import Path
from io import StringIO

import pandas as pd
import requests

import data_manifest
from procurement_status import parse_sicop_dates, valid_procedure_numbers

# ── Config ────────────────────────────────────────────────────────────────────
SICOP_BASE = "https://www.sicop.go.cr/moduloPcont/servlet/cont/rp"
ADJUDICATIONS_API = (
    "https://prod-api.sicop.go.cr/bid/api/v1/public/"
    "epAdjuFirmAwarded/listPage"
)
CONTEST_STATUS_API = (
    "https://prod-api.sicop.go.cr/bid/api/v1/public/"
    "electronicContestStatus/listPageElectronicContestPerStatus"
)
DATA_DIR = Path(__file__).parent / "data"

REQUEST_TIMEOUT = 600
MAX_RETRIES = 3
RETRY_DELAY = 20
REQUEST_DELAY = 5
API_PAGE_DELAY = 0.5
API_MAX_RETRIES = 6

INSTITUTIONS = {
    "2100042002": "Ministerio de Educacion Publica",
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

API_INSTITUTIONS = {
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

ENDPOINTS = {
    "contratos":      (f"{SICOP_BASE}/CE_DA_C_CONTROLLER_CSV.java",  "instCdC"),
    "ofertas":        (f"{SICOP_BASE}/CE_DA_O_CONTROLLER_CSV.java",  "instCdO"),
    "adjudicaciones": (f"{SICOP_BASE}/CE_DA_AF_CONTROLLER_CSV.java", "instCdAF"),
    "ordenes_pedido": (f"{SICOP_BASE}/CE_DA_OP_CONTROLLER_CSV.java", "instCdOP"),
    "aclaraciones":   (f"{SICOP_BASE}/CE_DA_A_CONTROLLER_CSV.java",  "instCdA"),
    "recursos":       (f"{SICOP_BASE}/CE_DA_R_CONTROLLER_CSV.java",  "instCdR"),
}

DATE_PARAMS = {
    "contratos":      ("bgnYmdC",  "endYmdC"),
    "ofertas":        ("bgnYmdO",  "endYmdO"),
    "adjudicaciones": ("bgnYmdAF", "endYmdAF"),
    "ordenes_pedido": ("bgnYmdOP", "endYmdOP"),
    "aclaraciones":   ("bgnYmdA",  "endYmdA"),
    "recursos":       ("bgnYmdR",  "endYmdR"),
}

DEDUP_KEYS = {
    "contratos":      ["nro contrato", "cédula proveedor"],
    "ofertas":        ["identificador"],
    "adjudicaciones": ["no sicop", "número de procedimiento"],
    "ordenes_pedido": ["no orden pedido", "linea orden pedido"],
    "aclaraciones":   ["número cartel", "título"],
    "recursos":       ["número procedimiento"],
    "detalle_pliego": ["número sicop", "número procedimiento"],
    "proveedores":    ["cédula proveedor"],
    "estados_concurso": ["número procedimiento"],
}

PROCEDURE_KEY_BY_TABLE = {
    "adjudicaciones": "número de procedimiento",
    "detalle_pliego": "número procedimiento",
    "contratos": "nro procedimiento",
    "ordenes_pedido": "número procedimiento",
    "ofertas": "número de procedimiento",
    "estados_concurso": "número procedimiento",
}

# Tables to download and export
DATASETS = [
    "adjudicaciones", "contratos", "ordenes_pedido",
    "ofertas", "aclaraciones", "recursos",
]

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    handlers=[logging.StreamHandler()],
)
log = logging.getLogger(__name__)

session = requests.Session()
session.headers.update({
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 Chrome/140.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Origin": "https://www.sicop.go.cr",
    "Referer": "https://www.sicop.go.cr/",
})


# ── Helpers ───────────────────────────────────────────────────────────────────

def quarterly_chunks(start_str: str, end_str: str):
    """Split a date range into ≤3-month chunks (SICOP limit)."""
    start = datetime.strptime(start_str, "%d/%m/%Y")
    end = datetime.strptime(end_str, "%d/%m/%Y")
    chunks = []
    cur = start
    while cur < end:
        month = cur.month + 2
        year = cur.year + (month - 1) // 12
        month = ((month - 1) % 12) + 1
        day = calendar.monthrange(year, month)[1]
        quarter_end = min(datetime(year, month, day), end)
        chunks.append((cur.strftime("%d%m%Y"), quarter_end.strftime("%d%m%Y")))
        cur = quarter_end + timedelta(days=1)
    return chunks


def _two_step_download(url: str, params: dict, name: str):
    """SICOP two-step download: POST to create CSV, then GET to download ZIP."""
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            resp = session.post(url, data=params, timeout=REQUEST_TIMEOUT)
            resp.raise_for_status()
            fname = resp.text.strip()
            if not fname or not fname.endswith(".zip"):
                log.warning("  [%s] Bad response: %s", name, fname[:100])
                return None

            resp2 = session.get(
                url,
                params={"cmd": "download", "fileZipName": fname},
                timeout=REQUEST_TIMEOUT,
            )
            resp2.raise_for_status()
            if len(resp2.content) < 100:
                log.warning("  [%s] Empty download", name)
                return None

            zf = zipfile.ZipFile(io.BytesIO(resp2.content))
            for zname in zf.namelist():
                with zf.open(zname) as f:
                    content = f.read().decode("utf-8", errors="replace")
                    lines = content.split("\n")
                    if len(lines) < 3:
                        return None
                    csv_text = "\n".join(lines[1:])
                    return pd.read_csv(
                        StringIO(csv_text), sep=";", quotechar='"',
                        on_bad_lines="skip", dtype=str,
                    )
        except Exception as ex:
            log.warning("  [%s] Attempt %d failed: %s", name, attempt, ex)
            if attempt < MAX_RETRIES:
                time.sleep(RETRY_DELAY)
    return None


def download_dataset(dataset: str, cedula: str, start_date: str, end_date: str):
    """Download a standard SICOP dataset for a given institution and date range."""
    url, inst_param = ENDPOINTS[dataset]
    date_s, date_e = DATE_PARAMS[dataset]
    chunks = quarterly_chunks(start_date, end_date)
    frames = []
    for i, (s, e) in enumerate(chunks):
        params = {"cmd": "create", date_s: s, date_e: e, inst_param: cedula}
        df = _two_step_download(url, params, dataset)
        if df is not None and not df.empty:
            frames.append(df)
        if i < len(chunks) - 1:
            time.sleep(REQUEST_DELAY)
    if frames:
        return pd.concat(frames, ignore_index=True).drop_duplicates()
    return None


def download_api_adjudicaciones(cedula: str, start_date: str, end_date: str):
    """Download firm awards from the current SICOP API at procedure grain."""
    if cedula not in API_INSTITUTIONS:
        raise ValueError(f"Institution {cedula} is not configured for the SICOP API")

    start = datetime.strptime(start_date, "%d/%m/%Y")
    end = datetime.strptime(end_date, "%d/%m/%Y")
    earliest = end - timedelta(days=365)
    if start < earliest:
        start = earliest

    form_filters = [
        {"field": "instRegNo", "value": cedula},
        {"field": "bgnYmd", "value": f"{start:%Y-%m-%d}T06:00:00.000Z"},
        {"field": "endYmd", "value": f"{end:%Y-%m-%d}T06:00:00.000Z"},
    ]
    rows = []
    page_number = 0
    total_elements = None

    while True:
        payload = {
            "pageNumber": page_number,
            "pageSize": 50,
            "tableSorter": {"sorter": "", "order": "desc"},
            "tableFilters": [],
            "formFilters": form_filters,
        }
        for attempt in range(1, API_MAX_RETRIES + 1):
            response = session.post(ADJUDICATIONS_API, json=payload, timeout=120)
            if response.status_code not in {403, 429, 500, 502, 503, 504}:
                response.raise_for_status()
                break
            if attempt == API_MAX_RETRIES:
                response.raise_for_status()
            retry_after = response.headers.get("Retry-After")
            delay = int(retry_after) if retry_after and retry_after.isdigit() else min(
                5 * (2 ** (attempt - 1)), 60
            )
            log.warning(
                "  [adjudicaciones API] HTTP %d on page %d; retrying in %ds",
                response.status_code,
                page_number + 1,
                delay,
            )
            time.sleep(delay)
        page = response.json()
        page_rows = page.get("content")
        if not isinstance(page_rows, list):
            raise ValueError("SICOP API response does not contain a content list")
        if not isinstance(page.get("totalElements"), int):
            raise ValueError("SICOP API response has no totalElements count")
        total_elements = page["totalElements"]
        if page.get("number") != page_number or not isinstance(page.get("last"), bool):
            raise ValueError("SICOP API returned invalid pagination metadata")
        if not page_rows and not page["last"]:
            raise ValueError("SICOP API returned an empty intermediate page")
        rows.extend(page_rows)
        log.info(
            "  [adjudicaciones API] Page %d/%d: %d rows",
            page_number + 1,
            page.get("totalPages", 1),
            len(page_rows),
        )
        if page.get("last", True):
            break
        page_number += 1
        time.sleep(API_PAGE_DELAY)

    if len(rows) != total_elements:
        raise ValueError(
            f"Incomplete SICOP awards download: {len(rows)} of {total_elements} rows"
        )
    if not rows:
        return None

    api_df = pd.DataFrame(rows)
    api_df["crcAmt"] = pd.to_numeric(api_df["crcAmt"], errors="coerce").fillna(0)
    api_df["adjuFinalDt"] = pd.to_datetime(
        api_df["adjuFinalDt"], format="%d/%m/%Y %H:%M", errors="coerce"
    )
    normalized = (
        api_df.groupby("instCartelNo", as_index=False)
        .agg(
            {
                "cartelNo": "first",
                "adjuFinalDt": "max",
                "cartelNm": "first",
                "proceType": "first",
                "crcAmt": "sum",
            }
        )
        .rename(
            columns={
                "instCartelNo": "número de procedimiento",
                "cartelNo": "no sicop",
                "adjuFinalDt": "fecha adj firme",
                "cartelNm": "descripción api",
                "proceType": "tipo procedimiento api",
                "crcAmt": "monto adjudicado api",
            }
        )
    )
    normalized["fecha adj firme"] = normalized["fecha adj firme"].dt.strftime(
        "%Y-%m-%d %H:%M:%S"
    )
    normalized["fecha comunicación"] = pd.NA
    normalized["no acto"] = pd.NA
    normalized["permite recursos"] = pd.NA
    normalized["fecha maxima recursos"] = pd.NA
    normalized["desierto"] = "N"
    return normalized


def normalize_contest_status_rows(rows: list[dict]) -> pd.DataFrame:
    """Normalize SICOP contest-status API rows for dashboard consumption."""
    if not rows:
        return pd.DataFrame()

    frame = pd.DataFrame(rows)
    required = {
        "instCartelNo": pd.NA,
        "cartelNo": pd.NA,
        "cartelStat": pd.NA,
        "cartelNm": pd.NA,
        "cartelInstCd": pd.NA,
        "regDt": pd.NA,
        "openbidDt": pd.NA,
    }
    for column, default in required.items():
        if column not in frame.columns:
            frame[column] = default

    normalized = (
        frame[
            [
                "instCartelNo",
                "cartelNo",
                "cartelStat",
                "cartelNm",
                "cartelInstCd",
                "regDt",
                "openbidDt",
            ]
        ]
        .rename(
            columns={
                "instCartelNo": "número procedimiento",
                "cartelNo": "número sicop",
                "cartelStat": "estado concurso",
                "cartelNm": "descripción",
                "cartelInstCd": "cédula institución",
                "regDt": "fecha publicación",
                "openbidDt": "fecha apertura",
            }
        )
        .dropna(subset=["número procedimiento"])
        .drop_duplicates(subset="número procedimiento", keep="last")
    )
    return normalized


def _download_contest_status_window(cedula: str, start: datetime, end: datetime):
    """Download one API window (SICOP rejects windows longer than one year)."""
    form_filters = [
        {"field": "cartelInstCd", "value": cedula},
        {"field": "bgnYmdReg", "value": f"{start:%Y-%m-%d}T06:00:00.000Z"},
        {"field": "endYmdReg", "value": f"{end:%Y-%m-%d}T06:00:00.000Z"},
        {"field": "bgnYmdOpenbid", "value": f"{start:%Y-%m-%d}T06:00:00.000Z"},
        {"field": "endYmdOpenbid", "value": f"{end:%Y-%m-%d}T06:00:00.000Z"},
    ]
    rows = []
    page_number = 0

    while True:
        payload = {
            "pageNumber": page_number,
            "pageSize": 50,
            "tableSorter": {"sorter": "regDt", "order": "desc"},
            "tableFilters": [],
            "formFilters": form_filters,
        }
        response = None
        for attempt in range(1, API_MAX_RETRIES + 1):
            response = session.post(CONTEST_STATUS_API, json=payload, timeout=120)
            content_type = response.headers.get("Content-Type", "").lower()
            retryable = (
                response.status_code in {403, 429, 500, 502, 503, 504}
                or "json" not in content_type
            )
            if not retryable:
                response.raise_for_status()
                break
            if attempt == API_MAX_RETRIES:
                response.raise_for_status()
                raise RuntimeError(
                    "SICOP contest-status API returned a non-JSON response"
                )
            retry_after = response.headers.get("Retry-After")
            delay = int(retry_after) if retry_after and retry_after.isdigit() else min(
                5 * (2 ** (attempt - 1)), 60
            )
            log.warning(
                "  [estados concurso API] HTTP %d or non-JSON page %d; retrying in %ds",
                response.status_code,
                page_number + 1,
                delay,
            )
            time.sleep(delay)

        page = response.json()
        page_rows = page.get("content")
        if not isinstance(page_rows, list):
            raise ValueError("SICOP contest-status response has no content list")
        if not isinstance(page.get("totalElements"), int):
            raise ValueError("SICOP contest-status response has no totalElements count")
        if page.get("number") != page_number or not isinstance(page.get("last"), bool):
            raise ValueError("SICOP contest-status returned invalid pagination metadata")
        if not page_rows and not page["last"]:
            raise ValueError("SICOP contest-status returned an empty intermediate page")
        rows.extend(page_rows)
        log.info(
            "  [estados concurso API] Page %d/%d: %d rows",
            page_number + 1,
            page.get("totalPages", 1),
            len(page_rows),
        )
        if page.get("last", True):
            break
        page_number += 1
        time.sleep(API_PAGE_DELAY)

    if len(rows) != page["totalElements"]:
        raise ValueError(
            f"Incomplete SICOP contest-status download: "
            f"{len(rows)} of {page['totalElements']} rows"
        )
    return normalize_contest_status_rows(rows)


def contest_status_windows(start: datetime, end: datetime):
    """Yield overlapping windows within SICOP's one-year limit.

    The API requires both the registration and the opening date to fall inside
    the window, so a 60-day overlap prevents losing procedures registered near
    a window boundary.
    """
    window_start = start
    while True:
        window_end = min(window_start + timedelta(days=360), end)
        yield window_start, window_end
        if window_end >= end:
            break
        window_start += timedelta(days=300)


def download_api_contest_status(cedula: str, start_date: str, end_date: str):
    """Download official contest statuses for an institution from SICOP."""
    start = datetime.strptime(start_date, "%d/%m/%Y")
    end = datetime.strptime(end_date, "%d/%m/%Y")

    frames = []
    for window_start, window_end in contest_status_windows(start, end):
        log.info(
            "  [estados concurso API] Window %s → %s",
            window_start.strftime("%d/%m/%Y"),
            window_end.strftime("%d/%m/%Y"),
        )
        frame = _download_contest_status_window(cedula, window_start, window_end)
        if not frame.empty:
            frames.append(frame)

    if not frames:
        return pd.DataFrame()
    return (
        pd.concat(frames, ignore_index=True)
        .drop_duplicates(subset="número procedimiento", keep="last")
    )


def download_api_adjudicaciones_history(
    cedula: str, start_date: str, end_date: str
):
    """Download a multi-year API range as non-overlapping 365-day chunks."""
    start = datetime.strptime(start_date, "%d/%m/%Y")
    end = datetime.strptime(end_date, "%d/%m/%Y")
    frames = []
    chunk_start = start

    while chunk_start <= end:
        chunk_end = min(chunk_start + timedelta(days=364), end)
        log.info(
            "  [adjudicaciones API] Historical chunk %s → %s",
            chunk_start.strftime("%d/%m/%Y"),
            chunk_end.strftime("%d/%m/%Y"),
        )
        frame = download_api_adjudicaciones(
            cedula,
            chunk_start.strftime("%d/%m/%Y"),
            chunk_end.strftime("%d/%m/%Y"),
        )
        if frame is not None and not frame.empty:
            frames.append(frame)
        chunk_start = chunk_end + timedelta(days=1)

    if not frames:
        return None

    combined = pd.concat(frames, ignore_index=True)
    return (
        combined.groupby("número de procedimiento", as_index=False)
        .agg(
            {
                "no sicop": "first",
                "fecha adj firme": "max",
                "descripción api": "first",
                "tipo procedimiento api": "first",
                "monto adjudicado api": "sum",
                "fecha comunicación": "first",
                "no acto": "first",
                "permite recursos": "first",
                "fecha maxima recursos": "first",
                "desierto": "first",
            }
        )
    )


def download_detalle_pliego(cedula: str, start_date: str, end_date: str):
    """Download detalle de pliego (separate endpoint format)."""
    url = f"{SICOP_BASE}/CE_DA_DC_CONTROLLER_CSV.java"
    chunks = quarterly_chunks(start_date, end_date)
    frames = []
    for i, (s, e) in enumerate(chunks):
        params = {
            "cmd": "create", "bgnYmdDC": s, "endYmdDC": e,
            "instNmDC": "", "instCdDC": cedula,
            "instCartelNoDC": "", "proceTypeDC": "",
        }
        df = _two_step_download(url, params, "detalle_pliego")
        if df is not None and not df.empty:
            frames.append(df)
        if i < len(chunks) - 1:
            time.sleep(3)
    if frames:
        return pd.concat(frames, ignore_index=True).drop_duplicates()
    return None


def drop_malformed_rows(frame: pd.DataFrame, parquet_path: Path) -> pd.DataFrame:
    """Remove rows whose procedure number is not a real SICOP procedure number.

    SICOP CSV exports can append a second report block (for example
    "Det Proveedores Adj") that is read as extra rows with misaligned columns.
    """
    table = parquet_path.stem.split("_", 1)[-1]
    key = PROCEDURE_KEY_BY_TABLE.get(table)
    if key is None or key not in frame.columns:
        return frame
    valid = valid_procedure_numbers(frame[key])
    removed = int((~valid).sum())
    if removed:
        log.info("    %s: dropped %d malformed rows", parquet_path.name, removed)
    return frame[valid].copy()


def merge_parquet(existing_path: Path, new_df: pd.DataFrame, dedup_cols: list):
    """Merge new data into an existing parquet file, deduplicating on key columns."""
    new_df.columns = [c.lower().strip() for c in new_df.columns]
    new_df = drop_malformed_rows(new_df, existing_path)

    if existing_path.exists():
        old_df = pd.read_parquet(existing_path)
        old_df.columns = [c.lower().strip() for c in old_df.columns]
        old_df = drop_malformed_rows(old_df, existing_path)

        common_cols = sorted(set(old_df.columns) | set(new_df.columns))
        for c in common_cols:
            if c not in old_df.columns:
                old_df[c] = None
            if c not in new_df.columns:
                new_df[c] = None

        combined = pd.concat([old_df, new_df], ignore_index=True)

        match_cols = [c for c in dedup_cols if c in combined.columns]
        if match_cols:
            combined = combined.drop_duplicates(subset=match_cols, keep="last")
        else:
            combined = combined.drop_duplicates()

        before, after = len(old_df), len(combined)
        combined.to_parquet(existing_path, index=False)
        data_manifest.stamp(existing_path)
        log.info("    %s: %d → %d rows (+%d)", existing_path.name, before, after, after - before)
    else:
        new_df.to_parquet(existing_path, index=False)
        data_manifest.stamp(existing_path)
        log.info("    %s: created with %d rows", existing_path.name, len(new_df))


def merge_api_adjudicaciones(existing_path: Path, new_df: pd.DataFrame):
    """Replace refreshed procedures while preserving adjudication history."""
    new_df.columns = [c.lower().strip() for c in new_df.columns]
    if not existing_path.exists():
        new_df.to_parquet(existing_path, index=False)
        data_manifest.stamp(existing_path)
        log.info("    %s: created with %d rows", existing_path.name, len(new_df))
        return

    old_df = pd.read_parquet(existing_path)
    old_df.columns = [c.lower().strip() for c in old_df.columns]
    old_df = drop_malformed_rows(old_df, existing_path)
    refreshed = set(new_df["número de procedimiento"].dropna().astype(str))
    retained = old_df[
        ~old_df["número de procedimiento"].astype(str).isin(refreshed)
    ].copy()

    all_cols = list(dict.fromkeys([*retained.columns, *new_df.columns]))
    combined = pd.concat(
        [retained.reindex(columns=all_cols), new_df.reindex(columns=all_cols)],
        ignore_index=True,
    )
    combined.to_parquet(existing_path, index=False)
    data_manifest.stamp(existing_path)
    log.info(
        "    %s: %d → %d rows (%d procedures refreshed)",
        existing_path.name,
        len(old_df),
        len(combined),
        len(refreshed),
    )


# ── Main ──────────────────────────────────────────────────────────────────────

def merge_historical_adjudicaciones(old_df: pd.DataFrame, new_df: pd.DataFrame):
    """Merge API totals at procedure grain, retaining the latest act's metadata."""
    key = "número de procedimiento"
    if new_df[key].duplicated().any():
        raise ValueError("Historical API awards must contain one row per procedure")
    previous = old_df.copy()
    previous["_award_date"] = parse_sicop_dates(previous["fecha adj firme"])
    previous = (
        previous.sort_values("_award_date", na_position="first", kind="stable")
        .drop_duplicates(key, keep="last")
        .drop(columns="_award_date")
        .set_index(key)
    )
    updated = new_df.set_index(key).combine_first(previous.reindex(new_df[key]))
    retained = old_df[~old_df[key].isin(new_df[key])]
    return pd.concat([retained, updated.reset_index()], ignore_index=True)


def refresh_san_jose_history(start_date: str, end_date: str):
    cedula = "3014042058"
    awards = download_api_adjudicaciones_history(cedula, start_date, end_date)
    statuses = download_api_contest_status(cedula, start_date, end_date)
    if awards is None or awards.empty or statuses.empty:
        raise RuntimeError("Historical SICOP refresh returned no awards or contest statuses")

    awards_path = DATA_DIR / f"{cedula}_adjudicaciones.parquet"
    status_path = DATA_DIR / f"{cedula}_estados_concurso.parquet"
    old_awards = pd.read_parquet(awards_path) if awards_path.exists() else pd.DataFrame(
        columns=awards.columns
    )
    combined = merge_historical_adjudicaciones(old_awards, awards)
    backup = DATA_DIR.parent.parent / "data" / "backups" / (
        "san_jose_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    )
    backup.mkdir(parents=True)
    for path in [*DATA_DIR.glob(f"{cedula}_*.parquet"),
                 DATA_DIR / data_manifest.MANIFEST_FILE]:
        if path.exists():
            shutil.copy2(path, backup / path.name)
    log.info("San Jose backup: %s", backup)

    temporary = awards_path.with_suffix(".tmp.parquet")
    combined.to_parquet(temporary, index=False)
    os.replace(temporary, awards_path)
    data_manifest.stamp(awards_path)
    merge_parquet(status_path, statuses, DEDUP_KEYS["estados_concurso"])
    saved = pd.read_parquet(awards_path)
    saved_statuses = pd.read_parquet(status_path)
    key = "número de procedimiento"
    if not (set(awards[key]) | set(old_awards[key])).issubset(set(saved[key])):
        raise RuntimeError("Historical awards verification failed")
    refreshed = saved[saved[key].isin(awards[key])]
    if refreshed[key].duplicated().any():
        raise RuntimeError("Historical awards contain duplicate procedure totals")
    if not set(statuses["número procedimiento"]).issubset(
        set(saved_statuses["número procedimiento"])
    ):
        raise RuntimeError("Historical contest-status verification failed")
    report = {
        "institution": cedula,
        "requested_start": start_date,
        "requested_end": end_date,
        "downloaded_at": data_manifest.now().isoformat(),
        "backup": str(backup),
        "status": "partial",
        "awards_before": len(old_awards),
        "awards_after": len(saved),
        "award_procedures_before": int(old_awards[key].nunique()),
        "award_procedures_after": int(saved[key].nunique()),
        "api_award_procedures": len(awards),
        "api_contest_procedures": len(statuses),
        "contest_rows_after": len(saved_statuses),
        "pending_datasets": [
            "contratos", "ofertas", "ordenes_pedido", "detalle_pliego",
            "aclaraciones", "recursos", "adjudicatarios",
        ],
        "limitations": [
            "Legacy CSV endpoints returned HTTP 404; remaining datasets were not refreshed.",
            "API contest statuses require registration and opening inside overlapping windows; "
            "this is not proof of complete coverage of every procedure.",
            "Original award acts are preserved in the backup; refreshed dashboard rows "
            "are procedure-level totals with latest-act metadata.",
        ],
    }
    report_path = DATA_DIR / f"{cedula}_historical_coverage.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    log.warning("Historical refresh is PARTIAL; pending datasets: %s",
                ", ".join(report["pending_datasets"]))
    log.info("Verified awards: %d -> %d rows; %d API procedures",
             len(old_awards), len(saved), len(awards))
    return report


def main():
    if "--san-jose-history" in sys.argv:
        parser = argparse.ArgumentParser(description="Recover San Jose SICOP API history")
        parser.add_argument("--san-jose-history", action="store_true")
        parser.add_argument("--start-date", default="01/01/2020")
        parser.add_argument("--end-date", default=datetime.now().strftime("%d/%m/%Y"))
        args = parser.parse_args()
        start = datetime.strptime(args.start_date, "%d/%m/%Y")
        end = datetime.strptime(args.end_date, "%d/%m/%Y")
        if start > end or end.date() > datetime.now().date():
            parser.error("Dates must be ordered and must not end in the future")
        refresh_san_jose_history(args.start_date, args.end_date)
        return
    full_mode = "--full" in sys.argv
    montes_api_only = "--montes-api-only" in sys.argv
    san_jose_api_only = "--san-jose-api-only" in sys.argv
    goicoechea_api_only = "--goicoechea-api-only" in sys.argv
    leon_cortes_api_only = "--leon-cortes-api-only" in sys.argv
    desamparados_api_only = "--desamparados-api-only" in sys.argv
    belen_api_only = "--belen-api-only" in sys.argv
    heredia_api_only = "--heredia-api-only" in sys.argv
    perez_zeledon_api_only = "--perez-zeledon-api-only" in sys.argv
    moravia_api_only = "--moravia-api-only" in sys.argv
    api_only = "--api-only" in sys.argv

    if full_mode:
        start_date = (datetime.now() - timedelta(days=5 * 365)).strftime("%d/%m/%Y")
    else:
        start_date = (datetime.now() - timedelta(days=90)).strftime("%d/%m/%Y")
    end_date = datetime.now().strftime("%d/%m/%Y")

    DATA_DIR.mkdir(parents=True, exist_ok=True)

    t0 = time.time()
    log.info("=" * 70)
    log.info("SICOP DATA REFRESH (%s): %s → %s",
             "FULL" if full_mode else "INCREMENTAL", start_date, end_date)
    log.info("=" * 70)

    historical_cedula = None
    if moravia_api_only:
        historical_cedula = "3014042055"
    elif perez_zeledon_api_only:
        historical_cedula = "3014042056"
    elif heredia_api_only:
        historical_cedula = "3014042092"
    elif belen_api_only:
        historical_cedula = "3014042090"
    elif desamparados_api_only:
        historical_cedula = "3014042048"
    elif goicoechea_api_only:
        historical_cedula = "3014042051"
    elif leon_cortes_api_only:
        historical_cedula = "3014042052"

    if historical_cedula:
        cedula = historical_cedula
        nombre = API_INSTITUTIONS[cedula]
        history_start = "01/01/2021"
        log.info(
            "Refreshing %s (%s) history from %s",
            nombre,
            cedula,
            history_start,
        )
        new_df = download_api_adjudicaciones_history(
            cedula, history_start, end_date
        )
        if new_df is None or new_df.empty:
            log.info("No %s adjudications returned by the API", nombre)
            return
        parquet_path = DATA_DIR / f"{cedula}_adjudicaciones.parquet"
        merge_api_adjudicaciones(parquet_path, new_df)
        contest_status = download_api_contest_status(
            cedula, history_start, end_date
        )
        if contest_status is not None and not contest_status.empty:
            status_path = DATA_DIR / f"{cedula}_estados_concurso.parquet"
            merge_parquet(
                status_path,
                contest_status,
                DEDUP_KEYS["estados_concurso"],
            )
        log.info("%s historical API refresh complete", nombre)
        return

    selected_api_institutions = []
    if api_only:
        selected_api_institutions = list(API_INSTITUTIONS)
    elif montes_api_only:
        selected_api_institutions = ["3014042053"]
    elif san_jose_api_only:
        selected_api_institutions = ["3014042058"]

    if selected_api_institutions:
        for cedula in selected_api_institutions:
            nombre = API_INSTITUTIONS[cedula]
            log.info("Refreshing %s (%s) from the SICOP API", nombre, cedula)
            new_df = download_api_adjudicaciones(cedula, start_date, end_date)
            if new_df is None or new_df.empty:
                log.info("No %s adjudications returned by the API", nombre)
            else:
                parquet_path = DATA_DIR / f"{cedula}_adjudicaciones.parquet"
                merge_api_adjudicaciones(parquet_path, new_df)

            contest_status = download_api_contest_status(
                cedula, start_date, end_date
            )
            if contest_status is None or contest_status.empty:
                log.info("No %s contest statuses returned by the API", nombre)
            else:
                status_path = DATA_DIR / f"{cedula}_estados_concurso.parquet"
                merge_parquet(
                    status_path,
                    contest_status,
                    DEDUP_KEYS["estados_concurso"],
                )
        log.info("SICOP adjudications and contest-status API refresh complete")
        return

    # Init SICOP session cookie
    try:
        session.get(
            "https://www.sicop.go.cr/moduloPcont/pcont/rp/CE_MOD_DATOSABIERTOSVIEW.jsp",
            timeout=30,
        )
    except Exception as ex:
        log.error("Could not reach SICOP portal: %s", ex)
        log.error("The SICOP portal may be down. Aborting.")
        sys.exit(1)

    any_updates = False

    for cedula, nombre in INSTITUTIONS.items():
        log.info("\n%s", "=" * 70)
        log.info("INSTITUTION: %s (%s)", nombre, cedula)
        log.info("=" * 70)

        for dataset in DATASETS:
            log.info("  Downloading %s ...", dataset)
            if cedula in API_INSTITUTIONS and dataset == "adjudicaciones":
                new_df = download_api_adjudicaciones(cedula, start_date, end_date)
            else:
                new_df = download_dataset(dataset, cedula, start_date, end_date)
            if new_df is not None and not new_df.empty:
                log.info("  Downloaded %d rows for %s", len(new_df), dataset)
                parquet_path = DATA_DIR / f"{cedula}_{dataset}.parquet"
                if cedula in API_INSTITUTIONS and dataset == "adjudicaciones":
                    merge_api_adjudicaciones(parquet_path, new_df)
                else:
                    merge_parquet(parquet_path, new_df, DEDUP_KEYS.get(dataset, []))
                any_updates = True
            else:
                log.info("  No new data for %s", dataset)
            time.sleep(2)

        # Detalle pliego
        log.info("  Downloading detalle_pliego ...")
        dp = download_detalle_pliego(cedula, start_date, end_date)
        if dp is not None and not dp.empty:
            log.info("  Downloaded %d rows for detalle_pliego", len(dp))
            parquet_path = DATA_DIR / f"{cedula}_detalle_pliego.parquet"
            merge_parquet(parquet_path, dp, DEDUP_KEYS.get("detalle_pliego", []))
            any_updates = True
        else:
            log.info("  No new data for detalle_pliego")

    elapsed = time.time() - t0
    log.info("\n%s", "=" * 70)
    if any_updates:
        log.info("✅ Refresh complete in %.1f minutes — parquet files updated", elapsed / 60)
    else:
        log.info("⚠️  Refresh complete in %.1f minutes — no new data found", elapsed / 60)
    log.info("=" * 70)


if __name__ == "__main__":
    main()
