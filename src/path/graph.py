# src/path/graph.py

"""
Clean a raw OpenStreetMap extract (src/path/osm.py) into a walking graph for
PATH directions.

The raw file is never changed. Every OSM way is either kept as a walkway or
dropped for exactly one reason, and the counts per reason are reported.

Kept: ways a person may walk on
    - footways, pedestrian streets and areas, paths, steps, indoor corridors,
      elevators, and streets that do not have their sidewalks mapped as
      separate ways
    - cycleways only where walking is explicitly allowed (foot=yes etc.)
    - pedestrian areas (area=yes) are walked along their outline

Dropped (reason):
    not_walkable        motorways, construction, platforms, cycle-only ways, ...
    access              access or foot is no / private / customers / delivery,
                        unless foot is yes / designated / permissive.
                        "customers" is dropped too: around PATH it is paid
                        space such as the aquarium.
    separate_sidewalk   a street whose sidewalks are their own ways
                        (sidewalk=separate, foot=use_sidepath); walking is
                        routed on those sidewalks instead
    no_sidewalk         a main street (primary/secondary/tertiary) tagged
                        with no sidewalk and no foot permission
    broken              fewer than two nodes, or a node without coordinates

Each kept way gets:
    kind         walk, steps, escalator, elevator
    sheltered    indoors, underground or covered (what PATH users want)
    underground  below street level (level < 0, layer < 0, tunnel=yes,
                 location=underground)
    levels       floor levels from the level tag, None if missing or unreadable
    oneway       1 (along the way), -1 (against it) or 0; only from foot or
                 conveying tags and from oneway on footways/steps/corridors
                 (a street's oneway is for cars and does not apply)
    incline      "up" or "down" along the way, from the incline tag
    per segment  length in metres and the named building it lies in

Known gaps in the source, reported rather than guessed:
    - many escalators have no running direction (conveying=yes without
      oneway), so those are treated as usable both ways
    - almost no PATH section has opening hours, so closures are not known

Standard library only.
"""

import json
import math
import os
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GRAPH_DIR = ROOT / "data" / "processed" / "path"

LICENSE = "Data (c) OpenStreetMap contributors, ODbL 1.0"

ROADS = {
    "living_street",
    "residential",
    "service",
    "unclassified",
    "tertiary",
    "tertiary_link",
    "secondary",
    "secondary_link",
    "primary",
    "primary_link",
}
MAIN_ROADS = {
    "tertiary",
    "tertiary_link",
    "secondary",
    "secondary_link",
    "primary",
    "primary_link",
}
PEDESTRIAN_WAYS = {"footway", "pedestrian", "path", "steps", "corridor", "elevator"}
WALKABLE = ROADS | PEDESTRIAN_WAYS

FOOT_ALLOWED = {"yes", "designated", "permissive"}
DENIED = {"no", "private", "customers", "delivery"}
ESCALATOR_CONVEYING = {"yes", "forward", "backward", "reversible"}
SHELTERED_INDOOR = {"yes", "corridor", "room", "area"}

DROP_REASONS = ("not_walkable", "access", "separate_sidewalk", "no_sidewalk", "broken")

# Checks a new graph must pass before it replaces the old one. They catch a
# broken download or query, not small map edits, so each is set well below
# the 2026-12-13 extract: 35.6 km sheltered, 21.9 km in the largest sheltered
# piece (the PATH core), 0.977 of nodes and 1.0 of PATH-named ways in the
# largest piece, 613 public entrances on the graph.
MIN_SHELTERED_KM = 25
MIN_PATH_CORE_KM = 15
MIN_LARGEST_SHARE = 0.9
MIN_PATH_NAMED_SHARE = 0.9
MIN_ENTRANCES_ON_GRAPH = 450

EARTH_RADIUS_M = 6_371_000


