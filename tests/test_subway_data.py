# tests/test_subway_data.py

"""Tests for the subway pipeline steps (src/data/subway.py)."""

import pandas as pd
import pytest

from src.data.stations import StationMatcher, load_aliases, load_station_reference
from src.data.subway import (
    LOADED_COLUMNS,
    ROOT,
    clean_subway,
    fix_mojibake,
    list_subway_delay_files,
    load_code_supplements,
    load_delay_codes,
    load_official_codes,
    load_report,
    load_subway_raw,
    normalize_subway,
    rows_by_month,
    run_checks,
)

RAW_COLUMNS = [
    "Date", "Time", "Day", "Station", "Code",
    "Min Delay", "Min Gap", "Bound", "Line", "Vehicle",
]


def make_rows(date, n, station="BLOOR STATION"):
    """Build n raw rows for one date, in the TTC raw column layout."""
    return pd.DataFrame(
        {
            "Date": [pd.Timestamp(date)] * n,
            "Time": [f"08:{i:02d}" for i in range(n)],
            "Day": [pd.Timestamp(date).day_name()] * n,
            "Station": [station] * n,
            "Code": ["MUSAN"] * n,
            "Min Delay": [5] * n,
            "Min Gap": [10] * n,
            "Bound": ["N"] * n,
            "Line": ["YU"] * n,
            "Vehicle": [5000] * n,
        }
    )[RAW_COLUMNS]


@pytest.fixture
def raw_dir(tmp_path):
    """
    A fake raw folder with the same quirks as the real one:
    - a multi-sheet Excel file (one month per sheet)
    - a CSV with an extra "_id" column and text dates
    - readme / code files that must be ignored
    """
    with pd.ExcelWriter(tmp_path / "ttc-subway-delay-2018.xlsx") as writer:
        make_rows("2018-01-15", 3).to_excel(writer, sheet_name="Jan18", index=False)
        make_rows("2018-02-15", 4).to_excel(writer, sheet_name="Feb18", index=False)

    csv_rows = make_rows("2025-03-01", 2)
    csv_rows["Date"] = "2025-03-01"
    csv_rows.insert(0, "_id", [1, 2])
    csv_rows.to_csv(tmp_path / "ttc-subway-delay-data-since-2025.csv", index=False)

    pd.DataFrame({"Field Name": ["Date"]}).to_excel(
        tmp_path / "ttc-subway-delay-readme.xlsx", index=False
    )
    pd.DataFrame({"CODE": ["MUSAN"]}).to_csv(tmp_path / "code-descriptions.csv", index=False)
    return tmp_path


def test_lookup_files_are_skipped(raw_dir):
    names = [p.name for p in list_subway_delay_files(raw_dir)]
    assert names == ["ttc-subway-delay-2018.xlsx", "ttc-subway-delay-data-since-2025.csv"]


def test_all_excel_sheets_are_loaded(raw_dir):
    # Regression test: the old pipeline read only the first sheet (January)
    df = load_subway_raw(raw_dir)
    from_excel = df[df["source_file"] == "ttc-subway-delay-2018.xlsx"]
    assert len(from_excel) == 3 + 4
    assert set(from_excel["source_sheet"]) == {"Jan18", "Feb18"}


def test_total_rows_match_raw_files(raw_dir):
    df = load_subway_raw(raw_dir)
    assert len(df) == 3 + 4 + 2


def test_output_columns_and_types(raw_dir):
    df = load_subway_raw(raw_dir)
    assert list(df.columns) == LOADED_COLUMNS
    assert pd.api.types.is_datetime64_any_dtype(df["date"])
    assert pd.api.types.is_datetime64_any_dtype(df["incident_at"])
    assert pd.api.types.is_integer_dtype(df["min_delay"])


def test_csv_and_excel_dates_parse_the_same_way(raw_dir):
    df = load_subway_raw(raw_dir)
    assert df["date"].isna().sum() == 0
    csv_row = df[df["source_file"].str.endswith(".csv")].iloc[0]
    assert csv_row["date"] == pd.Timestamp("2025-03-01")
    assert csv_row["incident_at"] == pd.Timestamp("2025-03-01 08:00")


def test_values_are_not_changed(raw_dir):
    # Step 1 must keep raw text as-is (normalization happens in later steps)
    df = load_subway_raw(raw_dir)
    assert set(df["station_raw"]) == {"BLOOR STATION"}
    assert set(df["line_raw"]) == {"YU"}


def test_missing_column_raises(raw_dir):
    broken = make_rows("2019-01-01", 1).drop(columns=["Station"])
    broken.to_excel(raw_dir / "ttc-subway-delay-2019.xlsx", index=False)
    with pytest.raises(ValueError, match="Station"):
        load_subway_raw(raw_dir)


