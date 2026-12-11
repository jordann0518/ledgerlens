#!/usr/bin/env python3
"""
make_messy.py — Build the messy raw export (messy_transactions.xlsx) from the
clean dataset.

The bank's system doesn't hand you tidy data. This regenerates the realistic
"raw export" that clean_data.py starts from: the same 12,500 transactions,
but with messy formatting — weird column names, dates written three ways,
dollar amounts as $ text mixed with plain numbers, "online" vs "Online " vs
"MOBILE", stray spaces, blank rows, a few duplicated rows, a junk Notes
column, and a couple of rows missing values.

It only mangles FORMATTING, never values, so clean_data.py can reverse it
exactly. Seeded (42), so the output is reproducible. run_all.py regenerates
the spreadsheet with this script if the file is missing.
"""

import random
from datetime import datetime
from pathlib import Path

import openpyxl
import pandas as pd

SEED = 42

# messy header -> canonical name (clean_data.py uses the reverse mapping)
HEADER_MAP = {
    "Txn ID": "transaction_id",
    "Txn Date": "date",
    "Branch Name": "branch",
    "State": "state",
    "Channel ": "channel",
    "Type": "transaction_type",
    "Product": "product_line",
    "Customer ID": "customer_id",
    "Segment": "customer_segment",
    "Amt ($)": "amount",
    "Processing Time (min)": "processing_time_minutes",
}
# shuffled, realistic export order with the junk column in the middle
MESSY_ORDER = ["Txn ID", "Branch Name", "Txn Date", "State", "Channel ",
               "Amt ($)", "Type", "Product", "Customer ID", "Segment",
               "Notes", "Processing Time (min)"]

NOTES_JUNK = ["called customer", "follow up", "??", "see email", "verified",
              "duplicate?", "check w/ manager", "n/a", "ok", ""]

# case/whitespace variants of the SAME channel — the value never changes,
# only how it's written
CHANNEL_VARIANTS = {
    "Online": ["online", "Online ", "ONLINE"],
    "Mobile": ["mobile", "Mobile ", "MOBILE"],
    "Branch": ["branch", "Branch ", "BRANCH"],
    "ATM": ["atm", "ATM ", " atm"],
}


def mangle_date(s: str) -> str:
    """Same date, three different written formats."""
    d = datetime.strptime(s, "%Y-%m-%d")
    r = random.random()
    if r < 0.60:
        return d.strftime("%m/%d/%Y")          # 01/05/2024
    if r < 0.85:
        return d.strftime("%b %-d, %Y")        # Jan 5, 2024
    return s                                   # 2024-01-05 (ISO)


def mangle_amount(v: float):
    """Half the amounts become $-and-commas text, half stay plain numbers."""
    if random.random() < 0.5:
        return f"${v:,.2f}"
    return v


def mangle_channel(v: str) -> str:
    if random.random() < 0.15:
        return random.choice(CHANNEL_VARIANTS[v])
    return v


def mangle_branch(v: str) -> str:
    if random.random() < 0.10:
        return random.choice([" " + v, v + " ", " " + v + " "])
    return v


def main(messy_path: Path, data_dir: Path):
    random.seed(SEED)
    df = pd.read_csv(data_dir / "transactions.csv", dtype=str)
    rows = []
    for _, r in df.iterrows():
        row = {
            "Txn ID": r["transaction_id"],
            "Txn Date": mangle_date(r["date"]),
            "Branch Name": mangle_branch(r["branch"]),
            "State": r["state"],
            "Channel ": mangle_channel(r["channel"]),
            "Type": r["transaction_type"],
            "Product": r["product_line"],
            "Customer ID": r["customer_id"],
            "Segment": r["customer_segment"],
            "Amt ($)": mangle_amount(float(r["amount"])),
            "Processing Time (min)": float(r["processing_time_minutes"]),
            "Notes": random.choice(NOTES_JUNK) if random.random() < 0.30 else None,
        }
        rows.append([row[h] for h in MESSY_ORDER])

    # 3 exact duplicate rows (copies of already-mangled rows)
    dupes = [list(random.choice(rows)) for _ in range(3)]
    # 2 extra junk rows with missing critical values (dropped when cleaning)
    junk1 = ["TXN-999901", "Winter Haven Main", "03/14/2024", "FL", "Branch ",
             None, "Deposit", "Checking", "CUST-09999", "New", "missing amount", 4.2]
    junk2 = ["TXN-999902", "Orlando Downtown", None, "FL", None,
             250.00, "Withdrawal", "Savings", "CUST-09998", "Returning", "", 3.1]

    all_rows = list(rows)  # keep the original row order
    # Duplicate rows go AFTER their original, so drop_duplicates keeps the
    # original position and the cleaned file comes out in the original order.
    for dupe in dupes:
        orig = all_rows.index(dupe)
        all_rows.insert(random.randrange(orig + 1, len(all_rows) + 1), dupe)
    # Junk rows (dropped on clean) can go anywhere.
    for extra in [junk1, junk2]:
        all_rows.insert(random.randrange(len(all_rows)), extra)
    # 3 fully blank rows at random spots
    for _ in range(3):
        all_rows.insert(random.randrange(len(all_rows)), [None] * len(MESSY_ORDER))

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Transactions"
    ws.append(MESSY_ORDER)
    for row in all_rows:
        ws.append(row)
    wb.save(messy_path)
    print(f"Wrote {messy_path.name}: {len(all_rows)} data rows "
          f"({len(rows)} real + 3 dupes + 2 junk + 3 blank)")


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(Path(__file__).parent))
    project_dir = Path(__file__).parent
    main(project_dir / "messy_transactions.xlsx", project_dir / "data")
