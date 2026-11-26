"""Calibrate three inventory policies on the full validation split, never test.

Run: python -m src.simulation.run_calibration
Forecasts are cached by data, code and model settings; no candidate grids are
expanded automatically after seeing validation results.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict, replace
from pathlib import Path

import mlflow
import numpy as np
import pandas as pd

from src.data.features import load_feature_config
from src.data.split import LONG_PATH, REPO_ROOT, load_config
from src.forecast.inventory_validation import (
    cumulative_validation_diagnostics,
    get_validation_forecasts,
    sha256_file,
)
from src.forecast.quantile_model import load_quantile_config
from src.simulation.calibration import (
    DEFAULT_CONFIG,
    build_candidate_levels,
    choose_candidates,
    load_calibration_config,
    prepare_calibration_data,
    simulate_candidates,
)
from src.simulation.inventory import simulate_inventory
from src.simulation.metrics import (
    evaluate_inventory,
    load_inventory_cost_config,
    load_service_config,
)
from src.simulation.policies import FixedReorderPolicy, SSPolicy
from src.simulation.quantile_policy import DEFAULT_CONFIG as QUANTILE_CONFIG
from src.simulation.quantile_policy import QuantilePolicyConfig, make_quantile_ss_policy
from src.tracking import configure_tracking, load_tracking_config


def candidate_results(data, split, cfg, levels, actions, records, initial_stock, costs):
    first_index = split.train_end - split.first_day + 1
    demand = data["demand"][:, first_index:]
    closed = data["closed"][first_index:]
    fixed = records["policy"].eq("fixed").to_numpy()
    totals = simulate_candidates(demand, initial_stock, cfg.lead_time_days, levels, actions, fixed, closed)
    c, n = totals["total_fulfilled"].shape
    result = records.loc[records.index.repeat(n)].reset_index(drop=True)
    result["id"] = np.tile(data["ids"], c)
    result["candidate_index"] = np.repeat(np.arange(c), n)
    result["initial_stock"] = np.tile(initial_stock, c)
    result["unit_value"] = np.tile(data["prices"], c)
    for name, values in totals.items():
        result[name] = values.ravel()
    result["total_demand"] = np.tile(demand.sum(axis=1), c)
    result["unit_fill_rate"] = np.divide(
        result["total_fulfilled"].to_numpy(float), result["total_demand"].to_numpy(float),
        out=np.full(c * n, np.nan), where=result["total_demand"].to_numpy() > 0,
    )
    result["n_calendar_days"] = demand.shape[1]
    result["n_open_days"] = int((~closed).sum())
    result["stockout_day_rate"] = result["stockout_days"] / (~closed).sum() if (~closed).any() else np.nan
    result["n_orders"] = totals["n_orders"].ravel()
    coefficient = data["prices"] * costs.holding.annual_holding_rate / costs.holding.days_per_year
    result["holding_cost"] = (totals["closing_stock_unit_days"] * coefficient[None, :]).ravel()
    result["ordering_cost"] = result["n_orders"] * costs.fixed_order_cost
    result["total_cost"] = result["holding_cost"] + result["ordering_cost"]
    result["cost_scope"] = "holding_only" if costs.fixed_order_cost == 0 else "holding_plus_ordering"
    result["currency"] = "USD"
    return result


def replay_selected(selected, data, split, cfg, levels, actions, initial_stock, costs, target, forecasts):
    """Re-run every reported configuration with the ORIGINAL simulator/metrics."""
    first = split.train_end + 1
    start_index = first - split.first_day
    closed = data["closed"][start_index:]
    closed_days = frozenset((np.flatnonzero(closed) + first).tolist())
    index = {series_id: i for i, series_id in enumerate(data["ids"])}
    ledgers, verified = [], 0
    for row in selected.to_dict("records"):
        if row["status"] == "no_feasible_candidate":
            continue
        c, n = int(row["candidate_index"]), index[row["id"]]
        if row["policy"] == "fixed":
            policy = FixedReorderPolicy(int(levels[c, n, 0]), int(actions[c, n, 0]), closed_days)
        elif row["policy"] == "quantile":
            policy, _ = make_quantile_ss_policy(
                forecasts, series_id=row["id"], closed_order_days=closed_days,
                config=QuantilePolicyConfig(cfg.lead_time_days, int(row["order_cover_days"]),
                                            float(row["quantile"]), float(row["forecast_scale"])),
            )
        else:
            def policy(state, ci=c, si=n):
                if state.day in closed_days:
                    return 0
                t = state.day - first
                return SSPolicy(int(levels[ci, si, t]), int(actions[ci, si, t]))(state)

        simulation = simulate_inventory(
            data["demand"][n, start_index:], initial_stock=int(initial_stock[n]),
            lead_time_days=cfg.lead_time_days, start_day=first, policy=policy,
        )
        daily = simulation.daily.assign(id=row["id"], date=data["dates"][start_index:],
                                        is_closed=closed, observed_sales=data["observed"][n, start_index:])
        evaluation = evaluate_inventory(daily, unit_value=float(data["prices"][n]),
                                        cost_config=costs, target_fill_rate=target)
        for name in ("total_fulfilled", "total_lost_sales", "closing_stock_unit_days", "n_orders",
                     "total_ordered", "stockout_days", "ending_stock", "ending_on_order"):
            if evaluation.summary[name] != int(row[name]):
                raise RuntimeError(f"Batch/canonical mismatch for {row['id']} {row['policy']} {name}")
        if not np.isclose(evaluation.summary["total_cost"], row["total_cost"], rtol=1e-12, atol=1e-12):
            raise RuntimeError("Batch and canonical costs disagree")
        if evaluation.summary["target_met"] != row["target_met"]:
            raise RuntimeError("Batch and canonical target attainment disagree")
        ledger = evaluation.daily.assign(
            policy=row["policy"], candidate_id=row["candidate_id"], reorder_point=levels[c, n],
            order_up_to=actions[c, n] if row["policy"] != "fixed" else np.nan,
            fixed_order_quantity=actions[c, n] if row["policy"] == "fixed" else np.nan,
        )
        ledgers.append(ledger)
        verified += 1
    return pd.concat(ledgers, ignore_index=True) if ledgers else pd.DataFrame(), verified


def summarize_selection(selected):
    statuses = selected.pivot(index="id", columns="policy", values="status")
    common_ids = statuses.index[statuses.eq("selected").all(axis=1)]
    common = selected.loc[selected["id"].isin(common_ids)]
    by_policy = {}
    for family, block in selected.groupby("policy", sort=True):
        matched = common.loc[common["policy"].eq(family)]
        by_policy[family] = {
            "n_series": len(block), "n_selected": int(block["status"].eq("selected").sum()),
            "n_no_feasible": int(block["status"].eq("no_feasible_candidate").sum()),
            "n_no_demand": int(block["status"].eq("no_demand").sum()),
            "common_feasible_mean_cost": float(matched["total_cost"].mean()) if len(matched) else None,
            "common_feasible_mean_fill_rate": float(matched["unit_fill_rate"].mean()) if len(matched) else None,
        }
    spread = common.pivot(index="id", columns="policy", values="unit_fill_rate")
    gaps = spread.max(axis=1) - spread.min(axis=1)
    return {"policies": by_policy, "common_feasible_series": len(common_ids),
            "comparison_scope": "same_target_not_necessarily_same_achieved_fill_rate",
            "mean_attained_fill_spread": float(gaps.mean()) if len(gaps) else None,
            "max_attained_fill_spread": float(gaps.max()) if len(gaps) else None}


def run_calibration(config_path=DEFAULT_CONFIG):
    cfg = load_calibration_config(config_path)
    split, feature_cfg = load_config(), load_feature_config()
    forecast_cfg = load_quantile_config(QUANTILE_CONFIG)
    costs, service = load_inventory_cost_config(), load_service_config()
    if not set(cfg.quantiles).issubset(forecast_cfg.quantiles):
        raise ValueError("All policy quantiles must be among the trained model levels")
    print("[1/4] Preparing validation protocol and common train-only initial state", flush=True)
    long = pd.read_parquet(LONG_PATH)
    subset = pd.read_csv(REPO_ROOT / "configs" / "subset_ids.csv")["id"]
    if subset.isna().any() or subset.duplicated().any() or set(long["id"]) != set(subset):
        raise ValueError("Processed data must match the frozen subset")
    data = prepare_calibration_data(long, split)
    protocol = {
        "calibration": asdict(cfg), "split": asdict(split), "costs": asdict(costs),
        "service": asdict(service), "input_sha256": sha256_file(LONG_PATH),
        "selection_rule": "minimum cost feasible; ties lower fill, fewer orders, candidate id",
        "initial_orders": {}, "test_evaluated": False,
        "initial_rule": "ceil(train_mean_daily*(L+cover)+initial_k*train_std_L)",
    }
    print("[2/4] Generating or loading daily cumulative forecasts", flush=True)
    forecast_tracking = replace(load_tracking_config(), experiment_name=forecast_cfg.experiment_name)
    forecasts, cache_info = get_validation_forecasts(
        long, LONG_PATH, split, forecast_cfg, feature_cfg, cfg.period_days,
        cfg.model_refit_days, forecast_tracking,
    )
    tracking = replace(load_tracking_config(), experiment_name="week6-inventory-calibration")
    client, experiment_id = configure_tracking(tracking)
    with mlflow.start_run(experiment_id=experiment_id, run_name="validation-policy-calibration",
                          tags={"stage": "inventory_validation_calibration", "test_evaluated": "false"}) as run:
        output = REPO_ROOT / "reports" / "simulation" / "week6_calibration" / run.info.run_id
        output.mkdir(parents=True, exist_ok=False)
        # Persist the protocol BEFORE any candidate outcomes are computed.
        (output / "protocol.json").write_text(json.dumps(protocol, indent=2), encoding="utf-8")
        mlflow.log_dict(protocol, "protocol.json")
        print("[3/4] Evaluating the predeclared candidate grid", flush=True)
        levels, actions, records, initial = build_candidate_levels(data, split, cfg, forecasts)
        candidates = candidate_results(data, split, cfg, levels, actions, records, initial, costs)
        selected = choose_candidates(candidates, service.primary_target)
        if len(selected) != len(data["ids"]) * 3:
            raise RuntimeError("Every series must retain all three policy results")
        print("[4/4] Replaying selected traces with the original simulator and metrics", flush=True)
        ledgers, verified = replay_selected(
            selected, data, split, cfg, levels, actions, initial, costs, service.primary_target, forecasts,
        )
        diagnostics = cumulative_validation_diagnostics(forecasts, data, split, cfg.quantiles)
        candidates.to_csv(output / "candidates_valid.csv", index=False)
        selected.to_csv(output / "selected_valid.csv", index=False)
        records.to_csv(output / "candidate_grid.csv", index=False)
        ledgers.to_parquet(output / "selected_daily.parquet", index=False)
        diagnostics.to_csv(output / "cumulative_forecast_diagnostics.csv", index=False)
        summary = summarize_selection(selected)
        info = {"status": "complete", "run_id": run.info.run_id, **summary,
                "n_series": len(data["ids"]), "validation_days": split.valid_end - split.train_end,
                "candidate_configurations": len(records), "candidate_series_runs": len(candidates),
                "canonical_traces_verified": verified, "primary_target": service.primary_target,
                "forecast_run_id": cache_info["forecast_run_id"], "forecast_cache_key": cache_info["cache_key"],
                "forecast_rows": len(forecasts), "test_evaluated": False}
        (output / "run_info.json").write_text(json.dumps(info, indent=2, allow_nan=False), encoding="utf-8")
        mlflow.log_dict(info, "run_info.json")
        mlflow.log_params({"primary_target": service.primary_target, "lead_time_days": cfg.lead_time_days,
                           "cost_scope": candidates["cost_scope"].iloc[0],
                           "forecast_source_run": cache_info["forecast_run_id"]})
        mlflow.log_metrics({"series": len(data["ids"]), "candidate_series_runs": len(candidates),
                            "canonical_traces_verified": verified,
                            "common_feasible_series": summary["common_feasible_series"]})
        for name in ("candidates_valid.csv", "selected_valid.csv", "candidate_grid.csv",
                     "selected_daily.parquet", "cumulative_forecast_diagnostics.csv"):
            mlflow.log_artifact(str(output / name))
        for name in ("src/simulation/run_calibration.py", "src/simulation/calibration.py",
                     "src/simulation/inventory.py", "src/simulation/metrics.py",
                     "configs/inventory_calibration.toml", "configs/inventory_costs.toml",
                     "configs/inventory_service.toml", "configs/inventory_quantile.toml"):
            mlflow.log_artifact(str(REPO_ROOT / name), artifact_path="snapshot")
        run_id = run.info.run_id
    print(f"Run ID: {run_id}; status: {client.get_run(run_id).info.status}")
    print(f"Validation: {len(data['ids'])} series x {split.valid_end - split.train_end} days; target={service.primary_target:.2%}")
    print(f"Candidates: {len(records)} configurations; {len(candidates)} series/configuration runs")
    for family, values in summary["policies"].items():
        print(f"{family}: selected={values['n_selected']}, no feasible={values['n_no_feasible']}, "
              f"no demand={values['n_no_demand']}")
    print(f"Canonical traces verified: {verified}; common feasible series: {summary['common_feasible_series']}")
    print("Comparison uses the same target; achieved fill rates may differ. Test evaluated: false")
    print(f"Output directory: {output}")
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    args = parser.parse_args()
    run_calibration(args.config)


if __name__ == "__main__":
    main()
