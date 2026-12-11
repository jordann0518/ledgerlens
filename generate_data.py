#!/usr/bin/env python3
"""
generate_data.py — Create a realistic 2-year community-bank transaction dataset.

Simulates ~12,500 branch transactions from 2024-01-01 through 2025-12-31
across a Southeast-footprint branch network (HQ: Winter Haven, FL) with:

  * Steady volume growth (~35% from start to end)
  * A channel-mix shift: digital (Online + Mobile) grows from ~42% to ~68%
    of transactions while in-branch share shrinks
  * Branch hours: almost no in-branch activity on Sundays; digital steady
  * Seasonality: tax-season deposit bump (Feb–Apr), December withdrawal
    bump, summer mortgage activity
  * Channel-appropriate behavior: ATMs are mostly withdrawals, new accounts
    are mostly opened in-branch or online, loan payments skew digital
  * Branch efficiency differences: a few branches run materially slower
    than the network average (a process-improvement story)
  * Repeat-customer dynamics via preferential attachment

Outputs:
  data/transactions.csv — one row per transaction
  data/branches.csv     — branch directory
"""

import argparse
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42
START = date(2024, 1, 1)
END = date(2025, 12, 31)
N_TRANSACTIONS = 12_500
P_NEW_CUSTOMER = 0.30

# ---------------------------------------------------------------- branches --

# (branch name, city, state, volume weight, processing-time multiplier)
# Processing multipliers > 1 mean a slower branch — Savannah is the outlier.
BRANCHES = [
    ("Winter Haven Main", "Winter Haven", "FL", 0.14, 1.00),  # HQ
    ("Orlando Downtown", "Orlando", "FL", 0.10, 0.95),
    ("Tampa Bay", "Tampa", "FL", 0.09, 1.05),
    ("Atlanta Midtown", "Atlanta", "GA", 0.11, 1.00),
    ("Savannah River", "Savannah", "GA", 0.06, 1.45),  # slowest branch
    ("Huntsville", "Huntsville", "AL", 0.07, 0.90),
    ("Birmingham", "Birmingham", "AL", 0.06, 1.10),
    ("Charleston Harbor", "Charleston", "SC", 0.06, 1.00),
    ("Columbia Main", "Columbia", "SC", 0.05, 1.20),
    ("Charlotte Uptown", "Charlotte", "NC", 0.09, 0.95),
    ("Richmond Central", "Richmond", "VA", 0.05, 1.25),
    ("Austin South", "Austin", "TX", 0.07, 0.90),
    ("Denver Tech Center", "Denver", "CO", 0.05, 1.00),
]

# Monthly volume multipliers (index 0 = January): tax-season deposits in
# Feb–Apr, summer mortgage activity, December withdrawal bump.
SEASONALITY = [0.95, 1.10, 1.15, 1.10, 1.00, 1.05, 1.10, 1.05, 1.00, 1.00, 1.05, 1.20]

# Day-of-week volume intensity (Mon=0 ... Sun=6) for the network overall.
DOW_WEIGHTS = np.array([1.00, 1.00, 1.02, 1.00, 1.05, 0.85, 0.55])

CHANNELS = ["Branch", "Online", "Mobile", "ATM"]

# Transaction-type mix per channel.
TYPE_WEIGHTS = {
    "Branch": {"Deposit": 0.30, "Withdrawal": 0.25, "Loan Payment": 0.15,
               "Transfer": 0.12, "New Account": 0.18},
    "Online": {"Deposit": 0.25, "Withdrawal": 0.05, "Loan Payment": 0.30,
               "Transfer": 0.30, "New Account": 0.10},
    "Mobile": {"Deposit": 0.30, "Withdrawal": 0.05, "Loan Payment": 0.25,
               "Transfer": 0.30, "New Account": 0.10},
    "ATM":    {"Deposit": 0.20, "Withdrawal": 0.65, "Loan Payment": 0.05,
               "Transfer": 0.10, "New Account": 0.00},
}

# Product line by transaction type.
PRODUCT_BY_TYPE = {
    "Deposit": ["Checking", "Savings", "Checking", "Savings", "Credit Card"],
    "Withdrawal": ["Checking", "Savings", "Checking", "Credit Card"],
    "Loan Payment": ["Mortgage", "Auto Loan", "Business Loan", "Mortgage",
                     "Auto Loan", "Credit Card"],
    "Transfer": ["Checking", "Savings", "Checking", "Savings"],
    "New Account": ["Checking", "Savings", "Credit Card", "Business Loan"],
}

# Typical transaction amount per product line: (lognormal mu, sigma).
# Mortgage/business payments are large; everyday checking moves are small.
AMOUNT_PARAMS = {
    "Checking": (5.6, 0.9),
    "Savings": (6.6, 0.9),
    "Mortgage": (7.3, 0.35),
    "Auto Loan": (6.2, 0.4),
    "Business Loan": (8.1, 0.6),
    "Credit Card": (5.3, 0.8),
}

# Base processing time (minutes) per channel, before type/branch adjustments.
BASE_PROCESSING = {"Branch": 14.0, "Online": 2.5, "Mobile": 2.0, "ATM": 3.0}
TYPE_PROCESSING_ADD = {"Deposit": 1.0, "Withdrawal": 0.0, "Loan Payment": 4.0,
                       "Transfer": 0.5, "New Account": 12.0}


def build_branch_table() -> pd.DataFrame:
    return pd.DataFrame([
        {"branch_id": f"B-{i + 1:02d}", "branch": b[0], "city": b[1],
         "state": b[2], "volume_weight": b[3], "processing_multiplier": b[4]}
        for i, b in enumerate(BRANCHES)
    ])


