"""Predeclared candidate grids and batched lost-sales arithmetic for validation."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from itertools import product

import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view

from src.data.split import REPO_ROOT, closed_days
from src.forecast.quantile_model import quantile_name
from src.simulation.holding_cost import _nonnegative_finite
from src.simulation.inventory import _integer

DEFAULT_CONFIG = REPO_ROOT / "configs" / "inventory_calibration.toml"


@dataclass(frozen=True)
class CalibrationConfig:
    lead_time_days: int
    model_refit_days: int
    initial_history_days: int
    initial_cover_days: int
    initial_safety_multiplier: float
    history_days: tuple[int, ...]
    safety_multipliers: tuple[float, ...]
    order_cover_days: tuple[int, ...]
    quantiles: tuple[float, ...]
    forecast_scales: tuple[float, ...]

    def __post_init__(self):
        for name in ("lead_time_days", "model_refit_days", "initial_history_days", "initial_cover_days"):
            _integer(getattr(self, name), name, minimum=1)
        _nonnegative_finite(self.initial_safety_multiplier, "initial_safety_multiplier")
        for name in ("history_days", "safety_multipliers", "order_cover_days", "quantiles", "forecast_scales"):
            values = tuple(getattr(self, name))
            if not values or list(values) != sorted(set(values)):
                raise ValueError(f"{name} must be nonempty, unique and increasing")
            for value in values:
                if name in ("history_days", "order_cover_days"):
                    _integer(value, name, minimum=1)
                else:
                    _nonnegative_finite(value, name)
                if name == "quantiles" and not 0 < value < 1:
                    raise ValueError("quantiles must be > 0 and < 1")
                if name == "forecast_scales" and value == 0:
                    raise ValueError("forecast_scales must be positive")
            object.__setattr__(self, name, values)
        if min((*self.history_days, self.initial_history_days)) <= self.lead_time_days:
            raise ValueError("History lengths must exceed lead time for sample standard deviations")

    @property
    def period_days(self):
        return tuple(sorted({self.lead_time_days, *(self.lead_time_days + c for c in self.order_cover_days)}))


def load_calibration_config(path=DEFAULT_CONFIG):
    with open(path, "rb") as file:
        raw = tomllib.load(file)
    return CalibrationConfig(
        **raw["experiment"],
        initial_history_days=raw["initialization"]["history_days"],
        initial_cover_days=raw["initialization"]["cover_days"],
        initial_safety_multiplier=raw["initialization"]["safety_multiplier"],
        **raw["grid"],
    )


def prepare_calibration_data(long, split):
    """Read demands only through validation; freeze valuation at train_end."""
    days = long["d"].str.slice(2).astype(int)
    frame = long.loc[days.between(split.first_day, split.valid_end),
                     ["id", "d", "date", "sales", "sell_price"]].copy()
    frame["day"] = frame["d"].str.slice(2).astype(int)
    if frame["id"].isna().any() or frame.duplicated(["id", "day"]).any():
        raise ValueError("Need one non-missing series/day key")
    frame["date"] = pd.to_datetime(frame["date"])
    dates = frame[["day", "date"]].drop_duplicates().sort_values("day")
    expected_days = list(range(split.first_day, split.valid_end + 1))
    if dates["day"].tolist() != expected_days or dates["date"].isna().any():
        raise ValueError("Need one consistent calendar date per day")
    if not (np.diff(dates["date"].to_numpy(dtype="datetime64[ns]")) == np.timedelta64(1, "D")).all():
        raise ValueError("Calendar must be consecutive")
    ids = tuple(sorted(frame["id"].unique()))
    wide = frame.pivot(index="id", columns="day", values="sales").reindex(index=ids, columns=expected_days)
    values = wide.to_numpy(dtype=float)
    if not np.isfinite(values).all() or (values < 0).any() or (values != np.floor(values)).any():
        raise ValueError("Need complete nonnegative whole-unit demand histories")
    observed = values.astype(np.int64)
    closed = closed_days(dates["date"], split).to_numpy()
    demand = np.where(closed[None, :], 0, observed)
    prices = frame.loc[frame["day"].eq(split.train_end)].set_index("id")["sell_price"].reindex(ids).to_numpy(float)
    if not np.isfinite(prices).all() or (prices <= 0).any():
        raise ValueError("Need positive origin prices for every series")
    return {"ids": ids, "observed": observed, "demand": demand, "prices": prices,
            "closed": closed, "dates": dates["date"].to_numpy()}


def historical_statistics(demand, origin_indices, history_days, lead_time_days):
    """Vectorized version of the centered, overlapping-window statistics."""
    origins = np.asarray(origin_indices, dtype=int)
    if (history_days <= lead_time_days or origins.min() < history_days - 1
            or origins.max() >= demand.shape[1]):
        raise ValueError("Insufficient history for the requested origins and lead time")
    windows = sliding_window_view(demand, history_days, axis=1)[:, origins - history_days + 1, :]
    sums = sliding_window_view(windows, lead_time_days, axis=-1).sum(axis=-1)
    return {"mean_daily": windows.mean(axis=-1), "mean_lead": sums.mean(axis=-1),
            "std_lead": sums.std(axis=-1, ddof=1)}


def build_candidate_levels(data, split, config, forecasts):
    """Precompute causal levels, independently of any inventory outcome."""
    ids = data["ids"]
    first = split.train_end + 1
    n_days = split.valid_end - split.train_end
    origin_indices = np.arange(split.train_end, split.valid_end + 1) - split.first_day
    stats = {}
    for w in sorted({*config.history_days, config.initial_history_days}):
        history_start = origin_indices[0] - w + 1
        if history_start < 0 or not (data["observed"][:, :history_start + 1] > 0).any(axis=1).all():
            raise ValueError("All series must have started selling by each history start")
        stats[w] = historical_statistics(data["demand"], origin_indices, w, config.lead_time_days)
    init = stats[config.initial_history_days]
    initial_stock = np.ceil(
        init["mean_daily"][:, 0] * (config.lead_time_days + config.initial_cover_days)
        + config.initial_safety_multiplier * init["std_lead"][:, 0]
    ).astype(np.int64)
    expected = pd.MultiIndex.from_product([ids, range(first, split.valid_end + 1), config.period_days],
                                          names=["id", "origin_day", "period_days"])
    if not forecasts["target"].eq("cumulative_demand").all():
        raise ValueError("Need cumulative demand forecasts")
    actual = pd.MultiIndex.from_frame(forecasts[["id", "origin_day", "period_days"]])
    if actual.has_duplicates or not actual.sort_values().equals(expected.sort_values()):
        raise ValueError("Cumulative forecast keys must match all series, decisions and periods")
    f = forecasts.set_index(["id", "origin_day", "period_days"]).reindex(expected).reset_index()
    fit_days = split.train_end + ((f["origin_day"] - first) // config.model_refit_days) * config.model_refit_days
    if (not f["fit_end_day"].eq(fit_days).all()
            or not f["end_day"].eq(f["origin_day"] + f["period_days"]).all()):
        raise ValueError("Forecast fitting cutoffs or target periods do not match the protocol")
    quantiles = {}
    for q in config.quantiles:
        values = f[f"{quantile_name(q)}_sum"].to_numpy(float)
        if not np.isfinite(values).all() or (values < 0).any():
            raise ValueError("Cumulative forecasts must be finite and nonnegative")
        quantiles[q] = values.reshape(len(ids), n_days, len(config.period_days))
    levels, actions, records = [], [], []
    for family in ("fixed", "historical"):
        for w, k, cover in product(config.history_days, config.safety_multipliers, config.order_cover_days):
            st = stats[w]
            if family == "fixed":
                r = np.ceil(st["mean_lead"][:, :1] + k * st["std_lead"][:, :1]).astype(np.int64)
                action = np.maximum(1, np.ceil(st["mean_daily"][:, :1] * cover)).astype(np.int64)
                r, action = np.broadcast_to(r, (len(ids), n_days)), np.broadcast_to(action, (len(ids), n_days))
            else:
                r = np.ceil(st["mean_lead"][:, 1:] + k * st["std_lead"][:, 1:]).astype(np.int64)
                action = r + np.maximum(1, np.ceil(st["mean_daily"][:, 1:] * cover)).astype(np.int64)
            records.append({"candidate_id": f"{family}_{len(records):03d}", "policy": family,
                            "history_days": w, "safety_multiplier": k, "order_cover_days": cover,
                            "quantile": None, "forecast_scale": None})
            levels.append(r)
            actions.append(action)
    short_index = config.period_days.index(config.lead_time_days)
    for q, cover, scale in product(config.quantiles, config.order_cover_days, config.forecast_scales):
        values = quantiles[q]
        r = np.ceil(values[:, :, short_index] * scale).astype(np.int64)
        long_index = config.period_days.index(config.lead_time_days + cover)
        action = np.maximum(r + 1, np.ceil(values[:, :, long_index] * scale)).astype(np.int64)
        records.append({"candidate_id": f"quantile_{len(records):03d}", "policy": "quantile",
                        "history_days": None, "safety_multiplier": None, "order_cover_days": cover,
                        "quantile": q, "forecast_scale": scale})
        levels.append(r)
        actions.append(action)
    return np.stack(levels), np.stack(actions), pd.DataFrame(records), initial_stock


def simulate_candidates(demand, initial_stock, lead_time_days, reorder_levels, actions, fixed_mask, closed):
    """Batch the same receive/sell/order sequence as simulate_inventory.

    All candidates start with the SAME per-series stock and no pending
    orders. Fixed actions mean Q; other actions mean S. Delivery buffers
    persist through all evaluation days, including model refit boundaries.
    """
    lead = _integer(lead_time_days, "lead_time_days", minimum=1)
    demand, initial_stock = np.asarray(demand), np.asarray(initial_stock)
    r, action = np.asarray(reorder_levels), np.asarray(actions)
    fixed, closed = np.asarray(fixed_mask), np.asarray(closed)
    if demand.ndim != 2 or not demand.shape[1] or r.ndim != 3 or r.shape[1:] != demand.shape:
        raise ValueError("Need demand[series,day] and levels[candidate,series,day]")
    c, n, days = r.shape
    if (not c or not n or action.shape != r.shape or initial_stock.shape != (n,)
            or fixed.shape != (c,) or fixed.dtype.kind != "b" or closed.shape != (days,)
            or closed.dtype.kind != "b"):
        raise ValueError("Batch array shapes or masks do not match")
    for values in (demand, initial_stock, r, action):
        if values.dtype.kind not in "iu" or (values < 0).any():
            raise ValueError("All inventory quantities must be nonnegative integers")
    if (action[fixed] < 1).any() or (action[~fixed] <= r[~fixed]).any() or demand[:, closed].any():
        raise ValueError("Invalid Q/S levels or nonzero demand on closed days")
    stock = np.broadcast_to(initial_stock, (c, n)).astype(np.int64).copy()
    pipeline = np.zeros((lead, c, n), dtype=np.int64)
    on_order = np.zeros((c, n), dtype=np.int64)
    result = {name: np.zeros((c, n), dtype=np.int64) for name in (
        "total_fulfilled", "total_lost_sales", "closing_stock_unit_days", "n_orders",
        "total_ordered", "total_received", "stockout_days",
    )}
    for t in range(days):
        received = pipeline[t % lead].copy()
        pipeline[t % lead] = 0
        stock += received
        on_order -= received
        filled = np.minimum(stock, demand[None, :, t])
        lost = demand[None, :, t] - filled
        stock -= filled
        position = stock + on_order
        quantity = np.where(fixed[:, None], action[:, :, t], action[:, :, t] - position)
        quantity = np.where((position <= r[:, :, t]) & ~closed[t], quantity, 0)
        pipeline[t % lead] += quantity
        on_order += quantity
        for name, values in (
            ("total_fulfilled", filled), ("total_lost_sales", lost),
            ("closing_stock_unit_days", stock), ("n_orders", quantity > 0),
            ("total_ordered", quantity), ("total_received", received), ("stockout_days", lost > 0),
        ):
            result[name] += values
    result["ending_stock"], result["ending_on_order"] = stock, on_order
    if not np.array_equal(pipeline.sum(axis=0), on_order):
        raise RuntimeError("Batch pipeline conservation failed")
    return result


def choose_candidates(candidates, target):
    """Keep every series/family; infeasible groups never become winners."""
    if isinstance(target, bool) or not np.isfinite(target) or not 0 < target <= 1:
        raise ValueError("Target must be >0 and <=1")
    rows = []
    for (series_id, family), block in candidates.groupby(["id", "policy"], sort=True):
        known = block["unit_fill_rate"].notna()
        feasible = block.loc[known & block["unit_fill_rate"].ge(target)]
        status = "selected" if not feasible.empty else ("no_demand" if not known.any() else "no_feasible_candidate")
        pool = feasible if status == "selected" else block if status == "no_demand" else block.iloc[:0]
        if pool.empty:
            record = {"id": series_id, "policy": family, "candidate_id": None,
                      "unit_fill_rate": None, "total_cost": None, "target_met": False}
        else:
            record = pool.sort_values(
                ["total_cost", "unit_fill_rate", "n_orders", "candidate_id"], na_position="last",
            ).iloc[0].to_dict()
            record["target_met"] = True if status == "selected" else None
        record.update({"status": status, "target_fill_rate": target,
                       "candidates_tested": len(block), "feasible_candidates": len(feasible),
                       "best_observed_fill": float(block["unit_fill_rate"].max()) if known.any() else None})
        rows.append(record)
    return pd.DataFrame.from_records(rows)
