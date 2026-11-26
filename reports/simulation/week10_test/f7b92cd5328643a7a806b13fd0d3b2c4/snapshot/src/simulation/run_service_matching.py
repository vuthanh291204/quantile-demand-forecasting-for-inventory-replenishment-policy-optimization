"""Compare saved week 6 candidates at matched attained service; validation only.

Run: python -m src.simulation.run_service_matching
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import tomllib
from pathlib import Path
from uuid import uuid4

import pandas as pd

from src.data.split import REPO_ROOT
from src.forecast.demo_artifacts import sha256
from src.simulation.report_costs import load_report_inputs
from src.simulation.service_matching import (
    match_service_candidates,
    matching_fraction,
    summarize_matches,
)

DEFAULT_CONFIG = REPO_ROOT / "configs" / "inventory_matching.toml"
OUTPUT_ROOT = REPO_ROOT / "reports" / "simulation" / "week8_service_matching"


def run_matching(config_path=DEFAULT_CONFIG, output_root=OUTPUT_ROOT):
    with Path(config_path).open("rb") as stream:
        config = tomllib.load(stream)
    sources, settings = config["sources"], config["matching"]
    if set(sources) != {"calibration_run", "sanity_run"} or any(
            not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{32}", value) for value in sources.values()):
        raise ValueError("Need two pinned source run ids")
    target = settings["target_fill_rate"]
    matching_fraction(target, "target", positive=True)
    tolerances = settings["tolerances"]
    fractions = [matching_fraction(value, "tolerance") for value in tolerances]
    if not fractions or fractions[0] != 0 or fractions != sorted(set(fractions)):
        raise ValueError("Tolerances must start with exact matching and increase uniquely")
    calibration = REPO_ROOT / "reports" / "simulation" / "week6_calibration" / sources["calibration_run"]
    sanity = REPO_ROOT / "reports" / "simulation" / "week6_service_sanity" / sources["sanity_run"]
    _, protocol, source_info, _, provenance = load_report_inputs(calibration, sanity)
    if target != protocol["service"]["primary_target"]:
        raise ValueError("Matching target must equal the confirmed primary target")
    candidates_path = calibration / "candidates_valid.csv"
    candidates = pd.read_csv(candidates_path, float_precision="round_trip")
    if sha256(candidates_path) != provenance["calibration_sha256"]["candidates_valid.csv"]:
        raise ValueError("Source candidates changed after provenance verification")
    choices, statuses, summary = [], [], []
    exact_ids = None
    for tolerance in tolerances:
        selected, status = match_service_candidates(candidates, target=target, tolerance=tolerance)
        if exact_ids is None:
            exact_ids = set(status.loc[status["match_status"].eq("matched"), "id"])
        choices.append(selected)
        statuses.append(status)
        summary.append({"matching_tolerance": tolerance, "matched_cohort": summarize_matches(selected, status),
                        "on_exact_cohort": summarize_matches(selected, status, cohort=exact_ids)})
    output = Path(output_root) / uuid4().hex
    output.mkdir(parents=True, exist_ok=False)
    pd.concat(choices, ignore_index=True).to_csv(output / "matched_candidates.csv", index=False)
    pd.concat(statuses, ignore_index=True).to_csv(output / "cohort_status.csv", index=False)
    (output / "comparison_summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False), encoding="utf-8")
    for relative in ("src/simulation/service_matching.py", "src/simulation/run_service_matching.py",
                     "src/simulation/service_sanity.py", "src/simulation/report_costs.py"):
        path = output / "snapshot" / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPO_ROOT / relative, path)
    path = output / "snapshot" / "configs" / "inventory_matching.toml"
    path.parent.mkdir(parents=True)
    shutil.copyfile(config_path, path)
    info = {"schema_version": 1, "status": "FINISHED", "run_id": output.name,
            "sources": provenance, "source_protocol": protocol, "matching": settings,
            "source_candidate_series_runs": len(candidates), "source_n_series": source_info["n_series"],
            "scope": "retrospective_validation_matching; not_a_causal_policy_recommendation",
            "model_trained": False, "inventory_simulated": False, "test_evaluated": False,
            "selection_rule": "smallest_joint_upper_fulfilled_then_family_min_cost; ties fulfilled/orders/id",
            "config_sha256": sha256(config_path),
            "artifact_sha256": {name: sha256(output / name) for name in (
                "matched_candidates.csv", "cohort_status.csv", "comparison_summary.json")},
            "snapshot_sha256": {path.relative_to(output).as_posix(): sha256(path)
                                for path in (output / "snapshot").rglob("*") if path.is_file()}}
    (output / "run_info.json").write_text(json.dumps(info, indent=2, allow_nan=False), encoding="utf-8")
    print(f"Output directory: {output}")
    print(f"Reused validation candidates: {len(candidates)}; series={source_info['n_series']}; target={target:.2%}")
    for part in summary:
        result = part["matched_cohort"]
        print(f"Tolerance={part['matching_tolerance']:.6f}: {result['statuses']}; "
              f"max attained gap={result['max_gap_percentage_points']} percentage points")
        for row in result["costs"]:
            print(f"  {row['policy']}: n={row['n_series']}; mean_cost={row['mean_total_cost']}; "
                  f"macro_fill_rate={row['macro_unit_fill_rate']}")
    print("Exact is primary; tolerance matching is supplementary. Different cohorts must not be compared as a tolerance effect.")
    print("Retrospective validation comparison; no training, simulation or test evaluation.")
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    args = parser.parse_args()
    run_matching(args.config)


if __name__ == "__main__":
    main()
