"""Past-only test-state preparation and validation-only policy parameter freeze."""

from __future__ import annotations

import numpy as np
import pandas as pd

from src.simulation.calibration import historical_statistics
from src.simulation.policy_selection import initial_from_past

PARAMETERS = ["candidate_id", "history_days", "safety_multiplier", "order_cover_days", "quantile", "forecast_scale"]


def freeze_selections(selected, paths, scenario):
    """Keep every status, but never offer the cheapest no-demand path as a recommendation."""
    if selected.duplicated(["id", "policy"]).any():
        raise ValueError("Need unique validation selections per series and policy")
    result = selected.reindex(columns=["id", "policy", "status", *PARAMETERS, "unit_fill_rate", "total_cost",
                                       "feasible_candidates", "best_observed_fill"]).copy()
    result = result.rename(columns={"status": "validation_status", "unit_fill_rate": "validation_fill_rate",
                                    "total_cost": "validation_cost"})
    if not result.validation_status.isin(["selected", "no_demand", "no_feasible_candidate"]).all():
        raise ValueError("Unknown validation selection status")
    result["validated_recommendation"] = result.validation_status.eq("selected")
    invalid = ~result.validated_recommendation
    result.loc[invalid, PARAMETERS] = None
    result.loc[invalid, ["validation_fill_rate", "validation_cost"]] = None
    result["validation_demand"] = result.id.map(paths.groupby("id").total_demand.first())
    for name, value in scenario.items():
        result[name] = value
    return result


def annotate_test_state(frozen, data, split, config, unit_values):
    """All quantities are computed from observations ending at valid_end."""
    cutoff = split.valid_end - split.first_day
    if data["demand"].shape[1] != cutoff + 1:
        raise ValueError("Test state accepts only the complete pre-test observation prefix")
    prices = pd.Series(unit_values, index=data["ids"])
    if not np.isfinite(prices).all() or prices.le(0).any():
        raise ValueError("Need positive valuation prices at the last validation day")
    initial = initial_from_past(data["demand"], cutoff, config.lead_time_days, config.initial_history_days,
                                config.initial_cover_days, config.initial_safety_multiplier)
    state = pd.DataFrame({"id": data["ids"], "lead_time_days": config.lead_time_days,
                          "test_initial_stock": initial, "test_unit_value": prices.to_numpy(),
                          "test_initial_on_order": 0, "test_valuation_day": split.valid_end})
    result = frozen.merge(state, on=["id", "lead_time_days"], how="left", validate="many_to_one")
    if result.test_initial_stock.isna().any():
        raise ValueError("Missing past-only state for a frozen series")
    fixed = result.loc[result.validated_recommendation & result.policy.eq("fixed")]
    stats = []
    for window in sorted(fixed.history_days.unique()):
        summary = historical_statistics(data["demand"], np.array([cutoff]), int(window), config.lead_time_days)
        stats.append(pd.DataFrame({"id": data["ids"], "history_days": window,
                                    "mean_lead": summary["mean_lead"][:, 0],
                                    "std_lead": summary["std_lead"][:, 0],
                                    "mean_daily": summary["mean_daily"][:, 0]}))
    result["test_fixed_reorder_point"] = np.nan
    result["test_fixed_order_quantity"] = np.nan
    if stats:
        joined = fixed.merge(pd.concat(stats, ignore_index=True), on=["id", "history_days"], validate="many_to_one")
        joined["r"] = np.ceil(joined.mean_lead + joined.safety_multiplier * joined.std_lead)
        joined["Q"] = np.maximum(1, np.ceil(joined.mean_daily * joined.order_cover_days))
        key = ["scenario_id", "id", "policy"]
        values = joined.set_index(key)[["r", "Q"]].reindex(pd.MultiIndex.from_frame(result[key]))
        result["test_fixed_reorder_point"] = values.r.to_numpy()
        result["test_fixed_order_quantity"] = values.Q.to_numpy()
    return result, state


def audit_freeze(frozen, scenarios, ids):
    keys = ["scenario_id", "id", "policy"]
    expected = pd.MultiIndex.from_product([scenarios.scenario_id, sorted(ids), ["fixed", "historical", "quantile"]], names=keys)
    actual = pd.MultiIndex.from_frame(frozen[keys])
    if actual.has_duplicates or not actual.sort_values().equals(expected.sort_values()):
        raise ValueError("Freeze must retain every scenario, series and policy exactly once")
    scenario_fields = ["lead_time_days", "annual_holding_rate", "fixed_order_cost", "target_fill_rate"]
    joined = frozen.merge(scenarios, on="scenario_id", validate="many_to_one", suffixes=("", "_declared"))
    if any(not joined[name].eq(joined[name + "_declared"]).all() for name in scenario_fields):
        raise ValueError("Frozen scenario metadata disagrees with the declared grid")
    if frozen.groupby(["lead_time_days", "id"])[["test_initial_stock", "test_unit_value"]].nunique(dropna=False).ne(1).any().any():
        raise ValueError("Every policy/scenario of one lead must share its past-only state and value")
    invalid = frozen.loc[~frozen.validated_recommendation]
    if invalid[[*PARAMETERS, "validation_cost", "validation_fill_rate", "test_fixed_reorder_point",
                "test_fixed_order_quantity"]].notna().any().any():
        raise ValueError("Unvalidated configurations must not become test recommendations")
    valid = frozen.loc[frozen.validated_recommendation]
    if valid.candidate_id.isna().any() or not valid.validation_fill_rate.ge(valid.target_fill_rate).all():
        raise ValueError("Every recommendation must meet its frozen target on validation")
    fixed = valid.loc[valid.policy.eq("fixed")]
    if fixed.test_fixed_reorder_point.isna().any() or fixed.test_fixed_order_quantity.isna().any():
        raise ValueError("Fixed test policies need frozen numerical r/Q")
    summary = frozen.groupby(["scenario_id", "policy"], as_index=False).agg(
        n_series=("id", "size"), n_recommended=("validated_recommendation", "sum"))
    counts = frozen.groupby(["scenario_id", "policy", "validation_status"]).size().unstack(fill_value=0)
    for status in ("no_demand", "no_feasible_candidate"):
        summary["n_" + status] = [counts.loc[(r.scenario_id, r.policy), status] if status in counts else 0
                                  for r in summary.itertuples()]
    if not summary.n_series.eq(summary.n_recommended + summary.n_no_demand + summary.n_no_feasible_candidate).all():
        raise ValueError("Freeze coverage counts do not reconcile")
    status = frozen.pivot(index=["scenario_id", "id"], columns="policy", values="validated_recommendation")
    cohorts = status.all(axis=1).rename("common_validation_recommendation").reset_index()
    return summary, cohorts
