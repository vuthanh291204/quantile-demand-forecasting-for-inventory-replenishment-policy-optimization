"""Verify packaged offline inputs and known demo cases; never train or tune.

Run from a checkout or inside its image: python -m app.check_demo
"""

from __future__ import annotations

import json
import math
import platform
from dataclasses import replace

from app.service import evaluate_request, load_comparison, load_sources


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def check_demo():
    sources = load_sources()
    values = {"series_id": "FOODS_2_148_WI_1_evaluation", "origin_day": 1633,
              "on_hand": 5, "pending_orders": {1635: 4}, "order_cover_days": 7,
              "quantile": 0.95, "simulation_days": 28}
    baseline = evaluate_request(sources, **values)
    orders = [row["order_quantity"] for row in baseline["initial"]]
    fulfilled = [row["total_fulfilled"] for row in baseline["replay"].summaries]
    costs = [row["decision_and_future_total_cost"] for row in baseline["replay"].summaries]
    _require(orders == [0, 0, 15], "Default order quantities differ from the confirmed demo")
    _require(fulfilled == [21, 21, 21], "Default fulfilled units differ from the confirmed demo")
    expected = [0.31866301369863015, 0.2848876712328767, 0.599145205479452]
    _require(all(math.isclose(actual, reference, rel_tol=1e-12, abs_tol=1e-12)
                 for actual, reference in zip(costs, expected, strict=True)),
             "Default inventory costs differ from the confirmed demo")
    _require(baseline["initial"][2]["arrival_day"] == 1636, "Unexpected replenishment arrival")
    _require(baseline["review"]["selected_policy"] is None
             and baseline["review"]["selection_status"] == "manual_review_required",
             "Demo must not automatically select a policy from replay results")

    zero_stock = evaluate_request(sources, **(values | {"on_hand": 0}))
    zero_fulfilled = [row["total_fulfilled"] for row in zero_stock["replay"].summaries]
    _require(zero_fulfilled == [19, 18, 19], "Zero-stock case differs from the confirmed demo")
    _require(zero_stock["review"]["service_comparison"] == "different_fulfilled_units",
             "Different attained service must remain explicit")

    no_demand = evaluate_request(sources, **(values | {"series_id": "FOODS_1_105_WI_1_evaluation"}))
    _require(all(row["unit_fill_rate"] is None and row["status"] == "no_demand"
                 for row in no_demand["replay"].summaries),
             "No-demand case must not be reported as 100 percent service")

    # Changing observations after the decision must not change its initial order.
    history = sources.history.copy()
    history.loc[history.d.str.slice(2).astype(int).gt(values["origin_day"]), "sales"] = 0
    altered = evaluate_request(replace(sources, history=history), **values)
    _require(altered["initial"] == baseline["initial"], "Initial decisions depend on future labels")
    latest_day = int(sources.history.d.str.slice(2).astype(int).max())
    _require(latest_day == 1773, "Planning layer must end at validation")

    _, costs_table, _ = load_comparison()
    comparison = costs_table.loc[costs_table.population.eq("exact")]
    _require(comparison.n_series.tolist() == [264, 264, 264], "Saved comparison cohort changed")
    return {"status": "PASSED", "scope": "validation_demo",
            "python": platform.python_version(), "system": platform.system(),
            "bundle_id": sources.bundle.manifest["bundle_id"], "n_series": len(sources.metadata),
            "history_max_day": latest_day, "default_order_units": orders,
            "default_fulfilled_units": fulfilled, "default_costs_usd": costs,
            "zero_stock_fulfilled_units": zero_fulfilled, "no_demand_fill_rate": None,
            "future_labels_leave_initial_decisions_unchanged": True,
            "comparison_exact_series": comparison.n_series.tolist(), "selected_policy": None,
            "model_trained": False, "inventory_test_evaluated": False}


def main():
    try:
        result = check_demo()
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(json.dumps({"status": "FAILED", "error": str(error)}, ensure_ascii=False))
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
