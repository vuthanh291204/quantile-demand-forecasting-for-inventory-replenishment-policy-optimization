"""Reference-cohort gates for changing only the past selection threshold."""

from __future__ import annotations

import pandas as pd

from src.simulation.policy_selection import summarize_evaluation


def fixed_reference_gate(evaluated, reference):
    """Keep all baseline-selected IDs; refusal cannot manufacture cost savings."""
    baseline = reference.loc[reference.method.eq("historical") & reference.calibration_status.eq("selected")].copy()
    candidate = evaluated.loc[evaluated.method.eq("combined")].copy()
    if baseline.id.duplicated().any() or candidate.id.duplicated().any():
        raise ValueError("Each method needs a unique row for every series")
    ids = set(baseline.id)
    if not ids.issubset(set(candidate.id)):
        raise ValueError("Do not drop reference series, even when no recommendation exists")
    candidate = candidate.loc[candidate.id.isin(ids)]
    paired = candidate.loc[candidate.calibration_status.eq("selected"), ["id", "total_demand"]].merge(
        baseline[["id", "total_demand"]], on="id", validate="one_to_one", suffixes=("_candidate", "_baseline"))
    if not paired.total_demand_candidate.eq(paired.total_demand_baseline).all():
        raise ValueError("Compared methods must face identical evaluation demand")
    summary = summarize_evaluation(pd.concat([candidate, baseline], ignore_index=True))
    covered = bool(ids) and candidate.calibration_status.eq("selected").all()
    checks = {"nonempty_reference_cohort": bool(ids), "preserve_entire_reference_calibration_cohort": bool(covered),
              "no_fewer_target_met": False, "no_lower_macro_fill": False,
              "no_lower_pooled_fill": False, "strictly_lower_total_cost": False}
    cost_change, relative = None, None
    if ids:
        indexed = summary.set_index("method")
        q, b = indexed.loc["combined"], indexed.loc["historical"]
        checks["no_fewer_target_met"] = bool(q.n_target_met >= b.n_target_met)
        for name, metric in (("no_lower_macro_fill", "macro_fill"), ("no_lower_pooled_fill", "pooled_fill")):
            checks[name] = bool(covered and pd.notna(q[metric]) and pd.notna(b[metric]) and q[metric] >= b[metric])
        if covered:
            cost_change = float(q.total_cost - b.total_cost)
            relative = float(cost_change / b.total_cost) if b.total_cost else None
            checks["strictly_lower_total_cost"] = bool(cost_change < 0)
    return {"n_reference": len(ids), "n_reference_recommended": int(candidate.calibration_status.eq("selected").sum()),
            "checks": checks, "passed": all(checks.values()), "cost_change_usd": cost_change,
            "relative_cost_change": relative,
            "scope": "development_fixed_reference_cohort_not_equal_service_per_SKU_or_independent_test"}, summary
