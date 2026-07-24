"""
sql_analysis.py
----------------
Loads the feature-engineered sales data into a local SQLite database and
runs the analytical queries stored in /backend/sql/*.sql.

SAFETY:
- Uses a local, file-based SQLite DB — no external network calls, no
  credentials needed.
- All queries are read from static .sql files (not built via string
  concatenation with user input), so there is no SQL-injection surface.
- Every DB connection uses a context manager (`with sqlite3.connect(...)`)
  so connections are always closed, even on error.
- Query results are exported to CSV for use in Excel / Power BI / the
  frontend dashboard.
"""

import sys
import sqlite3
from pathlib import Path

import pandas as pd

from logger_utils import get_logger

log = get_logger("sql_analysis")

BACKEND_DIR = Path(__file__).resolve().parents[1]
DATA_PATH = BACKEND_DIR / "data" / "processed" / "sales_features.csv"
SQL_DIR = BACKEND_DIR / "sql"
DB_PATH = BACKEND_DIR / "data" / "processed" / "retail_sales.db"
RESULTS_DIR = BACKEND_DIR / "data" / "processed" / "query_results"


def load_into_sqlite(csv_path: Path, db_path: Path) -> None:
    if not csv_path.exists():
        raise FileNotFoundError(f"Feature data not found at {csv_path}. Run feature_engineering.py first.")

    df = pd.read_csv(csv_path)
    if df.empty:
        raise ValueError("Feature data file is empty — cannot load into SQL.")

    with sqlite3.connect(db_path) as conn:
        df.to_sql("sales", conn, if_exists="replace", index=False)
    log.info(f"Loaded {len(df)} rows into SQLite table 'sales' -> {db_path}")


def run_all_queries(sql_dir: Path, db_path: Path, results_dir: Path) -> None:
    results_dir.mkdir(parents=True, exist_ok=True)
    sql_files = sorted(sql_dir.glob("*.sql"))

    if not sql_files:
        raise FileNotFoundError(f"No .sql files found in {sql_dir}")

    with sqlite3.connect(db_path) as conn:
        for sql_file in sql_files:
            query_name = sql_file.stem
            try:
                query_text = sql_file.read_text(encoding="utf-8")
                result_df = pd.read_sql_query(query_text, conn)
                out_path = results_dir / f"{query_name}.csv"
                result_df.to_csv(out_path, index=False)
                log.info(f"[{query_name}] -> {len(result_df)} rows -> {out_path}")
            except Exception as e:
                # Don't let one bad query crash the whole run — report and continue
                log.info(f"WARNING: Query '{query_name}' failed: {e}")


def main():
    try:
        log.info("Loading data into SQLite...")
        load_into_sqlite(DATA_PATH, DB_PATH)

        log.info("Running SQL analysis queries...")
        run_all_queries(SQL_DIR, DB_PATH, RESULTS_DIR)

        log.info("SQL analysis complete.")

    except (FileNotFoundError, ValueError) as e:
        log.error(str(e))
        sys.exit(1)
    except Exception as e:
        log.error(f"UNEXPECTED ERROR during SQL analysis: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
