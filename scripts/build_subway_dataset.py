# scripts/build_subway_dataset.py

"""
Build the cleaned subway delay dataset, one step at a time.

Each step writes its output to data/processed/subway/ so it can be opened and
checked on its own:
    01_loaded.csv   all raw files combined, values unchanged

Usage:
    python scripts/build_subway_dataset.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

from src.data.subway import ROOT, load_report, load_subway_raw

OUT_DIR = ROOT / "data" / "processed" / "subway"


def print_section(title):
    print(f"\n{'=' * 60}\n{title}\n{'=' * 60}")


def step1_load():
    print_section("Step 1: load raw files")
    df = load_subway_raw()
    report = load_report(df)

    print(f"Total rows: {len(df):,}")

    with pd.option_context("display.width", 120):
        print("\nRows per file:")
        print(report["rows_per_file"].to_string())
        print("\nRows per year:")
        print(report["rows_per_year"].to_string())
        print("\nMissing values per column:")
        print(report["missing_values"].to_string())

    print(f"\n'Day' column disagrees with the date: {report['day_mismatch']} rows")
    print(f"Exact duplicate rows: {report['exact_duplicates']}")
    overlap = report["date_overlap_between_files"]
    print(f"Dates found in more than one file: {len(overlap)}")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUT_DIR / "01_loaded.csv"
    df.to_csv(out_path, index=False)
    print(f"\nSaved: {out_path.relative_to(ROOT)}")
    return df


def main():
    step1_load()


if __name__ == "__main__":
    main()
