"""Record a completed GRU training directory in MLflow without retraining.

Run: python -m src.forecast.log_gru
The MLflow start time is the import time. Training times come from the source.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import time
import tomllib
from dataclasses import replace
from importlib.metadata import version
from pathlib import Path, PurePosixPath

import mlflow
import numpy as np
import pandas as pd

from src.data.direct_features import FORECAST_KEYS
from src.data.features import FeatureConfig
from src.data.split import REPO_ROOT, SplitConfig
from src.data.torch_windows import WindowConfig
from src.forecast.gru_model import GRUConfig, load_gru_checkpoint
from src.forecast.quantile_model import quantile_name
from src.forecast.train_gru import TrainingConfig
from src.tracking import _git_tags, configure_tracking, load_tracking_config

ARTIFACT_FILES = {
    "best_checkpoint.pt", "history.csv", "forecasts_valid_first_window.csv", "selection_per_series.csv",
}
EPOCH_METRICS = (
    "train_raw_pinball", "validation_clipped_pinball", "validation_raw_pinball",
    "best_validation_pinball", "epochs_without_improvement", "train_seconds", "validation_seconds",
)


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _source_file(root, relative):
    if not isinstance(relative, str) or "\\" in relative or ".." in PurePosixPath(relative).parts:
        raise ValueError("Invalid relative artifact path")
    path = (root / relative).resolve()
    if not path.is_relative_to(root.resolve()) or not path.is_file():
        raise ValueError(f"Missing or out-of-directory source file: {relative}")
    return path


def _close(actual, expected, name):
    if not math.isfinite(float(actual)) or not math.isclose(float(actual), float(expected), rel_tol=1e-12, abs_tol=1e-12):
        raise ValueError(f"Source disagrees on {name}")


def validate_training_source(source_dir):
    """Check hashes and cross-check history/config/checkpoint before creating a run.

    This audit does not run a forward pass or read demand labels again.
    Archived snapshots need not match the current working tree.
    """
    root = Path(source_dir).resolve()
    info_path = _source_file(root, "run_info.json")
    info = json.loads(info_path.read_text(encoding="utf-8"))
    if (info.get("schema_version") != 1 or info.get("status") != "FINISHED"
            or info.get("stage") != "first_validation_epoch_selection"
            or info.get("full_training_completed") is not True
            or info.get("checkpoint_reload_passed") is not True
            or info.get("validation_scored") is not True or info.get("test_evaluated") is not False
            or info.get("selection_is_independent_evaluation") is not False):
        raise ValueError("Need a completed first-window GRU selection run, not smoke/test results")
    if set(info.get("artifact_sha256", {})) != ARTIFACT_FILES:
        raise ValueError("Incomplete source artifact manifest")
    snapshots = info.get("snapshot_sha256", {})
    if not {"src/forecast/train_gru.py", "src/forecast/gru_model.py", "src/evaluation/gru_validation.py",
            "configs/subset_ids.csv", "configs/gru_training.toml", "requirements-lock.txt"}.issubset(snapshots):
        raise ValueError("Incomplete source code/config snapshots")
    files = {"training/run_info.json": info_path,
             "configs/effective_config.json": _source_file(root, "effective_config.json")}
    for name, expected in info["artifact_sha256"].items():
        path = _source_file(root, name)
        if _sha(path) != expected:
            raise ValueError(f"Artifact checksum mismatch: {name}")
        folder = "model" if name.endswith(".pt") else "training" if name == "history.csv" else "results"
        files[f"{folder}/{name}"] = path
    for name, expected in snapshots.items():
        path = _source_file(root, f"snapshot/{name}")
        if _sha(path) != expected:
            raise ValueError(f"Snapshot checksum mismatch: {name}")
        files[f"snapshot/{name}"] = path
    effective = json.loads(files["configs/effective_config.json"].read_text(encoding="utf-8"))
    if effective != info["effective_config"]:
        raise ValueError("Effective configuration disagrees with run_info")
    split, cfg = SplitConfig(**effective["split"]), GRUConfig(**effective["model"])
    windows, settings = WindowConfig(**effective["windows"]), TrainingConfig(**effective["training"])
    features = FeatureConfig(**effective["features"])
    if (cfg.horizon != windows.horizon or cfg.horizon != split.horizon
            or cfg.lookback_days != windows.lookback_days
            or info["fit_end_day"] != split.train_end
            or info["selection_start_day"] != split.train_end + 1
            or info["selection_end_day"] != split.train_end + cfg.horizon
            or info["selection_end_day"] > split.valid_end):
        raise ValueError("Source selection dates/configurations disagree")

    history = pd.read_csv(root / "history.csv")
    n_epochs = len(history)
    if (n_epochs == 0 or n_epochs != info["stopped_epoch"] or n_epochs > settings.max_epochs
            or history["epoch"].tolist() != list(range(1, n_epochs + 1))
            or not np.isfinite(history.to_numpy(dtype=float)).all() or (history < 0).any().any()):
        raise ValueError("Invalid or incomplete epoch history")
    best, best_epoch, wait = math.inf, 0, 0
    for row in history.to_dict("records"):
        score = row["validation_clipped_pinball"]
        if score < best:
            best, best_epoch, wait = score, int(row["epoch"]), 0
        else:
            wait += 1
        _close(row["best_validation_pinball"], best, "epoch best score")
        if (row["best_epoch"] != best_epoch or row["epochs_without_improvement"] != wait
                or (wait >= settings.patience_epochs and row["epoch"] < n_epochs)):
            raise ValueError("History violates the documented early-stopping rule")
    reason = "patience" if wait >= settings.patience_epochs else "max_epochs"
    if (info["best_epoch"] != best_epoch or info["stop_reason"] != reason
            or (reason == "max_epochs" and n_epochs != settings.max_epochs)):
        raise ValueError("Source best epoch/stop reason disagrees with history")
    _close(info["best_validation_pinball"], best, "selected score")
    if (not history["train_samples"].eq(info["train_windows"]).all()
            or not history["optimizer_steps"].eq(math.ceil(info["train_windows"] / windows.batch_size)).all()
            or history["optimizer_steps"].sum() != info["optimizer_steps"]
            or info["train_target_days"] != info["train_windows"] * cfg.horizon):
        raise ValueError("Source training sample/step counts disagree")

    model, metadata = load_gru_checkpoint(root / "best_checkpoint.pt")
    if (model.cfg != cfg or model.vocabulary.fit_end_day != split.train_end
            or metadata.get("full_training_completed") is not True
            or metadata.get("best_epoch") != best_epoch
            or metadata.get("fit_end_day") != split.train_end
            or metadata.get("selection_end_day") != info["selection_end_day"]
            or metadata.get("test_evaluated") is not False):
        raise ValueError("Checkpoint metadata/configuration disagrees with source")
    _close(metadata["best_validation_pinball"], best, "checkpoint selection score")
    del model
    forecasts = pd.read_csv(root / "forecasts_valid_first_window.csv", parse_dates=["date"])
    scores = pd.read_csv(root / "selection_per_series.csv")
    ids = pd.read_csv(files["snapshot/configs/subset_ids.csv"])["id"]
    if ids.isna().any() or ids.duplicated().any():
        raise ValueError("Invalid archived subset IDs")
    expected_keys = pd.MultiIndex.from_product(
        [sorted(ids), range(split.train_end + 1, info["selection_end_day"] + 1)], names=["id", "day"],
    )
    keys = pd.MultiIndex.from_frame(forecasts[["id", "day"]])
    columns = [f"{quantile_name(q)}{suffix}" for q in cfg.quantiles for suffix in ("_raw", "")]
    if (set(forecasts) != set(FORECAST_KEYS + columns) or keys.has_duplicates
            or not keys.sort_values().equals(expected_keys.sort_values())
            or len(ids) != info["n_series"] or len(forecasts) != info["forecast_rows"]
            or not forecasts["origin_day"].eq(split.train_end).all()
            or not forecasts["horizon"].eq(forecasts["day"] - split.train_end).all()
            or not np.isfinite(forecasts[columns].to_numpy()).all()):
        raise ValueError("Incomplete or inconsistent source forecasts")
    for q in cfg.quantiles:
        name = quantile_name(q)
        if not np.array_equal(forecasts[name], np.maximum(forecasts[f"{name}_raw"], 0)):
            raise ValueError("Source clipped predictions do not match raw values")
    score_keys = pd.MultiIndex.from_frame(scores[["variant", "id"]])
    expected_scores = pd.MultiIndex.from_product([["clipped", "raw"], sorted(ids)], names=["variant", "id"])
    loss_columns = [f"pinball_{quantile_name(q)}" for q in cfg.quantiles]
    if (score_keys.has_duplicates or not score_keys.sort_values().equals(expected_scores.sort_values())
            or not np.isfinite(scores[[*loss_columns, "pinball_mean", "n_evaluated"]].to_numpy()).all()
            or (scores[[*loss_columns, "pinball_mean"]] < 0).any().any()
            or not np.allclose(scores[loss_columns].mean(axis=1), scores["pinball_mean"], rtol=1e-12, atol=1e-12)):
        raise ValueError("Incomplete or inconsistent per-series selection scores")
    dates = forecasts["date"].dt
    open_days = ~(dates.month.eq(features.closed_month) & dates.day.eq(features.closed_day))
    n_open = forecasts.assign(open_day=open_days).groupby("id")["open_day"].sum()
    if not scores["n_evaluated"].eq(scores["id"].map(n_open)).all() or scores["n_evaluated"].le(0).any():
        raise ValueError("Source open-day counts disagree")
    for variant in ("clipped", "raw"):
        value = scores.loc[scores["variant"].eq(variant), "pinball_mean"].mean()
        _close(value, info["selection_metrics"][f"{variant}_pinball"], f"{variant} macro pinball")
        _close(value, history.iloc[best_epoch - 1][f"validation_{variant}_pinball"], f"{variant} best history row")
    _close(info["selection_metrics"]["clipped_pinball"], best, "aggregate selected score")
    return info, history, scores, files


def record_training_run(source_dir, tracking_cfg, output_root):
    info, history, scores, files = validate_training_source(source_dir)
    if mlflow.active_run() is not None:
        raise ValueError("Finish the active MLflow run before importing training artifacts")
    started = time.perf_counter()
    client, experiment_id = configure_tracking(tracking_cfg)
    source_id = Path(source_dir).resolve().name
    metrics = {name: float(info[name]) for name in (
        "best_epoch", "stopped_epoch", "best_validation_pinball", "optimizer_steps",
        "train_windows", "train_target_days", "n_series", "forecast_rows",
    )}
    for name in ("prepare_seconds", "fit_seconds", "selected_prediction_seconds", "elapsed_seconds"):
        metrics[f"source_{name}"] = float(info[name])
    for variant in ("raw", "clipped"):
        part = scores.loc[scores["variant"].eq(variant)]
        metrics[f"selection_{variant}_pinball"] = float(info["selection_metrics"][f"{variant}_pinball"])
        for q in info["effective_config"]["model"]["quantiles"]:
            name = quantile_name(q)
            metrics[f"selection_{variant}_pinball_{name}"] = float(part[f"pinball_{name}"].mean())
    params = {}
    for group, values in info["effective_config"].items():
        for key, value in values.items():
            params[f"{group}.{key}"] = json.dumps(value) if isinstance(value, (list, dict)) else str(value)
    source_hashes = {name: _sha(path) for name, path in files.items()}
    source_manifest = {"source_training_run_id": source_id, "source_dir": str(Path(source_dir).resolve()),
                       "source_files_sha256": source_hashes, "training_environment": {
                           name: info[name] for name in ("python", "platform", "processor", "libraries")},
                       "source_data": info["source"]}
    with mlflow.start_run(experiment_id=experiment_id, run_name=f"gru-training-import-{source_id[:8]}", tags={
        "stage": "gru_first_window_training_import", "source_training_run_id": source_id,
        "retrospective_import": "true", "trained_in_this_command": "false", "model_trained": "true",
        "validation_scored": "true", "test_evaluated": "false", "selection_is_independent_evaluation": "false",
        "stop_reason": info["stop_reason"],
        **{f"importer_{key}": value for key, value in _git_tags().items()},
    }) as active:
        run_id = active.info.run_id
        mlflow.log_params(params)
        mlflow.log_metrics(metrics)
        for row in history.to_dict("records"):
            mlflow.log_metrics({f"epoch_{key}": float(row[key]) for key in EPOCH_METRICS}, step=int(row["epoch"]))
        for name, path in files.items():
            mlflow.log_artifact(str(path), artifact_path=f"source/{PurePosixPath(name).parent}")
        mlflow.log_dict(source_manifest, "source_manifest.json")
        mlflow.log_dict({"mlflow": version("mlflow"), "training_rerun": False}, "logging_environment.json")
        for name in ("src/forecast/log_gru.py", "configs/gru_tracking.toml", "src/tracking.py", "configs/tracking.toml"):
            mlflow.log_artifact(str(REPO_ROOT / name), artifact_path="tracking")
    try:
        saved = client.get_run(run_id)
        if saved.info.status != "FINISHED" or any(saved.data.metrics.get(k) != v for k, v in metrics.items()):
            raise RuntimeError("MLflow did not persist the source summary metrics")
        if any(saved.data.params.get(k) != v for k, v in params.items()):
            raise RuntimeError("MLflow did not persist the effective parameters")
        for key in EPOCH_METRICS:
            curve = sorted(client.get_metric_history(run_id, f"epoch_{key}"), key=lambda metric: metric.step)
            if ([m.step for m in curve] != history["epoch"].tolist()
                    or [m.value for m in curve] != history[key].tolist()):
                raise RuntimeError(f"MLflow epoch history differs: {key}")
        verification = tracking_cfg.storage_dir / "verification" / run_id
        verification.mkdir(parents=True, exist_ok=False)
        downloaded = Path(client.download_artifacts(run_id, "source", dst_path=str(verification)))
        if any(_sha(downloaded / name) != expected for name, expected in source_hashes.items()):
            raise RuntimeError("MLflow artifact bytes differ from source")
        receipt = {"schema_version": 1, "run_id": run_id, "status": saved.info.status,
                   "experiment_name": tracking_cfg.experiment_name, "tracking_uri": tracking_cfg.tracking_uri,
                   **source_manifest, "metrics": metrics, "epochs_verified": len(history),
                   "source_files_verified": len(files), "persistence_verified": True,
                   "training_rerun": False, "test_evaluated": False,
                   "logging_elapsed_seconds": time.perf_counter() - started}
        destination = Path(output_root) / run_id
        destination.mkdir(parents=True, exist_ok=False)
        output = destination / "receipt.json"
        output.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
        client.log_artifact(run_id, str(output), artifact_path="tracking")
    except BaseException:
        client.set_terminated(run_id, status="FAILED")
        raise
    print("Experiment:", tracking_cfg.experiment_name)
    print("Run ID:", run_id)
    print("Status:", client.get_run(run_id).info.status)
    print(f"Source training: {source_id}; best epoch: {info['best_epoch']}; "
          f"selection clipped pinball: {info['best_validation_pinball']:.8f}")
    print(f"Read-back verified: {len(history)} epochs; {len(files)} source artifacts")
    print("Training rerun: false; test evaluated: false")
    print("Saved MLflow receipt:", output)
    return run_id, output


def load_import_settings():
    with open(REPO_ROOT / "configs" / "gru_tracking.toml", "rb") as file:
        settings = tomllib.load(file)
    name = settings["mlflow"]["experiment_name"]
    source_id = settings["source"]["training_run_id"]
    if not name.strip() or not re.fullmatch(r"[0-9a-f]{32}", source_id):
        raise ValueError("Need a nonempty experiment name and a pinned training run ID")
    return replace(load_tracking_config(), experiment_name=name), source_id


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, help="Explicit completed training directory")
    args = parser.parse_args()
    tracking_cfg, source_id = load_import_settings()
    source = args.source_dir or REPO_ROOT / "reports" / "pytorch" / "training_first_window" / source_id
    record_training_run(source, tracking_cfg, REPO_ROOT / "reports" / "pytorch" / "mlflow_import")


if __name__ == "__main__":
    main()
