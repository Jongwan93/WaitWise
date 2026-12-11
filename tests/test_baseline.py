# tests/test_baseline.py

"""Tests for the Model 1 baselines and metrics (src/model/baseline.py)."""

import numpy as np
import pandas as pd
import pytest

from src.model.baseline import (
    RateBaseline,
    average_precision,
    calibration_table,
    day_type,
    evaluate,
    log_loss,
    roc_auc,
    split,
    top_share_lift,
)


def cells(rows):
    """rows: (date, station, time_band, delayed)."""
    df = pd.DataFrame(rows, columns=["service_date", "station", "time_band", "delayed"])
    df["service_date"] = pd.to_datetime(df["service_date"])
    df["line"] = "1"
    df["day_type"] = day_type(df["service_date"])
    return df


def test_day_type():
    dates = pd.Series(pd.to_datetime(["2026-12-04", "2026-12-05", "2026-12-06"]))
    assert list(day_type(dates)) == ["weekday", "saturday", "sunday"]


def test_perfect_and_constant_scores():
    y = np.array([0, 0, 1, 1])
    assert roc_auc(y, np.array([0.1, 0.2, 0.8, 0.9])) == 1.0
    assert average_precision(y, np.array([0.1, 0.2, 0.8, 0.9])) == 1.0
    constant = np.full(4, 0.5)
    assert roc_auc(y, constant) == 0.5
    assert average_precision(y, constant) == 0.5  # the share of positives
    assert log_loss(y, constant) == pytest.approx(np.log(2))


def test_lift_of_the_riskiest_cells():
    y = np.array([1] + [0] * 9)
    p = np.array([0.9] + [0.1] * 9)
    assert top_share_lift(y, p, share=0.1) == 10.0


def test_rate_is_pulled_toward_the_parent():
    # A: 1 delay in 4 cells; B: 0 in 4. Parent (same band and day type) = 1/8.
    train = cells(
        [("2026-12-0" + str(d), s, "am_peak", s == "A" and d == 1)
         for d in [1, 2, 3, 4] for s in ["A", "B"]]
    )
    model = RateBaseline("m", ["station", "line", "time_band", "day_type"], prior_strength=4)
    p = model.fit(train).predict(train.drop_duplicates("station"))
    overall = 1 / 8
    parent = (1 + 4 * overall) / (8 + 4)
    assert p[0] == pytest.approx((1 + 4 * parent) / (4 + 4))
    assert p[1] == pytest.approx((0 + 4 * parent) / (4 + 4))


def test_unseen_station_falls_back_to_the_parent():
    train = cells([("2026-12-01", "A", "am_peak", True), ("2026-12-01", "A", "midday", False)])
    model = RateBaseline("m", ["station", "line", "time_band"], prior_strength=0).fit(train)
    new = cells([("2026-12-08", "NEW", "am_peak", False)])
    assert model.predict(new)[0] == 1.0  # am_peak rate over all stations


def test_last_years_window_and_scaling():
    old = [(f"2020-12-0{d}", "A", "am_peak", False) for d in range(1, 9)]
    recent = [("2026-12-01", "A", "am_peak", True), ("2026-12-02", "A", "am_peak", False)]
    train = cells(old + recent)
    test = cells([("2026-12-08", "A", "am_peak", False)])
    assert RateBaseline("m", [], years=1).fit(train).predict(test)[0] == 0.5
    scaled = RateBaseline("m", [], scale_years=1).fit(train)
    assert scaled.predict(test)[0] == pytest.approx(0.5)  # 1/10 overall, scaled to 1/2


def test_split_never_trains_on_evaluation_days():
    df = cells([(f"2025-12-{d}", "A", "am_peak", False) for d in range(28, 32)]
               + [("2026-01-01", "A", "am_peak", True), ("2026-01-02", "A", "am_peak", False)])
    train, test = split(df, "2025-12-31", "2026-01-01", "2026-12-31")
    assert train["service_date"].max() < test["service_date"].min()
    assert len(train) + len(test) == len(df)


def test_evaluate_returns_one_row_per_model_and_split():
    rng = np.random.default_rng(0)
    dates = pd.date_range("2023-01-01", "2026-06-30", freq="D")
    rows = [(d, s, "am_peak", rng.random() < 0.05) for d in dates for s in ["A", "B"]]
    df = cells(rows).drop(columns="day_type")
    scores = evaluate(df, models=[RateBaseline("overall", [])])
    assert list(scores["split"]) == ["validation", "test"]
    assert scores.loc[1, "eval_to"] == pd.Timestamp("2026-06-30").date()


def test_calibration_groups_are_equal_size():
    y = np.array([0, 1] * 50)
    table = calibration_table(y, np.linspace(0, 1, 100), bins=10)
    assert list(table["cells"]) == [10] * 10
