"""Audit minimum validation costs on one fixed candidate set at several targets.

Run: python -m src.simulation.service_sanity --source-run <week6 calibration run>
No training, inventory simulation or test evaluation is performed here.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict, replace
from itertools import pairwise
from pathlib import Path

import mlflow
import numpy as np
import pandas as pd

from src.data.split import REPO_ROOT
from src.forecast.inventory_validation import sha256_file
from src.simulation.calibration import choose_candidates
from src.simulation.metrics import ServiceConfig, load_service_config
from src.tracking import configure_tracking, load_tracking_config

CALIBRATION_ROOT = REPO_ROOT / "reports" / "simulation" / "week6_calibration"
DEFAULT_SOURCE_RUN = "6be854e71682474087dd3a4cb24f825b"
KEY = ["id", "policy"]


def validate_candidates(candidates):
    """Reject ambiguous keys, mixed scenarios and rounded/undefined service rates."""
    required = {*KEY, "candidate_id", "total_demand", "total_fulfilled", "total_lost_sales",
                "total_cost", "unit_fill_rate", "n_orders"}
    if not required.issubset(candidates.columns) or candidates.empty:
        raise ValueError("Candidate table is empty or missing required columns")
    if candidates[[*KEY, "candidate_id"]].isna().any().any():
        raise ValueError("Candidate keys must not be null")
    if candidates.duplicated([*KEY, "candidate_id"]).any():
        raise ValueError("Duplicate series/policy/candidate key")
    for name in ("total_demand", "total_fulfilled", "total_lost_sales", "n_orders"):
        values = candidates[name].to_numpy(float)
        if not np.isfinite(values).all() or (values < 0).any() or (values != np.floor(values)).any():
            raise ValueError(f"{name} must contain finite nonnegative integers")
    cost = candidates["total_cost"].to_numpy(float)
    if not np.isfinite(cost).all() or (cost < 0).any():
        raise ValueError("Costs must be finite and nonnegative")
    demand = candidates["total_demand"].to_numpy(float)
    fulfilled = candidates["total_fulfilled"].to_numpy(float)
    if not np.array_equal(fulfilled + candidates["total_lost_sales"].to_numpy(), demand):
        raise ValueError("Fulfilled plus lost sales must equal demand")
    fill = np.divide(fulfilled, demand, out=np.full(len(demand), np.nan), where=demand > 0)
    if not np.array_equal(fill, candidates["unit_fill_rate"].to_numpy(float), equal_nan=True):
        raise ValueError("Fill rates must equal unrounded fulfilled/demand; no demand must be null")
    # A target sweep must not change demand, valuation, initialization or cost scope.
    invariant = [name for name in ("total_demand", "initial_stock", "unit_value",
                 "n_calendar_days", "n_open_days", "currency", "cost_scope") if name in candidates]
    if (candidates.groupby("id")[invariant].nunique(dropna=False) != 1).any().any():
        raise ValueError("All candidates for a series must share the same scenario")


def _targets(values):
    targets = tuple(values)
    if len(targets) < 2:
        raise ValueError("At least two service targets are required")
    return ServiceConfig("unit_fill_rate", targets[0], targets).sensitivity_targets


def select_service_targets(candidates, targets):
    validate_candidates(candidates)
    return pd.concat([choose_candidates(candidates, target) for target in _targets(targets)],
                     ignore_index=True)


def audit_service_targets(candidates, selections, targets):
    """Independently check chosen minima, nested feasibility and adjacent costs.

    The oracle uses Python min over candidate records rather than calling the
    production selector. No-demand and infeasible pairs have no cost inequality.
    """
    validate_candidates(candidates)
    targets = _targets(targets)
    selection_key = [*KEY, "target_fill_rate"]
    if selections.duplicated(selection_key).any():
        raise ValueError("Duplicate selection key")
    groups = list(candidates.groupby(KEY, sort=True))
    expected_keys = {(series_id, family, target) for (series_id, family), _ in groups for target in targets}
    actual_keys = set(selections[selection_key].itertuples(index=False, name=None))
    if actual_keys != expected_keys or len(selections) != len(expected_keys):
        raise ValueError("Selections must cover every series/policy/target exactly once")
    chosen = selections.set_index(selection_key)
    checks = []
    for (series_id, family), block in groups:
        no_demand = block["total_demand"].iloc[0] == 0
        oracles, rows, valid = {}, {}, {}
        for target in targets:
            feasible = block.loc[block["unit_fill_rate"].ge(target)]
            pool = block if no_demand else feasible
            status = "no_demand" if no_demand else "selected" if len(feasible) else "no_feasible_candidate"
            best = min(pool.to_dict("records"), key=lambda r: (
                r["total_cost"], 0 if no_demand else r["unit_fill_rate"], r["n_orders"], r["candidate_id"],
            )) if len(pool) else None
            row = chosen.loc[(series_id, family, target)]
            ok = (row["status"] == status and row["feasible_candidates"] == len(feasible)
                  and row["candidates_tested"] == len(block))
            if best is None:
                ok = ok and pd.isna(row["candidate_id"]) and pd.isna(row["total_cost"])
                ok = ok and pd.isna(row["unit_fill_rate"]) and row["target_met"] == False
            else:
                ok = ok and row["candidate_id"] == best["candidate_id"] and row["total_cost"] == best["total_cost"]
                ok = ok and (pd.isna(row["unit_fill_rate"]) and pd.isna(row["target_met"]) if no_demand else
                             row["unit_fill_rate"] == best["unit_fill_rate"] and row["target_met"] == True)
            oracles[target] = set(feasible["candidate_id"])
            rows[target], valid[target] = row, bool(ok)
        for low, high in pairwise(targets):
            lo, hi = rows[low], rows[high]
            both = lo["status"] == "selected" and hi["status"] == "selected"
            nested = oracles[high].issubset(oracles[low])
            cost_ok = bool(lo["total_cost"] <= hi["total_cost"]) if both else None
            if no_demand:
                transition = "no_demand"
            elif both:
                transition = "cost_increased" if hi["total_cost"] > lo["total_cost"] else "cost_unchanged"
                if not cost_ok:
                    transition = "cost_decreased_violation"
            else:
                transition = "became_infeasible" if lo["status"] == "selected" else "both_infeasible"
            checks.append({
                "id": series_id, "policy": family, "lower_target": low, "higher_target": high,
                "lower_status": lo["status"], "higher_status": hi["status"],
                "lower_feasible_candidates": len(oracles[low]), "higher_feasible_candidates": len(oracles[high]),
                "lower_cost": lo["total_cost"] if lo["status"] == "selected" else np.nan,
                "higher_cost": hi["total_cost"] if hi["status"] == "selected" else np.nan,
                "cost_change": hi["total_cost"] - lo["total_cost"] if both else np.nan,
                "lower_selection_valid": valid[low], "higher_selection_valid": valid[high],
                "feasible_sets_nested": nested, "cost_nondecreasing": cost_ok,
                "transition": transition,
                "passed": valid[low] and valid[high] and nested and cost_ok is not False,
            })
    checks = pd.DataFrame(checks)
    transitions = checks["transition"].value_counts().to_dict()
    summary = {
        "status": "passed" if checks["passed"].all() else "failed", "n_adjacent_checks": len(checks),
        "n_violations": int((~checks["passed"]).sum()),
        "n_comparable_cost_pairs": int(checks["cost_nondecreasing"].notna().sum()),
        "n_no_demand_pairs": int(transitions.get("no_demand", 0)),
        "transitions": {key: int(value) for key, value in transitions.items()},
    }
    return checks, summary


def load_calibration_source(source):
    """Read one complete saved run, including failures; never read raw test data."""
    source = Path(source)
    info = json.loads((source / "run_info.json").read_text(encoding="utf-8"))
    protocol = json.loads((source / "protocol.json").read_text(encoding="utf-8"))
    if (info.get("status") != "complete" or info.get("test_evaluated") is not False
            or protocol.get("test_evaluated") is not False or info.get("run_id") != source.name):
        raise ValueError("Source must be one complete validation-only calibration run")
    names = ("candidates_valid.csv", "selected_valid.csv", "candidate_grid.csv")
    candidates, primary, grid = [pd.read_csv(source / name, float_precision="round_trip") for name in names]
    validate_candidates(candidates)
    if (len(candidates) != info["candidate_series_runs"] or len(grid) != info["candidate_configurations"]
            or candidates["id"].nunique() != info["n_series"]
            or len(candidates) != len(grid) * info["n_series"]
            or grid["candidate_id"].duplicated().any()):
        raise ValueError("Source candidate counts do not match its manifest")
    ids = set(candidates["id"])
    counts = candidates.groupby("candidate_id")["id"].agg(list)
    if set(counts.index) != set(grid["candidate_id"]) or any(set(v) != ids or len(v) != len(ids) for v in counts):
        raise ValueError("Every grid configuration must retain the full series set")
    joined = candidates.merge(grid, on="candidate_id", suffixes=("", "_grid"), validate="many_to_one")
    for name in grid.columns.drop("candidate_id"):
        if not (joined[name].eq(joined[name + "_grid"]) |
                (joined[name].isna() & joined[name + "_grid"].isna())).all():
            raise ValueError(f"Candidate parameters disagree with saved grid: {name}")
    if set(grid["policy"]) != {"fixed", "historical", "quantile"}:
        raise ValueError("Source must contain all three policy families")
    if not candidates["n_calendar_days"].eq(info["validation_days"]).all():
        raise ValueError("Validation window does not match source manifest")
    if not primary["target_fill_rate"].eq(info["primary_target"]).all():
        raise ValueError("Saved primary selections use a different target")
    # Check that stored cost columns still use the source protocol assumptions.
    holding = protocol["costs"]["holding"]
    expected_holding = (candidates["closing_stock_unit_days"] * candidates["unit_value"]
                        * holding["annual_holding_rate"] / holding["days_per_year"])
    expected_ordering = candidates["n_orders"] * protocol["costs"]["fixed_order_cost"]
    for name, expected in (("holding_cost", expected_holding), ("ordering_cost", expected_ordering),
                           ("total_cost", expected_holding + expected_ordering)):
        if not np.allclose(candidates[name], expected, rtol=1e-12, atol=1e-12):
            raise ValueError(f"Costs disagree with source protocol: {name}")
    hashes = {name: sha256_file(source / name) for name in (*names, "protocol.json", "run_info.json")}
    return candidates, primary, protocol, info, hashes


def verify_primary_selection(selections, saved, target):
    regenerated = selections.loc[selections["target_fill_rate"].eq(target)]
    try:
        pd.testing.assert_frame_equal(
            regenerated.sort_values(KEY).reset_index(drop=True).sort_index(axis=1),
            saved.sort_values(KEY).reset_index(drop=True).sort_index(axis=1),
            check_dtype=False, check_exact=True,
        )
    except AssertionError as exc:
        raise ValueError("Primary-target selections differ from the confirmed source run") from exc


def run_service_sanity(source_run=DEFAULT_SOURCE_RUN):
    # A run id selects a direct child, not an arbitrary path or 'latest' result.
    if len(source_run) != 32 or any(c not in "0123456789abcdef" for c in source_run):
        raise ValueError("Source run must be a 32-character lowercase hexadecimal run id")
    source = CALIBRATION_ROOT / source_run
    candidates, primary, protocol, source_info, hashes = load_calibration_source(source)
    service = load_service_config()
    if asdict(service) != asdict(ServiceConfig(**protocol["service"])):
        raise ValueError("Service settings changed since calibration; use the declared source protocol")
    selections = select_service_targets(candidates, service.sensitivity_targets)
    verify_primary_selection(selections, primary, service.primary_target)
    checks, summary = audit_service_targets(candidates, selections, service.sensitivity_targets)
    cfg = replace(load_tracking_config(), experiment_name="week6-inventory-service-sanity")
    client, experiment_id = configure_tracking(cfg)
    with mlflow.start_run(experiment_id=experiment_id, run_name="validation-service-cost-sanity",
                          tags={"stage": "inventory_service_cost_sanity", "source_calibration_run": source_run,
                                "test_evaluated": "false"}) as run:
        output = REPO_ROOT / "reports" / "simulation" / "week6_service_sanity" / run.info.run_id
        output.mkdir(parents=True, exist_ok=False)
        selections.to_csv(output / "selected_by_target.csv", index=False)
        checks.to_csv(output / "adjacent_target_checks.csv", index=False)
        counts = selections.groupby(["target_fill_rate", "policy", "status"]).size().rename("n_series").reset_index()
        counts.to_csv(output / "feasibility_counts.csv", index=False)
        audit_info = {**summary, "run_id": run.info.run_id, "source_calibration_run": source_run,
                      "source_sha256": hashes, "source_forecast_run": source_info["forecast_run_id"],
                      "targets": list(service.sensitivity_targets), "primary_selection_matches": True,
                      "candidate_series_runs": len(candidates), "n_series": source_info["n_series"],
                      "selection_rows": len(selections), "test_evaluated": False,
                      "scope": "minimum_cost_in_same_grid_on_validation; not_equal_actual_fill_rate",
                      "source_protocol": protocol}
        (output / "run_info.json").write_text(json.dumps(audit_info, indent=2, allow_nan=False), encoding="utf-8")
        mlflow.log_params({"source_calibration_run": source_run, "targets": str(service.sensitivity_targets),
                           "same_grid": True, "test_evaluated": False})
        mlflow.log_metrics({name: summary[name] for name in ("n_adjacent_checks", "n_violations",
                                                           "n_comparable_cost_pairs", "n_no_demand_pairs")})
        for path in output.iterdir():
            mlflow.log_artifact(str(path))
        for name in ("src/simulation/service_sanity.py", "src/simulation/calibration.py",
                     "configs/inventory_service.toml"):
            mlflow.log_artifact(str(REPO_ROOT / name), artifact_path="snapshot")
        run_id = run.info.run_id
        if summary["status"] != "passed":
            raise RuntimeError(f"Service/cost audit failed; inspect {output}")
    print(f"Run ID: {run_id}; status: {client.get_run(run_id).info.status}")
    print(f"Source calibration: {source_run}; candidates reused: {len(candidates)}")
    print(f"Targets: {', '.join(f'{v:.0%}' for v in service.sensitivity_targets)}; primary selections MATCH")
    print(f"Adjacent checks: {len(checks)}; cost comparisons: {summary['n_comparable_cost_pairs']}; "
          f"violations: {summary['n_violations']}")
    for name, count in sorted(summary["transitions"].items()):
        print(f"{name}: {count}")
    print("No-demand/infeasible costs are excluded from inequalities. Test evaluated: false")
    print(f"Output directory: {output}")
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-run", default=DEFAULT_SOURCE_RUN)
    run_service_sanity(parser.parse_args().source_run)


if __name__ == "__main__":
    main()
