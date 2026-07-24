"""
test_cleaning.py
------------------
Basic unit tests for data_cleaning.py logic.
Run with: pytest tests/
"""

import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from data_cleaning import remove_duplicates, handle_missing_values, validate_ranges, fix_data_types


def make_df():
    return pd.DataFrame({
        "OrderID": ["O1", "O2", "O2", "O3", "O4"],
        "Date": ["2024-01-01", "2024-01-02", "2024-01-02", "2024-01-03", "not-a-date"],
        "Region": ["North", "South", "South", None, "West"],
        "Category": ["Apparel", "Beauty", "Beauty", "Sports", "Electronics"],
        "Quantity": [2, 3, 3, None, 5],
        "UnitPrice": [10.0, 20.0, 20.0, 15.0, 12.0],
        "Cost": [5.0, 10.0, 10.0, 7.0, 6.0],
        "DiscountPct": [0, 5, 5, None, 10],
    })


def test_remove_duplicates():
    df = make_df()
    result = remove_duplicates(df)
    assert len(result) == 4  # one exact duplicate row removed


def test_handle_missing_values_fills_region_and_numeric():
    df = make_df()
    result = handle_missing_values(df)
    assert result["Region"].isnull().sum() == 0
    assert result["Quantity"].isnull().sum() == 0
    assert result["DiscountPct"].isnull().sum() == 0


def test_validate_ranges_removes_invalid_rows():
    df = make_df()
    df["Quantity"] = df["Quantity"].fillna(1)
    df.loc[1, "Quantity"] = -1       # invalid: non-positive quantity
    df.loc[2, "UnitPrice"] = -5.0    # invalid: negative price
    result = validate_ranges(df)
    assert (result["Quantity"] <= 0).sum() == 0
    assert (result["UnitPrice"] < 0).sum() == 0
    assert len(result) == 3  # two invalid rows removed


def test_fix_data_types_drops_bad_dates():
    df = make_df()
    df["Quantity"] = df["Quantity"].fillna(1)
    df["DiscountPct"] = df["DiscountPct"].fillna(0)
    result = fix_data_types(df)
    assert result["Date"].isnull().sum() == 0
    assert len(result) == 4  # the "not-a-date" row is dropped
