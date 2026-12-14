# WaitWise

Station-level delay information for the Toronto Transit Commission (TTC):
historical patterns, delay risk prediction, and (later) live delays.
Starting with the subway, then streetcar and bus.

## Status

- [x] Raw data download (TTC delay logs 2014–present, GTFS, weather)
- [x] Automated monthly data snapshots (GitHub Actions → Releases)
- [x] Subway data pipeline
  - [x] Step 1: load all raw files into one table
  - [x] Step 2: normalize line / station / bound
  - [x] Step 3: clean duplicates and invalid values
  - [x] Step 4: validation report
- [x] Realtime feed collector (GTFS-Realtime snapshots on a small server)
- [ ] App server
  - [x] Schedule (GTFS) database: nearby stops, routes per stop
  - [x] Daily schedule update on the server
  - [x] Live arrivals and delays (subway: countdown only)
  - [x] Live vehicle positions and route maps (bus, streetcar)
  - [x] API and dashboard page
- [ ] App (React Native with Expo; Swift/Kotlin only where needed, e.g. home screen widgets)
  - [x] Favourites, nearby stops, routes at a stop with live arrivals
  - [x] Route map with live vehicles
- [ ] PATH directions (step-by-step routes through the underground walkway)
  - [x] Walking graph from OpenStreetMap, with cleaning rules and checks
  - [ ] Route search and step-by-step directions (server)
  - [ ] PATH screen in the app
- [ ] Subway delay model (paused after the baseline)
  - [x] Cell table: station-line x service day x time band
  - [x] Baseline: past delay rates, scored on later dates
  - [ ] First model
- [ ] Streetcar, bus

## Project structure

```
WaitWise/
├── .github/workflows/
│   └── download-data.yml       # Downloads all data twice a month, publishes a Release
├── deploy/                     # Server setup (collector, schedule update, API)
│   ├── setup_server.sh
│   ├── waitwise-api.service
│   ├── waitwise-collector.service
│   ├── waitwise-collector.timer
│   ├── waitwise-gtfs.service
│   └── waitwise-gtfs.timer
├── data/
│   ├── raw/                    # Raw downloads (not in git)
│   ├── reference/              # Hand-checked lookup tables (in git)
│   │   ├── subway_stations.csv         # Official stations from GTFS (+ Line 3)
│   │   ├── subway_station_aliases.csv  # Old names and TTC shorthand
│   │   └── subway_code_supplements.csv # Delay codes missing from the TTC code tables
│   ├── processed/              # Pipeline outputs (not in git)
│   └── realtime/               # Realtime feed snapshots (not in git)
├── mobile/                     # React Native app (Expo), see mobile/README.md
├── scripts/
│   ├── download_data.py        # Download all raw data from the original sources
│   ├── fetch_data_release.sh   # Download the newest data Release instead
│   ├── collect_realtime.py     # Save one snapshot of every realtime feed
│   ├── build_model_cells.py    # Build the Model 1 cell table
│   ├── evaluate_baseline.py    # Score the Model 1 baselines
│   ├── build_gtfs_db.py        # Load a GTFS zip into SQLite
│   ├── update_gtfs.py          # Download a new GTFS and build it (server, daily)
│   ├── build_station_reference.py  # Rebuild subway_stations.csv from GTFS
│   ├── build_traffic_signals.py    # Rebuild the traffic signals shown on the dashboard map
│   ├── build_path_graph.py     # Download OpenStreetMap around PATH and build the walking graph
│   └── build_subway_dataset.py # Run the subway data pipeline
├── src/
│   └── data/
│       ├── subway.py           # Subway pipeline steps
│       └── stations.py         # Station reference and name matching
│   ├── api/
│   │   ├── app.py              # API endpoints and dashboard
│   │   ├── live.py             # Schedule + latest feeds, refreshed in the background
│   │   └── static/
│   │       ├── index.html      # Dashboard page (map, nearby, favourites)
│   │       └── traffic_signals.geojson  # Traffic signal locations (City of Toronto)
│   ├── transit/
│   │   ├── alerts.py           # Service alerts by route and station
│   │   ├── gtfs.py             # Schedule database and queries
│   │   ├── gtfs_update.py      # Keep every GTFS version, pick the one for a day
│   │   ├── realtime.py         # Live arrivals and delays at a stop
│   │   └── vehicles.py         # Live vehicle positions and route lines
│   └── realtime/
│       └── collector.py        # Realtime feed snapshots
│   └── path/
│       ├── osm.py              # Raw OpenStreetMap extract around PATH
│       └── graph.py            # Cleaning rules, walking graph and checks
│   └── model/
│       ├── cells.py            # Model 1 cells and target
│       └── baseline.py         # Past-rate baselines and metrics
└── tests/
    ├── test_subway_data.py
    ├── test_stations.py
    ├── test_collector.py
    ├── test_model_cells.py
    ├── test_api.py
    ├── test_baseline.py
    ├── test_gtfs.py
    ├── test_gtfs_update.py
    ├── test_realtime.py
    ├── test_path_graph.py
    └── test_vehicles.py
```

