"""
final_summary.py
------------------
Reads all the pipeline outputs and PRINTS a clean, readable business
summary to the console — and also saves it as a text file and a JSON
file for programmatic use.

Reads:  data/processed/sales_features.csv, customer_rfm.csv,
        forecast_metrics.csv, forecast_results.csv, anomalies.csv,
        query_results/*.csv
Writes: reports/final_summary.txt
        reports/final_summary.json
"""

import sys
import json
from pathlib import Path
from datetime import datetime

import pandas as pd

from config import PROCESSED_DIR, BACKEND_DIR
from logger_utils import get_logger

log = get_logger("final_summary")

QUERY_DIR = PROCESSED_DIR / "query_results"
TXT_OUTPUT = BACKEND_DIR / "reports" / "final_summary.txt"
JSON_OUTPUT = BACKEND_DIR / "reports" / "final_summary.json"


def safe_read_csv(path: Path, **kwargs) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    try:
        return pd.read_csv(path, **kwargs)
    except Exception:
        return pd.DataFrame()


def build_summary() -> dict:
    sales = safe_read_csv(PROCESSED_DIR / "sales_features.csv")
    rfm = safe_read_csv(PROCESSED_DIR / "customer_rfm.csv")
    metrics = safe_read_csv(PROCESSED_DIR / "forecast_metrics.csv")
    forecast = safe_read_csv(PROCESSED_DIR / "forecast_results.csv")
    anomalies = safe_read_csv(PROCESSED_DIR / "anomalies.csv")
    regional = safe_read_csv(QUERY_DIR / "04_regional_performance.csv")
    top_products = safe_read_csv(QUERY_DIR / "02_top_products.csv")
    underperf = safe_read_csv(QUERY_DIR / "06_underperforming_segments.csv")
    segment_metrics = safe_read_csv(PROCESSED_DIR / "segment_forecast_metrics.csv")
    segment_forecasts = safe_read_csv(PROCESSED_DIR / "segment_forecasts.csv")

    summary = {"generated_at": datetime.now().isoformat()}

    if not sales.empty:
        revenue = sales["Revenue"].sum()
        profit = sales["Profit"].sum()
        margin = (profit / revenue * 100) if revenue else 0
        orders = sales["OrderID"].nunique()
        summary["total_revenue"] = round(float(revenue), 2)
        summary["total_profit"] = round(float(profit), 2)
        summary["profit_margin_pct"] = round(float(margin), 2)
        summary["total_orders"] = int(orders)
        summary["avg_order_value"] = round(float(revenue / orders), 2) if orders else 0

    if not regional.empty:
        top_region = regional.sort_values("TotalRevenue", ascending=False).iloc[0]
        summary["top_region"] = top_region["Region"]
        summary["top_region_revenue"] = round(float(top_region["TotalRevenue"]), 2)

    if not top_products.empty:
        best_product = top_products.sort_values("TotalRevenue", ascending=False).iloc[0]
        summary["top_product"] = best_product["ProductName"]
        summary["top_product_revenue"] = round(float(best_product["TotalRevenue"]), 2)

    if not underperf.empty:
        worst = underperf.sort_values("ProfitMarginPct", ascending=True).iloc[0]
        summary["lowest_margin_segment"] = f"{worst['Region']} / {worst['Category']}"
        summary["lowest_margin_pct"] = round(float(worst["ProfitMarginPct"]), 2)

    if not rfm.empty and "Segment" in rfm.columns:
        summary["customer_segments"] = rfm["Segment"].value_counts().to_dict()

    if not metrics.empty:
        selected = metrics[metrics["Model"] == "Selected"]
        if not selected.empty:
            summary["forecast_model"] = metrics.loc[metrics["Model"] != "Selected", "Model"].iloc[0] \
                if len(metrics) > 1 else "N/A"
            summary["forecast_mae"] = float(selected.iloc[0]["MAE"])
            summary["forecast_rmse"] = float(selected.iloc[0]["RMSE"])
            summary["forecast_mape_pct"] = float(selected.iloc[0]["MAPE_pct"])

    if not forecast.empty and "Type" in forecast.columns:
        future = forecast[forecast["Type"] == "Forecast"]
        if not future.empty:
            summary["next_6_months_forecast"] = [
                {"month": row["Date"][:7], "predicted_revenue": round(float(row["Revenue"]), 2)}
                for _, row in future.iterrows()
            ]

    if not anomalies.empty and "is_anomaly" in anomalies.columns:
        flagged = anomalies[anomalies["is_anomaly"] == True]  # noqa: E712
        summary["anomaly_months_count"] = int(len(flagged))
        summary["anomaly_months"] = [
            {"month": row["Date"][:7], "type": row["anomaly_type"], "revenue": round(float(row["Revenue"]), 2)}
            for _, row in flagged.iterrows()
        ]

    if not segment_forecasts.empty and "Type" in segment_forecasts.columns:
        next_month_rows = []
        future = segment_forecasts[segment_forecasts["Type"] == "Forecast"]
        for (seg_type, seg_val), grp in future.groupby(["SegmentType", "SegmentValue"]):
            first_row = grp.sort_values("Date").iloc[0]
            next_month_rows.append({
                "segment_type": seg_type,
                "segment_value": seg_val,
                "next_month": first_row["Date"][:7],
                "predicted_revenue": round(float(first_row["Revenue"]), 2),
            })
        summary["segment_next_month_forecast"] = sorted(
            next_month_rows, key=lambda r: (r["segment_type"], -r["predicted_revenue"])
        )

    if not segment_metrics.empty:
        summary["segment_forecast_accuracy"] = segment_metrics[
            ["SegmentType", "SegmentValue", "Model", "MAPE_pct"]
        ].to_dict(orient="records")

    return summary


