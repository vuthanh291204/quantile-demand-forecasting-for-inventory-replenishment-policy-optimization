"""Audit validation evidence and bind the test executor to committed code."""

from __future__ import annotations

import json
import re
import subprocess
import tomllib
from dataclasses import replace
from importlib.metadata import version
from pathlib import Path

import pandas as pd

from src.data.split import SplitConfig
from src.forecast.demo_artifacts import sha256
from src.simulation.calibration import load_calibration_config, prepare_calibration_data
from src.simulation.experiment_freeze import annotate_test_state, audit_freeze
from src.simulation.frozen_test import STATE, unique_frozen_paths
from src.simulation.reproduction import (
    load_validation_with_calendar,
    verify_freeze_candidate,
)
from src.simulation.run_sensitivity import compare_frames, verify_saved_sensitivity_run

CONFIRMATION = "reports/simulation/week10_reproduction_student_confirmation.json"
PROTOCOL = "docs/week10_test_protocol.md"
EXPECTED_TEST = {"first_day": 1774, "last_day": 1941, "known_calendar_end": 1962,
    "policies": ["fixed", "historical", "quantile"], "selection": "frozen_validation_choices_only",
    "comparison": "common_validation_cohort_keep_test_failures",
    "equal_service": "passive_equal_fulfilled_positive_demand", "execute_requires_committed_code": True,
    "seal_before_loading_test_labels": True}


def git(root, *args):
    return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, text=True).stdout.strip()


def load_test_settings(path):
    with Path(path).open("rb") as stream:
        settings = tomllib.load(stream)
    sources = settings.get("sources", {})
    if (settings.get("test") != EXPECTED_TEST or set(sources) != {"freeze_run", "reproduction_run", "reproduction_commit"}
            or any(not re.fullmatch(r"[0-9a-f]{32}", sources.get(name, "")) for name in ("freeze_run", "reproduction_run"))
            or not re.fullmatch(r"[0-9a-f]{40}", sources.get("reproduction_commit", ""))):
        raise ValueError("Need the complete predeclared frozen test protocol")
    return settings


def verify_archive(directory):
    directory = Path(directory)
    info = json.loads((directory / "run_info.json").read_text(encoding="utf-8"))
    if info.get("run_id") != directory.name or info.get("status") != "FINISHED" or not info.get("artifact_sha256"):
        raise ValueError("Need a FINISHED archive with artifact checksums")
    for name, digest in info["artifact_sha256"].items():
        relative = Path(name)
        target = directory / relative
        if (relative.is_absolute() or ".." in relative.parts or not target.resolve().is_relative_to(directory.resolve())
                or sha256(target) != digest):
            raise ValueError(f"Archived checksum/path mismatch: {name}")
    return info


def load_test_context(root, settings):
    root = Path(root)
    sources = settings["sources"]
    base = root / "reports/simulation"
    freeze = base / "week10_freeze" / sources["freeze_run"]
    reproduction = base / "week10_reproduction" / sources["reproduction_run"]
    freeze_info, manifest = verify_freeze_candidate(freeze, root)
    reproduced = verify_archive(reproduction)
    if (reproduced.get("source_freeze") != freeze.name or reproduced.get("fresh_training_reproduced") is not True
            or any(reproduced.get(k) is not False for k in ("test_evaluated", "test_labels_loaded", "ready_for_test"))
            or reproduced.get("n_model_fits") != 54 or reproduced.get("forecast_rows") != 598752
            or reproduced.get("candidate_paths_reproduced") != 96228 or reproduced.get("n_frozen_choices") != 72171):
        raise ValueError("Need the complete fresh validation reproduction before test")
    confirmation = json.loads((root / CONFIRMATION).read_text(encoding="utf-8"))
    committed = json.loads(git(root, "show", f"{sources['reproduction_commit']}:{CONFIRMATION}"))
    if (confirmation != committed or confirmation.get("student_run") != reproduction.name
            or confirmation.get("source_freeze") != freeze.name
            or confirmation.get("run_info_sha256") != sha256(reproduction / "run_info.json")
            or confirmation.get("student_confirmed_report_visible") is not True
            or confirmation.get("scientific_results_equal") is not True):
        raise ValueError("Need the committed student confirmation of this reproduction source")
    git(root, "merge-base", "--is-ancestor", sources["reproduction_commit"], "HEAD")
    for path in (reproduction / "snapshot").rglob("*"):
        if path.is_file() and sha256(path) != sha256(root / path.relative_to(reproduction / "snapshot")):
            raise ValueError("Reproduction implementation/protocol changed after confirmation")
    source = base / "week9_sensitivity" / freeze_info["sources"]["sensitivity_run"]
    source_info = verify_saved_sensitivity_run(source)
    if (sha256(source / "run_info.json") != manifest["source_info_sha256"]
            or {name: version(name) for name in manifest["libraries"]} != manifest["libraries"]
            or sha256(root / "data/processed/subset_long.parquet") != manifest["input_sha256"]
            or sha256(root / "data/raw/calendar.csv") != manifest["known_calendar_sha256"]):
        raise ValueError("Frozen data, environment or validation source changed")
    reproduction_protocol = json.loads((reproduction / "protocol.json").read_text(encoding="utf-8"))
    if (reproduction_protocol["freeze_info_sha256"] != sha256(freeze / "run_info.json")
            or reproduction_protocol["freeze_manifest_sha256"] != sha256(freeze / "freeze_manifest.json")):
        raise ValueError("Fresh reproduction does not bind the current freeze")
    checks = pd.read_csv(reproduction / "forecast_checks.csv")
    if len(checks) != 18 or not checks.within_tolerance.all():
        raise ValueError("Incomplete fresh forecast comparison evidence")
    frozen = pd.read_parquet(freeze / "frozen_choices.parquet")
    compare_frames(pd.read_parquet(reproduction / "reproduced_frozen_choices.parquet"), frozen,
                   ["scenario_id", "id", "policy"])
    scenarios = pd.read_csv(source / "scenarios.csv", float_precision="round_trip")
    # Execute the base first, then the remaining predeclared scenarios; never order by test outcomes.
    scenarios = pd.concat([scenarios.loc[scenarios.scenario_id.eq("scenario_010")],
                           scenarios.loc[scenarios.scenario_id.ne("scenario_010")].sort_values("scenario_id")], ignore_index=True)
    ordering = dict(zip(scenarios.scenario_id, range(len(scenarios))))
    frozen = frozen.assign(_order=frozen.scenario_id.map(ordering)).sort_values(["_order", "id", "policy"]).drop(columns="_order")
    split = SplitConfig(**manifest["source_protocol"]["split"])
    if split.valid_end + 1 != settings["test"]["first_day"] or split.last_day != settings["test"]["last_day"]:
        raise ValueError("Test boundaries disagree with the frozen split")
    cfg = load_calibration_config(freeze / "snapshot/configs/inventory_calibration.toml")
    return {"root": root, "settings": settings, "freeze": freeze, "reproduction": reproduction,
            "source": source, "manifest": manifest, "freeze_info": freeze_info, "reproduction_info": reproduced,
            "source_info": source_info, "split": split, "calibration": cfg, "frozen": frozen, "scenarios": scenarios,
            "source_metadata_sha256": {name: sha256(folder / "run_info.json") for name, folder in
                                       (("freeze", freeze), ("reproduction", reproduction), ("source", source))}}


