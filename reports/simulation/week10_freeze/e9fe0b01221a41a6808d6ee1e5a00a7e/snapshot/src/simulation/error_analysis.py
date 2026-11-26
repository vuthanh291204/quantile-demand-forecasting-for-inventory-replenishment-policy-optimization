"""Group and time diagnostics of archived validation paths, without tuning."""

from __future__ import annotations

import numpy as np
import pandas as pd

from src.forecast.quantile_model import quantile_name
from src.simulation.loss_analysis import PARAMS

PATH = ["id", "policy", "candidate_id"]
STATUSES = ("matched", "unmatched_target", "unmatched_service", "no_demand")


def with_groups(frame, metadata, columns):
    if metadata.id.duplicated().any() or metadata[["id", *columns]].isna().any().any():
        raise ValueError("Need unique, nonmissing series metadata")
    result = frame.merge(metadata[["id", *columns]], on="id", how="left", validate="many_to_one")
    if result[list(columns)].isna().any().any():
        raise ValueError("Missing metadata for a diagnostic series")
    return result


def group_blocks(frame, columns):
    yield "all", "all", frame
    for column in columns:
        for value, block in frame.groupby(column, sort=True):
            yield column, value, block


def group_comparisons(pairs, statuses, metadata, columns):
    """Retain coverage for every group, even when no pair is comparable."""
    state = with_groups(statuses, metadata, columns)
    pairs = with_groups(pairs, metadata, columns)
    rows = []
    for scenario, states in state.groupby("scenario_id", sort=True):
        for dimension, value, block in group_blocks(states, columns):
            ids = set(block.id)
            for baseline in ("fixed", "historical"):
                selected = pairs.loc[pairs.scenario_id.eq(scenario)
                                     & pairs.baseline_policy.eq(baseline) & pairs.id.isin(ids)]
                n = len(selected)
                counts = {"n_" + name: int(block.match_status.eq(name).sum()) for name in STATUSES}
                if n != counts["n_matched"] or sum(counts.values()) != len(block):
                    raise ValueError("Group pairs do not reconcile with complete cohort statuses")
                baseline_cost = selected.b_total_cost.sum() if n else None
                change = selected.cost_change_usd.sum() if n else None
                rows.append({"scenario_id": scenario, **{p: block.iloc[0][p] for p in PARAMS},
                             "dimension": dimension, "group": value, "baseline_policy": baseline,
                             "n_total": len(block), **counts,
                             "n_cheaper": int(selected.cost_result.eq("cheaper").sum()),
                             "n_equal": int(selected.cost_result.eq("equal").sum()),
                             "n_more_expensive": int(selected.cost_result.eq("more_expensive").sum()),
                             "q_cost_usd": selected.q_total_cost.sum() if n else None,
                             "b_cost_usd": baseline_cost, "cost_change_usd": change,
                             "holding_change_usd": selected.holding_change_usd.sum() if n else None,
                             "ordering_change_usd": selected.ordering_change_usd.sum() if n else None,
                             "relative_cost_change": change / baseline_cost if baseline_cost else None,
                             "mean_cost_change_usd": change / n if n else None,
                             "macro_fill_rate": selected.q_total_fulfilled.div(selected.q_total_demand).mean()
                             if n else None})
    return pd.DataFrame(rows)


def window_path_totals(daily, split, window_days):
    """Sum continuous paths into windows; do not reset inventory or reselect."""
    first, last = split["train_end"] + 1, split["valid_end"]
    if window_days <= 0 or (last - first + 1) % window_days:
        raise ValueError("Window length must divide validation")
    quantities = ["demand", "fulfilled", "lost_sales", "closing_stock", "order_placed"]
    if (daily.duplicated([*PATH, "day"]).any() or not daily.day.between(first, last).all()
            or not np.isfinite(daily[quantities]).all().all()
            or (daily[quantities] < 0).any().any()
            or not daily[quantities].eq(np.floor(daily[quantities])).all().all()
            or not daily.fulfilled.add(daily.lost_sales).eq(daily.demand).all()):
        raise ValueError("Invalid or duplicate archived daily quantities")
    sizes = daily.groupby(PATH).size()
    if sizes.empty or not sizes.eq(last - first + 1).all():
        raise ValueError("Need complete continuous validation paths")
    if daily.groupby(["id", "day"]).demand.nunique().gt(1).any():
        raise ValueError("All paths must share the same observed demand")
    frame = daily.assign(window=(daily.day - first) // window_days + 1,
                         n_orders=daily.order_placed.gt(0).astype(int),
                         stockout_days=daily.lost_sales.gt(0).astype(int))
    return frame.groupby([*PATH, "window"], as_index=False).agg(
        start_day=("day", "min"), end_day=("day", "max"),
        total_demand=("demand", "sum"), total_fulfilled=("fulfilled", "sum"),
        closing_stock_unit_days=("closing_stock", "sum"), n_orders=("n_orders", "sum"),
        stockout_days=("stockout_days", "sum"))


