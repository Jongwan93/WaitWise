# src/data/stations.py

"""
Subway station reference data and station-name matching.

The TTC delay logs write station names by hand, so the same station appears
in many forms ("BLOOR STATION", "YONGE BD STATION", "KENNEDY BD STATION - P",
"YORKDLAE STATION", ...). This module maps those raw names to one official
station name taken from the TTC GTFS schedule.

Two reference files live in data/reference/ and are kept in git:
    subway_stations.csv          official stations, one row per (station, line)
    subway_station_aliases.csv   hand-written aliases: old names, TTC shorthand
"""

import difflib
import re
import zipfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
REFERENCE_DIR = ROOT / "data" / "reference"
STATIONS_PATH = REFERENCE_DIR / "subway_stations.csv"
ALIASES_PATH = REFERENCE_DIR / "subway_station_aliases.csv"
GTFS_PATH = ROOT / "data" / "raw" / "gtfs" / "merged" / "completegtfs.zip"

LINE_NAMES = {
    "1": "Line 1 Yonge-University",
    "2": "Line 2 Bloor-Danforth",
    "3": "Line 3 Scarborough",
    "4": "Line 4 Sheppard",
}

# Line 3 (Scarborough RT) closed in July 2023, so it is not in the current GTFS.
# Coordinates are left empty except for Kennedy, which is shared with Line 2.
LINE3_STATIONS = [
    "Kennedy",
    "Lawrence East",
    "Ellesmere",
    "Midland",
    "Scarborough Centre",
    "McCowan",
]


# ---------------------------------------------------------------------------
# Reference table
# ---------------------------------------------------------------------------


def build_station_reference(gtfs_path=GTFS_PATH):
    """
    Build the official station list from the GTFS schedule.

    A GTFS "station" (location_type=1) is the parent of its platforms
    (location_type=0). We find every platform served by a Line 1, 2 or 4
    trip, then take its parent station. Returns one row per (station, line).
    """
    with zipfile.ZipFile(gtfs_path) as zf:
        routes = pd.read_csv(zf.open("routes.txt"), dtype=str)
        trips = pd.read_csv(zf.open("trips.txt"), dtype=str, usecols=["route_id", "trip_id"])
        stops = pd.read_csv(zf.open("stops.txt"), dtype=str)
        stop_times = pd.read_csv(
            zf.open("stop_times.txt"), dtype=str, usecols=["trip_id", "stop_id"]
        )

    subway_routes = routes[(routes["route_type"] == "1") & routes["route_short_name"].isin(LINE_NAMES)]
    subway_trips = trips[trips["route_id"].isin(subway_routes["route_id"])]
    subway_trips = subway_trips.merge(
        subway_routes[["route_id", "route_short_name"]], on="route_id"
    ).rename(columns={"route_short_name": "line"})

    platforms = (
        stop_times[stop_times["trip_id"].isin(subway_trips["trip_id"])]
        .merge(subway_trips[["trip_id", "line"]], on="trip_id")[["line", "stop_id"]]
        .drop_duplicates()
        .merge(stops[["stop_id", "stop_name", "parent_station"]], on="stop_id")
    )

    parents = stops[stops["location_type"] == "1"][["stop_id", "stop_name", "stop_lat", "stop_lon"]]
    parents = parents.rename(
        columns={"stop_id": "gtfs_station_id", "stop_name": "station", "stop_lat": "lat", "stop_lon": "lon"}
    )

    # Some platforms have no parent station in the feed (e.g. Spadina on
    # Line 1). Recover it from the platform name: "Spadina Station - ... Platform"
    no_parent = platforms["parent_station"].isna()
    platform_station_name = platforms["stop_name"].str.replace(r"\s+Station\b.*$", "", regex=True)
    name_to_id = dict(zip(parents["station"], parents["gtfs_station_id"]))
    platforms.loc[no_parent, "parent_station"] = platform_station_name[no_parent].map(name_to_id)

    unresolved = platforms[platforms["parent_station"].isna()]
    if len(unresolved):
        raise ValueError(f"Platforms without a station: {unresolved['stop_name'].tolist()}")

    reference = (
        platforms[["line", "parent_station"]]
        .drop_duplicates()
        .merge(parents, left_on="parent_station", right_on="gtfs_station_id")
        [["station", "line", "gtfs_station_id", "lat", "lon"]]
    )

    # Add Line 3, which is no longer in GTFS
    kennedy = reference[reference["station"] == "Kennedy"].iloc[0]
    line3 = pd.DataFrame(
        {
            "station": LINE3_STATIONS,
            "line": "3",
            "gtfs_station_id": [kennedy["gtfs_station_id"]] + [pd.NA] * 5,
            "lat": [kennedy["lat"]] + [pd.NA] * 5,
            "lon": [kennedy["lon"]] + [pd.NA] * 5,
        }
    )
    reference = pd.concat([reference, line3], ignore_index=True)
    return reference.sort_values(["line", "station"], ignore_index=True)


