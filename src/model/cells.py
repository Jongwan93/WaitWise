# src/model/cells.py

"""
Model 1 data: one row ("cell") per station, line, service day and time band.

Target: did at least one delay of DELAY_THRESHOLD minutes or more start at
this station, on this line, during this time band?

Every cell is listed, including the many with no incident at all, because
"no delay" is most of what happens. Incidents that cannot be placed in a cell
are kept in a separate table with the reason, so nothing is dropped silently.

Steps:
    select_incidents   clean incident rows -> (used, excluded with reason)
    build_cells        every station-line x service day x time band
    label_cells        count incidents per cell and set the target
"""

import pandas as pd

DELAY_THRESHOLD = 5  # minutes

# Lines that still run. Line 3 closed in 2023 and will never be predicted.
MODEL_LINES = ["1", "2", "4"]

# The subway day runs past midnight: rows before this hour belong to the
# previous day's service. Hours 02-04 are the overnight closure (flagged in
# step 3 and left out).
SERVICE_DAY_START_HOUR = 5

# Hours of the service day in each band. 24 and 25 are 00 and 01 of the next date.
TIME_BANDS = {
    "am_peak": range(5, 10),
    "midday": range(10, 15),
    "pm_peak": range(15, 19),
    "evening": range(19, 26),
}

# Stations that opened after the delay logs start. Before this date they
# carried no passengers, so they have no cells.
# Line 1 extension to Vaughan opened on 2017-12-17.
STATION_OPENED = {
    ("Downsview Park", "1"): "2017-12-17",
    ("Finch West", "1"): "2017-12-17",
    ("York University", "1"): "2017-12-17",
    ("Pioneer Village", "1"): "2017-12-17",
    ("Highway 407", "1"): "2017-12-17",
    ("Vaughan Metropolitan Centre", "1"): "2017-12-17",
}

INCIDENT_COLUMNS = [
    "incident_at", "service_date", "time_band", "station", "line",
    "code", "min_delay_clean", "is_delay",
]

CELL_COLUMNS = [
    "service_date", "time_band", "station", "line",
    "n_incidents", "n_delays", "delayed",
]


def service_hour(incident_at):
    """Hour of the service day: 00-04 become 24-28 (they belong to the day before)."""
    hour = incident_at.dt.hour
    return hour.where(hour >= SERVICE_DAY_START_HOUR, hour + 24)


def service_date(incident_at):
    early = incident_at.dt.hour < SERVICE_DAY_START_HOUR
    return incident_at.dt.normalize() - pd.to_timedelta(early.astype(int), unit="D")


def time_band(incident_at):
    """Band name per row, or NA for hours that are in no band (overnight)."""
    hour_to_band = {h: band for band, hours in TIME_BANDS.items() for h in hours}
    return service_hour(incident_at).map(hour_to_band)


def model_stations(reference):
    """Station-line pairs that get cells, with their first service date."""
    pairs = reference.loc[reference["line"].isin(MODEL_LINES), ["station", "line"]]
    opened = pd.Series(
        [STATION_OPENED.get((s, line)) for s, line in zip(pairs["station"], pairs["line"])],
        index=pairs.index,
    )
    return pairs.assign(opened=pd.to_datetime(opened)).reset_index(drop=True)


def date_range(clean):
    """
    First and last service day fully covered by the logs.

    The last calendar date is left out: its evening band runs into the next
    date, which is not in the logs yet.
    """
    first = clean["date"].min()
    last = clean["date"].max() - pd.Timedelta(days=1)
    return first, last


