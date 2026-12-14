# src/path/osm.py

"""
Download the OpenStreetMap data behind PATH directions.

PATH (downtown Toronto's underground walkway) has no official open dataset,
but it is mapped in OpenStreetMap: corridors, tunnels, steps, escalators and
elevators with their levels. One Overpass query fetches everything walkable
around PATH (streets included, to bridge gaps), named buildings for
landmarks, entrances and elevators.

Raw files are saved exactly as Overpass returned them and never changed:
    <raw_dir>/<osm timestamp>.json      e.g. 2026-12-13T00-28-13Z.json
    <raw_dir>/query.overpassql          the query that produced them

OpenStreetMap data is (c) OpenStreetMap contributors, under the ODbL.

Standard library only.
"""

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw" / "osm" / "path"

OVERPASS_URL = "https://overpass-api.de/api/interpreter"
USER_AGENT = "WaitWise-data-downloader/1.0"
TIMEOUT_SECONDS = 300

# PATH runs from Queens Quay to Dundas, Spadina to Jarvis; this box adds a
# margin of a few hundred metres on every side
SOUTH, WEST, NORTH, EAST = 43.636, -79.398, 43.666, -79.368

QUERY = f"""[out:json][timeout:180][bbox:{SOUTH},{WEST},{NORTH},{EAST}];
(
  way["highway"];
  way["indoor"];
  way["railway"="platform"];
  way["building"]["name"];
  relation["building"]["name"];
  node["entrance"];
  node["railway"="subway_entrance"];
  node["highway"="elevator"];
  node["door"];
);
out body;
>;
out skel qt;
"""

# The public Overpass server turns requests away when busy; wait and retry
RETRY_WAITS_SECONDS = (15, 30, 60, 120)


def fetch(query=QUERY, url=OVERPASS_URL):
    """The Overpass response for the query, as bytes."""
    body = urllib.parse.urlencode({"data": query}).encode()
    for wait in (0, *RETRY_WAITS_SECONDS):
        time.sleep(wait)
        request = urllib.request.Request(
            url, data=body, headers={"User-Agent": USER_AGENT}
        )
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
                data = response.read()
        except urllib.error.HTTPError as error:
            if error.code in (429, 502, 503, 504):
                continue
            raise
        if data.lstrip().startswith(b"{"):
            return data
    raise RuntimeError("Overpass is busy; try again later")


def raw_name(data):
    """File name for a response, from the time of the OSM data it holds."""
    stamp = json.loads(data)["osm3s"]["timestamp_osm_base"]
    return stamp.replace(":", "-") + ".json"


def download(raw_dir=RAW_DIR, query=QUERY):
    """Save a new raw extract (if the data changed) and return its path."""
    raw_dir = Path(raw_dir)
    raw_dir.mkdir(parents=True, exist_ok=True)
    data = fetch(query)
    path = raw_dir / raw_name(data)
    if not path.exists():
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(data)
        os.replace(tmp, path)
    (raw_dir / "query.overpassql").write_text(query)
    return path


def latest_raw(raw_dir=RAW_DIR):
    """Newest raw extract, or None. Names sort by time."""
    files = sorted(Path(raw_dir).glob("*.json"))
    return files[-1] if files else None
