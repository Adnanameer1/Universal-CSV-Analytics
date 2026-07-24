from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
import pandas as pd
import numpy as np
import io
from universal_csv_analytics import read_csv_upload, detect_columns, clean_dataframe, build_kpis, build_time_series

app = Flask(__name__)
CORS(app)
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024

def safe(obj):
    if isinstance(obj, (np.integer,)): return int(obj)
    if isinstance(obj, (np.floating,)): return float(obj) if np.isfinite(obj) else None
    if isinstance(obj, (np.bool_,)): return bool(obj)
    if isinstance(obj, pd.Timestamp): return obj.isoformat()
    if isinstance(obj, dict): return {str(k): safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)): return [safe(v) for v in obj]
    return obj

def analyze(df):
    cleaned, cleaning = clean_dataframe(df)
    detected = detect_columns(cleaned)
    kpis = build_kpis(cleaned, detected)
    preview = cleaned.head(100).replace({np.nan: None}).to_dict(orient="records")

    ts = build_time_series(cleaned, detected)
    time_series = ts.tail(365).replace({np.nan: None}).to_dict(orient="records") if not ts.empty else []

    distributions = {}
    for col in detected["categorical_columns"][:5]:
        counts = cleaned[col].astype(str).value_counts().head(10)
        distributions[col] = [{"label": str(k), "value": int(v)} for k, v in counts.items()]

    numeric_summary = []
    for col in detected["numeric_columns"][:10]:
        s = pd.to_numeric(cleaned[col], errors="coerce").dropna()
        if len(s):
            numeric_summary.append({
                "column": col, "min": float(s.min()), "max": float(s.max()),
                "mean": float(s.mean()), "median": float(s.median())
            })

    return safe({
        "rows": len(cleaned), "columns_count": len(cleaned.columns),
        "columns": [{"name": c, "dtype": str(cleaned[c].dtype)} for c in cleaned.columns],
        "detected": detected, "cleaning": cleaning, "kpis": kpis,
        "preview": preview, "time_series": time_series,
        "distributions": distributions, "numeric_summary": numeric_summary
    })

@app.get("/api/health")
def health():
    return jsonify({"status": "ok", "message": "Universal CSV Analytics API is running"})

@app.post("/api/analyze")
def analyze_csv():
    if "file" not in request.files:
        return jsonify({"error": "Please upload a CSV file."}), 400
    file = request.files["file"]
    if not file.filename or not file.filename.lower().endswith(".csv"):
        return jsonify({"error": "Only CSV files are supported."}), 400
    try:
        result = analyze(read_csv_upload(file.read()))
        result["file"] = file.filename
        return jsonify(result)
    except Exception as exc:
        return jsonify({"error": str(exc)}), 400

@app.post("/api/export")
def export_report():
    if "file" not in request.files:
        return jsonify({"error": "Please upload a CSV file."}), 400
    try:
        df = read_csv_upload(request.files["file"].read())
        cleaned, _ = clean_dataframe(df)
        detected = detect_columns(cleaned)
        kpis = build_kpis(cleaned, detected)
        output = io.BytesIO()
        with pd.ExcelWriter(output, engine="openpyxl") as writer:
            cleaned.to_excel(writer, sheet_name="Cleaned Data", index=False)
            pd.DataFrame([kpis]).to_excel(writer, sheet_name="KPIs", index=False)
            pd.DataFrame({
                "Date Columns": pd.Series(detected["date_columns"]),
                "Numeric Columns": pd.Series(detected["numeric_columns"]),
                "Categorical Columns": pd.Series(detected["categorical_columns"]),
                "Metric Columns": pd.Series(detected["metric_columns"])
            }).to_excel(writer, sheet_name="Detected Columns", index=False)
        output.seek(0)
        return send_file(output, as_attachment=True, download_name="analytics_report.xlsx",
                         mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    except Exception as exc:
        return jsonify({"error": str(exc)}), 400

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
