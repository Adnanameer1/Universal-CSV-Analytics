"""
segment_forecasting.py
------------------------
Extends forecasting_model.py to produce forecasts at THREE more granular
levels, reusing the same lag-feature + RandomForest/LinearRegression
approach:

  1. Region-wise forecast   — each region's own 6-month revenue forecast
  2. Category-wise forecast — each product category's own forecast
  3. Top-product forecast   — the top 5 best-selling products' own forecast

Each segment is modeled independently. If a segment doesn't have enough
monthly history, it's skipped with a clear warning (not a crash).

Reads:  data/processed/sales_features.csv
Writes: data/processed/segment_forecasts.csv
        data/processed/segment_forecast_metrics.csv
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression

from config import PROCESSED_DIR, MIN_MONTHS_REQUIRED, TEST_MONTHS, FORECAST_HORIZON
from logger_utils import get_logger
from forecasting_model import (
    add_lag_features, train_test_split_chrono, evaluate_model,
    forecast_future, FEATURES, TARGET,
)

log = get_logger("segment_forecasting")

INPUT_PATH = PROCESSED_DIR / "sales_features.csv"
OUTPUT_FORECAST_PATH = PROCESSED_DIR / "segment_forecasts.csv"
OUTPUT_METRICS_PATH = PROCESSED_DIR / "segment_forecast_metrics.csv"

TOP_N_PRODUCTS = 5


def monthly_series_for(df: pd.DataFrame, filter_col: str, filter_val: str) -> pd.DataFrame:
    subset = df[df[filter_col] == filter_val]
    monthly = (
        subset.groupby(subset["Date"].dt.to_period("M"))["Revenue"]
        .sum()
        .reset_index()
    )
    monthly["Date"] = monthly["Date"].dt.to_timestamp()
    return monthly.sort_values("Date").reset_index(drop=True)


def forecast_one_segment(monthly: pd.DataFrame, segment_type: str, segment_value: str):
    """Runs the full model-select-and-forecast routine for a single segment.
    Returns (forecast_df, metrics_dict) or (None, None) if skipped."""

    if len(monthly) < MIN_MONTHS_REQUIRED:
        log.warning(
            f"Skipping {segment_type} '{segment_value}': only {len(monthly)} months "
            f"of data (need at least {MIN_MONTHS_REQUIRED})."
        )
        return None, None

    monthly_feat = add_lag_features(monthly)

    try:
        train, test = train_test_split_chrono(monthly_feat, TEST_MONTHS)
    except ValueError as e:
        log.warning(f"Skipping {segment_type} '{segment_value}': {e}")
        return None, None

    X_train, y_train = train[FEATURES], train[TARGET]
    X_test, y_test = test[FEATURES], test[TARGET]

    rf_model = RandomForestRegressor(n_estimators=150, random_state=42)
    rf_model.fit(X_train, y_train)
    rf_metrics = evaluate_model(y_test.values, rf_model.predict(X_test))

    lr_model = LinearRegression()
    lr_model.fit(X_train, y_train)
    lr_metrics = evaluate_model(y_test.values, lr_model.predict(X_test))

    best_model, best_name, best_metrics = (
        (rf_model, "RandomForest", rf_metrics)
        if rf_metrics["RMSE"] <= lr_metrics["RMSE"]
        else (lr_model, "LinearRegression", lr_metrics)
    )

    # Refit on all available data before forecasting forward
    X_all, y_all = monthly_feat[FEATURES], monthly_feat[TARGET]
    best_model.fit(X_all, y_all)

    future = forecast_future(best_model, monthly, FORECAST_HORIZON)

    actual_df = monthly.copy()
    actual_df["Type"] = "Actual"
    combined = pd.concat([actual_df, future], ignore_index=True)
    combined["SegmentType"] = segment_type
    combined["SegmentValue"] = segment_value

    metrics_row = {
        "SegmentType": segment_type,
        "SegmentValue": segment_value,
        "Model": best_name,
        "MAE": best_metrics["MAE"],
        "RMSE": best_metrics["RMSE"],
        "MAPE_pct": best_metrics["MAPE_pct"],
    }
    return combined, metrics_row


def main():
    try:
        if not INPUT_PATH.exists():
            raise FileNotFoundError(f"Feature data not found at {INPUT_PATH}. Run feature_engineering.py first.")

        df = pd.read_csv(INPUT_PATH, parse_dates=["Date"])
        if df.empty:
            raise ValueError("Feature data is empty.")

        all_forecasts = []
        all_metrics = []

        # 1. Region-wise
        log.info("Forecasting per REGION...")
        for region in sorted(df["Region"].dropna().unique()):
            monthly = monthly_series_for(df, "Region", region)
            fc, m = forecast_one_segment(monthly, "Region", region)
            if fc is not None:
                all_forecasts.append(fc)
                all_metrics.append(m)
                log.info(f"  {region}: model={m['Model']} MAPE={m['MAPE_pct']}%")

        # 2. Category-wise
        log.info("Forecasting per CATEGORY...")
        for category in sorted(df["Category"].dropna().unique()):
            monthly = monthly_series_for(df, "Category", category)
            fc, m = forecast_one_segment(monthly, "Category", category)
            if fc is not None:
                all_forecasts.append(fc)
                all_metrics.append(m)
                log.info(f"  {category}: model={m['Model']} MAPE={m['MAPE_pct']}%")

        # 3. Top N products
        log.info(f"Forecasting per TOP {TOP_N_PRODUCTS} PRODUCT...")
        top_products = (
            df.groupby("ProductName")["Revenue"].sum()
            .sort_values(ascending=False)
            .head(TOP_N_PRODUCTS)
            .index.tolist()
        )
        for product in top_products:
            monthly = monthly_series_for(df, "ProductName", product)
            fc, m = forecast_one_segment(monthly, "Product", product)
            if fc is not None:
                all_forecasts.append(fc)
                all_metrics.append(m)
                log.info(f"  {product}: model={m['Model']} MAPE={m['MAPE_pct']}%")

        if not all_forecasts:
            raise ValueError("No segment had enough data to forecast. Nothing to save.")

        forecast_df = pd.concat(all_forecasts, ignore_index=True)
        metrics_df = pd.DataFrame(all_metrics)

        forecast_df.to_csv(OUTPUT_FORECAST_PATH, index=False)
        metrics_df.to_csv(OUTPUT_METRICS_PATH, index=False)

        log.info(f"Segment forecasts saved -> {OUTPUT_FORECAST_PATH} ({len(forecast_df)} rows)")
        log.info(f"Segment forecast metrics saved -> {OUTPUT_METRICS_PATH} ({len(metrics_df)} segments)")

    except (FileNotFoundError, ValueError) as e:
        log.error(str(e))
        sys.exit(1)
    except Exception as e:
        log.error(f"Unexpected error during segment forecasting: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
