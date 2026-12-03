# src/realtime/collector.py

"""
Save snapshots of the TTC GTFS-Realtime feeds.

The TTC does not publish an archive of its live feeds, so anything not saved
is lost. Each run fetches every feed once and:
    - saves the response as-is (gzip) if it changed since the last run
    - skips it if its content is the same as the last saved one (the feed
      header timestamp changes on every request, so it is ignored here)
    - writes one log row per feed, so gaps and errors can be found later

Standard library only, so the server needs nothing but Python.

Layout (all times UTC, to avoid daylight saving gaps and repeats):
    <out_dir>/raw/<feed>/<YYYY-MM-DD>/<HHMMSS>.pb.gz
    <out_dir>/log/<YYYY-MM-DD>.csv
    <out_dir>/state.json        last saved hash per feed
"""

import csv
import gzip
import hashlib
import json
import os
import shutil
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

BASE_URL = "https://gtfsrt.ttc.ca"

# Feed name -> path on gtfsrt.ttc.ca (binary protobuf)
FEEDS = {
    "trip_updates": "/trips/update",
    "subway_trip_updates": "/trips/subway",
    "vehicle_positions": "/vehicles/position",
    "alerts": "/alerts/all",
}

TIMEOUT_SECONDS = 20

# Stop saving before the disk is full, so the server itself keeps working
MIN_FREE_BYTES = 2 * 1024**3

LOG_COLUMNS = ["fetched_at", "feed", "status", "bytes", "sha256", "error"]

USER_AGENT = "waitwise-collector/1.0"


def fetch_feed(url, timeout=TIMEOUT_SECONDS):
    """Return the response body as bytes. Raises on HTTP or network errors."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def feed_url(path):
    return f"{BASE_URL}{path}?format=binary"


def _read_varint(data, i):
    value = shift = 0
    while True:
        byte = data[i]
        i += 1
        value |= (byte & 0x7F) << shift
        shift += 7
        if byte < 0x80:
            return value, i


def content_hash(body):
    """
    SHA-256 of the feed without its header.

    A GTFS-Realtime FeedMessage starts with field 1 (the header, which holds a
    timestamp that changes on every request) followed by the entities. If the
    body does not start that way, the whole body is hashed.
    """
    try:
        if body[:1] == b"\x0a":
            length, start = _read_varint(body, 1)
            if start + length <= len(body):
                body = body[start + length:]
    except IndexError:
        pass
    return hashlib.sha256(body).hexdigest()


def snapshot_path(out_dir, feed, fetched_at):
    day = fetched_at.strftime("%Y-%m-%d")
    return Path(out_dir) / "raw" / feed / day / f"{fetched_at:%H%M%S}.pb.gz"


def write_atomic(path, data):
    """Write to a temp file, then rename, so a crash never leaves half a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def load_state(out_dir):
    path = Path(out_dir) / "state.json"
    if path.exists():
        return json.loads(path.read_text())
    return {}


def save_state(out_dir, state):
    write_atomic(Path(out_dir) / "state.json", json.dumps(state, indent=2).encode())


def append_log(out_dir, fetched_at, rows):
    path = Path(out_dir) / "log" / f"{fetched_at:%Y-%m-%d}.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    new_file = not path.exists()
    with path.open("a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=LOG_COLUMNS)
        if new_file:
            writer.writeheader()
        writer.writerows(rows)


def collect_once(out_dir, fetch=fetch_feed, now=None, min_free_bytes=MIN_FREE_BYTES):
    """
    Fetch every feed once. Returns the log rows (one per feed).

    status is one of:
        saved      new content, written to raw/
        unchanged  same content as the last saved snapshot, not written again
        error      the request failed (the error text is logged)
        disk_full  free space is below min_free_bytes, not written
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    fetched_at = now or datetime.now(timezone.utc)
    state = load_state(out_dir)
    rows = []

    for feed, path in FEEDS.items():
        row = {"fetched_at": fetched_at.isoformat(timespec="seconds"), "feed": feed,
               "status": "", "bytes": "", "sha256": "", "error": ""}
        try:
            body = fetch(feed_url(path))
        except Exception as error:  # any failure must not stop the other feeds
            row.update(status="error", error=f"{type(error).__name__}: {error}"[:300])
            rows.append(row)
            continue

        digest = content_hash(body)
        row.update(bytes=len(body), sha256=digest[:16])

        if state.get(feed) == digest:
            row["status"] = "unchanged"
        elif shutil.disk_usage(out_dir).free < min_free_bytes:
            row["status"] = "disk_full"
        else:
            write_atomic(snapshot_path(out_dir, feed, fetched_at), gzip.compress(body))
            state[feed] = digest
            row["status"] = "saved"
        rows.append(row)

    save_state(out_dir, state)
    append_log(out_dir, fetched_at, rows)
    return rows
