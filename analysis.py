#!/usr/bin/env python3
"""
analysis.py — Analyze the community-bank transaction dataset with pandas.

Computes volume and dollar-volume trends, the branch-to-digital channel
shift, processing-time (efficiency) findings by channel and branch,
product-line and regional performance, customer-segment behavior, and
surfaces the biggest process-improvement opportunities. Also builds the
matplotlib figures used by report.py.
"""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # headless rendering
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd
import seaborn as sns

sns.set_theme(style="whitegrid", palette="deep")
plt.rcParams.update({"figure.dpi": 110, "axes.titlesize": 13,
                     "axes.titleweight": "bold"})

MONEY = mticker.FuncFormatter(lambda x, _p: f"${x:,.0f}")
PCT = mticker.FuncFormatter(lambda x, _p: f"{x:.0%}")
DIGITAL = ["Online", "Mobile"]


# ------------------------------------------------------------------ loading

def load_data(data_dir: Path):
    txns = pd.read_csv(data_dir / "transactions.csv", parse_dates=["date"])
    branches = pd.read_csv(data_dir / "branches.csv")
    return txns, branches


# ----------------------------------------------------------------- analysis

def analyze(txns: pd.DataFrame):
    """Return (metrics dict, figures dict) for the transactions DataFrame."""
    t = txns.copy()
    t["year"] = t["date"].dt.year
    t["month"] = t["date"].dt.to_period("M").astype(str)
    t["quarter"] = t["date"].dt.to_period("Q").astype(str)
    t["is_digital"] = t["channel"].isin(DIGITAL)

    m = {}
    m["total_transactions"] = int(len(t))
    m["total_volume"] = float(t["amount"].sum())
    m["n_customers"] = int(t["customer_id"].nunique())
    m["n_branches"] = int(t["branch"].nunique())
    m["avg_amount"] = m["total_volume"] / m["total_transactions"]
    m["avg_processing_time"] = float(t["processing_time_minutes"].mean())
    m["date_min"] = str(t["date"].min().date())
    m["date_max"] = str(t["date"].max().date())

    # --- monthly trend -------------------------------------------------------
    monthly = t.groupby("month").agg(volume=("amount", "sum"),
                                     transactions=("transaction_id", "count"),
                                     avg_processing=("processing_time_minutes", "mean"))
    m["monthly_volume"] = monthly["volume"]
    m["monthly_transactions"] = monthly["transactions"]
    m["monthly_processing"] = monthly["avg_processing"]
    vol_2024 = float(t.loc[t["year"] == 2024, "amount"].sum())
    vol_2025 = float(t.loc[t["year"] == 2025, "amount"].sum())
    cnt_2024 = int((t["year"] == 2024).sum())
    cnt_2025 = int((t["year"] == 2025).sum())
    m["vol_2024"], m["vol_2025"] = vol_2024, vol_2025
    m["yoy_volume_growth"] = (vol_2025 - vol_2024) / vol_2024
    m["yoy_count_growth"] = (cnt_2025 - cnt_2024) / cnt_2024
    peak_month = monthly["transactions"].idxmax()
    m["peak_month"] = peak_month
    m["peak_month_transactions"] = int(monthly["transactions"].max())
    m["peak_month_volume"] = float(monthly.loc[peak_month, "volume"])

    # --- channels -------------------------------------------------------------
    chan = t.groupby("channel").agg(
        transactions=("transaction_id", "count"), volume=("amount", "sum"),
        avg_processing=("processing_time_minutes", "mean"),
        avg_amount=("amount", "mean"))
    chan["share"] = chan["transactions"] / m["total_transactions"]
    m["channel_stats"] = chan.sort_values("transactions", ascending=False)

    # channel mix over time: monthly share per channel
    mix = (t.groupby(["month", "channel"]).size().unstack("channel")
             .fillna(0))
    mix = mix.div(mix.sum(axis=1), axis=0)
    m["channel_mix_monthly"] = mix

    # digital share by year and by quarter
    dig_by_year = t.groupby("year")["is_digital"].mean()
    m["digital_share_2024"] = float(dig_by_year.loc[2024])
    m["digital_share_2025"] = float(dig_by_year.loc[2025])
    m["digital_share_change"] = m["digital_share_2025"] - m["digital_share_2024"]
    m["digital_share_quarterly"] = t.groupby("quarter")["is_digital"].mean()

    # fastest-growing channel (YoY transaction count)
    chan_yoy = (t.groupby(["channel", "year"]).size().unstack("year"))
    chan_yoy["growth"] = (chan_yoy[2025] - chan_yoy[2024]) / chan_yoy[2024]
    chan_yoy = chan_yoy.sort_values("growth", ascending=False)
    m["channel_yoy"] = chan_yoy
    m["top_channel_growth"] = {"channel": chan_yoy.index[0],
                               "growth": float(chan_yoy.iloc[0]["growth"]),
                               "count_2024": int(chan_yoy.iloc[0][2024]),
                               "count_2025": int(chan_yoy.iloc[0][2025])}
    m["branch_growth"] = {"channel": "Branch",
                          "growth": float(chan_yoy.loc["Branch", "growth"]),
                          "count_2024": int(chan_yoy.loc["Branch", 2024]),
                          "count_2025": int(chan_yoy.loc["Branch", 2025])}

    # --- branches: efficiency --------------------------------------------------
    br = t.groupby("branch").agg(
        transactions=("transaction_id", "count"), volume=("amount", "sum"),
        avg_processing=("processing_time_minutes", "mean"),
        digital_share=("is_digital", "mean"))
    br = br.join(t.groupby("branch")["state"].first())
    br["median_processing"] = t.groupby("branch")["processing_time_minutes"].median()
    m["branch_stats"] = br.sort_values("avg_processing", ascending=False)
    m["slowest_branch"] = br["avg_processing"].idxmax()
    m["slowest_branch_time"] = float(br["avg_processing"].max())
    m["fastest_branch"] = br["avg_processing"].idxmin()
    m["fastest_branch_time"] = float(br["avg_processing"].min())
    m["network_median_processing"] = float(t["processing_time_minutes"].median())
    # extra minutes the slowest branch costs vs. network median, annualized
    slow_n = int(br.loc[m["slowest_branch"], "transactions"])
    m["slowest_branch_excess_minutes"] = (
        (m["slowest_branch_time"] - m["network_median_processing"])
        * slow_n / 2)  # ~half the two-year window = one year of traffic
    m["slowest_branch_state"] = br.loc[m["slowest_branch"], "state"]
    m["slowest_branch_digital"] = float(br.loc[m["slowest_branch"], "digital_share"])
    m["branch_volume_top"] = br.sort_values("volume", ascending=False).index[0]

    # --- product lines ----------------------------------------------------------
    prod = t.groupby("product_line").agg(
        transactions=("transaction_id", "count"), volume=("amount", "sum"),
        avg_amount=("amount", "mean"),
        avg_processing=("processing_time_minutes", "mean"))
    prod["share"] = prod["volume"] / m["total_volume"]
    m["product_stats"] = prod.sort_values("volume", ascending=False)
    m["top_product"] = prod["volume"].idxmax()
    m["top_product_share"] = float(prod.loc[m["top_product"], "share"])
    m["slowest_product"] = prod["avg_processing"].idxmax()
    m["slowest_product_time"] = float(prod.loc[m["slowest_product"], "avg_processing"])

    # --- regions (states) --------------------------------------------------------
    st = t.groupby("state").agg(
        transactions=("transaction_id", "count"), volume=("amount", "sum"),
        avg_processing=("processing_time_minutes", "mean"),
        digital_share=("is_digital", "mean"))
    m["state_stats"] = st.sort_values("volume", ascending=False)
    m["top_state"] = st["volume"].idxmax()
    m["top_state_share"] = float(st.loc[m["top_state"], "volume"] / m["total_volume"])
    m["lowest_digital_state"] = st["digital_share"].idxmin()
    m["lowest_digital_share"] = float(st["digital_share"].min())
    m["highest_digital_state"] = st["digital_share"].idxmax()
    m["highest_digital_share"] = float(st["digital_share"].max())

    # --- transaction types ---------------------------------------------------------
    typ = t.groupby("transaction_type").agg(
        transactions=("transaction_id", "count"), volume=("amount", "sum"),
        avg_processing=("processing_time_minutes", "mean"))
    m["type_stats"] = typ.sort_values("transactions", ascending=False)
    m["slowest_type"] = typ["avg_processing"].idxmax()
    m["slowest_type_time"] = float(typ.loc[m["slowest_type"], "avg_processing"])

    # --- customer segments ----------------------------------------------------------
    seg = t.groupby("customer_segment").agg(
        transactions=("transaction_id", "count"), volume=("amount", "sum"),
        customers=("customer_id", "nunique"))
    seg["avg_amount"] = seg["volume"] / seg["transactions"]
    seg["txns_per_customer"] = seg["transactions"] / seg["customers"]
    seg["volume_share"] = seg["volume"] / m["total_volume"]
    m["segment_stats"] = seg

    per_cust = t.groupby("customer_id").size()
    m["repeat_rate"] = float((per_cust > 1).mean())
    m["avg_txns_per_customer"] = float(per_cust.mean())

    # --- processing time: branch vs. digital -----------------------------------------
    m["branch_avg_processing"] = float(
        t.loc[t["channel"] == "Branch", "processing_time_minutes"].mean())
    m["digital_avg_processing"] = float(
        t.loc[t["is_digital"], "processing_time_minutes"].mean())
    m["processing_ratio"] = m["branch_avg_processing"] / m["digital_avg_processing"]

    figures = _build_figures(m)
    return m, figures


