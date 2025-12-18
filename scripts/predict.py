# scripts/predict.py

"""
Script to make predictions using trained models.
Example usage: python scripts/predict.py --date 2022-03-15 --time 08:30 --line YU --station "BLOOR STATION"
"""

import argparse
import sys
from pathlib import Path

# Add parent directory to path to import src modules
sys.path.insert(0, str(Path(__file__).parent.parent))

import pandas as pd

from src.predict import clean_climate_data, load_climate_data, predict_delay


def main():
    parser = argparse.ArgumentParser(description="Predict TTC subway delays")
    parser.add_argument("--date", type=str, required=True, help="Date (YYYY-MM-DD)")
    parser.add_argument("--time", type=str, required=True, help="Time (HH:MM)")
    parser.add_argument(
        "--line", type=str, required=True, help="Subway line (e.g., YU, BD, SRT)"
    )
    parser.add_argument("--station", type=str, required=True, help="Station name")
    parser.add_argument("--bound", type=str, default="Unknown", help="Direction/Bound")
    parser.add_argument("--code", type=str, default="Unknown", help="Delay code")
    parser.add_argument(
        "--climate-data-path",
        type=str,
        default="./data",
        help="Path to climate data directory",
    )
    parser.add_argument(
        "--use-climate",
        action="store_true",
        help="Load and use climate data for prediction",
    )

    args = parser.parse_args()

    # Get climate data if requested
    climate_data = None
    if args.use_climate:
        print("Loading climate data...")
        year = pd.to_datetime(args.date).year
        raw_climate_df = load_climate_data(args.climate_data_path, years=[str(year)])
        if not raw_climate_df.empty:
            climate_data = clean_climate_data(raw_climate_df)
            print(f"  Loaded climate data for {year}")

    # Make prediction
    print("\nMaking prediction for:")
    print(f"  Date: {args.date}")
    print(f"  Time: {args.time}")
    print(f"  Line: {args.line}")
    print(f"  Station: {args.station}")
    if args.bound != "Unknown":
        print(f"  Bound: {args.bound}")
    if args.code != "Unknown":
        print(f"  Code: {args.code}")

    try:
        prediction = predict_delay(
            date=args.date,
            time=args.time,
            line=args.line,
            station=args.station,
            bound=args.bound,
            code=args.code,
            climate_data=climate_data,
        )

        print("\n" + "=" * 60)
        print("PREDICTION RESULT")
        print("=" * 60)
        print(f"Will there be a delay? {'YES' if prediction['will_delay'] else 'NO'}")
        print(f"Delay probability: {prediction['delay_probability']:.2%}")
        if prediction["will_delay"]:
            print(
                f"Predicted delay duration: {prediction['delay_duration']:.1f} minutes"
            )
        else:
            print("Predicted delay duration: 0 minutes (no delay expected)")

    except Exception as e:
        print(f"\n✗ Error making prediction: {e}")
        import traceback

        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
