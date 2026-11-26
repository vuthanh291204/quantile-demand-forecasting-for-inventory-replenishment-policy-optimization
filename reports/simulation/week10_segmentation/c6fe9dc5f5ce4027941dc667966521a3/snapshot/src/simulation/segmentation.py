"""Training-only descriptive demand segments; no operational policy selection."""

from __future__ import annotations

import numpy as np
import pandas as pd

from src.simulation.error_analysis import group_comparisons, summarize_forecasts
from src.simulation.loss_analysis import PARAMS

VOLUME = ("low", "middle", "high")
ZERO = ("fewer_zero_days", "many_zero_days")
GROUPS = {"train_volume_group": VOLUME, "train_zero_group": ZERO,
          "train_joint_group": tuple(f"{v}|{z}" for v in VOLUME for z in ZERO)}
LABELS = {"low": "Bán ít", "middle": "Bán vừa", "high": "Bán nhiều",
          "fewer_zero_days": "Ít ngày bán 0", "many_zero_days": "Nhiều ngày bán 0"}


def training_segments(history, split, threshold=.5):
    """Ignore all rows after train_end, including their invalid or missing values."""
    if not np.isfinite(threshold) or not 0 < threshold < 1:
        raise ValueError("Zero-day threshold must be strictly between zero and one")
    first, last = split["first_day"], split["train_end"]
    frame = history.loc[history.day.between(first, last), ["id", "day", "date", "sales"]].copy()
    if (frame.empty or frame.id.isna().any() or frame.duplicated(["id", "day"]).any()
            or not np.isfinite(frame[["day", "sales"]]).all().all()
            or not frame[["day", "sales"]].eq(np.floor(frame[["day", "sales"]])).all().all()
            or frame.sales.lt(0).any()):
        raise ValueError("Need unique complete nonnegative integer training sales")
    matrix = frame.pivot(index="id", columns="day", values="sales").sort_index()
    if matrix.columns.tolist() != list(range(first, last + 1)) or matrix.isna().any().any():
        raise ValueError("Every series needs every training calendar day")
    frame["date"] = pd.to_datetime(frame.date)
    if frame.date.isna().any() or frame.groupby("day").date.nunique().ne(1).any():
        raise ValueError("Need a unique valid calendar date for every training day")
    dates = frame.drop_duplicates("day").set_index("day").date.sort_index()
    if len(dates) > 1 and not np.equal(np.diff(dates.to_numpy(dtype="datetime64[D]")), np.timedelta64(1, "D")).all():
        raise ValueError("Training dates must be consecutive")
    closed = dates.dt.month.eq(split["closed_month"]) & dates.dt.day.eq(split["closed_day"])
    values = matrix.to_numpy()
    live = np.maximum.accumulate(values > 0, axis=1)
    keep = live & ~closed.to_numpy()
    n_open = keep.sum(axis=1)
    if (n_open == 0).any() or len(matrix) < 3:
        raise ValueError("Need at least three series, each with positive-sale training history")
    n_zero = ((values == 0) & keep).sum(axis=1)
    result = pd.DataFrame({"id": matrix.index, "train_open_days": n_open,
                           "train_zero_days": n_zero, "train_positive_days": n_open - n_zero,
                           "train_mean": np.where(keep, values, 0).sum(axis=1) / n_open,
                           "train_zero_share": n_zero / n_open,
                           "first_positive_day": np.argmax(values > 0, axis=1) + first})
    result = result.sort_values(["train_mean", "id"]).reset_index(drop=True)
    result["train_volume_rank"] = np.arange(1, len(result) + 1)
    result["train_volume_group"] = np.array(VOLUME)[np.arange(len(result)) * 3 // len(result)]
    result["train_zero_group"] = np.where(result.train_zero_share >= threshold, ZERO[1], ZERO[0])
    result["train_joint_group"] = result.train_volume_group + "|" + result.train_zero_group
    return result


def segment_comparisons(pairs, statuses, segments):
    """Use archived exact matches, retaining empty cross-groups explicitly."""
    groups = group_comparisons(pairs, statuses, segments, list(GROUPS))
    expected = [(sid, baseline, dimension, value)
                for sid in sorted(statuses.scenario_id.unique()) for baseline in ("fixed", "historical")
                for dimension, values in {"all": ("all",), **GROUPS}.items() for value in values]
    index = pd.MultiIndex.from_tuples(expected, names=["scenario_id", "baseline_policy", "dimension", "group"])
    groups = groups.set_index(index.names).reindex(index).reset_index()
    count_columns = [name for name in groups if name.startswith("n_")]
    empty = groups.n_total.isna()
    groups[count_columns] = groups[count_columns].fillna(0).astype(int)
    parameters = statuses.drop_duplicates("scenario_id").set_index("scenario_id")
    for name in PARAMS:
        groups[name] = groups[name].fillna(groups.scenario_id.map(parameters[name]))
    if groups.loc[empty, ["q_cost_usd", "b_cost_usd", "cost_change_usd"]].notna().any().any():
        raise ValueError("An empty segment cannot have comparable costs")
    for (_scenario, _baseline), block in groups.groupby(["scenario_id", "baseline_policy"], sort=True):
        overall = block.loc[block.dimension.eq("all")].iloc[0]
        for dimension in GROUPS:
            part = block.loc[block.dimension.eq(dimension)]
            if any(part[name].sum() != overall[name] for name in count_columns):
                raise ValueError("Segment coverage and win/loss counts must recover the full cohort")
            for name in ("q_cost_usd", "b_cost_usd", "cost_change_usd", "holding_change_usd", "ordering_change_usd"):
                if pd.notna(overall[name]) and not np.isclose(part[name].sum(), overall[name], rtol=1e-12, atol=1e-12):
                    raise ValueError("Segment costs must recover the archived cohort total")
    return groups


def segment_profile(segments):
    """Explicitly retain all six volume × zero-day cells, including empty ones."""
    rows = []
    for dimension, values in GROUPS.items():
        for value in values:
            block = segments.loc[segments[dimension].eq(value)]
            rows.append({"dimension": dimension, "group": value, "n_series": len(block),
                         **{f"{field}_{stat}": getattr(block[field], stat)() if len(block) else None
                            for field in ("train_mean", "train_zero_share", "train_open_days")
                            for stat in ("min", "median", "max")}})
    return pd.DataFrame(rows)


def segment_forecast_summary(scores, segments):
    parts = []
    dimensions = {"all": ("all",), **GROUPS}
    for lead, block in scores.groupby("lead_time_days", sort=True):
        summary = summarize_forecasts(block, segments, list(GROUPS))
        expected = [(*key, dimension, value)
                    for key in block[["period_days", "quantile", "window"]].drop_duplicates().itertuples(index=False, name=None)
                    for dimension, values in dimensions.items() for value in values]
        index = pd.MultiIndex.from_tuples(expected, names=["period_days", "quantile", "window", "dimension", "group"])
        summary = summary.set_index(index.names).reindex(index).reset_index()
        counts = ["n_series", "n_scored_series", "n_scored", "n_unscored"]
        summary[counts] = summary[counts].fillna(0).astype(int)
        summary["lead_time_days"] = lead
        parts.append(summary)
    return pd.concat(parts, ignore_index=True).sort_values(
        ["lead_time_days", "period_days", "quantile", "window", "dimension", "group"]).reset_index(drop=True)
