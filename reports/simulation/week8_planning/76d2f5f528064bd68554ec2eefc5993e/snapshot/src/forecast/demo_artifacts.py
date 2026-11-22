"""Read-only forecast bundle for the week 8 demo; no models or demand labels."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from numbers import Integral
from pathlib import Path

import numpy as np
import pandas as pd

from src.data.split import SplitConfig

DAILY_MODELS = ("lightgbm_quantile", "gru_quantile")
DAILY_LEVELS = ("q05", "q50", "q90", "q95")
SUM_LEVELS = ("q50_sum", "q90_sum", "q95_sum")
PERIODS = (3, 4, 6, 10)
FILES = (*[f"{model}.parquet" for model in DAILY_MODELS], "cumulative.parquet")


def sha256(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _require_columns(frame, columns, label):
    missing = set(columns) - set(frame)
    if missing:
        raise ValueError(f"{label}: missing columns {sorted(missing)}")


def _integers(frame, columns):
    for name in columns:
        values = frame[name]
        if (pd.api.types.is_bool_dtype(values.dtype)
                or not pd.api.types.is_numeric_dtype(values.dtype)
                or not np.isfinite(values).all() or (values < 1).any()
                or not values.eq(np.floor(values)).all()):
            raise ValueError(f"{name}: need positive integer day metadata")


def _exact_keys(frame, expected):
    keys = pd.MultiIndex.from_frame(frame[list(expected.names)])
    if keys.has_duplicates or not keys.sort_values().equals(expected.sort_values()):
        raise ValueError(f"Incomplete or duplicate forecast keys: {expected.names}")


def _values(frame, names):
    columns = [*names, *[f"{name}_raw" for name in names]]
    if any(not pd.api.types.is_numeric_dtype(frame[col].dtype)
           or pd.api.types.is_bool_dtype(frame[col].dtype) for col in columns):
        raise ValueError("Quantiles must be numeric")
    values = frame[columns].to_numpy(float)
    if not np.isfinite(values).all():
        raise ValueError("Quantiles must be finite")
    return frame[list(names)].to_numpy(float), frame[[f"{name}_raw" for name in names]].to_numpy(float)


def _dates(frame, day_col, date_col, day_one):
    actual = pd.to_datetime(frame[date_col], errors="raise")
    expected = pd.Timestamp(day_one) + pd.to_timedelta(frame[day_col] - 1, unit="D")
    if actual.isna().any() or not actual.eq(expected).all():
        raise ValueError(f"{date_col} disagrees with M5 calendar day metadata")


def validate_daily(frame, ids, split, day_one):
    columns = ["id", "origin_day", "day", "horizon", "date", *DAILY_LEVELS,
               *[f"{name}_raw" for name in DAILY_LEVELS]]
    _require_columns(frame, columns, "Daily forecasts")
    _integers(frame, ("origin_day", "day", "horizon"))
    origins = range(split.train_end, split.valid_end, split.horizon)
    expected = pd.MultiIndex.from_tuples(
        [(series, origin, day) for series in ids for origin in origins
         for day in range(origin + 1, origin + split.horizon + 1)],
        names=["id", "origin_day", "day"],
    )
    _exact_keys(frame, expected)
    if not frame["horizon"].eq(frame["day"] - frame["origin_day"]).all():
        raise ValueError("Daily horizon disagrees with issue origin")
    _dates(frame, "day", "date", day_one)
    values, raw = _values(frame, DAILY_LEVELS)
    if not np.allclose(values, np.maximum(raw, 0), rtol=1e-12, atol=0):
        raise ValueError("Daily forecasts must retain clipping without quantile sorting")


def validate_cumulative(frame, ids, split, day_one, refit_days):
    columns = ["id", "origin_day", "period_days", "end_day", "end_date", "fit_end_day",
               "target", "quantile_rearranged", *SUM_LEVELS,
               *[f"{name}_raw" for name in SUM_LEVELS]]
    _require_columns(frame, columns, "Cumulative forecasts")
    _integers(frame, ("origin_day", "period_days", "end_day", "fit_end_day"))
    expected = pd.MultiIndex.from_product(
        [ids, range(split.train_end + 1, split.valid_end + 1), PERIODS],
        names=["id", "origin_day", "period_days"],
    )
    _exact_keys(frame, expected)
    fits = split.train_end + ((frame["origin_day"] - split.train_end - 1) // refit_days) * refit_days
    if (not frame["target"].eq("cumulative_demand").all()
            or not frame["fit_end_day"].eq(fits).all()
            or not frame["end_day"].eq(frame["origin_day"] + frame["period_days"]).all()):
        raise ValueError("Cumulative target, fit cutoff or end day disagrees with protocol")
    _dates(frame, "end_day", "end_date", day_one)
    values, raw = _values(frame, SUM_LEVELS)
    clipped = np.maximum(raw, 0)
    if not np.allclose(values, np.sort(clipped, axis=1), rtol=1e-12, atol=0):
        raise ValueError("Cumulative quantiles must match sorted clipped raw values")
    flags = frame["quantile_rearranged"]
    if (not pd.api.types.is_bool_dtype(flags.dtype) or flags.isna().any()
            or not np.array_equal(flags.to_numpy(), (np.diff(clipped, axis=1) < 0).any(axis=1))):
        raise ValueError("Cumulative rearrangement flags disagree with raw values")


def supported_origins(split):
    # Daily origins start at train_end; the cumulative cache starts a day later.
    return list(range(split.train_end + split.horizon, split.valid_end, split.horizon))


def validate_fit_windows(frame, split):
    _require_columns(frame, ("origin_day", "last_training_target"), "Daily fit windows")
    _integers(frame, ("origin_day", "last_training_target"))
    origins = list(range(split.train_end, split.valid_end, split.horizon))
    if (sorted(frame["origin_day"].tolist()) != origins
            or not frame["last_training_target"].eq(frame["origin_day"]).all()):
        raise ValueError("Daily fit cutoffs must equal the archived expanding-window origins")


@dataclass
class ForecastBundle:
    daily: dict[str, pd.DataFrame]
    cumulative: pd.DataFrame
    manifest: dict

    def select(self, series_id, origin_day, *, model="lightgbm_quantile",
               lead_time_days=3, order_cover_days=7, quantile=0.95):
        """Return copies issued exactly at t; never fall back to a different day.

        GRU is available for display only. The cumulative table always belongs
        to LightGBM; its identity is returned explicitly, not inferred from model.
        """
        if series_id not in self.manifest["ids"]:
            raise ValueError(f"Unknown series: {series_id}")
        if (isinstance(origin_day, (bool, np.bool_)) or not isinstance(origin_day, Integral)
                or origin_day not in self.manifest["supported_origins"]):
            raise ValueError(f"Unsupported decision origin: {origin_day}; choose {self.manifest['supported_origins']}")
        if model not in DAILY_MODELS:
            raise ValueError(f"Unsupported daily model: {model}")
        for name, value, allowed in (("lead_time_days", lead_time_days, (3,)),
                                     ("order_cover_days", order_cover_days, (1, 3, 7))):
            if isinstance(value, (bool, np.bool_)) or not isinstance(value, Integral) or value not in allowed:
                raise ValueError(f"Unsupported {name}: {value}; choose {allowed}")
        if isinstance(quantile, (bool, np.bool_)) or quantile not in (0.5, 0.9, 0.95):
            raise ValueError("Unsupported cumulative quantile; choose 0.50/0.90/0.95")
        daily = self.daily[model]
        daily = daily.loc[daily["id"].eq(series_id) & daily["origin_day"].eq(origin_day)]
        cumulative = self.cumulative.loc[
            self.cumulative["id"].eq(series_id) & self.cumulative["origin_day"].eq(origin_day)
            & self.cumulative["period_days"].isin((lead_time_days, lead_time_days + order_cover_days))
        ]
        if len(daily) != self.manifest["split"]["horizon"] or len(cumulative) != 2:
            raise ValueError("Missing forecasts for the selected series/origin/scenario")
        return {"daily": daily.copy(), "cumulative": cumulative.copy(),
                "daily_model": model, "cumulative_model": "lightgbm_quantile",
                "origin_day": int(origin_day), "lead_time_days": int(lead_time_days),
                "order_cover_days": int(order_cover_days), "quantile": float(quantile)}


def load_bundle(directory):
    """Load a prepared bundle offline, checking hashes and all forecast keys."""
    directory = Path(directory)
    path = directory / "manifest.json"
    if not path.is_file():
        raise FileNotFoundError(f"Missing {path}; run python -m src.forecast.export_demo")
    info = json.loads(path.read_text(encoding="utf-8"))
    if (info.get("schema_version") != 1 or info.get("status") != "FINISHED"
            or info.get("test_evaluated") is not False or info.get("model_trained") is not False
            or info.get("demand_labels_included") is not False):
        raise ValueError("Need a finished validation-only forecast export")
    _require_columns(info, ("split", "ids", "supported_origins", "files", "day_one",
                            "daily_fit_windows", "refit_days", "sources"), "Bundle manifest")
    if (info.get("daily_backend") != "lightgbm_quantile"
            or info.get("cumulative_backend") != "lightgbm_quantile"):
        raise ValueError("This bundle requires the confirmed LightGBM demo backends")
    split = SplitConfig(**info["split"])
    ids = info["ids"]
    if not ids or ids != sorted(set(ids)) or info["supported_origins"] != supported_origins(split):
        raise ValueError("Invalid bundle series or supported origins")
    if info.get("scenarios") != {"lead_time_days": [3], "order_cover_days": [1, 3, 7],
                                 "quantiles": [0.5, 0.9, 0.95], "period_days": list(PERIODS)}:
        raise ValueError("Bundle scenarios differ from supported cumulative artifacts")
    if set(info["files"]) != set(FILES):
        raise ValueError("Bundle file manifest is incomplete")
    for model in DAILY_MODELS:
        validate_fit_windows(pd.DataFrame(info["daily_fit_windows"][model]), split)
    frames = {}
    for name in FILES:
        file = directory / name
        if not file.is_file():
            raise FileNotFoundError(f"Missing bundle artifact: {file}")
        if sha256(file) != info["files"][name]["sha256"]:
            raise ValueError(f"Bundle checksum mismatch: {name}")
        frames[name] = pd.read_parquet(file)
        if len(frames[name]) != info["files"][name]["rows"]:
            raise ValueError(f"Bundle row count mismatch: {name}")
    daily = {model: frames[f"{model}.parquet"] for model in DAILY_MODELS}
    for frame in daily.values():
        validate_daily(frame, ids, split, info["day_one"])
    cumulative = frames["cumulative.parquet"]
    if type(info["refit_days"]) is not int or info["refit_days"] != split.horizon:
        raise ValueError("Unsupported cumulative refit schedule")
    validate_cumulative(cumulative, ids, split, info["day_one"], info["refit_days"])
    return ForecastBundle(daily, cumulative, info)
