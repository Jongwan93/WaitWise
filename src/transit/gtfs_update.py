# src/transit/gtfs_update.py

"""
Keep the TTC schedule (GTFS) up to date on the server.

The TTC publishes a new GTFS about every 6 weeks on the City of Toronto open
data portal. Each one covers a fixed date range (feed_info start/end date),
and it may be published before or after its start date. So:
    - every published version is kept, never overwritten
    - the server uses the version whose date range covers the service day
    - if none covers it (the next one is late), the newest one is used and
      flagged as stale

Layout:
    <data_dir>/zips/<version>.zip       every GTFS ever downloaded (kept: the
                                        realtime archive needs the schedule
                                        that was valid on each day)
    <data_dir>/feeds/<version>.sqlite   query database per version (rebuilt
                                        from the zip if deleted)
    <data_dir>/state.json               last_modified of the last download

Standard library only.
"""

import csv
import io
import json
import os
import sqlite3
import urllib.request
import zipfile
from datetime import date, timedelta
from pathlib import Path

from src.transit.gtfs import build_database

CKAN_API = "https://ckan0.cf.opendata.inter.prod-toronto.ca/api/3/action/package_show"
GTFS_PACKAGE = "merged-gtfs-ttc-routes-and-schedules"
GTFS_RESOURCE_NAME = "Complete GTFS"

REQUIRED_FILES = {"routes.txt", "stops.txt", "trips.txt", "stop_times.txt", "feed_info.txt"}

# Databases of versions that ended more than this many days ago are deleted
# (their zips are kept). One day covers trips running past midnight.
KEEP_ENDED_DAYS = 1

USER_AGENT = "waitwise-server/1.0"
TIMEOUT_SECONDS = 120


def get_json(url):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        return json.load(response)


def download_file(url, dest):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response, \
            open(dest, "wb") as f:
        while chunk := response.read(1 << 20):
            f.write(chunk)


def latest_resource(fetch_json=get_json):
    """The newest GTFS zip on the portal: {"url", "last_modified"}."""
    meta = fetch_json(f"{CKAN_API}?id={GTFS_PACKAGE}")["result"]
    for resource in meta["resources"]:
        if resource.get("name") == GTFS_RESOURCE_NAME:
            return {"url": resource["url"], "last_modified": resource["last_modified"]}
    raise RuntimeError(f"No '{GTFS_RESOURCE_NAME}' resource in {GTFS_PACKAGE}")


def read_feed_info(zip_path):
    """feed_info.txt of a GTFS zip as a dict (version, start_date, end_date)."""
    with zipfile.ZipFile(zip_path) as zf:
        missing = REQUIRED_FILES - set(zf.namelist())
        if missing:
            raise ValueError(f"GTFS zip is missing {sorted(missing)}")
        text = zf.read("feed_info.txt").decode("utf-8-sig")
    row = next(csv.DictReader(io.StringIO(text)))
    return {
        "version": row["feed_version"],
        "start_date": row["feed_start_date"],
        "end_date": row["feed_end_date"],
    }


def _load_state(data_dir):
    path = data_dir / "state.json"
    return json.loads(path.read_text()) if path.exists() else {}


def _save_state(data_dir, state):
    tmp = data_dir / "state.json.tmp"
    tmp.write_text(json.dumps(state, indent=2))
    os.replace(tmp, data_dir / "state.json")


def _ymd(value):
    return date(int(value[:4]), int(value[4:6]), int(value[6:]))


def feeds(data_dir):
    """Every built database: [{"version", "start_date", "end_date", "path"}], oldest first."""
    found = []
    for path in sorted((Path(data_dir) / "feeds").glob("*.sqlite")):
        con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        try:
            start, end, version = con.execute(
                "SELECT start_date, end_date, version FROM feed_info"
            ).fetchone()
        finally:
            con.close()
        found.append({"version": version, "start_date": _ymd(start),
                      "end_date": _ymd(end), "path": path})
    return sorted(found, key=lambda f: f["start_date"])


def active_feed(data_dir, service_day):
    """
    The database to use on a service day, and whether it is stale.

    Among versions covering the day, the one that started last wins (a newer
    version replaces an older one from its start date). If none covers it,
    the newest one is returned with stale=True.
    """
    available = feeds(data_dir)
    if not available:
        raise FileNotFoundError(f"No GTFS database in {data_dir}/feeds")
    covering = [f for f in available if f["start_date"] <= service_day <= f["end_date"]]
    if covering:
        return covering[-1], False
    return max(available, key=lambda f: f["end_date"]), True


def _build_missing(data_dir, today=None):
    """Build a database for every kept zip that has none. Returns versions built."""
    built = []
    for zip_path in sorted((data_dir / "zips").glob("*.zip")):
        db = data_dir / "feeds" / f"{zip_path.stem}.sqlite"
        if not db.exists() and _ymd(read_feed_info(zip_path)["end_date"]) >= _cutoff(today):
            build_database(zip_path, db)
            built.append(zip_path.stem)
    return built


def _cutoff(today=None):
    return (today or date.today()) - timedelta(days=KEEP_ENDED_DAYS)


def prune(data_dir, today=None):
    """Delete databases of versions that ended before the cutoff. Zips stay."""
    removed = []
    for feed in feeds(data_dir):
        if feed["end_date"] < _cutoff(today):
            feed["path"].unlink()
            removed.append(feed["version"])
    return removed


def update(data_dir, fetch_json=get_json, download=download_file, today=None):
    """
    Download the GTFS if the portal has a new one, then build and prune.

    Returns a summary dict; status is "new", "unchanged" or "same_version"
    (re-published with the same feed_version).
    """
    data_dir = Path(data_dir)
    for sub in ("zips", "feeds"):
        (data_dir / sub).mkdir(parents=True, exist_ok=True)
    state = _load_state(data_dir)
    resource = latest_resource(fetch_json)
    summary = {"last_modified": resource["last_modified"], "status": "unchanged"}

    if resource["last_modified"] != state.get("last_modified"):
        part = data_dir / "download.zip.part"
        download(resource["url"], part)
        info = read_feed_info(part)  # raises on a broken or incomplete zip
        target = data_dir / "zips" / f"{info['version']}.zip"
        if target.exists():
            part.unlink()
            summary["status"] = "same_version"
        else:
            os.replace(part, target)
            summary["status"] = "new"
        summary["version"] = info["version"]
        _save_state(data_dir, {"last_modified": resource["last_modified"],
                               "version": info["version"]})

    summary["built"] = _build_missing(data_dir, today)
    summary["pruned"] = prune(data_dir, today)
    return summary
