"""Run the entire predeclared week 9 validation sensitivity grid.

Run: python -m src.simulation.run_sensitivity
Every invocation creates a new run; archived results are never overwritten.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import shutil
import tempfile
from dataclasses import asdict, replace
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from src.data.features import SOURCE_COLUMNS, load_feature_config
from src.data.split import LONG_PATH, REPO_ROOT, load_config
from src.forecast.inventory_validation import (
    DEFAULT_CACHE,
    cumulative_validation_diagnostics,
    get_validation_forecasts,
    sha256_file,
    validation_protocol,
)
from src.forecast.quantile_model import load_quantile_config
from src.simulation.calibration import (
    build_candidate_levels,
    load_calibration_config,
    prepare_calibration_data,
)
from src.simulation.comparison_report import verify_saved_run
from src.simulation.metrics import load_inventory_cost_config, load_service_config
from src.simulation.quantile_policy import DEFAULT_CONFIG as FORECAST_CONFIG
from src.simulation.run_calibration import candidate_results
from src.simulation.sensitivity import (
    PATH_KEY,
    audit_holding_rescaling,
    evaluate_lead_scenarios,
    replay_unique_choices,
    scenario_grid,
    summarize_scenarios,
)
from src.simulation.sensitivity_plan import (
    DEFAULT_CONFIG,
    build_sensitivity_plan,
    load_sensitivity_config,
)
from src.simulation.service_sanity import load_calibration_source
from src.tracking import _git_tags, configure_tracking, load_tracking_config

OUTPUT_ROOT = REPO_ROOT / "reports" / "simulation" / "week9_sensitivity"
SNAPSHOTS = (
    "src/simulation/sensitivity.py", "src/simulation/run_sensitivity.py", "src/simulation/sensitivity_plan.py",
    "src/simulation/calibration.py", "src/simulation/run_calibration.py", "src/simulation/service_matching.py",
    "src/simulation/service_sanity.py", "src/simulation/comparison_report.py", "src/simulation/holding_cost.py",
    "src/simulation/metrics.py", "src/simulation/inventory.py", "src/simulation/policies.py",
    "src/simulation/quantile_policy.py", "src/forecast/inventory_validation.py",
    "src/forecast/cumulative_quantiles.py", "src/forecast/quantile_model.py", "src/forecast/demo_artifacts.py",
    "src/data/features.py", "src/data/direct_features.py", "src/data/split.py", "src/tracking.py",
    "configs/inventory_calibration.toml", "configs/inventory_costs.toml", "configs/inventory_service.toml",
    "configs/inventory_quantile.toml", "configs/features.toml", "configs/split.toml",
    "configs/tracking.toml", "configs/subset_ids.csv", "requirements-lock.txt",
)


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False), encoding="utf-8")


def normalized(value):
    return json.loads(json.dumps(value))


def redact_test_labels(long, split):
    """Keep known future calendar fields, erase test sales/prices and all EDA."""
    frame = long.loc[:, list(SOURCE_COLUMNS)].copy()
    future = frame["d"].str.slice(2).astype(int).gt(split.valid_end)
    frame.loc[future, ["sales", "sell_price"]] = np.nan
    return frame


def verify_references(config, expected):
    root = REPO_ROOT / "reports" / "simulation"
    matching_dir = root / "week8_service_matching" / config.matching_run
    matching_info = verify_saved_run(matching_dir)
    calibration_dir = root / "week6_calibration" / config.calibration_run
    candidates, _, protocol, _, hashes = load_calibration_source(calibration_dir)
    if (matching_info["sources"]["calibration_run"] != config.calibration_run
            or matching_info["sources"]["calibration_sha256"] != hashes
            or matching_info["source_protocol"] != protocol
            or any(protocol.get(k) != normalized(v) for k, v in expected.items())
            or matching_info["matching"]["target_fill_rate"] != expected["service"]["primary_target"]
            or matching_info["matching"]["tolerances"] != list(config.tolerances)):
        raise ValueError("Confirmed sources do not match the current base protocol and checksums")
    return candidates, matching_dir, {
        "calibration_run": config.calibration_run, "matching_run": config.matching_run,
        "calibration_sha256": hashes, "matching_run_info_sha256": sha256_file(matching_dir / "run_info.json"),
    }


def verified_forecasts(long, split, forecast, features, calibration, tracking):
    """Preserve existing cache bytes; corrupted cached sources fail explicitly."""
    protocol = validation_protocol(LONG_PATH, long.id.unique(), split, forecast, features,
                                   calibration.period_days, calibration.model_refit_days)
    key = hashlib.sha256(json.dumps(protocol, sort_keys=True).encode()).hexdigest()
    directory = DEFAULT_CACHE / key
    if directory.exists():
        manifest, parquet = directory / "manifest.json", directory / "forecasts.parquet"
        if not manifest.is_file() or not parquet.is_file():
            raise ValueError("Incomplete forecast cache; preserve it for diagnosis before retrying")
        cached = json.loads(manifest.read_text(encoding="utf-8"))
        if (cached.get("cache_key") != key or cached.get("protocol") != normalized(protocol)
                or cached.get("forecasts_sha256") != sha256_file(parquet)):
            raise ValueError("Forecast cache checksum/protocol mismatch; no automatic overwrite")
    frames, info = get_validation_forecasts(long, LONG_PATH, split, forecast, features,
                                           calibration.period_days, calibration.model_refit_days, tracking)
    if normalized(info.get("protocol")) != normalized(protocol) or info.get("test_evaluated") is not False:
        raise ValueError("Forecast provenance differs from the validation protocol")
    return frames, info


def compare_frames(actual, expected, keys):
    pd.testing.assert_frame_equal(
        actual.loc[:, expected.columns].sort_values(keys).reset_index(drop=True),
        expected.sort_values(keys).reset_index(drop=True), check_dtype=False, check_exact=True,
    )


def verify_base_choices(choices, statuses, reference_dir, base_id):
    for name, actual, keys in (
        ("matched_candidates.csv", choices, ["id", "policy", "matching_tolerance"]),
        ("cohort_status.csv", statuses, ["id", "matching_tolerance"]),
    ):
        expected = pd.read_csv(reference_dir / name, float_precision="round_trip")
        # CSV encodes an empty family list as a blank cell, parsed as NaN.
        expected["unmatched_target_families"] = expected["unmatched_target_families"].fillna("")
        compare_frames(actual.loc[actual.scenario_id.eq(base_id)], expected, keys)


def write_replays(iterator, directory):
    writer, chunks, verified = None, [], []
    try:
        for daily, proof in iterator:
            chunks.append(daily)
            verified.append(proof)
            if len(verified) % 256 == 0:
                print(f"  Canonical paths checked: {len(verified)}", flush=True)
            if len(chunks) == 64:
                table = pa.Table.from_pandas(pd.concat(chunks, ignore_index=True), preserve_index=False)
                if writer is None:
                    writer = pq.ParquetWriter(directory / "selected_daily.parquet", table.schema)
                writer.write_table(table)
                chunks = []
        if chunks:
            table = pa.Table.from_pandas(pd.concat(chunks, ignore_index=True), preserve_index=False)
            if writer is None:
                writer = pq.ParquetWriter(directory / "selected_daily.parquet", table.schema)
            writer.write_table(table)
        if writer is None:
            pd.DataFrame(columns=[*PATH_KEY, "day"]).to_parquet(directory / "selected_daily.parquet", index=False)
    finally:
        if writer is not None:
            writer.close()
    pd.DataFrame(verified, columns=[*PATH_KEY, "verified"]).to_csv(directory / "replay_checks.csv", index=False)
    return len(verified)


def verify_saved_sensitivity_run(directory):
    """Read-only boundary for downstream plotting/analysis, with no MLflow dependency."""
    directory = Path(directory)
    info = json.loads((directory / "run_info.json").read_text(encoding="utf-8"))
    if (info.get("status") != "FINISHED" or info.get("run_id") != directory.name
            or info.get("test_evaluated") is not False or not info.get("base_reproduced")
            or not info.get("artifact_sha256")):
        raise ValueError("Need a complete validation sensitivity run with base reproduction")
    for name, digest in info["artifact_sha256"].items():
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts or sha256_file(directory / relative) != digest:
            raise ValueError(f"Sensitivity artifact checksum/path mismatch: {name}")
    return info


def run_sensitivity(config_path=DEFAULT_CONFIG, output_root=OUTPUT_ROOT):
    config = load_sensitivity_config(config_path)
    calibration, split = load_calibration_config(), load_config()
    costs, service = load_inventory_cost_config(), load_service_config()
    forecast, features = load_quantile_config(FORECAST_CONFIG), load_feature_config()
    subset = pd.read_csv(REPO_ROOT / "configs" / "subset_ids.csv", usecols=["id"]).id
    if subset.isna().any() or subset.duplicated().any():
        raise ValueError("Subset ids must be unique and non-missing")
    plan = build_sensitivity_plan(config, calibration=calibration, split=split, costs=costs,
                                 service=service, forecast=forecast, n_series=len(subset))
    expected = {"calibration": asdict(calibration), "split": asdict(split), "costs": asdict(costs),
                "service": asdict(service), "input_sha256": sha256_file(LONG_PATH),
                "initial_orders": {}, "test_evaluated": False,
                "initial_rule": "ceil(train_mean_daily*(L+cover)+initial_k*train_std_L)"}
    reference_paths, reference_dir, provenance = verify_references(config, expected)
    long = redact_test_labels(pd.read_parquet(LONG_PATH, columns=list(SOURCE_COLUMNS)), split)
    if set(long.id) != set(subset):
        raise ValueError("Processed data must match the frozen subset")
    data = prepare_calibration_data(long, split)
    scenarios = scenario_grid(config)
    base = scenarios.loc[scenarios.lead_time_days.eq(calibration.lead_time_days)
                         & scenarios.annual_holding_rate.eq(costs.holding.annual_holding_rate)
                         & scenarios.fixed_order_cost.eq(costs.fixed_order_cost)
                         & scenarios.target_fill_rate.eq(service.primary_target)].iloc[0]
    tracking = replace(load_tracking_config(), experiment_name="week9-inventory-sensitivity")
    client, experiment_id = configure_tracking(tracking)
    active = client.create_run(experiment_id, tags={
        "mlflow.runName": "validation-full-sensitivity-grid", "stage": "inventory_sensitivity",
        "test_evaluated": "false", "scope": "retrospective_validation", **_git_tags(),
    })
    output = Path(output_root) / active.info.run_id
    output.mkdir(parents=True, exist_ok=False)
    started = perf_counter()
    info = {"schema_version": 1, "status": "RUNNING", "run_id": output.name,
            "test_evaluated": False, "base_reproduced": False, "completed_lead_times": []}
    protocol = {**expected, "sensitivity": asdict(config), "features": asdict(features),
                "forecast": asdict(forecast), "plan": plan, "sources": provenance,
                "scope": "retrospective_validation_matching_not_a_policy_recommendation",
                "base_scenario_id": base.scenario_id,
                "python": platform.python_version(),
                "libraries": {name: version(name) for name in ("numpy", "pandas", "lightgbm", "mlflow", "pyarrow")}}
    all_choices, all_statuses, leads = [], [], []
    try:
        write_json(output / "protocol.json", protocol)
        write_json(output / "run_info.json", info)
        scenarios.to_csv(output / "scenarios.csv", index=False)
        for name in SNAPSHOTS:
            destination = output / "snapshot" / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(REPO_ROOT / name, destination)
        shutil.copyfile(config_path, output / "snapshot" / "configs" / "inventory_sensitivity.toml")
        client.log_dict(active.info.run_id, normalized(protocol), "protocol.json")
        client.log_param(active.info.run_id, "scenario_count", config.scenario_count)
        forecast_tracking = replace(tracking, experiment_name="week9-cumulative-demand-quantiles")
        for lead in config.lead_time_days:
            print(f"[L={lead}] Preparing cumulative forecasts and inventory paths", flush=True)
            cfg = replace(calibration, lead_time_days=lead)
            lead_dir = output / f"lead_{lead:02d}"
            lead_dir.mkdir()
            forecasts, cache = verified_forecasts(long, split, forecast, features, cfg, forecast_tracking)
            source_run = client.get_run(cache["forecast_run_id"])
            if source_run.info.status != "FINISHED" or source_run.data.tags.get("test_evaluated") != "false":
                raise ValueError("Forecast source must be FINISHED and validation-only")
            forecasts.to_parquet(lead_dir / "cumulative_forecasts.parquet", index=False)
            write_json(lead_dir / "forecast_manifest.json", cache)
            diagnostics = cumulative_validation_diagnostics(forecasts, data, split, cfg.quantiles)
            diagnostics.to_csv(lead_dir / "forecast_diagnostics.csv", index=False)
            levels, actions, grid, initial = build_candidate_levels(data, split, cfg, forecasts)
            paths = candidate_results(data, split, cfg, levels, actions, grid, initial, costs)
            if lead == calibration.lead_time_days:
                compare_frames(paths, reference_paths, PATH_KEY)
                print("Base candidate table reproduced exactly", flush=True)
            paths.to_parquet(lead_dir / "candidate_paths.parquet", index=False)
            grid.to_csv(lead_dir / "candidate_grid.csv", index=False)
            np.savez_compressed(lead_dir / "thresholds.npz", levels=levels, actions=actions, initial=initial,
                                ids=np.array(data["ids"], dtype=str))
            block = scenarios.loc[scenarios.lead_time_days.eq(lead)]

            def progress(scenario):
                print(f"  {scenario['scenario_id']}: holding={scenario['annual_holding_rate']}; "
                      f"order_fee={scenario['fixed_order_cost']}; target={scenario['target_fill_rate']}", flush=True)

            choices, statuses = evaluate_lead_scenarios(paths, block, config.tolerances, costs, progress)
            choices.to_parquet(lead_dir / "matched_candidates.parquet", index=False)
            statuses.to_parquet(lead_dir / "cohort_status.parquet", index=False)
            if lead == calibration.lead_time_days:
                verify_base_choices(choices, statuses, reference_dir, base.scenario_id)
                info["base_reproduced"] = True
                print("Base matching reproduced exactly for both tolerances", flush=True)
            print(f"[L={lead}] Replaying unique selected paths with the original simulator", flush=True)
            iterator = replay_unique_choices(choices, paths, data=data, split=split, config=cfg,
                                              levels=levels, actions=actions, initial=initial, costs=costs)
            verified = write_replays(iterator, lead_dir)
            print(f"[L={lead}] Canonical paths verified: {verified}", flush=True)
            leads.append({"lead_time_days": lead, "candidate_series_paths": len(paths),
                          "canonical_paths_verified": verified, "forecast_rows": len(forecasts),
                          "forecast_run_id": cache["forecast_run_id"], "period_days": list(cfg.period_days)})
            info["completed_lead_times"].append(lead)
            write_json(output / "run_info.json", info)
            all_choices.append(choices)
            all_statuses.append(statuses)
        choices = pd.concat(all_choices, ignore_index=True)
        statuses = pd.concat(all_statuses, ignore_index=True)
        audit = audit_holding_rescaling(choices, statuses, scenarios, base_rate=costs.holding.annual_holding_rate)
        audit.to_csv(output / "holding_rescaling_checks.csv", index=False)
        tables = summarize_scenarios(choices, statuses, scenarios, config.tolerances, base.scenario_id)
        for name, table in tables.items():
            table.to_csv(output / name, index=False)
        # Sources/configuration must remain unchanged during the batch.
        verify_references(config, expected)
        for name in SNAPSHOTS:
            if sha256_file(REPO_ROOT / name) != sha256_file(output / "snapshot" / name):
                raise RuntimeError(f"Code/configuration changed while running: {name}")
        if sha256_file(config_path) != sha256_file(output / "snapshot/configs/inventory_sensitivity.toml"):
            raise RuntimeError("Sensitivity configuration changed while running")
        if sha256_file(LONG_PATH) != expected["input_sha256"]:
            raise RuntimeError("Input data changed while running")
        hashes = {p.relative_to(output).as_posix(): sha256_file(p) for p in output.rglob("*")
                  if p.is_file() and p.name != "run_info.json"}
        info.update(status="FINISHED", scenario_count=len(scenarios), comparisons=plan["matching_comparisons"],
                    candidate_series_paths=sum(v["candidate_series_paths"] for v in leads),
                    canonical_paths_verified=sum(v["canonical_paths_verified"] for v in leads),
                    matched_choice_rows=len(choices), cohort_status_rows=len(statuses), leads=leads,
                    holding_rescaling_checks=len(audit), elapsed_seconds=perf_counter() - started,
                    table_rows={name: len(table) for name, table in tables.items()}, artifact_sha256=hashes)
        write_json(output / "run_info.json", info)
        verify_saved_sensitivity_run(output)
        for path in sorted(output.rglob("*")):
            if path.is_file():
                parent = path.parent.relative_to(output).as_posix()
                client.log_artifact(output.name, str(path), artifact_path=None if parent == "." else parent)
        client.log_metric(output.name, "scenario_count", len(scenarios))
        client.log_metric(output.name, "canonical_paths_verified", info["canonical_paths_verified"])
        # Download every artifact to verify persisted MLflow bytes, not only local files.
        with tempfile.TemporaryDirectory(dir=REPO_ROOT / "data/processed") as temp:
            for name, digest in {**hashes, "run_info.json": sha256_file(output / "run_info.json")}.items():
                downloaded = client.download_artifacts(output.name, name, dst_path=temp)
                if sha256_file(downloaded) != digest:
                    raise RuntimeError(f"MLflow artifact round-trip mismatch: {name}")
        client.set_terminated(output.name, status="FINISHED")
    except Exception as error:
        info.update(status="FAILED", error=f"{type(error).__name__}: {error}", elapsed_seconds=perf_counter() - started)
        write_json(output / "run_info.json", info)
        client.set_terminated(output.name, status="FAILED")
        print(f"FAILED run preserved for diagnosis: {output}", flush=True)
        raise
    print(f"Run ID: {output.name}; status: {client.get_run(output.name).info.status}")
    print(f"Validation: {len(subset)} series x {plan['validation_days']} days; test_evaluated=false")
    print(f"Scenarios: {len(scenarios)}; matched-service comparisons: {plan['matching_comparisons']}")
    print(f"Inventory paths: {info['candidate_series_paths']}; canonical replays: {info['canonical_paths_verified']}")
    print(f"Base reproduced: {info['base_reproduced']}; zero-fee rescaling checks: {len(audit)} passed")
    print(f"Output directory: {output}")
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    args = parser.parse_args()
    run_sensitivity(args.config)


if __name__ == "__main__":
    main()
