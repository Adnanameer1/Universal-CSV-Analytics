"""
generate_excel.py
------------------
Builds a business-facing Excel workbook from the processed sales data:
  - "Raw Data"        : full transaction-level data (source for formulas)
  - "Monthly Summary"  : SUMIFS-based monthly revenue/profit + line chart
  - "Region Summary"   : SUMIFS-based region performance + bar chart
  - "Product Summary"  : Top products by revenue + bar chart
  - "Dashboard"         : Headline KPIs (formulas, not hardcoded)

SAFETY:
- Uses formulas (SUMIFS) referencing the Raw Data sheet, not
  pre-computed Python values, so the workbook recalculates if the
  raw data changes.
- No macros, no external links, no hardcoded credentials.
- Must be recalculated with the skill's recalc.py after generation.
"""

import sys
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.chart import LineChart, BarChart, Reference
from openpyxl.utils import get_column_letter

BACKEND_DIR = Path(__file__).resolve().parents[1]
INPUT_PATH = BACKEND_DIR / "data" / "processed" / "sales_features.csv"
OUTPUT_PATH = BACKEND_DIR / "excel" / "Retail_Sales_Report.xlsx"

HEADER_FILL = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
HEADER_FONT = Font(name="Arial", bold=True, color="FFFFFF")
TITLE_FONT = Font(name="Arial", bold=True, size=14, color="1F4E78")
LABEL_FONT = Font(name="Arial", bold=True, size=11)
BODY_FONT = Font(name="Arial", size=10)
THIN_BORDER = Border(*(Side(style="thin", color="D9D9D9"),) * 4)


def style_header_row(ws, row_num, num_cols):
    for col in range(1, num_cols + 1):
        cell = ws.cell(row=row_num, column=col)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center")


def autofit_columns(ws, df):
    for i, col in enumerate(df.columns, start=1):
        max_len = max(df[col].astype(str).map(len).max(), len(str(col))) + 2
        ws.column_dimensions[get_column_letter(i)].width = min(max_len, 30)


def write_raw_data(wb, df: pd.DataFrame):
    ws = wb.create_sheet("Raw Data")
    ws.append(list(df.columns))
    style_header_row(ws, 1, len(df.columns))
    for row in df.itertuples(index=False):
        ws.append(list(row))
    autofit_columns(ws, df)
    ws.freeze_panes = "A2"
    return ws


def write_monthly_summary(wb, months):
    ws = wb.create_sheet("Monthly Summary")
    ws["A1"] = "Monthly Revenue & Profit Summary"
    ws["A1"].font = TITLE_FONT
    headers = ["YearMonth", "Total Revenue", "Total Profit", "Profit Margin %"]
    ws.append([])
    ws.append(headers)
    style_header_row(ws, 3, len(headers))

    last_row = None
    for i, ym in enumerate(months, start=4):
        ws.cell(row=i, column=1, value=ym)
        ws.cell(row=i, column=2,
                 value=f'=SUMIFS(\'Raw Data\'!O:O,\'Raw Data\'!W:W,A{i})')  # Revenue col O, YearMonth col W
        ws.cell(row=i, column=3,
                 value=f'=SUMIFS(\'Raw Data\'!Q:Q,\'Raw Data\'!W:W,A{i})')  # Profit col Q
        ws.cell(row=i, column=4, value=f'=IFERROR(C{i}/B{i},0)')
        ws.cell(row=i, column=4).number_format = "0.0%"
        ws.cell(row=i, column=2).number_format = "$#,##0"
        ws.cell(row=i, column=3).number_format = "$#,##0"
        last_row = i

    for col in range(1, 5):
        ws.column_dimensions[get_column_letter(col)].width = 18

    # Line chart: Revenue & Profit by month
    chart = LineChart()
    chart.title = "Monthly Revenue vs Profit"
    chart.y_axis.title = "Amount ($)"
    chart.x_axis.title = "Month"
    data = Reference(ws, min_col=2, max_col=3, min_row=3, max_row=last_row)
    cats = Reference(ws, min_col=1, min_row=4, max_row=last_row)
    chart.add_data(data, titles_from_data=True)
    chart.set_categories(cats)
    chart.width = 22
    chart.height = 11
    ws.add_chart(chart, "F3")
    return ws