def load_station_reference(path=STATIONS_PATH):
    return pd.read_csv(path, dtype={"line": str, "gtfs_station_id": str})


def load_aliases(path=ALIASES_PATH):
    # "line" may be empty: the alias then applies to every line of that station
    return pd.read_csv(path, dtype=str, keep_default_na=False)


# ---------------------------------------------------------------------------
# Text helpers
# ---------------------------------------------------------------------------


def clean_key(text):
    """
    Turn a name into a comparison key: upper case, letters/digits only.

    "Queen's Park" -> "QUEENS PARK", "Bloor-Yonge" -> "BLOOR YONGE"
    """
    text = str(text).upper().replace("'", "").replace(".", " ")
    text = re.sub(r"[^A-Z0-9]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


# Line markers that TTC staff append to station names, e.g. "KENNEDY BD STATION"
LINE_HINT_TOKENS = {
    "YU": "1",
    "YUS": "1",
    "BD": "2",
    "SRT": "3",
    "SHP": "4",
    "SHEP": "4",
}


def parse_lines(text):
    """
    Return the set of subway lines ("1".."4") mentioned in a Line value.

    "YU" -> {"1"}, "YU/BD" -> {"1", "2"}, "95 YORK MILLS" (a bus) -> set()
    """
    if text is None or pd.isna(text):
        return set()
    key = clean_key(text)
    if re.match(r"^\d{2,3}\b", key):  # bus/streetcar route number, e.g. "95 YORK MILLS"
        return set()

    lines = set()
    tokens = key.split()
    if {"YU", "YUS", "Y"} & set(tokens) or "UNIVERSITY" in key or re.search(r"\bLINE ?1\b", key):
        lines.add("1")
    # "UNIVERSITY AND B" is "...AND BLOOR-DANFORTH" cut off by the 22-char field
    if (
        {"BD", "DB"} & set(tokens)
        or "B D" in key
        or "BLOOR" in key
        or key.endswith("AND B")
        or re.search(r"\bLINE ?2\b", key)
    ):
        lines.add("2")
    if {"SRT", "RT"} & set(tokens) or "SCARBOROUGH RAPID" in key:
        lines.add("3")
    if {"SHP", "SHEP", "SHEPPARD"} & set(tokens):
        lines.add("4")
    return lines


def lines_to_value(lines):
    """{"1"} -> "1", {"1","2"} -> "MULTI", set() -> NA"""
    if len(lines) == 1:
        return next(iter(lines))
    if len(lines) > 1:
        return "MULTI"
    return pd.NA


# ---------------------------------------------------------------------------
# Location classification
# ---------------------------------------------------------------------------

# Places that are not passenger stations: yards, buildings, emergency exits.
# Matched against clean_key() text, so "BUILD-UP" is "BUILD UP" here.
FACILITY_PATTERN = re.compile(
    r"\b(YARDS?|HOSTLER|HOSTLING|CARHOUSE|CAR HOUSE|WYE|PORTAL|BUILD ?UP|DIVISION"
    r"|SHOPS?|GARAGE|PARKING LOT|COMPLEX|BUILDING|EMERGENCY|EE|SUBSTATION"
    r"|TRANSIT CONTROL|TRAINING|MIGRATIO\w*)\b"
)

LINE_WIDE_PATTERN = re.compile(
    r"\bLINE\b|SUBWA|RAPID TRAN|SCARBOROUGH RT\b|TRANSIT COMM|TORONTO TRANSIT|SYSTEM"
    r"|YONGE[\s\-/]*UNIVERSITY|UNIVERSITY AND B|BLOOR[\s\-]*DANFORTH|\bYUS?\s*/\s*BD\b"
)

# Words that end the station-name part, e.g. "FINCH STATION PLATFORM" -> "FINCH"
QUALIFIER_PATTERN = re.compile(
    r"\s(STA(T(I(O(NS?)?)?)?)?|STN|PLATFORM|PLAT|POCKET|TAIL|CENTRE TRACK"
    r"|CENTER TRACK|TRACK|LEAVING|APPROACH\w*|TOWARDS?|EXIT\w*|ENTER\w*"
    r"|EAST SIDE|WEST SIDE|NORTH END|SOUTH END)\b.*$"
)

# "N/O DAVISVILLE" = north of Davisville; "LEAVING DON MILLS"
LEADING_PATTERN = re.compile(r"^((N|S|E|W)\s*/\s*O|LEAVING|APPROACHING|ENTERING|EXITING)\s+")

SEGMENT_SPLIT = re.compile(r"\s+(?:TO|AND|&)\s+|\s+-\s+")


class StationMatcher:
    """Map raw station text from the delay logs to official stations."""

    def __init__(self, reference, aliases, fuzzy_cutoff=0.85):
        self.fuzzy_cutoff = fuzzy_cutoff
        # key -> list of (station, line) candidates, in priority order
        self.candidates = {}

        for row in reference.itertuples():
            self._add(clean_key(row.station), row.station, row.line)

        # station -> every line it is on, e.g. "Bloor-Yonge" -> {"1", "2"}
        self.station_lines = reference.groupby("station")["line"].apply(set).to_dict()
        for row in aliases.itertuples():
            if row.station not in self.station_lines:
                raise ValueError(f"Alias {row.alias!r} points to unknown station {row.station!r}")
            lines = [row.line] if row.line else sorted(self.station_lines[row.station])
            for line in lines:
                self._add(clean_key(row.alias), row.station, line)

        self.keys = sorted(self.candidates)

    def _add(self, key, station, line):
        entries = self.candidates.setdefault(key, [])
        if (station, line) not in entries:
            entries.append((station, line))

    # -- single name -------------------------------------------------------

    def match_name(self, text, line_hints=()):
        """
        Match one station name (no "TO" / "AND").

        Returns (station, line, method). line is NA when the station is on
        several lines and nothing says which one. method is one of
        exact, prefix, fuzzy, or None when nothing matched.
        """
        text = LEADING_PATTERN.sub("", text.upper().strip())
        text = QUALIFIER_PATTERN.sub("", " " + text).strip()
        text = re.sub(r"STATION$", "", text)  # glued: "DOWNSVIEWSTATION"

        tokens = clean_key(text).split()
        hints = set(line_hints)
        name_tokens = []
        for token in tokens:
            if token in LINE_HINT_TOKENS:
                hints.add(LINE_HINT_TOKENS[token])
            else:
                name_tokens.append(token)
        # Typos of "STATION" left at the end, e.g. "SATATIO", "STAITON"
        if len(name_tokens) > 1 and difflib.SequenceMatcher(None, name_tokens[-1], "STATION").ratio() >= 0.7:
            name_tokens = name_tokens[:-1]
        key = " ".join(name_tokens)
        if not key:
            return pd.NA, pd.NA, None

        method = "exact"
        found = self.candidates.get(key)
        if found is None and len(key) >= 3:
            # Truncated names: "SCARBOROUGH CTR" is cut from a 22-char field.
            # Accept when only one station starts with the key, after using
            # line hints ("LAWRENC" on Line 3 can only be Lawrence East).
            prefixed = [c for k in self.keys if k.startswith(key) for c in self.candidates[k]]
            on_hinted_line = [c for c in prefixed if c[1] in hints]
            for group in (prefixed, on_hinted_line):
                if len({station for station, _ in group}) == 1:
                    method = "prefix"
                    found = group
                    break
        if found is None:
            close = difflib.get_close_matches(key, self.keys, n=1, cutoff=self.fuzzy_cutoff)
            if close:
                method = "fuzzy"
                found = self.candidates[close[0]]
        if found is None:
            return pd.NA, pd.NA, None

        return (*self._pick(found, hints), method)

    def _pick(self, found, hints):
        """
        Choose (station, line) from candidates using line hints.

        1. Prefer candidates on a hinted line ("KENNEDY BD" -> Kennedy, Line 2).
        2. If the chosen station is on a hinted line, use that line, even when
           the alias itself points elsewhere ("YONGE" + Line=YU -> Bloor-Yonge, Line 1).
        3. Otherwise the line is known only if the candidates agree on one.
        """
        preferred = [c for c in found if c[1] in hints] or found
        station = preferred[0][0]
        hinted = hints & self.station_lines[station]
        if len(hinted) == 1:
            return station, next(iter(hinted))
        lines = {line for s, line in preferred if s == station}
        line = next(iter(lines)) if len(lines) == 1 else pd.NA
        return station, line

    # -- full location ------------------------------------------------------

    def classify(self, raw, line_raw=None):
        """
        Classify one raw Station value.

        Returns a dict with:
            location_type  station | segment | facility | line | unknown
            station        official station (start of a segment)
            station_to     end of a segment
            station_line   line implied by the station text
            match_method   exact | prefix | fuzzy | None
        """
        result = {
            "location_type": "unknown",
            "station": pd.NA,
            "station_to": pd.NA,
            "station_line": pd.NA,
            "match_method": None,
        }
        if raw is None or pd.isna(raw):
            return result

        # Text in brackets is always a note: "EGLINTON STATION (APPROACHING)"
        text = str(raw).upper().split("(")[0].strip()
        hints = parse_lines(line_raw)

        if FACILITY_PATTERN.search(clean_key(text)):
            result["location_type"] = "facility"
            return result

        only_line_tokens = set(clean_key(text).split()) <= set(LINE_HINT_TOKENS)
        if LINE_WIDE_PATTERN.search(text) or only_line_tokens:
            result["location_type"] = "line"
            result["station_line"] = lines_to_value(parse_lines(text))
            return result

        parts = [p for p in SEGMENT_SPLIT.split(text) if p.strip()]
        first = self.match_name(parts[0], hints) if parts else (pd.NA, pd.NA, None)
        if first[2] is None:
            return result

        result.update(station=first[0], station_line=first[1], match_method=first[2])
        result["location_type"] = "station"

        if len(parts) > 1:
            second = self.match_name(parts[1], hints | ({first[1]} if pd.notna(first[1]) else set()))
            is_to_split = re.search(r"\s+(TO|AND|&)\s+", text) is not None
            if second[2] is not None and second[0] != first[0]:
                result["location_type"] = "segment"
                result["station_to"] = second[0]
            elif second[2] is not None:
                pass  # both parts name the same station: "YONGE AND BLOOR"
            elif is_to_split:
                # "EGLINTON STATION TO ST": a segment whose end was cut off
                result["location_type"] = "segment"
        return result
