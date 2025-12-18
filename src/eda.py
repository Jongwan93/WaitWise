# src/eda.py

"""
Exploratory Data Analysis functions for TTC delay data.
"""

import os

import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

# Set style for better-looking plots
sns.set_style("whitegrid")
plt.rcParams["figure.figsize"] = (12, 6)


def load_data_for_eda(delay_data_path="data/clean_data/final_ttc_data.csv", years=None):
    """Load data for EDA analysis."""
    if years is None:
        years = ["2018", "2019", "2020", "2021", "2022"]

    df = pd.read_csv(delay_data_path)
    df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
    df = df.dropna(subset=["Date"])

    # Filter by years
    df = df[df["Date"].dt.year.isin([int(y) for y in years])]

    return df


def analyze_temporal_patterns(df, output_dir="evaluation/eda"):
    """
    Analyze temporal patterns in delays.

    Args:
        df: DataFrame with delay data
        output_dir: Directory to save plots
    """
    os.makedirs(output_dir, exist_ok=True)

    # Extract time features
    df = df.copy()
    df["hour"] = pd.to_datetime(df["Time"], format="%H:%M", errors="coerce").dt.hour
    df["day_of_week"] = df["Date"].dt.dayofweek
    df["month"] = df["Date"].dt.month
    df["year"] = df["Date"].dt.year

    # Create delay flag
    df["has_delay"] = (df["Min Delay"] > 0).astype(int)

    print("=" * 60)
    print("TEMPORAL PATTERN ANALYSIS")
    print("=" * 60)

    # 1. Delays by hour of day
    print("\n1. Analyzing delays by hour of day...")
    hourly_delays = df.groupby("hour")["has_delay"].agg(["sum", "count", "mean"])
    hourly_delays.columns = ["delays", "total", "delay_rate"]
    hourly_delays = hourly_delays.sort_index()

    fig, axes = plt.subplots(2, 1, figsize=(14, 10))

    # Delay count by hour
    axes[0].bar(hourly_delays.index, hourly_delays["delays"], color="steelblue")
    axes[0].set_xlabel("Hour of Day")
    axes[0].set_ylabel("Number of Delays")
    axes[0].set_title("Total Delays by Hour of Day")
    axes[0].set_xticks(range(0, 24))
    axes[0].grid(True, alpha=0.3, axis="y")

    # Delay rate by hour
    axes[1].plot(
        hourly_delays.index,
        hourly_delays["delay_rate"] * 100,
        marker="o",
        linewidth=2,
        markersize=8,
    )
    axes[1].set_xlabel("Hour of Day")
    axes[1].set_ylabel("Delay Rate (%)")
    axes[1].set_title("Delay Rate by Hour of Day")
    axes[1].set_xticks(range(0, 24))
    axes[1].grid(True, alpha=0.3)
    axes[1].axhline(
        y=hourly_delays["delay_rate"].mean() * 100,
        color="r",
        linestyle="--",
        label="Average",
    )

    plt.tight_layout()
    plt.savefig(
        os.path.join(output_dir, "delays_by_hour.png"), dpi=300, bbox_inches="tight"
    )
    plt.close()
    print(f"  Saved: {os.path.join(output_dir, 'delays_by_hour.png')}")

    # 2. Delays by day of week
    print("\n2. Analyzing delays by day of week...")
    day_names = [
        "Monday",
        "Tuesday",
        "Wednesday",
        "Thursday",
        "Friday",
        "Saturday",
        "Sunday",
    ]
    daily_delays = df.groupby("day_of_week")["has_delay"].agg(["sum", "count", "mean"])
    daily_delays.columns = ["delays", "total", "delay_rate"]
    daily_delays.index = day_names

    fig, axes = plt.subplots(1, 2, figsize=(14, 5))

    axes[0].bar(range(7), daily_delays["delays"], color="coral")
    axes[0].set_xticks(range(7))
    axes[0].set_xticklabels(day_names, rotation=45, ha="right")
    axes[0].set_ylabel("Number of Delays")
    axes[0].set_title("Total Delays by Day of Week")
    axes[0].grid(True, alpha=0.3, axis="y")

    axes[1].bar(range(7), daily_delays["delay_rate"] * 100, color="coral")
    axes[1].set_xticks(range(7))
    axes[1].set_xticklabels(day_names, rotation=45, ha="right")
    axes[1].set_ylabel("Delay Rate (%)")
    axes[1].set_title("Delay Rate by Day of Week")
    axes[1].grid(True, alpha=0.3, axis="y")

    plt.tight_layout()
    plt.savefig(
        os.path.join(output_dir, "delays_by_day_of_week.png"),
        dpi=300,
        bbox_inches="tight",
    )
    plt.close()
    print(f"  Saved: {os.path.join(output_dir, 'delays_by_day_of_week.png')}")

    # 3. Delays by month
    print("\n3. Analyzing delays by month...")
    month_names = [
        "Jan",
        "Feb",
        "Mar",
        "Apr",
        "May",
        "Jun",
        "Jul",
        "Aug",
        "Sep",
        "Oct",
        "Nov",
        "Dec",
    ]
    monthly_delays = df.groupby("month")["has_delay"].agg(["sum", "count", "mean"])
    monthly_delays.columns = ["delays", "total", "delay_rate"]
    monthly_delays.index = month_names

    fig, axes = plt.subplots(1, 2, figsize=(14, 5))

    axes[0].bar(range(12), monthly_delays["delays"], color="forestgreen")
    axes[0].set_xticks(range(12))
    axes[0].set_xticklabels(month_names, rotation=45, ha="right")
    axes[0].set_ylabel("Number of Delays")
    axes[0].set_title("Total Delays by Month")
    axes[0].grid(True, alpha=0.3, axis="y")

    axes[1].bar(range(12), monthly_delays["delay_rate"] * 100, color="forestgreen")
    axes[1].set_xticks(range(12))
    axes[1].set_xticklabels(month_names, rotation=45, ha="right")
    axes[1].set_ylabel("Delay Rate (%)")
    axes[1].set_title("Delay Rate by Month")
    axes[1].grid(True, alpha=0.3, axis="y")

    plt.tight_layout()
    plt.savefig(
        os.path.join(output_dir, "delays_by_month.png"), dpi=300, bbox_inches="tight"
    )
    plt.close()
    print(f"  Saved: {os.path.join(output_dir, 'delays_by_month.png')}")

    # Summary statistics
    print("\n" + "-" * 60)
    print("SUMMARY STATISTICS")
    print("-" * 60)
    print(f"\nOverall delay rate: {df['has_delay'].mean() * 100:.2f}%")
    print("\nPeak delay hours (top 3):")
    top_hours = hourly_delays.nlargest(3, "delay_rate")
    for hour, row in top_hours.iterrows():
        print(
            f"  Hour {hour:02d}:00 - {row['delay_rate'] * 100:.2f}% delay rate ({row['delays']:.0f} delays)"
        )

    print("\nPeak delay days (top 3):")
    top_days = daily_delays.nlargest(3, "delay_rate")
    for day, row in top_days.iterrows():
        print(
            f"  {day}: {row['delay_rate'] * 100:.2f}% delay rate ({row['delays']:.0f} delays)"
        )


