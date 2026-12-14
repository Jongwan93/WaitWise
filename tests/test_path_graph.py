# tests/test_path_graph.py

"""Tests for the PATH walking graph (src/path/graph.py, src/path/osm.py)."""

import json

import pytest

from src.path import osm
from src.path.graph import (
    build_graph,
    components,
    distance_m,
    drop_reason,
    is_sheltered,
    is_underground,
    load_graph,
    parse_levels,
    report,
    save_graph,
    way_kind,
    way_oneway,
)

# --- tag rules ---------------------------------------------------------------


@pytest.mark.parametrize(
    "value, expected",
    [
        (None, None),
        ("", None),
        ("-1", [-1.0]),
        ("-1;0", [-1.0, 0.0]),
        ("0;-0.5", [-0.5, 0.0]),
        ("0-12", [0.0, 12.0]),
        ("-2--1", [-2.0, -1.0]),
        ("B1", None),
        ("-1;roof", None),
    ],
)
def test_parse_levels(value, expected):
    assert parse_levels(value) == expected


@pytest.mark.parametrize(
    "tags, reason",
    [
        ({"highway": "footway"}, None),
        ({"highway": "corridor", "indoor": "yes"}, None),
        ({"highway": "residential"}, None),
        ({"highway": "service", "access": "destination"}, None),
        ({"highway": "motorway"}, "not_walkable"),
        ({"highway": "construction"}, "not_walkable"),
        ({"highway": "cycleway"}, "not_walkable"),
        ({"highway": "cycleway", "foot": "no"}, "not_walkable"),
        ({"highway": "cycleway", "foot": "designated"}, None),
        ({"highway": "footway", "access": "private"}, "access"),
        ({"highway": "corridor", "access": "customers"}, "access"),
        ({"highway": "service", "access": "delivery"}, "access"),
        ({"highway": "footway", "foot": "no"}, "access"),
        ({"highway": "footway", "access": "private", "foot": "yes"}, None),
        ({"highway": "footway", "access": "no", "foot": "permissive"}, None),
        ({"highway": "primary", "sidewalk": "separate"}, "separate_sidewalk"),
        ({"highway": "primary", "sidewalk:both": "separate"}, "separate_sidewalk"),
        (
            {"highway": "primary", "sidewalk:left": "separate", "sidewalk:right": "no"},
            "separate_sidewalk",
        ),
        (
            {
                "highway": "primary",
                "sidewalk:left": "separate",
                "sidewalk:right": "yes",
            },
            None,
        ),
        (
            {"highway": "primary", "sidewalk": "right", "sidewalk:left": "separate"},
            None,
        ),
        ({"highway": "secondary", "foot": "use_sidepath"}, "separate_sidewalk"),
        ({"highway": "primary", "sidewalk": "both"}, None),
        ({"highway": "primary", "sidewalk": "no"}, "no_sidewalk"),
        ({"highway": "primary", "sidewalk": "no", "foot": "yes"}, None),
        (
            {"highway": "residential", "sidewalk": "no"},
            None,
        ),  # quiet streets stay walkable
    ],
)
def test_drop_reason(tags, reason):
    assert drop_reason(tags) == reason


@pytest.mark.parametrize(
    "tags, kind",
    [
        ({"highway": "footway"}, "walk"),
        ({"highway": "steps"}, "steps"),
        ({"highway": "steps", "conveying": "no"}, "steps"),
        ({"highway": "steps", "conveying": "yes"}, "escalator"),
        ({"highway": "steps", "conveying": "backward"}, "escalator"),
        ({"highway": "elevator"}, "elevator"),
    ],
)
def test_way_kind(tags, kind):
    assert way_kind(tags) == kind


