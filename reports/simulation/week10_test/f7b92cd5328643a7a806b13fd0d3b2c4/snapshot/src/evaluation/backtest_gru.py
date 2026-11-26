"""Refit a fixed-epoch GRU on expanding history and compare archived LightGBM.

Run: python -m src.evaluation.backtest_gru
This command supports validation only. Epochs come from the confirmed selection.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import time
import tomllib
from dataclasses import asdict, replace
from pathlib import Path

import mlflow
import numpy as np
import pandas as pd
import torch
from torch.utils.data import DataLoader

from src.data.features import FeatureConfig
from src.data.split import (
    LONG_PATH,
    REPO_ROOT,
    SplitConfig,
    closed_days,
    day_columns,
    load_config,
    make_windows,
)
from src.data.torch_windows import (
    WindowConfig,
    build_prediction_windows,
    build_training_windows,
)
from src.evaluation.gru_comparison import (
    assert_archived_lightgbm_scores,
    paired_comparison,
    score_comparison_window,
    summarize_comparison,
    tail_summary,
)
from src.evaluation.gru_validation import predict_window_frame
from src.evaluation.score_quantiles import QUANTILES, validate_forecasts
from src.forecast.gru_model import (
    GRUConfig,
    GRUQuantileModel,
    load_gru_checkpoint,
    save_gru_checkpoint,
)
from src.forecast.log_gru import _source_file, validate_training_source
from src.forecast.train_gru import TrainingConfig, cpu_training_runtime, train_epoch
from src.tracking import configure_tracking, load_tracking_config

MODELS = ("lightgbm_quantile", "gru_quantile")
CORE_CODE = (
    "src/forecast/gru_model.py", "src/forecast/train_gru.py", "src/data/torch_windows.py",
    "src/data/direct_features.py", "src/data/features.py", "src/data/split.py",
    "src/evaluation/gru_validation.py", "src/evaluation/quantile_metrics.py", "src/evaluation/metrics.py",
)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def assert_compatible_code(source):
    # Windows checkouts may change EOLs in live code; archived bytes stay intact.
    for relative in CORE_CODE:
        current = (REPO_ROOT / relative).read_bytes().replace(b"\r\n", b"\n")
        archived = (Path(source) / "snapshot" / relative).read_bytes().replace(b"\r\n", b"\n")
        if current != archived:
            raise ValueError(f"Core implementation changed since epoch selection: {relative}")


def load_sources(client, source_ids, destination):
    imported = client.get_run(source_ids["gru_import_run_id"])
    baseline = client.get_run(source_ids["lightgbm_validation_run_id"])
    if (imported.info.status != "FINISHED" or imported.data.tags.get("stage") != "gru_first_window_training_import"
            or imported.data.tags.get("source_training_run_id") != source_ids["gru_training_run_id"]
            or baseline.info.status != "FINISHED" or baseline.data.tags.get("stage") != "quantile_validation_backtest"
            or any(run.data.tags.get("test_evaluated") != "false" for run in (imported, baseline))):
        raise ValueError("Need pinned finished GRU import and validation-only LightGBM sources")
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    for name in ("gru", "lightgbm"):
        (destination / name).mkdir(exist_ok=True)
    received = Path(client.download_artifacts(imported.info.run_id, "source", str(destination / "gru")))
    manifest_path = Path(client.download_artifacts(imported.info.run_id, "source_manifest.json", str(destination / "gru")))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest["source_training_run_id"] != source_ids["gru_training_run_id"]:
        raise ValueError("Imported artifact manifest identifies a different training run")
    source = destination / "training_source"
    source.mkdir(parents=True, exist_ok=True)
    for name, expected in manifest["source_files_sha256"].items():
        original = _source_file(received, name)
        if sha(original) != expected:
            raise ValueError(f"Imported source checksum differs: {name}")
        relative = name if name.startswith("snapshot/") else Path(name).name
        output = source / relative
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(original, output)
    info, _, _, _ = validate_training_source(source)
    assert_compatible_code(source)
    if imported.data.metrics["best_epoch"] != info["best_epoch"]:
        raise ValueError("Imported epoch choice disagrees with source training")
    paths = {}
    for artifact in ("effective_config.json", "results/forecasts_valid.csv", "results/per_window_valid.csv",
                     "results/window_info_valid.csv"):
        paths[artifact] = Path(client.download_artifacts(baseline.info.run_id, artifact, str(destination / "lightgbm")))
    lgbm_config = json.loads(paths["effective_config.json"].read_text(encoding="utf-8"))
    effective = info["effective_config"]
    if (lgbm_config["split"] != effective["split"] or lgbm_config["features"] != effective["features"]
            or tuple(lgbm_config["quantiles"]["quantiles"]) != tuple(effective["model"]["quantiles"])
            or lgbm_config["quantiles"]["origin_stride"] != effective["windows"]["origin_stride"]):
        raise ValueError("Source splits, calendars, levels or origin strides differ")
    return {
        "info": info, "source_dir": source,
        "first_forecasts": pd.read_csv(source / "forecasts_valid_first_window.csv", parse_dates=["date"]),
        "first_checkpoint": source / "best_checkpoint.pt",
        "lightgbm_forecasts": pd.read_csv(paths["results/forecasts_valid.csv"], parse_dates=["date"], float_precision="round_trip"),
        "lightgbm_scores": pd.read_csv(paths["results/per_window_valid.csv"], float_precision="round_trip"),
        "lightgbm_window_info": pd.read_csv(paths["results/window_info_valid.csv"]),
        "provenance": {**source_ids, "gru_source_info_sha256": sha(source / "run_info.json"),
                       "gru_import_manifest_sha256": sha(manifest_path),
                       "lightgbm_artifact_sha256": {name: sha(path) for name, path in paths.items()},
                       "lightgbm_effective_config": lgbm_config},
    }


def fit_fixed_epochs(long, origin, cfg, windows, features, settings, epochs, on_epoch=None):
    """Train for a frozen count. No validation labels, evaluator or early stopping."""
    if type(epochs) is not int or epochs < 1:
        raise ValueError("Fixed epochs must be a positive integer")
    started = time.perf_counter()
    with cpu_training_runtime(windows.seed, settings.cpu_threads):
        train, vocabulary = build_training_windows(long, origin, windows, features)
        loader = DataLoader(train, batch_size=windows.batch_size, shuffle=True, num_workers=0,
                            generator=torch.Generator().manual_seed(windows.seed), drop_last=False)
        model = GRUQuantileModel(cfg, vocabulary)
        optimizer = torch.optim.Adam(model.parameters(), lr=settings.learning_rate, weight_decay=settings.weight_decay)
        prepared = time.perf_counter() - started
        rows = []
        for epoch in range(1, epochs + 1):
            tick = time.perf_counter()
            row = {"epoch": epoch, **train_epoch(model, loader, optimizer, settings),
                   "train_seconds": time.perf_counter() - tick}
            rows.append(row)
            if on_epoch is not None:
                on_epoch(row)
        model.eval()
    return model, pd.DataFrame(rows), {"train_windows": len(train), "last_training_target": origin,
                                      "prepare_seconds": prepared, "fit_seconds": time.perf_counter() - started - prepared}


def _validate_baseline(forecasts, wide, split, dates):
    windows = make_windows(*split.ranges["valid"], split.horizon)
    if set(forecasts["window"].unique()) != set(range(1, len(windows) + 1)):
        raise ValueError("LightGBM source does not cover exactly the validation windows")
    for number, (first, _) in enumerate(windows, 1):
        validate_forecasts(wide, forecasts.loc[forecasts["window"].eq(number)], first - 1, split.horizon, dates)


def run_comparison(long, sources, tracking_cfg, output_root):
    effective = sources["info"]["effective_config"]
    split, cfg = SplitConfig(**effective["split"]), GRUConfig(**effective["model"])
    windows_cfg, features = WindowConfig(**effective["windows"]), FeatureConfig(**effective["features"])
    settings = TrainingConfig(**effective["training"])
    epochs = int(sources["info"]["best_epoch"])
    if tuple(cfg.quantiles) != QUANTILES or cfg.horizon != split.horizon:
        raise ValueError("Comparison requires the existing four levels and split horizon")
    days = long["d"].str.slice(2).astype(int)
    data = long.loc[days.le(split.valid_end)].copy()
    actual = data.loc[data["d"].str.slice(2).astype(int).gt(split.train_end)]
    wide = actual.pivot(index="id", columns="d", values="sales").reindex(columns=day_columns(*split.ranges["valid"]))
    calendar = data[["d", "date"]].drop_duplicates().copy()
    calendar["day"] = calendar["d"].str.slice(2).astype(int)
    if calendar["day"].duplicated().any():
        raise ValueError("Calendar dates disagree across series")
    dates = pd.to_datetime(calendar.set_index("day")["date"]).sort_index()
    closed = closed_days(dates, split)
    _validate_baseline(sources["lightgbm_forecasts"], wide, split, dates)
    validate_forecasts(wide, sources["first_forecasts"], split.train_end, split.horizon, dates)
    periods = make_windows(*split.ranges["valid"], split.horizon)
    baseline_scored = []
    for number, (first, _) in enumerate(periods, 1):
        forecasts = sources["lightgbm_forecasts"].loc[sources["lightgbm_forecasts"]["window"].eq(number)]
        scores, steps = score_comparison_window(wide, forecasts, first - 1, cfg.horizon, dates, closed)
        baseline_scored.append((scores, steps))
    assert_archived_lightgbm_scores(
        pd.concat([scores.assign(window=number, origin_day=periods[number - 1][0] - 1)
                   for number, (scores, _) in enumerate(baseline_scored, 1)], ignore_index=True),
        sources["lightgbm_scores"],
    )
    client, experiment_id = configure_tracking(tracking_cfg)
    with mlflow.start_run(experiment_id=experiment_id, run_name="gru-vs-lightgbm-validation", tags={
        "stage": "gru_quantile_validation_comparison", "test_evaluated": "false", "model_trained": "true",
        "first_window_used_for_epoch_selection": "true", "epoch_policy": "fixed_from_first_window_selection",
    }) as active:
        directory = Path(output_root) / active.info.run_id
        directory.mkdir(parents=True, exist_ok=False)
        info = {"schema_version": 1, "status": "RUNNING", "run_id": active.info.run_id,
                "effective_config": effective, "fixed_epochs": epochs, "provenance": sources["provenance"],
                "test_evaluated": False, "first_window_reused_from_selection": True}
        def save_info():
            (directory / "run_info.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
        save_info()
        mlflow.log_params({"fixed_epochs": epochs, "n_windows": len(periods), "n_series": len(wide),
                           "horizon": split.horizon, "seed": windows_cfg.seed,
                           "gru_source_training_run": sources["provenance"]["gru_training_run_id"],
                           "lightgbm_source_run": sources["provenance"]["lightgbm_validation_run_id"],
                           "aggregation": "mean_windows_within_series_then_macro_mean_and_median"})
        all_forecasts, window_scores, horizon_scores, window_info = [], [], [], []
        try:
            for number, (first, last) in enumerate(periods, 1):
                origin = first - 1
                window_dir = directory / "models" / f"window_{number}"
                window_dir.mkdir(parents=True)
                checkpoint = window_dir / "model.pt"
                if number == 1:
                    forecasts = sources["first_forecasts"].copy()
                    shutil.copyfile(sources["first_checkpoint"], checkpoint)
                    row_info = {"train_windows": sources["info"]["train_windows"], "last_training_target": origin,
                                "prepare_seconds": 0.0, "fit_seconds": 0.0, "prediction_seconds": 0.0,
                                "reused_from_selection": True,
                                "source_selection_fit_seconds": sources["info"]["fit_seconds"]}
                else:
                    print(f"Window {number}/{len(periods)}: fit through d_{origin}, {epochs} fixed epochs", flush=True)
                    def on_epoch(row, current=number):
                        if row["epoch"] % 5 == 0 or row["epoch"] == epochs:
                            print(f"  window {current} epoch {row['epoch']}/{epochs}: train={row['train_raw_pinball']:.6f}", flush=True)
                        mlflow.log_metric(f"window_{current}_train_raw_pinball", row["train_raw_pinball"], step=row["epoch"])
                    model, history, row_info = fit_fixed_epochs(data, origin, cfg, windows_cfg, features,
                                                                settings, epochs, on_epoch)
                    history.to_csv(window_dir / "train_history.csv", index=False)
                    prediction_data = build_prediction_windows(data, origin, windows_cfg, features, model.vocabulary)
                    tick = time.perf_counter()
                    with cpu_training_runtime(windows_cfg.seed, settings.cpu_threads):
                        forecasts = predict_window_frame(model, prediction_data, windows_cfg.batch_size, dates)
                    row_info.update({"prediction_seconds": time.perf_counter() - tick, "reused_from_selection": False})
                    save_gru_checkpoint(model, checkpoint, {
                        "stage": "gru_validation_backtest", "full_training_completed": True,
                        "fit_end_day": origin, "fixed_epochs": epochs, "epoch_selection_end_day": split.train_end + cfg.horizon,
                        "window": number, "test_evaluated": False,
                    })
                    restored, _ = load_gru_checkpoint(checkpoint)
                    with cpu_training_runtime(windows_cfg.seed, settings.cpu_threads):
                        checked = predict_window_frame(restored, prediction_data, windows_cfg.batch_size, dates)
                    pd.testing.assert_frame_equal(forecasts, checked, check_exact=True)
                baseline_info = sources["lightgbm_window_info"].loc[sources["lightgbm_window_info"]["window"].eq(number)]
                if len(baseline_info) != 1 or baseline_info.iloc[0]["train_rows"] != row_info["train_windows"] * cfg.horizon:
                    raise ValueError("GRU training example counts differ from archived LightGBM")
                window_info.append({"window": number, "origin_day": origin, "first_day": first, "last_day": last,
                                    "closed_days_excluded": int(closed.loc[first:last].sum()), **row_info})
                gru_forecasts = forecasts.assign(window=number)
                baseline = sources["lightgbm_forecasts"].loc[sources["lightgbm_forecasts"]["window"].eq(number)]
                for name, prediction in (("lightgbm_quantile", baseline), ("gru_quantile", gru_forecasts)):
                    if name == "lightgbm_quantile":
                        scores, steps = baseline_scored[number - 1]
                    else:
                        scores, steps = score_comparison_window(wide, prediction, origin, cfg.horizon, dates, closed)
                    window_scores.append(scores.assign(model=name, window=number, origin_day=origin))
                    horizon_scores.append(steps.assign(model=name, window=number, origin_day=origin))
                    all_forecasts.append(prediction.assign(model=name))
                    part = scores.loc[scores["variant"].eq("clipped")]
                    mlflow.log_metrics({f"{name}_window_{metric}": float(part[metric].mean())
                                        for metric in ("pinball_mean", "mae_q50", "interval90_coverage", "crossing_rate")}, step=number)
                pd.DataFrame(window_info).to_csv(directory / "window_info.csv", index=False)
                pd.concat(window_scores, ignore_index=True).to_csv(directory / "per_window.csv", index=False)
                print(f"Window {number} completed; forecast rows/model={len(forecasts)}", flush=True)
            per_window = pd.concat(window_scores, ignore_index=True)
            assert_archived_lightgbm_scores(per_window.loc[per_window["model"].eq("lightgbm_quantile")],
                                           sources["lightgbm_scores"])
            per_series, summary = summarize_comparison(per_window, wide.index, len(periods))
            outputs = {
                "forecasts_valid.csv": pd.concat(all_forecasts, ignore_index=True),
                "per_window.csv": per_window, "per_series.csv": per_series, "summary.csv": summary,
                "per_horizon.csv": pd.concat(horizon_scores, ignore_index=True),
                "window_info.csv": pd.DataFrame(window_info), "paired.csv": paired_comparison(per_series),
            }
            tail = tail_summary(per_window, wide.index, len(periods))
            if tail is not None:
                outputs["summary_without_selection_window.csv"] = tail
            for name, frame in outputs.items():
                frame.to_csv(directory / name, index=False)
            from src.evaluation.gru_comparison_report import write_report
            write_report(directory, summary, per_window, sources["provenance"], split)
            info.update({"status": "FINISHED", "n_series": len(wide), "n_windows": len(periods),
                         "forecast_rows_per_model": len(outputs["forecasts_valid.csv"]) // 2,
                         "lightgbm_archived_scores_match": True, "checkpoint_reload_passed": True,
                         "artifact_sha256": {p.relative_to(directory).as_posix(): sha(p)
                                             for p in directory.rglob("*") if p.is_file() and p.name != "run_info.json"}})
            save_info()
            mlflow.log_metrics({f"{row.model}_{row.variant}_{row.metric}_mean": float(row.mean)
                               for row in summary.itertuples() if np.isfinite(row.mean)})
            mlflow.log_artifacts(str(directory), artifact_path="results")
            run_id = active.info.run_id
        except BaseException as error:
            info.update({"status": "FAILED", "error_type": type(error).__name__, "error": str(error)})
            save_info()
            raise
    print("Run ID:", run_id, "Status:", client.get_run(run_id).info.status)
    for name in MODELS:
        result = summary.loc[summary["model"].eq(name) & summary["variant"].eq("clipped")].set_index("metric")
        print(f"{name}: pinball={result.loc['pinball_mean','mean']:.8f}; MAE(q50)={result.loc['mae_q50','mean']:.8f}; "
              f"coverage90={result.loc['interval90_coverage','mean']:.4%}")
    print("Test evaluated: false; first window used for epoch selection: true")
    print("Saved comparison:", directory)
    return run_id, directory


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    with open(REPO_ROOT / "configs" / "gru_comparison.toml", "rb") as file:
        config = tomllib.load(file)
    if any(not re.fullmatch(r"[0-9a-f]{32}", value) for value in config["sources"].values()):
        raise ValueError("Comparison source IDs must be explicitly pinned")
    tracking = replace(load_tracking_config(), experiment_name=config["mlflow"]["experiment_name"])
    client, _ = configure_tracking(tracking)
    sources = load_sources(client, config["sources"], tracking.storage_dir / "comparison_sources" / config["sources"]["gru_import_run_id"])
    long = pd.read_parquet(LONG_PATH)
    if sha(LONG_PATH) != sources["info"]["source"]["sha256"]:
        raise ValueError("Processed data changed since the confirmed GRU selection run")
    if asdict(load_config()) != sources["info"]["effective_config"]["split"]:
        raise ValueError("Split changed since the confirmed source run")
    run_comparison(long, sources, tracking, REPO_ROOT / "reports" / "pytorch" / "validation_comparison")


if __name__ == "__main__":
    main()
