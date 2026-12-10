"""
Validation script for data refresh completion.
Verifies that all required parquet files exist and have been updated.
Used by GitHub Actions to confirm successful refresh.

Usage:
    python validate_refresh.py                    # Check all institutions
    python validate_refresh.py --institution 3014042058  # Check specific institution
    python validate_refresh.py --hours-ago 24     # Check updates from last 24 hours
"""

import sys
import os
import logging
import argparse
from pathlib import Path
from datetime import datetime, timedelta

import pandas as pd

# ── Setup ──────────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
log = logging.getLogger(__name__)

DATA_DIR = Path(__file__).parent / "data"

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

REQUIRED_DATASETS = [
    "adjudicaciones",
    "contratos",
    "ofertas",
    "ordenes_pedido",
    "estados_concurso",
]

API_INSTITUTIONS = {
    "3014042048",
    "3014042056",
    "3014042090",
    "3014042092",
    "3014042051",
    "3014042052",
    "3014042053",
    "3014042055",
    "3014042058",
}


def validate_institution_data(cedula: str, nombre: str, hours_ago: int = 24) -> bool:
    """
    Validate that an institution has recent data files.
    
    Returns True if all required datasets exist and were updated within the time window.
    """
    cutoff_time = datetime.now() - timedelta(hours=hours_ago)
    all_valid = True
    
    for dataset in REQUIRED_DATASETS:
        parquet_file = DATA_DIR / f"{cedula}_{dataset}.parquet"
        
        if not parquet_file.exists():
            log.warning(f"  ✗ {nombre} ({cedula}): missing {dataset}")
            all_valid = False
            continue
        
        mtime = datetime.fromtimestamp(parquet_file.stat().st_mtime)
        
        if mtime < cutoff_time:
            age_hours = (datetime.now() - mtime).total_seconds() / 3600
            log.warning(f"  ✗ {nombre} ({cedula}): {dataset} is {age_hours:.1f} hours old")
            all_valid = False
        else:
            try:
                df = pd.read_parquet(parquet_file)
                log.info(f"  ✓ {nombre} ({cedula}): {dataset} ({len(df)} rows, updated {mtime.strftime('%Y-%m-%d %H:%M:%S')})")
            except Exception as ex:
                log.error(f"  ✗ {nombre} ({cedula}): {dataset} corrupted - {ex}")
                all_valid = False
    
    return all_valid


def validate_all_institutions(hours_ago: int = 24) -> bool:
    """Validate data for all institutions."""
    log.info(f"Validating data refreshed within last {hours_ago} hours...")
    log.info(f"Cutoff time: {datetime.now() - timedelta(hours=hours_ago)}")
    log.info("")
    
    all_valid = True
    for cedula, nombre in INSTITUTIONS.items():
        if not validate_institution_data(cedula, nombre, hours_ago):
            all_valid = False
    
    return all_valid


def validate_specific_institution(cedula: str, hours_ago: int = 24) -> bool:
    """Validate data for a specific institution."""
    if cedula not in INSTITUTIONS:
        log.error(f"Unknown institution: {cedula}")
        return False
    
    nombre = INSTITUTIONS[cedula]
    log.info(f"Validating {nombre} ({cedula}) - last {hours_ago} hours...")
    return validate_institution_data(cedula, nombre, hours_ago)


def check_data_freshness() -> dict:
    """Get freshness metrics for all institutions."""
    metrics = {}
    now = datetime.now()
    
    for cedula, nombre in INSTITUTIONS.items():
        cedula_metrics = {"institution": nombre, "datasets": {}}
        
        for dataset in REQUIRED_DATASETS:
            parquet_file = DATA_DIR / f"{cedula}_{dataset}.parquet"
            
            if not parquet_file.exists():
                cedula_metrics["datasets"][dataset] = {"exists": False}
                continue
            
            mtime = datetime.fromtimestamp(parquet_file.stat().st_mtime)
            age_minutes = (now - mtime).total_seconds() / 60
            
            cedula_metrics["datasets"][dataset] = {
                "exists": True,
                "last_updated": mtime.isoformat(),
                "age_minutes": round(age_minutes),
                "healthy": age_minutes < 1440  # Less than 24 hours
            }
        
        metrics[cedula] = cedula_metrics
    
    return metrics


def main():
    parser = argparse.ArgumentParser(description="Validate data refresh completion")
    parser.add_argument("--institution", type=str, help="Validate specific institution by cedula")
    parser.add_argument("--hours-ago", type=int, default=24, help="Time window in hours (default: 24)")
    parser.add_argument("--metrics", action="store_true", help="Show detailed metrics in JSON")
    
    args = parser.parse_args()
    
    if args.metrics:
        import json
        metrics = check_data_freshness()
        print(json.dumps(metrics, indent=2))
        return 0
    
    if args.institution:
        success = validate_specific_institution(args.institution, args.hours_ago)
    else:
        success = validate_all_institutions(args.hours_ago)
    
    log.info("")
    if success:
        log.info("✓ All data validations passed!")
        return 0
    else:
        log.error("✗ Some data validations failed. Check the logs above.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
