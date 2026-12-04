"""Run the offline mutual-fund ETL, analytics, dashboard, and report pipeline."""

from __future__ import annotations

import argparse
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parent


def run_step(label: str, script: Path, *args: str) -> None:
    """Run one project script and stop immediately if it returns an error."""
    command = [sys.executable, str(script), *args]
    print(f"\n=== {label} ===", flush=True)
    subprocess.run(command, cwd=ROOT, check=True)


def main() -> None:
    """Execute each reproducible pipeline stage in dependency order."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--with-live-nav",
        action="store_true",
        help="refresh the six mfapi.in scheme snapshots before processing (requires network access)",
    )
    args = parser.parse_args()

    run_step("Profile supplied CSV inputs", ROOT / "data_ingestion.py")
    if args.with_live_nav:
        run_step("Fetch current mfapi.in scheme NAV exports", ROOT / "live_nav_fetch.py")
    run_step("Clean datasets and load SQLite", ROOT / "day2_pipeline.py")
    run_step("Build EDA notebook and figures", ROOT / "notebooks" / "build_eda_notebook.py")
    run_step("Build fund performance analytics", ROOT / "notebooks" / "build_performance_notebook.py")
    run_step("Build advanced analytics", ROOT / "notebooks" / "build_advanced_notebook.py")
    run_step("Build interactive dashboard", ROOT / "dashboard" / "build_dashboard.py")
    run_step("Build final PDF report", ROOT / "reports" / "build_final_report.py")
    print("\nPipeline completed successfully.", flush=True)


if __name__ == "__main__":
    main()
