"""
test_forecasting.py
---------------------
Basic unit tests for forecasting_model.py logic.
Run with: pytest tests/
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from forecasting_model import add_lag_features, evaluate_model, train_test_split_chrono


def make_monthly(n=15):
    dates = pd.date_range("2023-01-01", periods=n, freq="MS")
    revenue = np.linspace(1000, 2000, n) + np.random.RandomState(0).normal(0, 20, n)
    return pd.DataFrame({"Date": dates, "Revenue": revenue})


def test_add_lag_features_creates_expected_columns():
    monthly = make_monthly()
    result = add_lag_features(monthly)
    for col in ["lag_1", "lag_2", "rolling_mean_3", "month_num"]:
        assert col in result.columns
    assert result.isnull().sum().sum() == 0  # dropna should remove all NaNs


def test_train_test_split_is_chronological():
    monthly = make_monthly()
    feat = add_lag_features(monthly)
    train, test = train_test_split_chrono(feat, test_months=3)
    assert len(test) == 3
    assert train["Date"].max() < test["Date"].min()


def test_train_test_split_raises_on_too_few_rows():
    monthly = make_monthly(n=4)
    feat = add_lag_features(monthly)  # will likely be very small after dropna
    with pytest.raises(ValueError):
        train_test_split_chrono(feat, test_months=10)


def test_evaluate_model_metrics_are_non_negative():
    y_true = np.array([100, 200, 300])
    y_pred = np.array([110, 190, 320])
    metrics = evaluate_model(y_true, y_pred)
    assert metrics["MAE"] >= 0
    assert metrics["RMSE"] >= 0
    assert metrics["MAPE_pct"] >= 0