@pytest.mark.parametrize(
    "tags, oneway",
    [
        ({"highway": "footway"}, 0),
        ({"highway": "steps", "conveying": "yes", "oneway": "yes"}, 1),
        ({"highway": "steps", "conveying": "forward"}, 1),
        ({"highway": "steps", "conveying": "backward"}, -1),
        ({"highway": "footway", "oneway": "-1"}, -1),
        ({"highway": "primary", "oneway": "yes"}, 0),  # for cars, not people
        ({"highway": "primary", "oneway:foot": "yes"}, 1),
    ],
)
def test_way_oneway(tags, oneway):
    assert way_oneway(tags) == oneway


def test_underground_and_sheltered():
    assert is_underground({"level": "-1"}, [-1.0])
    assert is_underground({"layer": "-1"}, None)
    assert is_underground({"tunnel": "yes"}, None)
    assert not is_underground({"tunnel": "building_passage"}, None)
    assert not is_underground({"level": "0;1"}, [0.0, 1.0])

    assert is_sheltered({}, underground=True)
    assert is_sheltered({"highway": "corridor"}, underground=False)
    assert is_sheltered({"highway": "footway", "indoor": "yes"}, underground=False)
    assert is_sheltered({"highway": "footway", "covered": "yes"}, underground=False)
    assert is_sheltered(
        {"highway": "footway", "name": "PATH Main Route"}, underground=False
    )
    assert not is_sheltered({"highway": "footway", "level": "0"}, underground=False)
    assert not is_sheltered(
        {"highway": "footway", "indoor": "no", "name": "PATH"}, underground=False
    )


def test_distance_m():
    # One thousandth of a degree of latitude is about 111 m
    assert distance_m(43.0, -79.0, 43.001, -79.0) == pytest.approx(111.2, abs=0.2)


# --- whole graph -------------------------------------------------------------


def node(i, lat, lon, **tags):
    n = {"type": "node", "id": i, "lat": lat, "lon": lon}
    if tags:
        n["tags"] = tags
    return n


def way(i, nodes, **tags):
    return {"type": "way", "id": i, "nodes": nodes, "tags": tags}


def small_osm():
    """
    A building with an underground corridor 1-2-3, an escalator 3-4 up to a
    street sidewalk 4-5, a private corridor 5-6, a motorway 6-7, and a
    separate piece 8-9.
    """
    return {
        "osm3s": {"timestamp_osm_base": "2026-12-13T00:00:00Z"},
        "elements": [
            node(1, 43.6450, -79.3810, entrance="main", name="Front St"),
            node(2, 43.6455, -79.3810),
            node(3, 43.6460, -79.3810, highway="elevator"),
            node(4, 43.6461, -79.3810),
            node(5, 43.6470, -79.3810),
            node(6, 43.6480, -79.3810),
            node(7, 43.6490, -79.3810),
            node(8, 43.6400, -79.3700),
            node(9, 43.6401, -79.3700),
            node(10, 43.6500, -79.3800, entrance="yes", access="private"),
            node(11, 43.6500, -79.3801, entrance="yes"),  # not on any walkway
            # building around nodes 1-3
            node(101, 43.6445, -79.3815),
            node(102, 43.6445, -79.3805),
            node(103, 43.6465, -79.3805),
            node(104, 43.6465, -79.3815),
            way(1000, [101, 102, 103, 104, 101], building="yes", name="Union Station"),
            way(
                1, [1, 2, 3], highway="corridor", indoor="yes", level="-1", name="PATH"
            ),
            way(
                2, [3, 4], highway="steps", conveying="yes", level="-1;0", incline="up"
            ),
            way(3, [4, 5], highway="footway", footway="sidewalk"),
            way(4, [5, 6], highway="corridor", access="private"),
            way(5, [6, 7], highway="motorway"),
            way(6, [8, 9], highway="footway"),
            way(7, [9], highway="footway"),
        ],
    }


def test_build_graph_keeps_and_drops():
    graph, dropped = build_graph(small_osm(), raw_name="x.json")
    assert [w["id"] for w in graph["ways"]] == [1, 2, 3, 6]
    assert dropped == {
        "not_walkable": 1,
        "access": 1,
        "separate_sidewalk": 0,
        "no_sidewalk": 0,
        "broken": 1,
    }
    assert graph["source"]["raw"] == "x.json"
    assert graph["source"]["osm_base"] == "2026-12-13T00:00:00Z"
    assert set(graph["nodes"]) == {"1", "2", "3", "4", "5", "8", "9"}


