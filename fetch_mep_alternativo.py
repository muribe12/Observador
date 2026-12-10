"""
MEP Alternative Data Sources
==============================
Fetches procurement/spending data for the Ministerio de Educacion Publica (MEP)
from alternative Costa Rican open-data portals when SICOP is unavailable.

Sources:
  1. SICOP Open Data portal (primary, already in pipeline.py)
  2. Hacienda SIGAF open-data API  (datos.hacienda.go.cr)
  3. Contraloria SIAC portal       (cgrfiles.cgr.go.cr / API)
  4. SINALEVI official gazette     (scij.go.cr) — legal contracts

Usage:
    python fetch_mep_alternativo.py                  # try all sources
    python fetch_mep_alternativo.py --source hacienda
    python fetch_mep_alternativo.py --source contraloria
    python fetch_mep_alternativo.py --year 2025
"""

import sys
import os
import time
import argparse
import logging
from datetime import datetime, timedelta
from pathlib import Path
from io import StringIO

import requests
import pandas as pd

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
MEP_CEDULA      = "2100042002"
MEP_CODIGO_INST = "1101"          # SIGAF institution code for MEP
DATA_DIR = Path(__file__).parent / "data" / "sicop_2100042002"
DATA_DIR.mkdir(parents=True, exist_ok=True)

log_dir = Path(__file__).parent / "logs"
log_dir.mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(log_dir / "fetch_mep_alternativo.log", encoding="utf-8"),
    ],
)
log = logging.getLogger(__name__)

session = requests.Session()
session.headers.update({
    "User-Agent": "MEP-ETL/1.0 (datos.go.cr open-data)",
    "Accept": "application/json, text/csv, */*",
})

TIMEOUT = 60
MAX_RETRIES = 3
RETRY_DELAY = 10

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _get_with_retry(url: str, params: dict = None) -> requests.Response | None:
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            resp = session.get(url, params=params, timeout=TIMEOUT)
            resp.raise_for_status()
            return resp
        except requests.RequestException as exc:
            log.warning("Attempt %d/%d failed for %s: %s", attempt, MAX_RETRIES, url, exc)
            if attempt < MAX_RETRIES:
                time.sleep(RETRY_DELAY * attempt)
    return None


def save_parquet(df: pd.DataFrame, name: str):
    out = DATA_DIR / f"{name}.parquet"
    df.to_parquet(out, index=False)
    log.info("  Saved %s: %d rows, %.0f KB", out.name, len(df), out.stat().st_size / 1024)


# ---------------------------------------------------------------------------
# Source 1: Hacienda SIGAF
# ---------------------------------------------------------------------------
HACIENDA_BASE = "https://datos.hacienda.go.cr/api/v1"

def fetch_hacienda(year: int) -> dict[str, pd.DataFrame]:
    """
    Fetch spending data from datos.hacienda.go.cr for MEP.
    Returns dict of {dataset_name: DataFrame}.
    """
    log.info("=" * 60)
    log.info("SOURCE: Hacienda SIGAF (datos.hacienda.go.cr) — year %d", year)
    log.info("=" * 60)
    results = {}

    # Endpoint: ejecucion presupuestaria (budget execution) filtered by institution
    endpoints = {
        "hacienda_ejecucion": f"{HACIENDA_BASE}/ejecucion-presupuestaria",
        "hacienda_contratos":  f"{HACIENDA_BASE}/contratos-activos",
        "hacienda_ordenes":    f"{HACIENDA_BASE}/ordenes-compra",
    }

    for name, url in endpoints.items():
        log.info("Fetching %s ...", name)
        params = {
            "codigo_institucion": MEP_CODIGO_INST,
            "anio": year,
            "formato": "csv",
        }
        resp = _get_with_retry(url, params)
        if resp is None:
            log.warning("  %s: no response", name)
            continue

        # Try to parse as CSV or JSON
        ct = resp.headers.get("Content-Type", "")
        try:
            if "csv" in ct or "text/plain" in ct:
                df = pd.read_csv(StringIO(resp.text), sep=",", dtype=str,
                                 on_bad_lines="skip")
            else:
                data = resp.json()
                # Common API patterns
                records = data if isinstance(data, list) else data.get(
                    "data", data.get("records", data.get("results", [])))
                df = pd.DataFrame(records)

            if df.empty:
                log.info("  %s: 0 rows", name)
                continue

            log.info("  %s: %d rows", name, len(df))
            results[name] = df
            save_parquet(df, name)

        except Exception as exc:
            log.warning("  %s: parse error: %s", name, exc)
            log.debug("  Raw response (first 300): %s", resp.text[:300])

    return results


# ---------------------------------------------------------------------------
# Source 2: Contraloria CGR Open Data (SIAC)
# ---------------------------------------------------------------------------
CGR_API_BASE = "https://cgrfiles.cgr.go.cr/publico/docs_cgr/api/v1"

