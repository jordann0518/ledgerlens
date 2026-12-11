#!/usr/bin/env python3
"""run_all.py — Run the full pipeline: generate data -> analyze -> report."""
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).parent))

from generate_data import main as generate_data  # noqa: E402
from analysis import main as analyze_data  # noqa: E402
from report import main as build_report  # noqa: E402

if __name__ == "__main__":
    data_dir = Path(__file__).parent / "data"
    out_dir = Path(__file__).parent / "output"
    generate_data(data_dir)
    print()
    analyze_data(data_dir, out_dir)
    print()
    build_report()
    print("\nDone! Open report.html in a browser.")
