"""
Universal CSV Analytics Helpers
- Accepts arbitrary CSV uploads
- Detects date, numeric, categorical and likely metric columns
- Cleans duplicates/missing values
- Produces generic KPIs and time-series data
"""

from __future__ import annotations
import io
import re
from typing import Any
import pandas as pd

DATE_HINTS = ("date", "time", "timestamp", "day", "month", "year")
METRIC_HINTS = ("sales", "revenue", "amount", "price", "profit", "income", "value", "total", "cost")

def read_csv_upload(file_bytes: bytes) -> pd.DataFrame:
    """Read an uploaded CSV with delimiter/encoding fallbacks."""
    last_error = None
    for encoding in ("utf-8-sig", "utf-8", "latin-1"):
        for sep in (None, ",", ";", "\t", "|"):
            try:
                df = pd.read_csv(io.BytesIO(file_bytes), encoding=encoding, sep=sep, engine="python")
                if df.shape[1] >= 1:
                    return df
            except Exception as exc:
                last_error = exc
    raise ValueError(f"Could not read CSV file: {last_error}")

def detect_columns(df: pd.DataFrame) -> dict[str, Any]:
    dates, numeric, categorical = [], [], []
    for col in df.columns:
        series = df[col]
        if pd.api.types.is_numeric_dtype(series):
            numeric.append(col)
            continue
        parsed = pd.to_datetime(series, errors="coerce")
        if parsed.notna().mean() >= 0.7 or any(h in str(col).lower() for h in DATE_HINTS):
            if parsed.notna().mean() >= 0.5:
                dates.append(col)
                continue
        categorical.append(col)

    metrics = [
        c for c in numeric
        if any(h in str(c).lower() for h in METRIC_HINTS)
    ]
    if not metrics:
        metrics = numeric[:3]

    return {
        "date_columns": dates,
        "numeric_columns": numeric,
        "categorical_columns": categorical,
        "metric_columns": metrics,
    }

def clean_dataframe(df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, int]]:
    df = df.copy()
    before = len(df)
    df.columns = [
        re.sub(r"\s+", "_", str(c).strip().lower())
        for c in df.columns
    ]
    df = df.drop_duplicates()
    duplicate_rows_removed = before - len(df)

    for col in df.select_dtypes(include="object").columns:
        df[col] = df[col].replace(r"^\s*$", pd.NA, regex=True)

    missing_before = int(df.isna().sum().sum())
    for col in df.columns:
        if pd.api.types.is_numeric_dtype(df[col]):
            df[col] = df[col].fillna(df[col].median())
        elif pd.api.types.is_datetime64_any_dtype(df[col]):
            continue
        else:
            mode = df[col].mode(dropna=True)
            if not mode.empty:
                df[col] = df[col].fillna(mode.iloc[0])
    missing_after = int(df.isna().sum().sum())

    return df, {
        "duplicate_rows_removed": duplicate_rows_removed,
        "missing_values_filled": missing_before - missing_after,
    }

def build_kpis(df: pd.DataFrame, detected: dict[str, Any]) -> dict[str, Any]:
    kpis = {
        "rows": int(len(df)),
        "columns": int(len(df.columns)),
        "missing_values": int(df.isna().sum().sum()),
        "duplicate_rows": int(df.duplicated().sum()),
    }
    for col in detected["metric_columns"][:3]:
        try:
            kpis[f"{col}_total"] = float(df[col].sum())
            kpis[f"{col}_average"] = float(df[col].mean())
        except Exception:
            pass
    return kpis

def build_time_series(df: pd.DataFrame, detected: dict[str, Any]) -> pd.DataFrame:
    if not detected["date_columns"] or not detected["metric_columns"]:
        return pd.DataFrame()
    date_col = detected["date_columns"][0]
    metric_col = detected["metric_columns"][0]
    tmp = df[[date_col, metric_col]].copy()
    tmp[date_col] = pd.to_datetime(tmp[date_col], errors="coerce")
    tmp[metric_col] = pd.to_numeric(tmp[metric_col], errors="coerce")
    tmp = tmp.dropna()
    if tmp.empty:
        return tmp
    return (
        tmp.set_index(date_col)[metric_col]
        .resample("D")
        .sum()
        .reset_index()
        .rename(columns={metric_col: "value"})
    )
