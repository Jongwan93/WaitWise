# src/features.py

import glob
import os
from pathlib import Path

import numpy as np
import pandas as pd


def load_climate_data(data_path, years=None):
    """
    Load and merge climate data files for specified years.

    Args:
        data_path: Path to data directory containing climate files
        years: List of years to load (default: [2018, 2019, 2020, 2021, 2022])

    Returns:
        DataFrame with climate data
    """
    if years is None:
        years = ["2018", "2019", "2020", "2021", "2022"]

    # Convert relative path to absolute path based on script location
    if not os.path.isabs(data_path):
        script_dir = Path(__file__).parent.parent
        data_path = os.path.join(script_dir, data_path)

    climate_files = []
    for year in years:
        pattern = os.path.join(
            data_path, "raw_data", f"en_climate_daily_ON_*_{year}_P1D.csv"
        )
        files = glob.glob(pattern)
        climate_files.extend(files)

    if not climate_files:
        print(f"No climate files found for years {years}")
        return pd.DataFrame()

    print(f"Loading {len(climate_files)} climate data files...")

    df_list = []
    for filename in sorted(climate_files):
        try:
            df = pd.read_csv(filename)
            df_list.append(df)
            print(f"  Loaded: {os.path.basename(filename)}")
        except Exception as e:
            print(f"  Error reading {filename}: {e}")

    if not df_list:
        return pd.DataFrame()

    # Merge all climate files
    climate_df = pd.concat(df_list, axis=0, ignore_index=True)

    return climate_df


def clean_climate_data(climate_df):
    """
    Clean climate data: handle missing values, convert to appropriate types.

    Args:
        climate_df: Raw climate DataFrame

    Returns:
        Cleaned climate DataFrame
    """
    if climate_df.empty:
        return climate_df

    df = climate_df.copy()

    # Convert Date/Time to datetime
    df["Date/Time"] = pd.to_datetime(df["Date/Time"], errors="coerce")
    df = df.rename(columns={"Date/Time": "Date"})
    df = df.dropna(subset=["Date"])

    # Columns to clean (numeric columns that may have "M" for missing)
    numeric_cols = [
        "Max Temp (°C)",
        "Min Temp (°C)",
        "Mean Temp (°C)",
        "Total Rain (mm)",
        "Total Snow (cm)",
        "Total Precip (mm)",
        "Snow on Grnd (cm)",
        "Spd of Max Gust (km/h)",
    ]

    # Replace "M" and empty strings with NaN, then convert to numeric
    for col in numeric_cols:
        if col in df.columns:
            df[col] = df[col].replace(["M", ""], pd.NA)
            df[col] = pd.to_numeric(df[col], errors="coerce")

    # Select relevant columns for modeling
    relevant_cols = [
        "Date",
        "Max Temp (°C)",
        "Min Temp (°C)",
        "Mean Temp (°C)",
        "Total Rain (mm)",
        "Total Snow (cm)",
        "Total Precip (mm)",
        "Snow on Grnd (cm)",
        "Spd of Max Gust (km/h)",
    ]

    # Keep only columns that exist
    available_cols = [col for col in relevant_cols if col in df.columns]
    df = df[available_cols].copy()

    # Fill missing values with forward fill and backward fill (weather is relatively stable day-to-day)
    df = df.sort_values("Date")
    df = df.ffill().bfill()

    # Only drop rows where Date is missing (other columns can have NaN and will be handled later)
    df = df.dropna(subset=["Date"])

    # Fill any remaining NaN values with 0 or median for numeric columns
    for col in df.columns:
        if col != "Date" and df[col].dtype in ["float64", "int64"]:
            df[col] = df[col].fillna(df[col].median() if df[col].notna().any() else 0)

    return df


