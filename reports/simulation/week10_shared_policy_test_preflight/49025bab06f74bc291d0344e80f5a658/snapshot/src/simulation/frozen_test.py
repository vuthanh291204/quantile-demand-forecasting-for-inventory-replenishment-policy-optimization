"""Execute only validation-frozen paths; never select a candidate on test."""

from __future__ import annotations

import numpy as np
import pandas as pd

from src.forecast.inventory_validation import validate_validation_forecasts
from src.forecast.quantile_model import quantile_name
from src.simulation.calibration import historical_statistics
from src.simulation.experiment_freeze import PARAMETERS
from src.simulation.inventory import simulate_inventory
from src.simulation.metrics import evaluate_inventory
from src.simulation.policies import FixedReorderPolicy, SSPolicy

POLICIES = ("fixed", "historical", "quantile")
PATH_KEY = ["lead_time_days", "id", "policy", "candidate_id"]
STATE = ["test_initial_stock", "test_unit_value", "test_initial_on_order", "test_valuation_day",
         "test_fixed_reorder_point", "test_fixed_order_quantity"]
METRICS = ["total_demand", "total_fulfilled", "total_lost_sales", "closing_stock_unit_days", "n_orders",
           "total_ordered", "total_received", "stockout_days", "ending_stock", "ending_on_order"]


def unique_frozen_paths(frozen):
    columns = list(dict.fromkeys([*PATH_KEY, *PARAMETERS, *STATE]))
    selected = frozen.loc[frozen.validated_recommendation, columns].drop_duplicates()
    if selected.duplicated(PATH_KEY).any():
        raise ValueError("One frozen path cannot have conflicting parameters or initial state")
    if selected.test_initial_on_order.ne(0).any() or not selected.policy.isin(POLICIES).all():
        raise ValueError("Only the declared families and empty initial pipeline are supported")
    for name in ("test_initial_stock", "test_unit_value"):
        values = selected[name].to_numpy(float)
        if not np.isfinite(values).all() or (values < 0).any() or (name == "test_unit_value" and (values <= 0).any()):
            raise ValueError("Need finite valid frozen stock and valuation")
        if name == "test_initial_stock" and (values != np.floor(values)).any():
            raise ValueError("Initial inventory must be whole units")
    fixed = selected.loc[selected.policy.eq("fixed")]
    for name, lower in (("test_fixed_reorder_point", 0), ("test_fixed_order_quantity", 1)):
        values = fixed[name].to_numpy(float)
        if not np.isfinite(values).all() or (values < lower).any() or (values != np.floor(values)).any():
            raise ValueError("Fixed r/Q must be frozen nonnegative/positive whole units")
    return selected.reset_index(drop=True)


def forecast_window(split):
    # The existing forecast validator only uses these two scoring boundaries.
    from types import SimpleNamespace
    return SimpleNamespace(train_end=split.valid_end, valid_end=split.last_day)


def build_frozen_levels(frozen, data, split, config, forecasts):
    """Each end-of-day level uses only its past window or causal forecast."""
    paths = unique_frozen_paths(frozen)
    if paths.lead_time_days.nunique() != 1 or not paths.lead_time_days.eq(config.lead_time_days).all():
        raise ValueError("Need exactly one declared lead-time block")
    validate_validation_forecasts(forecasts, data["ids"], forecast_window(split), config.period_days,
                                  config.quantiles, config.model_refit_days)
    first, last = split.valid_end + 1, split.last_day
    origins = np.arange(first, last + 1) - split.first_day
    if data["demand"].shape != (len(data["ids"]), last - split.first_day + 1):
        raise ValueError("Need complete observations through the declared test end only")
    ids = {name: i for i, name in enumerate(data["ids"])}
    histories = {int(w): historical_statistics(data["demand"], origins, int(w), config.lead_time_days)
                 for w in paths.loc[paths.policy.eq("historical"), "history_days"].unique()}
    predicted = forecasts.set_index(["id", "origin_day", "period_days"])
    levels = np.empty((len(paths), len(origins)), dtype=np.int64)
    actions = np.empty_like(levels)
    for i, row in enumerate(paths.itertuples(index=False)):
        si = ids[row.id]
        if row.policy == "fixed":
            levels[i] = row.test_fixed_reorder_point
            actions[i] = row.test_fixed_order_quantity
        elif row.policy == "historical":
            st = histories[int(row.history_days)]
            levels[i] = np.ceil(st["mean_lead"][si] + row.safety_multiplier * st["std_lead"][si]).astype(np.int64)
            actions[i] = levels[i] + np.maximum(1, np.ceil(st["mean_daily"][si] * row.order_cover_days)).astype(np.int64)
        else:
            name = f"{quantile_name(row.quantile)}_sum"
            short = pd.MultiIndex.from_product([[row.id], range(first, last + 1), [config.lead_time_days]])
            long = pd.MultiIndex.from_product([[row.id], range(first, last + 1), [config.lead_time_days + int(row.order_cover_days)]])
            levels[i] = np.ceil(predicted[name].reindex(short).to_numpy(float) * row.forecast_scale).astype(np.int64)
            actions[i] = np.maximum(levels[i] + 1, np.ceil(predicted[name].reindex(long).to_numpy(float)
                                                          * row.forecast_scale)).astype(np.int64)
    if (levels < 0).any() or (actions < 1).any() or (actions[paths.policy.ne("fixed")] <= levels[paths.policy.ne("fixed")]).any():
        raise ValueError("Frozen thresholds must be valid integer inventory levels")
    return paths, levels, actions


