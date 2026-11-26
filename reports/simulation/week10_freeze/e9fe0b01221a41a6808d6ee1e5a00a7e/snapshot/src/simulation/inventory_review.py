"""Train-only diagnostic sampling and independent inventory arithmetic checks."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

from src.data.split import closed_days
from src.simulation.inventory import _integer
from src.simulation.planning import POLICIES, normalize_pending

REVIEW_STORES = (("low", "WI_1"), ("middle", "TX_2"), ("high", "CA_3"))


def select_review_cases(long, split, history_days=56):
    """Choose low/middle/high recent train means; never rank on validation."""
    length = _integer(history_days, "history_days", minimum=2)
    first = split.train_end - length + 1
    if first < split.first_day:
        raise ValueError("Review history exceeds the training split")
    required = {"id", "store_id", "d", "date", "sales"}
    if not required.issubset(long):
        raise ValueError("Missing review selection columns")
    days = long["d"].str.slice(2).astype(int)
    history = long.loc[days.between(first, split.train_end), list(required)].copy()
    history["day"] = history["d"].str.slice(2).astype(int)
    if history.empty or history.duplicated(["id", "day"]).any():
        raise ValueError("Need unique train days for review sampling")
    grouped = history.groupby("id", observed=True)
    if not grouped.size().eq(length).all() or not grouped["store_id"].nunique().eq(1).all():
        raise ValueError("Every review candidate needs a complete history at one store")
    values = history["sales"]
    if (values.map(lambda value: isinstance(value, (bool, np.bool_))).any()
            or not np.isfinite(values.to_numpy(float)).all() or values.lt(0).any()
            or not values.eq(np.floor(values)).all()):
        raise ValueError("Train sales must be finite nonnegative whole units")
    dates = pd.to_datetime(history["date"])
    if dates.isna().any() or (dates - pd.to_timedelta(history["day"], unit="D")).nunique() != 1:
        raise ValueError("Train dates disagree with their day labels")
    history["demand"] = np.where(closed_days(dates, split), 0, values)
    profiles = history.groupby("id", observed=True).agg(store_id=("store_id", "first"), train_mean=("demand", "mean"))
    choices = []
    for role, store in REVIEW_STORES:
        pool = profiles.loc[profiles["store_id"].eq(store)].reset_index().sort_values(["train_mean", "id"])
        if pool.empty:
            raise ValueError(f"Missing review store: {store}")
        rank = 0 if role == "low" else (len(pool) - 1) // 2 if role == "middle" else len(pool) - 1
        row = pool.iloc[rank]
        choices.append({"case": role, "id": row["id"], "store_id": store,
                        "train_mean": float(row["train_mean"]), "train_rank_zero_based": rank,
                        "store_candidates": len(pool), "selection_first_day": first,
                        "selection_last_day": split.train_end})
    return choices


def expected_order(decision):
    """Arithmetic oracle, independent of policy callables."""
    position = int(decision["on_hand"]) + int(decision["on_order_before"])
    if decision["is_closed"] or position > decision["reorder_point"]:
        return 0
    if decision["policy"] == "fixed":
        return int(decision["fixed_order_quantity"])
    return int(decision["order_up_to"]) - position


def _check_decision(row, stock, pending, lead):
    day, family = int(row["origin_day"]), row["policy"]
    quantity = expected_order(row)
    valid = (row["on_hand"] == stock and row["on_order_before"] == sum(pending.values())
             and row["inventory_position_before"] == stock + sum(pending.values())
             and row["order_quantity"] == quantity and quantity >= 0)
    if quantity:
        valid = valid and row["arrival_day"] == day + lead
        pending[day + lead] = pending.get(day + lead, 0) + quantity
    else:
        valid = valid and pd.isna(row["arrival_day"])
    if family == "quantile":
        s = math.ceil(row["short_sum_quantile"] * row["threshold_scale"])
        S = max(s + 1, math.ceil(row["long_sum_quantile"] * row["threshold_scale"]))
        valid = valid and row["reorder_point"] == s and row["order_up_to"] == S and row["fit_end_day"] <= day
    if not valid:
        raise ValueError(f"Decision arithmetic failed: {family} d_{day}")


def audit_replay(result, *, origin_day, on_hand, pending_orders, lead_time_days):
    """Reconstruct every receipt/stock/pipeline from events; retain focus cases.

    Return one daily check per policy/day and the first positive order per
    policy (or its initial zero decision) for human arithmetic inspection.
    """
    origin = _integer(origin_day, "origin_day", minimum=1)
    initial_stock = _integer(on_hand, "on_hand")
    lead = _integer(lead_time_days, "lead_time_days", minimum=1)
    if set(result.daily["policy"]) != set(POLICIES) or set(result.decisions["policy"]) != set(POLICIES):
        raise ValueError("Review must retain all three policies")
    checks, focus, common_demand = [], [], None
    for family in POLICIES:
        daily = result.daily.loc[result.daily["policy"].eq(family)].sort_values("day")
        decisions = result.decisions.loc[result.decisions["policy"].eq(family)].sort_values("origin_day")
        days = daily["day"].tolist()
        if (not days or days != list(range(origin + 1, origin + len(days) + 1))
                or decisions["origin_day"].tolist() != [origin, *days]):
            raise ValueError("Review ledger and decision dates must align exactly")
        demand = daily["demand"].tolist()
        if common_demand is not None and demand != common_demand:
            raise ValueError("Policies must share the same demand")
        common_demand = demand
        by_day = decisions.set_index("origin_day", drop=False)
        pending = normalize_pending(pending_orders, origin)
        stock = initial_stock

        _check_decision(by_day.loc[origin], stock, pending, lead)
        for row in daily.to_dict("records"):
            day = int(row["day"])
            opening, received = stock, pending.pop(day, 0)
            fulfilled = min(opening + received, int(row["demand"]))
            stock = opening + received - fulfilled
            valid = (row["opening_stock"] == opening and row["received"] == received
                     and row["available_stock"] == opening + received and row["fulfilled"] == fulfilled
                     and row["lost_sales"] == row["demand"] - fulfilled and row["closing_stock"] == stock
                     and row["order_placed"] == by_day.loc[day, "order_quantity"])
            _check_decision(by_day.loc[day], stock, pending, lead)
            valid = valid and row["on_order"] == sum(pending.values()) and row["inventory_position"] == stock + sum(pending.values())
            if not valid:
                raise ValueError(f"Inventory arithmetic failed: {family} d_{day}")
            checks.append({"policy": family, "day": day, "expected_received": received,
                           "expected_closing_stock": stock, "expected_on_order": sum(pending.values()), "passed": True})
        if dict(sorted(pending.items())) != result.pending_orders[family]:
            raise ValueError("Ending pipeline disagrees with reconstructed orders")
        positive = decisions.loc[decisions["order_quantity"].gt(0)]
        event = (positive if len(positive) else decisions).iloc[0].to_dict()
        event["expected_order_quantity"] = expected_order(event)
        event["passed"] = True
        focus.append(event)
    return pd.DataFrame(checks), pd.DataFrame(focus)
