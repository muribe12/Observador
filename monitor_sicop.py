"""
SICOP Availability Monitor + Auto-trigger
==========================================
Polls the SICOP portal at configurable intervals until it's available,
then automatically launches the pipeline for each configured institution.

Features:
  - Exponential backoff when SICOP is down (5 min → 10 → 20 → 40 → max 60 min)
  - Persistent status log: logs/monitor_sicop.log
  - --register-task  → creates a Windows Scheduled Task to run this monitor daily
  - --status         → print last N lines from the monitor log

Usage:
    python monitor_sicop.py                        # default: MEP, check every 5 min
    python monitor_sicop.py --interval 10          # initial check interval in minutes
    python monitor_sicop.py --max-wait 480         # give up after 8 hours (default)
    python monitor_sicop.py --dry-run              # monitor only, don't trigger pipeline
    python monitor_sicop.py --status               # show last 30 log lines and exit
    python monitor_sicop.py --register-task        # create Windows Scheduled Task
    python monitor_sicop.py --cedula 2100042002 --nombre "Ministerio de Educacion Publica"
"""
import sys
import os
import time
import argparse
import logging
import subprocess
import math
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Dict

import requests

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
SICOP_HEALTH_URL = (
    "https://www.sicop.go.cr/moduloPcont/pcont/rp/CE_MOD_DATOSABIERTOSVIEW.jsp"
)
SICOP_PROBE_URL  = "https://www.sicop.go.cr/moduloPcont/servlet/cont/rp/CE_DA_C_CONTROLLER_CSV.java"

# Probe with 3014042058 in a 30-day window as liveness check
def _probe_params() -> Dict:
    return {
        "cmd": "create",
        "bgnYmdC": (datetime.now() - timedelta(days=30)).strftime("%Y%m%d"),
        "endYmdC": datetime.now().strftime("%Y%m%d"),
        "instCdC": "3014042058",
}

# Exponential backoff: initial_min * 2^failures, capped at MAX_BACKOFF_MIN
MAX_BACKOFF_MIN = 60

DEFAULT_INSTITUTIONS = [
    {"cedula": "2100042002", "nombre": "Ministerio de Educacion Publica"},
]

PIPELINE_SCRIPT = Path(__file__).parent / "pipeline.py"
PYTHON_BIN = Path(sys.executable)

log_dir = Path(__file__).parent / "logs"
log_dir.mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(log_dir / "monitor_sicop.log", encoding="utf-8"),
    ],
)
log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def check_sicop_health(session: requests.Session) -> tuple[bool, str]:
    """Returns (is_healthy, detail_message)."""
    try:
        # Step 1: main portal page
        resp = session.get(SICOP_HEALTH_URL, timeout=20)
        if resp.status_code >= 500:
            return False, f"HTTP {resp.status_code} on portal page"

        # Step 2: probe API (expect non-empty response when healthy)
        resp2 = session.post(SICOP_PROBE_URL, data=_probe_params(), timeout=30)
        if resp2.status_code >= 500:
            return False, f"HTTP {resp2.status_code} on API probe"

        text = resp2.text.strip()
        if text and text.endswith(".zip"):
            return True, f"API responding — file: {text[:60]}"

        # Portal OK but API empty → consider healthy (no data in window, not an error)
        if resp.status_code < 400:
            return True, "Portal OK (API returned empty — no data in probe window)"

        return False, "Portal and API both unavailable"

    except requests.Timeout:
        return False, "Request timed out"
    except requests.RequestException as exc:
        return False, str(exc)