def select_incidents(clean, reference):
    """
    Split clean rows into incidents placed in a cell and the rest.

    Each excluded row gets the first reason that applies, in this order.
    Returns (used, excluded).
    """
    stations = model_stations(reference)
    first, last = date_range(clean)

    df = clean.copy()
    df["service_date"] = service_date(df["incident_at"])
    df["time_band"] = time_band(df["incident_at"])
    df = df.merge(stations, on=["station", "line"], how="left", indicator="_pair")
    in_reference = df.pop("_pair") == "both"

    reasons = [
        ("routine_entry", df["is_routine_entry"]),
        ("overnight", df["is_overnight"]),
        ("line3_after_closure", df["is_line3_after_closure"]),
        ("not_at_station", df["location_type"] != "station"),
        ("line_not_modeled", ~df["line"].isin(MODEL_LINES)),
        ("not_in_reference", ~in_reference),
        ("before_station_opened", df["service_date"] < df["opened"]),
        ("outside_date_range", (df["service_date"] < first) | (df["service_date"] > last)),
        ("no_time_band", df["time_band"].isna()),
        ("minutes_unknown", df["min_delay_clean"].isna()),
    ]
    df["exclusion_reason"] = pd.NA
    for reason, mask in reasons:
        mask = mask.fillna(False).astype(bool)
        df.loc[mask & df["exclusion_reason"].isna(), "exclusion_reason"] = reason

    excluded = df[df["exclusion_reason"].notna()].drop(columns="opened")
    used = df[df["exclusion_reason"].isna()].copy()
    used["is_delay"] = used["min_delay_clean"] >= DELAY_THRESHOLD

    if len(used) + len(excluded) != len(clean):
        raise RuntimeError("Rows were lost while selecting incidents")
    return used[INCIDENT_COLUMNS].reset_index(drop=True), excluded.reset_index(drop=True)


def build_cells(reference, first, last):
    """Every station-line x service day x time band, from the station's opening."""
    stations = model_stations(reference)
    days = pd.DataFrame({"service_date": pd.date_range(first, last, freq="D")})
    bands = pd.DataFrame({"time_band": list(TIME_BANDS)})
    cells = stations.merge(days, how="cross").merge(bands, how="cross")
    cells = cells[cells["opened"].isna() | (cells["service_date"] >= cells["opened"])]
    return cells.drop(columns="opened").reset_index(drop=True)


def label_cells(cells, incidents):
    """Add incident counts and the target (delayed) to every cell."""
    key = ["service_date", "time_band", "station", "line"]
    counts = incidents.groupby(key).agg(
        n_incidents=("is_delay", "size"), n_delays=("is_delay", "sum")
    )
    labeled = cells.merge(counts, on=key, how="left", validate="one_to_one")
    if labeled["n_incidents"].sum() != len(incidents):
        raise RuntimeError("Some incidents did not land in a cell")
    labeled[["n_incidents", "n_delays"]] = (
        labeled[["n_incidents", "n_delays"]].fillna(0).astype(int)
    )
    labeled["delayed"] = labeled["n_delays"] > 0
    labeled["time_band"] = pd.Categorical(labeled["time_band"], categories=list(TIME_BANDS))
    labeled = labeled.sort_values(key).reset_index(drop=True)
    labeled["time_band"] = labeled["time_band"].astype(str)
    return labeled[CELL_COLUMNS]


def cells_report(cells, excluded):
    """Summarize the cell table for review."""
    year = cells["service_date"].dt.year
    return {
        "cells": len(cells),
        "station_lines": cells[["station", "line"]].drop_duplicates().shape[0],
        "first_day": cells["service_date"].min().date(),
        "last_day": cells["service_date"].max().date(),
        "delay_rate": cells["delayed"].mean(),
        "excluded_by_reason": excluded["exclusion_reason"].value_counts(),
        "excluded_delays_by_reason": excluded.loc[
            excluded["min_delay_clean"] >= DELAY_THRESHOLD, "exclusion_reason"
        ].value_counts(),
        "delay_rate_by_band": cells.groupby("time_band", sort=False)["delayed"].mean(),
        "delay_rate_by_line": cells.groupby("line")["delayed"].mean(),
        "delay_rate_by_year": cells.groupby(year)["delayed"].mean(),
        "delay_rate_by_weekday": cells.groupby(cells["service_date"].dt.day_name(), sort=False)[
            "delayed"
        ].mean(),
        "cells_with_two_or_more_delays": (cells["n_delays"] >= 2).mean(),
    }
