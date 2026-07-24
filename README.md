# Universal CSV Analytics Platform

## Stack
Python + Flask + Pandas + NumPy + Scikit-learn + OpenPyXL + React + Vite + Recharts.

## Features
- Upload CSV (up to 50 MB)
- Automatic date/numeric/categorical/metric detection
- Duplicate removal and missing-value filling
- KPIs and numeric summaries
- Time-series visualization when date + numeric metric exist
- Category distribution charts
- Data preview
- Excel report export
- REST API and responsive React dashboard

## Run Backend
```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```
Backend: http://127.0.0.1:5000

## Run Frontend (new terminal)
```powershell
cd frontend
npm install
npm run dev
```

Open the URL printed by Vite (normally http://localhost:5173).

## Test
Upload `sample_data/sample_sales.csv`.

Advanced features such as forecasting require a usable date/time column and numeric metric. The platform still analyzes other datasets when those features are unavailable.
