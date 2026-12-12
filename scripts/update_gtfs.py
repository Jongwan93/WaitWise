# scripts/update_gtfs.py

"""
Download the TTC GTFS if a new one is published, and build its database.

Run daily on the server by waitwise-gtfs.timer. Safe to run any time: it does
nothing if the portal has no new file.

Usage:
    python scripts/update_gtfs.py --dir /srv/waitwise/gtfs
"""

import argparse
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.transit.gtfs_update import active_feed, update  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[1])
    parser.add_argument("--dir", type=Path, default=ROOT / "data" / "gtfs")
    args = parser.parse_args()

    summary = update(args.dir)
    print(f"Portal file: {summary['last_modified']} ({summary['status']})")
    for version in summary["built"]:
        print(f"Built: {version}")
    for version in summary["pruned"]:
        print(f"Removed ended database: {version}")

    feed, stale = active_feed(args.dir, date.today())
    print(f"Active today: {feed['version']} ({feed['start_date']} to {feed['end_date']})")
    if stale:
        print("WARNING: no published schedule covers today; using the newest one")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
