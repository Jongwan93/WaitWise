# tests/test_stations.py

"""Tests for station matching (src/data/stations.py)."""

import pandas as pd
import pytest

from src.data.stations import (
    StationMatcher,
    clean_key,
    lines_to_value,
    load_aliases,
    load_station_reference,
    parse_lines,
)


@pytest.fixture(scope="module")
def matcher():
    # Uses the real reference files in data/reference/ (kept in git)
    return StationMatcher(load_station_reference(), load_aliases())


def match(matcher, raw, line_raw=None):
    result = matcher.classify(raw, line_raw)
    return result["location_type"], result["station"], result["station_line"]


# -- reference files ---------------------------------------------------------


def test_reference_has_every_line():
    reference = load_station_reference()
    counts = reference["line"].value_counts().to_dict()
    assert counts == {"1": 38, "2": 31, "3": 6, "4": 5}
    assert reference["station"].nunique() == 75


def test_every_alias_points_to_a_real_station():
    # StationMatcher raises if an alias names an unknown station
    StationMatcher(load_station_reference(), load_aliases())


# -- text helpers ------------------------------------------------------------


def test_clean_key():
    assert clean_key("Queen's Park") == "QUEENS PARK"
    assert clean_key("Bloor-Yonge") == "BLOOR YONGE"
    assert clean_key("ST.GEORGE") == "ST GEORGE"


@pytest.mark.parametrize(
    "line_raw, expected",
    [
        ("YU", {"1"}),
        ("BD", {"2"}),
        ("SRT", {"3"}),
        ("SHP", {"4"}),
        ("YU/BD", {"1", "2"}),
        ("YU / BD", {"1", "2"}),
        ("B/D", {"2"}),
        ("YONGE-UNIVERSITY AND B", {"1", "2"}),
        ("95 YORK MILLS", set()),  # a bus route, not a subway line
        ("999", set()),
        (None, set()),
    ],
)
def test_parse_lines(line_raw, expected):
    assert parse_lines(line_raw) == expected


def test_lines_to_value():
    assert lines_to_value({"1"}) == "1"
    assert lines_to_value({"1", "2"}) == "MULTI"
    assert pd.isna(lines_to_value(set()))


# -- single stations ---------------------------------------------------------


@pytest.mark.parametrize(
    "raw, line_raw, station, line",
    [
        ("FINCH STATION", "YU", "Finch", "1"),
        ("FINCH STATION PLATFORM", "YU", "Finch", "1"),
        ("WARDEN STATION (APPROA", "BD", "Warden", "2"),
        ("OSGOODE POCKET", "YU", "Osgoode", "1"),
        ("PIONEER VILLAGE STATIO", "YU", "Pioneer Village", "1"),  # cut at 22 chars
        ("DOWNSVIEWSTATION", "YU", "Sheppard West", "1"),  # glued + old name
    ],
)
def test_station_with_noise(matcher, raw, line_raw, station, line):
    assert match(matcher, raw, line_raw) == ("station", station, line)


@pytest.mark.parametrize(
    "raw, station",
    [
        ("DUNDAS STATION", "TMU"),
        ("EGLINTON WEST STATION", "Cedarvale"),
        ("DOWNSVIEW STATION", "Sheppard West"),
        ("VAUGHAN MC STATION", "Vaughan Metropolitan Centre"),
        ("NORTH YORK CTR STATION", "North York Centre"),
        ("SCARB CTR STATION", "Scarborough Centre"),
    ],
)
def test_old_names_and_shorthand(matcher, raw, station):
    assert match(matcher, raw)[1] == station


def test_dundas_west_is_not_tmu(matcher):
    assert match(matcher, "DUNDAS WEST STATION")[1] == "Dundas West"


@pytest.mark.parametrize(
    "raw, line_raw, station, line",
    [
        # Interchange stations: the line comes from markers or the Line column
        ("KENNEDY BD STATION", "BD", "Kennedy", "2"),
        ("KENNEDY SRT STATION", "SRT", "Kennedy", "3"),
        ("ST GEORGE YUS STATION", "YU", "St George", "1"),
        ("ST GEORGE BD STATION", "BD", "St George", "2"),
        # Each line has its own name for Bloor-Yonge and Sheppard-Yonge
        ("BLOOR STATION", "YU", "Bloor-Yonge", "1"),
        ("YONGE BD STATION", "BD", "Bloor-Yonge", "2"),
        ("SHEPPARD STATION", "YU", "Sheppard-Yonge", "1"),
        ("YONGE SHP STATION", "SHP", "Sheppard-Yonge", "4"),
        # "YONGE" alone: the Line column decides which interchange it is
        ("YONGE STATION", "SHP", "Sheppard-Yonge", "4"),
        ("YONGE STATION", "BD", "Bloor-Yonge", "2"),
    ],
)
def test_interchange_stations(matcher, raw, line_raw, station, line):
    assert match(matcher, raw, line_raw) == ("station", station, line)


def test_interchange_without_line_info_has_no_line(matcher):
    location_type, station, line = match(matcher, "KENNEDY STATION")
    assert station == "Kennedy"
    assert pd.isna(line)


@pytest.mark.parametrize(
    "raw, station",
    [
        ("KENENDY STATION", "Kennedy"),
        ("YORKDLAE STATION", "Yorkdale"),
        ("GLENCARIN STATION", "Glencairn"),
        ("OSSINGTION STAITON", "Ossington"),
    ],
)
def test_typos_use_fuzzy_match(matcher, raw, station):
    result = matcher.classify(raw)
    assert result["station"] == station
    assert result["match_method"] == "fuzzy"


# -- segments ----------------------------------------------------------------


def test_segment(matcher):
    result = matcher.classify("UNION STATION TO KING", "YU")
    assert result["location_type"] == "segment"
    assert (result["station"], result["station_to"]) == ("Union", "King")


def test_truncated_segment_end_uses_line(matcher):
    # "LAWRENC" could be Lawrence, Lawrence East or Lawrence West;
    # on Line 3 it can only be Lawrence East
    result = matcher.classify("KENNEDY SRT TO LAWRENC", "SRT")
    assert result["station_to"] == "Lawrence East"


def test_segment_with_cut_off_end(matcher):
    result = matcher.classify("EGLINTON STATION TO ST", "YU")
    assert result["location_type"] == "segment"
    assert result["station"] == "Eglinton"
    assert pd.isna(result["station_to"])


def test_two_names_for_one_station_is_not_a_segment(matcher):
    assert match(matcher, "YONGE AND BLOOR", "YU") == ("station", "Bloor-Yonge", "1")


# -- non-station locations ---------------------------------------------------


@pytest.mark.parametrize(
    "raw",
    ["GREENWOOD YARD", "WILSON HOSTLER", "DAVISVILLE BUILD-UP", "GUNN BUILDING", "MCBRIEN BUILDING"],
)
def test_facilities(matcher, raw):
    assert match(matcher, raw)[0] == "facility"


@pytest.mark.parametrize(
    "raw, line",
    [
        ("YONGE UNIVERSITY LINE", "1"),
        ("BLOOR DANFORTH SUBWAY", "2"),
        ("SCARBOROUGH RT", "3"),
        ("YUS/BD/SHEPPARD SUBWAY", "MULTI"),
        ("YUS", "1"),
    ],
)
def test_line_wide(matcher, raw, line):
    location_type, station, station_line = match(matcher, raw)
    assert location_type == "line"
    assert pd.isna(station)
    assert station_line == line


def test_unknown(matcher):
    assert match(matcher, "VARIOUS LOCATIONS")[0] == "unknown"
    assert match(matcher, None)[0] == "unknown"
