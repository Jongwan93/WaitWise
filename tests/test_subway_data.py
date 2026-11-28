# tests/test_subway_data.py

"""Tests for step 1 of the subway pipeline (src/data/subway.py)."""

import pandas as pd
import pytest

from src.data.subway import (
    LOADED_COLUMNS,
    list_subway_delay_files,
    load_report,
    load_subway_raw,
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
