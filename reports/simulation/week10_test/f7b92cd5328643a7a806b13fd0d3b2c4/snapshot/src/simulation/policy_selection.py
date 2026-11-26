"""Choose only from past episode outcomes; evaluate frozen choices separately."""

from __future__ import annotations

import numpy as np
import pandas as pd

from src.simulation.calibration import choose_candidates, historical_statistics

METHODS = ("fixed", "historical", "quantile", "combined")


def initial_from_past(demand, cutoff_index, lead, history_days=56, cover_days=7, safety=2.):
    # Slice before computing statistics so later labels cannot affect initialization.
    past = np.asarray(demand)[:, :cutoff_index + 1]
    stats = historical_statistics(past, np.array([cutoff_index]), history_days, lead)
    return np.ceil(stats["mean_daily"][:, 0] * (lead + cover_days) + safety * stats["std_lead"][:, 0]).astype(np.int64)


def select_from_past(candidates, target):
    if candidates.duplicated(["id", "candidate_id"]).any():
        raise ValueError("Need unique calibration candidate outcomes")
    if set(candidates.policy) != set(METHODS[:-1]):
        raise ValueError("Need all three policy families in calibration")
    selected = choose_candidates(candidates, target)
    combined = choose_candidates(candidates.assign(policy="combined"), target)
    rows = pd.concat([selected, combined], ignore_index=True)
    family = candidates.drop_duplicates("candidate_id").set_index("candidate_id").policy
    demand = candidates.groupby("id").total_demand.first()
    result = rows[["id", "policy", "candidate_id", "status", "unit_fill_rate", "total_cost", "feasible_candidates"]].rename(
        columns={"policy": "method", "status": "calibration_status", "unit_fill_rate": "calibration_fill_rate",
                 "total_cost": "calibration_cost"})
    absent = result.calibration_status.ne("selected")
    result.loc[absent, ["candidate_id", "calibration_fill_rate", "calibration_cost"]] = None
    result["source_policy"] = result.candidate_id.map(family)
    result["calibration_demand"] = result.id.map(demand)
    return result.sort_values(["id", "method"]).reset_index(drop=True)


def attach_evaluation(choices, candidates, target):
    """Do not filter choices by later feasibility or change their parameters."""
    if candidates.duplicated(["id", "candidate_id"]).any():
        raise ValueError("Need unique evaluation candidate outcomes")
    metrics = ["total_demand", "total_fulfilled", "unit_fill_rate", "total_cost", "holding_cost", "ordering_cost",
               "n_orders", "stockout_days", "ending_stock", "ending_on_order"]
    frame = choices.merge(candidates[["id", "candidate_id", *metrics]], on=["id", "candidate_id"],
                          how="left", validate="many_to_one")
    chosen = frame.calibration_status.eq("selected")
    if frame.loc[chosen, "total_cost"].isna().any():
        raise ValueError("A frozen selected candidate has no evaluation result")
    frame["evaluation_status"] = np.select(
        [~chosen, frame.total_demand.eq(0), frame.unit_fill_rate.ge(target)],
        ["no_recommendation", "no_demand", "target_met"], default="target_missed")
    return frame


def summarize_evaluation(evaluated):
    rows = []
    for method, block in evaluated.groupby("method", sort=True):
        selected = block.loc[block.calibration_status.eq("selected")]
        demand = selected.total_demand.sum()
        rows.append({"method": method, "n_total": len(block), "n_recommended": len(selected),
                     "n_no_calibration_demand": int(block.calibration_status.eq("no_demand").sum()),
                     "n_no_feasible": int(block.calibration_status.eq("no_feasible_candidate").sum()),
                     **{f"n_{status}": int(block.evaluation_status.eq(status).sum())
                        for status in ("no_recommendation", "no_demand", "target_met", "target_missed")},
                     "total_cost": float(selected.total_cost.sum()) if len(selected) else None,
                     "macro_fill": float(selected.unit_fill_rate.mean()) if selected.unit_fill_rate.notna().any() else None,
                     "pooled_fill": float(selected.total_fulfilled.sum() / demand) if demand else None})
    return pd.DataFrame(rows)


def adoption_gate(evaluated):
    selected = evaluated.loc[evaluated.calibration_status.eq("selected")]
    sets = [set(selected.loc[selected.method.eq(method), "id"]) for method in ("combined", "historical")]
    common = set.intersection(*sets)
    summary = summarize_evaluation(evaluated.loc[evaluated.id.isin(common)
                                                & evaluated.method.isin(["combined", "historical"])])
    checks = {"nonempty_common_calibration_cohort": bool(common), "no_fewer_target_met": False,
              "no_lower_macro_fill": False, "no_lower_pooled_fill": False, "strictly_lower_total_cost": False}
    if common:
        indexed = summary.set_index("method")
        q, b = indexed.loc["combined"], indexed.loc["historical"]
        checks.update(no_fewer_target_met=bool(q.n_target_met >= b.n_target_met),
                      no_lower_macro_fill=bool(pd.notna(q.macro_fill) and pd.notna(b.macro_fill) and q.macro_fill >= b.macro_fill),
                      no_lower_pooled_fill=bool(pd.notna(q.pooled_fill) and pd.notna(b.pooled_fill) and q.pooled_fill >= b.pooled_fill),
                      strictly_lower_total_cost=bool(q.total_cost < b.total_cost))
    return {"n_common_calibration_selected": len(common), "checks": checks, "passed": all(checks.values()),
            "scope": "development_gate_not_equal_service_per_SKU_or_independent_test"}, summary
