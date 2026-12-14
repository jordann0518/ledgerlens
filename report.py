#!/usr/bin/env python3
"""
report.py — Build a polished standalone HTML insights report for LedgerLens.

Runs the full pipeline (generates data if missing, analyzes, renders)
and writes report.html: KPI cards, a written "key findings" narrative,
a data-backed recommendations section, data tables, and matplotlib charts
embedded as base64 PNGs so the file is fully self-contained.
"""

import base64
import io
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

import sys
sys.path.insert(0, str(Path(__file__).parent))
from analysis import load_data, analyze  # noqa: E402
from generate_data import main as generate_data  # noqa: E402

HERE = Path(__file__).parent


def fig_to_base64(fig) -> str:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight")
    plt.close(fig)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def money(x: float) -> str:
    return f"${x:,.0f}"


def month_name(ym: str) -> str:
    # "2025-12" -> "December 2025"
    return pd.to_datetime(ym).strftime("%B %Y")


def build_findings(m: dict) -> list[str]:
    tc = m["top_channel_growth"]
    seg = m["segment_stats"]
    prem = seg.loc["Premier"]
    return [
        f"Transaction counts grew <b>{m['yoy_count_growth']:.1%}</b> year over year "
        f"({m['total_transactions']:,} transactions, {money(m['total_volume'])} in dollar "
        f"volume across {m['n_branches']} branches and {m['n_customers']:,} customers).",
        f"Digital adoption is the dominant trend: Online + Mobile grew from "
        f"<b>{m['digital_share_2024']:.0%}</b> of transactions in 2024 to "
        f"<b>{m['digital_share_2025']:.0%}</b> in 2025 (+{m['digital_share_change']*100:.0f} pts). "
        f"<b>{tc['channel']}</b> is the fastest-growing channel at "
        f"<b>+{tc['growth']:.0%} YoY</b> ({tc['count_2024']:,} &rarr; {tc['count_2025']:,} "
        f"transactions), while in-branch volume "
        f"{'grew' if m['branch_growth']['growth'] >= 0 else 'shrank'} "
        f"{m['branch_growth']['growth']:+.0%} over the same period.",
        f"The efficiency gap is stark: the average in-branch transaction takes "
        f"<b>{m['branch_avg_processing']:.1f} minutes</b> vs. "
        f"<b>{m['digital_avg_processing']:.1f} minutes</b> on digital channels — "
        f"in-branch handling is <b>{m['processing_ratio']:.1f}&times; slower</b>. Every "
        f"transaction that moves to digital frees up branch capacity.",
        f"<b>{m['slowest_branch']}</b> ({m['slowest_branch_state']}) is the network's "
        f"slowest branch at <b>{m['slowest_branch_time']:.1f} minutes</b> per transaction "
        f"vs. a network median of {m['network_median_processing']:.1f} minutes — roughly "
        f"<b>{m['slowest_branch_excess_minutes']:,.0f} excess staff-minutes a year</b> at its "
        f"current volume. Its digital share is only {m['slowest_branch_digital']:.0%}, so "
        f"customers there still default to the counter.",
        f"<b>{m['top_product']}</b> is the largest product line at "
        f"{money(m['product_stats'].loc[m['top_product'], 'volume'])} "
        f"({m['top_product_share']:.1%} of dollar volume), and "
        f"<b>{m['top_state']}</b> is the largest state at {m['top_state_share']:.1%} of "
        f"volume. The biggest digital laggard is <b>{m['lowest_digital_state']}</b> "
        f"({m['lowest_digital_share']:.0%} digital) vs. {m['highest_digital_state']} at "
        f"{m['highest_digital_share']:.0%}.",
        f"<b>{m['slowest_type']}</b> is the slowest transaction type at "
        f"{m['slowest_type_time']:.1f} minutes on average, and "
        f"<b>{m['slowest_product']}</b> is the slowest product line at "
        f"{m['slowest_product_time']:.1f} minutes — both are paperwork-heavy flows and "
        f"the clearest automation candidates.",
        f"Premier customers (5+ lifetime transactions) are only "
        f"{prem['customers'] / m['n_customers']:.1%} of customers but drive "
        f"<b>{prem['volume_share']:.1%} of dollar volume</b>, averaging "
        f"{prem['txns_per_customer']:.1f} transactions each vs. "
        f"{m['avg_txns_per_customer']:.1f} overall. The repeat rate is "
        f"<b>{m['repeat_rate']:.1%}</b>.",
        f"<b>{month_name(m['peak_month'])}</b> was the peak month at "
        f"{m['peak_month_transactions']:,} transactions "
        f"({money(m['peak_month_volume'])}). Seasonal peaks are predictable — staffing "
        f"and digital prompts should be planned around them, not reacted to.",
    ]


