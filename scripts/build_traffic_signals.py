# scripts/build_traffic_signals.py

"""
Create src/api/static/traffic_signals.geojson from City of Toronto Open Data.

The dashboard map draws one traffic light per point when "Traffic signals" is
switched on. Run this only when the signals should be refreshed. The output is
kept in git so it can be reviewed like code.

Source: "Traffic Signals Tabular" (Open Government Licence - Toronto).

Usage:
    python scripts/build_traffic_signals.py
"""

import json
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "src" / "api" / "static" / "traffic_signals.geojson"

CKAN_API = "https://ckan0.cf.opendata.inter.prod-toronto.ca/api/3/action/package_show"
PACKAGE = "traffic-signals-tabular"
RESOURCE = "Traffic Signal - 4326.geojson"
USER_AGENT = "WaitWise-data-downloader/1.0"

# The source has the odd misplaced point; keep only those inside Toronto
WEST, SOUTH, EAST, NORTH = -79.65, 43.57, -79.10, 43.86


def get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.load(resp)


def signal_points(features):
    """Sorted, unique [lon, lat] of every signal in Toronto, rounded to about 1 m."""
    points = set()
    for feature in features:
        geometry = feature.get("geometry") or {}
        coordinates = geometry.get("coordinates") or []
        if geometry.get("type") == "Point":
            coordinates = [coordinates]
        for lon, lat in coordinates:
            if WEST < lon < EAST and SOUTH < lat < NORTH:
                points.add((round(lon, 5), round(lat, 5)))
    return [list(p) for p in sorted(points)]


def main():
    meta = get_json(f"{CKAN_API}?id={PACKAGE}")["result"]
    url = next(r["url"] for r in meta["resources"] if r["name"] == RESOURCE)
    points = signal_points(get_json(url)["features"])

    # One point per line, so a refresh shows up as a readable diff
    lines = ",\n".join(json.dumps(p) for p in points)
    OUTPUT.write_text('{"type": "MultiPoint", "coordinates": [\n' + lines + "\n]}\n")

    print(f"Saved: {OUTPUT.relative_to(ROOT)}")
    print(f"Signals: {len(points)} (source refreshed {meta.get('last_refreshed', '?')[:10]})")


if __name__ == "__main__":
    main()
