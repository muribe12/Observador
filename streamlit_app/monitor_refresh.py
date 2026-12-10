"""
Data refresh status monitor - Check the latest refresh execution and data freshness.

Usage:
    python monitor_refresh.py              # Check all sources
    python monitor_refresh.py --latest     # Show only latest refresh timestamp
    python monitor_refresh.py --follow     # Watch for changes (follow mode)
"""

import sys
import json
import logging
from pathlib import Path
from datetime import datetime, timedelta, timezone
from dataclasses import dataclass

import pandas as pd

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
log = logging.getLogger(__name__)

DATA_DIR = Path(__file__).parent / "data"
MANIFEST_FILE = DATA_DIR / "data_manifest.json"
COSTA_RICA_TZ = timezone(timedelta(hours=-6))

SOURCES = {
    "SICOP": {
        "files": [
            "*_adjudicaciones.parquet",
            "*_estados_concurso.parquet",
            "*_adjudicatarios.parquet",
            "*_detalle_pliego.parquet",
            "*_contratos.parquet",
            "*_ordenes_pedido.parquet",
            "*_ofertas.parquet",
            "*_proveedores.parquet",
        ],
        "description": "SICOP procurement data (adjudications, bids, tenders, suppliers)",
    },
    "CGR": {
        "files": [
            "cgr_budget_execution*.parquet",
            "cgr_budget_execution*.csv",
        ],
        "description": "CGR budget execution and fiscal detail from SIPP",
    },
    "Hacienda": {
        "files": [
            "*_detalle_pliego.parquet",
        ],
        "description": "Hacienda tender specs and offers",
    },
    "Nexus PJ": {
        "files": [
            "nexus_cases.csv",
        ],
        "description": "Poder Judicial judicial cases",
    },
    "Contraloría": {
        "files": [
            "contraloria_informes.csv",
        ],
        "description": "Contraloría audit reports",
    },
}

@dataclass
class FileStatus:
    name: str
    source: str
    exists: bool
    size_mb: float = 0
    last_updated: datetime = None
    age_hours: float = 0
    healthy: bool = False


