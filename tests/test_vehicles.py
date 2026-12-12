# tests/test_vehicles.py

"""Tests for live vehicle positions (src/transit/vehicles.py)."""

from google.transit import gtfs_realtime_pb2 as rt

from src.transit.realtime import parse_feed
from src.transit.vehicles import (
    STALE_SECONDS,
    index_vehicles,
    nearest_stop,
    route_map,
    vehicles_on_route,
)
from tests.test_gtfs import gtfs  # noqa: F401  (fixture: small GTFS database)

NOW = 1_796_143_333

# Bus stop 200 in the test GTFS is at 43.6715, -79.3860
NEAR_200 = (43.6716, -79.3861)
FAR = (43.80, -79.50)


def feed(*vehicles):
    """vehicles: dicts with vehicle_id, trip_id, route_id, lat, lon, age, deleted."""
    message = rt.FeedMessage()
    message.header.gtfs_realtime_version = "2.0"
    for i, v in enumerate(vehicles):
        vp = message.entity.add(id=str(i)).vehicle
        vp.vehicle.id = v["vehicle_id"]
        if v.get("trip_id"):
            vp.trip.trip_id = v["trip_id"]
            vp.trip.route_id = v["route_id"]
        if v.get("deleted"):
            vp.trip.schedule_relationship = rt.TripDescriptor.DELETED
        vp.position.latitude, vp.position.longitude = v.get("at", NEAR_200)
        vp.position.bearing = 90
        vp.position.speed = 10  # m/s
        vp.timestamp = NOW - v.get("age", 20)
        vp.stop_id = "999999"  # the feed's stop_id is ignored
    return parse_feed(message.SerializeToString())


def bus(vehicle_id, trip_id="t3", **extra):
    return {"vehicle_id": vehicle_id, "trip_id": trip_id, "route_id": "97"} | extra


def test_vehicle_fields(gtfs):  # noqa: F811
    index = index_vehicles(feed(bus("v1")))
    [v] = vehicles_on_route(gtfs, index, "97", now=NOW)
    assert v["vehicle_id"] == "v1"
    assert v["speed_kmh"] == 36
    assert v["bearing"] == 90
    assert v["direction_id"] == 0
    assert v["headsign"] == "North - 97 Yonge"
    assert v["age_seconds"] == 20
    assert v["near_stop"]["stop_id"] == "200"


def test_vehicles_not_in_service_are_left_out(gtfs):  # noqa: F811
    index = index_vehicles(feed(
        bus("no-trip", trip_id=None),
        bus("deleted", deleted=True),
        bus("unknown-trip", trip_id="not-in-gtfs"),
        bus("ok"),
    ))
    assert [v["vehicle_id"] for v in vehicles_on_route(gtfs, index, "97", now=NOW)] == ["ok"]


def test_stale_positions_are_left_out(gtfs):  # noqa: F811
    index = index_vehicles(feed(bus("old", age=STALE_SECONDS + 1), bus("fresh", age=5)))
    assert [v["vehicle_id"] for v in vehicles_on_route(gtfs, index, "97", now=NOW)] == ["fresh"]


def test_direction_filter(gtfs):  # noqa: F811
    index = index_vehicles(feed(bus("v1")))
    assert vehicles_on_route(gtfs, index, "97", direction_id=1, now=NOW) == []
    assert len(vehicles_on_route(gtfs, index, "97", direction_id=0, now=NOW)) == 1


def test_no_stop_name_when_far_from_every_stop(gtfs):  # noqa: F811
    index = index_vehicles(feed(bus("v1", at=FAR)))
    [v] = vehicles_on_route(gtfs, index, "97", now=NOW)
    assert v["near_stop"] is None


def test_nearest_stop_picks_the_closest():
    stops = [
        {"stop_id": "a", "name": "A", "lat": 43.6700, "lon": -79.3860},
        {"stop_id": "b", "name": "B", "lat": 43.6715, "lon": -79.3860},
    ]
    assert nearest_stop(stops, *NEAR_200)["stop_id"] == "b"
    assert nearest_stop([], *NEAR_200) is None


def test_route_map(gtfs):  # noqa: F811
    m = route_map(gtfs, "1", 1)
    assert m["mode"] == "subway"
    assert m["color"] == "D5C82B"
    assert [s["shape_id"] for s in m["shapes"]] == ["s1"]
    assert m["shapes"][0]["points"] == [[43.67, -79.38]]
    assert route_map(gtfs, "no-such-route", 0) is None


def test_rare_shapes_are_not_drawn(gtfs):  # noqa: F811
    # Route 97 direction 0: shape s2 is used by all 3 trips
    shapes = gtfs.route_shapes("97", 0, min_share=0.5)
    assert [(s["shape_id"], s["trips"]) for s in shapes] == [("s2", 3)]
    assert gtfs.route_shapes("97", 0, min_share=1.1) == []