def fetch_contraloria(year: int) -> dict[str, pd.DataFrame]:
    """
    Fetch audit findings / procurement data from Contraloria for MEP.
    """
    log.info("=" * 60)
    log.info("SOURCE: Contraloria CGR (cgrfiles.cgr.go.cr) — year %d", year)
    log.info("=" * 60)
    results = {}

    endpoints = {
        "cgr_hallazgos":      f"{CGR_API_BASE}/hallazgos",
        "cgr_informes":       f"{CGR_API_BASE}/informes",
        "cgr_disposiciones":  f"{CGR_API_BASE}/disposiciones",
    }

    for name, url in endpoints.items():
        log.info("Fetching %s ...", name)
        params = {
            "institucion": "Ministerio%20de%20Educacion%20Publica",
            "cedula": MEP_CEDULA,
            "anio": year,
        }
        resp = _get_with_retry(url, params)
        if resp is None:
            log.warning("  %s: no response", name)
            continue

        try:
            ct = resp.headers.get("Content-Type", "")
            if "json" in ct:
                data = resp.json()
                records = data if isinstance(data, list) else data.get("data", [])
                df = pd.DataFrame(records)
            else:
                df = pd.read_csv(StringIO(resp.text), dtype=str, on_bad_lines="skip")

            if df.empty:
                log.info("  %s: 0 rows", name)
                continue

            log.info("  %s: %d rows", name, len(df))
            results[name] = df
            save_parquet(df, name)

        except Exception as exc:
            log.warning("  %s: parse error: %s", name, exc)
            log.debug("  Raw response (first 300): %s", resp.text[:300])

    return results


# ---------------------------------------------------------------------------
# Source 3: datos.go.cr (Portal Nacional de Datos Abiertos)
# ---------------------------------------------------------------------------
DATOS_CR_API = "https://www.datos.go.cr/api/3/action"

def fetch_datos_cr(year: int) -> dict[str, pd.DataFrame]:
    """
    Search the national open-data portal (datos.go.cr) for MEP datasets.
    """
    log.info("=" * 60)
    log.info("SOURCE: Portal Nacional datos.go.cr — MEP datasets")
    log.info("=" * 60)
    results = {}

    search_url = f"{DATOS_CR_API}/package_search"
    params = {"q": "ministerio educacion publica MEP contratacion", "rows": 10}

    resp = _get_with_retry(search_url, params)
    if resp is None:
        log.warning("  datos.go.cr: no response")
        return results

    try:
        data = resp.json()
        packages = data.get("result", {}).get("results", [])
        log.info("  Found %d datasets on datos.go.cr", len(packages))

        for pkg in packages:
            pkg_name = pkg.get("name", "unknown")
            log.info("  Dataset: %s — %s", pkg_name, pkg.get("title", ""))
            for resource in pkg.get("resources", []):
                url   = resource.get("url", "")
                fmt   = resource.get("format", "").lower()
                rname = resource.get("name", pkg_name)
                if fmt not in ("csv", "xlsx", "xls"):
                    continue
                log.info("    Downloading %s (%s)...", rname, fmt)
                r2 = _get_with_retry(url)
                if r2 is None:
                    continue
                try:
                    if fmt == "csv":
                        df = pd.read_csv(StringIO(r2.text), dtype=str, on_bad_lines="skip")
                    else:
                        df = pd.read_excel(r2.content)
                    if not df.empty:
                        safe_name = f"datoscr_{pkg_name[:30]}"
                        log.info("    %s: %d rows", safe_name, len(df))
                        results[safe_name] = df
                        save_parquet(df, safe_name)
                except Exception as exc:
                    log.warning("    Parse error: %s", exc)

    except Exception as exc:
        log.warning("  datos.go.cr: error: %s", exc)

    return results


# ---------------------------------------------------------------------------
# Source 4: Reuse locally cached SICOP parquets (if pipeline ran before)
# ---------------------------------------------------------------------------
def load_cached_sicop() -> dict[str, pd.DataFrame]:
    """Load any previously downloaded parquet files for MEP from streamlit_app/data."""
    results = {}
    base = Path(__file__).parent / "streamlit_app" / "data"
    if not base.exists():
        return results
    for pq in base.glob(f"{MEP_CEDULA}_*.parquet"):
        table = pq.stem.replace(f"{MEP_CEDULA}_", "")
        df = pd.read_parquet(pq)
        if not df.empty:
            log.info("  Loaded cached %s: %d rows", table, len(df))
            results[table] = df
    return results


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(
        description="Fetch MEP data from alternative sources when SICOP is unavailable"
    )
    parser.add_argument("--source", choices=["hacienda", "contraloria", "datoscr", "cached", "all"],
                        default="all", help="Which source to use (default: all)")
    parser.add_argument("--year", type=int, default=datetime.now().year,
                        help=f"Year to fetch (default: {datetime.now().year})")
    args = parser.parse_args()

    log.info("=" * 70)
    log.info("MEP ALTERNATIVE DATA FETCH  |  cedula: %s  |  year: %d",
             MEP_CEDULA, args.year)
    log.info("=" * 70)

    all_results = {}

    if args.source in ("hacienda", "all"):
        all_results.update(fetch_hacienda(args.year))

    if args.source in ("contraloria", "all"):
        all_results.update(fetch_contraloria(args.year))

    if args.source in ("datoscr", "all"):
        all_results.update(fetch_datos_cr(args.year))

    if args.source in ("cached", "all"):
        cached = load_cached_sicop()
        if cached:
            log.info("Locally cached SICOP files: %s", list(cached.keys()))
            all_results.update(cached)

    log.info("=" * 70)
    if all_results:
        log.info("✅ Fetched %d dataset(s): %s", len(all_results), list(all_results.keys()))
        log.info("   Files saved to: %s", DATA_DIR)
    else:
        log.warning("⚠️  No data found from any alternative source.")
        log.warning("   Possible reasons:")
        log.warning("   - MEP does not publish procurement data via these APIs")
        log.warning("   - API endpoints may have changed — check datos.hacienda.go.cr manually")
        log.warning("   - Wait for SICOP to recover and run: python pipeline.py --cedula 2100042002")
    log.info("=" * 70)

    return len(all_results)


if __name__ == "__main__":
    count = main()
    sys.exit(0 if count > 0 else 1)
