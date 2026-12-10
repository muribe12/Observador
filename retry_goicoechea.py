"""
Auto-retry runner for the SICOP pipeline of a single institution.

Waits for the SICOP open data portal to recover (HTTP 200), then runs the
full pipeline. Repeats every RETRY_MINUTES until the run loads rows > 0
(or MAX_ATTEMPTS is reached). Designed to run unattended in the background.

Usage:
    python retry_goicoechea.py
    python retry_goicoechea.py --cedula 3014042051 --nombre "Municipalidad de Goicoechea"
"""
import argparse
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import requests

BASE_DIR = Path(__file__).resolve().parent
PYTHON = sys.executable
HEALTH_URL = "https://www.sicop.go.cr/moduloPcont/pcont/rp/CE_MOD_DATOSABIERTOSVIEW.jsp"
RETRY_MINUTES = 20
MAX_ATTEMPTS = 72  # ~24 hours at 20-minute intervals
TASK_NAME = "SICOP_Goicoechea_Retry"
DONE_FILE = BASE_DIR / "logs" / "retry_goicoechea.done"


def log(msg: str) -> None:
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"{stamp} - {msg}"
    print(line, flush=True)
    with open(BASE_DIR / "logs" / "retry_runner.log", "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def sicop_is_up() -> bool:
    try:
        resp = requests.get(HEALTH_URL, timeout=30)
        log(f"Health check: HTTP {resp.status_code}")
        return resp.status_code == 200
    except requests.RequestException as exc:
        log(f"Health check failed: {exc}")
        return False


def run_pipeline(cedula: str, nombre: str, start_date: str) -> bool:
    """Run the pipeline; return True if it loaded rows (total > 0)."""
    cmd = [
        PYTHON, str(BASE_DIR / "pipeline.py"),
        "--cedula", cedula,
        "--nombre", nombre,
        "--start-date", start_date,
    ]
    log(f"Running pipeline: {' '.join(cmd)}")
    result = subprocess.run(cmd, capture_output=True, text=True)
    output = result.stdout + result.stderr

    total_rows = None
    for line in output.splitlines():
        if "TOTAL" in line and "rows" in line:
            # e.g. "  TOTAL                                      0 rows"
            parts = line.split()
            for i, token in enumerate(parts):
                if token == "rows" and i > 0:
                    try:
                        total_rows = int(parts[i - 1])
                    except ValueError:
                        pass

    log(f"Pipeline finished (exit {result.returncode}); total rows = {total_rows}")
    return bool(total_rows and total_rows > 0)


def disable_scheduled_task() -> None:
    """Unregister the repeating scheduled task after a successful load."""
    try:
        subprocess.run(
            ["schtasks", "/Delete", "/TN", TASK_NAME, "/F"],
            capture_output=True, text=True,
        )
        log(f"Scheduled task '{TASK_NAME}' unregistered.")
    except Exception as exc:  # noqa: BLE001
        log(f"Could not unregister scheduled task: {exc}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Auto-retry SICOP pipeline until data loads.")
    parser.add_argument("--cedula", default="3014042051")
    parser.add_argument("--nombre", default="Municipalidad de Goicoechea")
    parser.add_argument("--start-date", default="01/01/2020")
    parser.add_argument("--retry-minutes", type=int, default=RETRY_MINUTES)
    parser.add_argument("--max-attempts", type=int, default=MAX_ATTEMPTS)
    parser.add_argument(
        "--once", action="store_true",
        help="Run a single attempt and exit (for use as a repeating scheduled task).",
    )
    args = parser.parse_args()

    (BASE_DIR / "logs").mkdir(exist_ok=True)

    # Single-attempt mode: intended for a repeating Windows scheduled task.
    if args.once:
        if DONE_FILE.exists():
            log("Done sentinel present; data already loaded. Exiting and disabling task.")
            disable_scheduled_task()
            return 0
        log(f"[ONCE] Attempt for {args.nombre} (cedula {args.cedula})")
        if sicop_is_up():
            if run_pipeline(args.cedula, args.nombre, args.start_date):
                DONE_FILE.write_text(datetime.now().isoformat(), encoding="utf-8")
                log("SUCCESS: pipeline loaded data. Writing done sentinel and disabling task.")
                disable_scheduled_task()
                return 0
            log("SICOP responded but pipeline loaded 0 rows; task will retry next interval.")
        else:
            log("SICOP still down; task will retry next interval.")
        return 1

    log("=" * 70)
    log(f"AUTO-RETRY START: {args.nombre} (cedula {args.cedula})")
    log(f"Interval: {args.retry_minutes} min | Max attempts: {args.max_attempts}")
    log("=" * 70)

    for attempt in range(1, args.max_attempts + 1):
        log(f"--- Attempt {attempt}/{args.max_attempts} ---")

        if sicop_is_up():
            loaded = run_pipeline(args.cedula, args.nombre, args.start_date)
            if loaded:
                log("SUCCESS: pipeline loaded data. Stopping retry loop.")
                return 0
            log("SICOP responded but pipeline loaded 0 rows; will retry.")
        else:
            log("SICOP still down; will retry.")

        if attempt < args.max_attempts:
            log(f"Sleeping {args.retry_minutes} minutes before next attempt...")
            time.sleep(args.retry_minutes * 60)

    log("Reached max attempts without loading data. Stopping.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