def simulate_frozen_paths(paths, levels, actions, data, split, costs):
    """Canonical simulator/metrics, once per unique frozen path, continuous test."""
    if paths.duplicated(PATH_KEY).any() or len(paths) != len(levels) or actions.shape != levels.shape:
        raise ValueError("Need one threshold path for every unique frozen choice")
    first, last = split.valid_end + 1, split.last_day
    begin, end = first - split.first_day, last - split.first_day + 1
    if levels.shape[1:] != (last - first + 1,):
        raise ValueError("Frozen levels must cover the entire test continuously")
    ids = {name: i for i, name in enumerate(data["ids"])}
    closed = data["closed"][begin:end]
    rows, ledgers = [], []
    for i, row in enumerate(paths.itertuples(index=False)):
        si = ids[row.id]

        def policy(state, n=i, fixed=row.policy == "fixed"):
            t = state.day - first
            if closed[t]:
                return 0
            rule = FixedReorderPolicy(int(levels[n, t]), int(actions[n, t])) if fixed else SSPolicy(
                int(levels[n, t]), int(actions[n, t]))
            return rule(state)

        simulation = simulate_inventory(data["demand"][si, begin:end], initial_stock=int(row.test_initial_stock),
            lead_time_days=int(row.lead_time_days), start_day=first, policy=policy)
        meta = {name: getattr(row, name) for name in PATH_KEY}
        daily = simulation.daily.assign(**meta, date=data["dates"][begin:end], is_closed=closed,
            reorder_point=levels[i], action_level=actions[i])
        score = evaluate_inventory(daily, unit_value=float(row.test_unit_value), cost_config=costs, target_fill_rate=.95)
        rows.append({**meta, **{name: score.summary[name] for name in METRICS if name != "total_received"},
                     "total_received": int(daily.received.sum()), "unit_value": row.test_unit_value})
        if sum(simulation.pending_orders.values()) != score.summary["ending_on_order"]:
            raise ValueError("End-of-test pending deliveries do not reconcile")
        ledgers.append(daily)
    return pd.DataFrame(rows), pd.concat(ledgers, ignore_index=True) if ledgers else pd.DataFrame()


def attach_frozen_results(frozen, outcomes, cohorts, days_per_year):
    """Keep refused recommendations and later failures, without test reselection."""
    if outcomes.duplicated(PATH_KEY).any():
        raise ValueError("Test outcomes must be unique frozen paths")
    expected = pd.MultiIndex.from_frame(unique_frozen_paths(frozen)[PATH_KEY])
    actual = pd.MultiIndex.from_frame(outcomes[PATH_KEY])
    if not actual.sort_values().equals(expected.sort_values()):
        raise ValueError("Test must evaluate exactly the selected validation paths, no extra candidates")
    expected_cohort = frozen.groupby(["scenario_id", "id"]).validated_recommendation.all().sort_index()
    actual_cohort = cohorts.set_index(["scenario_id", "id"]).common_validation_recommendation.sort_index()
    if not expected_cohort.index.equals(actual_cohort.index) or not np.array_equal(expected_cohort, actual_cohort):
        raise ValueError("Comparison cohort must be the full intersection of validation recommendations")
    result = frozen.merge(outcomes, on=PATH_KEY, how="left", validate="many_to_one")
    selected = result.validated_recommendation
    if result.loc[selected, METRICS].isna().any().any() or result.loc[~selected, METRICS].notna().any().any():
        raise ValueError("Missing selected test outcomes or invented outcomes for refused recommendations")
    if not result.loc[selected, "unit_value"].eq(result.loc[selected, "test_unit_value"]).all():
        raise ValueError("Test valuation must stay at the frozen past-only value")
    result["holding_cost"] = result.closing_stock_unit_days * (result.test_unit_value * result.annual_holding_rate / days_per_year)
    result["ordering_cost"] = result.n_orders * result.fixed_order_cost
    result["total_cost"] = result.holding_cost + result.ordering_cost
    result["unit_fill_rate"] = result.total_fulfilled / result.total_demand.replace(0, np.nan)
    result["evaluation_status"] = np.select([~selected, result.total_demand.eq(0), result.unit_fill_rate.ge(result.target_fill_rate)],
        ["no_recommendation", "no_demand", "target_met"], default="target_missed")
    result["target_met"] = pd.Series(pd.NA, index=result.index, dtype="boolean")
    known = selected & result.total_demand.gt(0)
    result.loc[known, "target_met"] = result.loc[known, "unit_fill_rate"].ge(result.loc[known, "target_fill_rate"])
    result = result.merge(cohorts, on=["scenario_id", "id"], how="left", validate="many_to_one")
    if result.common_validation_recommendation.isna().any():
        raise ValueError("Missing validation-defined comparison cohort")
    common = result.loc[result.common_validation_recommendation]
    groups = common.groupby(["scenario_id", "id"])
    if not groups.size().eq(3).all() or groups.total_demand.nunique().ne(1).any():
        raise ValueError("Common comparison must have three policies sharing demand")
    equal = groups.total_fulfilled.nunique().eq(1) & groups.total_demand.first().gt(0)
    passive = equal.rename("passive_equal_fulfilled_positive_demand").reset_index()
    result = result.merge(passive, on=["scenario_id", "id"], how="left", validate="many_to_one")
    result["passive_equal_fulfilled_positive_demand"] = result.passive_equal_fulfilled_positive_demand.eq(True)
    return result


