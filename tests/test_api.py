# tests/test_api.py

"""Tests for the API (src/api/app.py, src/api/live.py)."""

import pytest
from fastapi.testclient import TestClient
from google.transit import gtfs_realtime_pb2 as rt

import src.api.app as app_module
import src.api.live as live_module
from src.api.app import create_app
from src.api.live import GtfsSource, LiveData
from tests.test_alerts import alert_feed
from tests.test_gtfs import gtfs  # noqa: F401  (fixture: small GTFS database)
from tests.test_realtime import at

NOW = at("2026-12-01 08:00")  # a Tuesday


def trip_feed(*updates):
    """updates: (trip_id, route_id, stop_id, epoch)."""
    message = rt.FeedMessage()
    message.header.gtfs_realtime_version = "2.0"
    for i, (trip_id, route_id, stop_id, when) in enumerate(updates):
        update = message.entity.add(id=str(i)).trip_update
        update.trip.trip_id, update.trip.route_id = trip_id, route_id
        stu = update.stop_time_update.add(stop_id=stop_id, stop_sequence=1)
        stu.arrival.time = when
    return message.SerializeToString()


def vehicle_feed():
    message = rt.FeedMessage()
    message.header.gtfs_realtime_version = "2.0"
    vp = message.entity.add(id="1").vehicle
    vp.vehicle.id = "v1"
    vp.trip.trip_id, vp.trip.route_id = "t3", "97"
    vp.position.latitude, vp.position.longitude = 43.6716, -79.3861
    vp.timestamp = NOW - 10
    return message.SerializeToString()


class FakeTtc:
    def __init__(self):
        self.bodies = {
            "/trips/update": trip_feed(("t3", "97", "200", at("2026-12-01 08:07"))),
            "/trips/subway": trip_feed(("t1", "1", "101", at("2026-12-01 08:03"))),
            "/vehicles/position": vehicle_feed(),
            "/alerts/all": alert_feed(
                {"id": "a1", "effect": "REDUCED_SERVICE", "routes": ["1"],
                 "title": "Line 1: Trains run less often."},
                {"id": "a2", "effect": "ACCESSIBILITY_ISSUE", "stops": ["101"],
                 "title": "Bloor-Yonge: Elevator out of service."},
                {"id": "a3", "effect": "DETOUR", "routes": ["504"], "title": "504 King: Diverting."},
            ).SerializeToString(),
        }

    def fetch(self, url):
        for path, body in self.bodies.items():
            if path + "?" in url:
                if isinstance(body, Exception):
                    raise body
                return body
        raise AssertionError(url)


@pytest.fixture
def ttc():
    return FakeTtc()


@pytest.fixture
def live(gtfs, tmp_path, ttc, monkeypatch):  # noqa: F811
    monkeypatch.setattr(live_module, "now_epoch", lambda: NOW)
    monkeypatch.setattr(app_module, "now_epoch", lambda: NOW)
    data = LiveData(GtfsSource(gtfs_db=tmp_path / "ttc.sqlite"), fetch=ttc.fetch)
    data.refresh()
    return data


@pytest.fixture
def client(live):
    with TestClient(create_app(live, start_refresh=False)) as c:
        yield c


def test_status(client):
    s = client.get("/api/status").json()
    assert s["gtfs"]["version"] == "S1"
    assert s["gtfs"]["stale"] is False
    assert s["feeds"]["trip_updates"]["entities"] == 1
    assert s["feeds"]["trip_updates"]["age_seconds"] == 0


def test_nearby(client):
    places = client.get("/api/places/nearby?lat=43.6710&lon=-79.3860&radius=200").json()["places"]
    assert [p["id"] for p in places] == ["100", "200"]


def test_nearby_checks_its_input(client):
    assert client.get("/api/places/nearby?lat=95&lon=-79.38").status_code == 422
    assert client.get("/api/places/nearby?lat=43.67&lon=-79.38&radius=99999").status_code == 422


