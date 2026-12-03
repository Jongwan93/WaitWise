# scripts/collect_realtime.py

"""
Fetch every TTC GTFS-Realtime feed once and save what changed.

Run it once a minute (on the server a systemd timer does this):
    python scripts/collect_realtime.py
    python scripts/collect_realtime.py --out /srv/waitwise/realtime

Output layout is described in src/realtime/collector.py.
"""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.realtime.collector import collect_once


def main():
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("--out", default=str(ROOT / "data" / "realtime"), help="output folder")
    args = parser.parse_args()

    rows = collect_once(args.out)
    for row in rows:
        detail = row["error"] or f"{row['bytes']} bytes"
        print(f"{row['feed']:<20} {row['status']:<10} {detail}")
    # Exit code 1 only if every feed failed, so a single bad feed is not an outage
    return 1 if all(row["status"] == "error" for row in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
