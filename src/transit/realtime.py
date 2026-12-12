# src/transit/realtime.py

"""
Live arrivals at a stop, from the TTC GTFS-Realtime feeds plus the schedule.

The trip update feeds give a predicted time per trip and stop but no delay.
Delay is worked out here: predicted time minus the scheduled time of the same
trip at the same stop (from the GTFS database).

Subway: no delay. The subway runs to a headway, not to the timetable, and the
trip_ids in the subway feed are often not the timetabled trip running at that
time (on 2026-12-01 at 11:42, live trains carried trip_ids timetabled for
17:51). Subtracting would give delays of minus several hours, so for the
subway only the countdown is shown.

    index_predictions(feeds)        trip update feeds -> predictions per stop
    arrivals(gtfs, index, stop...)  next arrivals at one stop, with delay

When there is no live prediction for a stop (the subway feed is sometimes
empty), the scheduled times are returned instead, marked source="schedule",
so the app can say they are timetable times.

Service day: GTFS times count from "noon minus 12 hours" of the service date
in Toronto time (midnight, except on daylight saving change days), and can
pass 24:00 for trips that run after midnight.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from google.transit import gtfs_realtime_pb2

TORONTO = ZoneInfo("America/Toronto")

# TripDescriptor and StopTimeUpdate schedule_relationship values to skip
SKIPPED_TRIPS = {
    gtfs_realtime_pb2.TripDescriptor.CANCELED,
    gtfs_realtime_pb2.TripDescriptor.DELETED,
}
NO_PREDICTION = {
    gtfs_realtime_pb2.TripUpdate.StopTimeUpdate.SKIPPED,
    gtfs_realtime_pb2.TripUpdate.StopTimeUpdate.NO_DATA,
}

# Arrivals predicted this many seconds ago are still shown (the vehicle may be
# at the stop right now)
JUST_LEFT_SECONDS = 30

# Modes where the live trip_id cannot be matched to the timetable (see above)
NO_DELAY_MODES = {"subway"}

# How far ahead to look
WINDOW_SECONDS = 2 * 3600

# A route counts as running now when its next vehicle is due within this time.
# Night routes, rush-hour expresses and the like are not, outside their hours.
RUNNING_SECONDS = 3600


@dataclass(frozen=True)
class Prediction:
    trip_id: str
    route_id: str
    stop_id: str
    stop_sequence: int | None
    predicted: int  # epoch seconds
    vehicle_id: str | None


def parse_feed(body):
    feed = gtfs_realtime_pb2.FeedMessage()
    feed.ParseFromString(body)
    return feed


def index_predictions(*feeds):
    """
    stop_id -> [Prediction] from one or more trip update feeds.

    Cancelled or deleted trips and stops marked skipped or no-data are left out.
    """
    index = {}
    for feed in feeds:
        for entity in feed.entity:
            if not entity.HasField("trip_update"):
                continue
            update = entity.trip_update
            if update.trip.schedule_relationship in SKIPPED_TRIPS:
                continue
            vehicle_id = update.vehicle.id or None
            for stu in update.stop_time_update:
                if stu.schedule_relationship in NO_PREDICTION:
                    continue
                event = stu.arrival if stu.HasField("arrival") else stu.departure
                if not event.time:
                    continue
                index.setdefault(stu.stop_id, []).append(Prediction(
                    trip_id=update.trip.trip_id,
                    route_id=update.trip.route_id,
                    stop_id=stu.stop_id,
                    stop_sequence=stu.stop_sequence if stu.HasField("stop_sequence") else None,
                    predicted=int(event.time),
                    vehicle_id=vehicle_id,
                ))
    return index


def service_day_start(day):
    """Epoch seconds of 'noon minus 12 hours' on a service date, Toronto time."""
    noon = datetime(day.year, day.month, day.day, 12, tzinfo=TORONTO)
    return int(noon.timestamp()) - 12 * 3600


def scheduled_epoch(seconds, near):
    """
    Turn schedule seconds into epoch seconds, choosing the service day (the
    date of `near` or the day before) that puts it closest to `near`.
    """
    local_day = datetime.fromtimestamp(near, TORONTO).date()
    candidates = [service_day_start(local_day - timedelta(days=d)) + seconds for d in (0, 1)]
    return min(candidates, key=lambda t: abs(t - near))


def _matches(trip, route_id, direction_id):
    if route_id is not None and trip["route_id"] != route_id:
        return False
    return direction_id is None or trip["direction_id"] == direction_id


def live_arrivals(gtfs, index, stop_id, route_id=None, direction_id=None, now=None):
    """Live predictions at a stop with delay. Trips not in the schedule are left out."""
    now = now or int(datetime.now(TORONTO).timestamp())
    upcoming = [p for p in index.get(stop_id, [])
                if now - JUST_LEFT_SECONDS <= p.predicted <= now + WINDOW_SECONDS]
    trips = gtfs.trips(p.trip_id for p in upcoming)

    result = []
    for p in upcoming:
        trip = trips.get(p.trip_id)
        if trip is None or not _matches(trip, route_id, direction_id):
            continue
        scheduled = None
        if trip["mode"] not in NO_DELAY_MODES:
            seconds = gtfs.scheduled_seconds(p.trip_id, stop_id, p.stop_sequence)
            if seconds is not None:
                scheduled = scheduled_epoch(seconds, p.predicted)
        result.append({
            "trip_id": p.trip_id, "route_id": trip["route_id"], "mode": trip["mode"],
            "direction_id": trip["direction_id"], "headsign": trip["headsign"],
            "arrival": p.predicted, "scheduled": scheduled,
            "delay_seconds": p.predicted - scheduled if scheduled is not None else None,
            "vehicle_id": p.vehicle_id, "source": "live",
        })
    return result


def scheduled_arrivals(gtfs, stop_id, route_id=None, direction_id=None, now=None):
    """Timetable arrivals at a stop in the next WINDOW_SECONDS (yesterday's late trips too)."""
    now = now or int(datetime.now(TORONTO).timestamp())
    today = datetime.fromtimestamp(now, TORONTO).date()
    result = []
    for day in (today - timedelta(days=1), today):
        start = service_day_start(day)
        rows = gtfs.scheduled_at_stop(
            stop_id, gtfs.services_on(day),
            now - JUST_LEFT_SECONDS - start, now + WINDOW_SECONDS - start,
        )
        for row in rows:
            if not _matches(row, route_id, direction_id):
                continue
            result.append({
                "trip_id": row["trip_id"], "route_id": row["route_id"], "mode": row["mode"],
                "direction_id": row["direction_id"], "headsign": row["headsign"],
                "arrival": start + row["arrival"], "scheduled": start + row["arrival"],
                "delay_seconds": None, "vehicle_id": None, "source": "schedule",
            })
    return result


def arrivals(gtfs, index, stop_id, route_id=None, direction_id=None, now=None, limit=3):
    """
    Next arrivals at a stop, soonest first.

    Live predictions when there are any for this stop (and route/direction);
    otherwise timetable times. Each item: trip_id, route_id, mode,
    direction_id, headsign, arrival, scheduled, delay_seconds (None when not
    known, always None for the subway), vehicle_id, source ("live" or
    "schedule").
    """
    now = now or int(datetime.now(TORONTO).timestamp())
    found = live_arrivals(gtfs, index, stop_id, route_id, direction_id, now)
    if not found:
        found = scheduled_arrivals(gtfs, stop_id, route_id, direction_id, now)
    found.sort(key=lambda a: a["arrival"])
    return found[:limit]


def with_service_now(gtfs, index, routes, now=None):
    """
    Add next_arrival (epoch, or None if nothing comes in WINDOW_SECONDS) and
    running (due within RUNNING_SECONDS) to each place route (gtfs.place_routes).
    """
    now = now or int(datetime.now(TORONTO).timestamp())
    for route in routes:
        found = arrivals(gtfs, index, route["stop_id"], route["route_id"],
                         route["direction_id"], now, limit=1)
        route["next_arrival"] = found[0]["arrival"] if found else None
        route["running"] = bool(found) and found[0]["arrival"] - now <= RUNNING_SECONDS
    return routes


def service_date_of(epoch):
    """Toronto calendar date of an epoch time (for picking the GTFS version)."""
    return datetime.fromtimestamp(epoch, TORONTO).date()