def build_recommendations(m: dict) -> list[str]:
    return [
        f"<b>Fix the slowest branch first.</b> {m['slowest_branch']} averages "
        f"{m['slowest_branch_time']:.1f} min per transaction vs. a "
        f"{m['network_median_processing']:.1f}-min network median — about "
        f"{m['slowest_branch_excess_minutes']:,.0f} excess staff-minutes a year. Send a "
        f"process-improvement review there before spending anywhere else: shadow the "
        f"counter, map the steps, and find what the fastest branch "
        f"({m['fastest_branch']}, {m['fastest_branch_time']:.1f} min) does differently.",
        f"<b>Push digital adoption where it lags.</b> {m['lowest_digital_state']} is at "
        f"{m['lowest_digital_share']:.0%} digital vs. {m['highest_digital_state']} at "
        f"{m['highest_digital_share']:.0%}. A targeted in-branch prompt — staff offering "
        f"a 2-minute mobile enrollment during routine visits — closes that gap, and "
        f"every converted transaction saves ~{m['branch_avg_processing'] - m['digital_avg_processing']:.0f} minutes of branch time.",
        f"<b>Automate the paperwork-heavy flows.</b> {m['slowest_type']} "
        f"({m['slowest_type_time']:.1f} min) and {m['slowest_product']} "
        f"({m['slowest_product_time']:.1f} min) are the slowest flows in the network. "
        f"Pre-filled digital forms and e-signatures for these two alone would cut "
        f"the longest queues in the branch.",
        f"<b>Ride the channel shift, don't fight it.</b> {m['top_channel_growth']['channel']} "
        f"grew {m['top_channel_growth']['growth']:.0%} YoY while branch volume "
        f"{'grew' if m['branch_growth']['growth'] >= 0 else 'fell'} "
        f"{m['branch_growth']['growth']:+.0%}. Staff branches for advice and complex "
        f"transactions — the work customers actually come in for — and let digital "
        f"absorb routine volume.",
        f"<b>Staff to the seasonal peak.</b> {month_name(m['peak_month'])} ran "
        f"{m['peak_month_transactions']:,} transactions. Build the staffing plan around "
        f"the predictable tax-season and December peaks instead of reacting after "
        f"wait times spike.",
    ]


def kpi_cards(m: dict) -> str:
    cards = [
        ("Transactions", f"{m['total_transactions']:,}"),
        ("Dollar volume", money(m["total_volume"])),
        ("Branches", f"{m['n_branches']}"),
        ("Avg processing time", f"{m['avg_processing_time']:.1f} min"),
        ("Digital share (2025)", f"{m['digital_share_2025']:.0%}"),
        ("YoY volume growth", f"{m['yoy_volume_growth']:.1%}"),
    ]
    return "\n".join(
        f'<div class="kpi"><div class="kpi-label">{label}</div>'
        f'<div class="kpi-value">{value}</div></div>'
        for label, value in cards)


def df_to_html_table(df: pd.DataFrame, formatters: dict | None = None) -> str:
    df = df.copy()
    if formatters:
        for col, fn in formatters.items():
            if col in df.columns:
                df[col] = df[col].map(fn)
    return df.to_html(classes="data", border=0, index=False)