def analyze_station_bottlenecks(df, output_dir="evaluation/eda", top_n=20):
    """
    Analyze station-specific bottlenecks.

    Args:
        df: DataFrame with delay data
        output_dir: Directory to save plots
        top_n: Number of top stations to show
    """
    os.makedirs(output_dir, exist_ok=True)

    print("\n" + "=" * 60)
    print("STATION-SPECIFIC BOTTLENECK ANALYSIS")
    print("=" * 60)

    # Create delay flag
    df = df.copy()
    df["has_delay"] = (df["Min Delay"] > 0).astype(int)

    # Analyze by station
    station_stats = (
        df.groupby("Station")
        .agg(
            {
                "has_delay": ["sum", "count", "mean"],
                "Min Delay": ["mean", "sum"],
            }
        )
        .round(2)
    )

    station_stats.columns = [
        "delays",
        "total_records",
        "delay_rate",
        "avg_delay_min",
        "total_delay_min",
    ]
    station_stats = station_stats.sort_values("delays", ascending=False)

    print(f"\nAnalyzing {len(station_stats)} stations...")
    print(f"\nTop {top_n} stations by total delays:")

    # Top stations by delay count
    top_stations = station_stats.head(top_n)

    fig, axes = plt.subplots(2, 1, figsize=(14, 12))

    # Delay count
    axes[0].barh(
        range(len(top_stations)), top_stations["delays"].values, color="firebrick"
    )
    axes[0].set_yticks(range(len(top_stations)))
    axes[0].set_yticklabels(top_stations.index.values, fontsize=9)
    axes[0].set_xlabel("Number of Delays")
    axes[0].set_title(f"Top {top_n} Stations by Total Number of Delays")
    axes[0].invert_yaxis()
    axes[0].grid(True, alpha=0.3, axis="x")

    # Delay rate
    top_by_rate = station_stats[station_stats["total_records"] >= 100].nlargest(
        top_n, "delay_rate"
    )
    axes[1].barh(
        range(len(top_by_rate)),
        top_by_rate["delay_rate"].values * 100,
        color="darkorange",
    )
    axes[1].set_yticks(range(len(top_by_rate)))
    axes[1].set_yticklabels(top_by_rate.index.values, fontsize=9)
    axes[1].set_xlabel("Delay Rate (%)")
    axes[1].set_title(f"Top {top_n} Stations by Delay Rate (minimum 100 records)")
    axes[1].invert_yaxis()
    axes[1].grid(True, alpha=0.3, axis="x")

    plt.tight_layout()
    plt.savefig(
        os.path.join(output_dir, "station_bottlenecks.png"),
        dpi=300,
        bbox_inches="tight",
    )
    plt.close()
    print(f"  Saved: {os.path.join(output_dir, 'station_bottlenecks.png')}")

    # Print summary
    print("\n" + "-" * 60)
    print("TOP STATIONS BY DELAY COUNT")
    print("-" * 60)
    for i, (station, row) in enumerate(top_stations.head(10).iterrows(), 1):
        print(
            f"{i:2d}. {station[:50]:50s} - {row['delays']:.0f} delays ({row['delay_rate'] * 100:.1f}% rate)"
        )

    # Save to CSV
    station_stats.to_csv(os.path.join(output_dir, "station_statistics.csv"))
    print(
        f"\n  Saved detailed statistics: {os.path.join(output_dir, 'station_statistics.csv')}"
    )