def run_pipeline(cedula: str, nombre: str, start_date: str, dry_run: bool) -> bool:
    """Spawn pipeline.py as subprocess and wait for completion."""
    cmd = [
        str(PYTHON_BIN),
        str(PIPELINE_SCRIPT),
        "--cedula", cedula,
        "--nombre", nombre,
        "--start-date", start_date,
    ]
    log.info("Launching pipeline: %s", " ".join(cmd))

    if dry_run:
        log.info("  [DRY RUN] skipping actual execution")
        return True

    try:
        result = subprocess.run(cmd, capture_output=False, timeout=7200)
        success = result.returncode == 0
        log.info("Pipeline for %s (%s) finished with code %d",
                 nombre, cedula, result.returncode)
        return success
    except subprocess.TimeoutExpired:
        log.error("Pipeline for %s timed out after 2 hours", nombre)
        return False
    except Exception as exc:
        log.error("Pipeline for %s failed to start: %s", nombre, exc)
        return False


# ---------------------------------------------------------------------------
# Windows Task Scheduler registration
# ---------------------------------------------------------------------------
def register_windows_task(python_bin: Path, script: Path, interval_min: int):
    """Register a Windows Scheduled Task that runs this monitor daily at 07:00.

    Writes a .ps1 helper and tries to elevate via Start-Process -Verb RunAs.
    Falls back to printing manual instructions if elevation is denied.
    """
    task_name = "SICOP_MEP_Monitor"
    ps_lines = [
        f'$action  = New-ScheduledTaskAction -Execute \'{python_bin}\' -Argument \'"{script}" --max-wait 480\'',
        '$trigger  = New-ScheduledTaskTrigger -Daily -At 07:00',
        '$settings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit (New-TimeSpan -Hours 10) -StartWhenAvailable $true',
        f'Register-ScheduledTask -TaskName "{task_name}" -Action $action -Trigger $trigger -Settings $settings -RunLevel Highest -Force',
        f'Write-Host "Task {task_name} registered OK"',
    ]
    ps_content = "\r\n".join(ps_lines)

    # Write helper script
    ps_file = script.parent / "register_task_admin.ps1"
    ps_file.write_text(ps_content, encoding="utf-8")
    log.info("Helper script written: %s", ps_file)

    # Try auto-elevation via Start-Process -Verb RunAs
    elevate_cmd = [
        "powershell", "-NoProfile", "-Command",
        f'Start-Process powershell -ArgumentList \'-NoProfile -ExecutionPolicy Bypass -File "{ps_file}"\' -Verb RunAs -Wait',
    ]
    log.info("Attempting elevated registration (UAC prompt may appear)...")
    try:
        result = subprocess.run(elevate_cmd, capture_output=True, text=True, timeout=60)
        if result.returncode == 0:
            log.info("✅ Task '%s' registered. Runs daily at 07:00.", task_name)
            log.info("   View  : schtasks /Query /TN %s /FO LIST /V", task_name)
            log.info("   Delete: schtasks /Delete /TN %s /F", task_name)
            log.info("   Run now: schtasks /Run /TN %s", task_name)
            return
    except Exception as exc:
        log.warning("Auto-elevation failed: %s", exc)

    # Fallback: manual instructions
    log.warning("Auto-elevation was blocked or cancelled.")
    log.info("=" * 60)
    log.info("MANUAL REGISTRATION — run ONE of these as Administrator:")
    log.info("")
    log.info("Option A (PowerShell Admin):")
    log.info("  powershell -ExecutionPolicy Bypass -File \"%s\"", ps_file)
    log.info("")
    log.info("Option B (inline):")
    for line in ps_lines:
        log.info("  %s", line)
    log.info("=" * 60)


