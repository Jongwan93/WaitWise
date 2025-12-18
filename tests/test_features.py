# tests/test_features.py

import sys
from pathlib import Path

# Add parent directory to path to import src modules
sys.path.insert(0, str(Path(__file__).parent.parent))

import pandas as pd

from src.features import (
    clean_climate_data,
    create_target_variables,
    create_time_features,
    load_and_prepare_features,
    load_climate_data,
)


def test_load_climate_data():
    """Test loading climate data files."""
    print("=" * 60)
    print("Testing: load_climate_data()")
    print("=" * 60)

    climate_df = load_climate_data("./data", years=["2018", "2020", "2022"])

    if not climate_df.empty:
        print(f"✓ Successfully loaded climate data: {len(climate_df)} rows")
        print(f"  Columns: {list(climate_df.columns)[:5]}...")
        print(
            f"  Date range: {climate_df['Date/Time'].min()} to {climate_df['Date/Time'].max()}"
        )
        assert len(climate_df) > 0, "Should have loaded some data"
        assert "Date/Time" in climate_df.columns, "Should have Date/Time column"
    else:
        print("✗ Failed to load climate data")
        assert False, "Failed to load climate data"


def test_clean_climate_data():
    """Test cleaning climate data."""
    print("\n" + "=" * 60)
    print("Testing: clean_climate_data()")
    print("=" * 60)

    # Load climate data first (standalone test)
    climate_df = load_climate_data("./data", years=["2018", "2020", "2022"])

    if climate_df.empty:
        print("✗ Cannot test - no climate data available")
        assert False, "Cannot test - no climate data available"

    cleaned_df = clean_climate_data(climate_df)

    if not cleaned_df.empty:
        print(f"✓ Successfully cleaned climate data: {len(cleaned_df)} rows")
        print(f"  Columns: {list(cleaned_df.columns)}")
        print("  Missing values per column:")
        for col in cleaned_df.columns:
            missing = cleaned_df[col].isna().sum()
            print(f"    {col}: {missing} ({missing / len(cleaned_df) * 100:.1f}%)")
        assert len(cleaned_df) > 0, "Cleaned dataframe should not be empty"
        assert "Date" in cleaned_df.columns, "Should have Date column after cleaning"
    else:
        print("✗ Cleaning resulted in empty dataframe")
        assert False, "Cleaning resulted in empty dataframe"


def test_create_time_features():
    """Test creating time features from sample data."""
    print("\n" + "=" * 60)
    print("Testing: create_time_features()")
    print("=" * 60)

    # Create sample data
    sample_data = pd.DataFrame(
        {
            "Date": pd.date_range("2018-01-01", periods=10, freq="D"),
            "Time": [
                "08:30",
                "12:00",
                "18:45",
                "22:00",
                "06:15",
                "14:30",
                "09:00",
                "17:30",
                "11:15",
                "20:00",
            ],
            "Min Delay": [0, 5, 0, 10, 0, 3, 0, 8, 0, 15],
        }
    )

    features_df = create_time_features(sample_data)

    expected_features = [
        "year",
        "month",
        "day",
        "day_of_week",
        "hour",
        "season",
        "is_weekend",
        "time_of_day",
    ]

    missing_features = [
        feat for feat in expected_features if feat not in features_df.columns
    ]

    if not missing_features:
        print("✓ Successfully created time features")
        print(f"  Created features: {expected_features}")
        print("\n  Sample data:")
        print(
            features_df[["Date", "hour", "day_of_week", "season", "is_weekend"]].head()
        )
        assert len(missing_features) == 0, f"Missing features: {missing_features}"
    else:
        print(f"✗ Missing features: {missing_features}")
        assert False, f"Missing features: {missing_features}"