# ------------------------------------------------------------------ figures

def _build_figures(m):
    figs = {}

    # 1 — monthly transaction volume trend with rolling average
    fig, ax = plt.subplots(figsize=(10, 4.5))
    mt = m["monthly_transactions"]
    ax.plot(mt.index, mt.values, marker="o", ms=3, lw=1.5, label="Transactions / month")
    ax.plot(mt.index, mt.rolling(3, min_periods=1).mean().values,
            lw=2.5, ls="--", label="3-month rolling avg")
    ax.set_title("Monthly transaction volume (2024–2025)")
    ax.set_ylabel("Transactions")
    ax.set_xticks(mt.index[::3])
    ax.tick_params(axis="x", rotation=45)
    ax.legend(frameon=True)
    fig.tight_layout()
    figs["Monthly transaction volume"] = fig

    # 2 — channel mix over time (stacked area of monthly shares)
    fig, ax = plt.subplots(figsize=(10, 4.5))
    mix = m["channel_mix_monthly"]
    order = ["Branch", "ATM", "Online", "Mobile"]
    colors = {"Branch": "#1d4ed8", "ATM": "#93c5fd",
              "Online": "#059669", "Mobile": "#34d399"}
    ax.stackplot(mix.index, *[mix[c].values for c in order],
                 labels=order, colors=[colors[c] for c in order], alpha=0.9)
    ax.set_title("Channel mix shift — the move to digital (monthly share)")
    ax.set_ylabel("Share of transactions")
    ax.yaxis.set_major_formatter(PCT)
    ax.set_ylim(0, 1)
    ax.set_xticks(mix.index[::3])
    ax.tick_params(axis="x", rotation=45)
    ax.legend(frameon=True, loc="upper left")
    fig.tight_layout()
    figs["Channel mix shift"] = fig

    # 3 — average processing time by channel
    fig, ax = plt.subplots(figsize=(8, 4.2))
    cs = m["channel_stats"].sort_values("avg_processing", ascending=True)
    colors = ["crimson" if c == "Branch" else "steelblue" for c in cs.index]
    bars = ax.barh(cs.index, cs["avg_processing"].values, color=colors)
    ax.set_title("Average processing time by channel (minutes)")
    ax.set_xlabel("Minutes per transaction")
    ax.bar_label(bars, labels=[f"{v:.1f} min" for v in cs["avg_processing"].values],
                 fontsize=9)
    fig.tight_layout()
    figs["Processing time by channel"] = fig

    # 4 — processing time by branch (slowest highlighted)
    fig, ax = plt.subplots(figsize=(9, 5.2))
    bs = m["branch_stats"].sort_values("avg_processing", ascending=True)
    colors = ["crimson" if b == m["slowest_branch"] else "steelblue"
              for b in bs.index]
    bars = ax.barh(bs.index, bs["avg_processing"].values, color=colors)
    ax.set_title("Average processing time by branch (minutes)")
    ax.set_xlabel("Minutes per transaction")
    ax.axvline(m["network_median_processing"], color="darkgreen", ls="--", lw=1.5,
               label=f"Network median: {m['network_median_processing']:.1f} min")
    ax.bar_label(bars, labels=[f"{v:.1f}" for v in bs["avg_processing"].values],
                 fontsize=8)
    ax.legend(frameon=True, fontsize=9)
    fig.tight_layout()
    figs["Processing time by branch"] = fig

    # 5 — dollar volume by product line
    fig, ax = plt.subplots(figsize=(8, 4.2))
    ps = m["product_stats"].sort_values("volume", ascending=True)
    ax.barh(ps.index, ps["volume"].values, color=sns.color_palette("deep", len(ps)))
    ax.set_title("Dollar volume by product line")
    ax.xaxis.set_major_formatter(
        mticker.FuncFormatter(lambda x, _p: "$0" if x == 0 else f"${x / 1e6:.0f}M"))
    ax.set_xlim(0, ps["volume"].max() * 1.22)  # room for the value labels
    for i, v in enumerate(ps["volume"].values):
        ax.text(v + 60000, i, f"${v:,.0f}", va="center", ha="left", fontsize=9,
                color="#1f2937", fontweight="bold")
    fig.tight_layout()
    figs["Volume by product line"] = fig

    # 6 — volume by state
    fig, ax = plt.subplots(figsize=(8, 4.2))
    ss = m["state_stats"].sort_values("volume", ascending=False)
    bars = ax.bar(ss.index, ss["volume"].values,
                  color=sns.color_palette("muted", len(ss)))
    ax.set_title("Dollar volume by state")
    ax.yaxis.set_major_formatter(MONEY)
    ax.bar_label(bars, labels=[f"${v:,.0f}" for v in ss["volume"].values], fontsize=8)
    fig.tight_layout()
    figs["Volume by state"] = fig

    # 7 — segment behavior: volume share + average amount
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 4.2))
    seg = m["segment_stats"].reindex(["New", "Returning", "Premier"])
    a1.bar(seg.index, seg["volume_share"].values,
           color=sns.color_palette("deep", 3))
    a1.set_title("Share of dollar volume by segment")
    a1.yaxis.set_major_formatter(PCT)
    a2.bar(seg.index, seg["avg_amount"].values, color=sns.color_palette("muted", 3))
    a2.set_title("Average transaction amount by segment")
    a2.yaxis.set_major_formatter(MONEY)
    fig.suptitle("Customer segment behavior", fontweight="bold", fontsize=13)
    fig.tight_layout()
    figs["Customer segment behavior"] = fig

    # 8 — digital adoption by quarter
    fig, ax = plt.subplots(figsize=(9, 4.2))
    dq = m["digital_share_quarterly"]
    ax.plot(dq.index, dq.values * 100, marker="o", ms=5, lw=2.5, color="#059669")
    ax.fill_between(dq.index, dq.values * 100, alpha=0.15, color="#059669")
    ax.set_title("Digital adoption — Online + Mobile share of transactions by quarter")
    ax.set_ylabel("Digital share (%)")
    ax.set_ylim(0, 100)
    ax.tick_params(axis="x", rotation=45)
    for x, y in zip(dq.index, dq.values * 100):
        ax.annotate(f"{y:.0f}%", (x, y), textcoords="offset points",
                    xytext=(0, 8), ha="center", fontsize=9, fontweight="bold")
    fig.tight_layout()
    figs["Digital adoption by quarter"] = fig

    return figs


