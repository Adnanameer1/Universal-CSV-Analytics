"""
load_data.py
-------------
Entry point for getting data INTO the pipeline. Two modes:

1. YOUR OWN CSV:
     python load_data.py --file /path/to/your_sales.csv

   Validates required columns exist, fills in sensible defaults for
   optional columns, and writes a standardized copy to
   data/raw/sales_raw.csv so the rest of the pipeline works unchanged.

2. NO --file GIVEN:
     python load_data.py

   Falls back to generating synthetic demo data (calls generate_data.py).

SAFETY:
- Only reads local files the user explicitly points to; never fetches
  data from the network.
- Validates column presence and types before writing anything.
- Never executes code found inside the CSV (no eval/exec).
"""

import argparse
import shutil
import sys
from pathlib import Path

import pandas as pd

from config import RAW_SALES_PATH, REQUIRED_COLUMNS, OPTIONAL_COLUMNS_DEFAULTS, DEFAULT_COST_RATIO
from logger_utils import get_logger

log = get_logger("load_data")


def load_user_csv(file_path: Path) -> pd.DataFrame:
    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")
    if file_path.suffix.lower() != ".csv":
        raise ValueError(f"Only .csv files are supported, got: {file_path.suffix}")

    try:
        df = pd.read_csv(file_path)
    except Exception as e:
        raise RuntimeError(f"Could not read CSV file: {e}") from e

    if df.empty:
        raise ValueError("The uploaded CSV file is empty.")

    return df


def normalize_column_names(df: pd.DataFrame) -> pd.DataFrame:
    # Make matching case/whitespace-insensitive: "customer id" -> "CustomerID"
    lookup = {c.strip().lower().replace(" ", "").replace("_", ""): c for c in df.columns}
    rename_map = {}
    all_expected = REQUIRED_COLUMNS + list(OPTIONAL_COLUMNS_DEFAULTS.keys())
    for expected in all_expected:
        key = expected.lower()
        if key in lookup:
            rename_map[lookup[key]] = expected
    df = df.rename(columns=rename_map)
    return df


def validate_and_fill(df: pd.DataFrame) -> pd.DataFrame:
    df = normalize_column_names(df)

    missing_required = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing_required:
        raise ValueError(
            f"Your CSV is missing required column(s): {missing_required}. "
            f"Required columns are: {REQUIRED_COLUMNS}"
        )

    # Fill optional columns with sensible defaults if absent
    if "OrderID" not in df.columns:
        df["OrderID"] = [f"ORD{str(i).zfill(6)}" for i in range(1, len(df) + 1)]
        log.info("OrderID column missing — auto-generated sequential order IDs.")

    if "Cost" not in df.columns:
        df["UnitPrice"] = pd.to_numeric(df["UnitPrice"], errors="coerce")
        df["Cost"] = df["UnitPrice"] * DEFAULT_COST_RATIO
        log.info(f"Cost column missing — estimated as {DEFAULT_COST_RATIO*100:.0f}% of UnitPrice.")

    if "DiscountPct" not in df.columns:
        df["DiscountPct"] = OPTIONAL_COLUMNS_DEFAULTS["DiscountPct"]
        log.info("DiscountPct column missing — defaulted to 0.")

    # Basic type validation on required numeric columns
    for col in ["Quantity", "UnitPrice"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df["Date"] = pd.to_datetime(df["Date"], errors="coerce")

    unparseable_dates = df["Date"].isnull().sum()
    if unparseable_dates:
        log.warning(f"{unparseable_dates} rows have unparseable dates — they'll be handled in cleaning.")

    final_cols = REQUIRED_COLUMNS + ["OrderID", "Cost", "DiscountPct"]
    return df[final_cols]


def main():
    parser = argparse.ArgumentParser(description="Load your own CSV or generate synthetic data.")
    parser.add_argument("--file", type=str, default=None, help="Path to your own sales CSV file.")
    args = parser.parse_args()

    try:
        if args.file:
            file_path = Path(args.file).expanduser().resolve()
            log.info(f"Loading your custom CSV: {file_path}")
            df = load_user_csv(file_path)
            log.info(f"Loaded {len(df)} rows, {len(df.columns)} columns.")

            df = validate_and_fill(df)

            RAW_SALES_PATH.parent.mkdir(parents=True, exist_ok=True)
            df.to_csv(RAW_SALES_PATH, index=False)
            log.info(f"Standardized data written -> {RAW_SALES_PATH} ({len(df)} rows)")
            log.info("Your data is now ready for the rest of the pipeline (data_cleaning.py onward).")
        else:
            log.info("No --file given. Falling back to synthetic demo data generation...")
            import generate_data
            generate_data.main()

    except (FileNotFoundError, ValueError, RuntimeError) as e:
        log.error(str(e))
        sys.exit(1)
    except Exception as e:
        log.error(f"Unexpected error loading data: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
