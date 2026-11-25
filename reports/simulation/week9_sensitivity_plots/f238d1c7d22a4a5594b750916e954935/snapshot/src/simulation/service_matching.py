"""Match saved validation candidates at identical or bounded attained service.

No decisions are made from future demand; this is retrospective comparison.
"""

from __future__ import annotations

import math
from fractions import Fraction
from numbers import Real

import numpy as np
import pandas as pd

from src.simulation.service_sanity import validate_candidates

POLICIES = ("fixed", "historical", "quantile")


def matching_fraction(value, name, *, positive=False):
    if (isinstance(value, (bool, np.bool_)) or not isinstance(value, Real)
            or not math.isfinite(value) or not (0 < value <= 1 if positive else 0 <= value <= 1)):
        raise ValueError(f"{name} must be a finite fraction {'> 0' if positive else '>= 0'} and <= 1")
    return Fraction(str(value))


def validate_matching_candidates(candidates):
    validate_candidates(candidates)
    required = {"holding_cost", "ordering_cost", "currency", "cost_scope", "n_calendar_days"}
    if not required.issubset(candidates):
        raise ValueError(f"Missing comparison columns: {sorted(required - set(candidates))}")
    for name in ("id", "candidate_id"):
        if not candidates[name].map(lambda v: isinstance(v, str) and bool(v.strip())).all():
            raise ValueError(f"{name} must contain nonempty strings")
    if set(candidates["policy"]) != set(POLICIES):
        raise ValueError("Need exactly the three confirmed policy families")
    if not candidates.groupby("id")["policy"].nunique().eq(3).all():
        raise ValueError("Every series must retain all three policy families")
    for name in ("total_demand", "total_fulfilled", "total_lost_sales", "n_orders",
                 "total_cost", "holding_cost", "ordering_cost", "n_calendar_days"):
        column = candidates[name]
        if (column.map(lambda v: isinstance(v, (bool, np.bool_))).any()
                or not np.isfinite(column.to_numpy(float)).all() or column.lt(0).any()):
            raise ValueError(f"{name} must be finite numeric nonnegative values, not booleans")
    if not np.allclose(candidates["total_cost"], candidates["holding_cost"] + candidates["ordering_cost"],
                       rtol=1e-12, atol=1e-12):
        raise ValueError("Comparison costs must equal holding plus ordering")
    for name in ("currency", "cost_scope", "n_calendar_days"):
        if candidates[name].isna().any() or candidates[name].nunique() != 1:
            raise ValueError(f"All comparisons must share {name}")
    if candidates["currency"].iloc[0] != "USD" or candidates["cost_scope"].iloc[0] not in (
            "holding_only", "holding_plus_ordering"):
        raise ValueError("Need supported USD inventory cost scope")
    if candidates["cost_scope"].iloc[0] == "holding_only" and candidates["ordering_cost"].ne(0).any():
        raise ValueError("Holding-only scope cannot contain ordering costs")
    days = candidates["n_calendar_days"].iloc[0]
    if days < 1 or days != math.floor(days):
        raise ValueError("Need a positive integer evaluation period")


