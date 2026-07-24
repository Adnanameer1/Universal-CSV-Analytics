"""
config.py
---------
Central configuration for the entire pipeline. Change settings here
instead of editing individual scripts.
"""

from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]

# ---- Data paths ----
RAW_DIR = BACKEND_DIR / "data" / "raw"
PROCESSED_DIR = BACKEND_DIR / "data" / "processed"
RAW_SALES_PATH = RAW_DIR / "sales_raw.csv"

# ---- Custom CSV upload ----
# To use YOUR OWN data instead of synthetic data:
#   1. Put your CSV file anywhere (e.g. backend/data/raw/my_data.csv)
#   2. Run: python load_data.py --file /path/to/my_data.csv
#   3. The rest of the pipeline (cleaning, features, SQL, forecast, excel)
#      runs unchanged, since load_data.py standardizes your file into
#      the same RAW_SALES_PATH format.
#
# Required columns in your CSV (case-insensitive, order doesn't matter):
#   Date, CustomerID, CustomerName, Region, ProductID, ProductName,
#   Category, Quantity, UnitPrice
#
# Optional columns (sensible defaults are used if missing):
#   OrderID       -> auto-generated row index if missing
#   Cost          -> estimated as 65% of UnitPrice if missing
#   DiscountPct   -> defaults to 0 if missing

REQUIRED_COLUMNS = [
    "Date", "CustomerID", "CustomerName", "Region",
    "ProductID", "ProductName", "Category", "Quantity", "UnitPrice",
]
OPTIONAL_COLUMNS_DEFAULTS = {
    "OrderID": None,          # auto-generated
    "Cost": None,             # estimated from UnitPrice
    "DiscountPct": 0.0,
}
DEFAULT_COST_RATIO = 0.65  # used only if Cost column is missing

# ---- Synthetic data generation (used only if no custom CSV is provided) ----
SYNTHETIC_NUM_ROWS = 5000
SYNTHETIC_START_DATE = "2023-01-01"
SYNTHETIC_END_DATE = "2025-12-31"
RANDOM_SEED = 42

# ---- Forecasting ----
MIN_MONTHS_REQUIRED = 12
TEST_MONTHS = 6
FORECAST_HORIZON = 6

# ---- Anomaly detection ----
ANOMALY_STD_THRESHOLD = 2.0  # months beyond N standard deviations from rolling mean are flagged

# ---- Logging ----
LOG_DIR = BACKEND_DIR / "reports" / "logs"
LOG_LEVEL = "INFO"
