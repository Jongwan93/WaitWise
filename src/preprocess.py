# src/preprocess.py

import glob
import os
from pathlib import Path

import pandas as pd


def load_and_merge_data(data_path):
    # Convert relative path to absolute path based on script location
    if not os.path.isabs(data_path):
        # Get the directory where this script is located
        script_dir = Path(__file__).parent.parent
        data_path = os.path.join(script_dir, data_path)

    abs_path = os.path.abspath(data_path)
    print(f"Searching in: {abs_path} (including subdirectories)")

    # Search recursively for both CSV and Excel files in subdirectories
    csv_files = glob.glob(os.path.join(data_path, "**", "*.csv"), recursive=True)
    xlsx_files = glob.glob(os.path.join(data_path, "**", "*.xlsx"), recursive=True)
    all_files = csv_files + xlsx_files

    if not all_files:
        print(f"No CSV or Excel files found in {abs_path}!")
        return pd.DataFrame()

    target_years = ["2018", "2019", "2020", "2021", "2022"]

    filtered_files = [
        f
        for f in all_files
        if any(year in os.path.basename(f) for year in target_years)
    ]

    print(f"Found {len(filtered_files)} files for years {target_years}")

    df_list = []

    for filename in filtered_files:
        try:
            # Read CSV or Excel files appropriately
            if filename.endswith(".csv"):
                df = pd.read_csv(filename, encoding="latin1")
            else:  # .xlsx
                df = pd.read_excel(filename)
            df_list.append(df)
            print(f"Successfully loaded: {os.path.basename(filename)}")
        except Exception as e:
            print(f"Error reading {filename}: {e}")

    if not df_list:
        print("No files found for the specified years!")
        return pd.DataFrame()

    merged_df = pd.concat(df_list, axis=0, ignore_index=True)

    return merged_df


def clean_data(df):
    # Check if required columns exist
    required_cols = ["Date", "Bound", "Line", "Station", "Min Delay"]
    missing_cols = [col for col in required_cols if col not in df.columns]
    if missing_cols:
        raise ValueError(f"Missing required columns: {missing_cols}")

    df = df.drop_duplicates()

    df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
    df = df.dropna(subset=["Date"])

    df["Bound"] = df["Bound"].fillna("Unknown")
    df["Line"] = df["Line"].fillna("Unknown")

    df["Station"] = df["Station"].str.strip()
    df["Line"] = df["Line"].str.strip()

    # Validate Min Delay is numeric and remove invalid values
    df["Min Delay"] = pd.to_numeric(df["Min Delay"], errors="coerce")
    df = df.dropna(subset=["Min Delay"])

    # Remove negative delays (delays should be >= 0)
    df = df[df["Min Delay"] >= 0]

    df = df.reset_index(drop=True)

    return df
