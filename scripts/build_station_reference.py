# scripts/build_station_reference.py

"""
Create data/reference/subway_stations.csv from the TTC GTFS schedule.

Run this only when the subway network changes (new or renamed stations).
The output is kept in git so it can be reviewed like code.

Usage:
    python scripts/build_station_reference.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.data.stations import LINE_NAMES, ROOT, STATIONS_PATH, build_station_reference


def main():
    reference = build_station_reference()
    STATIONS_PATH.parent.mkdir(parents=True, exist_ok=True)
    reference.to_csv(STATIONS_PATH, index=False)

    print(f"Saved: {STATIONS_PATH.relative_to(ROOT)}")
    print(f"Unique stations: {reference['station'].nunique()}")
    for line, name in LINE_NAMES.items():
        print(f"  {name}: {(reference['line'] == line).sum()} stations")


if __name__ == "__main__":
    main()