def test_report_counts_duplicates_and_day_mismatch(raw_dir):
    df = load_subway_raw(raw_dir)
    df = pd.concat([df, df.iloc[[0]]], ignore_index=True)  # add one duplicate
    df.loc[1, "day"] = "Funday"  # add one wrong weekday
    report = load_report(df)
    assert report["exact_duplicates"] == 1
    assert report["day_mismatch"] == 1


# -- step 2: normalize ---------------------------------------------------------


@pytest.fixture(scope="module")
def matcher():
    return StationMatcher(load_station_reference(), load_aliases())


def loaded_rows(rows):
    """Build a small step-1 style table from (station_raw, line_raw, bound_raw)."""
    return pd.DataFrame(rows, columns=["station_raw", "line_raw", "bound_raw"]).assign(
        min_delay=5
    )


def test_normalize_keeps_row_count_and_raw_columns(matcher):
    df = loaded_rows(
        [
            ("FINCH STATION", "YU", "S"),
            ("FINCH STATION", "YU", "N"),
            ("GREENWOOD YARD", None, None),
            ("VARIOUS LOCATIONS", "YU", None),
        ]
    )
    out, mapping = normalize_subway(df, matcher)
    assert len(out) == len(df)
    assert out["station_raw"].tolist() == df["station_raw"].tolist()
    # The mapping has one row per distinct raw pair, with how many rows use it
    finch = mapping[mapping["station_raw"] == "FINCH STATION"]
    assert finch["rows"].tolist() == [2]


def test_line_prefers_station_over_line_column(matcher):
    # Warden is only on Line 2, so Line=YU is a data entry error
    out, _ = normalize_subway(loaded_rows([("WARDEN STATION", "YU", "E")]), matcher)
    row = out.iloc[0]
    assert (row["line"], row["line_source"], row["line_conflict"]) == ("2", "station", True)


def test_line_falls_back_to_line_column(matcher):
    out, _ = normalize_subway(loaded_rows([("TORONTO TRANSIT COMMIS", "BD", None)]), matcher)
    row = out.iloc[0]
    assert (row["location_type"], row["line"], row["line_source"]) == ("line", "2", "line_raw")


def test_bound_keeps_only_compass_directions(matcher):
    df = loaded_rows([("FINCH STATION", "YU", b) for b in ["N", "S", "E", "W", "B", "5", None]])
    out, _ = normalize_subway(df, matcher)
    assert out["bound"].tolist()[:4] == ["N", "S", "E", "W"]
    assert out["bound"].iloc[4:].isna().all()


# -- step 3: clean -------------------------------------------------------------

CODES = pd.DataFrame(
    {
        "code": ["MUSAN", "ERHV", "SUL"],
        "code_description": ["UNSANITARY VEHICLE", "High Voltage", pd.NA],
        "code_status": ["official", "official", "undefined"],
    }
)


def step2_rows(n=1, **overrides):
    """Build step-2 style rows with every column clean_subway needs."""
    base = {
        "source_file": "f.xlsx",
        "source_sheet": "Jan",
        "incident_at": pd.Timestamp("2024-01-01 08:00"),  # a Monday
        "date": pd.Timestamp("2024-01-01"),
        "day": "Monday",
        "line_raw": "YU",
        "station_raw": "FINCH STATION",
        "bound_raw": "S",
        "code": "MUSAN",
        "min_delay": 5,
        "min_gap": 10,
        "vehicle": 5000,
        "location_type": "station",
        "line": "1",
    }
    base.update(overrides)
    df = pd.DataFrame([base] * n)
    for col in ["min_delay", "min_gap", "vehicle"]:
        df[col] = df[col].astype("Int64")
    return df


def test_exact_duplicates_are_removed_and_kept_aside():
    df = step2_rows(3)  # three identical rows
    clean, removed = clean_subway(df, CODES)
    assert len(clean) == 1
    assert len(removed) == 2
    assert set(removed["removal_reason"]) == {"exact_duplicate"}


def test_rows_differing_in_any_field_are_kept():
    # Same time, station, code and vehicle but a different line: separate
    # records of one system-wide event, not duplicates
    df = pd.concat([step2_rows(line_raw="BD"), step2_rows(line_raw="SHP")], ignore_index=True)
    clean, removed = clean_subway(df, CODES)
    assert len(clean) == 2
    assert removed.empty


def test_same_row_in_different_sheets_is_kept():
    df = pd.concat([step2_rows(source_sheet="Jan"), step2_rows(source_sheet="Feb")], ignore_index=True)
    clean, removed = clean_subway(df, CODES)
    assert len(clean) == 2


def test_weekday_is_recomputed_and_raw_day_kept():
    clean, _ = clean_subway(step2_rows(day="Saturday"), CODES)
    row = clean.iloc[0]
    assert (row["day"], row["weekday"], row["day_mismatch"]) == ("Saturday", "Monday", True)


