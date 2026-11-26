"""Run the fixed week 8 planning scenario with three policies, validation only.

Run: python -m src.simulation.run_planning
No models are trained and no parameters are selected using the replay outcome.
"""

from __future__ import annotations

import argparse
import json
import shutil
import tomllib
from dataclasses import asdict
from pathlib import Path
from uuid import uuid4

import pandas as pd

from src.data.split import LONG_PATH, REPO_ROOT
from src.forecast.demo_artifacts import load_bundle, sha256
from src.simulation.holding_cost import m5_price_at_origin
from src.simulation.metrics import load_inventory_cost_config, load_service_config
from src.simulation.planning import InventoryPlanner, PlanningConfig, simulate_plan

DEFAULT_CONFIG = REPO_ROOT / "configs" / "inventory_planning.toml"
OUTPUT_ROOT = REPO_ROOT / "reports" / "simulation" / "week8_planning"


def run_planning(config_path=DEFAULT_CONFIG, output_root=OUTPUT_ROOT):
    with Path(config_path).open("rb") as stream:
        raw = tomllib.load(stream)
    bundle_dir = REPO_ROOT / raw["source"]["bundle"]
    bundle = load_bundle(bundle_dir)
    if sha256(LONG_PATH) != bundle.manifest["input_sha256"]:
        raise ValueError("M5 input checksum differs from the confirmed forecast bundle")
    request = raw["request"]
    config = PlanningConfig(**raw["policy"])
    long = pd.read_parquet(LONG_PATH, filters=[("id", "=", request["series_id"])],
                           columns=["id", "d", "date", "sales", "sell_price"])
    planner = InventoryPlanner(bundle, long, series_id=request["series_id"],
                               origin_day=request["origin_day"], config=config)
    pending = [(row["arrival_day"], row["quantity"]) for row in raw.get("pending_orders", [])]
    cost_config, service = load_inventory_cost_config(), load_service_config()
    # Preserve the week 6 validation valuation convention: observed train-end price.
    price_day = planner.split.train_end
    value = m5_price_at_origin(long, series_id=planner.series_id, origin_day=price_day)
    result = simulate_plan(planner, long, on_hand=request["on_hand"], pending_orders=pending,
                           simulation_days=request["simulation_days"], unit_value=value,
                           cost_config=cost_config, target_fill_rate=service.primary_target)
    output = Path(output_root) / uuid4().hex
    output.mkdir(parents=True, exist_ok=False)
    result.daily.to_csv(output / "daily.csv", index=False)
    result.decisions.to_csv(output / "decisions.csv", index=False)
    (output / "summary.json").write_text(json.dumps(result.summaries, indent=2, allow_nan=False), encoding="utf-8")
    snapshot_files = (
        "src/simulation/planning.py", "src/simulation/run_planning.py",
        "src/simulation/inventory.py", "src/simulation/policies.py",
        "src/simulation/historical_policy.py", "src/simulation/quantile_policy.py",
        "src/simulation/metrics.py", "src/simulation/holding_cost.py",
        "src/data/split.py", "src/forecast/demo_artifacts.py",
        "configs/inventory_costs.toml", "configs/inventory_service.toml",
    )
    for relative in snapshot_files:
        target = output / "snapshot" / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPO_ROOT / relative, target)
    shutil.copyfile(config_path, output / "snapshot" / "configs" / "inventory_planning.toml")
    shutil.copyfile(bundle_dir / "manifest.json", output / "snapshot" / "forecast_manifest.json")
    info = {"schema_version": 1, "status": "FINISHED", "run_id": output.name,
            "request": request, "pending_orders_input": raw.get("pending_orders", []),
            "policy_config": asdict(config), "unit_value": value, "price_origin_day": price_day,
            "cost_config": asdict(cost_config), "target_fill_rate": service.primary_target,
            "source_bundle": str(bundle_dir.relative_to(REPO_ROOT)),
            "source_manifest_sha256": sha256(bundle_dir / "manifest.json"),
            "input_sha256": bundle.manifest["input_sha256"], "config_sha256": sha256(config_path),
            "parameter_selection": "explicit_illustrative_config; no outcome-based selection",
            "policy_recommendation_validated": False, "test_evaluated": False, "model_trained": False,
            "cost_timing": "daily metrics t+1..end; initial t order fee separate and included in decision_and_future_total_cost",
            "comparison": "same demand/state/pipeline/lead_time/valuation; attained service levels may differ",
            "pending_orders_end": result.pending_orders,
            "artifact_sha256": {name: sha256(output / name) for name in ("daily.csv", "decisions.csv", "summary.json")},
            "snapshot_sha256": {path.relative_to(output).as_posix(): sha256(path)
                                for path in (output / "snapshot").rglob("*") if path.is_file()}}
    (output / "run_info.json").write_text(json.dumps(info, indent=2, ensure_ascii=False, allow_nan=False), encoding="utf-8")
    print(f"Output directory: {output}")
    print(f"Series: {planner.series_id}; decision at end of d_{planner.origin_day}")
    print(f"Replay: d_{planner.origin_day + 1}..d_{planner.origin_day + request['simulation_days']}")
    print(f"Input: on_hand={request['on_hand']}; pending={pending}; L={config.lead_time_days}")
    initial = result.decisions.loc[result.decisions["origin_day"].eq(planner.origin_day)]
    for row, summary in zip(initial.to_dict("records"), result.summaries, strict=True):
        attained = summary["unit_fill_rate"]
        fill = "undefined (no demand)" if attained is None else f"{attained:.6%}"
        levels = (f"r={int(row['reorder_point'])}; Q={int(row['fixed_order_quantity'])}" if row["policy"] == "fixed"
                  else f"s={int(row['reorder_point'])}; S={int(row['order_up_to'])}")
        print(f"{row['policy']}: order={row['order_quantity']}; {levels}; "
              f"demand={summary['total_demand']}; fulfilled={summary['total_fulfilled']}; "
              f"fill_rate={fill}; status={summary['status']}; "
              f"cost_including_initial_order={summary['decision_and_future_total_cost']:.12f} USD")
    print("Illustrative config; no policy ranking or equal-service cost conclusion. No test evaluation.")
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    args = parser.parse_args()
    run_planning(args.config)


if __name__ == "__main__":
    main()
