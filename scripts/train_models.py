# scripts/train_models.py

"""
Script to train classification and regression models for TTC delay prediction.
"""

import sys
from pathlib import Path

# Add parent directory to path to import src modules
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.models import train_models

if __name__ == "__main__":
    print("Starting model training...")

    # Train models with all available data (2018-2022)
    results = train_models(
        delay_data_path="data/clean_data/final_ttc_data.csv",
        climate_data_path="./data",
        years=["2018", "2019", "2020", "2021", "2022"],
        test_size=0.2,
        random_state=42,
        save_models=True,
        model_dir="models",
    )

    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print("✓ Classification model trained")
    if results["regression_model"] is not None:
        print("✓ Regression model trained")
    print("✓ Models saved to 'models/' directory")
    print("\nTraining complete!")