## Setup

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt     # requirements-server.txt is the subset the server needs
```

## Get the data

Either download the latest snapshot from GitHub Releases (fast):

```bash
bash scripts/fetch_data_release.sh
```

or download everything from the original sources:

```bash
python scripts/download_data.py
```

## Build the subway dataset

```bash
python scripts/build_subway_dataset.py
```

Each step writes its output to `data/processed/subway/` and prints a report:

| File | Contents |
|---|---|
| `01_loaded.csv` | All raw files combined, values unchanged |
| `02_normalized.csv` | + location type, station, line, bound |
| `02_station_mapping.csv` | Every distinct raw station text and what it was matched to |
| `03_clean.csv` | Exact duplicates removed; weekday, clean minutes and vehicle, code description and status, flags added |
| `03_removed_rows.csv` | Every removed row, with the reason |
| `04_checks.csv` | Validation checks (read-only): rows found and what they mean |
| `04_rows_by_month.csv` | Rows per month, to spot missing or thin months |
| `04_rows_by_station_year.csv` | Rows per station per year |

If a station name is not matched, add a row to
`data/reference/subway_station_aliases.csv` and run the build again.

If the report lists codes that are in no table, add them to
`data/reference/subway_code_supplements.csv`. `code_status` says how far each
description can be trusted:

| code_status | Meaning |
|---|---|
| `official` | From the TTC subway or Line 3 code tables |
| `other_mode` | From the TTC bus or streetcar code table (`source_table`) |
| `inferred` | Not in any TTC table; meaning worked out from the data |
| `undefined` | Not in any TTC table; meaning unknown |
| `not_listed` | In no table and not in the supplements file yet |
| `missing` | No code was entered |

When the TTC publishes a code that is in the supplements file, the official
description is used and the build asks for the row to be removed.

## Build the model data

Model 1 predicts whether a delay of 5 minutes or more starts at a station, on
a line, during a time band of a service day.

```bash
python scripts/build_model_cells.py
```

| File | Contents |
|---|---|
| `data/processed/model/subway_cells.csv` | One row per station, line, service day and time band, with incident counts and the target |
| `data/processed/model/subway_cells_excluded.csv` | Incident rows not placed in a cell, with the reason |

Time bands: `am_peak` 05–10, `midday` 10–15, `pm_peak` 15–19, `evening` 19–02.
Rows after midnight belong to the previous service day. Line 3 (closed) and
line-wide or between-station incidents are left out.

### Baseline

```bash
python scripts/evaluate_baseline.py
```

Scores past-rate baselines on later dates than they were built from: trained
up to 2024 and scored on 2025 (validation, used to pick one), then trained up
to 2025 and scored on 2026 (test). The picked baseline's test score is what a
model has to beat. Results go to `baseline_scores.csv` and
`baseline_calibration.csv` in `data/processed/model/`.

## Schedule database (GTFS)

The app server reads the TTC schedule from SQLite instead of the 340 MB GTFS
text files, so it only loads what a request needs.

```bash
python scripts/build_gtfs_db.py      # data/raw/gtfs/merged/completegtfs.zip -> data/processed/gtfs/ttc.sqlite
```

On the server, `update_gtfs.py` runs daily. The TTC publishes a new GTFS about
every 6 weeks, each for a fixed date range, sometimes before and sometimes
after that range starts. Every version is kept (`zips/`), each gets its own
database (`feeds/`), and the server uses the version that covers the day. If
none does, the newest is used and flagged as stale.

## PATH walking graph

PATH, the 30 km underground walkway downtown, has no official open dataset,
but it is mapped in OpenStreetMap with corridors, levels, steps, escalators
and elevators. This builds the walking graph that PATH directions will use:

```bash
python scripts/build_path_graph.py --download   # new raw extract, then build
python scripts/build_path_graph.py              # rebuild from the newest raw extract
```

1. One Overpass query fetches every walkable way around PATH (streets
   included, to bridge gaps), named buildings, entrances and elevators. The
   response is saved unchanged as `data/raw/osm/path/<OSM time>.json`.
2. Each way is kept or dropped for one reason: `not_walkable`, `access`
   (private, customers, delivery), `separate_sidewalk` (walk the sidewalk
   instead), `no_sidewalk`, `broken`. Kept ways are marked as walkway, steps,
   escalator or elevator; sheltered and underground; with levels, walking
   direction, and the named building each segment lies in. Rules and their
   reasons are in `src/path/graph.py`.
3. Checks (sheltered length, size of the connected PATH core, entrances on
   the graph) must pass before `data/processed/path/graph.json` is replaced,
   so a broken download never overwrites a good graph. `report.json` keeps
   the numbers.

The 2026-12-13 extract: 8,112 ways kept, 35.6 km sheltered, 21.9 km of it in
one connected PATH core (Union Station to Atrium on Bay, CBC to Commerce
Court), 160 escalators, 613 entrances on the graph. Known gaps in the source:
70 of the 160 escalators have no running direction, almost no section has
opening hours, and a few links (such as Union Station Bus Terminal) are not
connected underground.

## API and dashboard

```bash
python scripts/build_gtfs_db.py        # once, and after a new GTFS
uvicorn src.api.app:app --reload
```

Open http://localhost:8000 for the dashboard (nearby stops, favourites, live
arrivals, service alerts, route map with vehicles) or http://localhost:8000/docs for the API.
A link like `/#stop=8126&route=510&dir=0` opens with that route selected.