def main() -> Path:
    data_dir = HERE / "data"
    if not (data_dir / "transactions.csv").exists():
        print("Dataset not found — generating it now...")
        generate_data(data_dir)

    txns, _ = load_data(data_dir)
    m, figs = analyze(txns)
    encoded = {name: fig_to_base64(fig) for name, fig in figs.items()}

    findings_html = "\n".join(f"<li>{f}</li>" for f in build_findings(m))
    recs_html = "\n".join(f"<li>{r}</li>" for r in build_recommendations(m))

    br_tbl = m["branch_stats"].reset_index().rename(columns={
        "branch": "Branch", "state": "State", "transactions": "Transactions",
        "volume": "Dollar volume", "avg_processing": "Avg processing (min)",
        "digital_share": "Digital share", "median_processing": "Median processing (min)"})
    br_tbl = br_tbl[["Branch", "State", "Transactions", "Dollar volume",
                     "Avg processing (min)", "Median processing (min)", "Digital share"]]
    br_html = df_to_html_table(br_tbl, {
        "Dollar volume": money, "Avg processing (min)": lambda x: f"{x:.1f}",
        "Median processing (min)": lambda x: f"{x:.1f}",
        "Digital share": lambda x: f"{x:.0%}", "Transactions": lambda x: f"{x:,}"})

    prod_tbl = m["product_stats"].reset_index().rename(columns={
        "product_line": "Product line", "transactions": "Transactions",
        "volume": "Dollar volume", "avg_amount": "Avg amount",
        "avg_processing": "Avg processing (min)", "share": "Volume share"})
    prod_html = df_to_html_table(prod_tbl, {
        "Dollar volume": money, "Avg amount": money,
        "Avg processing (min)": lambda x: f"{x:.1f}",
        "Volume share": lambda x: f"{x:.1%}", "Transactions": lambda x: f"{x:,}"})

    chan_tbl = m["channel_stats"].reset_index().rename(columns={
        "channel": "Channel", "transactions": "Transactions",
        "volume": "Dollar volume", "avg_processing": "Avg processing (min)",
        "avg_amount": "Avg amount", "share": "Share of transactions"})
    chan_html = df_to_html_table(chan_tbl, {
        "Dollar volume": money, "Avg amount": money,
        "Avg processing (min)": lambda x: f"{x:.1f}",
        "Share of transactions": lambda x: f"{x:.1%}",
        "Transactions": lambda x: f"{x:,}"})

    state_tbl = m["state_stats"].reset_index().rename(columns={
        "state": "State", "transactions": "Transactions",
        "volume": "Dollar volume", "avg_processing": "Avg processing (min)",
        "digital_share": "Digital share"})
    state_html = df_to_html_table(state_tbl, {
        "Dollar volume": money, "Avg processing (min)": lambda x: f"{x:.1f}",
        "Digital share": lambda x: f"{x:.0%}", "Transactions": lambda x: f"{x:,}"})

    sections = [
        ("Monthly transaction volume",
         "Transaction counts climb steadily with a tax-season bump each spring and a "
         "December peak. The 3-month rolling average shows the underlying growth "
         "trend beneath the seasonality."),
        ("Channel mix shift",
         "The story of the two years: digital (Online + Mobile) steadily takes share "
         "from the branch, while ATM holds roughly flat. Every point of share that "
         "moves to digital is branch capacity freed up."),
        ("Processing time by channel",
         "In-branch transactions are the slowest by a wide margin. Digital channels "
         "process the same transaction types in a fraction of the time."),
        ("Processing time by branch",
         "Most branches cluster near the network median — the highlighted branch is "
         "the outlier. That gap is a process-improvement opportunity, not a staffing "
         "problem: same products, same systems, very different times."),
        ("Volume by product line",
         "Mortgage and business lending dominate dollar volume even though everyday "
         "checking moves dominate transaction counts."),
        ("Volume by state",
         "Volume follows footprint size, with Florida — home to HQ — leading."),
        ("Customer segment behavior",
         "Premier customers (5+ lifetime transactions) drive a disproportionate "
         "share of dollar volume through frequency, not ticket size."),
        ("Digital adoption by quarter",
         "Digital share rises every single quarter. There is no plateau in the data "
         "— the shift is still accelerating into 2025."),
    ]
    sections_html = "\n".join(
        f'<section><h2>{title}</h2><p class="caption">{caption}</p>'
        f'<img src="data:image/png;base64,{encoded[title]}" alt="{title}"></section>'
        for title, caption in sections)

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>LedgerLens — Community Bank Operations &amp; Business Intelligence Report</title>
<style>
  :root {{ --ink: #1f2937; --muted: #6b7280; --accent: #065f46; --bg: #f8fafc; }}
  * {{ box-sizing: border-box; }}
  body {{ font-family: -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
         color: var(--ink); background: var(--bg); margin: 0; line-height: 1.6; }}
  .wrap {{ max-width: 1020px; margin: 0 auto; padding: 32px 20px 64px; }}
  header {{ background: linear-gradient(135deg, #064e3b, #059669); color: #fff;
            border-radius: 14px; padding: 36px 32px; margin-bottom: 28px; }}
  header h1 {{ margin: 0 0 8px; font-size: 30px; }}
  header p {{ margin: 4px 0; opacity: .92; }}
  .kpis {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
           gap: 12px; margin-bottom: 28px; }}
  .kpi {{ background: #fff; border-radius: 10px; padding: 16px;
          box-shadow: 0 1px 3px rgba(0,0,0,.08); }}
  .kpi-label {{ font-size: 12px; color: var(--muted); text-transform: uppercase;
                letter-spacing: .04em; }}
  .kpi-value {{ font-size: 24px; font-weight: 700; margin-top: 4px; }}
  h2 {{ font-size: 21px; margin: 0 0 6px; }}
  section, .panel {{ background: #fff; border-radius: 12px; padding: 24px;
                     margin-bottom: 22px; box-shadow: 0 1px 3px rgba(0,0,0,.08); }}
  .caption {{ color: var(--muted); margin-top: 0; }}
  img {{ max-width: 100%; height: auto; display: block; margin: 8px auto 0; }}
  ul.findings {{ padding-left: 20px; }}
  ul.findings li, ol.recs li {{ margin-bottom: 10px; }}
  ol.recs {{ padding-left: 20px; }}
  table.data {{ border-collapse: collapse; width: 100%; font-size: 14px; }}
  table.data th {{ background: #ecfdf5; color: #065f46; text-align: left;
                   padding: 10px 12px; }}
  table.data td {{ padding: 9px 12px; border-top: 1px solid #e5e7eb; }}
  table.data tr:nth-child(even) td {{ background: #f9fafb; }}
  footer {{ color: var(--muted); font-size: 13px; margin-top: 12px; }}
  code {{ background: #ecfdf5; padding: 2px 6px; border-radius: 4px; font-size: 13px; }}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <h1>LedgerLens — Community Bank Operations &amp; Business Intelligence</h1>
    <p>Two years of branch transactions ({m['date_min']} &rarr; {m['date_max']}) ·
    {m['total_transactions']:,} transactions · {m['n_branches']} branches ·
    {m['n_customers']:,} customers</p>
    <p>Generated with Python (pandas, matplotlib, seaborn). All data is synthetic,
    modeled on realistic community-bank dynamics: a branch-to-digital channel
    shift, seasonal volume patterns, and branch-level efficiency differences.</p>
  </header>

  <div class="kpis">{kpi_cards(m)}</div>

  <div class="panel">
    <h2>Key findings</h2>
    <ul class="findings">{findings_html}</ul>
  </div>

  <div class="panel">
    <h2>Recommendations</h2>
    <ol class="recs">{recs_html}</ol>
  </div>

  {sections_html}

  <div class="panel">
    <h2>Branch efficiency</h2>
    {br_html}
  </div>

  <div class="panel">
    <h2>Product lines</h2>
    {prod_html}
  </div>

  <div class="panel">
    <h2>Channels</h2>
    {chan_html}
  </div>

  <div class="panel">
    <h2>States</h2>
    {state_html}
  </div>

  <footer>
    Built by Jordan Nix · Stack: Python, pandas, matplotlib, seaborn ·
    Reproduce with <code>python run_all.py</code> · All data is synthetic —
    no real customer or bank data is used.
  </footer>
</div>
</body>
</html>"""

    out = HERE / "report.html"
    out.write_text(html, encoding="utf-8")
    print(f"Wrote {out} ({out.stat().st_size / 1024:.0f} KB)")
    return out


if __name__ == "__main__":
    main()
