# src/api/app.py

"""
WaitWise API, plus a dashboard page to look at it.

Run locally:
    uvicorn src.api.app:app --reload
then open http://localhost:8000 (dashboard) or http://localhost:8000/docs (API).

Endpoints (all JSON, all times epoch seconds):
    GET /api/status                         schedule version, feed ages and errors
    GET /api/places/nearby?lat=&lon=        stations and stops near a point
    GET /api/places/{place_id}/routes       routes, directions, boarding stops, running now
    GET /api/stops/{stop_id}/arrivals       next arrivals (?route=&direction=)
    GET /api/routes/{route_id}              route details and lines to draw (?direction=)
    GET /api/routes/{route_id}/vehicles     vehicles on the route now (?direction=)
"""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from src.api.live import GtfsSource, LiveData, now_epoch
from src.transit.realtime import arrivals, with_service_now
from src.transit.vehicles import route_map, vehicles_on_route

STATIC_DIR = Path(__file__).parent / "static"

MAX_RADIUS_M = 1500


def create_app(live=None, start_refresh=True):
    """Build the app. Tests pass their own LiveData and no refresh thread."""

    @asynccontextmanager
    async def lifespan(app):
        if app.state.live is None:
            app.state.live = LiveData(GtfsSource.from_env())
        if start_refresh:
            app.state.live.start()
        yield
        app.state.live.stop()

    app = FastAPI(title="WaitWise", lifespan=lifespan)
    app.state.live = live
    # The mobile app and the dashboard may be served from other origins
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET"])

    def data():
        return app.state.live

    @app.get("/api/status")
    def status():
        return data().status()

    @app.get("/api/places/nearby")
    def nearby(lat: float = Query(ge=-90, le=90), lon: float = Query(ge=-180, le=180),
               radius: int = Query(500, ge=50, le=MAX_RADIUS_M),
               limit: int = Query(20, ge=1, le=50)):
        return {"places": data().gtfs.nearby_places(lat, lon, radius_m=radius, limit=limit)}

    @app.get("/api/places/{place_id}/routes")
    def place_routes(place_id: str):
        live = data()
        place = live.gtfs.stop(place_id)
        if place is None:
            raise HTTPException(404, f"No stop or station {place_id}")
        now = now_epoch()
        routes = with_service_now(live.gtfs, live.predictions, live.gtfs.place_routes(place_id), now)
        return {"place": place, "now": now, "routes": routes}

    @app.get("/api/stops/{stop_id}/arrivals")
    def stop_arrivals(stop_id: str, route: str | None = None, direction: int | None = None,
                      limit: int = Query(3, ge=1, le=10)):
        live = data()
        stop = live.gtfs.stop(stop_id)
        if stop is None:
            raise HTTPException(404, f"No stop {stop_id}")
        now = now_epoch()
        found = arrivals(live.gtfs, live.predictions, stop_id, route, direction, now, limit)
        return {"stop": stop, "now": now, "arrivals": found}

    @app.get("/api/routes/{route_id}")
    def route(route_id: str, direction: int = Query(0, ge=0, le=1)):
        found = route_map(data().gtfs, route_id, direction)
        if found is None:
            raise HTTPException(404, f"No route {route_id}")
        return found

    @app.get("/api/routes/{route_id}/vehicles")
    def route_vehicles(route_id: str, direction: int | None = Query(None, ge=0, le=1)):
        live = data()
        if live.gtfs.route(route_id) is None:
            raise HTTPException(404, f"No route {route_id}")
        now = now_epoch()
        return {"now": now,
                "vehicles": vehicles_on_route(live.gtfs, live.vehicles, route_id, direction, now)}

    @app.get("/", include_in_schema=False)
    def dashboard():
        return FileResponse(STATIC_DIR / "index.html")

    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    return app


app = create_app()
