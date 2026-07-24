"""
anomaly_detection.py
---------------------
Flags months where revenue deviates unusually from its recent trend
(using a rolling mean/std z-score approach — simple and explainable).

Reads:  data/processed/sales_features.csv
Writes: data/processed/anomalies.csv
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

from config import PROCESSED_DIR, ANOMALY_STD_THRESHOLD
from logger_utils import get_logger

log = get_logger("anomaly_detection")

INPUT_PATH = PROCESSED_DIR / "sales_features.csv"
OUTPUT_PATH = PROCESSED_DIR / "anomalies.csv"

ROLLING_WINDOW = 3


def detect_anomalies(monthly: pd.DataFrame) -> pd.DataFrame:
    monthly = monthly.copy()
    monthly["rolling_mean"] = monthly["Revenue"].rolling(window=ROLLING_WINDOW, min_periods=2).mean()
    monthly["rolling_std"] = monthly["Revenue"].rolling(window=ROLLING_WINDOW, min_periods=2).std()

    monthly["z_score"] = (monthly["Revenue"] - monthly["rolling_mean"]) / monthly["rolling_std"]
    monthly["z_score"] = monthly["z_score"].replace([np.inf, -np.inf], np.nan)

    monthly["is_anomaly"] = monthly["z_score"].abs() > ANOMALY_STD_THRESHOLD
    monthly["anomaly_type"] = np.select(
        [monthly["z_score"] > ANOMALY_STD_THRESHOLD, monthly["z_score"] < -ANOMALY_STD_THRESHOLD],
        ["Spike", "Drop"],
        default="Normal",
    )
    return monthly


def main():
    try:
        if not INPUT_PATH.exists():
            raise FileNotFoundError(f"Feature data not found at {INPUT_PATH}. Run feature_engineering.py first.")

        df = pd.read_csv(INPUT_PATH, parse_dates=["Date"])
        if df.empty:
            raise ValueError("Feature data is empty.")

        monthly = (
            df.groupby(df["Date"].dt.to_period("M"))["Revenue"]
            .sum()
            .reset_index()
        )
        monthly["Date"] = monthly["Date"].dt.to_timestamp()
        monthly = monthly.sort_values("Date").reset_index(drop=True)

        result = detect_anomalies(monthly)
        result.to_csv(OUTPUT_PATH, index=False)

        anomalies = result[result["is_anomaly"]]
        log.info(f"Analyzed {len(result)} months, found {len(anomalies)} anomalies (|z| > {ANOMALY_STD_THRESHOLD}).")
        for _, row in anomalies.iterrows():
            log.warning(
                f"  {row['Date'].strftime('%Y-%m')}: {row['anomaly_type']} "
                f"(Revenue=${row['Revenue']:,.0f}, z-score={row['z_score']:.2f})"
            )
        log.info(f"Full results saved -> {OUTPUT_PATH}")

    except (FileNotFoundError, ValueError) as e:
        log.error(str(e))
        sys.exit(1)
    except Exception as e:
        log.error(f"Unexpected error during anomaly detection: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
