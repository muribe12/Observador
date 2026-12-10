#!/usr/bin/env python
"""
Local simulation of the GitHub Actions data refresh workflow.
Useful for testing before committing to production refresh schedule.

Usage:
    python run_refresh_local.py                    # Run all sources
    python run_refresh_local.py --source SICOP     # Run only SICOP
    python run_refresh_local.py --dry-run          # Show what would run
    python run_refresh_local.py --no-validate      # Skip validation step
"""

import sys
import os
import subprocess
import logging
import argparse
from pathlib import Path
from datetime import datetime

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
log = logging.getLogger(__name__)

PROJECT_DIR = Path(__file__).parent
DATA_DIR = PROJECT_DIR / "data"

# Refresh tasks configuration
REFRESH_TASKS = {
    "SICOP": {
        "command": ["python", "fetch_sicop_proveedores.py", "--delay", "1.0"],
        "timeout_seconds": 2700,
        "critical": True,
        "retries": 3,
        "description": "SICOP awarded suppliers (adjudicatarios)",
    },
    "CGR": {
        "command": ["python", "fetch_cgr_budget.py"],
        "timeout_seconds": 1800,
        "critical": True,
        "retries": 1,
        "description": "CGR budget execution and fiscal detail",
    },
    "CGR_DETAIL": {
        "command": ["python", "normalize_cgr_budget_detail.py"],
        "timeout_seconds": 600,
        "critical": False,
        "retries": 1,
        "description": "CGR detail normalization",
    },
    "Hacienda": {
        "command": [
            "python", "-c",
            """
import subprocess
import time
cedulas = ["3014042048", "3014042051", "3014042052", "3014042053", 
           "3014042055", "3014042056", "3014042058", "3014042090", "3014042092"]
for cedula in cedulas:
    try:
        subprocess.run(["python", "fetch_hacienda_datasets.py", "--cedula", cedula], 
                       timeout=120, check=False)
        time.sleep(5)
    except Exception as e:
        print(f"Hacienda {cedula}: {e}")
"""
        ],
        "timeout_seconds": 2700,
        "critical": False,
        "retries": 1,
        "description": "Hacienda procurement details (all institutions)",
    },
    "Nexus": {
        "command": ["python", "fetch_nexus_cases.py"],
        "timeout_seconds": 1200,
        "critical": False,
        "retries": 1,
        "description": "Poder Judicial judicial cases",
    },
    "Contraloria": {
        "command": ["python", "fetch_contraloria_reports.py"],
        "timeout_seconds": 900,
        "critical": False,
        "retries": 1,
        "description": "Contraloría audit reports",
    },
    "Imports": {
        "command": ["python", "import_sicop_exports.py", "--cedula", "3014042058"],
        "timeout_seconds": 600,
        "critical": False,
        "retries": 1,
        "description": "Import verified SICOP exports (if available)",
    },
}


def run_command(command, timeout_seconds, retries=1):
    """Execute a command with retries."""
    for attempt in range(1, retries + 1):
        try:
            log.info(f"  Executing (attempt {attempt}/{retries}): {' '.join(command[:2])}")
            result = subprocess.run(
                command,
                cwd=PROJECT_DIR,
                capture_output=True,
                text=True,
                timeout=timeout_seconds,
            )
            
            if result.returncode == 0:
                log.info(f"  ✓ Success")
                return True, None
            else:
                error = result.stderr or result.stdout or "Unknown error"
                log.warning(f"  ✗ Failed (exit code {result.returncode})")
                if attempt < retries:
                    log.info(f"  Retrying in 60 seconds...")
                    import time
                    time.sleep(60)
                    continue
                return False, error
        
        except subprocess.TimeoutExpired:
            log.error(f"  ✗ Timeout after {timeout_seconds} seconds")
            if attempt < retries:
                log.info(f"  Retrying in 60 seconds...")
                import time
                time.sleep(60)
            else:
                return False, f"Timeout after {timeout_seconds}s"
        
        except Exception as e:
            log.error(f"  ✗ Error: {e}")
            return False, str(e)
    
    return False, "Max retries exceeded"


