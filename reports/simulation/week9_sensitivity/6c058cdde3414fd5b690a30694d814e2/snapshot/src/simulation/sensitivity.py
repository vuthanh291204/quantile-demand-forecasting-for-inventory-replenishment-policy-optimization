"""Scenario repricing and cost-independent service windows for validation.

The existing week 8 matcher defines each admissible service window. Costs
only choose a candidate inside that window; they never change its anchor.
"""

from __future__ import annotations

from dataclasses import replace
from itertools import product

import numpy as np
import pandas as pd

from src.simulation.holding_cost import _nonnegative_finite
from src.simulation.inventory import simulate_inventory
from src.simulation.metrics import evaluate_inventory
from src.simulation.policies import FixedReorderPolicy, SSPolicy
from src.simulation.service_matching import (
    match_service_candidates,
    summarize_matches,
    validate_matching_candidates,
)

SCENARIO_COLUMNS = ["scenario_id", "lead_time_days", "annual_holding_rate",
                    "fixed_order_cost", "target_fill_rate"]
PATH_KEY = ["id", "policy", "candidate_id"]


def scenario_grid(config):
    rows = [{"scenario_id": f"scenario_{i:03d}", "lead_time_days": lead,
             "annual_holding_rate": rate, "fixed_order_cost": fee, "target_fill_rate": target}
            for i, (lead, rate, fee, target) in enumerate(product(
                config.lead_time_days, config.annual_holding_rates,
                config.fixed_order_costs, config.target_fill_rates,
            ))]
    return pd.DataFrame(rows, columns=SCENARIO_COLUMNS)


def reprice_candidates(paths, costs):
    """Reprice ALL paths using integer stock-unit-days and positive-order counts."""
    frame = paths.copy(deep=True)
    for name in ("closing_stock_unit_days", "n_orders"):
        values = frame[name].to_numpy(float)
        if not np.isfinite(values).all() or (values < 0).any() or (values != np.floor(values)).any():
            raise ValueError(f"{name} must contain nonnegative whole-unit counts")
    prices = frame["unit_value"].to_numpy(float)
    if not np.isfinite(prices).all() or (prices <= 0).any():
        raise ValueError("Need finite positive origin unit values")
    # Match candidate_results' arithmetic order, including exact cost ties.
    coefficient = prices * costs.holding.annual_holding_rate / costs.holding.days_per_year
    frame["holding_cost"] = frame["closing_stock_unit_days"] * coefficient
    frame["ordering_cost"] = frame["n_orders"] * costs.fixed_order_cost
    frame["total_cost"] = frame["holding_cost"] + frame["ordering_cost"]
    frame["cost_scope"] = "holding_only" if costs.fixed_order_cost == 0 else "holding_plus_ordering"
    validate_matching_candidates(frame)
    return frame


def select_in_service_windows(candidates, template, statuses):
    """Reuse unchanged fulfilled-unit windows; reselect after each cost change.

    Templates MUST come from the same paths/target/tolerance. The batch creates
    them once per lead and verifies this shortcut against the original matcher
    in tests. No feasibility or service constraint depends on costs.
    """
    # total_demand is known even when no candidate is selected, including D=0.
    meta_columns = [c for c in template if c not in candidates or c in ("id", "policy", "total_demand")]
    metadata = template[meta_columns]
    bounds = statuses[["id", "match_status", "upper_fulfilled", "minimum_fulfilled", "allowed_gap_units"]]
    pool = candidates.merge(bounds, on="id", validate="many_to_one")
    lower = np.maximum(pool["minimum_fulfilled"], pool["upper_fulfilled"] - pool["allowed_gap_units"])
    pool = pool.loc[pool["match_status"].eq("matched")
                    & pool["total_fulfilled"].ge(lower)
                    & pool["total_fulfilled"].le(pool["upper_fulfilled"])]
    winners = pool.sort_values(["total_cost", "total_fulfilled", "n_orders", "candidate_id"])
    winners = winners.drop_duplicates(["id", "policy"])[list(candidates.columns)].drop(columns="total_demand")
    result = metadata.merge(winners, on=["id", "policy"], how="left", validate="one_to_one")
    result = result.reindex(columns=template.columns)
    matched = result["match_status"].eq("matched")
    if result.loc[matched, "candidate_id"].isna().any():
        raise RuntimeError("An existing service window lost a policy candidate")
    return result


