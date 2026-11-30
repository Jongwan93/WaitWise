# src/data/subway.py

"""
Subway delay data pipeline.

Step 1: load every raw subway delay file into one table.
    Values are NOT changed. Station names, line codes and bounds are kept
    exactly as the TTC wrote them. Keeping this step "load only" makes it
    easy to prove that no rows were lost on the way in.

Step 2: normalize line, station and bound.
    Adds new columns next to the raw ones; raw columns are never overwritten.
    Station matching itself lives in src/data/stations.py.

Step 3: clean.
    Removes exact duplicates (kept aside with a reason) and adds cleaned
    columns: weekday from the date, minutes without placeholders, and the
    delay code description with where it came from.

Step 4: validate.
    Read-only checks on the clean table. Nothing is changed or removed;
    each check reports how many rows need a look and why.
"""

from pathlib import Path

import pandas as pd

from src.data.stations import lines_to_value, parse_lines

ROOT = Path(__file__).resolve().parents[2]
RAW_SUBWAY_DIR = ROOT / "data" / "raw" / "delays" / "subway"
CODE_SUPPLEMENTS_PATH = ROOT / "data" / "reference" / "subway_code_supplements.csv"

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


# ---------------------------------------------------------------------------
# Step 2: normalize line, station, bound
# ---------------------------------------------------------------------------

VALID_BOUNDS = {"N", "S", "E", "W"}

NORMALIZED_COLUMNS = [
    "location_type",
    "station",
    "station_to",
    "line",
    "line_source",
    "line_conflict",
    "match_method",
    "bound",
]


def build_station_mapping(df, matcher):
    """
    Classify every distinct (station_raw, line_raw) pair once.

    There are ~2,300 distinct station texts but 270k rows, so matching the
    distinct pairs and joining back is much faster than matching every row.
    The returned table is also saved on its own so the mapping can be
    reviewed: one row per raw text, with how many incidents use it.
    """
    pairs = (
        df.groupby(["station_raw", "line_raw"], dropna=False)
        .size()
        .rename("rows")
        .reset_index()
    )
    results = pd.DataFrame(
        [matcher.classify(row.station_raw, row.line_raw) for row in pairs.itertuples()]
    )
    mapping = pd.concat([pairs, results], axis=1)

    # Line written in the Line column, e.g. "YU/BD" -> "MULTI", "95 YORK MILLS" -> NA
    mapping["line_from_raw"] = mapping["line_raw"].map(lambda v: lines_to_value(parse_lines(v)))

    # Final line: the station text is the most specific source, then the Line column
    from_station = mapping["station_line"].notna()
    from_raw = ~from_station & mapping["line_from_raw"].notna()
    mapping["line"] = mapping["station_line"].where(from_station, mapping["line_from_raw"])
    mapping["line_source"] = pd.NA
    mapping.loc[from_station, "line_source"] = "station"
    mapping.loc[from_raw, "line_source"] = "line_raw"

    # Conflict: the Line column names one line, but the station is not on it
    # (e.g. Line=YU with station Kipling, which is Line 2 only)
    def conflicts(row):
        raw_line = row.line_from_raw
        if pd.isna(row.station) or pd.isna(raw_line) or raw_line == "MULTI":
            return False
        return raw_line not in matcher.station_lines[row.station]

    mapping["line_conflict"] = mapping.apply(conflicts, axis=1)
    return mapping.sort_values("rows", ascending=False, ignore_index=True)


def normalize_subway(df, matcher):
    """Step 2: add normalized location, line and bound columns."""
    mapping = build_station_mapping(df, matcher)

    keep = ["station_raw", "line_raw"] + [c for c in NORMALIZED_COLUMNS if c in mapping.columns]
    out = df.merge(mapping[keep], on=["station_raw", "line_raw"], how="left", validate="many_to_one")
    if len(out) != len(df):
        raise RuntimeError("Row count changed while joining the station mapping")

    out["bound"] = out["bound_raw"].where(out["bound_raw"].isin(VALID_BOUNDS))
    return out, mapping