def summarize_frozen_test(evaluated):
    summaries, pairs = [], []
    for sid, scenario in evaluated.groupby("scenario_id", sort=True):
        meta = {name: scenario[name].iloc[0] for name in
                ("scenario_id", "lead_time_days", "annual_holding_rate", "fixed_order_cost", "target_fill_rate")}
        for cohort in ("own_validation_recommended", "common_validation_recommendation", "passive_equal_fulfilled_positive_demand"):
            mask = scenario.validated_recommendation if cohort == "own_validation_recommended" else scenario[cohort]
            selected = scenario.loc[mask]
            stats = {}
            for policy in POLICIES:
                block = selected.loc[selected.policy.eq(policy)]
                all_rows = scenario.loc[scenario.policy.eq(policy)]
                demand = float(block.total_demand.sum())
                stats[policy] = {"policy": policy, "n_series": len(block), "n_all_series": len(all_rows),
                    "n_recommended": int(all_rows.validated_recommendation.sum()),
                    **{f"n_{state}": int(block.evaluation_status.eq(state).sum()) for state in ("no_demand", "target_met", "target_missed")},
                    "n_no_validation_demand": int(all_rows.validation_status.eq("no_demand").sum()),
                    "n_no_feasible_validation_candidate": int(all_rows.validation_status.eq("no_feasible_candidate").sum()),
                    **{name: float(block[name].sum()) if len(block) else None for name in
                       (*METRICS, "holding_cost", "ordering_cost", "total_cost")},
                    "macro_fill": float(block.unit_fill_rate.mean()) if block.unit_fill_rate.notna().any() else None,
                    "pooled_fill": float(block.total_fulfilled.sum() / demand) if demand else None}
                summaries.append({**meta, "cohort": cohort, **stats[policy]})
            if cohort == "own_validation_recommended":
                continue  # Different recommendation sets cannot support a cost comparison.
            for baseline in ("fixed", "historical"):
                q, b = stats["quantile"], stats[baseline]
                qp = selected.loc[selected.policy.eq("quantile")].set_index("id")
                bp = selected.loc[selected.policy.eq(baseline)].set_index("id").reindex(qp.index)
                delta = qp.total_cost - bp.total_cost
                pairs.append({**meta, "cohort": cohort, "baseline": baseline, "n_series": len(qp),
                    "quantile_cost": q["total_cost"], "baseline_cost": b["total_cost"],
                    "cost_difference": q["total_cost"] - b["total_cost"] if len(qp) else None,
                    "cost_difference_pct": (q["total_cost"] / b["total_cost"] - 1) * 100 if len(qp) and b["total_cost"] else None,
                    "macro_fill_difference": q["macro_fill"] - b["macro_fill"] if q["macro_fill"] is not None and b["macro_fill"] is not None else None,
                    "pooled_fill_difference": q["pooled_fill"] - b["pooled_fill"] if q["pooled_fill"] is not None and b["pooled_fill"] is not None else None,
                    "quantile_cheaper": int(delta.lt(0).sum()), "tied": int(delta.eq(0).sum()), "quantile_costlier": int(delta.gt(0).sum())})
    return pd.DataFrame(summaries), pd.DataFrame(pairs)
