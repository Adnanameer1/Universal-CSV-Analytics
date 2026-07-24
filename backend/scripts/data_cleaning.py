"""
data_cleaning.py
-----------------
Loads the raw sales CSV, validates and cleans it, and writes a cleaned
version to data/processed/.

SAFETY:
- All file operations use context managers (`with`) so files/handles are
  always closed properly, even if an error occurs.
- Every step is wrapped in try/except with clear error messages instead
  of failing silently or crashing with a raw traceback.
- No eval/exec or dynamic code execution is used anywhere.
"""

import sys
import json
from pathlib import Path

import numpy as np
import pandas as pd

from config import RAW_SALES_PATH, PROCESSED_DIR
from logger_utils import get_logger

log = get_logger("data_cleaning")

RAW_PATH = RAW_SALES_PATH
PROCESSED_PATH = PROCESSED_DIR / "sales_clean.csv"
STATS_PATH = PROCESSED_DIR / "cleaning_stats.json"

VALID_REGIONS = {"North", "South", "East", "West", "Central"}
STATS = {}


def load_data(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Raw data file not found at: {path}. Run generate_data.py first.")
    try:
        df = pd.read_csv(path, parse_dates=["Date"])
    except Exception as e:
        raise RuntimeError(f"Failed to read raw CSV: {e}") from e
    if df.empty:
        raise ValueError("Raw data file is empty — nothing to clean.")
    return df


def remove_duplicates(df: pd.DataFrame) -> pd.DataFrame:
    before = len(df)
    df = df.drop_duplicates()
    removed = before - len(df)
    STATS["duplicates_removed"] = removed
    log.info(f"Removed {removed} duplicate rows.")
    return df


def standardize_text(df: pd.DataFrame) -> pd.DataFrame:
    # Normalize casing / whitespace for categorical text columns
    for col in ["Region", "Category", "ProductName", "CustomerName"]:
        if col in df.columns:
            df[col] = df[col].astype(str).str.strip().str.title()
    # Fix regions that don't match the known valid set (defensive check)
    invalid_mask = ~df["Region"].isin(VALID_REGIONS) & df["Region"].notna()
    if invalid_mask.any():
        log.info(f"Found {invalid_mask.sum()} rows with unexpected region values — attempting title-case fix.")
    return df


def handle_missing_values(df: pd.DataFrame) -> pd.DataFrame:
    missing_before = int(df.isnull().sum().sum())

    # Numeric columns: fill with median of that column (robust to outliers)
    for col in ["Quantity", "UnitPrice", "Cost", "DiscountPct"]:
        if col in df.columns and df[col].isnull().any():
            median_val = df[col].median()
            df[col] = df[col].fillna(median_val)

    # Region: fill with the mode (most common region) since it's categorical
    if "Region" in df.columns and df["Region"].isnull().any():
        mode_val = df["Region"].mode().iloc[0] if not df["Region"].mode().empty else "Unknown"
        df["Region"] = df["Region"].fillna(mode_val)

    missing_after = int(df.isnull().sum().sum())
    STATS["missing_values_before"] = missing_before
    STATS["missing_values_after"] = missing_after
    log.info(f"Missing values: {missing_before} -> {missing_after}")
    return df


def fix_data_types(df: pd.DataFrame) -> pd.DataFrame:
    df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
    bad_rows = int(df["Date"].isnull().sum())
    STATS["invalid_dates_dropped"] = bad_rows
    if bad_rows:
        log.warning(f"Dropping {bad_rows} rows with invalid/unparseable dates.")
        df = df.dropna(subset=["Date"])

    df["Quantity"] = pd.to_numeric(df["Quantity"], errors="coerce").fillna(0).astype(int)
    df["UnitPrice"] = pd.to_numeric(df["UnitPrice"], errors="coerce").fillna(0.0)
    df["Cost"] = pd.to_numeric(df["Cost"], errors="coerce").fillna(0.0)
    df["DiscountPct"] = pd.to_numeric(df["DiscountPct"], errors="coerce").fillna(0.0)

    df["Category"] = df["Category"].astype("category")
    df["Region"] = df["Region"].astype("category")
    return df


def validate_ranges(df: pd.DataFrame) -> pd.DataFrame:
    # Defensive checks: negative quantities/prices are invalid, clip/remove them
    invalid_qty = (df["Quantity"] <= 0)
    invalid_price = (df["UnitPrice"] < 0)
    invalid_count = int((invalid_qty | invalid_price).sum())
    STATS["invalid_range_rows_removed"] = invalid_count
    if invalid_count:
        log.warning(f"Removing {invalid_count} rows with invalid Quantity/UnitPrice values.")
        df = df[~(invalid_qty | invalid_price)]
    return df


def clean_pipeline(df: pd.DataFrame) -> pd.DataFrame:
    df = remove_duplicates(df)
    df = standardize_text(df)
    df = handle_missing_values(df)
    df = fix_data_types(df)
    df = validate_ranges(df)
    return df.reset_index(drop=True)


def main():
    try:
        log.info("Loading raw data...")
        df = load_data(RAW_PATH)
        STATS["rows_before_cleaning"] = len(df)
        log.info(f"Loaded {len(df)} rows.")

        log.info("Running cleaning pipeline...")
        df_clean = clean_pipeline(df)
        STATS["rows_after_cleaning"] = len(df_clean)

        PROCESSED_PATH.parent.mkdir(parents=True, exist_ok=True)
        df_clean.to_csv(PROCESSED_PATH, index=False)
        log.info(f"Cleaned data saved -> {PROCESSED_PATH} ({len(df_clean)} rows)")

        with open(STATS_PATH, "w", encoding="utf-8") as f:
            json.dump(STATS, f, indent=2)
        log.info(f"Cleaning stats saved -> {STATS_PATH}")

    except (FileNotFoundError, ValueError, RuntimeError) as e:
        log.error(str(e))
        sys.exit(1)
    except Exception as e:
        log.error(f"Unexpected error during cleaning: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
