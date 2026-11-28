# WaitWise

Station-level delay information for the Toronto Transit Commission (TTC):
historical patterns, delay risk prediction, and (later) live delays.
Starting with the subway, then streetcar and bus.

## Status

- [x] Raw data download (TTC delay logs 2014–present, GTFS, weather)
- [x] Automated monthly data snapshots (GitHub Actions → Releases)
- [ ] Subway data pipeline
  - [x] Step 1: load all raw files into one table
  - [ ] Step 2: normalize line / station / bound
  - [ ] Step 3: clean duplicates and invalid values
  - [ ] Step 4: validation report
- [ ] Subway delay model
- [ ] Streetcar, bus

## Project structure

```
WaitWise/
├── .github/workflows/
│   └── download-data.yml       # Downloads all data twice a month, publishes a Release
├── data/
│   ├── raw/                    # Raw downloads (not in git)
│   └── processed/              # Pipeline outputs (not in git)
├── scripts/
│   ├── download_data.py        # Download all raw data from the original sources
│   ├── fetch_data_release.sh   # Download the newest data Release instead
│   └── build_subway_dataset.py # Run the subway data pipeline
├── src/
│   └── data/
│       └── subway.py           # Subway pipeline steps
└── tests/
    └── test_subway_data.py
```

## Setup

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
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

Each step writes its output to `data/processed/subway/` (e.g. `01_loaded.csv`)
and prints a report.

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

TTC and City of Toronto data are used under the Open Government Licence – Toronto.
