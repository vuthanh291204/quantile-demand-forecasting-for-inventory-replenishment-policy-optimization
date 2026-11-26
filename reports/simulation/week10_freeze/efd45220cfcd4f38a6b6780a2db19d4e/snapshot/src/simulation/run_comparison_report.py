"""Export week 8 comparison tables and HTML from confirmed student results.

Run: python -m src.simulation.run_comparison_report
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import tomllib
from pathlib import Path
from uuid import uuid4

import pandas as pd

from src.data.split import REPO_ROOT
from src.forecast.demo_artifacts import sha256
from src.simulation.comparison_report import (
    build_comparison_tables,
    verify_saved_run,
    write_comparison_html,
)

DEFAULT_CONFIG = REPO_ROOT / "configs" / "inventory_comparison.toml"
OUTPUT_ROOT = REPO_ROOT / "reports" / "simulation" / "week8_comparison"


def run_report(config_path=DEFAULT_CONFIG, output_root=OUTPUT_ROOT):
    with Path(config_path).open("rb") as stream:
        sources = tomllib.load(stream)["sources"]
    if set(sources) != {"matching_run", "inventory_review_run"} or any(
            not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{32}", value) for value in sources.values()):
        raise ValueError("Need two explicitly pinned source run ids")
    matching_dir = REPO_ROOT / "reports/simulation/week8_service_matching" / sources["matching_run"]
    review_dir = REPO_ROOT / "reports/simulation/week8_inventory_review" / sources["inventory_review_run"]
    matching, review = verify_saved_run(matching_dir), verify_saved_run(review_dir)
    if (matching.get("inventory_simulated") is not False
            or matching.get("scope") != "retrospective_validation_matching; not_a_causal_policy_recommendation"
            or review.get("arithmetic_audit") != "passed"):
        raise ValueError("Source roles do not match confirmed service analysis and diagnostic review")
    receipt_path = review_dir.parent / "student_confirmation.json"
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    if (receipt.get("student_run_id") != sources["inventory_review_run"]
            or receipt.get("student_confirmed_viewing_all_figures") is not True
            or receipt.get("figure_sha256") != {name: sha256(review_dir / name) for name in ("low.png", "middle.png", "high.png")}):
        raise ValueError("Diagnostic review does not have the confirmed figure receipt")
    selected = pd.read_csv(matching_dir / "matched_candidates.csv", float_precision="round_trip")
    statuses = pd.read_csv(matching_dir / "cohort_status.csv", float_precision="round_trip")
    summary = json.loads((matching_dir / "comparison_summary.json").read_text(encoding="utf-8"))
    tables = build_comparison_tables(selected, statuses, summary, matching["source_protocol"])
    output = Path(output_root) / uuid4().hex
    output.mkdir(parents=True, exist_ok=False)
    for name, frame in tables.items():
        frame.to_csv(output / name, index=False)
    link = os.path.relpath(review_dir / "report.html", output).replace("\\", "/")
    write_comparison_html(tables, matching, output / "report.html", review_link=link)
    for relative in ("src/simulation/comparison_report.py", "src/simulation/run_comparison_report.py"):
        path = output / "snapshot" / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPO_ROOT / relative, path)
    path = output / "snapshot/configs/inventory_comparison.toml"
    path.parent.mkdir(parents=True)
    shutil.copyfile(config_path, path)
    info = {"schema_version": 1, "status": "FINISHED", "run_id": output.name, "sources": sources,
            "source_protocol": matching["source_protocol"], "source_rows": {"selected": len(selected), "statuses": len(statuses)},
            "source_metadata_sha256": {"matching": sha256(matching_dir / "run_info.json"),
                                       "review": sha256(review_dir / "run_info.json"), "review_confirmation": sha256(receipt_path)},
            "model_trained": False, "inventory_simulated": False, "test_evaluated": False,
            "new_parameter_selection": False, "product_milestone_complete": False,
            "scope": "confirmed_retrospective_validation_comparison_tables",
            "table_rows": {name: len(frame) for name, frame in tables.items()},
            "artifact_sha256": {name: sha256(output / name) for name in (*tables, "report.html")},
            "snapshot_sha256": {path.relative_to(output).as_posix(): sha256(path)
                                for path in (output / "snapshot").rglob("*") if path.is_file()}}
    (output / "run_info.json").write_text(json.dumps(info, indent=2, allow_nan=False), encoding="utf-8")
    print(f"Output directory: {output}")
    for name, frame in tables.items():
        print(f"{name}: rows={len(frame)}")
    main = tables["comparison_costs.csv"].loc[lambda frame: frame.population.eq("exact")]
    for row in main.to_dict("records"):
        print(f"Exact {row['policy']}: n={row['n_series']}; mean_cost={row['mean_total_cost']}; macro_fill={row['macro_unit_fill_rate']}")
    print("Confirmed outputs only; no new training, simulation, parameter selection or test evaluation. Streamlit remains next.")
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    args = parser.parse_args()
    run_report(args.config)


if __name__ == "__main__":
    main()
