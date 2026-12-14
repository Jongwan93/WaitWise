# scripts/build_path_graph.py

"""
Build the PATH walking graph from OpenStreetMap.

    1. (with --download) save a new raw extract to data/raw/osm/path/
    2. clean the newest raw extract (or --raw FILE) into a walking graph
    3. print the cleaning report and checks
    4. save data/processed/path/graph.json and report.json, only if every
       check passes (a bad download never replaces a good graph)

See src/path/graph.py for the cleaning rules.

Usage:
    python scripts/build_path_graph.py --download
    python scripts/build_path_graph.py --raw data/raw/osm/path/<file>.json

Exit code: 0 saved, 1 a check failed, 2 no raw extract.
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.path.graph import GRAPH_DIR, build_graph, report, save_graph  # noqa: E402
from src.path.osm import RAW_DIR, download, latest_raw  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    parser.add_argument(
        "--download", action="store_true", help="download a new raw extract first"
    )
    parser.add_argument(
        "--raw", type=Path, help="raw extract to clean (default: newest)"
    )
    args = parser.parse_args()

    if args.download:
        print(f"Downloaded: {download().relative_to(ROOT)}")
    raw = args.raw or latest_raw()
    if raw is None:
        print(f"No raw extract in {RAW_DIR.relative_to(ROOT)}; run with --download")
        return 2

    graph, dropped = build_graph(json.loads(raw.read_text()), raw_name=raw.name)
    summary, checks = report(graph, dropped)
    print(json.dumps(summary, indent=2))
    for name, ok in checks.items():
        print(f"  [{'pass' if ok else 'FAIL'}] {name}")
    if not all(checks.values()):
        print("Not saved: a check failed")
        return 1

    save_graph(graph, GRAPH_DIR / "graph.json")
    (GRAPH_DIR / "report.json").write_text(
        json.dumps({"summary": summary, "checks": checks}, indent=2) + "\n"
    )
    print(f"Saved: {(GRAPH_DIR / 'graph.json').relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