def channel_weights(progress: float, is_sunday: bool) -> np.ndarray:
    """Channel mix for a given point in time. Digital share climbs from
    ~42% to ~68% over the two years; branches are nearly closed Sundays."""
    digital = 0.42 + 0.26 * progress
    branch = 0.43 - 0.26 * progress
    atm = 0.15
    online = digital * 0.45
    mobile = digital * 0.55
    w = np.array([branch, online, mobile, atm])
    if is_sunday:
        w[0] *= 0.05  # branches effectively closed on Sundays
        w = w / w.sum()
    return w / w.sum()


def main(data_dir: Path, n_transactions: int = N_TRANSACTIONS, seed: int = SEED):
    rng = np.random.default_rng(seed)
    data_dir.mkdir(parents=True, exist_ok=True)

    branches = build_branch_table()
    branch_names = branches["branch"].tolist()
    branch_w = branches["volume_weight"].to_numpy()
    branch_mult = dict(zip(branches["branch"], branches["processing_multiplier"]))
    branch_state = dict(zip(branches["branch"], branches["state"]))

    # --- calendar with trend + seasonality + weekly pattern -------------------
    n_days = (END - START).days + 1
    dates = [START + timedelta(days=i) for i in range(n_days)]
    progress = np.arange(n_days) / (n_days - 1)          # 0 -> 1 over 2 years
    trend = 1.0 + 0.35 * progress                        # ~35% volume growth
    dow = np.array([d.weekday() for d in dates])
    months = np.array([d.month for d in dates])
    seas = np.array([SEASONALITY[m - 1] for m in months])
    day_w = trend * seas * DOW_WEIGHTS[dow]
    day_p = day_w / day_w.sum()

    # --- transaction simulation ----------------------------------------------
    customers = []          # list of dicts: id, home state
    cust_counts = np.zeros(0, dtype=int)
    states = branches["state"].tolist()
    state_w = branches["volume_weight"].to_numpy()

    rows = []
    for n in range(n_transactions):
        day_idx = int(rng.choice(n_days, p=day_p))
        txn_date = dates[day_idx]
        prog = float(progress[day_idx])
        is_sunday = txn_date.weekday() == 6

        branch = str(rng.choice(branch_names, p=branch_w / branch_w.sum()))
        channel = str(rng.choice(CHANNELS, p=channel_weights(prog, is_sunday)))

        types = list(TYPE_WEIGHTS[channel].keys())
        tw = np.array([TYPE_WEIGHTS[channel][t] for t in types], dtype=float)
        txn_type = str(rng.choice(types, p=tw / tw.sum()))
        product = str(rng.choice(PRODUCT_BY_TYPE[txn_type]))

        mu, sigma = AMOUNT_PARAMS[product]
        amount = round(float(np.clip(rng.lognormal(mu, sigma), 5, 50_000)), 2)

        # customer — new vs. repeat (preferential attachment)
        if len(customers) > 0 and rng.random() > P_NEW_CUSTOMER:
            w = 1.0 + 2.0 * cust_counts
            idx = int(rng.choice(len(customers), p=w / w.sum()))
        else:
            idx = len(customers)
            customers.append({
                "customer_id": f"CUST-{idx + 1:05d}",
                "home_state": str(rng.choice(states, p=state_w / state_w.sum())),
            })
            cust_counts = np.append(cust_counts, 0)
        cust = customers[idx]
        prior = int(cust_counts[idx])
        segment = "New" if prior == 0 else ("Returning" if prior <= 3 else "Premier")
        cust_counts[idx] += 1

        # processing time: channel base + type add-on, scaled by branch
        base = BASE_PROCESSING[channel] + TYPE_PROCESSING_ADD[txn_type]
        proc = float(np.clip(
            rng.normal(base * branch_mult[branch], base * 0.35), 0.5, None))
        proc = round(proc, 1)

        rows.append({
            "transaction_id": f"TXN-{n + 1:06d}",
            "date": txn_date.isoformat(),
            "branch": branch,
            "state": branch_state[branch],
            "channel": channel,
            "transaction_type": txn_type,
            "product_line": product,
            "customer_id": cust["customer_id"],
            "customer_segment": segment,
            "amount": amount,
            "processing_time_minutes": proc,
        })

    txns = pd.DataFrame(rows).sort_values("date").reset_index(drop=True)

    txns_path = data_dir / "transactions.csv"
    branches_path = data_dir / "branches.csv"
    txns.to_csv(txns_path, index=False)
    branches.to_csv(branches_path, index=False)

    print(f"Wrote {len(txns):,} transactions -> {txns_path}")
    print(f"Wrote {len(branches):,} branches      -> {branches_path}")
    print(f"Date range: {txns['date'].min()} to {txns['date'].max()}")
    print(f"Total dollar volume: ${txns['amount'].sum():,.0f}")
    print(f"Unique customers: {txns['customer_id'].nunique():,}")
    print(f"Avg processing time: {txns['processing_time_minutes'].mean():.1f} min")
    dig = txns["channel"].isin(["Online", "Mobile"]).mean()
    print(f"Digital share overall: {dig:.1%}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate the bank dataset.")
    parser.add_argument("--data-dir", default="data", help="Output directory for CSVs")
    parser.add_argument("--n-transactions", type=int, default=N_TRANSACTIONS)
    parser.add_argument("--seed", type=int, default=SEED)
    args = parser.parse_args()
    main(Path(args.data_dir), n_transactions=args.n_transactions, seed=args.seed)
