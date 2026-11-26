"""Account for validation cost differences and inspect archived decisions.

Accounting identities explain WHERE modelled cost differences come from;
they do not establish why a forecasting model or a policy learned badly.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from src.forecast.quantile_model import quantile_name
from src.simulation.holding_cost import HoldingCostConfig
from src.simulation.metrics import InventoryCostConfig, evaluate_inventory

KEY = ["scenario_id", "matching_tolerance", "id"]
PARAMS = ["lead_time_days", "annual_holding_rate", "fixed_order_cost", "target_fill_rate"]
FIELDS = ["candidate_id", "initial_stock", "unit_value", "total_demand", "total_fulfilled", "unit_fill_rate",
          "closing_stock_unit_days", "n_orders", "total_ordered", "ending_stock", "ending_on_order", "stockout_days",
          "holding_cost", "ordering_cost", "total_cost", "n_calendar_days", "order_cover_days", "quantile",
          "forecast_scale", "history_days", "safety_multiplier"]
DRIVERS = {
    "higher_holding": "Chi phí giữ hàng cao hơn",
    "holding_exceeds_order_savings": "Giữ hàng tăng nhiều hơn phần tiết kiệm số lần đặt",
    "higher_ordering": "Chi phí số lần đặt cao hơn",
    "ordering_exceeds_holding_savings": "Phí đặt tăng nhiều hơn phần tiết kiệm giữ hàng",
    "both_components_higher": "Cả giữ hàng và phí đặt đều cao hơn",
    "arithmetic_boundary": "Chênh sát biên số học; đọc số chưa làm tròn",
    "not_costlier": "Không thuộc ca tốn chi phí hơn",
}


def paired_decomposition(choices, days_per_year):
    matched = choices.loc[choices.match_status.eq("matched")]
    if matched.duplicated([*KEY, "policy"]).any():
        raise ValueError("Duplicate matched policy keys")
    q = matched.loc[matched.policy.eq("quantile"), KEY + PARAMS + FIELDS].rename(columns={n: "q_" + n for n in FIELDS})
    pairs = []
    for baseline in ("fixed", "historical"):
        b = matched.loc[matched.policy.eq(baseline), KEY + FIELDS].rename(columns={n: "b_" + n for n in FIELDS})
        frame = q.merge(b, on=KEY, validate="one_to_one", how="outer", indicator=True)
        if not frame["_merge"].eq("both").all():
            raise ValueError("Each matched series must have a quantile and baseline path")
        frame = frame.drop(columns="_merge")
        for name in ("total_demand", "unit_value", "initial_stock", "n_calendar_days"):
            if not frame["q_" + name].eq(frame["b_" + name]).all():
                raise ValueError(f"Pairs must share {name}")
        if not frame.loc[frame.matching_tolerance.eq(0), "q_total_fulfilled"].eq(
                frame.loc[frame.matching_tolerance.eq(0), "b_total_fulfilled"]).all():
            raise ValueError("Primary pairs must have exactly equal fulfilled units")
        frame["baseline_policy"] = baseline
        frame["holding_change_usd"] = frame.q_holding_cost - frame.b_holding_cost
        frame["ordering_change_usd"] = frame.q_ordering_cost - frame.b_ordering_cost
        frame["cost_change_usd"] = frame.q_total_cost - frame.b_total_cost
        frame["stock_unit_days_change"] = frame.q_closing_stock_unit_days - frame.b_closing_stock_unit_days
        frame["order_count_change"] = frame.q_n_orders - frame.b_n_orders
        expected_holding = frame.stock_unit_days_change * (frame.q_unit_value * frame.annual_holding_rate / days_per_year)
        expected_ordering = frame.order_count_change * frame.fixed_order_cost
        for name, expected in (("holding_change_usd", expected_holding), ("ordering_change_usd", expected_ordering),
                               ("cost_change_usd", frame.holding_change_usd + frame.ordering_change_usd)):
            if not np.allclose(frame[name], expected, rtol=1e-12, atol=1e-12):
                raise ValueError("Cost decomposition disagrees with archived inventory quantities")
        frame["identity_residual_usd"] = frame.cost_change_usd - frame.holding_change_usd - frame.ordering_change_usd
        frame["cost_result"] = np.select([frame.cost_change_usd.gt(0), frame.cost_change_usd.lt(0)],
                                         ["more_expensive", "cheaper"], default="equal")
        h, o = frame.holding_change_usd, frame.ordering_change_usd
        frame["accounting_driver"] = np.select(
            [h.gt(0) & o.gt(0), h.gt(0) & o.eq(0), h.gt(0) & o.lt(0), o.gt(0) & h.eq(0), o.gt(0) & h.lt(0)],
            ["both_components_higher", "higher_holding", "holding_exceeds_order_savings", "higher_ordering",
             "ordering_exceeds_holding_savings"], default="arithmetic_boundary")
        frame.loc[frame.cost_result.ne("more_expensive"), "accounting_driver"] = "not_costlier"
        pairs.append(frame)
    return pd.concat(pairs, ignore_index=True)


def summarize_decomposition(pairs, archived):
    rows, drivers = [], []
    group = ["scenario_id", "matching_tolerance", "baseline_policy"]
    # Reindex onto archived groups to retain scenarios with no comparable series.
    for row in archived.loc[archived.population.eq("matched_cohort")].to_dict("records"):
        block = pairs.loc[pairs.scenario_id.eq(row["scenario_id"])
                          & pairs.matching_tolerance.eq(row["matching_tolerance"])
                          & pairs.baseline_policy.eq(row["baseline_policy"])]
        n = len(block)
        counts = {name: int(block.cost_result.eq(name).sum()) for name in ("cheaper", "equal", "more_expensive")}
        if (n != row["n_series"] or counts["cheaper"] != row["quantile_cheaper"]
                or counts["equal"] != row["equal_cost"] or counts["more_expensive"] != row["quantile_more_expensive"]):
            raise ValueError("Paired cost-result counts differ from the archived summary")
        delta = float(block.cost_change_usd.sum()) if n else None
        if n and not np.isclose(delta, row["sum_cost_change_usd"], rtol=1e-12, atol=1e-12):
            raise ValueError("Paired cost deltas differ from the archived summary")
        base_cost = float(block.b_total_cost.sum()) if n else None
        relative = delta / base_cost if base_cost else None
        if n and base_cost and not np.isclose(relative, row["relative_sum_cost_change"], rtol=1e-12, atol=1e-12):
            raise ValueError("Relative cost difference disagrees with the source")
        record = {k: row[k] for k in (*group, *PARAMS)}
        rows.append({**record, "n_series": n, **{f"n_{name}": count for name, count in counts.items()},
                     "holding_change_usd": float(block.holding_change_usd.sum()) if n else None,
                     "ordering_change_usd": float(block.ordering_change_usd.sum()) if n else None,
                     "cost_change_usd": delta, "relative_cost_change": relative})
        drivers.extend({**record, "accounting_driver": driver, "n_costlier_series": int(
            (block.cost_result.eq("more_expensive") & block.accounting_driver.eq(driver)).sum())}
            for driver in DRIVERS if driver != "not_costlier")
    return pd.DataFrame(rows), pd.DataFrame(drivers)


def select_diagnostic_cases(pairs, rules, scenario_ids=None):
    cases, skipped = [], []
    names = [rule["name"] for rule in rules]
    if len(names) != len(set(names)) or any(not n or not n.replace("_", "").isalnum() for n in names):
        raise ValueError("Case names must be unique safe identifiers")
    for rule in rules:
        if rule["baseline"] not in ("fixed", "historical") or rule["direction"] not in ("more_expensive", "cheaper"):
            raise ValueError("Unsupported diagnostic baseline/direction")
        if rule["scenario_id"] not in set(pairs.scenario_id if scenario_ids is None else scenario_ids):
            raise ValueError("Unknown scenario in case rule")
        pool = pairs.loc[pairs.scenario_id.eq(rule["scenario_id"]) & pairs.matching_tolerance.eq(0)
                         & pairs.baseline_policy.eq(rule["baseline"]) & pairs.cost_result.eq(rule["direction"])].copy()
        if pool.empty:
            skipped.append({**rule, "status": "no_pair_in_declared_direction"})
            continue
        pool["absolute_change"] = pool.cost_change_usd.abs()
        chosen = pool.sort_values(["absolute_change", "id"], ascending=[False, True]).iloc[0].drop("absolute_change").to_dict()
        cases.append({"case_name": rule["name"], "selection_rule": "posthoc_largest_absolute_USD_change_then_series_id", **chosen})
    return pd.DataFrame(cases), skipped


def inspect_case(case, daily, forecasts, protocol):
    """Score saved ledgers and inspect their decision arithmetic; no replay/fit."""
    costs = InventoryCostConfig(HoldingCostConfig(float(case["annual_holding_rate"]),
                                                 protocol["costs"]["holding"]["days_per_year"]),
                                float(case["fixed_order_cost"]))
    lead = int(case["lead_time_days"])
    first, last = protocol["split"]["train_end"] + 1, protocol["split"]["valid_end"]
    frames, evaluations = {}, {}
    for prefix, policy in (("q", "quantile"), ("b", case["baseline_policy"])):
        frame = daily.loc[daily.id.eq(case["id"]) & daily.policy.eq(policy)
                          & daily.candidate_id.eq(case[f"{prefix}_candidate_id"])].sort_values("day").copy()
        if frame.day.tolist() != list(range(first, last + 1)):
            raise ValueError("Need the complete archived validation ledger for each diagnostic path")
        if frame.opening_stock.iloc[0] != case[f"{prefix}_initial_stock"]:
            raise ValueError("Diagnostic initial stock differs from the selected path")
        evaluated = evaluate_inventory(frame, unit_value=case[f"{prefix}_unit_value"], cost_config=costs,
                                       target_fill_rate=case["target_fill_rate"])
        for metric in ("total_demand", "total_fulfilled", "closing_stock_unit_days", "n_orders", "total_ordered",
                       "ending_stock", "ending_on_order", "stockout_days", "total_cost"):
            if not np.isclose(evaluated.summary[metric], case[f"{prefix}_{metric}"], rtol=1e-12, atol=1e-12):
                raise ValueError(f"Diagnostic ledger does not match its selected candidate: {metric}")
        # Position in the ledger is AFTER the order; reconstruct the policy input.
        ip = frame.inventory_position - frame.order_placed
        expected = np.where(ip <= frame.reorder_point,
                            frame.action_level if policy == "fixed" else frame.action_level - ip, 0)
        expected = np.where(frame.is_closed, 0, expected)
        if not np.array_equal(expected, frame.order_placed):
            raise ValueError("Archived order does not follow its recorded r/Q or s/S rule")
        frames[prefix] = evaluated.daily
        evaluations[prefix] = evaluated.summary
    q, b = frames["q"], frames["b"]
    if not np.array_equal(q.demand, b.demand) or not np.array_equal(q.day, b.day):
        raise ValueError("Diagnostic paths must share calendar and demand")
    paired = q[["day", "date", "demand"]].reset_index(drop=True)
    for prefix, frame in frames.items():
        for name in ("closing_stock", "order_placed", "lost_sales", "holding_cost", "ordering_cost",
                     "total_cost", "reorder_point", "action_level", "inventory_position"):
            paired[f"{prefix}_{name}"] = frame[name].to_numpy()
    paired["holding_change_usd"] = paired.q_holding_cost - paired.b_holding_cost
    paired["ordering_change_usd"] = paired.q_ordering_cost - paired.b_ordering_cost
    paired["cost_change_usd"] = paired.q_total_cost - paired.b_total_cost
    if not np.isclose(paired.cost_change_usd.sum(), case["cost_change_usd"], rtol=1e-12, atol=1e-12):
        raise ValueError("Daily diagnostic cost changes fail the whole-period identity")
    ids = forecasts.loc[forecasts.id.eq(case["id"])]
    period_long = lead + int(case["q_order_cover_days"])
    name = quantile_name(float(case["q_quantile"])) + "_sum"
    scale = float(case["q_forecast_scale"])
    cumulative = np.r_[0, paired.demand.to_numpy().cumsum()]
    forecast_rows = []
    for period in (lead, period_long):
        block = ids.loc[ids.period_days.eq(period)].sort_values("origin_day")
        if (block.origin_day.tolist() != list(range(first, last + 1))
                or not block.end_day.eq(block.origin_day + period).all()
                or block.fit_end_day.gt(block.origin_day).any()):
            raise ValueError("Forecast origin/period/cutoff disagrees with the saved diagnostic decisions")
        for row in block.to_dict("records"):
            end = row["origin_day"] + period
            actual = int(cumulative[end - first + 1] - cumulative[row["origin_day"] - first + 1]) if end <= last else None
            forecast_rows.append({"case_name": case["case_name"], "origin_day": row["origin_day"],
                                  "fit_end_day": row["fit_end_day"], "period_days": period, "end_day": end,
                                  "nominal_quantile_sum": row[name], "scaled_level": row[name] * scale,
                                  "actual_future_sum": actual, "label_available_in_validation": end <= last})
    forecast_table = pd.DataFrame(forecast_rows)
    short = forecast_table.loc[forecast_table.period_days.eq(lead)].scaled_level.to_numpy()
    longer = forecast_table.loc[forecast_table.period_days.eq(period_long)].scaled_level.to_numpy()
    if not np.array_equal(np.ceil(short), q.reorder_point) or not np.array_equal(
            np.maximum(np.ceil(short) + 1, np.ceil(longer)), q.action_level):
        raise ValueError("Quantile thresholds disagree with origin-specific cumulative forecasts")
    positive = paired.loc[paired.q_order_placed.gt(0)]
    selected = (positive if len(positive) else paired).sort_values(["q_order_placed", "day"], ascending=[False, True]).iloc[0]
    ip = int(selected.q_inventory_position - selected.q_order_placed)
    explanation = {"case_name": case["case_name"], "decision_day": int(selected.day),
                   "inventory_position_before_order": ip, "s": int(selected.q_reorder_point),
                   "S": int(selected.q_action_level), "order_quantity": int(selected.q_order_placed),
                   "arrival_day": int(selected.day) + lead,
                   "q_mean_closing_stock": evaluations["q"]["mean_closing_stock"],
                   "b_mean_closing_stock": evaluations["b"]["mean_closing_stock"],
                   "q_n_orders": evaluations["q"]["n_orders"], "b_n_orders": evaluations["b"]["n_orders"],
                   "n_calendar_days": len(paired), "zero_demand_days": int(paired.demand.eq(0).sum()),
                   "zero_demand_fraction": float(paired.demand.eq(0).mean()),
                   "q_total_lost_sales": evaluations["q"]["total_lost_sales"],
                   "b_total_lost_sales": evaluations["b"]["total_lost_sales"],
                   "q_stockout_days": evaluations["q"]["stockout_days"], "b_stockout_days": evaluations["b"]["stockout_days"],
                   "long_period_days": period_long,
                   "n_unscored_future_totals": int((~forecast_table.label_available_in_validation).sum()),
                   "test_labels_used": False, "case_uses_validation_outcomes": True,
                   "policy_decisions_use_future_labels": False, "selection_scope": "retrospective_diagnostic_case"}
    return paired, forecast_table, explanation