def test_place_routes(client):
    body = client.get("/api/places/100/routes").json()
    assert body["place"]["name"] == "Bloor-Yonge"
    assert {r["stop_id"] for r in body["routes"]} == {"101", "102"}
    assert client.get("/api/places/nope/routes").status_code == 404


def test_place_routes_say_what_runs_now(client):
    routes = {r["headsign"]: r for r in client.get("/api/places/100/routes").json()["routes"]}
    # Towards Finch: a train in 3 minutes. Towards Vaughan: the only trip is at 01:10.
    assert routes["towards Finch"]["running"] is True
    assert routes["towards Finch"]["next_arrival"] == NOW + 3 * 60
    assert routes["towards Vaughan"]["running"] is False
    assert routes["towards Vaughan"]["next_arrival"] is None


def test_bus_arrivals_with_delay(client):
    body = client.get("/api/stops/200/arrivals?route=97&direction=0").json()
    assert body["now"] == NOW
    first = body["arrivals"][0]
    assert (first["trip_id"], first["source"], first["delay_seconds"]) == ("t3", "live", 120)


def test_subway_arrivals_from_the_subway_feed(client):
    [first] = client.get("/api/stops/101/arrivals").json()["arrivals"]
    assert (first["source"], first["delay_seconds"]) == ("live", None)


def test_unknown_stop(client):
    assert client.get("/api/stops/nope/arrivals").status_code == 404


def test_route_and_vehicles(client):
    route = client.get("/api/routes/97?direction=0").json()
    assert route["mode"] == "bus"
    vehicles = client.get("/api/routes/97/vehicles").json()["vehicles"]
    assert [v["vehicle_id"] for v in vehicles] == ["v1"]
    assert client.get("/api/routes/nope").status_code == 404
    assert client.get("/api/routes/nope/vehicles").status_code == 404


def test_failed_feed_keeps_the_last_good_copy(live, ttc):
    ttc.bodies["/trips/update"] = TimeoutError("timed out")
    live.refresh()
    status = live.status()["feeds"]["trip_updates"]
    assert "TimeoutError" in status["error"]
    assert status["entities"] == 1  # still the earlier copy
    assert "200" in live.predictions


def test_dashboard_is_served(client):
    page = client.get("/")
    assert page.status_code == 200
    assert "WaitWise" in page.text


def test_traffic_signals_are_served(client):
    """The dashboard map loads this file when "Traffic signals" is switched on."""
    signals = client.get("/static/traffic_signals.geojson").json()
    assert signals["type"] == "MultiPoint"
    assert len(signals["coordinates"]) > 2000
    assert all(-79.65 < lon < -79.10 and 43.57 < lat < 43.86 for lon, lat in signals["coordinates"])


def test_alerts_everywhere_and_by_route(client):
    assert [a["id"] for a in client.get("/api/alerts").json()["alerts"]] == ["a1", "a3", "a2"]
    assert [a["id"] for a in client.get("/api/alerts?route=504").json()["alerts"]] == ["a3"]
    assert [a["id"] for a in client.get("/api/alerts?route=1&stop=100").json()["alerts"]] == ["a1", "a2"]
    assert client.get("/api/alerts?stop=nope").status_code == 404
    routes = client.get("/api/alerts").json()["routes"]
    assert routes["504"] == {"short_name": "504", "long_name": "King", "color": "ED1C24",
                             "mode": "streetcar"}


def test_place_routes_carry_their_alerts(client):
    body = client.get("/api/places/100/routes").json()
    assert {tuple(a["id"] for a in r["alerts"]) for r in body["routes"]} == {("a1",)}
    assert [a["id"] for a in body["place_alerts"]] == ["a2"]
    assert client.get("/api/places/200/routes").json()["place_alerts"] == []


def test_arrivals_carry_alerts_for_the_route_and_station(client):
    body = client.get("/api/stops/102/arrivals?route=1&direction=0").json()
    assert [a["id"] for a in body["alerts"]] == ["a1", "a2"]
    assert client.get("/api/stops/200/arrivals?route=97").json()["alerts"] == []
