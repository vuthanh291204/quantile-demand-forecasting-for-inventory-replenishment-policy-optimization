"""Fresh-fit comparison boundaries and future calendar construction without labels."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from src.data.direct_features import STATIC_FEATURES
from src.data.features import SOURCE_COLUMNS
from src.forecast.demo_artifacts import sha256

EVENTS = ("event_name_1", "event_type_1", "event_name_2", "event_type_2")
SNAP = ("snap_CA", "snap_TX", "snap_WI")
FORECAST_KEY = ["id", "origin_day", "period_days"]


def verify_freeze_candidate(directory, root):
    directory, root = Path(directory), Path(root)
    info = json.loads((directory / "run_info.json").read_text(encoding="utf-8"))
    if (info.get("status") != "FINISHED" or info.get("run_id") != directory.name
            or info.get("test_evaluated") is not False or info.get("test_labels_loaded") is not False
            or info.get("stage") != "candidate_before_fresh_training_reproduction" or not info.get("artifact_sha256")):
        raise ValueError("Need a FINISHED validation-only candidate freeze")
    for name, digest in info["artifact_sha256"].items():
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts or sha256(directory / relative) != digest:
            raise ValueError("Candidate freeze checksum/path mismatch")
    manifest = json.loads((directory / "freeze_manifest.json").read_text(encoding="utf-8"))
    if manifest.get("ready_for_test") is not False or manifest.get("fresh_training_reproduction_required") is not True:
        raise ValueError("Need the declared pre-reproduction freeze state")
    for name, digest in manifest["code_sha256"].items():
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts or sha256(root / relative) != digest:
            raise ValueError(f"Frozen implementation changed: {name}")
    return info, manifest


def extend_known_calendar(past, calendar, first_day, cutoff, end_day):
    """Future rows contain static identity/calendar only, never sales or prices."""
    past = past.loc[:, list(SOURCE_COLUMNS)].copy()
    numbers = past.d.str.slice(2).astype(int)
    if past.empty or not numbers.between(first_day, cutoff).all() or past.duplicated(["id", "d"]).any():
        raise ValueError("Only unique observation rows through the declared cutoff are allowed")
    ids = sorted(past.id.unique())
    expected = pd.MultiIndex.from_product([ids, [f"d_{d}" for d in range(first_day, cutoff + 1)]])
    actual = pd.MultiIndex.from_frame(past[["id", "d"]])
    if not actual.sort_values().equals(expected.sort_values()):
        raise ValueError("Need complete observation history for every frozen series")
    metadata = past[["id", *STATIC_FEATURES]].drop_duplicates()
    if metadata.id.duplicated().any() or metadata.isna().any().any():
        raise ValueError("Static product metadata must be known and stable before the cutoff")
    future_days = [f"d_{d}" for d in range(cutoff + 1, end_day + 1)]
    known = calendar.loc[calendar.d.isin(future_days), ["d", "date", *EVENTS, *SNAP]].copy()
    if known.d.duplicated().any() or set(known.d) != set(future_days) or not future_days:
        raise ValueError("Need the complete known future calendar")
    known["date"] = pd.to_datetime(known.date)
    origin_dates = pd.to_datetime(past.loc[numbers.eq(cutoff), "date"])
    if origin_dates.nunique() != 1:
        raise ValueError("Origin dates must agree across series")
    offsets = known.d.str.slice(2).astype(int) - cutoff
    if not known.date.eq(origin_dates.iloc[0] + pd.to_timedelta(offsets, unit="D")).all():
        raise ValueError("Known calendar disagrees with the observed day numbering")
    for name in EVENTS:
        known[name] = known[name].astype(object)
    future = metadata.merge(known, how="cross")
    future["sales"] = np.nan
    future["sell_price"] = np.nan
    future["date"] = future.date.astype(past.date.dtype)
    result = pd.concat([past, future[list(SOURCE_COLUMNS)]], ignore_index=True)
    appended = result.loc[result.d.str.slice(2).astype(int).gt(cutoff)]
    if appended[["sales", "sell_price"]].notna().any().any():
        raise ValueError("Future calendar extension must never contain observation labels")
    return result


def load_validation_with_calendar(long_path, calendar_path, split, max_period):
    days = [f"d_{day}" for day in range(split.first_day, split.valid_end + 1)]
    past = pd.read_parquet(long_path, columns=list(SOURCE_COLUMNS), filters=[("d", "in", days)])
    calendar = pd.read_csv(calendar_path, usecols=["d", "date", *EVENTS, *SNAP])
    return extend_known_calendar(past, calendar, split.first_day, split.valid_end, split.valid_end + max_period)


def compare_forecasts(fresh, reference, *, rtol, atol):
    if set(fresh) != set(reference) or fresh.duplicated(FORECAST_KEY).any() or reference.duplicated(FORECAST_KEY).any():
        raise ValueError("Forecast schema and unique keys must match the archived source")
    a = fresh.sort_values(FORECAST_KEY).reset_index(drop=True)
    b = reference.sort_values(FORECAST_KEY).reset_index(drop=True)
    values = [name for name in reference if name.startswith("q") and "_sum" in name]
    if set(values) != {f"q{q}_sum{suffix}" for q in (50, 90, 95) for suffix in ("", "_raw")} or fresh.empty:
        raise ValueError("Need all raw and repaired validation quantile columns and observations")
    metadata = [name for name in reference if name not in values]
    a_meta, b_meta = a[metadata].copy(), b[metadata].copy()
    if "end_date" in metadata:
        for frame in (a_meta, b_meta):
            frame["end_date"] = pd.to_datetime(frame.end_date).astype("datetime64[ns]")
    pd.testing.assert_frame_equal(a_meta, b_meta, check_dtype=False, check_exact=True)
    checks = []
    for name in values:
        x, y = a[name].to_numpy(float), b[name].to_numpy(float)
        if not np.isfinite(x).all() or not np.isfinite(y).all() or not np.allclose(x, y, rtol=rtol, atol=atol):
            raise ValueError(f"Fresh forecast exceeds declared tolerance: {name}")
        checks.append({"column": name, "n_rows": len(x), "max_absolute_difference": float(np.max(np.abs(x-y))) if len(x) else 0.,
                       "bitwise_equal": bool(np.array_equal(x, y)), "within_tolerance": True})
    return checks
