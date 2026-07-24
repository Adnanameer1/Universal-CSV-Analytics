# Universal CSV Analytics & Forecasting Platform

## What it does
Upload your own CSV dataset and the application can:
- Detect date, numeric, categorical and likely business-metric columns
- Clean duplicates and missing values
- Generate generic KPIs
- Build time-series data when a date + numeric metric are available
- Run forecasting/anomaly workflows when the required columns are present
- Display analytics in the dashboard
- Export reports

## Input
The application is designed around user-uploaded CSV files. A fixed `sales_raw.csv` is not required.

## Important limitation
"Any CSV" means the app can ingest arbitrary tabular CSV files, but advanced features depend on the dataset:
- Forecasting requires a usable date/time column and numeric metric.
- Revenue/sales KPIs require a suitable numeric business metric.
- Category analysis requires categorical columns.

The app should gracefully show which features are available for the uploaded dataset.

## Demo
A small `sample_data/sample_sales.csv` is included for testing the workflow.

## Recommended flow
Upload CSV -> Detect Columns -> Clean Data -> KPI & EDA -> Forecast (if supported) -> Anomaly Detection (if supported) -> Dashboard -> Download Report
