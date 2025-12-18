# scripts/preprocess_data.py

import sys
from pathlib import Path

# Add parent directory to path to import src modules
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.preprocess import clean_data, load_and_merge_data


def main():
    print("Loading data...")
    raw_data = load_and_merge_data("./data")

    if raw_data.empty:
        print("Error: No data loaded. Please check your file paths and filenames.")
        return

    print("Cleaning data...")
    cleaned_data = clean_data(raw_data)

    if not cleaned_data.empty:
        print(f"Data processing complete! Total rows: {len(cleaned_data)}")
        cleaned_data.to_csv(
            "data/clean_data/final_ttc_data.csv", index=False
        )  # overwrites if exist
    else:
        print("Cleaning resulted in an empty dataframe.")


if __name__ == "__main__":
    main()
