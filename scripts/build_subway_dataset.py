# scripts/build_subway_dataset.py

"""
Build the cleaned subway delay dataset, one step at a time.

Each step writes its output to data/processed/subway/ so it can be opened and
checked on its own:
    01_loaded.csv            all raw files combined, values unchanged
    02_normalized.csv        + location type, station, line, bound
    02_station_mapping.csv   one row per distinct raw station text -> result
    03_clean.csv             exact duplicates removed, cleaned columns and flags added
    03_removed_rows.csv      every removed row, with the reason
    04_checks.csv            validation checks: rows found and what they mean
    04_rows_by_month.csv     rows per month (finds missing or thin months)
    04_rows_by_station_year.csv  rows per station per year

Usage:
    python scripts/build_subway_dataset.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

from src.data.stations import StationMatcher, load_aliases, load_station_reference
from src.data.subway import (
    ROOT,
    clean_report,
    clean_subway,
    load_delay_codes,
    load_report,
    load_subway_raw,
    normalize_report,
    normalize_subway,
    run_checks,
    supplements_now_official,
    validation_tables,
)

OUT_DIR = ROOT / "data" / "processed" / "subway"


def print_section(title):
    print(f"\n{'=' * 60}\n{title}\n{'=' * 60}")


def print_table(title, table):
    print(f"\n{title}:")
    with pd.option_context("display.width", 120, "display.max_rows", 100):
        print(table.to_string())


def save(df, name):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUT_DIR / name
    df.to_csv(path, index=False)
    print(f"Saved: {path.relative_to(ROOT)}")


def step1_load():
    print_section("Step 1: load raw files")
    df = load_subway_raw()
    report = load_report(df)

    print(f"Total rows: {len(df):,}")
    print_table("Rows per file", report["rows_per_file"])
    print_table("Rows per year", report["rows_per_year"])
    print_table("Missing values per column", report["missing_values"])
    print(f"\n'Day' column disagrees with the date: {report['day_mismatch']} rows")
    print(f"Exact duplicate rows: {report['exact_duplicates']}")
    print(f"Dates found in more than one file: {len(report['date_overlap_between_files'])}\n")

    save(df, "01_loaded.csv")
    return df


def step2_normalize(df):
    print_section("Step 2: normalize line, station, bound")
    matcher = StationMatcher(load_station_reference(), load_aliases())
    df, mapping = normalize_subway(df, matcher)
    report = normalize_report(df, mapping)

    print(f"Stations found: {report['stations_found']} (reference has 75)")
    print_table("Rows by location type", report["rows_by_location_type"])
    print_table("Rows by match method", report["rows_by_match_method"])
    print_table("Rows by line", report["rows_by_line"])
    print_table("Where the line came from", report["rows_by_line_source"])
    print(f"\nLine column disagrees with the station: {report['line_conflicts']} rows")
    print_table("Rows by bound", report["rows_by_bound"])
    print_table("Most common unknown locations", report["top_unknown"])
    print_table("Fuzzy matches (check these)", report["fuzzy_matches"])
    print()

    save(df, "02_normalized.csv")
    save(mapping, "02_station_mapping.csv")
    return df


def step3_clean(df):
    print_section("Step 3: clean")
    clean, removed = clean_subway(df, load_delay_codes())
    report = clean_report(df, clean, removed)

    print(f"Rows before: {report['rows_before']:,}")
    print(f"Rows after:  {report['rows_after']:,}")
    print_table("Removed rows by reason", report["removed_by_reason"])
    print(f"\n'Day' column corrected from the date: {report['day_mismatch']} rows")
    print(f"Negative minutes: {report['negative_minutes']} rows")
    print_table("Placeholder minutes (length unknown)", report["placeholder_rows"])
    print_table("Flagged rows (kept, marked in their own column)", report["flags"])
    print(f"\nRows with a code description: {report['code_coverage']:.1%}")
    print_table("Rows by code status", report["rows_by_code_status"])
    print_table("Most common codes without a description", report["top_codes_without_description"])
    if len(report["codes_not_listed"]):
        print_table(
            "Codes in no table (add to data/reference/subway_code_supplements.csv)",
            report["codes_not_listed"],
        )
    now_official = supplements_now_official()
    if now_official:
        print(f"\nNow in the TTC tables, remove from the supplements file: {now_official}")
    print_table("Rows by code category", report["rows_by_code_category"])
    print()

    save(clean, "03_clean.csv")
    save(removed, "03_removed_rows.csv")
    return clean


def step4_validate(clean):
    print_section("Step 4: validate (read-only)")
    checks = run_checks(clean, load_station_reference()["station"])
    tables = validation_tables(clean)

    print_table("Checks", checks)
    print_table("Rows by line and year", tables["rows_by_line_year"])
    print_table("Rows by hour", tables["rows_by_hour"])
    print_table("Rows by weekday", tables["rows_by_weekday"])
    print_table("Share of 0-minute rows by year", tables["zero_delay_share_by_year"])
    print_table("Delay minutes (percentiles)", tables["delay_percentiles"])
    print_table("Longest delays", tables["longest_delays"])
    months = tables["rows_by_month"]
    print_table("Months with the fewest rows", months.nsmallest(5, "rows"))
    print()

    save(checks, "04_checks.csv")
    save(months, "04_rows_by_month.csv")
    save(tables["rows_by_station_year"].reset_index(), "04_rows_by_station_year.csv")


def main():
    df = step1_load()
    df = step2_normalize(df)
    clean = step3_clean(df)
    step4_validate(clean)


if __name__ == "__main__":
    main()
