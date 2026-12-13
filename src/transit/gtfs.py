# src/transit/gtfs.py

"""
TTC schedule (GTFS) in a SQLite file the app server can query.

The GTFS zip is ~340 MB unpacked (stop_times alone is 3.3 million rows), too
big to hold in memory on a small server. build_database() streams it into
SQLite once; the server then opens the file and reads only what a request
needs. Standard library only.

Tables (GTFS names, only the columns the app uses):
    routes, stops, trips, calendar, calendar_dates, shapes, feed_info
    stop_times   times in seconds after midnight of the service day
                 (GTFS allows 25:10:00 for trips running past midnight)
    stop_routes  derived: which route and direction stops at each stop,
                 with the most common headsign

Places: a subway station is one "parent" stop with a stop per platform. For
nearby search, platforms are grouped under their station, so Bloor-Yonge shows
once with its lines instead of four platforms.
"""

import csv
import io
import math
import os
import sqlite3
import zipfile
from pathlib import Path

# GTFS route_type -> app mode. Lines 5 and 6 (light rail) have route_type 0.
MODES = {0: "streetcar", 1: "subway", 3: "bus"}

COMPASS = ("North", "South", "East", "West")

SCHEMA = """
CREATE TABLE feed_info (
    publisher TEXT, start_date TEXT, end_date TEXT, version TEXT
);
CREATE TABLE routes (
    route_id TEXT PRIMARY KEY, short_name TEXT, long_name TEXT,
    route_type INTEGER, color TEXT, text_color TEXT
);
CREATE TABLE stops (
    stop_id TEXT PRIMARY KEY, stop_code TEXT, name TEXT, lat REAL, lon REAL,
    location_type INTEGER, parent_station TEXT
);
CREATE TABLE trips (
    trip_id TEXT PRIMARY KEY, route_id TEXT, service_id TEXT, headsign TEXT,
    direction_id INTEGER, shape_id TEXT
);
CREATE TABLE stop_times (
    trip_id TEXT, stop_sequence INTEGER, stop_id TEXT,
    arrival INTEGER, departure INTEGER,
    PRIMARY KEY (trip_id, stop_sequence)
) WITHOUT ROWID;
CREATE TABLE calendar (
    service_id TEXT PRIMARY KEY, monday INTEGER, tuesday INTEGER,
    wednesday INTEGER, thursday INTEGER, friday INTEGER, saturday INTEGER,
    sunday INTEGER, start_date TEXT, end_date TEXT
);
CREATE TABLE calendar_dates (
    service_id TEXT, date TEXT, exception_type INTEGER
);
CREATE TABLE shapes (
    shape_id TEXT, seq INTEGER, lat REAL, lon REAL,
    PRIMARY KEY (shape_id, seq)
) WITHOUT ROWID;
"""

INDEXES = """
CREATE INDEX stop_times_by_stop ON stop_times (stop_id, arrival);
CREATE INDEX stops_by_lat ON stops (lat);
CREATE INDEX stops_by_parent ON stops (parent_station);
CREATE INDEX trips_by_route ON trips (route_id, direction_id);
CREATE TABLE stop_routes AS
    SELECT stop_id, route_id, direction_id, headsign, trips
    FROM (
        SELECT st.stop_id, t.route_id, t.direction_id, t.headsign,
               COUNT(*) AS trips,
               ROW_NUMBER() OVER (
                   PARTITION BY st.stop_id, t.route_id, t.direction_id
                   ORDER BY COUNT(*) DESC, t.headsign
               ) AS rank
        FROM stop_times st JOIN trips t USING (trip_id)
        GROUP BY st.stop_id, t.route_id, t.direction_id, t.headsign
    )
    WHERE rank = 1;
CREATE INDEX stop_routes_by_stop ON stop_routes (stop_id);
"""

# table -> (GTFS file, [(GTFS column, converter)])
_text = str


def _int_or_none(value):
    return int(value) if value != "" else None


def _float_or_none(value):
    return float(value) if value != "" else None


def _none_if_empty(value):
    return value or None


def compass_direction(headsign):
    """"North - 29 Dufferin towards Wilson Station" -> "North". Subway headsigns have none."""
    first = (headsign or "").split(" - ", 1)[0]
    return first if first in COMPASS and first != headsign else None


def gtfs_seconds(value):
    """'25:10:05' -> 90605. Hours can pass 24 for trips after midnight."""
    if value == "":
        return None
    h, m, s = value.strip().split(":")
    return int(h) * 3600 + int(m) * 60 + int(s)


