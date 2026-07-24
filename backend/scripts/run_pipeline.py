"""
run_pipeline.py
-----------------
Runs the ENTIRE pipeline in one command, in the correct order:

  load_data -> data_cleaning -> feature_engineering -> sql_analysis
  -> forecasting_model -> anomaly_detection -> validation_report
  -> final_summary

Usage:
  python run_pipeline.py                        # synthetic demo data
  python run_pipeline.py --file my_sales.csv     # your own data

Each step is wrapped so that if one step fails, you get a clear message
telling you exactly which step failed, instead of a silent crash.
"""

import argparse
import subprocess
import sys
from pathlib import Path

from logger_utils import get_logger

log = get_logger("run_pipeline")

SCRIPT_DIR = Path(__file__).resolve().parent
EXCEL_DIR = SCRIPT_DIR.parent / "excel"

STEPS = [
    ("Load data", "load_data.py", SCRIPT_DIR),
    ("Clean data", "data_cleaning.py", SCRIPT_DIR),
    ("Feature engineering", "feature_engineering.py", SCRIPT_DIR),
    ("SQL analysis", "sql_analysis.py", SCRIPT_DIR),
    ("Forecasting model", "forecasting_model.py", SCRIPT_DIR),
    ("Segment forecasting (region/category/product)", "segment_forecasting.py", SCRIPT_DIR),
    ("Anomaly detection", "anomaly_detection.py", SCRIPT_DIR),
    ("Excel report", "generate_excel.py", EXCEL_DIR),
    ("Validation report", "validation_report.py", SCRIPT_DIR),
    ("Final summary", "final_summary.py", SCRIPT_DIR),
]


def run_step(label: str, script: str, cwd: Path, extra_args=None) -> bool:
    log.info(f"--- {label} ---")
    cmd = [sys.executable, script] + (extra_args or [])
    result = subprocess.run(cmd, cwd=str(cwd))
    if result.returncode != 0:
        log.error(f"Step failed: {label} (exit code {result.returncode})")
        return False
    return True


def main():
    parser = argparse.ArgumentParser(description="Run the full retail analytics pipeline.")
    parser.add_argument("--file", type=str, default=None, help="Path to your own sales CSV (optional).")
    args = parser.parse_args()

    log.info("Starting Retail Sales Analytics pipeline...")

    for label, script, cwd in STEPS:
        extra_args = ["--file", args.file] if (script == "load_data.py" and args.file) else None
        success = run_step(label, script, cwd, extra_args)
        if not success:
            log.error("Pipeline stopped due to the above error. Fix it and re-run.")
            sys.exit(1)

    log.info("Pipeline completed successfully. See reports/final_summary.txt for the results.")


if __name__ == "__main__":
    main()