def test_build_graph_way_details():
    graph, _ = build_graph(small_osm())
    ways = {w["id"]: w for w in graph["ways"]}
    corridor, escalator, sidewalk = ways[1], ways[2], ways[3]

    assert corridor["kind"] == "walk"
    assert corridor["sheltered"] and corridor["underground"]
    assert corridor["levels"] == [-1.0]
    assert corridor["name"] == "PATH"
    assert corridor["lengths"] == [pytest.approx(55.6, abs=0.2)] * 2
    assert corridor["buildings"] == ["w1000", "w1000"]

    assert escalator["kind"] == "escalator"
    assert escalator["incline"] == "up"
    assert escalator["oneway"] == 0
    assert escalator["underground"]

    assert not sidewalk["sheltered"]
    assert sidewalk["buildings"] == [None]


def test_build_graph_places():
    graph, _ = build_graph(small_osm())
    entrances = {e["node"]: e for e in graph["entrances"]}
    assert set(entrances) == {1, 11}  # the private one is left out
    assert entrances[1]["on_graph"] and entrances[1]["name"] == "Front St"
    assert not entrances[11]["on_graph"]
    assert graph["elevators"] == [3]
    [building] = graph["buildings"]
    assert building["name"] == "Union Station" and building["on_path"]
    assert building["lat"] == pytest.approx(43.6455)


def test_components_and_report():
    graph, dropped = build_graph(small_osm())
    assert [len(p) for p in components(graph)] == [5, 2]
    assert [len(p) for p in components(graph, sheltered_only=True)] == [4]

    summary, checks = report(graph, dropped)
    assert summary["largest_share"] == round(5 / 7, 3)
    assert summary["path_named_in_largest_share"] == 1.0
    assert summary["escalators"] == 1 and summary["escalators_with_direction"] == 0
    assert summary["entrances_on_graph"] == 1
    assert not all(checks.values())  # far too small to pass


def test_multipolygon_building():
    osm = small_osm()
    osm["elements"] = [
        e for e in osm["elements"] if e["id"] != 1000 or e["type"] != "way"
    ]
    osm["elements"] += [
        way(2000, [101, 102, 103]),
        way(2001, [103, 104, 101]),
        {
            "type": "relation",
            "id": 7,
            "tags": {"building": "yes", "name": "Union Station"},
            "members": [
                {"type": "way", "ref": 2000, "role": "outer"},
                {"type": "way", "ref": 2001, "role": "outer"},
            ],
        },
    ]
    graph, _ = build_graph(osm)
    corridor = next(w for w in graph["ways"] if w["id"] == 1)
    assert corridor["buildings"] == ["r7", "r7"]


def test_save_and_load(tmp_path):
    graph, _ = build_graph(small_osm())
    path = tmp_path / "out" / "graph.json"
    save_graph(graph, path)
    assert load_graph(path) == json.loads(json.dumps(graph))
    assert not path.with_suffix(".tmp").exists()


# --- raw download ------------------------------------------------------------


def test_raw_files(tmp_path, monkeypatch):
    data = json.dumps(
        {"osm3s": {"timestamp_osm_base": "2026-12-13T00:32:18Z"}, "elements": []}
    ).encode()
    monkeypatch.setattr(osm, "fetch", lambda query: data)
    path = osm.download(tmp_path)
    assert path.name == "2026-12-13T00-32-18Z.json"
    assert path.read_bytes() == data
    assert (tmp_path / "query.overpassql").read_text() == osm.QUERY
    (tmp_path / "2026-11-01T00-00-00Z.json").write_bytes(data)
    assert osm.latest_raw(tmp_path) == path
    assert osm.latest_raw(tmp_path / "empty") is None