TABLES = {
    "feed_info": ("feed_info.txt", [
        ("feed_publisher_name", _text), ("feed_start_date", _text),
        ("feed_end_date", _text), ("feed_version", _text),
    ]),
    "routes": ("routes.txt", [
        ("route_id", _text), ("route_short_name", _text), ("route_long_name", _text),
        ("route_type", int), ("route_color", _text), ("route_text_color", _text),
    ]),
    "stops": ("stops.txt", [
        ("stop_id", _text), ("stop_code", _text), ("stop_name", _text),
        ("stop_lat", _float_or_none), ("stop_lon", _float_or_none),
        ("location_type", _int_or_none), ("parent_station", _none_if_empty),
    ]),
    "trips": ("trips.txt", [
        ("trip_id", _text), ("route_id", _text), ("service_id", _text),
        ("trip_headsign", _text), ("direction_id", _int_or_none), ("shape_id", _text),
    ]),
    "stop_times": ("stop_times.txt", [
        ("trip_id", _text), ("stop_sequence", int), ("stop_id", _text),
        ("arrival_time", gtfs_seconds), ("departure_time", gtfs_seconds),
    ]),
    "calendar": ("calendar.txt", [
        ("service_id", _text), ("monday", int), ("tuesday", int), ("wednesday", int),
        ("thursday", int), ("friday", int), ("saturday", int), ("sunday", int),
        ("start_date", _text), ("end_date", _text),
    ]),
    "calendar_dates": ("calendar_dates.txt", [
        ("service_id", _text), ("date", _text), ("exception_type", int),
    ]),
    "shapes": ("shapes.txt", [
        ("shape_id", _text), ("shape_pt_sequence", int),
        ("shape_pt_lat", float), ("shape_pt_lon", float),
    ]),
}


def _rows(zf, filename, columns):
    with zf.open(filename) as raw:
        reader = csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8-sig"))
        for record in reader:
            yield tuple(convert(record[name]) for name, convert in columns)


def build_database(zip_path, db_path):
    """
    Load a GTFS zip into a new SQLite file. Returns row counts per table.

    Written to a temp file and renamed at the end, so a server reading the old
    file never sees a half-built one.
    """
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = db_path.with_suffix(db_path.suffix + ".tmp")
    tmp.unlink(missing_ok=True)

    counts = {}
    con = sqlite3.connect(tmp)
    try:
        con.executescript("PRAGMA journal_mode = OFF; PRAGMA synchronous = OFF;")
        con.executescript(SCHEMA)
        with zipfile.ZipFile(zip_path) as zf:
            for table, (filename, columns) in TABLES.items():
                marks = ",".join("?" * len(columns))
                con.executemany(f"INSERT INTO {table} VALUES ({marks})",
                                _rows(zf, filename, columns))
                counts[table] = con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        con.executescript(INDEXES)
        counts["stop_routes"] = con.execute("SELECT COUNT(*) FROM stop_routes").fetchone()[0]
        con.commit()
    finally:
        con.close()
    os.replace(tmp, db_path)
    return counts


# -- queries -------------------------------------------------------------------

EARTH_RADIUS_M = 6_371_000