# ---------------------------------------------------------------------------
# Main monitor loop
# ---------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(
        description="Monitor SICOP availability and auto-trigger pipeline",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--interval",   type=int, default=5,
                        help="Initial check interval in minutes, doubles on failure up to 60 min (default: 5)")
    parser.add_argument("--max-wait",   type=int, default=480,
                        help="Max total wait in minutes before giving up (default: 480 = 8 h)")
    parser.add_argument("--cedula",     type=str, default=None,
                        help="Single institution cedula. Default: all in DEFAULT_INSTITUTIONS")
    parser.add_argument("--nombre",     type=str, default=None,
                        help="Institution name (required when --cedula is specified)")
    parser.add_argument("--start-date", type=str, default="01/01/2020",
                        help="Pipeline start date DD/MM/YYYY (default: 01/01/2020)")
    parser.add_argument("--dry-run",    action="store_true",
                        help="Monitor only; don't trigger pipeline when SICOP recovers")
    parser.add_argument("--status",     action="store_true",
                        help="Print last 30 lines of monitor log and exit")
    parser.add_argument("--register-task", action="store_true",
                        help="Register a Windows Scheduled Task (runs daily at 07:00) and exit")
    args = parser.parse_args()

    # --status: print log tail and exit
    if args.status:
        log_path = log_dir / "monitor_sicop.log"
        if log_path.exists():
            lines = log_path.read_text(encoding="utf-8").splitlines()
            print("\n".join(lines[-30:]))
        else:
            print("No log file found yet.")
        sys.exit(0)

    # --register-task: install scheduled task and exit
    if args.register_task:
        register_windows_task(PYTHON_BIN, Path(__file__), args.interval)
        sys.exit(0)

    # Build institution list
    if args.cedula:
        if not args.nombre:
            parser.error("--nombre is required when --cedula is specified")
        institutions: List[Dict] = [{"cedula": args.cedula, "nombre": args.nombre}]
    else:
        institutions = DEFAULT_INSTITUTIONS

    deadline       = datetime.now() + timedelta(minutes=args.max_wait)
    consecutive_fails = 0

    session = requests.Session()
    session.headers.update({
        "User-Agent": "SICOP-Monitor/1.0",
        "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
        "Accept-Language": "es-CR,es;q=0.9",
    })

    log.info("=" * 70)
    log.info("SICOP AVAILABILITY MONITOR")
    log.info("  Initial interval   : %d min (doubles on failure, max %d min)",
             args.interval, MAX_BACKOFF_MIN)
    log.info("  Max wait           : %d minutes", args.max_wait)
    log.info("  Dry run            : %s", args.dry_run)
    log.info("  Institutions       : %s", [i["cedula"] for i in institutions])
    log.info("=" * 70)

    attempt = 0
    while datetime.now() < deadline:
        attempt += 1
        log.info("Check #%d — %s", attempt, datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

        is_healthy, detail = check_sicop_health(session)

        if is_healthy:
            log.info("✅ SICOP is AVAILABLE — %s", detail)
            consecutive_fails = 0

            if args.dry_run:
                log.info("[DRY RUN] Would trigger pipelines. Exiting.")
                sys.exit(0)

            log.info("Triggering pipeline(s)...")
            all_ok = True
            for inst in institutions:
                ok = run_pipeline(
                    cedula=inst["cedula"],
                    nombre=inst["nombre"],
                    start_date=args.start_date,
                    dry_run=False,
                )
                all_ok = all_ok and ok

            status = "completed successfully" if all_ok else "completed with errors"
            log.info("All pipelines %s. Monitor exiting.", status)
            sys.exit(0 if all_ok else 1)

        else:
            consecutive_fails += 1
            # Exponential backoff: interval * 2^(fails-1), capped at MAX_BACKOFF_MIN
            wait_min = min(args.interval * (2 ** (consecutive_fails - 1)), MAX_BACKOFF_MIN)
            remaining = int((deadline - datetime.now()).total_seconds() / 60)
            log.warning(
                "⚠️  SICOP unavailable (fail #%d): %s",
                consecutive_fails, detail,
            )
            log.warning(
                "   Next check in %d min | ≈%d min until deadline",
                wait_min, remaining,
            )
            time.sleep(wait_min * 60)

    log.error("❌ SICOP did not recover within %d minutes. Giving up.", args.max_wait)
    sys.exit(2)


if __name__ == "__main__":
    main()
