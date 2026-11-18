"""Train on history and select an epoch on the first validation window only.

Run: python -m src.forecast.train_gru
No test scoring, rolling backtest, grid search or MLflow run is performed here.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import time
import tomllib
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from importlib.metadata import version
from pathlib import Path
from uuid import uuid4

import pandas as pd
import torch
from torch.utils.data import DataLoader

from src.data.features import load_feature_config
from src.data.split import LONG_PATH, REPO_ROOT, load_config
from src.data.torch_windows import (
    build_prediction_windows,
    build_training_windows,
    load_window_config,
)
from src.evaluation.gru_validation import (
    predict_window_frame,
    score_selection_forecasts,
    selection_targets,
)
from src.forecast.gru_model import (
    GRUQuantileModel,
    load_gru_checkpoint,
    load_gru_config,
    pinball_loss,
    save_gru_checkpoint,
)


@dataclass(frozen=True)
class TrainingConfig:
    max_epochs: int = 30
    patience_epochs: int = 5
    learning_rate: float = 0.001
    weight_decay: float = 0.0
    gradient_clip_norm: float = 1.0
    cpu_threads: int = 4

    def __post_init__(self):
        for name in ("max_epochs", "patience_epochs", "cpu_threads"):
            if type(getattr(self, name)) is not int or getattr(self, name) < 1:
                raise ValueError(f"{name} must be a positive integer")
        for name in ("learning_rate", "weight_decay", "gradient_clip_norm"):
            value = getattr(self, name)
            if isinstance(value, bool) or not math.isfinite(value) or value < 0:
                raise ValueError(f"{name} must be finite and nonnegative")
        if self.learning_rate == 0 or self.gradient_clip_norm == 0:
            raise ValueError("Learning rate and gradient clipping limit must be positive")


def load_training_config(path=REPO_ROOT / "configs" / "gru_training.toml"):
    with open(path, "rb") as file:
        return TrainingConfig(**tomllib.load(file)["training"])


@contextmanager
def cpu_training_runtime(seed, threads):
    previous_threads = torch.get_num_threads()
    previous_deterministic = torch.are_deterministic_algorithms_enabled()
    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(seed)
        torch.set_num_threads(threads)
        torch.use_deterministic_algorithms(True)
        try:
            yield
        finally:
            torch.use_deterministic_algorithms(previous_deterministic)
            torch.set_num_threads(previous_threads)


def train_epoch(model, loader, optimizer, settings):
    model.train()
    total_loss, seen, batches, maximum_gradient = 0.0, 0, 0, 0.0
    for batch in loader:
        if "target" not in batch:
            raise ValueError("Training Dataset must contain observed targets")
        optimizer.zero_grad()
        prediction = model(batch)
        loss = pinball_loss(prediction, batch["target"], model.cfg.quantiles)
        loss.backward()
        norm = torch.nn.utils.clip_grad_norm_(
            model.parameters(), settings.gradient_clip_norm, error_if_nonfinite=True,
        )
        maximum_gradient = max(maximum_gradient, float(norm))
        optimizer.step()
        size = len(batch["target"])
        total_loss += loss.item() * size
        seen += size
        batches += 1
    if seen == 0 or seen != len(loader.dataset):
        raise ValueError("Training epoch must visit every sample, including the last partial batch")
    return {"train_raw_pinball": total_loss / seen, "train_samples": seen,
            "optimizer_steps": batches, "maximum_gradient_norm_before_clipping": maximum_gradient}


def fit_gru(model, loader, settings, evaluate, on_epoch=None):
    """Strict improvement wins; ties retain the earlier epoch; restore best weights."""
    optimizer = torch.optim.Adam(model.parameters(), lr=settings.learning_rate, weight_decay=settings.weight_decay)
    best_score, best_epoch, best_state, bad_epochs = math.inf, 0, None, 0
    history, reason = [], "max_epochs"
    for epoch in range(1, settings.max_epochs + 1):
        started = time.perf_counter()
        train_metrics = train_epoch(model, loader, optimizer, settings)
        train_seconds = time.perf_counter() - started
        started = time.perf_counter()
        # Every evaluator must use inference mode and held-out labels separately.
        model.eval()
        with torch.no_grad():
            metrics = evaluate(model)
        score = float(metrics["clipped_pinball"])
        raw_score = float(metrics["raw_pinball"])
        if not all(math.isfinite(value) and value >= 0 for value in (score, raw_score)):
            raise ValueError("Validation selection pinball must be finite and nonnegative")
        if score < best_score:
            best_score, best_epoch, bad_epochs = score, epoch, 0
            best_state = {name: value.detach().cpu().clone() for name, value in model.state_dict().items()}
        else:
            bad_epochs += 1
        row = {"epoch": epoch, **train_metrics,
               "validation_clipped_pinball": score, "validation_raw_pinball": raw_score,
               "best_epoch": best_epoch, "best_validation_pinball": best_score,
               "epochs_without_improvement": bad_epochs, "train_seconds": train_seconds,
               "validation_seconds": time.perf_counter() - started}
        history.append(row)
        if on_epoch is not None:
            on_epoch(row, model)
        if bad_epochs >= settings.patience_epochs:
            reason = "patience"
            break
    if best_state is None:
        raise RuntimeError("Training did not produce a usable checkpoint")
    model.load_state_dict(best_state)
    model.eval()
    return pd.DataFrame(history), {"best_epoch": best_epoch, "best_validation_pinball": best_score,
                                    "stopped_epoch": len(history), "stop_reason": reason}


SNAPSHOT_FILES = (
    "src/forecast/train_gru.py", "src/forecast/gru_model.py", "src/evaluation/gru_validation.py",
    "src/evaluation/quantile_metrics.py", "src/evaluation/metrics.py", "src/forecast/quantile_model.py",
    "src/data/torch_windows.py", "src/data/direct_features.py", "src/data/features.py", "src/data/split.py",
    "configs/gru.toml", "configs/gru_training.toml", "configs/torch_windows.toml",
    "configs/quantiles.toml", "configs/features.toml", "configs/split.toml", "configs/subset_ids.csv",
    "requirements-lock.txt",
)


def run_training(long, split, windows, cfg, feature_cfg, settings, output_root, source=None):
    if (cfg.lookback_days, cfg.horizon) != (windows.lookback_days, windows.horizon):
        raise ValueError("GRU/window configurations disagree")
    if cfg.horizon != split.horizon or split.train_end + cfg.horizon > split.valid_end:
        raise ValueError("Selection window must lie entirely inside validation")
    directory = Path(output_root) / uuid4().hex
    directory.mkdir(parents=True, exist_ok=False)
    effective = {"model": asdict(cfg), "training": asdict(settings), "windows": asdict(windows),
                 "features": asdict(feature_cfg), "split": asdict(split)}
    (directory / "effective_config.json").write_text(json.dumps(effective, indent=2), encoding="utf-8")
    hashes = {}
    for name in SNAPSHOT_FILES:
        data = (REPO_ROOT / name).read_bytes()
        destination = directory / "snapshot" / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(data)
        hashes[name] = hashlib.sha256(data).hexdigest()
    info = {"schema_version": 1, "status": "RUNNING", "stage": "first_validation_epoch_selection",
            "source": source, "effective_config": effective, "snapshot_sha256": hashes,
            "test_evaluated": False, "mlflow_run_created": False}

    def write_info():
        (directory / "run_info.json").write_text(json.dumps(info, indent=2), encoding="utf-8")

    write_info()
    started = time.perf_counter()
    try:
        with cpu_training_runtime(windows.seed, settings.cpu_threads):
            # Drop later validation and all test rows before either data preparation.
            days = long["d"].str.slice(2).astype(int)
            first_end = split.train_end + cfg.horizon
            selection_data = long.loc[days.le(first_end)].copy()
            prepare_start = time.perf_counter()
            train, vocabulary = build_training_windows(selection_data, split.train_end, windows, feature_cfg)
            future = build_prediction_windows(selection_data, split.train_end, windows, feature_cfg, vocabulary)
            targets = selection_targets(selection_data, future.keys["id"], split.train_end, cfg.horizon, feature_cfg)
            dates = targets[["day", "date"]].drop_duplicates().set_index("day")["date"]
            loader = DataLoader(train, batch_size=windows.batch_size, shuffle=True, num_workers=0,
                                generator=torch.Generator().manual_seed(windows.seed), drop_last=False)
            model = GRUQuantileModel(cfg, vocabulary)
            prepare_seconds = time.perf_counter() - prepare_start
            history_rows = []

            def evaluate(candidate):
                forecasts = predict_window_frame(candidate, future, windows.batch_size, dates)
                metrics, _ = score_selection_forecasts(forecasts, targets, split.train_end, cfg.horizon, cfg.quantiles)
                return metrics

            def on_epoch(row, candidate):
                history_rows.append(row)
                pd.DataFrame(history_rows).to_csv(directory / "history.csv", index=False)
                print(f"Epoch {row['epoch']:02d}/{settings.max_epochs}: train={row['train_raw_pinball']:.8f}; "
                      f"valid clipped={row['validation_clipped_pinball']:.8f}; "
                      f"best={row['best_epoch']}; wait={row['epochs_without_improvement']}; "
                      f"train seconds={row['train_seconds']:.2f}", flush=True)
                if row["best_epoch"] == row["epoch"]:
                    save_gru_checkpoint(candidate, directory / "best_checkpoint.pt", {
                        "stage": "first_validation_epoch_selection", "full_training_completed": False,
                        "fit_end_day": split.train_end, "selection_end_day": first_end,
                        "best_epoch": row["epoch"], "selection_score": row["validation_clipped_pinball"],
                    })

            print(f"Train: {len(train)} windows, {train.keys['id'].nunique()} series; "
                  f"labels through d_{split.train_end}", flush=True)
            print(f"Selection: d_{split.train_end + 1}..d_{first_end}; CPU threads={settings.cpu_threads}; "
                  f"max epochs={settings.max_epochs}; patience={settings.patience_epochs}", flush=True)
            fit_start = time.perf_counter()
            history, result = fit_gru(model, loader, settings, evaluate, on_epoch)
            fit_seconds = time.perf_counter() - fit_start
            prediction_start = time.perf_counter()
            forecasts = predict_window_frame(model, future, windows.batch_size, dates)
            prediction_seconds = time.perf_counter() - prediction_start
            metrics, scores = score_selection_forecasts(forecasts, targets, split.train_end, cfg.horizon, cfg.quantiles)
            if metrics["clipped_pinball"] != result["best_validation_pinball"]:
                raise AssertionError("Restored model does not reproduce the selected validation score")
            metadata = {"stage": "first_validation_epoch_selection", "full_training_completed": True,
                        "fit_end_day": split.train_end, "selection_start_day": split.train_end + 1,
                        "selection_end_day": first_end, **result, "test_evaluated": False}
            checkpoint = directory / "best_checkpoint.pt"
            save_gru_checkpoint(model, checkpoint, metadata)
            restored, saved_metadata = load_gru_checkpoint(checkpoint)
            reloaded = predict_window_frame(restored, future, windows.batch_size, dates)
            pd.testing.assert_frame_equal(forecasts, reloaded, check_exact=True)
            if saved_metadata != metadata:
                raise AssertionError("Reloaded checkpoint metadata changed")
            history.to_csv(directory / "history.csv", index=False)
            forecasts.to_csv(directory / "forecasts_valid_first_window.csv", index=False)
            scores.to_csv(directory / "selection_per_series.csv", index=False)
            info.update({
                "status": "FINISHED", **metadata, "selection_metrics": metrics,
                "selection_metric": "macro_mean_clipped_pinball_over_series_and_quantiles",
                "validation_scored": True, "selection_is_independent_evaluation": False,
                "train_windows": len(train), "train_target_days": len(train) * cfg.horizon,
                "n_series": len(future), "forecast_rows": len(forecasts),
                "checkpoint_reload_passed": True, "seed": windows.seed, "device": "cpu",
                "optimizer_steps": int(history["optimizer_steps"].sum()),
                "prepare_seconds": prepare_seconds, "fit_seconds": fit_seconds,
                "selected_prediction_seconds": prediction_seconds,
                "elapsed_seconds": time.perf_counter() - started,
                "python": platform.python_version(), "platform": platform.platform(),
                "processor": platform.processor(),
                "libraries": {name: version(name) for name in ("torch", "numpy", "pandas")},
                "artifact_sha256": {name: hashlib.sha256((directory / name).read_bytes()).hexdigest()
                                    for name in ("best_checkpoint.pt", "history.csv",
                                                 "forecasts_valid_first_window.csv", "selection_per_series.csv")},
            })
            write_info()
    except BaseException as error:
        info.update({"status": "FAILED", "error_type": type(error).__name__, "error": str(error)})
        write_info()
        raise
    print(f"Status: FINISHED; best epoch: {result['best_epoch']}; stopped epoch: {result['stopped_epoch']}; "
          f"reason: {result['stop_reason']}")
    print(f"Selected first-window clipped pinball: {result['best_validation_pinball']:.8f}")
    print(f"Fit seconds: {fit_seconds:.2f}; selected inference seconds: {prediction_seconds:.4f}")
    print("Checkpoint reload: PASS; test evaluated: false; MLflow run created: false")
    print("Saved training:", directory)
    return directory, json.loads((directory / "run_info.json").read_text(encoding="utf-8"))


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    long = pd.read_parquet(LONG_PATH)
    subset_path = REPO_ROOT / "configs" / "subset_ids.csv"
    ids = pd.read_csv(subset_path)["id"]
    if ids.isna().any() or ids.duplicated().any() or set(ids) != set(long["id"]):
        raise ValueError("Processed series must match configs/subset_ids.csv")
    run_training(long, load_config(), load_window_config(), load_gru_config(), load_feature_config(),
                 load_training_config(), REPO_ROOT / "reports" / "pytorch" / "training_first_window",
                 source={"path": str(LONG_PATH), "sha256": hashlib.sha256(LONG_PATH.read_bytes()).hexdigest()})


if __name__ == "__main__":
    main()