def test_placeholder_999_keeps_row_but_not_the_minutes():
    clean, removed = clean_subway(step2_rows(min_delay=999, min_gap=999, code="ERHV"), CODES)
    row = clean.iloc[0]
    assert removed.empty
    assert row["min_delay"] == 999  # raw value untouched
    assert row["min_delay_placeholder"]
    assert pd.isna(row["min_delay_clean"])
    assert pd.isna(row["min_gap_clean"])


def test_real_long_delays_are_kept():
    clean, _ = clean_subway(step2_rows(min_delay=900, min_gap=906), CODES)
    assert clean.iloc[0]["min_delay_clean"] == 900
    assert not clean.iloc[0]["min_delay_placeholder"]


def test_zero_gap_with_a_delay_becomes_empty():
    df = pd.concat(
        [step2_rows(min_delay=5, min_gap=0), step2_rows(min_delay=0, min_gap=0)], ignore_index=True
    )
    clean, _ = clean_subway(df, CODES)
    assert clean["min_gap_missing"].tolist() == [True, False]
    assert pd.isna(clean["min_gap_clean"].iloc[0])
    assert clean["min_gap_clean"].iloc[1] == 0  # no delay: a 0 gap is plausible
    assert clean["min_gap"].tolist() == [0, 0]  # raw value untouched


def test_vehicle_zero_becomes_empty():
    df = pd.concat([step2_rows(vehicle=0), step2_rows(vehicle=5401)], ignore_index=True)
    clean, _ = clean_subway(df, CODES)
    assert pd.isna(clean["vehicle_clean"].iloc[0])
    assert clean["vehicle_clean"].iloc[1] == 5401
    assert clean["vehicle"].tolist() == [0, 5401]


def test_flagged_rows_are_kept():
    df = pd.concat(
        [
            step2_rows(
                incident_at=pd.Timestamp("2024-01-01 22:00"),
                location_type="line",
                code="MUO",
                min_delay=0,
            ),
            step2_rows(incident_at=pd.Timestamp("2024-01-01 03:15")),
            step2_rows(line="3", line_raw="SRT"),
            step2_rows(),
        ],
        ignore_index=True,
    )
    clean, removed = clean_subway(df, CODES)
    assert removed.empty
    assert clean["is_routine_entry"].tolist() == [True, False, False, False]
    assert clean["is_overnight"].tolist() == [False, True, False, False]
    assert clean["is_line3_after_closure"].tolist() == [False, False, True, False]


def test_code_description_status_and_category():
    codes = ["MUSAN", "SUL", "ZZNEW", None]
    df = pd.concat([step2_rows(code=c) for c in codes], ignore_index=True)
    clean, _ = clean_subway(df, CODES)
    assert clean["code_description"].tolist()[0] == "UNSANITARY VEHICLE"
    assert clean["code_description"].iloc[1:].isna().all()  # unknown meaning: left empty
    assert clean["code_status"].tolist() == ["official", "undefined", "not_listed", "missing"]
    assert clean["code_category"].tolist()[:2] == ["Miscellaneous", "Security"]


def test_fix_mojibake():
    assert fix_mojibake("SAME FAULT \u00e2\u0080\u0093 NO") == "SAME FAULT \u2013 NO"
    assert fix_mojibake("Already fine \u2013 yes") == "Already fine \u2013 yes"
    assert fix_mojibake("Caf\u00e9") == "Caf\u00e9"


def test_real_code_tables_include_line3():
    codes = load_delay_codes()
    assert codes["code"].is_unique
    assert codes.set_index("code").loc["ERHV", "code_description"] == "High Voltage"


def test_supplements_file_is_valid():
    supplements = load_code_supplements()
    undefined = supplements[supplements["code_status"] == "undefined"]
    assert undefined["code_description"].isna().all()
    defined = supplements[supplements["code_status"] != "undefined"]
    assert defined["code_description"].notna().all()


def test_supplements_do_not_repeat_official_codes():
    overlap = set(load_code_supplements()["code"]) & set(load_official_codes()["code"])
    assert not overlap, f"Now official, remove from supplements: {overlap}"


def test_other_mode_descriptions_match_their_table():
    # Each other_mode row must copy its bus or streetcar table word for word
    supplements = load_code_supplements()
    other_mode = supplements[supplements["code_status"] == "other_mode"]
    for mode, rows in other_mode.groupby("source_table"):
        table = pd.read_csv(ROOT / "data" / "raw" / "delays" / mode / "code-descriptions.csv", dtype=str)
        lookup = dict(zip(table["CODE"].str.strip(), table["DESCRIPTION"].str.strip().map(fix_mojibake)))
        for code, description in zip(rows["code"], rows["code_description"]):
            assert lookup.get(code) == description, f"{code} does not match the {mode} table"


