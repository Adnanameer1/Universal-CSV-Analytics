"""
validation_report.py
----------------------
Turns the cleaning_stats.json (written by data_cleaning.py) into a
readable HTML report — how many rows were dropped/fixed and why.

Reads:  data/processed/cleaning_stats.json
Writes: reports/data_validation_report.html
"""

import json
import sys
from pathlib import Path
from datetime import datetime

from config import PROCESSED_DIR, BACKEND_DIR
from logger_utils import get_logger

log = get_logger("validation_report")

STATS_PATH = PROCESSED_DIR / "cleaning_stats.json"
OUTPUT_PATH = BACKEND_DIR / "reports" / "data_validation_report.html"

TEMPLATE = """<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>Data Validation Report</title>
<style>
  body {{ font-family: Arial, sans-serif; background: #F1F3F8; color: #17233D; padding: 40px; }}
  .card {{ background: #fff; border: 1px solid #DCE1EC; border-radius: 8px; padding: 24px; max-width: 640px; margin: auto; }}
  h1 {{ font-size: 22px; margin-bottom: 4px; }}
  .sub {{ color: #6B7688; font-size: 13px; margin-bottom: 24px; }}
  table {{ width: 100%; border-collapse: collapse; }}
  td {{ padding: 10px 4px; border-bottom: 1px solid #DCE1EC; font-size: 14px; }}
  td.val {{ text-align: right; font-family: 'Courier New', monospace; font-weight: bold; }}
  .flag {{ color: #FF6F59; }}
  .ok {{ color: #1F9D74; }}
</style>
</head>
<body>
  <div class="card">
    <h1>Data Validation Report</h1>
    <div class="sub">Generated {timestamp}</div>
    <table>
      <tr><td>Rows before cleaning</td><td class="val">{rows_before_cleaning}</td></tr>
      <tr><td>Rows after cleaning</td><td class="val">{rows_after_cleaning}</td></tr>
      <tr><td>Duplicate rows removed</td><td class="val {dup_class}">{duplicates_removed}</td></tr>
      <tr><td>Missing values (before)</td><td class="val">{missing_values_before}</td></tr>
      <tr><td>Missing values (after)</td><td class="val {missing_class}">{missing_values_after}</td></tr>
      <tr><td>Rows with invalid dates dropped</td><td class="val {date_class}">{invalid_dates_dropped}</td></tr>
      <tr><td>Rows with invalid price/qty removed</td><td class="val {range_class}">{invalid_range_rows_removed}</td></tr>
    </table>
  </div>
</body>
</html>
"""


def main():
    try:
        if not STATS_PATH.exists():
            raise FileNotFoundError(f"Cleaning stats not found at {STATS_PATH}. Run data_cleaning.py first.")

        with open(STATS_PATH, "r", encoding="utf-8") as f:
            stats = json.load(f)

        html = TEMPLATE.format(
            timestamp=datetime.now().strftime("%Y-%m-%d %H:%M"),
            rows_before_cleaning=stats.get("rows_before_cleaning", "N/A"),
            rows_after_cleaning=stats.get("rows_after_cleaning", "N/A"),
            duplicates_removed=stats.get("duplicates_removed", 0),
            dup_class="flag" if stats.get("duplicates_removed", 0) else "ok",
            missing_values_before=stats.get("missing_values_before", 0),
            missing_values_after=stats.get("missing_values_after", 0),
            missing_class="ok" if stats.get("missing_values_after", 0) == 0 else "flag",
            invalid_dates_dropped=stats.get("invalid_dates_dropped", 0),
            date_class="flag" if stats.get("invalid_dates_dropped", 0) else "ok",
            invalid_range_rows_removed=stats.get("invalid_range_rows_removed", 0),
            range_class="flag" if stats.get("invalid_range_rows_removed", 0) else "ok",
        )

        OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
        OUTPUT_PATH.write_text(html, encoding="utf-8")
        log.info(f"Validation report saved -> {OUTPUT_PATH}")

    except FileNotFoundError as e:
        log.error(str(e))
        sys.exit(1)
    except Exception as e:
        log.error(f"Unexpected error building validation report: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