def distance_m(lat1, lon1, lat2, lon2):
    """Great-circle distance in metres."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(a))


class Gtfs:
    """Read-only queries on a database made by build_database()."""

    def __init__(self, db_path):
        uri = f"file:{Path(db_path).resolve()}?mode=ro"
        self.con = sqlite3.connect(uri, uri=True, check_same_thread=False)
        self.con.row_factory = sqlite3.Row

    def close(self):
        self.con.close()

    def feed_info(self):
        return dict(self.con.execute("SELECT * FROM feed_info").fetchone())

    def nearby_places(self, lat, lon, radius_m=500, limit=20):
        """
        Stations and stops within radius_m, nearest first.

        Each place: id, name, lat, lon, distance_m, modes (sorted), routes
        (short names, sorted) and directions. Platforms are grouped under their
        station.

        directions tells apart the stops on each side of a street, which share a
        name: [{"direction": "North", "routes": ["29", "929"]}, ...], the largest
        group first. A route serving the stop both ways is in both groups. It is
        empty for a station, which serves every direction.
        """
        dlat = radius_m / 111_320
        dlon = radius_m / (111_320 * math.cos(math.radians(lat)))
        rows = self.con.execute(
            """
            SELECT COALESCE(p.stop_id, s.stop_id) AS place_id,
                   COALESCE(p.name, s.name) AS name,
                   COALESCE(p.lat, s.lat) AS lat, COALESCE(p.lon, s.lon) AS lon,
                   s.parent_station, r.short_name, r.route_type, sr.headsign
            FROM stops s
            JOIN stop_routes sr ON sr.stop_id = s.stop_id
            JOIN routes r ON r.route_id = sr.route_id
            LEFT JOIN stops p ON p.stop_id = s.parent_station
            WHERE s.lat BETWEEN ? AND ? AND s.lon BETWEEN ? AND ?
            """,
            (lat - dlat, lat + dlat, lon - dlon, lon + dlon),
        ).fetchall()

        places = {}
        for row in rows:
            place = places.setdefault(row["place_id"], {
                "id": row["place_id"], "name": row["name"],
                "lat": row["lat"], "lon": row["lon"],
                "distance_m": round(distance_m(lat, lon, row["lat"], row["lon"])),
                "modes": set(), "routes": set(), "directions": {},
                "station": row["parent_station"] is not None,
            })
            place["modes"].add(MODES.get(row["route_type"], "other"))
            place["routes"].add(row["short_name"])
            direction = compass_direction(row["headsign"])
            if direction:
                place["directions"].setdefault(direction, set()).add(row["short_name"])

        nearby = [p for p in places.values() if p["distance_m"] <= radius_m]
        nearby.sort(key=lambda p: p["distance_m"])
        for place in nearby:
            place["modes"] = sorted(place["modes"])
            place["routes"] = sorted(place["routes"], key=route_sort_key)
            groups = [] if place.pop("station") else place["directions"].items()
            place["directions"] = sorted(
                ({"direction": d, "routes": sorted(r, key=route_sort_key)} for d, r in groups),
                key=lambda g: (-len(g["routes"]), COMPASS.index(g["direction"])))
        return nearby[:limit]

    def place_routes(self, place_id):
        """
        Every route, direction and boarding stop at a place: the choices for a
        favourite (stop_id + route_id + direction_id).
        """
        rows = self.con.execute(
            """
            SELECT s.stop_id, s.name AS stop_name, sr.route_id, r.short_name,
                   r.long_name, r.route_type, r.color, sr.direction_id, sr.headsign
            FROM stops s
            JOIN stop_routes sr ON sr.stop_id = s.stop_id
            JOIN routes r ON r.route_id = sr.route_id
            WHERE s.stop_id = ? OR s.parent_station = ?
            """,
            (place_id, place_id),
        ).fetchall()
        result = [dict(row) | {"mode": MODES.get(row["route_type"], "other")} for row in rows]
        result.sort(key=lambda r: (route_sort_key(r["short_name"]), r["direction_id"]))
        return result


    # -- schedule lookups used for live arrivals ------------------------------

    def services_on(self, day):
        """service_ids running on a date (calendar plus calendar_dates exceptions)."""
        ymd = day.strftime("%Y%m%d")
        weekday = day.strftime("%A").lower()
        rows = self.con.execute(
            f"SELECT service_id FROM calendar WHERE {weekday} = 1 "
            "AND start_date <= ? AND end_date >= ?",
            (ymd, ymd),
        ).fetchall()
        services = {r[0] for r in rows}
        for service_id, kind in self.con.execute(
            "SELECT service_id, exception_type FROM calendar_dates WHERE date = ?", (ymd,)
        ):
            if kind == 1:
                services.add(service_id)
            elif kind == 2:
                services.discard(service_id)
        return services

    def trips(self, trip_ids):
        """trip_id -> {route_id, direction_id, headsign, mode} for the ids that exist."""
        trip_ids = list(set(trip_ids))
        found = {}
        for start in range(0, len(trip_ids), 500):
            chunk = trip_ids[start:start + 500]
            marks = ",".join("?" * len(chunk))
            for row in self.con.execute(
                f"SELECT t.trip_id, t.route_id, t.direction_id, t.headsign, r.route_type "
                f"FROM trips t JOIN routes r USING (route_id) WHERE t.trip_id IN ({marks})",
                chunk,
            ):
                found[row["trip_id"]] = dict(row) | {"mode": MODES.get(row["route_type"], "other")}
        return found

    def scheduled_seconds(self, trip_id, stop_id, stop_sequence=None):
        """
        Scheduled arrival at a stop, in seconds after the service day starts.

        Uses stop_sequence when it points at this stop, otherwise the trip's
        first visit to the stop. None if the trip or stop is not in the schedule.
        """
        if stop_sequence is not None:
            row = self.con.execute(
                "SELECT stop_id, arrival, departure FROM stop_times "
                "WHERE trip_id = ? AND stop_sequence = ?",
                (trip_id, stop_sequence),
            ).fetchone()
            if row is not None and row["stop_id"] == stop_id:
                return row["arrival"] if row["arrival"] is not None else row["departure"]
        row = self.con.execute(
            "SELECT arrival, departure FROM stop_times WHERE trip_id = ? AND stop_id = ? "
            "ORDER BY stop_sequence LIMIT 1",
            (trip_id, stop_id),
        ).fetchone()
        if row is None:
            return None
        return row["arrival"] if row["arrival"] is not None else row["departure"]

    def scheduled_at_stop(self, stop_id, service_ids, from_seconds, to_seconds):
        """
        Scheduled visits to a stop between two times of one service day.

        Returns rows with trip_id, route_id, direction_id, headsign, arrival
        (seconds after the service day starts), oldest first.
        """
        if not service_ids:
            return []
        services = list(service_ids)
        marks = ",".join("?" * len(services))
        rows = self.con.execute(
            f"""
            SELECT st.trip_id, t.route_id, t.direction_id, t.headsign, r.route_type,
                   COALESCE(st.arrival, st.departure) AS arrival
            FROM stop_times st JOIN trips t USING (trip_id) JOIN routes r USING (route_id)
            WHERE st.stop_id = ? AND st.arrival BETWEEN ? AND ?
              AND t.service_id IN ({marks})
            ORDER BY st.arrival
            """,
            [stop_id, from_seconds, to_seconds, *services],
        ).fetchall()
        return [dict(r) | {"mode": MODES.get(r["route_type"], "other")} for r in rows]


    # -- route map -----------------------------------------------------------

    def route(self, route_id):
        """Route details, or None if the route is not in the schedule."""
        row = self.con.execute("SELECT * FROM routes WHERE route_id = ?", (route_id,)).fetchone()
        if row is None:
            return None
        return dict(row) | {"mode": MODES.get(row["route_type"], "other")}

    def stop(self, stop_id):
        """One stop: {stop_id, name, lat, lon, parent_station}, or None."""
        row = self.con.execute(
            "SELECT stop_id, name, lat, lon, parent_station FROM stops WHERE stop_id = ?",
            (stop_id,),
        ).fetchone()
        return dict(row) if row else None

    def place_stop_ids(self, stop_id):
        """A stop, its station and every platform of that station."""
        stop = self.stop(stop_id)
        if stop is None:
            return set()
        place_id = stop["parent_station"] or stop_id
        rows = self.con.execute(
            "SELECT stop_id FROM stops WHERE stop_id = ? OR parent_station = ?",
            (place_id, place_id),
        ).fetchall()
        return {stop_id, place_id} | {row["stop_id"] for row in rows}

    def trip_stops(self, trip_id):
        """Stops of a trip in order: [{stop_id, name, lat, lon, stop_sequence}]."""
        rows = self.con.execute(
            "SELECT s.stop_id, s.name, s.lat, s.lon, st.stop_sequence "
            "FROM stop_times st JOIN stops s USING (stop_id) "
            "WHERE st.trip_id = ? ORDER BY st.stop_sequence",
            (trip_id,),
        ).fetchall()
        return [dict(r) for r in rows]

    def route_shapes(self, route_id, direction_id, min_share=0.0):
        """
        Lines to draw for a route direction: [{shape_id, trips, points}], most
        used first. points is [[lat, lon], ...].

        A route has many shape variants (branches, short turns, trips to and
        from the garage); min_share keeps only those used by at least that
        share of the direction's trips.
        """
        counts = self.con.execute(
            "SELECT shape_id, COUNT(*) AS trips FROM trips "
            "WHERE route_id = ? AND direction_id = ? GROUP BY shape_id ORDER BY trips DESC",
            (route_id, direction_id),
        ).fetchall()
        total = sum(r["trips"] for r in counts)
        shapes = []
        for row in counts:
            if row["trips"] < min_share * total:
                continue
            points = self.con.execute(
                "SELECT lat, lon FROM shapes WHERE shape_id = ? ORDER BY seq",
                (row["shape_id"],),
            ).fetchall()
            shapes.append({
                "shape_id": row["shape_id"], "trips": row["trips"],
                "points": [[p["lat"], p["lon"]] for p in points],
            })
        return shapes


def route_sort_key(short_name):
    """Numeric route names in number order (2 before 10), others after."""
    return (0, int(short_name), "") if short_name.isdigit() else (1, 0, short_name)