def test_create_target_variables():
    """Test creating target variables."""
    print("\n" + "=" * 60)
    print("Testing: create_target_variables()")
    print("=" * 60)

    # Create sample data
    sample_data = pd.DataFrame(
        {
            "Min Delay": [0, 5, 0, 10, 0, 3, 0, 8, 0, 15],
        }
    )

    targets_df = create_target_variables(sample_data)

    if "delay_flag" in targets_df.columns:
        delay_count = targets_df["delay_flag"].sum()
        no_delay_count = (targets_df["delay_flag"] == 0).sum()
        print("✓ Successfully created target variables")
        print(f"  Delay cases: {delay_count}")
        print(f"  No delay cases: {no_delay_count}")
        print("\n  Sample:")
        print(targets_df[["Min Delay", "delay_flag"]].head())
        assert "delay_flag" in targets_df.columns, "Should have delay_flag column"
        assert delay_count > 0, "Should have some delay cases"
        assert no_delay_count > 0, "Should have some no-delay cases"
    else:
        print("✗ Failed to create delay_flag column")
        assert False, "Failed to create delay_flag column"


def test_load_and_prepare_features():
    """Test the complete feature engineering pipeline."""
    print("\n" + "=" * 60)
    print("Testing: load_and_prepare_features() - FULL PIPELINE")
    print("=" * 60)

    try:
        features_df = load_and_prepare_features(
            delay_data_path="data/clean_data/final_ttc_data.csv",
            climate_data_path="./data",
            years=["2018", "2020", "2022"],  # Test with subset first
        )

        if not features_df.empty:
            print("\n✓ SUCCESS! Feature engineering complete")
            print(f"  Total rows: {len(features_df)}")
            print(f"  Total columns: {len(features_df.columns)}")
            print("\n  Column names:")
            for i, col in enumerate(features_df.columns, 1):
                print(f"    {i:2d}. {col}")

            print("\n  Data summary:")
            print(
                f"    Date range: {features_df['Date'].min()} to {features_df['Date'].max()}"
            )
            print(
                f"    Delay cases: {features_df['delay_flag'].sum()} ({features_df['delay_flag'].mean() * 100:.1f}%)"
            )
            print(f"    No delay cases: {(features_df['delay_flag'] == 0).sum()}")

            # Check for climate features
            climate_features = [
                "Max Temp (°C)",
                "Total Rain (mm)",
                "Total Snow (cm)",
                "Mean Temp (°C)",
            ]
            found_climate = [
                feat for feat in climate_features if feat in features_df.columns
            ]
            if found_climate:
                print(f"\n  ✓ Climate features found: {found_climate}")
            else:
                print("\n  ⚠ Warning: No climate features found")

            # Check for time features
            time_features = ["hour", "day_of_week", "month", "season", "is_weekend"]
            found_time = [feat for feat in time_features if feat in features_df.columns]
            if found_time:
                print(f"  ✓ Time features found: {found_time}")

            print("\n  Sample data (first 3 rows):")
            print(features_df.head(3))

        else:
            print("✗ FAILED: Result is empty dataframe")
            assert False, "Result is empty dataframe"

    except Exception as e:
        print(f"✗ ERROR: {e}")
        import traceback

        traceback.print_exc()
        assert False, f"Exception occurred: {e}"


def main():
    """Run all tests (for direct script execution, not pytest)."""
    print("\n" + "=" * 60)
    print("FEATURE ENGINEERING MODULE TESTS")
    print("=" * 60)

    # Test 1: Load climate data
    try:
        test_load_climate_data()
    except AssertionError as e:
        print(f"Test failed: {e}")

    # Test 2: Clean climate data
    try:
        test_clean_climate_data()
    except AssertionError as e:
        print(f"Test failed: {e}")

    # Test 3: Create time features
    try:
        test_create_time_features()
    except AssertionError as e:
        print(f"Test failed: {e}")

    # Test 4: Create target variables
    try:
        test_create_target_variables()
    except AssertionError as e:
        print(f"Test failed: {e}")

    # Test 5: Full pipeline
    try:
        test_load_and_prepare_features()
    except AssertionError as e:
        print(f"Test failed: {e}")

    print("\n" + "=" * 60)
    print("TESTING COMPLETE")
    print("=" * 60)


if __name__ == "__main__":
    main()
