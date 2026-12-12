# tests/test_gtfs.py

"""Tests for the GTFS SQLite database (src/transit/gtfs.py)."""

import zipfile

import pytest

from src.transit.gtfs import Gtfs, build_database, compass_direction, distance_m, gtfs_seconds

FILES = {
    "feed_info.txt": (
        "feed_publisher_name,feed_publisher_url,feed_lang,feed_start_date,feed_end_date,feed_version\n"
        "TTC,https://www.ttc.ca,en,20261101,20261219,S1\n"
    ),
    "routes.txt": (
        "route_id,agency_id,route_short_name,route_long_name,route_desc,route_type,route_url,route_color,route_text_color\n"
        "1,1,1,Yonge-University Line,,1,,D5C82B,000000\n"
        "504,1,504,King,,0,,ED1C24,FFFFFF\n"
        "97,1,97,Yonge,,3,,,\n"
    ),
    # A station with two platforms, a bus stop beside it, and a stop far away
    "stops.txt": (
        "﻿stop_id,stop_code,stop_name,stop_desc,stop_lat,stop_lon,zone_id,stop_url,location_type,parent_station\n"
        "100,,Bloor-Yonge,,43.6710,-79.3860,,,1,\n"
        "101,,Bloor Station - Northbound Platform,,43.6711,-79.3859,,,0,100\n"
        "102,,Bloor Station - Southbound Platform,,43.6709,-79.3861,,,0,100\n"
        "200,200,Yonge St at Bloor St,,43.6715,-79.3860,,,0,\n"
        "300,300,King St at Spadina Ave,,43.6455,-79.3950,,,0,\n"
    ),
    "trips.txt": (
        "trip_id,route_id,service_id,trip_headsign,trip_short_name,direction_id,block_id,shape_id\n"
        "t1,1,1,towards Finch,,1,,s1\n"
        "t2,1,1,towards Vaughan,,0,,s1\n"
        "t3,97,1,North - 97 Yonge,,0,,s2\n"
        "t4,97,1,North - 97 Yonge,,0,,s2\n"
        "t5,97,1,North - 97 Yonge short turn,,0,,s2\n"
        "t6,504,1,West - 504 King,,1,,s3\n"
    ),
    "stop_times.txt": (
        "trip_id,arrival_time,departure_time,stop_id,stop_sequence\n"
        "t1,08:00:00,08:00:30,101,1\n"
        "t2,25:10:05,25:10:05,102,1\n"
        "t3,08:05:00,08:05:00,200,1\n"
        "t4,08:15:00,08:15:00,200,1\n"
        "t5,08:25:00,08:25:00,200,1\n"
        "t6,08:00:00,08:00:00,300,1\n"
    ),
    "calendar.txt": (
        "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\n"
        "1,1,1,1,1,1,0,0,20261101,20261219\n"
    ),
    "calendar_dates.txt": "service_id,date,exception_type\n",
    "shapes.txt": (
        "shape_id,shape_pt_lat,shape_pt_lon,shape_pt_sequence,shape_dist_traveled\n"
        "s1,43.67,-79.38,1,0\n"
    ),
}


@pytest.fixture
def gtfs(tmp_path):
    zip_path = tmp_path / "gtfs.zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        for name, text in FILES.items():
            zf.writestr(name, text)
    db = tmp_path / "ttc.sqlite"
    build_database(zip_path, db)
    g = Gtfs(db)
    yield g
    g.close()


def test_times_past_midnight():
    assert gtfs_seconds("08:00:30") == 8 * 3600 + 30
    assert gtfs_seconds("25:10:05") == 25 * 3600 + 10 * 60 + 5
    assert gtfs_seconds("") is None


def test_distance():
    # One degree of latitude is about 111 km
    assert distance_m(43.0, -79.0, 44.0, -79.0) == pytest.approx(111_195, rel=1e-3)


def test_build_counts_and_replaces_atomically(tmp_path, gtfs):
    zip_path = tmp_path / "gtfs.zip"
    counts = build_database(zip_path, tmp_path / "again.sqlite")
    assert counts["stop_times"] == 6
    assert counts["stops"] == 5
    assert not (tmp_path / "again.sqlite.tmp").exists()
    assert gtfs.feed_info()["end_date"] == "20261219"


def test_platforms_are_grouped_under_the_station(gtfs):
    places = gtfs.nearby_places(43.6710, -79.3860, radius_m=200)
    assert [p["id"] for p in places] == ["100", "200"]  # nearest first, King St too far
    station = places[0]
    assert station["name"] == "Bloor-Yonge"
    assert station["modes"] == ["subway"]
    assert station["routes"] == ["1"]
    assert station["directions"] == []  # a station serves every direction
    assert places[1]["modes"] == ["bus"]
    assert places[1]["directions"] == [{"direction": "North", "routes": ["97"]}]


def test_compass_direction():
    assert compass_direction("North - 29 Dufferin towards Wilson Station") == "North"
    assert compass_direction("West - 504 King") == "West"
    assert compass_direction("towards Finch") is None
    assert compass_direction("Northbound") is None
    assert compass_direction(None) is None


def test_radius_is_a_circle_not_a_box(gtfs):
    # The bus stop is ~56 m north of the station; a 50 m search leaves it out
    places = gtfs.nearby_places(43.6710, -79.3860, radius_m=50)
    assert [p["id"] for p in places] == ["100"]


def test_place_routes_lists_each_direction_and_platform(gtfs):
    routes = gtfs.place_routes("100")
    assert [(r["stop_id"], r["direction_id"], r["headsign"]) for r in routes] == [
        ("102", 0, "towards Vaughan"),
        ("101", 1, "towards Finch"),
    ]
    assert routes[0]["mode"] == "subway"


def test_most_common_headsign_is_kept(gtfs):
    routes = gtfs.place_routes("200")
    assert len(routes) == 1
    assert routes[0]["headsign"] == "North - 97 Yonge"  # 2 trips vs 1 short turn


def test_database_is_read_only(gtfs):
    import sqlite3

    with pytest.raises(sqlite3.OperationalError):
        gtfs.con.execute("DELETE FROM stops")
