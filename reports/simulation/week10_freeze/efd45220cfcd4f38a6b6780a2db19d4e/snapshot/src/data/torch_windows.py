"""Past-only map-style datasets for direct multi-horizon PyTorch forecasting.

Preparation uses NumPy/pandas; PyTorch DataLoader converts arrays to tensors.
Run the data audit with: python -m src.data.inspect_torch_windows
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass

import numpy as np
import pandas as pd

from src.data.direct_features import (
    EVENT_FEATURES,
    STATIC_FEATURES,
    _origin_snapshots,
    _positive_integer,
    _through_day,
)
from src.data.features import CATEGORICAL_FEATURES, prepare_forecast_frame
from src.data.split import REPO_ROOT, load_config

CALENDAR_COLUMNS = (
    "weekday_sin", "weekday_cos", "month_sin", "month_cos",
    "day_of_month_fraction", "year_offset", "snap", "has_event", "is_closed",
)
HISTORY_COLUMNS = ("scaled_sales", "relative_price", *CALENDAR_COLUMNS)


@dataclass(frozen=True)
class WindowConfig:
    lookback_days: int = 28
    horizon: int = 28
    origin_stride: int = 28
    batch_size: int = 256
    seed: int = 29

    def __post_init__(self):
        for name in ("lookback_days", "horizon", "origin_stride", "batch_size"):
            _positive_integer(getattr(self, name), name)
        if type(self.seed) is not int or self.seed < 0:
            raise ValueError("seed must be a non-negative integer")


def load_window_config(path=REPO_ROOT / "configs" / "torch_windows.toml"):
    with open(path, "rb") as file:
        raw = tomllib.load(file)
    return WindowConfig(horizon=load_config().horizon, **raw["windows"])


@dataclass(frozen=True)
class WindowVocabulary:
    fit_end_day: int
    category_levels: dict[str, list[str]]

    def __post_init__(self):
        _positive_integer(self.fit_end_day, "fit_end_day")
        if set(self.category_levels) != set(CATEGORICAL_FEATURES):
            raise ValueError("Vocabulary must describe all categorical features")
        for levels in self.category_levels.values():
            if not levels or levels != sorted(set(levels)) or not all(
                isinstance(value, str) for value in levels
            ):
                raise ValueError("Category levels must be non-empty, unique, sorted strings")


def _calendar_values(frame):
    weekday = 2 * np.pi * frame["day_of_week"].to_numpy(float) / 7
    month = 2 * np.pi * (frame["month"].to_numpy(float) - 1) / 12
    values = np.column_stack([
        np.sin(weekday), np.cos(weekday), np.sin(month), np.cos(month),
        frame["day_of_month"].to_numpy(float) / 31,
        (frame["year"].to_numpy(float) - 2000) / 100,
        frame[["snap", "has_event", "is_closed"]].to_numpy(float),
    ]).astype("float32")
    if not np.isfinite(values).all() or not frame["snap"].isin([0, 1]).all():
        raise ValueError("Known calendar values must be finite and SNAP must be binary")
    return values


def _category_objects(source):
    # The existing feature builder fills absent categories with 'none'.
    # Convert storage dtypes locally so a pandas Categorical need not already
    # include that sentinel. Do not change the historical feature code/cache.
    source = source.copy()
    for name in CATEGORICAL_FEATURES:
        source[name] = source[name].astype(object)
    return source


def _window_keys(snapshots, frame, origins, cfg):
    keys = snapshots.loc[
        snapshots["origin_day"].isin(origins), ["id", "origin_day"]
    ].copy()
    # Match LightGBM's existing eligibility, then require the entire sequence
    # to start on/after the first positive sale. Never use full-period 'live'.
    first_sale = frame.loc[frame["sales"].gt(0)].groupby("id", observed=True)["day"].min()
    begins = keys["origin_day"] - cfg.lookback_days + 1
    keys = keys.loc[begins.ge(keys["id"].map(first_sale))]
    return keys.sort_values(["id", "origin_day"]).reset_index(drop=True)


class DemandWindowDataset:
    """Map-style Dataset: __len__ and __getitem__, with no torch import.

    One item is one series/origin. Metadata stays separate from model inputs.
    Prediction items never contain a target. Arrays are copied on access.
    """

    def __init__(self, frame, keys, cfg, vocabulary, *, with_targets):
        if keys.empty or keys.duplicated(["id", "origin_day"]).any():
            raise ValueError("Need non-empty, unique window keys")
        if vocabulary.fit_end_day > keys["origin_day"].min() and not with_targets:
            raise ValueError("Vocabulary was fitted after the forecast origin")
        if with_targets and (keys["origin_day"] + cfg.horizon).gt(vocabulary.fit_end_day).any():
            raise ValueError("Training targets extend beyond the fitting cutoff")
        self.cfg = cfg
        self.vocabulary = vocabulary
        self.with_targets = with_targets
        self.keys = keys.copy().reset_index(drop=True)
        frame = frame.sort_values(["id", "day"]).reset_index(drop=True)
        for name in STATIC_FEATURES:
            if frame.groupby("id", observed=True)[name].nunique().gt(1).any():
                raise ValueError(f"Static feature {name} changes within a series")
        row_keys = pd.MultiIndex.from_frame(frame[["id", "day"]])
        origin_keys = pd.MultiIndex.from_frame(keys[["id", "origin_day"]])
        self._origins = row_keys.get_indexer(origin_keys)
        if (self._origins < 0).any():
            raise ValueError("Missing origin rows")
        self._ids = frame["id"].to_numpy()
        self._days = frame["day"].to_numpy(dtype="int64")
        self._sales = frame["sales"].to_numpy(dtype="float32")
        self._prices = frame["sell_price"].to_numpy(dtype="float32")
        self._calendar = _calendar_values(frame)
        self._categories = {}
        for name, levels in vocabulary.category_levels.items():
            mapping = {value: i + 1 for i, value in enumerate(levels)}
            # 0 is reserved for categories not observed at the fitting cutoff.
            self._categories[name] = frame[name].astype(object).map(mapping).fillna(0).to_numpy("int64")

        history_indices = self._origins[:, None] + np.arange(-cfg.lookback_days + 1, 1)
        future_indices = self._origins[:, None] + np.arange(1, cfg.horizon + 1)
        for indices in (history_indices, future_indices):
            if (indices < 0).any() or (indices >= len(frame)).any():
                raise ValueError("Missing history or future calendar for a window")
            if not (self._ids[indices] == keys["id"].to_numpy()[:, None]).all():
                raise ValueError("A window crosses a series boundary")
        if not np.isfinite(self._sales[history_indices]).all():
            raise ValueError("Window history sales must be observed and finite")
        prices = self._prices[history_indices]
        if not np.isfinite(prices).all() or (prices <= 0).any():
            raise ValueError("Window history prices must be finite and positive")
        if with_targets and not np.isfinite(self._sales[future_indices]).all():
            raise ValueError("Training targets must be observed and finite")

    def __len__(self):
        return len(self.keys)

    def __getitem__(self, index):
        row = self._origins[index]
        history = slice(row - self.cfg.lookback_days + 1, row + 1)
        future = slice(row + 1, row + self.cfg.horizon + 1)
        sales = self._sales[history]
        open_days = self._calendar[history, -1] == 0
        # Local scale depends only on this origin's past, including during
        # training. It cannot change when a later training target changes.
        scale = np.float32(max(float(sales[open_days].mean()) if open_days.any() else 0, 1))
        past_numeric = np.column_stack([
            sales / scale, self._prices[history] / self._prices[row], self._calendar[history],
        ]).astype("float32")
        result = {
            "past_numeric": past_numeric,
            "past_categorical": np.column_stack([
                self._categories[name][history] for name in EVENT_FEATURES
            ]),
            "future_numeric": self._calendar[future].copy(),
            "future_categorical": np.column_stack([
                self._categories[name][future] for name in EVENT_FEATURES
            ]),
            "static_categorical": np.array([
                self._categories[name][row] for name in STATIC_FEATURES
            ], dtype="int64"),
            "scale": np.array([scale], dtype="float32"),
            "origin_price": np.array([self._prices[row]], dtype="float32"),
            "is_open": (self._calendar[future, -1] == 0).copy(),
            "target_days": self._days[future].copy(),
            "id": str(self._ids[row]),
            "origin_day": np.int64(self._days[row]),
        }
        if self.with_targets:
            result["target"] = self._sales[future].copy()  # Raw units, not scaled.
        return result

    def window_index(self):
        result = self.keys.copy()
        result["history_first_day"] = result["origin_day"] - self.cfg.lookback_days + 1
        result["target_first_day"] = result["origin_day"] + 1
        result["target_last_day"] = result["origin_day"] + self.cfg.horizon
        return result


def build_training_windows(long, end_day, cfg, feature_cfg):
    """Fit category vocabularies only through end_day; labels end by end_day."""
    past = _through_day(long, end_day)
    snapshots, frame = _origin_snapshots(_category_objects(past), feature_cfg)
    vocabulary = WindowVocabulary(end_day, {
        name: sorted(frame[name].unique().tolist()) for name in CATEGORICAL_FEATURES
    })
    origins = range(end_day - cfg.horizon, feature_cfg.history_days, -cfg.origin_stride)
    keys = _window_keys(snapshots, frame, origins, cfg)
    dataset = DemandWindowDataset(frame, keys, cfg, vocabulary, with_targets=True)
    return dataset, vocabulary


def build_prediction_windows(long, origin_day, cfg, feature_cfg, vocabulary):
    """Erase all future sales/prices before constructing prediction inputs."""
    _positive_integer(origin_day, "origin_day")
    if vocabulary.fit_end_day > origin_day:
        raise ValueError("Vocabulary was fitted after the forecast origin")
    redacted = prepare_forecast_frame(long, origin_day, cfg.horizon)
    snapshots, frame = _origin_snapshots(_category_objects(redacted), feature_cfg)
    keys = _window_keys(snapshots, frame, [origin_day], cfg)
    if set(keys["id"]) != set(redacted["id"]):
        raise ValueError("Every forecast series needs sufficient observed history")
    return DemandWindowDataset(frame, keys, cfg, vocabulary, with_targets=False)
