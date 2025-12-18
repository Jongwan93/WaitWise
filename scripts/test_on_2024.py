# scripts/test_on_2024.py

"""
Test model predictions on 2024 data (unseen data - model trained on 2018-2022).
This evaluates how well the model generalizes to future data.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import pandas as pd
import numpy as np
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    classification_report,
    confusion_matrix,
    mean_absolute_error,
    mean_squared_error,
    r2_score,
)

from src.preprocess import clean_data
from src.features import load_climate_data, clean_climate_data, create_time_features
from src.predict import predict_delay, load_models


def load_2024_data():
    """Load and clean 2024 delay data."""
    print("Loading 2024 delay data...")
    df_2024 = pd.read_excel("data/raw_data/ttc-subway-delay-data-2024.xlsx")
    print(f"  Loaded {len(df_2024)} raw records")

    # Clean the data
    df_2024 = clean_data(df_2024)
    print(f"  After cleaning: {len(df_2024)} records")

    # Filter to dates with valid data
    df_2024["Date"] = pd.to_datetime(df_2024["Date"])
    df_2024 = df_2024[df_2024["Date"].dt.year == 2024]
    print(f"  2024 records: {len(df_2024)}")

    return df_2024


def load_2024_climate_data():
    """Load 2024 climate data."""
    print("\nLoading 2024 climate data...")
    climate_df = load_climate_data("./data", years=["2024"])
    if not climate_df.empty:
        climate_df = clean_climate_data(climate_df)
        print(f"  Loaded {len(climate_df)} climate records")
    return climate_df


def test_predictions_on_2024(test_size=1000, random_seed=42):
    """
    Test model predictions on 2024 data.

    Args:
        test_size: Number of samples to test (None = all)
        random_seed: Random seed for sampling
    """
    print("=" * 70)
    print("TESTING MODEL ON 2024 DATA (UNSEEN DATA)")
    print("=" * 70)
    print(f"\nModel was trained on 2018-2022 data")
    print(f"Testing on 2024 data (completely unseen)")
    print("=" * 70)

    # Load data
    df_2024 = load_2024_data()
    climate_2024 = load_2024_climate_data()

    # Sample data if needed
    if test_size and len(df_2024) > test_size:
        print(f"\nSampling {test_size} records for testing...")
        df_2024 = df_2024.sample(n=test_size, random_state=random_seed).reset_index(drop=True)

    # Merge climate data
    if not climate_2024.empty:
        df_2024 = df_2024.merge(climate_2024, on="Date", how="left")
        print(f"\nMerged with climate data: {len(df_2024)} records")

    # Create target variables
    df_2024["delay_flag"] = (df_2024["Min Delay"] > 0).astype(int)
    actual_delayed = df_2024[df_2024["delay_flag"] == 1]

    print(f"\nActual delay statistics:")
    print(f"  Total records: {len(df_2024)}")
    print(f"  Records with delays: {len(actual_delayed)} ({len(actual_delayed)/len(df_2024)*100:.1f}%)")
    print(f"  Average delay (when delayed): {actual_delayed['Min Delay'].mean():.1f} min")

    # Make predictions
    print("\n" + "=" * 70)
    print("MAKING PREDICTIONS")
    print("=" * 70)
    print("This may take a while...")

    predictions = []
    errors = []

    for idx, row in df_2024.iterrows():
        if (idx + 1) % 100 == 0:
            print(f"  Processed {idx + 1}/{len(df_2024)} records...")

        try:
            # Get climate data for this date
            row_climate = None
            if not climate_2024.empty:
                date_climate = climate_2024[climate_2024["Date"] == row["Date"]]
                if not date_climate.empty:
                    row_climate = date_climate

            # Make prediction
            pred = predict_delay(
                date=row["Date"],
                time=row["Time"],
                line=row["Line"],
                station=row["Station"],
                bound=row.get("Bound", "Unknown"),
                code=row.get("Code", "Unknown"),
                climate_data=row_climate,
            )

            predictions.append(
                {
                    "actual_delay": row["Min Delay"],
                    "actual_has_delay": row["delay_flag"],
                    "predicted_probability": pred["delay_probability"],
                    "predicted_will_delay": pred["will_delay"],
                    "predicted_delay_duration": pred["delay_duration"],
                }
            )
        except Exception as e:
            errors.append({"index": idx, "error": str(e)})
            # Add dummy prediction for error cases
            predictions.append(
                {
                    "actual_delay": row["Min Delay"],
                    "actual_has_delay": row["delay_flag"],
                    "predicted_probability": 0.5,
                    "predicted_will_delay": False,
                    "predicted_delay_duration": 0.0,
                }
            )

    if errors:
        print(f"\n⚠️  {len(errors)} prediction errors occurred")

    pred_df = pd.DataFrame(predictions)

    # Classification evaluation
    print("\n" + "=" * 70)
    print("CLASSIFICATION RESULTS (Delay vs No Delay)")
    print("=" * 70)

    y_true_class = pred_df["actual_has_delay"].values
    y_pred_class = pred_df["predicted_will_delay"].values.astype(int)
    y_proba = pred_df["predicted_probability"].values

    accuracy = accuracy_score(y_true_class, y_pred_class)
    precision = precision_score(y_true_class, y_pred_class, zero_division=0)
    recall = recall_score(y_true_class, y_pred_class, zero_division=0)
    f1 = f1_score(y_true_class, y_pred_class, zero_division=0)

    print(f"\nAccuracy: {accuracy:.4f} ({accuracy*100:.2f}%)")
    print(f"Precision: {precision:.4f} ({precision*100:.2f}%)")
    print(f"Recall: {recall:.4f} ({recall*100:.2f}%)")
    print(f"F1-Score: {f1:.4f}")

    print("\nConfusion Matrix:")
    cm = confusion_matrix(y_true_class, y_pred_class)
    print(f"              Predicted")
    print(f"            No Delay  Delay")
    print(f"Actual No Delay  {cm[0,0]:5d}  {cm[0,1]:5d}")
    print(f"       Delay     {cm[1,0]:5d}  {cm[1,1]:5d}")

    print("\nClassification Report:")
    print(classification_report(y_true_class, y_pred_class, zero_division=0))

    # Regression evaluation (on delayed cases only)
    print("\n" + "=" * 70)
    print("REGRESSION RESULTS (Delay Duration - Delayed Cases Only)")
    print("=" * 70)

    delayed_cases = pred_df[pred_df["actual_has_delay"] == 1]
    if len(delayed_cases) > 0:
        y_true_reg = delayed_cases["actual_delay"].values
        y_pred_reg = delayed_cases["predicted_delay_duration"].values

        mae = mean_absolute_error(y_true_reg, y_pred_reg)
        rmse = np.sqrt(mean_squared_error(y_true_reg, y_pred_reg))
        r2 = r2_score(y_true_reg, y_pred_reg)

        print(f"\nMean Absolute Error: {mae:.2f} minutes")
        print(f"Root Mean Squared Error: {rmse:.2f} minutes")
        print(f"R² Score: {r2:.4f}")

        print(f"\nActual vs Predicted Statistics:")
        print(f"  Actual average delay: {y_true_reg.mean():.2f} min")
        print(f"  Predicted average delay: {y_pred_reg.mean():.2f} min")
        print(f"  Difference: {abs(y_true_reg.mean() - y_pred_reg.mean()):.2f} min")
    else:
        print("\nNo delayed cases to evaluate regression.")

    # Show some examples
    print("\n" + "=" * 70)
    print("SAMPLE PREDICTIONS")
    print("=" * 70)

    # Show correct predictions
    correct = pred_df[
        pred_df["actual_has_delay"] == pred_df["predicted_will_delay"]
    ].head(5)
    print("\n5 Correct Predictions:")
    for idx, row in correct.iterrows():
        status = "Delay" if row["actual_has_delay"] else "No Delay"
        prob = row["predicted_probability"] * 100
        print(
            f"  {status}: Prob={prob:.1f}%, Actual={row['actual_delay']:.1f}min, Predicted={row['predicted_delay_duration']:.1f}min"
        )

    # Show incorrect predictions
    incorrect = pred_df[
        pred_df["actual_has_delay"] != pred_df["predicted_will_delay"]
    ].head(5)
    if len(incorrect) > 0:
        print("\n5 Incorrect Predictions:")
        for idx, row in incorrect.iterrows():
            actual = "Delay" if row["actual_has_delay"] else "No Delay"
            predicted = "Delay" if row["predicted_will_delay"] else "No Delay"
            prob = row["predicted_probability"] * 100
            print(
                f"  Actual={actual}, Predicted={predicted} (Prob={prob:.1f}%), Actual={row['actual_delay']:.1f}min"
            )

    print("\n" + "=" * 70)
    print("SUMMARY")
    print("=" * 70)
    print(f"\n✓ Model tested on {len(df_2024)} records from 2024 (unseen data)")
    print(f"✓ Classification Accuracy: {accuracy*100:.2f}%")
    if len(delayed_cases) > 0:
        print(f"✓ Regression MAE: {mae:.2f} minutes")
    print(
        "\nThis shows how well the model generalizes to future data beyond the training period."
    )


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Test model on 2024 data")
    parser.add_argument(
        "--test-size",
        type=int,
        default=1000,
        help="Number of samples to test (default: 1000, use 0 for all)",
    )
    parser.add_argument(
        "--seed", type=int, default=42, help="Random seed for sampling (default: 42)"
    )

    args = parser.parse_args()

    test_size = args.test_size if args.test_size > 0 else None
    test_predictions_on_2024(test_size=test_size, random_seed=args.seed)