def analyze_line_patterns(df, output_dir="evaluation/eda"):
    """
    Analyze delays by subway line.

    Args:
        df: DataFrame with delay data
        output_dir: Directory to save plots
    """
    os.makedirs(output_dir, exist_ok=True)

    print("\n" + "=" * 60)
    print("LINE-SPECIFIC ANALYSIS")
    print("=" * 60)

    df = df.copy()
    df["has_delay"] = (df["Min Delay"] > 0).astype(int)

    line_stats = (
        df.groupby("Line")
        .agg(
            {
                "has_delay": ["sum", "count", "mean"],
                "Min Delay": ["mean", "sum"],
            }
        )
        .round(2)
    )

    line_stats.columns = [
        "delays",
        "total_records",
        "delay_rate",
        "avg_delay_min",
        "total_delay_min",
    ]
    line_stats = line_stats.sort_values("delays", ascending=False)

    fig, axes = plt.subplots(1, 2, figsize=(14, 5))

    # Delay count by line
    axes[0].bar(
        range(len(line_stats)), line_stats["delays"].values, color="mediumpurple"
    )
    axes[0].set_xticks(range(len(line_stats)))
    axes[0].set_xticklabels(line_stats.index, rotation=45, ha="right")
    axes[0].set_ylabel("Number of Delays")
    axes[0].set_title("Total Delays by Subway Line")
    axes[0].grid(True, alpha=0.3, axis="y")

    # Delay rate by line
    axes[1].bar(
        range(len(line_stats)),
        line_stats["delay_rate"].values * 100,
        color="mediumpurple",
    )
    axes[1].set_xticks(range(len(line_stats)))
    axes[1].set_xticklabels(line_stats.index, rotation=45, ha="right")
    axes[1].set_ylabel("Delay Rate (%)")
    axes[1].set_title("Delay Rate by Subway Line")
    axes[1].grid(True, alpha=0.3, axis="y")

    plt.tight_layout()
    plt.savefig(
        os.path.join(output_dir, "line_analysis.png"), dpi=300, bbox_inches="tight"
    )
    plt.close()
    print(f"  Saved: {os.path.join(output_dir, 'line_analysis.png')}")

    print("\n" + "-" * 60)
    print("LINE STATISTICS")
    print("-" * 60)
    for line, row in line_stats.iterrows():
        print(
            f"{line:10s} - {row['delays']:.0f} delays ({row['delay_rate'] * 100:.1f}% rate, avg {row['avg_delay_min']:.1f} min)"
        )


