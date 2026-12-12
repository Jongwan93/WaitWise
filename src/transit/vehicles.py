# src/transit/vehicles.py

"""
Where the buses and streetcars of a route are right now.

From the TTC vehicle position feed (/vehicles/position). The TTC does not
publish subway train positions, so the subway has no map, only countdowns.

What is left out, from a snapshot on 2026-12-01 11:42 (1,468 vehicles):
    - 271 vehicles with no trip: not carrying passengers (going to or from
      the garage, or waiting between trips; inferred, the feed does not say)
    - 25 vehicles on trips marked DELETED: the GTFS-Realtime spec says these
      should not be shown to riders
    - positions older than STALE_SECONDS: the vehicle stopped reporting

The feed's stop_id and current_status are not used. Its stop_id is not the
GTFS stop near the vehicle (median 12.8 km away in the snapshot), so status
"stopped at / in transit to" that stop means nothing either. Instead the
nearest stop of the vehicle's own trip is found here: within 300 m for 95%
of vehicles, so the vehicles are on their routes and this is reliable.

Occupancy is in the feed but not used yet: 77% of in-service vehicles at
11:42 on a weekday were "EMPTY", which looks like a default value rather than
a measurement. To be checked against more data before it is shown.

    index_vehicles(feed)                          -> vehicles per route
    vehicles_on_route(gtfs, index, route, dir)    -> one route's vehicles
    route_map(gtfs, route, dir)                   -> lines to draw
"""

from datetime import datetime

from google.transit import gtfs_realtime_pb2

from src.transit.gtfs import distance_m
from src.transit.realtime import TORONTO

STALE_SECONDS = 300

# Name the trip's nearest stop only if the vehicle is this close to it
NEAR_STOP_METERS = 400

# A shape must be used by this share of a direction's trips to be drawn
# (drops one-off garage trips and rare short turns, keeps branches)
MIN_SHAPE_SHARE = 0.1



def index_vehicles(feed):
    """
    route_id -> [vehicle] for vehicles carrying passengers.

    Each vehicle: vehicle_id, trip_id, route_id, lat, lon, bearing,
    speed_kmh, timestamp.
    """
    index = {}
    for entity in feed.entity:
        if not entity.HasField("vehicle"):
            continue
        v = entity.vehicle
        if not v.trip.trip_id or not v.trip.route_id:
            continue
        if v.trip.schedule_relationship == gtfs_realtime_pb2.TripDescriptor.DELETED:
            continue
        position = v.position
        index.setdefault(v.trip.route_id, []).append({
            "vehicle_id": v.vehicle.id,
            "trip_id": v.trip.trip_id,
            "route_id": v.trip.route_id,
            "lat": round(position.latitude, 6),
            "lon": round(position.longitude, 6),
            "bearing": round(position.bearing) if position.HasField("bearing") else None,
            "speed_kmh": round(position.speed * 3.6) if position.HasField("speed") else None,
            "timestamp": int(v.timestamp) if v.timestamp else None,
        })
    return index


def vehicles_on_route(gtfs, index, route_id, direction_id=None, now=None):
    """
    Vehicles on a route (optionally one direction), with direction, headsign,
    the trip's nearest stop and age. Stale positions and trips not in the
    schedule are left out.
    """
    now = now or int(datetime.now(TORONTO).timestamp())
    vehicles = [v for v in index.get(route_id, [])
                if v["timestamp"] is not None and now - v["timestamp"] <= STALE_SECONDS]
    trips = gtfs.trips(v["trip_id"] for v in vehicles)

    result = []
    for v in vehicles:
        trip = trips.get(v["trip_id"])
        if trip is None:
            continue
        if direction_id is not None and trip["direction_id"] != direction_id:
            continue
        result.append(v | {
            "direction_id": trip["direction_id"],
            "headsign": trip["headsign"],
            "near_stop": nearest_stop(gtfs.trip_stops(v["trip_id"]), v["lat"], v["lon"]),
            "age_seconds": now - v["timestamp"],
        })
    result.sort(key=lambda v: v["vehicle_id"])
    return result


def nearest_stop(stops, lat, lon):
    """The closest of a trip's stops if within NEAR_STOP_METERS: {stop_id, name, distance_m}."""
    best = None
    for stop in stops:
        d = distance_m(lat, lon, stop["lat"], stop["lon"])
        if best is None or d < best[0]:
            best = (d, stop)
    if best is None or best[0] > NEAR_STOP_METERS:
        return None
    return {"stop_id": best[1]["stop_id"], "name": best[1]["name"], "distance_m": round(best[0])}


def route_map(gtfs, route_id, direction_id):
    """Route details and the lines to draw for one direction, or None if unknown."""
    route = gtfs.route(route_id)
    if route is None:
        return None
    return {
        "route_id": route_id,
        "short_name": route["short_name"],
        "long_name": route["long_name"],
        "mode": route["mode"],
        "color": route["color"] or None,
        "direction_id": direction_id,
        "shapes": gtfs.route_shapes(route_id, direction_id, min_share=MIN_SHAPE_SHARE),
    }
