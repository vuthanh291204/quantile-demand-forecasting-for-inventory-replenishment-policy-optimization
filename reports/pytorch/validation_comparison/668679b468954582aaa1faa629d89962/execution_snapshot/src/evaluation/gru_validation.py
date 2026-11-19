"""Key-aligned pinball evaluation for a GRU selection window only."""

from __future__ import annotations

import numpy as np
import pandas as pd
import torch
from torch.utils.data import DataLoader

from src.data.direct_features import FORECAST_KEYS
from src.evaluation.quantile_metrics import pinball_per_series
from src.forecast.gru_model import predict_gru
from src.forecast.quantile_model import quantile_name


def selection_targets(long, ids, origin_day, horizon, feature_cfg):
    """Read held-out labels separately; they are never inserted into a Dataset."""
    days = long["d"].str.slice(2).astype(int)
    selected = days.between(origin_day + 1, origin_day + horizon)
    frame = long.loc[selected, ["id", "date", "sales"]].copy()
    frame["day"] = days.loc[selected].to_numpy()
    actual = pd.MultiIndex.from_frame(frame[["id", "day"]])
    expected = pd.MultiIndex.from_product([sorted(ids), range(origin_day + 1, origin_day + horizon + 1)],
                                         names=["id", "day"])
    if actual.has_duplicates or not actual.sort_values().equals(expected.sort_values()):
        raise ValueError("Selection labels need exactly every series and forecast day")
    frame["date"] = pd.to_datetime(frame["date"])
    if frame["date"].isna().any() or not np.isfinite(frame["sales"]).all() or frame["sales"].lt(0).any():
        raise ValueError("Selection labels/dates must be observed, finite and nonnegative")
    if frame.groupby("day")["date"].nunique().ne(1).any():
        raise ValueError("Calendar dates disagree across selection series")
    frame["is_open"] = ~(frame["date"].dt.month.eq(feature_cfg.closed_month)
                          & frame["date"].dt.day.eq(feature_cfg.closed_day))
    return frame.sort_values(["id", "day"]).reset_index(drop=True)


def predict_window_frame(model, dataset, batch_size, dates):
    """Forecast without labels; dates is a day-indexed known calendar Series."""
    parts = []
    loader = DataLoader(dataset, batch_size=batch_size, shuffle=False, num_workers=0,
                        generator=torch.Generator().manual_seed(0))
    for batch in loader:
        if "target" in batch:
            raise ValueError("Prediction Dataset must not contain held-out targets")
        prediction = predict_gru(model, batch)
        horizon = model.cfg.horizon
        frame = pd.DataFrame({
            "id": np.repeat(batch["id"], horizon),
            "origin_day": np.repeat(batch["origin_day"].numpy(), horizon),
            "day": batch["target_days"].numpy().reshape(-1),
            "horizon": np.tile(np.arange(1, horizon + 1), len(batch["id"])),
        })
        frame["date"] = frame["day"].map(dates)
        if frame["date"].isna().any():
            raise ValueError("Missing known forecast calendar dates")
        for i, q in enumerate(model.cfg.quantiles):
            name = quantile_name(q)
            # Store float32 predictions exactly in float64 CSV columns.
            frame[f"{name}_raw"] = prediction["raw"][:, :, i].numpy().reshape(-1).astype(float)
            frame[name] = prediction["clipped"][:, :, i].numpy().reshape(-1).astype(float)
        parts.append(frame)
    if not parts:
        raise ValueError("Empty prediction Dataset")
    result = pd.concat(parts, ignore_index=True).sort_values(["id", "day"]).reset_index(drop=True)
    return result[[*FORECAST_KEYS, *[c for c in result if c not in FORECAST_KEYS]]]


def score_selection_forecasts(forecasts, targets, origin_day, horizon, quantiles):
    """Macro mean over series, each scored on its own open days, then quantiles."""
    columns = [f"{quantile_name(q)}{suffix}" for q in quantiles for suffix in ("_raw", "")]
    if forecasts.duplicated(["id", "day"]).any() or targets.duplicated(["id", "day"]).any():
        raise ValueError("Duplicate forecast/target keys")
    if (not forecasts["origin_day"].eq(origin_day).all()
            or not forecasts["horizon"].eq(forecasts["day"] - origin_day).all()
            or not forecasts["day"].between(origin_day + 1, origin_day + horizon).all()):
        raise ValueError("Forecast origin/horizon does not match the selection window")
    frame = forecasts.merge(targets, on=["id", "day"], how="outer",
                            validate="one_to_one", indicator=True, suffixes=("", "_truth"))
    if not frame["_merge"].eq("both").all() or not frame["date"].eq(frame["date_truth"]).all():
        raise ValueError("Forecast keys/dates do not match selection labels")
    if not np.isfinite(frame[columns].to_numpy()).all():
        raise ValueError("Nonfinite selection predictions")
    for q in quantiles:
        name = quantile_name(q)
        if not np.array_equal(frame[name].to_numpy(), np.maximum(frame[f"{name}_raw"], 0)):
            raise ValueError("Clipped quantiles must equal max(raw, 0)")
    rows = []
    for series_id, group in frame.groupby("id", sort=True):
        if len(group) != horizon or not group["is_open"].any():
            raise ValueError("Every series needs a complete horizon with at least one scored day")
        y = group["sales"].to_numpy(float)[None, :]
        mask = group["is_open"].to_numpy(bool)[None, :]
        for variant, suffix in (("raw", "_raw"), ("clipped", "")):
            row = {"id": series_id, "variant": variant, "n_evaluated": int(mask.sum())}
            for q in quantiles:
                name = quantile_name(q)
                prediction = group[f"{name}{suffix}"].to_numpy(float)[None, :]
                row[f"pinball_{name}"] = float(pinball_per_series(y, prediction, q, mask)[0])
            row["pinball_mean"] = float(np.mean([row[f"pinball_{quantile_name(q)}"] for q in quantiles]))
            rows.append(row)
    per_series = pd.DataFrame(rows)
    if per_series.empty:
        raise ValueError("Empty selection scores")
    metrics = {
        f"{variant}_pinball": float(per_series.loc[per_series["variant"].eq(variant), "pinball_mean"].mean())
        for variant in ("raw", "clipped")
    }
    return metrics, per_series
