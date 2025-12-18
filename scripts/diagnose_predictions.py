# scripts/diagnose_predictions.py

"""
Diagnostic script to understand model predictions and feature importance.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import pandas as pd

from src.predict import load_models, predict_delay


def diagnose_hour_predictions():
    """Test predictions at different hours to see variation."""
    print("=" * 60)
    print("DIAGNOSING HOUR-BASED PREDICTIONS")
    print("=" * 60)

    # Load models
    models = load_models("models")

    print("\nTesting predictions at different hours for YU line, Bloor Station:")
    print("-" * 60)

    results = []
    for hour in [8, 12, 17, 18, 19, 22, 23]:
        time_str = f"{hour:02d}:15"
        pred = predict_delay(
            date="2021-09-15",
            time=time_str,
            line="YU",
            station="BLOOR STATION",
            bound="Unknown",
            code="Unknown",
        )
        results.append(
            {
                "hour": hour,
                "probability": pred["delay_probability"],
                "will_delay": pred["will_delay"],
            }
        )
        print(
            f"Hour {hour:02d}:15 - Probability: {pred['delay_probability']:.3f} ({pred['delay_probability'] * 100:.1f}%), Will Delay: {pred['will_delay']}"
        )

    print("\n" + "-" * 60)
    print("Summary:")
    results_df = pd.DataFrame(results)
    print(
        f"Min probability: {results_df['probability'].min():.3f} at hour {results_df.loc[results_df['probability'].idxmin(), 'hour']}"
    )
    print(
        f"Max probability: {results_df['probability'].max():.3f} at hour {results_df.loc[results_df['probability'].idxmax(), 'hour']}"
    )
    print(
        f"Range: {results_df['probability'].max() - results_df['probability'].min():.3f}"
    )

    # Compare with actual data
    print("\n" + "=" * 60)
    print("COMPARING WITH ACTUAL DATA")
    print("=" * 60)

    df = pd.read_csv("data/clean_data/final_ttc_data.csv")
    df["Date"] = pd.to_datetime(df["Date"])
    df["hour"] = pd.to_datetime(df["Time"], format="%H:%M", errors="coerce").dt.hour
    df["has_delay"] = (df["Min Delay"] > 0).astype(int)

    bloor_yu = df[
        (df["Line"] == "YU")
        & (df["Station"].str.contains("BLOOR", case=False, na=False))
    ]

    print("\nActual delay rates by hour (YU line, Bloor Station):")
    print("-" * 60)
    hourly_actual = bloor_yu.groupby("hour")["has_delay"].mean().sort_index()
    for hour in [8, 12, 17, 18, 19, 22, 23]:
        if hour in hourly_actual.index:
            print(
                f"Hour {hour:02d}:00 - Actual delay rate: {hourly_actual[hour]:.3f} ({hourly_actual[hour] * 100:.1f}%)"
            )


def diagnose_feature_importance():
    """Show feature importance to understand model behavior."""
    print("\n" + "=" * 60)
    print("FEATURE IMPORTANCE ANALYSIS")
    print("=" * 60)

    importance_df = pd.read_csv("evaluation/feature_importance_classification.csv")
    print("\nTop 10 most important features:")
    print(importance_df.head(10).to_string(index=False))

    print("\n" + "-" * 60)
    print("Insights:")
    print(
        f"- Bound_encoded importance: {importance_df[importance_df['feature'] == 'Bound_encoded']['importance'].values[0]:.3f} ({importance_df[importance_df['feature'] == 'Bound_encoded']['importance'].values[0] * 100:.1f}%)"
    )
    print(
        f"- Code_encoded importance: {importance_df[importance_df['feature'] == 'Code_encoded']['importance'].values[0]:.3f} ({importance_df[importance_df['feature'] == 'Code_encoded']['importance'].values[0] * 100:.1f}%)"
    )
    print(
        f"- hour importance: {importance_df[importance_df['feature'] == 'hour']['importance'].values[0]:.3f} ({importance_df[importance_df['feature'] == 'hour']['importance'].values[0] * 100:.1f}%)"
    )
    print(
        "\nNote: When Bound and Code are set to 'Unknown', these high-importance features"
    )
    print("dominate predictions, making hour differences less noticeable.")


if __name__ == "__main__":
    diagnose_hour_predictions()
    diagnose_feature_importance()

    print("\n" + "=" * 60)
    print("RECOMMENDATIONS")
    print("=" * 60)
    print("1. The model's predictions show limited variation by hour because:")
    print("   - Bound_encoded (32%) and Code_encoded (24%) have very high importance")
    print("   - Hour feature only has 4.8% importance")
    print(
        "   - When Bound/Code are 'Unknown', they map to defaults that dominate predictions"
    )
    print("\n2. To see more hour-based variation, consider:")
    print("   - Using actual Bound values (N/S/E/W) instead of 'Unknown'")
    print("   - The model is working as designed, but temporal patterns are less")
    print("     important than location (Bound/Code/Station) features")
    print("\n3. The model may benefit from:")
    print("   - More feature engineering (e.g., hour*bound interactions)")
    print("   - Different algorithms that handle interactions better")
    print("   - Re-training with better feature selection")
