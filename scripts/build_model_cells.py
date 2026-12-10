# scripts/build_model_cells.py

"""
Build the Model 1 cell table from the cleaned subway data.

Needs data/processed/subway/03_clean.csv (run build_subway_dataset.py first).
Writes to data/processed/model/:
    subway_cells.csv               one row per station, line, service day, time band
    subway_cells_excluded.csv      incident rows not placed in a cell, with the reason

Usage:
    python scripts/build_model_cells.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

from src.data.stations import load_station_reference
from src.data.subway import ROOT
from src.model.cells import (
    DELAY_THRESHOLD,
    build_cells,
    cells_report,
    date_range,
    label_cells,
    select_incidents,
)

CLEAN_PATH = ROOT / "data" / "processed" / "subway" / "03_clean.csv"
OUT_DIR = ROOT / "data" / "processed" / "model"


def load_clean(path=CLEAN_PATH):
    return pd.read_csv(
        path,
        dtype={"line": str, "code": str, "station": str},
        parse_dates=["incident_at", "date"],
        low_memory=False,
    )


def print_table(title, table):
    print(f"\n{title}:")
    print(table.to_string())


def main():
    clean = load_clean()
    reference = load_station_reference()

    incidents, excluded = select_incidents(clean, reference)
    cells = label_cells(build_cells(reference, *date_range(clean)), incidents)
    report = cells_report(cells, excluded)

    print(f"Cells: {report['cells']:,} ({report['station_lines']} station-lines, "
          f"{report['first_day']} to {report['last_day']})")
    print(f"Incidents placed in a cell: {len(incidents):,} "
          f"({int(incidents['is_delay'].sum()):,} of {DELAY_THRESHOLD}+ min)")
    print(f"Share of cells with a {DELAY_THRESHOLD}+ min delay: {report['delay_rate']:.2%}")
    print(f"Share of cells with two or more: {report['cells_with_two_or_more_delays']:.2%}")
    print_table("Rows not placed in a cell, by reason", report["excluded_by_reason"])
    print_table(f"... of which {DELAY_THRESHOLD}+ min delays", report["excluded_delays_by_reason"])
    for name in ["band", "line", "weekday", "year"]:
        print_table(f"Delay share by {name}", report[f"delay_rate_by_{name}"].map("{:.2%}".format))

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for df, name in [(cells, "subway_cells.csv"), (excluded, "subway_cells_excluded.csv")]:
        path = OUT_DIR / name
        df.to_csv(path, index=False)
        print(f"Saved: {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