def analyze_delay_causes(df, output_dir="evaluation/eda", top_n=15):
    """
    Analyze delay codes/causes.

    Args:
        df: DataFrame with delay data
        output_dir: Directory to save plots
        top_n: Number of top causes to show
    """
    os.makedirs(output_dir, exist_ok=True)

    print("\n" + "=" * 60)
    print("DELAY CAUSE ANALYSIS")
    print("=" * 60)

    # Filter to only delayed cases
    delayed_df = df[df["Min Delay"] > 0].copy()

    if "Code" not in delayed_df.columns:
        print("  No Code column found, skipping delay cause analysis")
        return

    code_stats = (
        delayed_df.groupby("Code")
        .agg(
            {
                "Min Delay": ["count", "mean", "sum"],
            }
        )
        .round(2)
    )

    code_stats.columns = ["count", "avg_delay_min", "total_delay_min"]
    code_stats = code_stats.sort_values("count", ascending=False)

    top_codes = code_stats.head(top_n)

    fig, axes = plt.subplots(2, 1, figsize=(14, 10))

    # Delay count by code
    axes[0].barh(range(len(top_codes)), top_codes["count"].values, color="teal")
    axes[0].set_yticks(range(len(top_codes)))
    axes[0].set_yticklabels(top_codes.index.values, fontsize=9)
    axes[0].set_xlabel("Number of Delays")
    axes[0].set_title(f"Top {top_n} Delay Codes by Frequency")
    axes[0].invert_yaxis()
    axes[0].grid(True, alpha=0.3, axis="x")

    # Average delay duration by code
    top_by_avg_delay = code_stats.nlargest(top_n, "avg_delay_min")
    axes[1].barh(
        range(len(top_by_avg_delay)),
        top_by_avg_delay["avg_delay_min"].values,
        color="steelblue",
    )
    axes[1].set_yticks(range(len(top_by_avg_delay)))
    axes[1].set_yticklabels(top_by_avg_delay.index.values, fontsize=9)
    axes[1].set_xlabel("Average Delay Duration (minutes)")
    axes[1].set_title(f"Top {top_n} Delay Codes by Average Duration")
    axes[1].invert_yaxis()
    axes[1].grid(True, alpha=0.3, axis="x")

    plt.tight_layout()
    plt.savefig(
        os.path.join(output_dir, "delay_causes.png"), dpi=300, bbox_inches="tight"
    )
    plt.close()
    print(f"  Saved: {os.path.join(output_dir, 'delay_causes.png')}")

    print("\n" + "-" * 60)
    print("TOP DELAY CODES")
    print("-" * 60)
    for i, (code, row) in enumerate(code_stats.head(10).iterrows(), 1):
        print(
            f"{i:2d}. {code:10s} - {row['count']:.0f} occurrences, avg {row['avg_delay_min']:.1f} min"
        )


def run_eda(
    delay_data_path="data/clean_data/final_ttc_data.csv",
    output_dir="evaluation/eda",
    years=None,
):
    """
    Run comprehensive EDA analysis.

    Args:
        delay_data_path: Path to cleaned delay data
        output_dir: Directory to save EDA results
        years: Years to analyze
    """
    if years is None:
        years = ["2018", "2019", "2020", "2021", "2022"]

    print("=" * 60)
    print("EXPLORATORY DATA ANALYSIS (EDA)")
    print("=" * 60)

    # Load data
    print("\nLoading data...")
    df = load_data_for_eda(delay_data_path, years=years)
    print(f"  Loaded {len(df)} records")

    # Run analyses
    analyze_temporal_patterns(df, output_dir)
    analyze_station_bottlenecks(df, output_dir)
    analyze_line_patterns(df, output_dir)
    analyze_delay_causes(df, output_dir)

    print("\n" + "=" * 60)
    print("EDA COMPLETE")
    print("=" * 60)
    print(f"\nResults saved to: {output_dir}/")
