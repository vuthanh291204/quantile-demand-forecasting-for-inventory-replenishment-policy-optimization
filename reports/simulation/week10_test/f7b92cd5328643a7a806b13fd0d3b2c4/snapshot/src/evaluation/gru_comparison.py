"""Shared daily forecast scoring and paired comparison; validation only."""

from __future__ import annotations

import pandas as pd

from src.data.split import day_columns
from src.evaluation.backtest_quantiles import aggregate_quantile_windows
from src.evaluation.metrics import mae_per_series
from src.evaluation.score_quantiles import (
    COUNT_COLUMNS,
    score_quantile_window,
    summarize_quantile_scores,
)

PRIMARY_METRICS = (
    "pinball_mean", "mae_q50", "interval90_coverage", "interval90_mean_width_ordered", "crossing_rate",
)


def score_comparison_window(wide, forecasts, origin, horizon, dates, closed):
    scores, steps, _ = score_quantile_window(wide, forecasts, origin, horizon, dates, closed)
    actual = wide[day_columns(origin + 1, origin + horizon)]
    keep = ~closed.reindex(range(origin + 1, origin + horizon + 1)).to_numpy(bool)
    for variant, name in (("clipped", "q50"), ("raw", "q50_raw")):
        median = forecasts.pivot(index="id", columns="day", values=name)
        median = median.rename(columns=lambda day: f"d_{day}").reindex(index=actual.index, columns=actual.columns)
        values = mae_per_series(actual, median, keep)
        selected = scores["variant"].eq(variant)
        scores.loc[selected, "mae_q50"] = scores.loc[selected, "id"].map(values)
    for frame in (scores, steps):
        frame["pinball_mean"] = frame[["pinball_q05", "pinball_q50", "pinball_q90", "pinball_q95"]].mean(axis=1)
    # At alpha=.5, pinball is exactly half absolute error, including per-horizon.
    steps["mae_q50"] = 2 * steps["pinball_q50"]
    return scores, steps


def summarize_comparison(per_window, ids, n_windows):
    metric_names = [name for name in per_window if name not in (
        "model", "variant", "id", "window", "origin_day", *COUNT_COLUMNS,
    )]
    results, summaries = [], []
    for model in ("lightgbm_quantile", "gru_quantile"):
        part = per_window.loc[per_window["model"].eq(model)].drop(columns="model")
        result = aggregate_quantile_windows(part, ids, n_windows, metric_names)
        results.append(result.assign(model=model))
        summaries.append(summarize_quantile_scores(result, metric_names).assign(model=model))
    return pd.concat(results, ignore_index=True), pd.concat(summaries, ignore_index=True)


def paired_comparison(per_series):
    keys = [set(map(tuple, part[["variant", "id"]].to_numpy()))
            for _, part in per_series.groupby("model", sort=True)]
    if len(keys) != 2 or keys[0] != keys[1]:
        raise ValueError("Paired models must cover exactly the same series/variants")
    frames = []
    for metric in PRIMARY_METRICS:
        if per_series.duplicated(["model", "variant", "id"]).any():
            raise ValueError("Duplicate paired model/series keys")
        table = per_series.pivot(index=["variant", "id"], columns="model", values=metric)
        if not {"gru_quantile", "lightgbm_quantile"}.issubset(table.columns):
            raise ValueError("Both models are required for every paired comparison")
        table = table.rename(columns={"gru_quantile": "gru", "lightgbm_quantile": "lightgbm"})
        table["difference"] = table["gru"] - table["lightgbm"]
        table["relative_difference"] = table["difference"].div(table["lightgbm"].where(table["lightgbm"].ne(0)))
        frames.append(table.reset_index().assign(metric=metric))
    return pd.concat(frames, ignore_index=True)


def assert_archived_lightgbm_scores(actual, archived):
    keys = ["variant", "window", "id"]
    if set(archived) - set(actual):
        raise ValueError("Recomputed LightGBM scores lack archived columns")
    left = actual[list(archived)].sort_values(keys).reset_index(drop=True)
    right = archived.sort_values(keys).reset_index(drop=True)
    pd.testing.assert_frame_equal(left, right, check_exact=False, check_dtype=False, rtol=1e-10, atol=1e-12)


def tail_summary(per_window, ids, n_windows):
    if n_windows < 2:
        return None
    tail = per_window.loc[per_window["window"].gt(1)].copy()
    tail["window"] -= 1
    return summarize_comparison(tail, ids, n_windows - 1)[1]
