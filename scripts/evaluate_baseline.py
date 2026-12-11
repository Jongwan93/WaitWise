# scripts/evaluate_baseline.py

"""
Score the Model 1 baselines with a time split.

Needs data/processed/model/subway_cells.csv (run build_model_cells.py first).
The baseline with the lowest log loss on the validation year is picked, and
its score on the test year is the number later models have to beat.

Writes to data/processed/model/:
    baseline_scores.csv        every baseline on every split
    baseline_calibration.csv   picked baseline on the test split: predicted vs actual

Usage:
    python scripts/evaluate_baseline.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

from src.data.subway import ROOT
from src.model.baseline import (
    SPLITS,
    add_day_type,
    calibration_table,
    candidates,
    evaluate,
    split,
)

MODEL_DIR = ROOT / "data" / "processed" / "model"
METRICS = ["log_loss", "brier", "roc_auc", "avg_precision", "lift_top_10pct",
           "mean_predicted", "actual_rate"]


def load_cells(path=MODEL_DIR / "subway_cells.csv"):
    return pd.read_csv(path, parse_dates=["service_date"], dtype={"line": str})


def main():
    cells = load_cells()
    scores = evaluate(cells)

    for split_name, group in scores.groupby("split", sort=False):
        first, last = group["eval_from"].iloc[0], group["eval_to"].iloc[0]
        print(f"\n{split_name} ({first} to {last}), lower log loss and brier are better:")
        with pd.option_context("display.width", 200):
            print(group.set_index("model")[METRICS].round(4).to_string())

    validation = scores[scores["split"] == "validation"]
    best = validation.loc[validation["log_loss"].idxmin(), "model"]
    model = next(m for m in candidates() if m.name == best)
    print(f"\nPicked on validation: {best}")

    _, train_end, eval_start, eval_end = next(s for s in SPLITS if s[0] == "test")
    train, test = split(add_day_type(cells), train_end, eval_start, eval_end)
    calibration = calibration_table(test["delayed"], model.fit(train).predict(test))
    print("\nTest calibration (10 groups of equal size, lowest risk first):")
    print(calibration.round(4).to_string())

    scores.to_csv(MODEL_DIR / "baseline_scores.csv", index=False)
    calibration.to_csv(MODEL_DIR / "baseline_calibration.csv")
    print(f"\nSaved: {(MODEL_DIR / 'baseline_scores.csv').relative_to(ROOT)}")
    print(f"Saved: {(MODEL_DIR / 'baseline_calibration.csv').relative_to(ROOT)}")


if __name__ == "__main__":
    main()