def format_text_report(s: dict) -> str:
    lines = []
    lines.append("=" * 60)
    lines.append("  RETAIL SALES ANALYTICS — FINAL SUMMARY")
    lines.append("=" * 60)
    lines.append(f"Generated: {s.get('generated_at', '')}")
    lines.append("")
    lines.append("-- Headline KPIs --")
    lines.append(f"  Total Revenue:        ${s.get('total_revenue', 0):,.2f}")
    lines.append(f"  Total Profit:         ${s.get('total_profit', 0):,.2f}")
    lines.append(f"  Profit Margin:        {s.get('profit_margin_pct', 0):.2f}%")
    lines.append(f"  Total Orders:         {s.get('total_orders', 0):,}")
    lines.append(f"  Avg Order Value:      ${s.get('avg_order_value', 0):,.2f}")
    lines.append("")
    lines.append("-- Highlights --")
    lines.append(f"  Top Region:           {s.get('top_region', 'N/A')} (${s.get('top_region_revenue', 0):,.2f})")
    lines.append(f"  Top Product:          {s.get('top_product', 'N/A')} (${s.get('top_product_revenue', 0):,.2f})")
    lines.append(f"  Lowest-Margin Segment:{s.get('lowest_margin_segment', 'N/A')} ({s.get('lowest_margin_pct', 0):.2f}%)")
    lines.append("")
    if "customer_segments" in s:
        lines.append("-- Customer Segments --")
        for seg, count in s["customer_segments"].items():
            lines.append(f"  {seg:<12}: {count} customers")
        lines.append("")
    if "forecast_mape_pct" in s:
        lines.append("-- Forecast Model --")
        lines.append(f"  MAE:  {s.get('forecast_mae', 0):,.2f}")
        lines.append(f"  RMSE: {s.get('forecast_rmse', 0):,.2f}")
        lines.append(f"  MAPE: {s.get('forecast_mape_pct', 0):.2f}%")
        lines.append("")
    if "next_6_months_forecast" in s:
        lines.append("-- Next 6 Months Forecast --")
        for m in s["next_6_months_forecast"]:
            lines.append(f"  {m['month']}: ${m['predicted_revenue']:,.2f}")
        lines.append("")
    if "anomaly_months_count" in s:
        lines.append(f"-- Anomalies Detected: {s['anomaly_months_count']} --")
        for a in s.get("anomaly_months", []):
            lines.append(f"  {a['month']}: {a['type']} (${a['revenue']:,.2f})")
        lines.append("")
    if "segment_next_month_forecast" in s:
        lines.append("-- Next Month Forecast by Segment --")
        current_type = None
        for row in s["segment_next_month_forecast"]:
            if row["segment_type"] != current_type:
                current_type = row["segment_type"]
                lines.append(f"  [{current_type}]")
            lines.append(f"    {row['segment_value']:<18} ({row['next_month']}): ${row['predicted_revenue']:,.2f}")
        lines.append("")
    lines.append("=" * 60)
    return "\n".join(lines)


def main():
    try:
        summary = build_summary()
        if len(summary) <= 1:
            raise ValueError("No pipeline outputs found. Run the full pipeline first (run_pipeline.py).")

        text_report = format_text_report(summary)

        # PRINT to console — this is the "final result" the user sees immediately
        print(text_report)

        TXT_OUTPUT.parent.mkdir(parents=True, exist_ok=True)
        TXT_OUTPUT.write_text(text_report, encoding="utf-8")
        with open(JSON_OUTPUT, "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2)

        log.info(f"Summary also saved -> {TXT_OUTPUT} and {JSON_OUTPUT}")

    except ValueError as e:
        log.error(str(e))
        sys.exit(1)
    except Exception as e:
        log.error(f"Unexpected error building final summary: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
