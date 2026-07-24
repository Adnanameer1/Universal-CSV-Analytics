"""
feature_engineering.py
-----------------------
Adds business-relevant features to the cleaned dataset:
- Revenue, Profit, Profit Margin
- Date parts (Year, Month, Quarter, MonthName)
- Customer-level RFM (Recency, Frequency, Monetary) segments

Reads:  data/processed/sales_clean.csv
Writes: data/processed/sales_features.csv
        data/processed/customer_rfm.csv
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

from logger_utils import get_logger

log = get_logger("feature_engineering")

PROCESSED_DIR = Path(__file__).resolve().parents[1] / "data" / "processed"
INPUT_PATH = PROCESSED_DIR / "sales_clean.csv"
OUTPUT_SALES_PATH = PROCESSED_DIR / "sales_features.csv"
OUTPUT_RFM_PATH = PROCESSED_DIR / "customer_rfm.csv"


def load_clean_data(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Cleaned data not found at {path}. Run data_cleaning.py first.")
    df = pd.read_csv(path, parse_dates=["Date"])
    if df.empty:
        raise ValueError("Cleaned data file is empty.")
    return df


def add_revenue_profit(df: pd.DataFrame) -> pd.DataFrame:
    df["GrossAmount"] = df["Quantity"] * df["UnitPrice"]
    df["DiscountAmount"] = df["GrossAmount"] * (df["DiscountPct"] / 100.0)
    df["Revenue"] = df["GrossAmount"] - df["DiscountAmount"]
    df["TotalCost"] = df["Quantity"] * df["Cost"]
    df["Profit"] = df["Revenue"] - df["TotalCost"]
    df["ProfitMarginPct"] = np.where(
        df["Revenue"] > 0, (df["Profit"] / df["Revenue"]) * 100, 0
    )
    return df


def add_date_parts(df: pd.DataFrame) -> pd.DataFrame:
    df["Year"] = df["Date"].dt.year
    df["Month"] = df["Date"].dt.month
    df["MonthName"] = df["Date"].dt.strftime("%b")
    df["Quarter"] = df["Date"].dt.quarter
    df["YearMonth"] = df["Date"].dt.to_period("M").astype(str)
    df["DayOfWeek"] = df["Date"].dt.day_name()
    return df


def build_rfm(df: pd.DataFrame) -> pd.DataFrame:
    snapshot_date = df["Date"].max() + pd.Timedelta(days=1)

    rfm = df.groupby("CustomerID").agg(
        CustomerName=("CustomerName", "first"),
        Region=("Region", "first"),
        Recency=("Date", lambda x: (snapshot_date - x.max()).days),
        Frequency=("OrderID", "nunique"),
        Monetary=("Revenue", "sum"),
    ).reset_index()

    # Score each dimension 1-4 using quartiles (4 = best)
    rfm["R_Score"] = pd.qcut(rfm["Recency"], 4, labels=[4, 3, 2, 1]).astype(int)
    rfm["F_Score"] = pd.qcut(rfm["Frequency"].rank(method="first"), 4, labels=[1, 2, 3, 4]).astype(int)
    rfm["M_Score"] = pd.qcut(rfm["Monetary"], 4, labels=[1, 2, 3, 4]).astype(int)
    rfm["RFM_Score"] = rfm["R_Score"] + rfm["F_Score"] + rfm["M_Score"]

    def segment(row):
        if row["RFM_Score"] >= 10:
            return "High-Value"
        elif row["RFM_Score"] >= 7:
            return "Loyal"
        elif row["RFM_Score"] >= 5:
            return "At-Risk"
        else:
            return "Low-Value"

    rfm["Segment"] = rfm.apply(segment, axis=1)
    return rfm


def main():
    try:
        log.info("Loading cleaned data...")
        df = load_clean_data(INPUT_PATH)

        log.info("Adding revenue/profit features...")
        df = add_revenue_profit(df)

        log.info("Adding date-part features...")
        df = add_date_parts(df)

        df.to_csv(OUTPUT_SALES_PATH, index=False)
        log.info(f"Feature-enriched sales data saved -> {OUTPUT_SALES_PATH}")

        log.info("Building customer RFM segmentation...")
        rfm = build_rfm(df)
        rfm.to_csv(OUTPUT_RFM_PATH, index=False)
        log.info(f"Customer RFM data saved -> {OUTPUT_RFM_PATH}")

    except (FileNotFoundError, ValueError) as e:
        log.error(str(e))
        sys.exit(1)
    except Exception as e:
        log.error(f"UNEXPECTED ERROR during feature engineering: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
