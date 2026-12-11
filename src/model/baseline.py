# src/model/baseline.py

"""
Baselines for Model 1: past delay rates, no learning.

A model is only worth keeping if it beats these. Each baseline predicts the
share of past cells with a delay, for the same group of cells (for example the
same station, line, time band and day type).

The delay share has risen over the years (partly a change in how incidents
are logged), so an all-years rate is too low for today. `scale_years` keeps the
all-years differences between groups but moves the overall level to that of
the last N years.

Small groups are noisy (a station has ~52 Sunday mornings a year), so each
group's rate is pulled toward its parent group's rate:
    rate = (delays + PRIOR_STRENGTH * parent_rate) / (cells + PRIOR_STRENGTH)
The parent is the same time band and day type over all stations, and its
parent is the overall rate.

Evaluation is always on later dates than training (a time split).
"""

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

# How many cells' worth of weight the parent rate gets
PRIOR_STRENGTH = 20

# Group columns that describe time rather than place; used for the parent level
TIME_KEYS = ["time_band", "day_type"]

# (name, last training day, first and last evaluation day). The last
# evaluation day is capped at the end of the data.
SPLITS = [
    ("validation", "2024-12-31", "2025-01-01", "2025-12-31"),
    ("test", "2025-12-31", "2026-01-01", "2026-12-31"),
]


def day_type(dates):
    """weekday, saturday or sunday (TTC runs a different schedule on each)."""
    dow = dates.dt.day_of_week
    return pd.Series(
        np.select([dow == 5, dow == 6], ["saturday", "sunday"], "weekday"), index=dates.index
    )


def add_day_type(cells):
    return cells.assign(day_type=day_type(cells["service_date"]))


def last_years(train, years):
    """Training rows from the last `years` years (all rows if years is None)."""
    if years is None:
        return train
    start = train["service_date"].max() - pd.DateOffset(years=years)
    return train[train["service_date"] > start]


def _lookup(df, keys, table):
    """Rate per row of df from a table indexed by keys (NA if the group is new)."""
    return df[keys].join(table.rename("rate"), on=keys)["rate"]


def _smoothed(data, keys, prior, strength):
    groups = data[keys].assign(y=data["delayed"].astype(float), prior=prior)
    g = groups.groupby(keys).agg(pos=("y", "sum"), n=("y", "size"), prior=("prior", "first"))
    return (g["pos"] + strength * g["prior"]) / (g["n"] + strength)


@dataclass
class RateBaseline:
    """
    Past delay share per group of cells.

    keys         group columns; [] gives one rate for every cell
    years        use only the last N years before the end of training (None = all)
    scale_years  multiply every rate so the average matches the last N years
    """

    name: str
    keys: list
    years: int | None = None
    scale_years: int | None = None
    prior_strength: float = PRIOR_STRENGTH
    levels: list = field(default_factory=list, init=False)

    def _levels(self):
        """Group levels from coarse to fine: time-only parent, then the full keys."""
        parent = [k for k in self.keys if k in TIME_KEYS]
        levels = [parent] if parent and parent != self.keys else []
        return levels + ([self.keys] if self.keys else [])

    def fit(self, train):
        data = last_years(train, self.years)
        self.global_rate = data["delayed"].mean()
        self.scale = 1.0
        if self.scale_years is not None:
            self.scale = last_years(train, self.scale_years)["delayed"].mean() / self.global_rate
        self.levels = []
        prior = pd.Series(self.global_rate, index=data.index)
        for keys in self._levels():
            table = _smoothed(data, keys, prior, self.prior_strength)
            self.levels.append((keys, table))
            prior = _lookup(data, keys, table)
        return self

    def predict(self, cells):
        p = pd.Series(self.global_rate, index=cells.index)
        for keys, table in self.levels:
            p = _lookup(cells, keys, table).fillna(p)
        return (p * self.scale).clip(upper=1).to_numpy()


def candidates():
    """The baselines compared, from the simplest up."""
    place = ["station", "line"]
    return [
        RateBaseline("overall rate, all years", []),
        RateBaseline("overall rate, last year", [], years=1),
        RateBaseline("station x band, all years", place + ["time_band"]),
        RateBaseline("station x band x day type, all years", place + TIME_KEYS),
        RateBaseline("station x band x day type, last 3 years", place + TIME_KEYS, years=3),
        RateBaseline("station x band x day type, last year", place + TIME_KEYS, years=1),
        RateBaseline(
            "station x band x day type, all years, scaled to last year",
            place + TIME_KEYS,
            scale_years=1,
        ),
    ]


# -- metrics -------------------------------------------------------------------


def log_loss(y, p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def brier(y, p):
    return float(np.mean((p - y) ** 2))


def roc_auc(y, p):
    """Chance that a delayed cell gets a higher prediction than a quiet one (ties = 0.5)."""
    ranks = pd.Series(p).rank().to_numpy()
    n_pos = y.sum()
    n_neg = len(y) - n_pos
    return float((ranks[y == 1].sum() - n_pos * (n_pos + 1) / 2) / (n_pos * n_neg))


def average_precision(y, p):
    """Area under the precision-recall curve; equals the delay share for a constant guess."""
    order = np.argsort(-p, kind="stable")
    y_sorted, p_sorted = y[order], p[order]
    last_of_tie = np.r_[np.flatnonzero(np.diff(p_sorted)), len(p) - 1]
    tp = np.cumsum(y_sorted)[last_of_tie]
    seen = last_of_tie + 1
    recall = tp / tp[-1]
    return float(np.sum(np.diff(np.r_[0, recall]) * tp / seen))


def top_share_lift(y, p, share=0.1):
    """Delay rate in the riskiest `share` of cells, divided by the overall rate."""
    n = max(1, int(len(p) * share))
    top = np.argsort(-p, kind="stable")[:n]
    return float(y[top].mean() / y.mean())


def score(y, p):
    y = np.asarray(y, dtype=float)
    p = np.asarray(p, dtype=float)
    return {
        "log_loss": log_loss(y, p),
        "brier": brier(y, p),
        "roc_auc": roc_auc(y, p),
        "avg_precision": average_precision(y, p),
        "lift_top_10pct": top_share_lift(y, p),
        "mean_predicted": float(p.mean()),
        "actual_rate": float(y.mean()),
    }


def calibration_table(y, p, bins=10):
    """Predicted vs actual delay share in groups of equal size, lowest risk first."""
    df = pd.DataFrame({"y": np.asarray(y, dtype=float), "p": p})
    df["bin"] = pd.qcut(df["p"].rank(method="first"), bins, labels=False) + 1
    return df.groupby("bin").agg(
        cells=("y", "size"), predicted=("p", "mean"), actual=("y", "mean")
    )


# -- evaluation ----------------------------------------------------------------


def split(cells, train_end, eval_start, eval_end):
    dates = cells["service_date"]
    train = cells[dates <= train_end]
    evaluate = cells[(dates >= eval_start) & (dates <= eval_end)]
    return train, evaluate


def evaluate(cells, models=None, splits=SPLITS):
    """Score every baseline on every split. Returns one row per model and split."""
    cells = add_day_type(cells)
    rows = []
    for split_name, train_end, eval_start, eval_end in splits:
        train, test = split(cells, train_end, eval_start, eval_end)
        for model in models or candidates():
            p = model.fit(train).predict(test)
            rows.append(
                {"split": split_name, "model": model.name,
                 "eval_from": test["service_date"].min().date(),
                 "eval_to": test["service_date"].max().date()}
                | score(test["delayed"], p)
            )
    return pd.DataFrame(rows)
