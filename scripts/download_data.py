# scripts/download_data.py

"""
Download every raw dataset WaitWise uses into data/raw/.

Sources:
  - City of Toronto Open Data (CKAN): TTC delay logs for subway, streetcar,
    bus and LRT, delay code descriptions, GTFS static schedules, subway
    shapefile and station usage counts.
  - Environment and Climate Change Canada (ECCC): observed daily weather for
    Toronto City and Toronto Pearson.
  - Open-Meteo: complete hourly weather reanalysis and archived hourly
    forecasts (used to train on "what the forecast said", not what happened).

Re-run any time; files that already exist are skipped unless --force is given.
Files that are refreshed upstream (e.g. "since 2025" delay files, GTFS, the
current year's weather) are always re-downloaded.

Usage:
    python scripts/download_data.py              # everything
    python scripts/download_data.py --only ttc   # one group: ttc, gtfs, weather
"""

import argparse
import datetime as dt
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"

CKAN_API = "https://ckan0.cf.opendata.inter.prod-toronto.ca/api/3/action/package_show"
ECCC_BULK = "https://climate.weather.gc.ca/climate_data/bulk_data_e.html"
OPEN_METEO_ARCHIVE = "https://archive-api.open-meteo.com/v1/archive"
OPEN_METEO_HIST_FORECAST = "https://historical-forecast-api.open-meteo.com/v1/forecast"

FIRST_YEAR = 2014
# Downtown Toronto (Union Station area), used for gridded weather
TORONTO_LAT, TORONTO_LON = 43.6453, -79.3806

# CKAN package id -> local sub-directory
CKAN_PACKAGES = {
    "ttc": {
        "ttc-subway-delay-data": "delays/subway",
        "ttc-streetcar-delay-data": "delays/streetcar",
        "ttc-bus-delay-data": "delays/bus",
        "ttc-lrt-delay-data": "delays/lrt",
        "ttc-subway-shapefiles": "reference/subway_shapefile",
        "ttc-ridership-subway-scarborough-rt-station-usage": "reference/station_usage",
    },
    "gtfs": {
        "ttc-routes-and-schedules": "gtfs/ttc",
        "merged-gtfs-ttc-routes-and-schedules": "gtfs/merged",
    },
}

# ECCC station ids (not climate ids): Toronto City, Toronto Pearson Intl
ECCC_STATIONS = {"toronto_city": 31688, "toronto_pearson": 51459}

HOURLY_VARS = [
    "temperature_2m",
    "precipitation",
    "rain",
    "snowfall",
    "snow_depth",
    "wind_speed_10m",
    "wind_gusts_10m",
    "visibility",
    "weather_code",
]

USER_AGENT = "WaitWise-data-downloader/1.0"

# URLs that still failed after all retries (checked at the end of main)
FAILED = []


def fetch(url, dest, force=False, retries=3):
    """Download url to dest. Returns True if a file was written."""
    dest = Path(dest)
    if dest.exists() and dest.stat().st_size > 0 and not force:
        print(f"  skip   {dest.relative_to(ROOT)}")
        return False
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=300) as resp, open(tmp, "wb") as f:
                while chunk := resp.read(1 << 20):
                    f.write(chunk)
            tmp.replace(dest)
            size_mb = dest.stat().st_size / 1e6
            print(f"  ok     {dest.relative_to(ROOT)} ({size_mb:.1f} MB)")
            return True
        except Exception as e:  # network errors are retried
            print(f"  retry  {dest.name} ({attempt}/{retries}): {e}")
            time.sleep(2 * attempt)
    tmp.unlink(missing_ok=True)
    print(f"  FAILED {url}")
    FAILED.append(url)
    return False


def get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=120) as resp:
        return json.load(resp)


def is_live_file(name):
    """Files that upstream keeps appending to and must be re-downloaded."""
    return "since-2025" in name or name.endswith(".zip") or "lrt" in name


