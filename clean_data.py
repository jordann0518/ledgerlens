#!/usr/bin/env python3
"""
clean_data.py — Turn the messy raw export into analysis-ready data.

The bank's system spits out a spreadsheet that has all the data but none of
the manners: weird column names, dates written three different ways, dollar
amounts stored as text with $ signs and commas, "online" vs "Online " vs
"MOBILE", stray spaces, blank rows, a few duplicated rows, a junk Notes
column, and a couple of rows missing values they can't be analyzed without.

This script fixes all of that and writes a clean data/transactions.csv —
the exact dataset the analysis step expects. Nothing is guessed: every fix
is a format fix, and the underlying values come out identical to the
original data.
"""

from pathlib import Path

import pandas as pd

# messy header (after stripping whitespace) -> canonical column name
HEADER_MAP = {
    "Txn ID": "transaction_id",
    "Txn Date": "date",
    "Branch Name": "branch",
    "State": "state",
    "Channel": "channel",
    "Type": "transaction_type",
    "Product": "product_line",
    "Customer ID": "customer_id",
    "Segment": "customer_segment",
    "Amt ($)": "amount",
    "Processing Time (min)": "processing_time_minutes",
}

# columns a row must have to be analyzable
CRITICAL = ["transaction_id", "date", "branch", "channel", "amount"]

CANONICAL_ORDER = ["transaction_id", "date", "branch", "state", "channel",
                   "transaction_type", "product_line", "customer_id",
                   "customer_segment", "amount", "processing_time_minutes"]

CHANNEL_MAP = {"online": "Online", "mobile": "Mobile",
               "branch": "Branch", "atm": "ATM"}


def clean_amount(series: pd.Series) -> pd.Series:
    """'$1,335.38' (text) and 1335.38 (number) -> 1335.38 (number)."""
    return (series.astype(str).str.replace(r"[$,\s]", "", regex=True)
                  .replace({"nan": None, "None": None})
                  .astype(float).round(2))


def main(messy_path: Path, data_dir: Path):
    df = pd.read_excel(messy_path)  # openpyxl engine
    n_read = len(df)

    # 1 — drop the junk column, drop fully blank rows
    df = df.drop(columns=["Notes"], errors="ignore")
    n_blank = int(df.isna().all(axis=1).sum())
    df = df.dropna(how="all")

    # 2 — normalize headers: strip stray spaces, map to canonical names
    df.columns = [str(c).strip() for c in df.columns]
    df = df.rename(columns=HEADER_MAP)

    # 3 — trim whitespace on every text column
    for col in ["transaction_id", "branch", "state", "channel",
                "transaction_type", "product_line", "customer_id",
                "customer_segment"]:
        df[col] = df[col].astype(str).str.strip().replace({"nan": None})

    # 4 — dates: "01/05/2024", "Jan 5, 2024" and "2024-01-05" -> 2024-01-05
    df["date"] = pd.to_datetime(df["date"], format="mixed").dt.strftime("%Y-%m-%d")

    # 5 — channels: "online" / "Online " / "MOBILE" / " atm" -> Online / Mobile / ATM
    df["channel"] = df["channel"].str.lower().map(CHANNEL_MAP)

    # 6 — amounts: strip $ and commas, back to numbers
    df["amount"] = clean_amount(df["amount"])
    df["processing_time_minutes"] = df["processing_time_minutes"].astype(float)

    # 7 — drop rows missing a critical value
    n_before = len(df)
    df = df.dropna(subset=CRITICAL)
    n_missing = n_before - len(df)

    # 8 — drop exact duplicate rows
    n_before = len(df)
    df = df.drop_duplicates()
    n_dupes = n_before - len(df)

    df = df[CANONICAL_ORDER]
    out_path = data_dir / "transactions.csv"
    df.to_csv(out_path, index=False)
    print(f"Read {n_read} rows from {messy_path.name}")
    print(f"Dropped {n_blank} blank rows, {n_missing} rows with missing values, "
          f"{n_dupes} duplicate rows")
    print(f"Wrote {len(df)} clean rows -> {out_path}")


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(Path(__file__).parent))
    project_dir = Path(__file__).parent
    main(project_dir / "messy_transactions.xlsx", project_dir / "data")