def test_official_description_wins_over_supplement(tmp_path):
    supplements = tmp_path / "supplements.csv"
    supplements.write_text(
        "code,code_description,code_status,source_table,note\n"
        "MUSAN,My guess,inferred,,\n"
        "ZZNEW,,undefined,,\n"
    )
    codes = load_delay_codes(supplements_path=supplements).set_index("code")
    assert codes.loc["MUSAN", "code_status"] == "official"
    assert codes.loc["ZZNEW", "code_status"] == "undefined"


def test_bad_code_status_raises(tmp_path):
    supplements = tmp_path / "supplements.csv"
    supplements.write_text("code,code_description,code_status,source_table,note\nZZNEW,,guess,,\n")
    with pytest.raises(ValueError, match="guess"):
        load_code_supplements(supplements)


def test_other_mode_without_source_table_raises(tmp_path):
    supplements = tmp_path / "supplements.csv"
    supplements.write_text("code,code_description,code_status,source_table,note\nZZNEW,OTHER,other_mode,,\n")
    with pytest.raises(ValueError, match="source_table"):
        load_code_supplements(supplements)


# -- step 4: validate ----------------------------------------------------------


def clean_rows(rows):
    """Build step-3 style rows from dicts; missing fields get normal values."""
    base = {
        "incident_at": pd.Timestamp("2024-01-01 08:00"),
        "source_file": "f.xlsx",
        "location_type": "station",
        "station": "Finch",
        "line": "1",
        "code": "MUSAN",
        "min_delay": 5,
        "min_delay_clean": 5,
        "min_gap": 10,
        "min_gap_clean": 10,
        "vehicle": 5000,
    }
    df = pd.DataFrame([{**base, **row} for row in rows])
    df["date"] = df["incident_at"].dt.normalize()
    return df


def check_rows(df, reference=("Finch",)):
    return run_checks(df, list(reference)).set_index("check")["rows"]


def test_clean_data_passes_every_check():
    checks = run_checks(clean_rows([{}]), ["Finch"])
    assert set(checks["result"]) == {"ok"}


def test_missing_month_and_days_are_found():
    df = clean_rows(
        [{"incident_at": pd.Timestamp("2024-01-01 08:00")}, {"incident_at": pd.Timestamp("2024-03-01 08:00")}]
    )
    months = rows_by_month(df)
    assert months["rows"].tolist() == [1, 0, 1]  # February is listed with 0 rows
    rows = check_rows(df)
    assert rows["missing_months"] == 1
    assert rows["missing_days"] == 59  # 2024-01-02 to 2024-02-29


def test_date_in_two_files_is_found():
    df = clean_rows([{"source_file": "a.xlsx"}, {"source_file": "b.csv"}])
    assert check_rows(df)["dates_in_two_files"] == 1


def test_station_never_seen_is_found():
    assert check_rows(clean_rows([{}]), reference=("Finch", "Union"))["stations_without_rows"] == 1


def test_line3_only_flagged_after_closure():
    df = clean_rows(
        [
            {"line": "3", "incident_at": pd.Timestamp("2023-07-24 19:00")},  # derailment day
            {"line": "3", "incident_at": pd.Timestamp("2023-07-25 08:00")},
        ]
    )
    assert check_rows(df)["line3_after_closure"] == 1


def test_overnight_rows():
    df = clean_rows([{"incident_at": pd.Timestamp(f"2024-01-01 {h:02d}:30")} for h in [1, 2, 4, 5]])
    assert check_rows(df)["overnight_rows"] == 2


def test_routine_nightly_entry_needs_every_condition():
    routine = {
        "incident_at": pd.Timestamp("2024-01-01 22:00"),
        "location_type": "line",
        "code": "MUO",
        "min_delay": 0,
    }
    df = clean_rows(
        [
            routine,
            {**routine, "code": "MUINF"},
            {**routine, "incident_at": pd.Timestamp("2024-01-01 22:01")},
            {**routine, "location_type": "station"},
            {**routine, "min_delay": 3},
        ]
    )
    assert check_rows(df)["routine_nightly_entries"] == 2


def test_minutes_checks():
    df = clean_rows(
        [
            {"min_delay_clean": 5, "min_gap": 0, "min_gap_clean": pd.NA},  # delay without gap
            {"min_delay_clean": 8, "min_gap": 4, "min_gap_clean": 4},  # gap smaller than delay
            {"min_delay_clean": 0, "min_gap": 0, "min_gap_clean": 0},  # fine
        ]
    )
    rows = check_rows(df)
    assert (rows["delay_without_gap"], rows["gap_smaller_than_delay"]) == (1, 1)


def test_vehicle_checks():
    df = clean_rows([{"vehicle": 0}, {"vehicle": 72537}, {"vehicle": 5401}])
    rows = check_rows(df)
    assert (rows["vehicle_unknown"], rows["vehicle_too_long"]) == (1, 1)