def download_ckan_group(group, force):
    for package_id, subdir in CKAN_PACKAGES[group].items():
        print(f"\n[{package_id}]")
        meta = get_json(f"{CKAN_API}?id={package_id}")["result"]
        seen = set()
        for res in meta["resources"]:
            url = res["url"]
            fmt = (res.get("format") or "").upper()
            # Datastore dumps duplicate the CSV resource; XML/JSON duplicate it too
            if "/datastore/dump/" in url or fmt in {"XML", "JSON", "WEB"}:
                continue
            name = urllib.parse.unquote(url.rsplit("/", 1)[-1])
            if name in seen:
                continue
            seen.add(name)
            fetch(url, RAW / subdir / name, force=force or is_live_file(name))
        # Keep the metadata so we know when each file was last refreshed upstream
        meta_path = RAW / subdir / "_ckan_metadata.json"
        meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False))


def download_weather(force):
    this_year = dt.date.today().year

    print("\n[ECCC daily observations]")
    for label, station_id in ECCC_STATIONS.items():
        for year in range(FIRST_YEAR, this_year + 1):
            params = {
                "format": "csv",
                "stationID": station_id,
                "Year": year,
                "Month": 1,
                "Day": 1,
                "timeframe": 2,  # 2 = daily
                "submit": "Download Data",
            }
            url = f"{ECCC_BULK}?{urllib.parse.urlencode(params)}"
            dest = RAW / "weather" / "eccc_daily" / f"{label}_{year}.csv"
            fetch(url, dest, force=force or year == this_year)

    print("\n[Open-Meteo hourly reanalysis]")
    end = dt.date.today() - dt.timedelta(days=6)  # archive lags ~5 days
    for year in range(FIRST_YEAR, end.year + 1):
        start_d = dt.date(year, 1, 1)
        end_d = min(dt.date(year, 12, 31), end)
        params = {
            "latitude": TORONTO_LAT,
            "longitude": TORONTO_LON,
            "start_date": start_d.isoformat(),
            "end_date": end_d.isoformat(),
            "hourly": ",".join(HOURLY_VARS),
            "timezone": "America/Toronto",
            "format": "csv",
        }
        url = f"{OPEN_METEO_ARCHIVE}?{urllib.parse.urlencode(params)}"
        dest = RAW / "weather" / "openmeteo_hourly" / f"toronto_{year}.csv"
        fetch(url, dest, force=force or year == end.year)

    print("\n[Open-Meteo archived hourly forecasts]")
    # Archived forecasts are available from 2022 onward
    for year in range(2022, end.year + 1):
        start_d = dt.date(year, 1, 1)
        end_d = min(dt.date(year, 12, 31), end)
        params = {
            "latitude": TORONTO_LAT,
            "longitude": TORONTO_LON,
            "start_date": start_d.isoformat(),
            "end_date": end_d.isoformat(),
            "hourly": ",".join(HOURLY_VARS),
            "timezone": "America/Toronto",
            "format": "csv",
        }
        url = f"{OPEN_METEO_HIST_FORECAST}?{urllib.parse.urlencode(params)}"
        dest = RAW / "weather" / "openmeteo_forecast" / f"toronto_{year}.csv"
        fetch(url, dest, force=force or year == end.year)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    parser.add_argument("--only", choices=["ttc", "gtfs", "weather"])
    parser.add_argument("--force", action="store_true", help="re-download all")
    args = parser.parse_args()

    groups = [args.only] if args.only else ["ttc", "gtfs", "weather"]
    for group in groups:
        if group == "weather":
            download_weather(args.force)
        else:
            download_ckan_group(group, args.force)

    if FAILED:
        print(f"\n{len(FAILED)} download(s) failed:")
        for url in FAILED:
            print(f"  {url}")
        return 1

    print(f"\nDone. Data is in {RAW.relative_to(ROOT)}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
