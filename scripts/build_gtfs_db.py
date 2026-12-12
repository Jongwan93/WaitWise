# scripts/build_gtfs_db.py

"""
Load the TTC GTFS zip into a SQLite file for the app server.

Usage:
    python scripts/build_gtfs_db.py
    python scripts/build_gtfs_db.py --zip path/to/gtfs.zip --out path/to/ttc.sqlite
"""

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.transit.gtfs import Gtfs, build_database  # noqa: E402

DEFAULT_ZIP = ROOT / "data" / "raw" / "gtfs" / "merged" / "completegtfs.zip"
DEFAULT_OUT = ROOT / "data" / "processed" / "gtfs" / "ttc.sqlite"


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[1])
    parser.add_argument("--zip", type=Path, default=DEFAULT_ZIP)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    start = time.time()
    counts = build_database(args.zip, args.out)
    for table, n in counts.items():
        print(f"{table:15s} {n:>10,}")

    gtfs = Gtfs(args.out)
    info = gtfs.feed_info()
    gtfs.close()
    size_mb = args.out.stat().st_size / 1e6
    print(f"\nFeed {info['version']}, valid {info['start_date']} to {info['end_date']}")
    print(f"Saved: {args.out} ({size_mb:.0f} MB, {time.time() - start:.0f} s)")


if __name__ == "__main__":
    main()