def normalize_report(df, mapping):
    """Summarize step 2 for review."""
    unknown = mapping[mapping["location_type"] == "unknown"]
    return {
        "rows_by_location_type": df["location_type"].value_counts(),
        "rows_by_match_method": df["match_method"].value_counts(dropna=False),
        "rows_by_line": df["line"].value_counts(dropna=False),
        "rows_by_line_source": df["line_source"].value_counts(dropna=False),
        "line_conflicts": int(df["line_conflict"].sum()),
        "rows_by_bound": df["bound"].value_counts(dropna=False),
        "stations_found": df["station"].nunique(),
        "top_unknown": unknown.groupby("station_raw")["rows"].sum().nlargest(20),
        "fuzzy_matches": mapping[mapping["match_method"] == "fuzzy"][
            ["station_raw", "station", "rows"]
        ],
    }


# ---------------------------------------------------------------------------
# Step 3: clean
# ---------------------------------------------------------------------------
#
# Rules are deliberately strict:
#   - A row is removed only when it is an exact copy of another row in the
#     same file and sheet (every original value identical). Removed rows are
#     returned separately with the reason, never silently dropped.
#   - Everything else is a new column. Original columns are never overwritten.

# Every original field. Rows equal on all of these are double entries.
DUPLICATE_KEY = [
    "source_file",
    "source_sheet",
    "incident_at",
    "day",
    "line_raw",
    "station_raw",
    "bound_raw",
    "code",
    "min_delay",
    "min_gap",
    "vehicle",
]

# 999 is the largest 3-digit value and is used as a placeholder, not a
# measured delay. The only 999-minute record (2015-02-17, Line 3, code ERHV
# "High Voltage") is followed by no Line 3 records for the rest of the day,
# i.e. service was most likely suspended. The disruption is real; its length
# is unknown.
PLACEHOLDER_MINUTES = 999

# First letter of a TTC delay code; the second letter is U (subway) or R (Line 3)
CODE_CATEGORIES = {
    "E": "Equipment",
    "M": "Miscellaneous",
    "P": "Plant",
    "S": "Security",
    "T": "Transportation",
}


