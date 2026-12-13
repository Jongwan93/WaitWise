# src/api/live.py

"""
The data every API request reads: the schedule database and the latest
realtime feeds.

A background thread calls LiveData.refresh() every REFRESH_SECONDS. Each
refresh fetches the four feeds once, parses them and builds lookup indexes,
then swaps them in, so requests never wait for the TTC and never see half an
update. If a feed fails, the last good copy is kept and the error is shown in
/api/status.

Schedule: on the server, WAITWISE_GTFS_DIR points at the folder kept by
update_gtfs.py and the version covering today is used (re-checked on every
refresh, so a new timetable is picked up on its first day). For local
development, WAITWISE_GTFS_DB points at one database file.
"""

import os
import threading
import time
from datetime import datetime
from pathlib import Path

from src.realtime.collector import FEEDS, fetch_feed, feed_url
from src.transit.alerts import Alerts
from src.transit.gtfs import Gtfs
from src.transit.gtfs_update import active_feed
from src.transit.realtime import TORONTO, index_predictions, parse_feed
from src.transit.vehicles import index_vehicles

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_GTFS_DB = ROOT / "data" / "processed" / "gtfs" / "ttc.sqlite"

REFRESH_SECONDS = int(os.environ.get("WAITWISE_REFRESH_SECONDS", "20"))

LIVE_FEEDS = ["trip_updates", "subway_trip_updates", "vehicle_positions", "alerts"]


def now_epoch():
    return int(time.time())


class GtfsSource:
    """Opens the right schedule database and reopens it when that changes."""

    def __init__(self, gtfs_dir=None, gtfs_db=None):
        self.gtfs_dir = Path(gtfs_dir) if gtfs_dir else None
        self.gtfs_db = Path(gtfs_db) if gtfs_db else DEFAULT_GTFS_DB
        self.path = None
        self.gtfs = None
        self.stale = False

    @classmethod
    def from_env(cls):
        return cls(os.environ.get("WAITWISE_GTFS_DIR"), os.environ.get("WAITWISE_GTFS_DB"))

    def current(self, today=None):
        """The database for today (opened or reopened if needed)."""
        if self.gtfs_dir is not None:
            today = today or datetime.now(TORONTO).date()
            feed, self.stale = active_feed(self.gtfs_dir, today)
            path = feed["path"]
        else:
            path = self.gtfs_db
        if path != self.path:
            self.gtfs = Gtfs(path)  # the old connection closes when no request uses it
            self.path = path
        return self.gtfs


class LiveData:
    def __init__(self, gtfs_source, fetch=fetch_feed):
        self.gtfs_source = gtfs_source
        self.fetch = fetch
        self.gtfs = gtfs_source.current()
        self.predictions = {}
        self.vehicles = {}
        self.alerts = Alerts()
        self.feeds = {name: {"fetched_at": None, "entities": None, "error": None}
                      for name in LIVE_FEEDS}
        self._messages = {}
        self._stop = threading.Event()

    def refresh(self):
        """Fetch every live feed once and swap in the new indexes."""
        self.gtfs = self.gtfs_source.current()
        for name in LIVE_FEEDS:
            try:
                message = parse_feed(self.fetch(feed_url(FEEDS[name])))
            except Exception as error:  # keep the last good copy
                self.feeds[name]["error"] = f"{type(error).__name__}: {error}"[:200]
                continue
            self._messages[name] = message
            self.feeds[name] = {"fetched_at": now_epoch(), "entities": len(message.entity),
                                "error": None}

        trip_feeds = [self._messages[n] for n in ("trip_updates", "subway_trip_updates")
                      if n in self._messages]
        self.predictions = index_predictions(*trip_feeds)
        if "vehicle_positions" in self._messages:
            self.vehicles = index_vehicles(self._messages["vehicle_positions"])
        if "alerts" in self._messages:
            self.alerts = Alerts(self._messages["alerts"])

    def status(self):
        now = now_epoch()
        info = self.gtfs.feed_info()
        return {
            "server_time": now,
            "gtfs": {"version": info["version"], "start_date": info["start_date"],
                     "end_date": info["end_date"], "stale": self.gtfs_source.stale},
            "feeds": {
                name: feed | {"age_seconds": now - feed["fetched_at"]
                              if feed["fetched_at"] else None}
                for name, feed in self.feeds.items()
            },
        }

    def run_forever(self):
        while not self._stop.is_set():
            try:
                self.refresh()
            except Exception as error:  # never let the refresh thread die
                print(f"refresh failed: {type(error).__name__}: {error}", flush=True)
            self._stop.wait(REFRESH_SECONDS)

    def start(self):
        thread = threading.Thread(target=self.run_forever, name="live-refresh", daemon=True)
        thread.start()
        return thread

    def stop(self):
        self._stop.set()
