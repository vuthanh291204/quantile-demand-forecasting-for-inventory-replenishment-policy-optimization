"""Offline smoke check used by the Docker build and local demo."""
import json
from dataclasses import replace

from app.service import evaluate_request, load_sources, plan_payload


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def check_demo():
    sources = load_sources()
    defaults = sources.defaults
    day = sources.origins[0]
    params = {"series_id": defaults["series_id"], "origin_day": day, "on_hand": defaults["on_hand"],
              "pending_orders": {day + 2: defaults["pending_units"]}, "simulation_days": 28}
    result = evaluate_request(sources, **params)
    payload = plan_payload(result, sources)
    json.dumps(payload, allow_nan=False)
    orders = [d["order_quantity"] for d in result["initial"]]
    filled = [s["total_fulfilled"] for s in result["replay"].summaries]
    _require([d["policy"] for d in result["initial"]] == ["P3a", "P1", "H"], "Unexpected policies")
    _require(payload["primary_policy"] == "Dự báo điểm + phân vị" and orders == [26, 0, 32], "Default order changed")
    _require(filled == [105, 105, 107], "Replay changed")
    _require(sources.history.day.max() == 1773, "Demo must end at validation")
    history = sources.history.copy()
    history.loc[history.day.gt(day), "sales"] = 0
    altered = evaluate_request(replace(sources, history=history), **params)
    _require(altered["initial"] == result["initial"], "Initial decisions depend on future labels")
    _require(all(r["status"] == "no_demand" for r in altered["replay"].summaries), "Invalid fill rate")
    high = evaluate_request(sources, **(params | {"on_hand": 60}))
    _require(all(d["order_quantity"] == 0 for d in high["initial"]), "Unexpected order at high stock")
    return {"status": "PASSED", "scope": payload["scope"], "n_series": len(sources.metadata),
            "primary_policy": payload["primary_policy"], "multipliers": payload["multipliers"],
            "default_order_units": orders, "default_fulfilled_units": filled,
            "future_labels_leave_initial_decisions_unchanged": True,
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
