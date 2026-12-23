# WaitWise

**Live TTC arrivals and vehicle positions for the routes you ride every day.**

WaitWise is a Toronto transit app for iOS, Android and the web, built on the
TTC's open schedule and real-time feeds. Save the stop, route and direction
you take every day, open the app, and see when the next bus, streetcar or
train arrives and where it is right now, without searching each time.

## Features

- **Favourites first.** Save a route at a stop in one direction. The home
  screen shows live arrivals for each one, refreshed every 20 seconds, and
  puts the route you usually open at this time of day on top: the 8 AM bus to
  work in the morning, the 6 PM one home in the evening.
- **Live vehicle map.** Every bus and streetcar on a route, with its heading,
  and your stop on the line.
- **Late or early.** Each arrival shows how far it is from the timetable.
- **Subway countdowns.** "Due · 3 min · 6 min", like the platform signs.
- **Nearby stops.** Stations and stops around you; at each one, the routes
  running now come first.
- **Service alerts.** Closures and elevator outages, shown on the routes and
  stations they affect.
- **Web dashboard.** The same data in a browser, plus a map of PATH,
  downtown Toronto's 30 km underground walkway.

## How it works

```mermaid
flowchart LR
    RT["TTC live feeds<br/>(GTFS-Realtime)"] -->|every 20 s| API
    GTFS["TTC schedule<br/>(GTFS, new every ~6 weeks)"] -->|daily check| DB[("SQLite<br/>one per schedule version")]
    DB --> API["FastAPI server<br/>Google Cloud"]
    API --> APP["React Native app<br/>iOS · Android"]
    API --> WEB["Web dashboard"]
    RT -->|every minute| ARCHIVE[("Live feed archive")]
```

One small server reads the TTC feeds and serves a simple API. The app and
the dashboard only talk to that API.

## Engineering highlights

### Making messy live data trustworthy

- The stop given in the TTC vehicle feed turned out to be unreliable: a median
  of 12.8 km from the vehicle. WaitWise ignores it and finds the nearest stop
  on the vehicle's own trip instead; 95% of vehicles then land within 300 m of
  a stop.
- Live subway trips do not match timetable trips (trains run on headways), and
  naive delay math gave delays of −364 minutes. The subway shows countdowns
  only: no delay is better than a wrong one.
- Vehicles with no trip, cancelled trips and positions older than 5 minutes
  are dropped. Crowding is not shown: 77% of readings say "empty", which looks
  like a default value, not a measurement.

### Schedules that change under you

The TTC publishes a new schedule about every six weeks, sometimes after the
date it starts. Every version is kept with its own database, the server picks
the one that covers each service day (trips after midnight belong to the day
before). If none does, it falls back to the newest one and flags the
answers as stale.

### Small, cheap, always on

- The full schedule is 340 MB of text with 3.3 million stop times. Requests
  query an indexed SQLite database instead, so the API fits in a 500 MB
  memory limit on a free-tier Google Cloud VM (e2-micro).
- A background thread refreshes the live feeds every 20 seconds and keeps the
  last good copy when the TTC does not respond.
- systemd timers run the daily schedule update and a collector that archives
  every live feed each minute, because the TTC keeps no history of them.

### Data pipelines with strict rules

- **Delay history:** 273,000 subway delay records (2014–2026) are loaded,
  matched to official stations across years of spelling variants, and
  cleaned. Raw files are never changed, every removed row is kept with its
  reason, and delay codes whose meaning had to be worked out are labelled
  `inferred`.
- **PATH directions (later):** PATH has no official dataset, so the
  walking graph is built from OpenStreetMap: 8,112 walkways kept or dropped by
  explicit rules, with 21.9 km of connected indoor walkway, levels,
  escalators and elevators. A new download replaces the graph only after it
  passes validation checks.

### Honest model evaluation

A model to predict subway delays of 5 minutes or more (per station, line, day
and time band) was first measured against simple past-rate baselines on a
strict time split: built on data up to 2024, tuned on 2025, tested on 2026.
The best baseline scores an AUC of 0.640 on 2026. The model is paused while
the rider-facing app comes first.

## Tech stack

| Area | Tools |
|---|---|
| Mobile | React Native, Expo (SDK 58), Expo Router, TypeScript, TanStack Query, react-native-maps |
| Backend | Python 3.11, FastAPI, SQLite, GTFS-Realtime (protobuf) |
| Infrastructure | Google Cloud Compute Engine, systemd services and timers, GitHub Actions |
| Data | pandas, NumPy, OpenStreetMap (Overpass) |
| Quality | pytest (239 tests), strict TypeScript, ESLint, Ruff |

## Roadmap

- [x] Favourites, nearby stops, live arrivals and delays
- [x] Live vehicle maps and service alerts
- [x] Web dashboard
- [ ] Home screen widgets (iOS done in Swift; Android in Kotlin next)
- [ ] App Store and Google Play release
- [ ] PATH step-by-step directions (later; walking graph done)
- [ ] Subway delay model (paused after the baseline)

## Run it locally

```bash
pip install -r requirements.txt
bash scripts/fetch_data_release.sh   # or: python scripts/download_data.py
python scripts/build_gtfs_db.py
uvicorn src.api.app:app --reload     # dashboard at http://localhost:8000

cd mobile && npm install && npx expo start
```

Setup, data pipelines and the API reference are in
[docs/DEVELOPMENT.md](docs/DEVELOPMENT.md).

## Data sources

| Data | Source |
|---|---|
| TTC subway, streetcar, bus, LRT delay logs | [City of Toronto Open Data](https://open.toronto.ca/) |
| TTC GTFS schedules | City of Toronto Open Data |
| TTC live feeds (GTFS-Realtime) | [gtfsrt.ttc.ca](https://gtfsrt.ttc.ca) |
| Daily weather observations | Environment and Climate Change Canada |
| Hourly weather and archived forecasts | [Open-Meteo](https://open-meteo.com/) (CC BY 4.0) |
| PATH walkways, buildings, entrances | [OpenStreetMap](https://www.openstreetmap.org/copyright) via Overpass (© OpenStreetMap contributors, ODbL) |

TTC and City of Toronto data are used under the Open Government Licence – Toronto.

## License

The code is released under the [MIT License](LICENSE). The license covers the
code only; the data keeps its own terms listed above.