def create_time_features(df):
    """
    Create time-based features from Date and Time columns.

    Args:
        df: DataFrame with Date and Time columns

    Returns:
        DataFrame with added time features
    """
    df = df.copy()

    # Extract features from Date
    df["year"] = df["Date"].dt.year
    df["month"] = df["Date"].dt.month
    df["day"] = df["Date"].dt.day
    df["day_of_week"] = df["Date"].dt.dayofweek  # 0=Monday, 6=Sunday
    df["day_of_year"] = df["Date"].dt.dayofyear
    df["week"] = df["Date"].dt.isocalendar()["week"]  # ISO week number
    df["quarter"] = df["Date"].dt.quarter

    # Create season (1=Spring, 2=Summer, 3=Fall, 4=Winter)
    df["season"] = df["month"].map(
        {
            12: 4,
            1: 4,
            2: 4,  # Winter
            3: 1,
            4: 1,
            5: 1,  # Spring
            6: 2,
            7: 2,
            8: 2,  # Summer
            9: 3,
            10: 3,
            11: 3,
        }
    )  # Fall

    # Is weekend
    df["is_weekend"] = (df["day_of_week"] >= 5).astype(int)

    # Extract hour and minute from Time if it exists
    if "Time" in df.columns:
        time_parsed = pd.to_datetime(df["Time"], format="%H:%M", errors="coerce")
        df["hour"] = time_parsed.dt.hour
        df["minute"] = time_parsed.dt.minute
        df["hour"] = df["hour"].fillna(0)  # Fill missing with 0
        df["minute"] = df["minute"].fillna(0)  # Fill missing with 0

        # Calculate time in minutes from midnight for easier comparison
        df["time_minutes"] = df["hour"] * 60 + df["minute"]

        # Create time of day categories
        df["time_of_day"] = pd.cut(
            df["hour"],
            bins=[-1, 6, 12, 18, 24],
            labels=["Night", "Morning", "Afternoon", "Evening"],
        )

        # Create rush hour feature
        # Morning rush: 6:30 AM - 9:00 AM (inclusive, 390-540 minutes)
        # Evening rush: 3:00 PM - 7:00 PM (inclusive, 900-1140 minutes)
        # Only on weekdays (day_of_week < 5, where 0=Monday, 4=Friday)
        morning_rush_start = 6 * 60 + 30  # 6:30 AM = 390 minutes
        morning_rush_end = 9 * 60  # 9:00 AM = 540 minutes (inclusive)
        evening_rush_start = 15 * 60  # 3:00 PM = 900 minutes
        evening_rush_end = 19 * 60  # 7:00 PM = 1140 minutes (inclusive)

        is_weekday = df["day_of_week"] < 5
        # Use <= for end times to include the boundary (9:00 AM and 7:00 PM)
        in_morning_rush = (df["time_minutes"] >= morning_rush_start) & (
            df["time_minutes"] <= morning_rush_end
        )
        in_evening_rush = (df["time_minutes"] >= evening_rush_start) & (
            df["time_minutes"] <= evening_rush_end
        )

        df["is_rush_hour"] = (is_weekday & (in_morning_rush | in_evening_rush)).astype(
            int
        )

        # Cyclical encoding for time features (helps model understand circular nature)
        # Hour: 0-23 (24-hour cycle)
        df["hour_sin"] = np.sin(2 * np.pi * df["hour"] / 24)
        df["hour_cos"] = np.cos(2 * np.pi * df["hour"] / 24)

        # Day of week: 0-6 (7-day cycle)
        df["day_of_week_sin"] = np.sin(2 * np.pi * df["day_of_week"] / 7)
        df["day_of_week_cos"] = np.cos(2 * np.pi * df["day_of_week"] / 7)

        # Month: 1-12 (12-month cycle)
        df["month_sin"] = np.sin(2 * np.pi * df["month"] / 12)
        df["month_cos"] = np.cos(2 * np.pi * df["month"] / 12)
    else:
        df["hour"] = 0
        df["minute"] = 0
        df["time_minutes"] = 0
        df["time_of_day"] = "Unknown"
        df["is_rush_hour"] = 0
        # Cyclical features default to 0 when no time data
        df["hour_sin"] = 0
        df["hour_cos"] = 0
        df["day_of_week_sin"] = 0
        df["day_of_week_cos"] = 0
        df["month_sin"] = 0
        df["month_cos"] = 0

    return df


def create_target_variables(df):
    """
    Create target variables for classification and regression models.

    Args:
        df: DataFrame with Min Delay column

    Returns:
        DataFrame with added target variables
    """
    df = df.copy()

    # Classification target: is there a delay? (1 = delay, 0 = no delay)
    df["delay_flag"] = (df["Min Delay"] > 0).astype(int)

    # Regression target: Min Delay (will be used only for delayed cases)
    # Already exists as "Min Delay"

    return df


def load_and_prepare_features(delay_data_path, climate_data_path, years=None):
    """
    Main function to load delay and climate data, merge them, and create features.

    Args:
        delay_data_path: Path to cleaned delay data CSV file
        climate_data_path: Path to data directory containing climate files
        years: List of years to use (default: [2018, 2019, 2020, 2021, 2022])

    Returns:
        DataFrame with all features ready for modeling
    """
    if years is None:
        years = ["2018", "2019", "2020", "2021", "2022"]

    # Load cleaned delay data
    print("Loading cleaned delay data...")
    if not os.path.isabs(delay_data_path):
        script_dir = Path(__file__).parent.parent
        delay_data_path = os.path.join(script_dir, delay_data_path)

    delay_df = pd.read_csv(delay_data_path)
    delay_df["Date"] = pd.to_datetime(delay_df["Date"], errors="coerce")
    delay_df = delay_df.dropna(subset=["Date"])
    print(f"  Loaded {len(delay_df)} delay records")

    # Load and clean climate data
    print("\nLoading and cleaning climate data...")
    climate_df = load_climate_data(climate_data_path, years=years)
    if climate_df.empty:
        print("Warning: No climate data loaded. Continuing without weather features.")
        climate_merged = delay_df
    else:
        climate_df = clean_climate_data(climate_df)
        print(f"  Loaded {len(climate_df)} climate records")

        # Merge climate data with delay data on Date
        print("\nMerging delay and climate data...")
        climate_merged = delay_df.merge(climate_df, on="Date", how="left")
        print(f"  Merged dataset has {len(climate_merged)} records")

    # Create time features
    print("\nCreating time-based features...")
    features_df = create_time_features(climate_merged)

    # Create target variables
    print("Creating target variables...")
    features_df = create_target_variables(features_df)

    print(
        f"\nFeature engineering complete! Final dataset: {len(features_df)} rows, {len(features_df.columns)} columns"
    )

    return features_df
