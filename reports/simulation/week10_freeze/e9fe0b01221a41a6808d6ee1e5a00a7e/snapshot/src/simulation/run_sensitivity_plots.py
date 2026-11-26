"""Export reproducible week 9 figures from one confirmed sensitivity run.

Run: python -m src.simulation.run_sensitivity_plots
No training, simulation, policy tuning or test-label access is performed.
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

from src.data.split import REPO_ROOT
from src.forecast.demo_artifacts import sha256
from src.simulation.sensitivity_plots import (
    build_plot_tables,
    load_plot_inputs,
    plot_sensitivity,
    write_plot_html,
)

DEFAULT_CONFIG = REPO_ROOT / "configs" / "inventory_sensitivity_plots.toml"
SOURCE_ROOT = REPO_ROOT / "reports/simulation/week9_sensitivity"
OUTPUT_ROOT = REPO_ROOT / "reports/simulation/week9_sensitivity_plots"


def run_plots(config_path=DEFAULT_CONFIG, output_root=OUTPUT_ROOT):
    with Path(config_path).open("rb") as stream:
        settings = tomllib.load(stream)
    run_id = settings["source"]["run_id"]
    if not isinstance(run_id, str) or not re.fullmatch("[0-9a-f]{32}", run_id):
        raise ValueError("Need one pinned source run id, never latest or an arbitrary path")
    source = SOURCE_ROOT / run_id
    source_digest = sha256(source / "run_info.json")
    print("[1/3] Verifying the confirmed source, full grid and archived summaries", flush=True)
    info, protocol, choices, statuses, scenarios = load_plot_inputs(source)
    print("[2/3] Computing common-cohort curves without changing policy choices", flush=True)
    tables = build_plot_tables(choices, statuses, scenarios, protocol)
    output = Path(output_root) / uuid4().hex
    output.mkdir(parents=True, exist_ok=False)
    receipt = {"schema_version": 1, "run_id": output.name, "status": "RUNNING", "source_run": run_id,
               "source_run_info_sha256": source_digest, "test_evaluated": False,
               "model_trained": False, "inventory_simulated": False,
               "cost_matching_tolerance": 0.0, "scenario_count": len(scenarios),
               "source_artifact_sha256": info["artifact_sha256"],
               "selection_scope": "common_SKU_intersection_within_each_plot_panel",
               "human_visual_confirmation": "pending"}
    try:
        for name, table in tables.items():
            table.to_csv(output / name, index=False)
        for name in ("src/simulation/sensitivity_plots.py", "src/simulation/run_sensitivity_plots.py",
                     "src/simulation/run_sensitivity.py", "src/simulation/service_matching.py"):
            dest = output / "snapshot" / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(REPO_ROOT / name, dest)
        dest = output / "snapshot/configs/inventory_sensitivity_plots.toml"
        dest.parent.mkdir(parents=True)
        shutil.copyfile(config_path, dest)
        print("[3/3] Rendering PNG/SVG and an HTML review page", flush=True)
        figures = plot_sensitivity(tables, protocol, output, run_id)
        source_link = os.path.relpath(source / "run_info.json", output).replace(os.sep, "/")
        write_plot_html(output / "report.html", figures, tables, run_id, source_link)
        # Keep source results immutable, even if edited externally during export.
        if sha256(source / "run_info.json") != source_digest:
            raise RuntimeError("Source run metadata changed during export")
        for name, digest in info["artifact_sha256"].items():
            if sha256(source / name) != digest:
                raise RuntimeError(f"Source artifact changed during export: {name}")
        receipt.update(status="FINISHED", figures=figures, table_rows={name: len(df) for name, df in tables.items()},
                       artifact_sha256={p.relative_to(output).as_posix(): sha256(p)
                                        for p in output.rglob("*") if p.is_file()})
    except Exception as error:
        receipt.update(status="FAILED", error=f"{type(error).__name__}: {error}")
        raise
    finally:
        (output / "run_info.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False, allow_nan=False), encoding="utf-8")
    print(f"Plot run: {output.name}; status: FINISHED; source: {run_id}")
    print(f"Source scenarios: {len(scenarios)}; figures: {len(figures)} PNG + {len(figures)} SVG")
    print(f"Plot points: {len(tables['plot_points.csv'])}; overview scenarios: {len(tables['grid_overview.csv'])}")
    print("Exact matching is primary; shared cohorts do not imply identical service across parameter values.")
    print("No model training, inventory simulation or test evaluation. Human visual confirmation: pending.")
    print(f"Open report: {output / 'report.html'}")
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    args = parser.parse_args()
    run_plots(args.config)


if __name__ == "__main__":
    main()