def match_service_candidates(candidates, *, target=0.95, tolerance=0.0):
    """Smallest jointly reachable upper fill, then lowest cost in its window.

    Decimal fractions are applied to integer fulfilled counts. No percentage
    rounding, interpolation, epsilon, or policy-specific reference is used.
    """
    target_q = matching_fraction(target, "target", positive=True)
    tolerance_q = matching_fraction(tolerance, "tolerance")
    validate_matching_candidates(candidates)
    selected, statuses = [], []
    for series_id, block in candidates.groupby("id", sort=True):
        demand = int(block["total_demand"].iloc[0])
        minimum = math.ceil(target_q * demand)
        allowed_gap = math.floor(tolerance_q * demand)
        groups = {family: block.loc[block["policy"].eq(family)] for family in POLICIES}
        eligible = {family: pool.loc[pool["total_fulfilled"].ge(minimum)] if demand else pool.iloc[:0]
                    for family, pool in groups.items()}
        absent = [family for family, pool in eligible.items() if pool.empty]
        status = "no_demand" if not demand else "unmatched_target" if absent else "unmatched_service"
        chosen, upper = {}, None
        if demand and not absent:
            anchors = sorted({int(value) for pool in eligible.values() for value in pool["total_fulfilled"]})
            for anchor in anchors:
                lower = max(minimum, anchor - allowed_gap)
                windows = {family: pool.loc[pool["total_fulfilled"].between(lower, anchor)]
                           for family, pool in eligible.items()}
                if all(len(pool) for pool in windows.values()):
                    chosen = {family: min(pool.to_dict("records"), key=lambda row: (
                        row["total_cost"], row["total_fulfilled"], row["n_orders"], row["candidate_id"],
                    )) for family, pool in windows.items()}
                    status, upper = "matched", anchor
                    break
        fills = [int(row["total_fulfilled"]) for row in chosen.values()]
        gap = max(fills) - min(fills) if fills else None
        common = {"id": series_id, "matching_tolerance": float(tolerance_q), "target_fill_rate": float(target_q),
                  "match_status": status, "total_demand": demand, "minimum_fulfilled": minimum,
                  "allowed_gap_units": allowed_gap, "upper_fulfilled": upper,
                  "attained_gap_units": gap, "attained_gap_percentage_points": 100 * gap / demand if fills else None,
                  "unmatched_target_families": ",".join(absent) if demand else ""}
        statuses.append({**common, **{f"eligible_{family}": len(pool) for family, pool in eligible.items()}})
        for family in POLICIES:
            record = chosen.get(family, {name: None for name in candidates.columns})
            selected.append({**record, **common, "policy": family,
                             "target_met": True if chosen else None,
                             "eligible_candidates": len(eligible[family]),
                             "best_observed_fill_rate": float(groups[family]["unit_fill_rate"].max()) if demand else None})
    return pd.DataFrame(selected), pd.DataFrame(statuses)


def summarize_matches(selected, statuses, *, cohort=None):
    """Same SKU population across families; report service and costs together."""
    matched_ids = set(statuses.loc[statuses["match_status"].eq("matched"), "id"])
    if cohort is not None:
        if not set(cohort).issubset(matched_ids):
            raise ValueError("Requested fixed cohort contains unmatched series")
        matched_ids = set(cohort)
    matched = selected.loc[selected["id"].isin(matched_ids)]
    if len(matched) != 3 * len(matched_ids) or not matched["match_status"].eq("matched").all():
        raise ValueError("Each matched series must retain three policies")
    total = len(statuses)
    rows = []
    for family in POLICIES:
        pool = matched.loc[matched["policy"].eq(family)]
        n = len(pool)
        demand = int(pool["total_demand"].sum()) if n else None
        fulfilled = int(pool["total_fulfilled"].sum()) if n else None
        rows.append({"policy": family, "n_series": n, "n_series_total": total,
                     "mean_total_cost": float(pool["total_cost"].mean()) if n else None,
                     "sum_total_cost": float(pool["total_cost"].sum()) if n else None,
                     "sum_holding_cost": float(pool["holding_cost"].sum()) if n else None,
                     "sum_ordering_cost": float(pool["ordering_cost"].sum()) if n else None,
                     "macro_unit_fill_rate": float(pool["unit_fill_rate"].mean()) if n else None,
                     "pooled_unit_fill_rate": fulfilled / demand if demand else None,
                     "total_demand": demand, "total_fulfilled": fulfilled})
    pairs = []
    for baseline in ("fixed", "historical"):
        baseline_cost = matched.loc[matched.policy.eq(baseline)].set_index("id")["total_cost"].astype(float)
        quantile_cost = matched.loc[matched.policy.eq("quantile")].set_index("id")["total_cost"].astype(float)
        delta = quantile_cost - baseline_cost
        reference = float(baseline_cost.sum()) if len(delta) else None
        pairs.append({"baseline_policy": baseline, "n_series": len(delta),
                      "sum_cost_change_usd": float(delta.sum()) if len(delta) else None,
                      "relative_sum_cost_change": float(delta.sum() / reference) if reference else None,
                      "quantile_cheaper": int(delta.lt(0).sum()), "equal_cost": int(delta.eq(0).sum()),
                      "quantile_more_expensive": int(delta.gt(0).sum())})
    matched_statuses = statuses.loc[statuses["id"].isin(matched_ids)]
    return {"n_series": len(matched_ids), "n_series_total": total,
            "statuses": {name: int(statuses["match_status"].eq(name).sum()) for name in (
                "matched", "unmatched_target", "unmatched_service", "no_demand")},
            "mean_gap_percentage_points": float(matched_statuses["attained_gap_percentage_points"].mean()) if matched_ids else None,
            "max_gap_percentage_points": float(matched_statuses["attained_gap_percentage_points"].max()) if matched_ids else None,
            "costs": rows, "quantile_vs_baselines": pairs}