def write_region_summary(wb, regions):
    ws = wb.create_sheet("Region Summary")
    ws["A1"] = "Regional Performance Summary"
    ws["A1"].font = TITLE_FONT
    headers = ["Region", "Total Revenue", "Total Profit", "Profit Margin %"]
    ws.append([])
    ws.append(headers)
    style_header_row(ws, 3, len(headers))

    last_row = None
    for i, region in enumerate(regions, start=4):
        ws.cell(row=i, column=1, value=region)
        ws.cell(row=i, column=2,
                 value=f'=SUMIFS(\'Raw Data\'!O:O,\'Raw Data\'!E:E,A{i})')  # Revenue col O, Region col E
        ws.cell(row=i, column=3,
                 value=f'=SUMIFS(\'Raw Data\'!Q:Q,\'Raw Data\'!E:E,A{i})')  # Profit col Q
        ws.cell(row=i, column=4, value=f'=IFERROR(C{i}/B{i},0)')
        ws.cell(row=i, column=4).number_format = "0.0%"
        ws.cell(row=i, column=2).number_format = "$#,##0"
        ws.cell(row=i, column=3).number_format = "$#,##0"
        last_row = i

    for col in range(1, 5):
        ws.column_dimensions[get_column_letter(col)].width = 18

    chart = BarChart()
    chart.title = "Revenue by Region"
    chart.y_axis.title = "Revenue ($)"
    chart.x_axis.title = "Region"
    data = Reference(ws, min_col=2, max_col=2, min_row=3, max_row=last_row)
    cats = Reference(ws, min_col=1, min_row=4, max_row=last_row)
    chart.add_data(data, titles_from_data=True)
    chart.set_categories(cats)
    chart.width = 20
    chart.height = 11
    ws.add_chart(chart, "F3")
    return ws


def write_product_summary(wb, top_products_df: pd.DataFrame):
    ws = wb.create_sheet("Product Summary")
    ws["A1"] = "Top 10 Products by Revenue"
    ws["A1"].font = TITLE_FONT
    headers = ["ProductName", "Category", "TotalRevenue", "UnitsSold"]
    ws.append([])
    ws.append(headers)
    style_header_row(ws, 3, len(headers))

    for row in top_products_df.itertuples(index=False):
        ws.append(list(row))

    last_row = 3 + len(top_products_df)
    for i in range(4, last_row + 1):
        ws.cell(row=i, column=3).number_format = "$#,##0"

    for col in range(1, 5):
        ws.column_dimensions[get_column_letter(col)].width = 22

    chart = BarChart()
    chart.title = "Top 10 Products by Revenue"
    chart.y_axis.title = "Revenue ($)"
    data = Reference(ws, min_col=3, max_col=3, min_row=3, max_row=last_row)
    cats = Reference(ws, min_col=1, min_row=4, max_row=last_row)
    chart.add_data(data, titles_from_data=True)
    chart.set_categories(cats)
    chart.width = 22
    chart.height = 11
    ws.add_chart(chart, "F3")
    return ws


def write_dashboard(wb, num_data_rows: int):
    ws = wb.create_sheet("Dashboard", 0)
    ws["B2"] = "Retail Sales Analytics — Executive Dashboard"
    ws["B2"].font = Font(name="Arial", bold=True, size=16, color="1F4E78")

    last_row = num_data_rows + 1  # +1 for header row
    order_range = f"'Raw Data'!A2:A{last_row}"

    kpis = [
        ("Total Revenue", "=SUM('Raw Data'!O:O)", "$#,##0"),
        ("Total Profit", "=SUM('Raw Data'!Q:Q)", "$#,##0"),
        ("Overall Profit Margin", "=IFERROR(C6/C5,0)", "0.0%"),
        ("Total Orders", f"=SUMPRODUCT(1/COUNTIF({order_range},{order_range}))", "#,##0"),
        ("Average Order Value", "=IFERROR(C5/C8,0)", "$#,##0"),
    ]

    ws["B4"] = "Key Performance Indicators"
    ws["B4"].font = LABEL_FONT

    row = 5
    for label, formula, fmt in kpis:
        ws.cell(row=row, column=2, value=label).font = BODY_FONT
        cell = ws.cell(row=row, column=3, value=formula)
        cell.font = Font(name="Arial", bold=True, size=12)
        cell.number_format = fmt
        row += 1

    ws.column_dimensions["B"].width = 26
    ws.column_dimensions["C"].width = 20

    ws["B12"] = "See other tabs for Monthly, Region, and Product breakdowns."
    ws["B12"].font = Font(name="Arial", italic=True, size=10, color="808080")
    return ws


def main():
    try:
        if not INPUT_PATH.exists():
            raise FileNotFoundError(f"Feature data not found at {INPUT_PATH}. Run feature_engineering.py first.")

        df = pd.read_csv(INPUT_PATH)
        if df.empty:
            raise ValueError("Feature data is empty — cannot build Excel report.")

        months = sorted(df["YearMonth"].unique().tolist())
        regions = sorted(df["Region"].unique().tolist())
        top_products = (
            df.groupby(["ProductName", "Category"])
            .agg(TotalRevenue=("Revenue", "sum"), UnitsSold=("Quantity", "sum"))
            .reset_index()
            .sort_values("TotalRevenue", ascending=False)
            .head(10)
        )

        wb = Workbook()
        wb.remove(wb.active)  # remove default empty sheet

        write_raw_data(wb, df)
        write_monthly_summary(wb, months)
        write_region_summary(wb, regions)
        write_product_summary(wb, top_products)
        write_dashboard(wb, len(df))

        wb.active = 0
        OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
        wb.save(OUTPUT_PATH)
        print(f"Excel workbook created -> {OUTPUT_PATH}")
        print("NOTE: Run recalc.py on this file to compute formula values before use.")

    except (FileNotFoundError, ValueError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"UNEXPECTED ERROR building Excel report: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
