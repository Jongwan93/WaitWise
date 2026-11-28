# src/data/subway.py

"""
Subway delay data pipeline.

Step 1 (this file so far): load every raw subway delay file into one table.

Values are NOT changed in this step. Station names, line codes and bounds are
kept exactly as the TTC wrote them; later steps normalize them. Keeping this
step "load only" makes it easy to prove that no rows were lost on the way in.
"""

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW_SUBWAY_DIR = ROOT / "data" / "raw" / "delays" / "subway"

# Raw column name -> standard column name.
# Columns that we will normalize later get a "_raw" suffix so it is always
# clear whether a value is the original or the cleaned one.
COLUMN_MAP = {
    "Date": "date",
    "Time": "time",
    "Day": "day",
    "Station": "station_raw",
    "Code": "code",
    "Min Delay": "min_delay",
    "Min Gap": "min_gap",
    "Bound": "bound_raw",
    "Line": "line_raw",
    "Vehicle": "vehicle",
}

# Final column order of the loaded table
LOADED_COLUMNS = [
    "incident_at",
    "date",
    "time",
    "day",
    "line_raw",
    "station_raw",
    "bound_raw",
    "code",
    "min_delay",
    "min_gap",
    "vehicle",
    "source_file",
    "source_sheet",
]


def list_subway_delay_files(raw_dir=RAW_SUBWAY_DIR):
    """
    Return the subway delay log files in raw_dir.

    The folder also holds a readme and two delay code lookup files; those are
    not incident logs, so they are skipped.
    """
    files = []
    for path in sorted(Path(raw_dir).iterdir()):
        name = path.name.lower()
        if path.suffix not in {".xlsx", ".csv"}:
            continue
        if "readme" in name or "code" in name:
            continue
        files.append(path)
    return files


def read_delay_file(path):
    """
    Read one raw file and return it as a single DataFrame.

    - Excel files: ALL sheets are read (sheet_name=None). Several years store
      one month per sheet; reading only the first sheet silently drops
      11 months of data.
    - Every value is read as text (dtype=str). Types are converted explicitly
      in parse_types(), so a value that cannot be parsed shows up as missing
      instead of being guessed by pandas.
    """
    path = Path(path)
    if path.suffix == ".csv":
        sheets = {"csv": pd.read_csv(path, dtype=str, keep_default_na=False)}
    else:
        sheets = pd.read_excel(path, sheet_name=None, dtype=str, keep_default_na=False)

    frames = []
    for sheet_name, df in sheets.items():
        df = df.copy()
        df["source_file"] = path.name
        df["source_sheet"] = sheet_name
        frames.append(df)
    return pd.concat(frames, ignore_index=True)


def standardize_columns(df):
    """Rename raw columns to standard names and drop columns we do not use."""
    missing = [c for c in COLUMN_MAP if c not in df.columns]
    if missing:
        source = df["source_file"].iloc[0] if len(df) else "?"
        raise ValueError(f"{source}: missing columns {missing}")

    df = df.rename(columns=COLUMN_MAP)
    # "_id" only exists in the since-2025 CSV (a row number added by the portal)
    keep = list(COLUMN_MAP.values()) + ["source_file", "source_sheet"]
    return df[keep]


def parse_types(df):
    """
    Convert text columns to proper types.

    Values that fail to parse become missing (NaT / NaN) rather than raising,
    so they can be counted in the load report.
    """
    df = df.copy()

    # Text columns: strip surrounding spaces; empty strings become missing
    for col in ["time", "day", "station_raw", "code", "bound_raw", "line_raw"]:
        df[col] = df[col].str.strip().replace("", pd.NA)

    # Excel dates come in as "2020-01-01 00:00:00", CSV dates as "2025-01-01";
    # the first 10 characters are the date in both cases.
    df["date"] = pd.to_datetime(df["date"].str[:10], format="%Y-%m-%d", errors="coerce")

    # Time is "HH:MM"; combine with the date into a single timestamp
    time_parsed = pd.to_datetime(df["time"], format="%H:%M", errors="coerce")
    df["incident_at"] = df["date"] + (
        pd.to_timedelta(time_parsed.dt.hour, unit="h")
        + pd.to_timedelta(time_parsed.dt.minute, unit="m")
    )

    for col in ["min_delay", "min_gap", "vehicle"]:
        df[col] = pd.to_numeric(df[col], errors="coerce").astype("Int64")

    return df[LOADED_COLUMNS]


def load_subway_raw(raw_dir=RAW_SUBWAY_DIR):
    """Load all subway delay files into one typed DataFrame (step 1)."""
    files = list_subway_delay_files(raw_dir)
    if not files:
        raise FileNotFoundError(
            f"No subway delay files in {raw_dir}. Run: python scripts/download_data.py"
        )

    frames = [standardize_columns(read_delay_file(path)) for path in files]
    df = pd.concat(frames, ignore_index=True)
    df = parse_types(df)
    return df.sort_values(["incident_at", "source_file"], ignore_index=True)


def load_report(df):
    """
    Summarize the loaded table so it can be checked by eye.

    Returns a dict of small DataFrames / numbers; nothing is modified.
    """
    weekday_from_date = df["date"].dt.day_name()
    has_both = df["date"].notna() & df["day"].notna()

    duplicate_cols = [c for c in LOADED_COLUMNS if c not in ("source_file", "source_sheet")]

    return {
        "rows_per_file": df.groupby("source_file").agg(
            rows=("date", "size"),
            first_date=("date", "min"),
            last_date=("date", "max"),
        ),
        "rows_per_year": df.groupby(df["date"].dt.year).size().rename("rows"),
        "missing_values": df.isna().sum().rename("missing"),
        "day_mismatch": int((has_both & (weekday_from_date != df["day"])).sum()),
        "exact_duplicates": int(df.duplicated(subset=duplicate_cols).sum()),
        "date_overlap_between_files": _date_overlap(df),
    }


def _date_overlap(df):
    """Dates that appear in more than one source file (possible double counting)."""
    files_per_date = df.dropna(subset=["date"]).groupby("date")["source_file"].nunique()
    return files_per_date[files_per_date > 1]