def evaluate_lead_scenarios(paths, scenarios, tolerances, base_costs, progress=None):
    """Return full matched choices/statuses; keep failed and no-demand series."""
    if scenarios.empty or scenarios["lead_time_days"].nunique() != 1:
        raise ValueError("Evaluate one nonempty lead-time block at a time")
    validate_matching_candidates(paths)
    templates = {(target, tolerance): match_service_candidates(paths, target=target, tolerance=tolerance)
                 for target in sorted(scenarios["target_fill_rate"].unique()) for tolerance in tolerances}
    choices, states = [], []
    for (rate, fee), block in scenarios.groupby(["annual_holding_rate", "fixed_order_cost"], sort=True):
        costs = replace(base_costs, holding=replace(base_costs.holding, annual_holding_rate=float(rate)),
                        fixed_order_cost=float(fee))
        candidates = reprice_candidates(paths, costs)
        for scenario in block.to_dict("records"):
            if progress:
                progress(scenario)
            for tolerance in tolerances:
                template, status = templates[(scenario["target_fill_rate"], tolerance)]
                selected = select_in_service_windows(candidates, template, status)
                # The template metadata already includes target_fill_rate.
                metadata = {k: v for k, v in scenario.items() if k != "target_fill_rate"}
                choices.append(selected.assign(**metadata))
                states.append(status.assign(**metadata))
    return pd.concat(choices, ignore_index=True), pd.concat(states, ignore_index=True)


def summarize_scenarios(choices, statuses, scenarios, tolerances, base_scenario_id):
    """Own/exact cohorts and pairwise intersections with the original base case.

    A shared cohort across scenarios does not imply equal attained service
    across scenarios. Within each scenario the week 8 constraint still holds.
    """
    costs, pairs, coverage, intersections = [], [], [], []
    blocks = {}
    for scenario in scenarios.to_dict("records"):
        sid = scenario["scenario_id"]
        exact_ids = set(statuses.loc[statuses.scenario_id.eq(sid) & statuses.matching_tolerance.eq(0)
                                    & statuses.match_status.eq("matched"), "id"])
        for tolerance in tolerances:
            sel = choices.loc[choices.scenario_id.eq(sid) & choices.matching_tolerance.eq(tolerance)]
            status = statuses.loc[statuses.scenario_id.eq(sid) & statuses.matching_tolerance.eq(tolerance)]
            blocks[sid, tolerance] = sel, status
            own = summarize_matches(sel, status)
            metadata = {**scenario, "matching_tolerance": tolerance}
            coverage.extend({**metadata, "match_status": name, "n_series": count,
                             "n_series_total": len(status)} for name, count in own["statuses"].items())
            populations = [("matched_cohort", own)]
            if tolerance:
                populations.append(("on_exact_cohort", summarize_matches(sel, status, cohort=exact_ids)))
            for population, summary in populations:
                common = {**metadata, "population": population,
                          "max_gap_percentage_points": summary["max_gap_percentage_points"]}
                costs.extend({**common, **row} for row in summary["costs"])
                pairs.extend({**common, **row} for row in summary["quantile_vs_baselines"])
    evaluated_settings = scenarios.set_index("scenario_id").to_dict("index")
    for scenario in scenarios.to_dict("records"):
        for tolerance in tolerances:
            selected, status = blocks[scenario["scenario_id"], tolerance]
            base_selected, base_status = blocks[base_scenario_id, tolerance]
            ids = set(status.loc[status.match_status.eq("matched"), "id"]) & set(
                base_status.loc[base_status.match_status.eq("matched"), "id"])
            for side, sel, state in (("scenario", selected, status), ("base", base_selected, base_status)):
                summary = summarize_matches(sel, state, cohort=ids)
                evaluated_id = scenario["scenario_id"] if side == "scenario" else base_scenario_id
                evaluated = {f"evaluated_{name}": value for name, value in evaluated_settings[evaluated_id].items()}
                intersections.extend({**scenario, "matching_tolerance": tolerance,
                                      "reference_scenario_id": base_scenario_id, "side": side,
                                      "evaluated_scenario_id": evaluated_id, **evaluated,
                                      **row} for row in summary["costs"])
    return {"cost_summary.csv": pd.DataFrame(costs), "paired_summary.csv": pd.DataFrame(pairs),
            "coverage.csv": pd.DataFrame(coverage), "base_intersections.csv": pd.DataFrame(intersections)}