def period_comparisons(choices, windows, days_per_year):
    """Cost contributions of the full-period matched cohort, NOT window matches."""
    selected = choices.loc[choices.match_status.eq("matched")].copy()
    metrics = ["total_demand", "total_fulfilled", "closing_stock_unit_days", "n_orders", "stockout_days"]
    totals = windows.groupby(PATH, as_index=False)[metrics].sum()
    audit = selected.merge(totals, on=PATH, how="left", suffixes=("", "_ledger"), validate="many_to_one")
    if any(not audit[m].eq(audit[m + "_ledger"]).all() for m in metrics):
        raise ValueError("Window totals disagree with archived full-period choices")
    cols = ["scenario_id", *PARAMS, *PATH, "unit_value"]
    frame = selected[cols].merge(windows, on=PATH, how="left", validate="many_to_many")
    frame["holding_cost"] = frame.closing_stock_unit_days * (frame.unit_value * frame.annual_holding_rate / days_per_year)
    frame["ordering_cost"] = frame.n_orders * frame.fixed_order_cost
    frame["total_cost"] = frame.holding_cost + frame.ordering_cost
    keys = ["scenario_id", "id", "window"]
    values = ["total_demand", "total_fulfilled", "total_cost", "holding_cost", "ordering_cost", "stockout_days"]
    q = frame.loc[frame.policy.eq("quantile"), [*keys, *PARAMS, "start_day", "end_day", *values]]
    q = q.rename(columns={v: "q_" + v for v in values})
    pairs = []
    for baseline in ("fixed", "historical"):
        b = frame.loc[frame.policy.eq(baseline), [*keys, *values]].rename(columns={v: "b_" + v for v in values})
        pair = q.merge(b, on=keys, how="outer", validate="one_to_one", indicator=True)
        if not pair._merge.eq("both").all() or not pair.q_total_demand.eq(pair.b_total_demand).all():
            raise ValueError("Period comparisons require paired paths on identical demand")
        pair = pair.drop(columns="_merge")
        pair["baseline_policy"] = baseline
        pair["cost_change_usd"] = pair.q_total_cost - pair.b_total_cost
        pair["same_window_fulfilled"] = pair.q_total_fulfilled.eq(pair.b_total_fulfilled)
        pairs.append(pair)
    return pd.concat(pairs, ignore_index=True)


def summarize_periods(pairs):
    rows = []
    for key, block in pairs.groupby(["scenario_id", "baseline_policy", "window"], sort=True):
        record = dict(zip(["scenario_id", "baseline_policy", "window"], key))
        record.update({c: block.iloc[0][c] for c in [*PARAMS, "start_day", "end_day"]})
        demand = block.q_total_demand.sum()
        base = block.b_total_cost.sum()
        record.update(n_series=len(block), total_demand=demand,
                      n_same_window_fulfilled=int(block.same_window_fulfilled.sum()),
                      n_zero_demand=int(block.q_total_demand.eq(0).sum()),
                      cost_change_usd=block.cost_change_usd.sum(),
                      relative_cost_change=block.cost_change_usd.sum() / base if base else None)
        for prefix in ("q", "b"):
            for metric in ("total_cost", "holding_cost", "ordering_cost", "total_fulfilled", "stockout_days"):
                record[prefix + "_" + metric] = block[prefix + "_" + metric].sum()
            record[prefix + "_pooled_fill_rate"] = block[prefix + "_total_fulfilled"].sum() / demand if demand else None
        rows.append(record)
    return pd.DataFrame(rows)