def fix_mojibake(text):
    """
    Repair text that was UTF-8, wrongly read as Latin-1, then saved again.

    "SAME FAULT â\\x80\\x93 NO INTERVENTION" -> "SAME FAULT – NO INTERVENTION"
    Text that is already fine is returned unchanged.
    """
    if not isinstance(text, str):
        return text
    try:
        return text.encode("latin1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return text


# How much a code description can be trusted:
#   official    from the TTC subway or Line 3 code tables
#   other_mode  from the TTC bus or streetcar code table (code used on the
#               subway); source_table says which one
#   inferred    not in any TTC table; meaning worked out from the data
#   undefined   not in any TTC table; meaning unknown
# In clean data two more values appear:
#   not_listed  code is in neither the TTC tables nor the supplements file
#   missing     no code was entered
CODE_STATUSES = {"official", "other_mode", "inferred", "undefined"}


def load_official_codes(raw_dir=RAW_SUBWAY_DIR):
    """
    Combine the two TTC subway code tables into one: code -> description.

    - code-descriptions.csv: subway codes (current list, preferred)
    - ttc-subway-delay-codes.xlsx: older subway list plus the Line 3 (SRT)
      list, which is missing from the CSV
    """
    raw_dir = Path(raw_dir)
    csv = pd.read_csv(raw_dir / "code-descriptions.csv", dtype=str)
    csv = pd.DataFrame(
        {"code": csv["CODE"], "code_description": csv["DESCRIPTION"], "code_source": "csv"}
    )

    # The Excel sheet has two side-by-side tables starting on row 3:
    # columns C-D = subway, columns G-H = Line 3
    xlsx = pd.read_excel(raw_dir / "ttc-subway-delay-codes.xlsx", header=None, dtype=str)
    tables = []
    for code_col, desc_col, source in [(2, 3, "xlsx_subway"), (6, 7, "xlsx_line3")]:
        part = xlsx.iloc[2:, [code_col, desc_col]].dropna()
        part.columns = ["code", "code_description"]
        part["code_source"] = source
        tables.append(part)

    codes = pd.concat([csv] + tables, ignore_index=True)
    codes["code"] = codes["code"].str.strip()
    codes["code_description"] = codes["code_description"].str.strip().map(fix_mojibake)
    codes["code_status"] = "official"
    # Keep the first source for each code (CSV wins over the older Excel list)
    return codes.drop_duplicates("code", keep="first").reset_index(drop=True)


def load_code_supplements(path=CODE_SUPPLEMENTS_PATH):
    """
    Codes seen in the subway log but missing from the TTC subway tables.

    Hand-checked file kept in git. Every row says where its meaning came
    from (code_status) so it is never mixed up with an official description.
    """
    supplements = pd.read_csv(path, dtype=str, keep_default_na=False)
    supplements["code_description"] = supplements["code_description"].replace("", pd.NA)
    supplements["code_source"] = "supplements"

    bad = set(supplements["code_status"]) - CODE_STATUSES
    if bad:
        raise ValueError(f"Unknown code_status in {path}: {sorted(bad)}")
    if not supplements["code"].is_unique:
        raise ValueError(f"Duplicate codes in {path}")
    no_table = (supplements["code_status"] == "other_mode") & (supplements["source_table"] == "")
    if no_table.any():
        raise ValueError(f"other_mode codes need a source_table: {supplements.loc[no_table, 'code'].tolist()}")
    return supplements


def load_delay_codes(raw_dir=RAW_SUBWAY_DIR, supplements_path=CODE_SUPPLEMENTS_PATH):
    """
    Official codes plus supplements. If the TTC later publishes a code that is
    also in the supplements file, the official description wins.
    """
    official = load_official_codes(raw_dir)
    supplements = load_code_supplements(supplements_path)
    codes = pd.concat([official, supplements.drop(columns=["source_table", "note"])], ignore_index=True)
    return codes.drop_duplicates("code", keep="first").reset_index(drop=True)


def supplements_now_official(raw_dir=RAW_SUBWAY_DIR, supplements_path=CODE_SUPPLEMENTS_PATH):
    """Supplement codes the TTC has since defined; these rows can be removed."""
    official = load_official_codes(raw_dir)
    supplements = load_code_supplements(supplements_path)
    return sorted(set(supplements["code"]) & set(official["code"]))


# Line 3 derailed on the evening of 2023-07-24 and never reopened
LINE3_LAST_DAY = pd.Timestamp("2023-07-24")

# The subway is closed overnight (about 01:30 to 06:00, 08:00 on Sundays).
# Rows in these hours are work trains, yards or late entries, not service delays.
OVERNIGHT_HOURS = range(2, 5)

# Codes used for the line-wide entry written every night at 22:00 with 0 minutes.
# MUO until 2026-03, MUINF from 2026-04 (MUINF has no official description yet).
ROUTINE_ENTRY_CODES = {"MUO", "MUINF"}


def is_routine_entry(clean):
    """The nightly 22:00 line-wide 0-minute entry (a log entry, not an incident)."""
    at = clean["incident_at"]
    return (
        clean["code"].isin(ROUTINE_ENTRY_CODES)
        & (clean["location_type"] == "line")
        & (at.dt.hour == 22)
        & (at.dt.minute == 0)
        & (clean["min_delay"] == 0)
    ).fillna(False)


def is_overnight(clean):
    """Rows written while the subway is closed for the night."""
    return clean["incident_at"].dt.hour.isin(OVERNIGHT_HOURS).fillna(False)


def is_line3_after_closure(clean):
    """Line 3 rows after it closed (replacement buses or station areas)."""
    return ((clean["line"] == "3") & (clean["date"] > LINE3_LAST_DAY)).fillna(False)


def clean_subway(df, codes):
    """
    Step 3: remove exact duplicates and add cleaned columns.

    Returns (clean, removed). `removed` holds every dropped row plus a
    `removal_reason` column, so nothing disappears without a record.
    """
    is_copy = df.duplicated(subset=DUPLICATE_KEY, keep="first")
    removed = df[is_copy].assign(removal_reason="exact_duplicate")
    clean = df[~is_copy].copy()

    # Weekday from the date; the raw 'day' column has entry errors
    clean["weekday"] = clean["date"].dt.day_name()
    clean["day_mismatch"] = clean["day"].notna() & (clean["day"] != clean["weekday"])

    # Placeholder minutes: keep the row (the disruption happened), drop the number
    placeholder = (clean["min_delay"] == PLACEHOLDER_MINUTES) | (
        clean["min_gap"] == PLACEHOLDER_MINUTES
    )
    clean["min_delay_placeholder"] = placeholder.fillna(False).astype(bool)
    clean["min_delay_clean"] = clean["min_delay"].mask(clean["min_delay_placeholder"])

    # A delay always widens the gap between trains, so Min Gap = 0 with a
    # delay means the gap was not recorded
    clean["min_gap_missing"] = ((clean["min_delay_clean"] > 0) & (clean["min_gap"] == 0)).fillna(False)
    clean["min_gap_clean"] = clean["min_gap"].mask(
        clean["min_delay_placeholder"] | clean["min_gap_missing"]
    )

    # Vehicle 0 means the vehicle was not recorded
    clean["vehicle_clean"] = clean["vehicle"].mask(clean["vehicle"] == 0)

    # Rows kept but flagged so they can be left out of incident counts
    clean["is_routine_entry"] = is_routine_entry(clean)
    clean["is_overnight"] = is_overnight(clean)
    clean["is_line3_after_closure"] = is_line3_after_closure(clean)

    # Delay code description, how far it can be trusted, and category
    clean = clean.merge(
        codes[["code", "code_description", "code_status"]],
        on="code",
        how="left",
        validate="many_to_one",
    )
    clean["code_status"] = clean["code_status"].fillna("not_listed")
    clean.loc[clean["code"].isna(), "code_status"] = "missing"
    clean["code_category"] = clean["code"].str[0].map(CODE_CATEGORIES)

    if len(clean) + len(removed) != len(df):
        raise RuntimeError("Rows were lost during cleaning")
    return clean, removed


def clean_report(df_before, clean, removed):
    """Summarize step 3 for review."""
    no_description = clean["code_description"].isna()
    return {
        "rows_before": len(df_before),
        "rows_after": len(clean),
        "removed_by_reason": removed["removal_reason"].value_counts(),
        "day_mismatch": int(clean["day_mismatch"].sum()),
        "placeholder_rows": clean[clean["min_delay_placeholder"]][
            ["incident_at", "station_raw", "code", "code_description", "min_delay", "min_gap"]
        ],
        "code_coverage": 1 - no_description.mean(),
        "rows_by_code_status": clean["code_status"].value_counts(),
        "top_codes_without_description": clean.loc[no_description, "code"].value_counts().head(10),
        # New codes that are in no table at all: add them to the supplements file
        "codes_not_listed": clean.loc[clean["code_status"] == "not_listed", "code"].value_counts(),
        "rows_by_code_category": clean["code_category"].value_counts(dropna=False),
        "negative_minutes": int(((clean["min_delay"] < 0) | (clean["min_gap"] < 0)).sum()),
        "flags": pd.Series(
            {
                col: int(clean[col].sum())
                for col in [
                    "min_gap_missing",
                    "is_routine_entry",
                    "is_overnight",
                    "is_line3_after_closure",
                ]
            }
            | {"vehicle_unknown": int(clean["vehicle_clean"].isna().sum())}
        ),
    }


# -- step 4: validate ----------------------------------------------------------

# A month with fewer rows than this share of the surrounding 12-month median
LOW_MONTH_RATIO = 0.6


def rows_by_month(clean):
    """Rows per calendar month, with every month in the range (0 if empty)."""
    months = clean["date"].dt.to_period("M")
    full = pd.period_range(months.min(), months.max(), freq="M")
    counts = months.value_counts().reindex(full, fill_value=0).sort_index()
    out = counts.rename_axis("month").rename("rows").reset_index()
    median = out["rows"].rolling(12, center=True, min_periods=6).median()
    out["low"] = out["rows"] < median * LOW_MONTH_RATIO
    return out


def run_checks(clean, reference_stations):
    """
    Return one row per check: name, rows found, result and what it means.

    result is "ok" when nothing was found and "review" otherwise. A "review"
    is not an error by itself; the note says what is expected.
    """
    months = rows_by_month(clean)
    all_days = pd.date_range(clean["date"].min(), clean["date"].max(), freq="D")
    days_per_file = clean.groupby("date")["source_file"].nunique()
    delay, gap = clean["min_delay_clean"], clean["min_gap_clean"]

    found = [
        ("missing_months", int((months["rows"] == 0).sum()),
         "Months with no rows at all"),
        ("missing_days", len(all_days.difference(clean["date"].dropna().unique())),
         "Days with no rows at all"),
        ("low_months", int(months["low"].sum()),
         f"Months under {LOW_MONTH_RATIO:.0%} of the surrounding 12-month median"),
        ("dates_in_two_files", int((days_per_file > 1).sum()),
         "Dates that appear in more than one raw file"),
        ("stations_without_rows", len(set(reference_stations) - set(clean["station"].dropna())),
         "Reference stations that never appear"),
        ("line3_after_closure", int(is_line3_after_closure(clean).sum()),
         "Line 3 rows after it closed (flagged in step 3)"),
        ("overnight_rows", int(is_overnight(clean).sum()),
         "Rows from 02:00 to 04:59 when the subway is closed (flagged in step 3)"),
        ("routine_nightly_entries", int(is_routine_entry(clean).sum()),
         "Nightly 22:00 line-wide 0-minute entries, MUO then MUINF (flagged in step 3)"),
        ("delay_without_gap", int(((delay > 0) & (clean["min_gap"] == 0)).sum()),
         "Min Delay > 0 but Min Gap = 0 (gap set to empty in step 3)"),
        ("gap_smaller_than_delay", int(((gap > 0) & (gap < delay)).sum()),
         "Min Gap is smaller than Min Delay"),
        ("vehicle_unknown", int((clean["vehicle"] == 0).sum()),
         "Vehicle number is 0 (set to empty in step 3)"),
        ("vehicle_too_long", int((clean["vehicle"] > 9999).sum()),
         "Vehicle number has more than 4 digits"),
    ]
    checks = pd.DataFrame(found, columns=["check", "rows", "note"])
    checks.insert(2, "result", checks["rows"].map(lambda n: "ok" if n == 0 else "review"))
    return checks


def validation_tables(clean):
    """Count tables for reviewing patterns by eye."""
    stations = clean[clean["location_type"] == "station"]
    delay = clean["min_delay_clean"]
    return {
        "rows_by_month": rows_by_month(clean),
        "rows_by_station_year": pd.crosstab(stations["station"], stations["date"].dt.year),
        "rows_by_hour": clean["incident_at"].dt.hour.value_counts().sort_index(),
        "rows_by_weekday": clean["weekday"].value_counts(),
        "rows_by_line_year": pd.crosstab(
            clean["date"].dt.year, clean["line"].fillna("none"), margins=True
        ),
        "zero_delay_share_by_year": (delay == 0).groupby(clean["date"].dt.year).mean().round(3),
        "delay_percentiles": delay.quantile([0.5, 0.9, 0.99, 0.999, 1.0]),
        "longest_delays": clean.nlargest(10, "min_delay_clean")[
            ["incident_at", "station_raw", "line", "code", "code_description", "min_delay_clean"]
        ],
    }