def audit_past_test_state(context):
    root, split, frozen = context["root"], context["split"], context["frozen"]
    # The parquet filter remains valid_end=1773 even while known calendar extends to 1962.
    extension = context["settings"]["test"]["known_calendar_end"] - split.valid_end
    long = load_validation_with_calendar(root / "data/processed/subset_long.parquet", root / "data/raw/calendar.csv", split, extension)
    data = prepare_calibration_data(long, split)
    prices = long.loc[long.d.eq(f"d_{split.valid_end}")].set_index("id").sell_price.reindex(data["ids"]).to_numpy(float)
    for lead in sorted(frozen.lead_time_days.unique()):
        group = frozen.loc[frozen.lead_time_days.eq(lead)]
        reconstructed, _ = annotate_test_state(group.drop(columns=STATE), data, split,
            replace(context["calibration"], lead_time_days=int(lead)), prices)
        compare_frames(reconstructed, group, ["scenario_id", "id", "policy"])
    coverage, cohorts = audit_freeze(frozen, context["scenarios"], data["ids"])
    compare_frames(cohorts, pd.read_csv(context["freeze"] / "test_cohorts.csv"), ["scenario_id", "id"])
    return coverage, cohorts, unique_frozen_paths(frozen)


def execution_hashes(context):
    root = context["root"]
    names = set(context["manifest"]["code_sha256"])
    names.update(p.relative_to(root).as_posix() for directory in ("src", "app", "tests")
                 for p in (root / directory).rglob("*.py") if "__pycache__" not in p.parts)
    names.update(p.relative_to(root).as_posix() for p in (root / "configs").rglob("*") if p.suffix in (".toml", ".csv"))
    names.update(("requirements-lock.txt", CONFIRMATION, PROTOCOL))
    return {name: sha256(root / name) for name in sorted(names)}


def execution_git_state(root, files):
    tracked = set(git(root, "ls-files").splitlines())
    missing = sorted(set(files) - tracked)
    dirty = git(root, "diff", "HEAD", "--name-only", "--", *files).splitlines()
    return {"commit": git(root, "rev-parse", "HEAD"), "untracked_execution_files": missing,
            "changed_execution_files": dirty, "execution_code_committed": not missing and not dirty}


def ensure_execution_committed(state):
    if not state["execution_code_committed"]:
        raise ValueError("Test execution is blocked until the student confirms preparation and all execution code is committed")


def verify_context_unchanged(context, hashes):
    for name, digest in context["source_metadata_sha256"].items():
        if sha256(context[name] / "run_info.json") != digest:
            raise ValueError("Archived source metadata changed during execution")
    for folder, info in ((context["freeze"], context["freeze_info"]),
                         (context["reproduction"], context["reproduction_info"]), (context["source"], context["source_info"])):
        for name, digest in info["artifact_sha256"].items():
            if sha256(folder / name) != digest:
                raise ValueError("Archived validation source changed during test preparation/execution")
    for name, digest in hashes.items():
        if sha256(context["root"] / name) != digest:
            raise ValueError(f"Execution code changed: {name}")
    for name, key in (("data/processed/subset_long.parquet", "input_sha256"), ("data/raw/calendar.csv", "known_calendar_sha256")):
        if sha256(context["root"] / name) != context["manifest"][key]:
            raise ValueError("Frozen input bytes changed")