def run_refresh(source_filter=None, dry_run=False, skip_validate=False):
    """Run the refresh workflow."""
    start_time = datetime.now()
    
    print("\n" + "=" * 80)
    print("LOCAL DATA REFRESH SIMULATION")
    print("=" * 80)
    print(f"Start time: {start_time.strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Project directory: {PROJECT_DIR}")
    print(f"Data directory: {DATA_DIR}")
    
    if dry_run:
        print("\n[DRY RUN MODE] - Commands will be shown but not executed\n")
    
    # Filter tasks if source specified
    tasks = REFRESH_TASKS
    if source_filter:
        tasks = {k: v for k, v in tasks.items() if source_filter.lower() in k.lower()}
        if not tasks:
            log.error(f"No tasks found matching '{source_filter}'")
            return False
    
    print(f"\nTasks to run ({len(tasks)}):")
    for name, config in tasks.items():
        status = "CRITICAL" if config["critical"] else "optional"
        print(f"  {name:20s} - {config['description']:50s} ({status})")
    
    # Run tasks
    print("\n" + "-" * 80)
    results = {}
    failed_critical = False
    
    for name, config in tasks.items():
        print(f"\n{name}")
        print("-" * 40)
        
        if dry_run:
            cmd_str = " ".join(config["command"])
            print(f"  Would run: {cmd_str}")
            print(f"  Timeout: {config['timeout_seconds']}s")
            print(f"  Retries: {config['retries']}")
            results[name] = {"success": True, "dry_run": True}
        else:
            success, error = run_command(
                config["command"],
                config["timeout_seconds"],
                config["retries"],
            )
            results[name] = {"success": success, "error": error, "critical": config["critical"]}
            
            if not success and config["critical"]:
                failed_critical = True
                log.error(f"Critical task failed: {name}")
    
    # Validate (unless skipped)
    if not dry_run and not skip_validate:
        print(f"\nValidation")
        print("-" * 40)
        success, error = run_command(
            ["python", "validate_refresh.py", "--hours-ago", "2"],
            600,
            1,
        )
        results["Validation"] = {"success": success, "error": error}
    
    # Check for changes
    if not dry_run:
        print(f"\nData changes check")
        print("-" * 40)
        try:
            result = subprocess.run(
                ["git", "diff", "--stat", "data/"],
                cwd=PROJECT_DIR,
                capture_output=True,
                text=True,
                timeout=30,
            )
            if result.stdout:
                print("Changes detected:")
                for line in result.stdout.strip().split("\n")[:10]:
                    print(f"  {line}")
                has_changes = True
            else:
                print("No changes detected in data/")
                has_changes = False
        except Exception as e:
            print(f"Could not check for changes: {e}")
            has_changes = False
    
    # Summary
    print("\n" + "=" * 80)
    print("SUMMARY")
    print("=" * 80)
    
    total = len(results)
    successful = sum(1 for r in results.values() if r.get("success"))
    
    for name, result in results.items():
        status_icon = "✓" if result.get("success") else "✗"
        status = "PASS" if result.get("success") else "FAIL"
        critical = "CRITICAL" if result.get("critical") else ""
        print(f"  {status_icon} {name:20s} {status:10s} {critical}")
        if result.get("error"):
            print(f"      Error: {result['error'][:60]}")
    
    print("-" * 80)
    print(f"Results: {successful}/{total} tasks successful")
    
    if dry_run:
        print("Status: DRY RUN (no actual execution)")
    elif failed_critical:
        print("Status: ⚠️ FAILED (critical task failed)")
    elif successful == total:
        print("Status: ✓ SUCCESS")
    else:
        print("Status: ⚠️ PARTIAL (some optional tasks failed)")
    
    end_time = datetime.now()
    duration = (end_time - start_time).total_seconds() / 60
    print(f"Duration: {duration:.1f} minutes")
    print(f"End time: {end_time.strftime('%Y-%m-%d %H:%M:%S')}")
    
    if not dry_run and has_changes:
        print("\nNext step: Review data changes with 'git diff data/'")
        print("           Then: git add -A data/ && git commit -m '...'")
        print("           Then: git push (auto-triggers Streamlit deployment)")
    
    print("=" * 80 + "\n")
    
    return not failed_critical


def main():
    parser = argparse.ArgumentParser(
        description="Run data refresh locally (simulating GitHub Actions)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--source",
        help="Run only this source (e.g., SICOP, CGR, Hacienda, Nexus, Contraloria)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would run without executing",
    )
    parser.add_argument(
        "--no-validate",
        action="store_true",
        help="Skip validation step",
    )
    
    args = parser.parse_args()
    
    success = run_refresh(
        source_filter=args.source,
        dry_run=args.dry_run,
        skip_validate=args.no_validate,
    )
    
    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
