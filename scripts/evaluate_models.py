# scripts/evaluate_models.py

"""
Script to evaluate trained models and generate analysis visualizations.
"""

import sys
from pathlib import Path

# Add parent directory to path to import src modules
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.evaluate import evaluate_models

if __name__ == "__main__":
    print("Starting model evaluation...")

    evaluate_models(
        delay_data_path="data/clean_data/final_ttc_data.csv",
        climate_data_path="./data",
        model_dir="models",
        output_dir="evaluation",
        years=["2018", "2019", "2020", "2021", "2022"],
    )

    print("\n✓ Model evaluation complete!")
