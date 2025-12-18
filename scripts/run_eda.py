# scripts/run_eda.py

"""
Script to run Exploratory Data Analysis (EDA) on TTC delay data.
"""

import sys
from pathlib import Path

# Add parent directory to path to import src modules
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.eda import run_eda

if __name__ == "__main__":
    print("Starting Exploratory Data Analysis...")

    run_eda(
        delay_data_path="data/clean_data/final_ttc_data.csv",
        output_dir="evaluation/eda",
        years=["2018", "2019", "2020", "2021", "2022"],
    )

    print("\n✓ EDA complete!")
