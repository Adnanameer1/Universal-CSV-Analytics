"""
generate_data.py
-----------------
Generates a realistic SYNTHETIC retail sales dataset for the analytics project.

SAFETY NOTE:
- All customer names, IDs, and records are randomly generated (fictional).
- No real personal data (emails, phone numbers, addresses) is created or used.
- Fully deterministic with a fixed random seed for reproducibility.
"""

import numpy as np
import pandas as pd
from pathlib import Path
from datetime import datetime, timedelta

from config import RAW_SALES_PATH, SYNTHETIC_NUM_ROWS, SYNTHETIC_START_DATE, SYNTHETIC_END_DATE, RANDOM_SEED
from logger_utils import get_logger

log = get_logger("generate_data")

# ---- Config ----
NUM_ROWS = SYNTHETIC_NUM_ROWS
START_DATE = datetime.strptime(SYNTHETIC_START_DATE, "%Y-%m-%d")
END_DATE = datetime.strptime(SYNTHETIC_END_DATE, "%Y-%m-%d")
OUTPUT_PATH = RAW_SALES_PATH

np.random.seed(RANDOM_SEED)

REGIONS = ["North", "South", "East", "West", "Central"]

CATEGORIES_PRODUCTS = {
    "Electronics": ["Wireless Earbuds", "Smartphone Case", "Bluetooth Speaker", "Smart Watch", "Laptop Stand"],
    "Home & Kitchen": ["Non-stick Pan", "Air Fryer", "Blender", "Coffee Maker", "Vacuum Cleaner"],
    "Apparel": ["Cotton T-Shirt", "Denim Jeans", "Running Shoes", "Winter Jacket", "Formal Shirt"],
    "Beauty": ["Face Serum", "Shampoo", "Lipstick Set", "Sunscreen", "Perfume"],
    "Sports": ["Yoga Mat", "Dumbbell Set", "Cricket Bat", "Football", "Cycling Helmet"],
}

FIRST_NAMES = ["Aarav", "Vivaan", "Aditya", "Ishaan", "Kabir", "Ananya", "Diya", "Myra",
               "Sara", "Priya", "Rohan", "Karan", "Neha", "Pooja", "Arjun", "Meera",
               "Sanya", "Dev", "Riya", "Aman"]
LAST_NAMES = ["Sharma", "Verma", "Gupta", "Singh", "Patel", "Kumar", "Reddy", "Nair",
              "Iyer", "Chopra", "Malhotra", "Joshi", "Rao", "Mehta", "Kapoor"]


def random_dates(start, end, n):
    delta_days = (end - start).days
    offsets = np.random.randint(0, delta_days, size=n)
    return [start + timedelta(days=int(d)) for d in offsets]


def generate_customers(n_customers=400):
    customer_ids = [f"CUST{str(i).zfill(4)}" for i in range(1, n_customers + 1)]
    names = [f"{np.random.choice(FIRST_NAMES)} {np.random.choice(LAST_NAMES)}" for _ in range(n_customers)]
    regions = np.random.choice(REGIONS, size=n_customers)
    return pd.DataFrame({"CustomerID": customer_ids, "CustomerName": names, "CustomerRegion": regions})


def generate_products():
    rows = []
    pid = 1
    for cat, products in CATEGORIES_PRODUCTS.items():
        for p in products:
            base_price = np.random.uniform(10, 300)
            cost_ratio = np.random.uniform(0.5, 0.75)
            rows.append({
                "ProductID": f"PROD{str(pid).zfill(3)}",
                "ProductName": p,
                "Category": cat,
                "UnitPrice": round(base_price, 2),
                "Cost": round(base_price * cost_ratio, 2),
            })
            pid += 1
    return pd.DataFrame(rows)


def generate_sales(customers_df, products_df, n_rows=NUM_ROWS):
    order_ids = [f"ORD{str(i).zfill(6)}" for i in range(1, n_rows + 1)]
    dates = random_dates(START_DATE, END_DATE, n_rows)

    cust_sample = customers_df.sample(n_rows, replace=True).reset_index(drop=True)
    prod_sample = products_df.sample(n_rows, replace=True).reset_index(drop=True)

    quantity = np.random.randint(1, 8, size=n_rows)
    discount_pct = np.random.choice([0, 0, 0, 5, 10, 15, 20], size=n_rows)  # mostly no discount

    # A few intentional data-quality issues to make cleaning meaningful
    df = pd.DataFrame({
        "OrderID": order_ids,
        "Date": dates,
        "CustomerID": cust_sample["CustomerID"],
        "CustomerName": cust_sample["CustomerName"],
        "Region": cust_sample["CustomerRegion"],
        "ProductID": prod_sample["ProductID"],
        "ProductName": prod_sample["ProductName"],
        "Category": prod_sample["Category"],
        "Quantity": quantity,
        "UnitPrice": prod_sample["UnitPrice"],
        "Cost": prod_sample["Cost"],
        "DiscountPct": discount_pct,
    })

    # Inject some missing values (~1.5%)
    for col in ["Quantity", "UnitPrice", "Region"]:
        idx = df.sample(frac=0.015, random_state=RANDOM_SEED).index
        df.loc[idx, col] = np.nan

    # Inject some duplicate rows (~0.5%)
    dup_rows = df.sample(frac=0.005, random_state=RANDOM_SEED)
    df = pd.concat([df, dup_rows], ignore_index=True)

    # Inject inconsistent text casing in Region (~2%)
    idx = df.sample(frac=0.02, random_state=RANDOM_SEED + 1).index
    df.loc[idx, "Region"] = df.loc[idx, "Region"].astype(str).str.lower()

    return df


def main():
    customers_df = generate_customers()
    products_df = generate_products()
    sales_df = generate_sales(customers_df, products_df)

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    sales_df.to_csv(OUTPUT_PATH, index=False)
    log.info(f"Generated {len(sales_df)} rows -> {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
