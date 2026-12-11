# LedgerLens

End-to-end business-intelligence project for a community bank: a realistic
two-year transaction dataset (~12,500 transactions across 13 branches), a
pandas analysis pipeline, and a polished standalone HTML report with
visualizations — including a data-backed recommendations section, the kind of
deliverable a Business Solutions team actually uses.

**[View the report](report.html)** — open it in any browser; all charts are
embedded, no server needed.

## Quickstart

```bash
pip install -r requirements.txt
python run_all.py        # generate data -> clean the messy export -> analyze -> build report.html
# then open report.html
```

Or run the stages individually:

```bash
python generate_data.py            # writes data/transactions.csv, data/branches.csv
python clean_data.py               # cleans messy_transactions.xlsx -> data/transactions.csv
python analysis.py                 # writes output/analysis_results.json + output/charts/
python report.py                   # writes report.html
```

## The messy spreadsheet (the honest part)

Real bank data never arrives clean. The raw export this project starts from
is **`messy_transactions.xlsx`** — the same 12,500 transactions, but the way
a real system would spit them out. It is built from the clean dataset by
**`make_messy.py`** (seeded, so it regenerates identically; `run_all.py`
rebuilds it automatically if the file is missing):

- column names that don't match anything (`Txn Date`, `Amt ($)`, `Channel `)
- the same date written three different ways (`01/05/2024`, `Jan 5, 2024`, `2024-01-05`)
- dollar amounts stored as text with `$` signs and commas, mixed in with plain numbers
- the same channel spelled `online`, `Online `, and `MOBILE`
- stray spaces in branch names, blank rows, a few duplicated rows, a junk
  `Notes` column, and a couple of rows missing values

**`clean_data.py`** fixes all of that — maps the headers, parses every date
format, strips the `$` and commas back to numbers, normalizes the channels,
trims the spaces, drops the blank rows, the duplicates, the junk column, and
the rows missing values they can't be analyzed without — and writes a clean
`data/transactions.csv`. Nothing is guessed: every fix is a format fix, and
the cleaned data comes out identical to the original dataset (verified:
12,500 rows, same totals). The report is built from the *cleaned* data, so
the whole story is "messy spreadsheet in, clean report out."

## Project layout

```
ledgerlens/
├── generate_data.py        # synthetic dataset generator (seeded, reproducible)
├── messy_transactions.xlsx # the raw export: same data, messy formatting
├── make_messy.py           # builds the messy export from the clean data (seeded)
├── clean_data.py           # cleans the messy export -> data/transactions.csv
├── analysis.py             # pandas analysis + matplotlib figures
├── report.py               # builds standalone report.html (charts base64-embedded)
├── run_all.py              # convenience: runs the whole pipeline
├── data/                   # generated CSVs (gitignored; reproducible via script)
├── report.html             # the finished report — open in a browser
└── README.md
```

## Dataset schema

**data/transactions.csv** — one row per transaction (12,500 rows)

| column | description |
|---|---|
| transaction_id | unique transaction id (`TXN-000001`) |
| date | transaction date (2024-01-01 → 2025-12-31) |
| branch / state | branch name and state (13 branches, FL/GA/AL/SC/NC/VA/TX/CO) |
| channel | `Branch`, `Online`, `Mobile`, `ATM` |
| transaction_type | `Deposit`, `Withdrawal`, `Loan Payment`, `Transfer`, `New Account` |
| product_line | `Checking`, `Savings`, `Mortgage`, `Auto Loan`, `Business Loan`, `Credit Card` |
| customer_id | unique customer id |
| customer_segment | `New` (first transaction), `Returning` (2–4), `Premier` (5+) |
| amount | transaction dollar amount |
| processing_time_minutes | end-to-end handling time for the transaction |

**data/branches.csv** — the 13-branch directory (HQ: Winter Haven, FL).

The data is synthetic but modeled on real community-bank dynamics: ~35%
volume growth over the period, a steady branch-to-digital channel shift
(digital share rises from ~44% to ~69% over the two years), tax-season deposit bumps, a December
withdrawal peak, near-zero in-branch activity on Sundays, and branch-level
efficiency differences — one branch runs materially slower than the network.

## What the analysis covers

- **Volume trend** — monthly transaction counts with a 3-month rolling average
  to separate the growth trend from seasonal peaks
- **Channel-mix shift** — monthly channel shares showing digital steadily
  taking volume from the branch, plus quarterly digital-adoption tracking
- **Processing time / efficiency** — average handling time by channel and by
  branch, with the slowest branch called out and its excess staff-minutes
  quantified (the process-improvement angle)
- **Product-line & regional performance** — dollar volume by product line and
  by state, plus the digital laggard state
- **Customer segments** — volume share, average amount, and transactions per
  customer for New / Returning / Premier
- **Recommendations** — five data-backed actions (fix the slowest branch,
  push digital adoption where it lags, automate the paperwork-heavy flows,
  staff to the seasonal peak, ride the channel shift)

## Methods

- **Why these metrics:** volume + channel mix + processing time is the
  standard branch-operations diagnostic — it answers "are we growing?",
  "where is the work moving?", and "where is time being wasted?" before any
  deeper modeling.
- **Seasonality vs. trend:** a 3-month centered rolling average on monthly
  transaction counts isolates the growth signal from the tax-season and
  December spikes, so YoY comparisons aren't distorted by calendar timing.
- **Efficiency guardrails:** branch comparisons use both mean and median
  processing time, so a few very long new-account openings can't make a
  branch look slow on their own; the slowest branch is slow across the board.
- **Segment definition:** segments are behavioral (derived from each
  customer's lifetime transaction count), not demographic — this keeps the
  analysis focused on what the business can influence (retention).
- **Reproducibility:** the generator is seeded (`--seed 42`), so every run
  produces the identical dataset; all figures and findings regenerate
  deterministically from it.

## Honest notes

- All data is **synthetic** — no real customer or bank data is used, and no
  real bank is represented. Branch names and the Southeast footprint are
  illustrative.
- Built by Jordan Nix as a portfolio piece (with AI assistance), as a
  companion to [sales-insights](https://github.com/jordann0518/sales-insights)
  — the same pipeline architecture, rebuilt around banking operations to
  demonstrate business-intelligence and process-improvement thinking.

## Tech

Python · pandas · matplotlib · seaborn · NumPy