def score_cumulative_forecasts(forecasts, demand, split, quantiles, window_days):
    """Score o+1..o+h only when its entire label is inside validation."""
    first, last = split["train_end"] + 1, split["valid_end"]
    if (demand.duplicated(["id", "day"]).any() or not demand.day.between(first, last).all()
            or not demand.day.eq(np.floor(demand.day)).all()):
        raise ValueError("Only unique validation demand labels are allowed")
    matrix = demand.pivot(index="id", columns="day", values="demand").sort_index()
    if (matrix.columns.tolist() != list(range(first, last + 1)) or matrix.isna().any().any()
            or not np.isfinite(matrix.to_numpy()).all() or (matrix < 0).any().any()
            or not matrix.eq(np.floor(matrix)).all().all()):
        raise ValueError("Need complete nonnegative validation labels")
    periods = sorted(forecasts.period_days.unique())
    expected = len(matrix) * (last - first + 1) * len(periods)
    if (len(forecasts) != expected or forecasts.duplicated(["id", "origin_day", "period_days"]).any()
            or not forecasts.origin_day.between(first, last).all()
            or not forecasts.end_day.eq(forecasts.origin_day + forecasts.period_days).all()
            or forecasts.fit_end_day.gt(forecasts.origin_day).any()
            or not np.isfinite(forecasts[["origin_day", "period_days", "fit_end_day"]]).all().all()
            or not forecasts[["origin_day", "period_days", "fit_end_day"]].eq(
                np.floor(forecasts[["origin_day", "period_days", "fit_end_day"]])).all().all()
            or not forecasts.period_days.gt(0).all() or set(forecasts.id) != set(matrix.index)):
        raise ValueError("Invalid forecast grid, periods or fit cutoff")
    frame = forecasts.copy()
    frame["window"] = (frame.origin_day - first) // window_days + 1
    frame["label_available"] = frame.end_day.le(last)
    cumsum = np.column_stack([np.zeros(len(matrix)), matrix.to_numpy().cumsum(axis=1)])
    positions = matrix.index.get_indexer(frame.id)
    starts = frame.origin_day.to_numpy(int) - first + 1
    available = frame.label_available.to_numpy()
    actual = np.full(len(frame), np.nan)
    actual[available] = (cumsum[positions[available], frame.end_day.to_numpy(int)[available] - first + 1]
                         - cumsum[positions[available], starts[available]])
    frame["actual_future_sum"] = actual
    rows = []
    for tau in quantiles:
        name = quantile_name(tau) + "_sum"
        pred = frame[name].to_numpy(float)
        if not np.isfinite(pred).all() or (pred < 0).any():
            raise ValueError("Need finite nonnegative unscaled quantile forecasts")
        error = actual - pred
        block = frame[["id", "period_days", "window", "label_available"]].copy()
        block["pinball"] = np.maximum(tau * error, (tau - 1) * error)
        block["covered_le"] = np.where(available, actual <= pred, np.nan)
        block["covered_lt"] = np.where(available, actual < pred, np.nan)
        block["signed_error"] = pred - actual
        grouped = block.groupby(["id", "period_days", "window"], as_index=False).agg(
            n_total=("label_available", "size"), n_scored=("label_available", "sum"),
            mean_pinball=("pinball", "mean"), coverage_le=("covered_le", "mean"),
            coverage_lt=("covered_lt", "mean"), mean_signed_error=("signed_error", "mean"))
        grouped["quantile"] = tau
        rows.append(grouped)
    return pd.concat(rows, ignore_index=True)


def summarize_forecasts(per_series, metadata, columns):
    frame = with_groups(per_series, metadata, columns)
    rows = []
    for key, block in frame.groupby(["period_days", "quantile", "window"], sort=True):
        for dimension, value, part in group_blocks(block, columns):
            rows.append({**dict(zip(["period_days", "quantile", "window"], key)),
                         "dimension": dimension, "group": value, "n_series": len(part),
                         "n_scored_series": int(part.n_scored.gt(0).sum()),
                         "n_scored": int(part.n_scored.sum()), "n_unscored": int((part.n_total - part.n_scored).sum()),
                         **{name: part[name].mean() for name in (
                             "mean_pinball", "coverage_le", "coverage_lt", "mean_signed_error")}})
    return pd.DataFrame(rows)
