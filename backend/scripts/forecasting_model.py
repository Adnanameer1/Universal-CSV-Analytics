"""
forecasting_model.py
---------------------
Builds a monthly sales revenue forecast using scikit-learn.

Approach:
1. Aggregate daily sales into monthly revenue totals.
2. Engineer lag features (last month, 2 months ago) and a rolling average.
3. Chronological train/test split (last 6 months held out — NOT random,
   since this is time-series data).
4. Train a RandomForestRegressor and evaluate with MAE, RMSE, MAPE.
5. Forecast the next 6 months recursively and export results.

SAFETY:
- Purely numerical, local computation — no external calls, no secrets.
- Guards against too little data to model (raises a clear error instead
  of producing a misleading forecast).
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error

from logger_utils import get_logger

log = get_logger("forecasting_model")

BACKEND_DIR = Path(__file__).resolve().parents[1]
INPUT_PATH = BACKEND_DIR / "data" / "processed" / "sales_features.csv"
OUTPUT_PATH = BACKEND_DIR / "data" / "processed" / "forecast_results.csv"
METRICS_PATH = BACKEND_DIR / "data" / "processed" / "forecast_metrics.csv"

MIN_MONTHS_REQUIRED = 12
TEST_MONTHS = 6
FORECAST_HORIZON = 6


def load_monthly_series(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Feature data not found at {path}. Run feature_engineering.py first.")
    df = pd.read_csv(path, parse_dates=["Date"])
    if df.empty:
        raise ValueError("Feature data file is empty.")

    monthly = (
        df.groupby(df["Date"].dt.to_period("M"))["Revenue"]
        .sum()
        .reset_index()
    )
    monthly["Date"] = monthly["Date"].dt.to_timestamp()
    monthly = monthly.sort_values("Date").reset_index(drop=True)

    if len(monthly) < MIN_MONTHS_REQUIRED:
        raise ValueError(
            f"Not enough monthly data to forecast reliably "
            f"({len(monthly)} months found, need at least {MIN_MONTHS_REQUIRED})."
        )
    return monthly


def add_lag_features(monthly: pd.DataFrame) -> pd.DataFrame:
    monthly = monthly.copy()
    monthly["lag_1"] = monthly["Revenue"].shift(1)
    monthly["lag_2"] = monthly["Revenue"].shift(2)
    monthly["rolling_mean_3"] = monthly["Revenue"].shift(1).rolling(window=3).mean()
    monthly["month_num"] = monthly["Date"].dt.month
    monthly = monthly.dropna().reset_index(drop=True)
    return monthly


def train_test_split_chrono(monthly: pd.DataFrame, test_months: int):
    if len(monthly) <= test_months:
        raise ValueError("Not enough rows after feature engineering to hold out a test set.")
    train = monthly.iloc[:-test_months]
    test = monthly.iloc[-test_months:]
    return train, test


FEATURES = ["lag_1", "lag_2", "rolling_mean_3", "month_num"]
TARGET = "Revenue"


def evaluate_model(y_true, y_pred) -> dict:
    mae = mean_absolute_error(y_true, y_pred)
    rmse = np.sqrt(mean_squared_error(y_true, y_pred))
    mape = np.mean(np.abs((y_true - y_pred) / np.where(y_true == 0, 1, y_true))) * 100
    return {"MAE": round(mae, 2), "RMSE": round(rmse, 2), "MAPE_pct": round(mape, 2)}


def forecast_future(model, monthly: pd.DataFrame, horizon: int) -> pd.DataFrame:
    """Recursively forecast the next `horizon` months using the trained model."""
    history = monthly[["Date", "Revenue"]].copy()
    future_rows = []

    last_date = history["Date"].max()

    for _ in range(horizon):
        recent = history["Revenue"].values
        lag_1 = recent[-1]
        lag_2 = recent[-2]
        rolling_mean_3 = np.mean(recent[-3:])
        next_date = (last_date + pd.offsets.MonthBegin(1))
        month_num = next_date.month

        X_next = pd.DataFrame([{
            "lag_1": lag_1,
            "lag_2": lag_2,
            "rolling_mean_3": rolling_mean_3,
            "month_num": month_num,
        }])
        pred = float(model.predict(X_next)[0])
        pred = max(pred, 0)  # revenue can't be negative

        future_rows.append({"Date": next_date, "Revenue": pred, "Type": "Forecast"})
        history = pd.concat([history, pd.DataFrame([{"Date": next_date, "Revenue": pred}])], ignore_index=True)
        last_date = next_date

    return pd.DataFrame(future_rows)


def main():
    try:
        log.info("Loading and aggregating monthly revenue...")
        monthly = load_monthly_series(INPUT_PATH)
        log.info(f"{len(monthly)} months of data available.")

        log.info("Engineering lag/rolling features...")
        monthly_feat = add_lag_features(monthly)

        log.info("Splitting chronologically (train vs last "
              f"{TEST_MONTHS} months as test)...")
        train, test = train_test_split_chrono(monthly_feat, TEST_MONTHS)

        X_train, y_train = train[FEATURES], train[TARGET]
        X_test, y_test = test[FEATURES], test[TARGET]

        log.info("Training RandomForestRegressor...")
        rf_model = RandomForestRegressor(n_estimators=200, random_state=42)
        rf_model.fit(X_train, y_train)
        rf_preds = rf_model.predict(X_test)
        rf_metrics = evaluate_model(y_test.values, rf_preds)

        log.info("Training LinearRegression (baseline comparison)...")
        lr_model = LinearRegression()
        lr_model.fit(X_train, y_train)
        lr_preds = lr_model.predict(X_test)
        lr_metrics = evaluate_model(y_test.values, lr_preds)

        log.info(f"RandomForest metrics: {rf_metrics}")
        log.info(f"LinearRegression metrics: {lr_metrics}")

        # Pick the better model by RMSE
        best_model, best_name, best_metrics = (
            (rf_model, "RandomForest", rf_metrics)
            if rf_metrics["RMSE"] <= lr_metrics["RMSE"]
            else (lr_model, "LinearRegression", lr_metrics)
        )
        log.info(f"Selected best model: {best_name}")

        # Refit best model on ALL available data before forecasting forward
        X_all, y_all = monthly_feat[FEATURES], monthly_feat[TARGET]
        best_model.fit(X_all, y_all)

        log.info(f"Forecasting next {FORECAST_HORIZON} months...")
        future = forecast_future(best_model, monthly, FORECAST_HORIZON)

        # Combine actuals + forecast for export
        actual_df = monthly.copy()
        actual_df["Type"] = "Actual"
        combined = pd.concat([actual_df, future], ignore_index=True)
        combined.to_csv(OUTPUT_PATH, index=False)
        log.info(f"Forecast results saved -> {OUTPUT_PATH}")

        metrics_df = pd.DataFrame([
            {"Model": "RandomForest", **rf_metrics},
            {"Model": "LinearRegression", **lr_metrics},
            {"Model": "Selected", "MAE": best_metrics["MAE"], "RMSE": best_metrics["RMSE"],
             "MAPE_pct": best_metrics["MAPE_pct"]},
        ])
        metrics_df.to_csv(METRICS_PATH, index=False)
        log.info(f"Metrics saved -> {METRICS_PATH}")

    except (FileNotFoundError, ValueError) as e:
        log.error(str(e))
        sys.exit(1)
    except Exception as e:
        log.error(f"UNEXPECTED ERROR during forecasting: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