# ------------------------------------------------------------------ utility

def metrics_to_jsonable(m):
    """Convert the metrics dict into JSON-serializable primitives."""
    out = {}
    for k, v in m.items():
        if isinstance(v, pd.Series):
            out[k] = {str(i): (float(x) if isinstance(x, (np.floating, float)) else x)
                      for i, x in v.items()}
        elif isinstance(v, pd.DataFrame):
            out[k] = v.reset_index().to_dict(orient="records")
        elif isinstance(v, dict):
            out[k] = v
        else:
            out[k] = v
    return out


def main(data_dir: Path, out_dir: Path):
    from analysis import load_data, analyze, metrics_to_jsonable  # noqa
    txns, _ = load_data(data_dir)
    m, figs = analyze(txns)
    out_dir.mkdir(parents=True, exist_ok=True)
    charts_dir = out_dir / "charts"
    charts_dir.mkdir(exist_ok=True)
    for name, fig in figs.items():
        slug = name.lower().replace(" ", "_")
        fig.savefig(charts_dir / f"{slug}.png", bbox_inches="tight")
        plt.close(fig)
    with open(out_dir / "analysis_results.json", "w") as f:
        json.dump(metrics_to_jsonable(m), f, indent=2, default=str)
    print(f"Saved {len(figs)} charts -> {charts_dir}")
    print(f"Saved metrics JSON  -> {out_dir / 'analysis_results.json'}")
    print(f"Total volume: ${m['total_volume']:,.0f} | "
          f"Digital share 2025: {m['digital_share_2025']:.1%} | "
          f"Avg processing: {m['avg_processing_time']:.1f} min")


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(Path(__file__).parent))
    data_dir = Path(__file__).parent / "data"
    if not (data_dir / "transactions.csv").exists():
        print("data/transactions.csv not found — run generate_data.py first.")
        raise SystemExit(1)
    main(data_dir, Path(__file__).parent / "output")