def load_manifest() -> dict:
    """Load data manifest with timestamps."""
    if not MANIFEST_FILE.exists():
        return {}
    try:
        with open(MANIFEST_FILE, encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return {}


def find_files(pattern: str) -> list[Path]:
    """Find files matching glob pattern."""
    return sorted(DATA_DIR.glob(pattern))


def get_file_status(pattern: str, source: str) -> list[FileStatus]:
    """Get status for files matching pattern."""
    manifest = load_manifest()
    files = find_files(pattern)
    now = datetime.now(COSTA_RICA_TZ)
    
    statuses = []
    for path in files:
        entry = manifest.get(path.name, {})
        
        if entry and "updated_at" in entry:
            try:
                # Parse ISO format timestamp
                updated = datetime.fromisoformat(entry["updated_at"])
                if updated.tzinfo is None:
                    updated = updated.replace(tzinfo=COSTA_RICA_TZ)
            except (ValueError, TypeError):
                updated = None
        else:
            # Fallback to file modification time
            updated = datetime.fromtimestamp(
                path.stat().st_mtime,
                tz=COSTA_RICA_TZ
            )
        
        age = (now - updated).total_seconds() / 3600 if updated else None
        
        # Healthy if updated within 48 hours
        healthy = age is not None and age < 48
        
        statuses.append(FileStatus(
            name=path.name,
            source=source,
            exists=True,
            size_mb=path.stat().st_size / 1e6,
            last_updated=updated,
            age_hours=age if age else 999,
            healthy=healthy,
        ))
    
    return statuses


def get_all_status() -> dict[str, list[FileStatus]]:
    """Get status for all data sources."""
    all_status = {}
    for source_name, source_config in SOURCES.items():
        all_status[source_name] = []
        for pattern in source_config["files"]:
            all_status[source_name].extend(get_file_status(pattern, source_name))
    return all_status


def print_source_status(source_name: str, statuses: list[FileStatus]):
    """Print status for one source."""
    print(f"\n{source_name}")
    print("─" * 80)
    
    if not statuses:
        print("  ✗ No data files found")
        return
    
    for status in statuses:
        health_icon = "✓" if status.healthy else "⚠" if status.age_hours < 72 else "✗"
        
        if status.last_updated:
            time_str = status.last_updated.strftime("%Y-%m-%d %H:%M:%S %Z")
            age_str = f"{status.age_hours:.1f}h ago"
        else:
            time_str = "Unknown"
            age_str = "Unknown"
        
        size_str = f"{status.size_mb:.1f}MB" if status.size_mb else "0MB"
        
        print(f"  {health_icon} {status.name:50s} {size_str:>8s}  {age_str:>12s}")
        print(f"      Last updated: {time_str}")


def print_summary(all_status: dict[str, list[FileStatus]]):
    """Print summary of all sources."""
    print("\n" + "=" * 80)
    print("DATA REFRESH STATUS SUMMARY")
    print("=" * 80)
    
    total_files = 0
    healthy_files = 0
    latest_time = None
    
    for source_name, statuses in all_status.items():
        config = SOURCES.get(source_name, {})
        desc = config.get("description", "")
        
        if not statuses:
            status_indicator = "✗ MISSING"
        else:
            healthy = sum(1 for s in statuses if s.healthy)
            total = len(statuses)
            status_indicator = f"✓ OK ({healthy}/{total} files healthy)"
            healthy_files += healthy
            total_files += total
            
            # Track latest update
            for status in statuses:
                if status.last_updated:
                    if latest_time is None or status.last_updated > latest_time:
                        latest_time = status.last_updated
        
        print(f"\n{source_name:20s} {status_indicator:30s} {desc}")
    
    print("\n" + "=" * 80)
    print(f"Overall: {healthy_files}/{total_files} files healthy")
    
    if latest_time:
        now = datetime.now(COSTA_RICA_TZ)
        age = (now - latest_time).total_seconds() / 3600
        print(f"Latest update: {latest_time.strftime('%Y-%m-%d %H:%M:%S %Z')} ({age:.1f}h ago)")
    else:
        print("Latest update: Unknown")
    
    print("=" * 80)


def show_manifest_json():
    """Display raw manifest for debugging."""
    manifest = load_manifest()
    if not manifest:
        print("No manifest file found.")
        return
    
    print(json.dumps(manifest, indent=2, ensure_ascii=False))


def main():
    import argparse
    
    parser = argparse.ArgumentParser(
        description="Monitor data refresh status",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--latest",
        action="store_true",
        help="Show only the latest refresh timestamp",
    )
    parser.add_argument(
        "--follow",
        action="store_true",
        help="Watch for changes (requires watch command)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output status as JSON",
    )
    parser.add_argument(
        "--manifest",
        action="store_true",
        help="Display raw data manifest file",
    )
    
    args = parser.parse_args()
    
    if args.manifest:
        show_manifest_json()
        return 0
    
    all_status = get_all_status()
    
    if args.latest:
        # Find latest timestamp
        latest_time = None
        for statuses in all_status.values():
            for status in statuses:
                if status.last_updated:
                    if latest_time is None or status.last_updated > latest_time:
                        latest_time = status.last_updated
        
        if latest_time:
            print(latest_time.isoformat())
        else:
            print("No data found")
            return 1
        return 0
    
    if args.json:
        output = {}
        for source_name, statuses in all_status.items():
            output[source_name] = {
                "files": [
                    {
                        "name": s.name,
                        "size_mb": s.size_mb,
                        "last_updated": s.last_updated.isoformat() if s.last_updated else None,
                        "age_hours": s.age_hours,
                        "healthy": s.healthy,
                    }
                    for s in statuses
                ]
            }
        print(json.dumps(output, indent=2, ensure_ascii=False))
        return 0
    
    # Default: print formatted status
    for source_name, statuses in sorted(all_status.items()):
        print_source_status(source_name, statuses)
    
    print_summary(all_status)
    
    if args.follow:
        print("\nTo monitor for changes in a terminal, use:")
        print("  watch -n 300 'python monitor_refresh.py'")
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
