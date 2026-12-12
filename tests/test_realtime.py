# tests/test_realtime.py

"""Tests for live arrivals (src/transit/realtime.py)."""

from datetime import date, datetime

import pytest
from google.transit import gtfs_realtime_pb2 as rt

from src.transit.realtime import (
    TORONTO,
    arrivals,
    index_predictions,
    parse_feed,
    scheduled_epoch,
    service_day_start,
)
from tests.test_gtfs import gtfs  # noqa: F401  (fixture: small GTFS database)

STU = rt.TripUpdate.StopTimeUpdate


def at(text):
    """Epoch seconds of a Toronto local time, e.g. '2026-12-01 08:05'."""
    return int(datetime.fromisoformat(text).replace(tzinfo=TORONTO).timestamp())


def feed(*updates):
    """updates: (trip_id, route_id, [(stop_id, stop_sequence, time, rel)], trip_rel)."""
    message = rt.FeedMessage()
    message.header.gtfs_realtime_version = "2.0"
    for i, (trip_id, route_id, stops, *trip_rel) in enumerate(updates):
        entity = message.entity.add(id=str(i))
        update = entity.trip_update
        update.trip.trip_id = trip_id
        update.trip.route_id = route_id
        if trip_rel:
            update.trip.schedule_relationship = trip_rel[0]
        for stop_id, seq, time, *rel in stops:
            stu = update.stop_time_update.add(stop_id=stop_id, stop_sequence=seq)
            if time is not None:
                stu.arrival.time = time
            if rel:
                stu.schedule_relationship = rel[0]
    return parse_feed(message.SerializeToString())


NOW = at("2026-12-01 08:00")  # a Tuesday: weekday service "1" runs


def test_service_day_starts_at_midnight_on_normal_days():
    assert service_day_start(date(2026, 12, 1)) == at("2026-12-01 00:00")


def test_schedule_after_midnight_belongs_to_the_day_before():
    # 25:10:05 on the 1st is 01:10:05 on the 2nd
    seconds = 25 * 3600 + 10 * 60 + 5
    assert scheduled_epoch(seconds, near=at("2026-12-02 01:12")) == at("2026-12-02 01:10:05")


def test_bus_delay_is_predicted_minus_scheduled(gtfs):  # noqa: F811
    index = index_predictions(feed(("t3", "97", [("200", 1, at("2026-12-01 08:07"))])))
    [arrival] = arrivals(gtfs, index, "200", now=NOW)
    assert arrival["source"] == "live"
    assert arrival["scheduled"] == at("2026-12-01 08:05")
    assert arrival["delay_seconds"] == 120
    assert arrival["mode"] == "bus"


def test_subway_has_countdown_but_no_delay(gtfs):  # noqa: F811
    index = index_predictions(feed(("t1", "1", [("101", 1, at("2026-12-01 08:03"))])))
    [arrival] = arrivals(gtfs, index, "101", now=NOW)
    assert arrival["arrival"] == at("2026-12-01 08:03")
    assert arrival["delay_seconds"] is None
    assert arrival["source"] == "live"


def test_cancelled_trips_and_no_data_stops_are_skipped(gtfs):  # noqa: F811
    index = index_predictions(feed(
        ("t3", "97", [("200", 1, at("2026-12-01 08:07"))], rt.TripDescriptor.CANCELED),
        ("t4", "97", [("200", 1, at("2026-12-01 08:16"), STU.NO_DATA)]),
        ("t5", "97", [("200", 1, at("2026-12-01 08:26"))]),
    ))
    assert [a["trip_id"] for a in arrivals(gtfs, index, "200", now=NOW)] == ["t5"]


def test_route_and_direction_filters(gtfs):  # noqa: F811
    index = index_predictions(feed(
        ("t1", "1", [("101", 1, at("2026-12-01 08:03"))]),
        ("t2", "1", [("101", 1, at("2026-12-01 08:04"))]),  # direction 0
    ))
    found = arrivals(gtfs, index, "101", route_id="1", direction_id=1, now=NOW)
    assert [a["trip_id"] for a in found] == ["t1"]


def test_past_and_far_future_predictions_are_left_out(gtfs):  # noqa: F811
    index = index_predictions(feed(
        ("t3", "97", [("200", 1, at("2026-12-01 07:58"))]),  # left 2 min ago
        ("t4", "97", [("200", 1, at("2026-12-01 13:00"))]),  # 5 h ahead
        ("t5", "97", [("200", 1, at("2026-12-01 07:59:45"))]),  # at the stop now
    ))
    assert [a["trip_id"] for a in arrivals(gtfs, index, "200", now=NOW)] == ["t5"]


def test_unknown_trip_is_left_out(gtfs):  # noqa: F811
    index = index_predictions(feed(("not-in-gtfs", "97", [("200", 1, at("2026-12-01 08:07"))])))
    found = arrivals(gtfs, index, "200", now=NOW)
    assert all(a["source"] == "schedule" for a in found)


def test_schedule_is_used_when_there_is_no_live_data(gtfs):  # noqa: F811
    found = arrivals(gtfs, {}, "200", now=NOW)
    assert [(a["trip_id"], a["source"]) for a in found] == [
        ("t3", "schedule"), ("t4", "schedule"), ("t5", "schedule"),
    ]
    assert found[0]["arrival"] == at("2026-12-01 08:05")
    assert found[0]["delay_seconds"] is None


def test_schedule_includes_yesterdays_trips_after_midnight(gtfs):  # noqa: F811
    found = arrivals(gtfs, {}, "102", now=at("2026-12-02 01:00"))
    assert [a["trip_id"] for a in found] == ["t2"]
    assert found[0]["arrival"] == at("2026-12-02 01:10:05")


def test_no_service_on_weekend_means_no_scheduled_arrivals(gtfs):  # noqa: F811
    assert arrivals(gtfs, {}, "200", now=at("2026-12-05 08:00")) == []  # Saturday


@pytest.mark.parametrize("limit", [1, 2])
def test_limit(gtfs, limit):  # noqa: F811
    assert len(arrivals(gtfs, {}, "200", now=NOW, limit=limit)) == limit