def distance_m(lat1, lon1, lat2, lon2):
    """Great-circle distance in metres."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = (
        math.sin((p2 - p1) / 2) ** 2
        + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    )
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(a))


# --- tags --------------------------------------------------------------------

_NUMBER = r"-?\d+(?:\.\d+)?"


def parse_levels(value):
    """Sorted floor levels from a level tag ("-1", "-1;0", "0-12"), or None."""
    if not value:
        return None
    levels = set()
    for part in value.split(";"):
        part = part.strip()
        if re.fullmatch(_NUMBER, part):
            levels.add(float(part))
        elif m := re.fullmatch(f"({_NUMBER})-({_NUMBER})", part):
            levels.update((float(m.group(1)), float(m.group(2))))
        else:
            return None
    return sorted(levels)


def _number(value):
    return float(value) if value and re.fullmatch(_NUMBER, value.strip()) else None


def _sidewalks_all_separate(tags):
    """True when every side of a street is a separate sidewalk or has none."""
    both = tags.get("sidewalk:both") or tags.get("sidewalk")
    sides = {"left": both, "right": both}
    if both in ("left", "right"):
        sides = {"left": "no", "right": "no", both: "yes"}
    elif both in ("both", "yes"):
        sides = {"left": "yes", "right": "yes"}
    for side in ("left", "right"):
        sides[side] = tags.get(f"sidewalk:{side}", sides[side])
    values = set(sides.values())
    return "separate" in values and values <= {"separate", "no", "none"}


def drop_reason(tags):
    """Why a way is not walkable, or None to keep it."""
    highway = tags.get("highway")
    foot = tags.get("foot")
    if highway == "cycleway":
        if foot not in FOOT_ALLOWED:
            return "not_walkable"
    elif highway not in WALKABLE:
        return "not_walkable"
    if foot == "use_sidepath":
        return "separate_sidewalk"
    if foot not in FOOT_ALLOWED and (foot in DENIED or tags.get("access") in DENIED):
        return "access"
    if highway in ROADS and _sidewalks_all_separate(tags):
        return "separate_sidewalk"
    if (
        highway in MAIN_ROADS
        and tags.get("sidewalk") in ("no", "none")
        and foot not in FOOT_ALLOWED
    ):
        return "no_sidewalk"
    return None


def way_kind(tags):
    highway = tags.get("highway")
    if highway == "elevator":
        return "elevator"
    if highway == "steps":
        return "escalator" if tags.get("conveying") in ESCALATOR_CONVEYING else "steps"
    return "walk"


def way_oneway(tags):
    """1, -1 or 0 for walking direction."""
    conveying = tags.get("conveying")
    if conveying == "forward":
        return 1
    if conveying == "backward":
        return -1
    value = tags.get("oneway:foot")
    if value is None and tags.get("highway") in PEDESTRIAN_WAYS:
        value = tags.get("oneway")
    return {"yes": 1, "1": 1, "-1": -1}.get(value, 0)


def is_underground(tags, levels):
    layer = _number(tags.get("layer"))
    return bool(
        (levels and levels[0] < 0)
        or (layer is not None and layer < 0)
        or tags.get("tunnel") == "yes"
        or tags.get("location") == "underground"
    )


def is_sheltered(tags, underground):
    if underground:
        return True
    if tags.get("indoor") == "no" and tags.get("covered") != "yes":
        return False
    return (
        tags.get("indoor") in SHELTERED_INDOOR
        or tags.get("highway") == "corridor"
        or tags.get("tunnel") == "building_passage"
        or tags.get("covered") == "yes"
        or tags.get("name", "").startswith("PATH")
    )


# --- buildings ---------------------------------------------------------------


def _join_rings(segments):
    """Closed rings from way node lists that meet end to end."""
    rings, open_ = [], [list(s) for s in segments if len(s) >= 2]
    while open_:
        ring = open_.pop()
        while ring[0] != ring[-1]:
            for i, s in enumerate(open_):
                if s[0] == ring[-1]:
                    ring += s[1:]
                elif s[-1] == ring[-1]:
                    ring += s[-2::-1]
                elif s[-1] == ring[0]:
                    ring = s[:-1] + ring
                elif s[0] == ring[0]:
                    ring = s[:0:-1] + ring
                else:
                    continue
                open_.pop(i)
                break
            else:
                break  # cannot close it
        if ring[0] == ring[-1] and len(ring) >= 4:
            rings.append(ring)
    return rings


def _ring_area(ring):
    """Area in square degrees (only used to rank nested buildings)."""
    return abs(sum(a[1] * b[0] - b[1] * a[0] for a, b in zip(ring, ring[1:]))) / 2


def _inside(lat, lon, ring):
    inside = False
    for (lat1, lon1), (lat2, lon2) in zip(ring, ring[1:]):
        if (lat1 > lat) != (lat2 > lat):
            if lon < lon1 + (lat - lat1) * (lon2 - lon1) / (lat2 - lat1):
                inside = not inside
    return inside


def named_buildings(elements, coords):
    """[{id, name, rings}] for buildings with a name; rings are [(lat, lon)]."""
    ways = {e["id"]: e for e in elements if e["type"] == "way"}
    found = []
    for e in elements:
        tags = e.get("tags", {})
        if "building" not in tags or "name" not in tags:
            continue
        if e["type"] == "way":
            node_rings = _join_rings([e["nodes"]])
            key = f"w{e['id']}"
        elif e["type"] == "relation":
            outers = [
                ways[m["ref"]]["nodes"]
                for m in e.get("members", [])
                if m["type"] == "way" and m.get("role") == "outer" and m["ref"] in ways
            ]
            node_rings = _join_rings(outers)
            key = f"r{e['id']}"
        else:
            continue
        rings = [
            [coords[n] for n in r] for r in node_rings if all(n in coords for n in r)
        ]
        if rings:
            found.append({"id": key, "name": tags["name"].strip(), "rings": rings})
    return found


class BuildingIndex:
    """Which named building a point lies in (the smallest, when nested)."""

    CELL = 0.002  # degrees, about 200 m

    def __init__(self, buildings):
        self.grid = {}
        self.items = []
        for b in buildings:
            for ring in b["rings"]:
                i = len(self.items)
                self.items.append((b["id"], ring, _ring_area(ring)))
                lats = [p[0] for p in ring]
                lons = [p[1] for p in ring]
                for cy in range(self._cell(min(lats)), self._cell(max(lats)) + 1):
                    for cx in range(self._cell(min(lons)), self._cell(max(lons)) + 1):
                        self.grid.setdefault((cy, cx), []).append(i)

    def _cell(self, value):
        return math.floor(value / self.CELL)

    def find(self, lat, lon):
        best = None
        for i in self.grid.get((self._cell(lat), self._cell(lon)), ()):
            key, ring, area = self.items[i]
            if (best is None or area < best[1]) and _inside(lat, lon, ring):
                best = (key, area)
        return best[0] if best else None


# --- graph -------------------------------------------------------------------


def build_graph(osm, raw_name=""):
    """Walking graph and cleaning counts from a raw Overpass response (dict)."""
    elements = osm["elements"]
    coords = {
        e["id"]: (e["lat"], e["lon"])
        for e in elements
        if e["type"] == "node" and "lat" in e
    }
    buildings = named_buildings(elements, coords)
    index = BuildingIndex(buildings)

    dropped = Counter()
    ways = []
    for e in elements:
        tags = e.get("tags", {})
        if e["type"] != "way" or "highway" not in tags:
            continue
        reason = drop_reason(tags)
        nodes = [
            n for i, n in enumerate(e["nodes"]) if i == 0 or n != e["nodes"][i - 1]
        ]
        if reason is None and (
            len(set(nodes)) < 2 or any(n not in coords for n in nodes)
        ):
            reason = "broken"
        if reason:
            dropped[reason] += 1
            continue
        levels = parse_levels(tags.get("level"))
        underground = is_underground(tags, levels)
        lengths, inside = [], []
        for a, b in zip(nodes, nodes[1:]):
            (lat1, lon1), (lat2, lon2) = coords[a], coords[b]
            lengths.append(round(distance_m(lat1, lon1, lat2, lon2), 1))
            inside.append(index.find((lat1 + lat2) / 2, (lon1 + lon2) / 2))
        ways.append(
            {
                "id": e["id"],
                "nodes": nodes,
                "kind": way_kind(tags),
                "sheltered": is_sheltered(tags, underground),
                "underground": underground,
                "levels": levels,
                "level_tag": tags.get("level"),
                "name": tags.get("name"),
                "oneway": way_oneway(tags),
                "incline": tags.get("incline")
                if tags.get("incline") in ("up", "down")
                else None,
                "lengths": lengths,
                "buildings": inside,
            }
        )

    used = {n for w in ways for n in w["nodes"]}
    node_tags = {
        e["id"]: e.get("tags", {})
        for e in elements
        if e["type"] == "node" and "tags" in e
    }

    entrances = []
    for node_id, tags in node_tags.items():
        if "entrance" not in tags and tags.get("railway") != "subway_entrance":
            continue
        if node_id not in coords or tags.get("access") in DENIED:
            continue
        lat, lon = coords[node_id]
        entrances.append(
            {
                "node": node_id,
                "lat": lat,
                "lon": lon,
                "type": tags.get("entrance", "subway"),
                "name": tags.get("name"),
                "ref": tags.get("ref"),
                "wheelchair": tags.get("wheelchair"),
                "on_graph": node_id in used,
            }
        )

    on_path = {b for w in ways if w["sheltered"] for b in w["buildings"] if b}
    building_list = []
    for b in buildings:
        ring = max(b["rings"], key=_ring_area)
        building_list.append(
            {
                "id": b["id"],
                "name": b["name"],
                "lat": round(sum(p[0] for p in ring[:-1]) / (len(ring) - 1), 6),
                "lon": round(sum(p[1] for p in ring[:-1]) / (len(ring) - 1), 6),
                "on_path": b["id"] in on_path,
            }
        )

    graph = {
        "source": {
            "raw": raw_name,
            "osm_base": osm.get("osm3s", {}).get("timestamp_osm_base"),
            "license": LICENSE,
        },
        "nodes": {
            str(n): [round(coords[n][0], 7), round(coords[n][1], 7)]
            for n in sorted(used)
        },
        "ways": ways,
        "buildings": building_list,
        "entrances": sorted(entrances, key=lambda x: x["node"]),
        "elevators": sorted(
            n
            for n, t in node_tags.items()
            if t.get("highway") == "elevator" and n in used
        ),
    }
    return graph, {reason: dropped.get(reason, 0) for reason in DROP_REASONS}


def components(graph, sheltered_only=False):
    """Node sets of connected pieces, largest first."""
    parent = {}

    def find(x):
        while parent.setdefault(x, x) != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for w in graph["ways"]:
        if sheltered_only and not w["sheltered"]:
            continue
        for a, b in zip(w["nodes"], w["nodes"][1:]):
            parent[find(a)] = find(b)
    pieces = {}
    for n in parent:
        pieces.setdefault(find(n), set()).add(n)
    return sorted(pieces.values(), key=len, reverse=True)


def report(graph, dropped):
    """Summary numbers and pass/fail checks for a cleaned graph."""
    ways = graph["ways"]
    km = Counter()
    for w in ways:
        length = sum(w["lengths"]) / 1000
        km["all"] += length
        km[w["kind"]] += length
        if w["sheltered"]:
            km["sheltered"] += length
        if w["underground"]:
            km["underground"] += length
        if (w["name"] or "").startswith("PATH"):
            km["path_named"] += length

    pieces = components(graph)
    largest = pieces[0] if pieces else set()
    path_named = [w for w in ways if (w["name"] or "").startswith("PATH")]
    path_in_largest = sum(w["nodes"][0] in largest for w in path_named)
    sheltered_pieces = components(graph, sheltered_only=True)
    core = sheltered_pieces[0] if sheltered_pieces else set()
    path_core_km = (
        sum(sum(w["lengths"]) for w in ways if w["sheltered"] and w["nodes"][0] in core)
        / 1000
    )
    entrances_on_graph = sum(e["on_graph"] for e in graph["entrances"])
    escalators = [w for w in ways if w["kind"] == "escalator"]

    summary = {
        "osm_base": graph["source"]["osm_base"],
        "ways_kept": len(ways),
        "ways_dropped": dropped,
        "nodes": len(graph["nodes"]),
        "km": {k: round(v, 1) for k, v in sorted(km.items())},
        "pieces": len(pieces),
        "largest_share": round(len(largest) / max(len(graph["nodes"]), 1), 3),
        "path_named_ways": len(path_named),
        "path_named_in_largest_share": round(
            path_in_largest / max(len(path_named), 1), 3
        ),
        "sheltered_pieces": len(sheltered_pieces),
        "path_core_km": round(path_core_km, 1),
        "escalators": len(escalators),
        "escalators_with_direction": sum(w["oneway"] != 0 for w in escalators),
        "elevator_nodes": len(graph["elevators"]),
        "unreadable_levels": sorted(
            {w["level_tag"] for w in ways if w["level_tag"] and w["levels"] is None}
        ),
        "entrances": len(graph["entrances"]),
        "entrances_on_graph": entrances_on_graph,
        "buildings_named": len(graph["buildings"]),
        "buildings_on_path": sum(b["on_path"] for b in graph["buildings"]),
    }
    checks = {
        f"sheltered km >= {MIN_SHELTERED_KM}": km["sheltered"] >= MIN_SHELTERED_KM,
        f"PATH core (largest sheltered piece) km >= {MIN_PATH_CORE_KM}": path_core_km
        >= MIN_PATH_CORE_KM,
        f"largest piece share >= {MIN_LARGEST_SHARE}": summary["largest_share"]
        >= MIN_LARGEST_SHARE,
        f"PATH-named ways in largest piece >= {MIN_PATH_NAMED_SHARE}": summary[
            "path_named_in_largest_share"
        ]
        >= MIN_PATH_NAMED_SHARE,
        f"entrances on graph >= {MIN_ENTRANCES_ON_GRAPH}": entrances_on_graph
        >= MIN_ENTRANCES_ON_GRAPH,
    }
    return summary, checks


def save_graph(graph, path):
    """Write the graph as JSON, replacing the old file only when complete."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(graph, separators=(",", ":")))
    os.replace(tmp, path)


def load_graph(path):
    return json.loads(Path(path).read_text())
