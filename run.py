#!/usr/bin/env python3
"""Double-click launcher for LedgerLens (Windows).

Does the same thing as run_all.py, but waits at the end so the window
doesn't vanish, and opens the finished report in the browser.

Why this instead of a .bat file: Windows Smart App Control blocks .bat
files downloaded from the internet. A .py file runs the same way when you
double-click it, and Windows doesn't block it.
"""
import subprocess
import sys
import webbrowser
from pathlib import Path

PROJECT_DIR = Path(__file__).parent


def run(cmd, label):
    print(f"\n--- {label} ---")
    result = subprocess.run(cmd, cwd=PROJECT_DIR)
    if result.returncode != 0:
        print(f"\nSomething went wrong during: {label}")
        print("Please copy the error above for troubleshooting.")
        input("\nPress Enter to close...")
        sys.exit(1)


def main():
    print("LedgerLens - building your report")
    print("=================================")
    run([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"],
        "Installing the helper packages")
    run([sys.executable, "run_all.py"], "Running the pipeline")
    report = PROJECT_DIR / "report.html"
    print("\nDone! Opening the report in your browser...")
    webbrowser.open(report.as_uri())
    input("\nPress Enter to close...")


if __name__ == "__main__":
    main()
