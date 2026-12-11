#!/usr/bin/env python3
"""run_all.py — Run the full pipeline: generate data -> analyze -> report."""
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).parent))

try:
    from generate_data import main as generate_data  # noqa: E402
    from make_messy import main as make_messy  # noqa: E402
    from clean_data import main as clean_data  # noqa: E402
    from analysis import main as analyze_data  # noqa: E402
    from report import main as build_report  # noqa: E402
except ImportError as e:
    # Most common first-run failure: requirements were never installed.
    # Say so plainly instead of dumping a traceback.
    missing = getattr(e, "name", "a required package")
    print(f"Missing required package: {missing}")
    print("Install everything first with:")
    print("    pip install -r requirements.txt")
    print("Then run this again:")
    print("    python run_all.py")
    raise SystemExit(1)

if __name__ == "__main__":
    project_dir = Path(__file__).parent
    data_dir = project_dir / "data"
    out_dir = project_dir / "output"
    messy_path = project_dir / "messy_transactions.xlsx"
    generate_data(data_dir)
    print()
    if not messy_path.exists():
        # fresh clone: rebuild the raw export from the clean data
        make_messy(messy_path, data_dir)
        print()
    clean_data(messy_path, data_dir)
    print()
    analyze_data(data_dir, out_dir)
    print()
    build_report()
    print("\nDone! Open report.html in a browser.")
