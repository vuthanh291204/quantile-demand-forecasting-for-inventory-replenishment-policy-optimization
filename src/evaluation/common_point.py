"""Common-calendar point baselines and paired validation metrics for active SKUs."""
import numpy as np
import pandas as pd
from statsforecast import StatsForecast
from statsforecast.models import AutoETS, CrostonSBA, HistoricAverage

from src.data.split import closed_days, day_columns, make_windows
from src.evaluation.metrics import mae_per_series, rmse_per_series, smape_per_series
from src.forecast.baselines import (
    moving_average_forecast,
    naive_forecast,
    seasonal_moving_average_forecast,
    seasonal_naive_forecast,
    zero_forecast,
)

POINT_METRICS = ["rmsse", "mae", "rmse", "smape"]


def series_scores(actual, predicted, history, keep):
    """All histories start after launch. Retain leading zeros in the RMSSE denominator."""
    if not np.isfinite(predicted).all() or np.any(predicted < 0):
        raise ValueError("Invalid point forecast")
    scale = np.sqrt(np.mean(np.diff(np.asarray(history, dtype=float), axis=1) ** 2, axis=1))
    if not np.isfinite(scale).all():
        raise ValueError("Non-finite RMSSE scale")
    # A known-active SKU may have no sales throughout the common history.
    # As in metrics.rmsse_per_series, only its scaled error is undefined.
    scale[scale == 0] = np.nan
    rmse = rmse_per_series(actual, predicted, keep)
    return pd.DataFrame({"rmsse": rmse / scale, "mae": mae_per_series(actual, predicted, keep),
                         "rmse": rmse, "smape": smape_per_series(actual, predicted, keep)})


def point_baselines(history, horizon, closed):
    """No first-positive trimming. All SKU share the same observed calendar."""
    n, length = history.shape
    panel = pd.DataFrame({"unique_id": np.repeat(np.arange(n), length),
                          "ds": np.tile(np.arange(length), n), "y": history.ravel()})
    results = {
        "zero": zero_forecast(history, horizon),
        "naive": naive_forecast(history, horizon),
        "seasonal_naive_7": seasonal_naive_forecast(history, horizon),
        "moving_avg_28d": moving_average_forecast(history, horizon, 28, closed),
        "seasonal_avg_16w": seasonal_moving_average_forecast(history, horizon, 16, closed=closed),
    }
    for name, model, fallback in [
        ("croston_sba", CrostonSBA(), None),
        ("ets_ZZZ_season7", AutoETS(season_length=7, model="ZZZ"), HistoricAverage()),
    ]:
        sf = StatsForecast(models=[model], freq=1, n_jobs=1, fallback_model=fallback)
        forecast = sf.forecast(h=horizon, df=panel).sort_values(["unique_id", "ds"])
        if not (np.array_equal(forecast.unique_id, np.repeat(np.arange(n), horizon))
                and np.array_equal(forecast.ds, np.tile(np.arange(length, length + horizon), n))):
            raise ValueError("Unexpected statistical forecast grid")
        results[name] = np.maximum(forecast[model.alias].to_numpy().reshape(n, horizon), 0)
    return results


def baseline_predictions(wide, dates, split, first_day):
    parts = []
    closed = closed_days(dates, split)
    for n, (start, end) in enumerate(make_windows(*split.ranges["valid"], split.horizon), 1):
        print(f"Point baselines {n}: d_{start}..d_{end}", flush=True)
        history = wide[day_columns(first_day, start - 1)].to_numpy(dtype=float)
        forecasts = point_baselines(history, split.horizon, closed.loc[first_day:start - 1].to_numpy())
        parts.append(pd.DataFrame({
            "id": np.repeat(wide.index, split.horizon), "window": n,
            "day": np.tile(np.arange(start, end + 1), len(wide)),
            **{name: values.ravel() for name, values in forecasts.items()},
        }))
    return pd.concat(parts, ignore_index=True)


def score_points(predictions, wide, dates, split, first_day):
    methods = predictions.columns.difference(["id", "window", "day"])
    closed = closed_days(dates, split)
    parts = []
    windows = make_windows(*split.ranges["valid"], split.horizon)
    if len(predictions) != len(wide) * len(windows) * split.horizon:
        raise ValueError("Not a complete validation panel")
    for n, (start, end) in enumerate(windows, 1):
        idx = pd.MultiIndex.from_product([wide.index, range(start, end + 1)], names=["id", "day"])
        frame = predictions.loc[predictions.window.eq(n)].set_index(["id", "day"]).reindex(idx)
        actual = wide[day_columns(start, end)].to_numpy(dtype=float)
        history = wide[day_columns(first_day, start - 1)].to_numpy(dtype=float)
        keep = ~closed.loc[start:end].to_numpy()
        for name in methods:
            values = frame[name].to_numpy().reshape(actual.shape)
            parts.append(series_scores(actual, values, history, keep).assign(
                id=wide.index, method=name, window=n))
    return pd.concat(parts, ignore_index=True)