def audit_holding_rescaling(choices, statuses, scenarios, *, base_rate):
    """Zero-fee scaling must leave matched candidates, statuses and service fixed."""
    _nonnegative_finite(base_rate, "base_rate")
    zero = scenarios.loc[scenarios.fixed_order_cost.eq(0)]
    rows = []
    key = ["id", "policy", "matching_tolerance"]
    for (lead, target), block in zero.groupby(["lead_time_days", "target_fill_rate"], sort=True):
        reference = block.loc[block.annual_holding_rate.eq(base_rate)]
        if len(reference) != 1:
            raise ValueError("Need one base holding rate in every zero-fee lead/target block")
        sid = reference.scenario_id.iloc[0]
        base = choices.loc[choices.scenario_id.eq(sid)].sort_values(key).reset_index(drop=True)
        for row in block.to_dict("records"):
            other = choices.loc[choices.scenario_id.eq(row["scenario_id"])].sort_values(key).reset_index(drop=True)
            pd.testing.assert_frame_equal(
                base[key + ["match_status", "candidate_id", "total_fulfilled", "total_demand"]],
                other[key + ["match_status", "candidate_id", "total_fulfilled", "total_demand"]],
                check_dtype=False, check_exact=True,
            )
            expected = base.total_cost.to_numpy(float) * row["annual_holding_rate"] / base_rate
            if not np.allclose(other.total_cost.to_numpy(float), expected, equal_nan=True, rtol=1e-12, atol=1e-12):
                raise RuntimeError("Zero-fee holding-rate rescaling audit failed")
            base_status = statuses.loc[statuses.scenario_id.eq(sid)].sort_values(["id", "matching_tolerance"])
            other_status = statuses.loc[statuses.scenario_id.eq(row["scenario_id"])].sort_values(["id", "matching_tolerance"])
            if base_status.match_status.tolist() != other_status.match_status.tolist():
                raise RuntimeError("Holding rescaling changed cohort status")
            rows.append({**row, "reference_scenario_id": sid, "passed": True})
    return pd.DataFrame(rows)


def replay_unique_choices(choices, paths, *, data, split, config, levels, actions, initial, costs):
    """Yield each selected path once, verified with the original simulator/metrics.

    Replay uses the SAME causal thresholds as the batch. Threshold generation
    is checked separately against scalar historical/quantile policies in tests.
    Ledgers omit monetary columns: their paths are reused at several costs.
    """
    selected = choices.loc[choices.match_status.eq("matched"), PATH_KEY].drop_duplicates()
    selected = selected.merge(paths, on=PATH_KEY, validate="one_to_one").sort_values(PATH_KEY)
    first = split.train_end + 1
    offset = first - split.first_day
    closed = data["closed"][offset:]
    closed_days = frozenset((np.flatnonzero(closed) + first).tolist())
    index = {series: i for i, series in enumerate(data["ids"])}
    for row in selected.to_dict("records"):
        ci, si = int(row["candidate_index"]), index[row["id"]]
        if row["policy"] == "fixed":
            policy = FixedReorderPolicy(int(levels[ci, si, 0]), int(actions[ci, si, 0]), closed_days)
        else:
            def policy(state, c=ci, s=si):
                if state.day in closed_days:
                    return 0
                day = state.day - first
                return SSPolicy(int(levels[c, s, day]), int(actions[c, s, day]))(state)
        simulation = simulate_inventory(data["demand"][si, offset:], initial_stock=int(initial[si]),
                                        lead_time_days=config.lead_time_days, start_day=first, policy=policy)
        daily = simulation.daily.assign(id=row["id"], date=data["dates"][offset:], is_closed=closed)
        evaluation = evaluate_inventory(daily, unit_value=float(data["prices"][si]),
                                        cost_config=costs, target_fill_rate=0.95)
        quantities = ("total_demand", "total_fulfilled", "total_lost_sales", "closing_stock_unit_days",
                      "n_orders", "total_ordered", "stockout_days", "ending_stock", "ending_on_order")
        if any(evaluation.summary[name] != int(row[name]) for name in quantities):
            raise RuntimeError(f"Canonical replay mismatch: {row['id']} {row['candidate_id']}")
        if (simulation.daily.received.sum() != row["total_received"]
                or not np.isclose(evaluation.summary["total_cost"], row["total_cost"], rtol=1e-12, atol=1e-12)):
            raise RuntimeError("Canonical replay receipts or costs disagree")
        yield daily.assign(policy=row["policy"], candidate_id=row["candidate_id"],
                           reorder_point=levels[ci, si], action_level=actions[ci, si]), {
            **{name: row[name] for name in PATH_KEY}, "verified": True,
        }
