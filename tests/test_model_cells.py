# tests/test_model_cells.py

"""Tests for the Model 1 cell table (src/model/cells.py)."""

import pandas as pd
import pytest

from src.model.cells import (
    TIME_BANDS,
    build_cells,
    date_range,
    label_cells,
    select_incidents,
    service_date,
    time_band,
)

REFERENCE = pd.DataFrame(
    {
        "station": ["Union", "Bloor-Yonge", "Bloor-Yonge", "Kennedy", "Finch West"],
        "line": ["1", "1", "2", "3", "1"],
    }
)


def rows(**overrides):
    """One clean incident row per item; override any column with a list."""
    n = len(next(iter(overrides.values()), [None]))
    base = {
        "incident_at": ["2024-03-05 08:10"] * n,
        "date": ["2024-03-05"] * n,
        "station": ["Union"] * n,
        "line": ["1"] * n,
        "location_type": ["station"] * n,
        "code": ["MUPAA"] * n,
        "min_delay_clean": [6.0] * n,
        "is_routine_entry": [False] * n,
        "is_overnight": [False] * n,
        "is_line3_after_closure": [False] * n,
    }
    df = pd.DataFrame(base | overrides)
    df["incident_at"] = pd.to_datetime(df["incident_at"])
    df["date"] = pd.to_datetime(df["date"])
    return df


def with_range(df):
    """Add rows on the first and last dates so the date range covers the test rows."""
    edges = rows(
        incident_at=["2024-03-01 12:00", "2024-03-10 12:00"],
        date=["2024-03-01", "2024-03-10"],
        min_delay_clean=[0.0, 0.0],
    )
    return pd.concat([df, edges], ignore_index=True)


def test_after_midnight_belongs_to_the_previous_service_day():
    at = pd.Series(pd.to_datetime(["2024-03-05 00:30", "2024-03-05 05:00", "2024-03-05 23:59"]))
    assert list(service_date(at).dt.day) == [4, 5, 5]
    assert list(time_band(at)) == ["evening", "am_peak", "evening"]


def test_overnight_hours_have_no_band():
    at = pd.Series(pd.to_datetime(["2024-03-05 02:00", "2024-03-05 04:59"]))
    assert time_band(at).isna().all()


def test_bands_cover_every_service_hour_once():
    hours = [h for band in TIME_BANDS.values() for h in band]
    assert sorted(hours) == list(range(5, 26))


def test_excluded_rows_get_the_first_reason():
    df = with_range(
        rows(
            station=["Union", "Kennedy", "Union", "Union", "Bayview", "Finch West"],
            line=["1", "3", "1", "1", "4", "1"],
            location_type=["line", "station", "station", "station", "station", "station"],
            is_overnight=[True, False, False, False, False, False],
            min_delay_clean=[6.0, 6.0, None, 6.0, 6.0, 6.0],
            date=["2024-03-05"] * 6,
        )
    )
    used, excluded = select_incidents(df, REFERENCE)
    assert list(excluded["exclusion_reason"]) == [
        "overnight", "line_not_modeled", "minutes_unknown", "not_in_reference",
        "outside_date_range",  # the edge row on the last date
    ]
    assert len(used) + len(excluded) == len(df)


def test_station_before_opening_is_excluded():
    used, _ = select_incidents(with_range(rows(station=["Finch West"])), REFERENCE)
    assert "Finch West" in set(used["station"])  # opened in 2017, so 2024 is fine

    early = rows(station=["Finch West", "Union"], incident_at=["2017-12-16 09:00"] * 2,
                 date=["2017-12-16"] * 2)
    early = pd.concat([early, rows(incident_at=["2017-12-20 09:00"], date=["2017-12-20"])])
    _, excluded = select_incidents(early, REFERENCE)
    assert list(excluded["exclusion_reason"]) == ["before_station_opened", "outside_date_range"]


def test_last_calendar_date_is_left_out():
    df = with_range(rows())
    first, last = date_range(df)
    assert (first, last) == (pd.Timestamp("2024-03-01"), pd.Timestamp("2024-03-09"))
    _, excluded = select_incidents(df, REFERENCE)
    assert list(excluded["exclusion_reason"]) == ["outside_date_range"]  # the 03-10 edge row


def test_cells_start_at_station_opening():
    cells = build_cells(REFERENCE, "2017-12-16", "2017-12-17")
    per_station = cells.groupby("station").size()
    assert per_station["Finch West"] == len(TIME_BANDS)  # only 12-17
    assert per_station["Union"] == 2 * len(TIME_BANDS)
    assert "Kennedy" not in per_station  # Line 3 is not modeled
    assert len(cells[cells["station"] == "Bloor-Yonge"]) == 2 * 2 * len(TIME_BANDS)


def test_label_counts_only_delays_over_the_threshold():
    df = with_range(
        rows(
            incident_at=["2024-03-05 08:10", "2024-03-05 09:50", "2024-03-05 08:30",
                         "2024-03-05 12:00"],
            min_delay_clean=[6.0, 3.0, 5.0, 4.0],
        )
    )
    used, _ = select_incidents(df, REFERENCE)
    cells = label_cells(build_cells(REFERENCE, *date_range(df)), used)
    union = cells[(cells["station"] == "Union") & (cells["service_date"] == "2024-03-05")]
    union = union.set_index("time_band")
    assert union.loc["am_peak", "n_incidents"] == 3
    assert union.loc["am_peak", "n_delays"] == 2  # 5 min counts, 3 min does not
    assert bool(union.loc["am_peak", "delayed"])
    assert not union.loc["midday", "delayed"]
    assert union.loc["midday", "n_incidents"] == 1


def test_interchange_lines_are_separate_cells():
    df = with_range(rows(station=["Bloor-Yonge"], line=["2"]))
    used, _ = select_incidents(df, REFERENCE)
    cells = label_cells(build_cells(REFERENCE, *date_range(df)), used)
    hit = cells[cells["delayed"]]
    assert list(zip(hit["station"], hit["line"])) == [("Bloor-Yonge", "2")]


def test_every_incident_lands_in_a_cell():
    df = with_range(rows())
    used, _ = select_incidents(df, REFERENCE)
    cells = build_cells(REFERENCE, "2024-03-06", "2024-03-09")  # misses 03-05
    with pytest.raises(RuntimeError):
        label_cells(cells, used)
