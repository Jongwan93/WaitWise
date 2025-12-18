# tests/test_preprocess.py

import sys
from pathlib import Path

# Add parent directory to path to import src modules
sys.path.insert(0, str(Path(__file__).parent.parent))

import pandas as pd
import pytest

from src.preprocess import clean_data, load_and_merge_data


def test_load_and_merge_data():
    """Test loading and merging delay data files."""
    print("=" * 60)
    print("Testing: load_and_merge_data()")
    print("=" * 60)

    df = load_and_merge_data("./data")

    assert not df.empty, "Should load some data"
    assert "Date" in df.columns, "Should have Date column"
    assert "Min Delay" in df.columns, "Should have Min Delay column"
    assert "Line" in df.columns, "Should have Line column"
    assert "Station" in df.columns, "Should have Station column"

    print(f"✓ Successfully loaded {len(df)} records")
    print(f"  Columns: {list(df.columns)}")


def test_clean_data_basic():
    """Test basic data cleaning functionality."""
    print("\n" + "=" * 60)
    print("Testing: clean_data() - Basic")
    print("=" * 60)

    # Create sample data with delays
    sample_data = pd.DataFrame(
        {
            "Date": pd.date_range("2018-01-01", periods=10, freq="D"),
            "Time": ["08:30"] * 10,
            "Line": ["YU", "BD", "YU", "SRT", "YU", "BD", "YU", "YU", "BD", "YU"],
            "Station": [f"STATION_{i}" for i in range(10)],
            "Bound": ["N", "S", "N", "Unknown", "S", "N", "S", "N", "S", "N"],
            "Min Delay": [0, 5, 0, 10, 0, 3, 0, 8, 0, 15],
            "Code": ["MUNCA"] * 10,
        }
    )

    cleaned = clean_data(sample_data)

    assert not cleaned.empty, "Cleaned data should not be empty"
    assert "Date" in cleaned.columns, "Should have Date column"
    assert "delay_flag" not in cleaned.columns, "clean_data should not add delay_flag"
    assert len(cleaned) <= len(sample_data), "Cleaned data should not have more rows"
    assert all(cleaned["Min Delay"] >= 0), "All delays should be non-negative"

    print(f"✓ Successfully cleaned data: {len(sample_data)} -> {len(cleaned)} rows")


def test_clean_data_removes_duplicates():
    """Test that clean_data removes duplicates."""
    print("\n" + "=" * 60)
    print("Testing: clean_data() - Removes Duplicates")
    print("=" * 60)

    # Create duplicate rows
    duplicate_data = pd.DataFrame(
        {
            "Date": pd.to_datetime(["2018-01-01", "2018-01-01", "2018-01-02"]),
            "Time": ["08:30", "08:30", "09:00"],
            "Line": ["YU", "YU", "BD"],
            "Station": ["STATION_A", "STATION_A", "STATION_B"],
            "Bound": ["N", "N", "S"],
            "Min Delay": [5, 5, 10],
            "Code": ["MUNCA", "MUNCA", "MUNCA"],
        }
    )

    cleaned = clean_data(duplicate_data)

    assert len(cleaned) < len(duplicate_data), "Should remove duplicates"
    print(f"✓ Removed duplicates: {len(duplicate_data)} -> {len(cleaned)} rows")


def test_clean_data_handles_missing_dates():
    """Test that clean_data handles missing dates."""
    print("\n" + "=" * 60)
    print("Testing: clean_data() - Handles Missing Dates")
    print("=" * 60)

    data_with_missing_dates = pd.DataFrame(
        {
            "Date": ["2018-01-01", None, "invalid", "2018-01-04"],
            "Time": ["08:30"] * 4,
            "Line": ["YU"] * 4,
            "Station": [f"STATION_{i}" for i in range(4)],
            "Bound": ["N"] * 4,
            "Min Delay": [5, 10, 15, 20],
            "Code": ["MUNCA"] * 4,
        }
    )

    cleaned = clean_data(data_with_missing_dates)

    assert len(cleaned) < len(data_with_missing_dates), "Should remove invalid dates"
    assert all(pd.notna(cleaned["Date"])), "All dates should be valid"
    print(
        f"✓ Removed invalid dates: {len(data_with_missing_dates)} -> {len(cleaned)} rows"
    )


def test_clean_data_removes_negative_delays():
    """Test that clean_data removes negative delays."""
    print("\n" + "=" * 60)
    print("Testing: clean_data() - Removes Negative Delays")
    print("=" * 60)

    data_with_negative = pd.DataFrame(
        {
            "Date": pd.date_range("2018-01-01", periods=5, freq="D"),
            "Time": ["08:30"] * 5,
            "Line": ["YU"] * 5,
            "Station": [f"STATION_{i}" for i in range(5)],
            "Bound": ["N"] * 5,
            "Min Delay": [5, -10, 15, -5, 20],  # Negative values
            "Code": ["MUNCA"] * 5,
        }
    )

    cleaned = clean_data(data_with_negative)

    assert all(cleaned["Min Delay"] >= 0), "All delays should be non-negative"
    assert len(cleaned) < len(data_with_negative), "Should remove negative delays"
    print(
        f"✓ Removed negative delays: {len(data_with_negative)} -> {len(cleaned)} rows"
    )


def test_clean_data_fills_missing_categorical():
    """Test that clean_data fills missing categorical values."""
    print("\n" + "=" * 60)
    print("Testing: clean_data() - Fills Missing Categorical")
    print("=" * 60)

    data_with_missing = pd.DataFrame(
        {
            "Date": pd.date_range("2018-01-01", periods=5, freq="D"),
            "Time": ["08:30"] * 5,
            "Line": ["YU", None, "BD", "YU", None],
            "Station": [f"STATION_{i}" for i in range(5)],
            "Bound": [None, "N", None, "S", "N"],
            "Min Delay": [5, 10, 15, 20, 25],
            "Code": ["MUNCA"] * 5,
        }
    )

    cleaned = clean_data(data_with_missing)

    assert cleaned["Line"].notna().all(), "Line should have no missing values"
    assert cleaned["Bound"].notna().all(), "Bound should have no missing values"
    assert all(
        cleaned["Bound"].isin(["Unknown"] + list(data_with_missing["Bound"].dropna()))
    ), "Missing Bound should be filled with 'Unknown'"
    print("✓ Filled missing categorical values")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