The map is drawn from vector tiles ([OpenFreeMap](https://openfreemap.org)), so
that footpaths, shops, bikes and traffic signals can each be switched on with
the buttons in its corner; all start hidden. "PATH map" opens a separate map of
PATH, the underground walkways downtown. Traffic signal locations come from City of Toronto Open Data
(`python scripts/build_traffic_signals.py` refreshes them) and contain
information licensed under the Open Government Licence – Toronto.

| Endpoint | Returns |
|---|---|
| `GET /api/status` | Schedule version, age and errors of each live feed |
| `GET /api/places/nearby?lat=&lon=&radius=` | Stations and stops nearby, with modes and routes |
| `GET /api/places/{id}/routes` | Routes, directions and boarding stops at a place; which run now (`running`, `next_arrival`); alerts per route and for the place |
| `GET /api/stops/{id}/arrivals?route=&direction=` | Next arrivals; delay for bus and streetcar; alerts for the route and station |
| `GET /api/alerts?route=&stop=` | Service alerts active now, most serious first |
| `GET /api/routes/{id}?direction=` | Route colour and lines to draw |
| `GET /api/routes/{id}/vehicles?direction=` | Buses and streetcars on the route now |

The server fetches the live feeds every 20 seconds and every request reads that
copy. Arrivals come from the live feeds when there are any, otherwise from the
timetable (`source: "schedule"`). The subway has countdowns but no delay (its
live trip ids do not match the timetable) and no map (the TTC does not publish
train positions).

Service alerts come from the TTC alert feed. An alert about a route is shown on
that route wherever it is boarded, since a closure further along still matters;
an alert about a station alone (an elevator or escalator out of service) is
shown only there. Only alerts active now are shown.

## App

The React Native app is in `mobile/` (Expo, iOS and Android). See
[mobile/README.md](mobile/README.md) to run it with Expo Go.

## Collect realtime feeds

The TTC does not publish an archive of its live feeds, so they are saved here.
Every minute the collector fetches the trip update, subway trip update,
vehicle position and alert feeds from gtfsrt.ttc.ca and saves each one only if
its content changed. Every fetch is logged, so gaps can be found later.

```bash
python scripts/collect_realtime.py          # one run, saves to data/realtime/
```

On a Debian/Ubuntu server, `sudo bash deploy/setup_server.sh` installs it with a
systemd timer that runs it every minute.

## Tests

```bash
pytest tests/ -v
```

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
