"""Fit E1 (mean scaling) and E2 (log target) against frozen common-window E0.

Run with python -m src.evaluation.run_quantile_scaling
"""
from __future__ import annotations

import json
import time
from dataclasses import asdict

import lightgbm as lgb
import mlflow
import numpy as np
import pandas as pd

from src.data.common_window_features import common_forecast_table, common_training_table
from src.data.direct_features import FORECAST_KEYS
from src.data.features import CATEGORICAL_FEATURES, SOURCE_COLUMNS, FeatureConfig
from src.data.split import (
    LONG_PATH,
    REPO_ROOT,
    load_config,
    load_day_dates,
    make_windows,
)
from src.evaluation.compare_quantile_baseline import sha256, write_json
from src.evaluation.quantile_scaling_report import evaluate
from src.evaluation.score_quantiles import QUANTILES
from src.forecast.quantile_model import QuantileConfig, model_inputs, quantile_name
from src.tracking import TrackingConfig, configure_tracking

E0 = REPO_ROOT / "reports/quantiles/common_window_validation/be5cd61034aa471e9d4e498361681630"
FIRST_DAY = 942
METHODS = ("E1", "E2")


def transform_inputs(X, method):
    """X contains only direct model inputs. The 28-day mean includes the observed origin."""
    if method == "E2":
        return X, None
    if method != "E1":
        raise ValueError("Expected E1 or E2")
    sales = [c for c in X if c.startswith("origin_sales")]
    scale = X["origin_sales_roll_mean_28"].to_numpy(dtype=float).clip(min=1)
    if not np.isfinite(scale).all():
        raise ValueError("Non-finite origin scale")
    result = X.copy()
    result[sales] = X[sales].div(scale, axis=0)
    result["sales_scale"] = scale
    return result, scale


def transform_target(sales, scale):
    values = np.asarray(sales, dtype=float)
    if not np.isfinite(values).all() or (values < 0).any():
        raise ValueError("Invalid training sales")
    return (np.log1p(values) if scale is None else values / scale).astype("float32")


def inverse_target(values, scale):
    with np.errstate(over="raise", invalid="raise"):
        raw = np.expm1(values) if scale is None else values * scale
    if not np.isfinite(raw).all():
        raise ValueError("Non-finite inverse forecast")
    return raw


def fit_window(train, future, method, qcfg, features, save_model):
    train_x, levels = model_inputs(train, features)
    future_x, _ = model_inputs(future, features, levels)
    X, scale = transform_inputs(train_x, method)
    Z, future_scale = transform_inputs(future_x, method)
    y = transform_target(train["sales"], scale)
    result = future[FORECAST_KEYS].copy()
    for alpha in qcfg.quantiles:
        name = quantile_name(alpha)
        model = lgb.LGBMRegressor(**qcfg.model_params, alpha=alpha)
        model.fit(X, y, categorical_feature=list(CATEGORICAL_FEATURES))
        raw = inverse_target(model.predict(Z, validate_features=True), future_scale)
        result[f"{name}_raw"] = raw
        result[name] = np.maximum(raw, 0.0)
        save_model(name, model)
    return result, levels


def load_reference():
    info = json.loads((E0 / "run_info.json").read_text(encoding="utf-8"))
    if info["status"] != "FINISHED" or info["common_first_day"] != FIRST_DAY:
        raise ValueError("Expected a completed E0 common-window run")
    hashes = {LONG_PATH: info["source_sha256"]["long_data"]}
    for name in ("source_effective_config.json", "training_audit.csv", "forecasts_valid.csv",
                 "summary.csv", "cohort_audit.csv"):
        hashes[E0 / name] = info["artifact_sha256"][name]
    check_hashes(hashes)
    cfg = json.loads((E0 / "source_effective_config.json").read_text(encoding="utf-8"))
    split = load_config()
    quantiles = cfg["quantiles"]
    qcfg = QuantileConfig(**{**quantiles, "quantiles": tuple(quantiles["quantiles"])})
    if cfg["split"] != asdict(split) or qcfg.quantiles != QUANTILES:
        raise ValueError("Split or quantiles differ from E0")
    return split, qcfg, FeatureConfig(**cfg["features"]), hashes


def check_hashes(hashes):
    for path, expected in hashes.items():
        if sha256(path) != expected:
            raise ValueError(f"Input differs from E0: {path}")


def run_experiment():
    split, qcfg, features, hashes = load_reference()
    dates = load_day_dates()
    # The original builder uses pre-942 sales solely to certify prior activity.
    long = pd.read_parquet(LONG_PATH, columns=list(SOURCE_COLUMNS),
                           filters=[("date", "<=", dates.loc[split.valid_end])])
    if long["d"].str.slice(2).astype(int).max() != split.valid_end:
        raise ValueError("Invalid validation cutoff")
    audit = pd.read_csv(E0 / "training_audit.csv").set_index("window")
    tracking = TrackingConfig("daily-quantiles-common-scaling-validation", REPO_ROOT / "mlruns")
    _, experiment_id = configure_tracking(tracking)
    with mlflow.start_run(experiment_id=experiment_id, run_name="E1-E2-validation",
                          tags={"e0_run": E0.name, "test_evaluated": "false"}) as run:
        output = REPO_ROOT / "reports/quantiles/scaling_validation" / run.info.run_id
        output.mkdir(parents=True, exist_ok=False)
        print("Output:", output, flush=True)
        mlflow.log_params({"first_day": FIRST_DAY, "stride": qcfg.origin_stride,
                           "horizon": split.horizon, **qcfg.model_params})
        checkpoints = tracking.storage_dir / "scaling_models" / run.info.run_id
        records, timings = [], []
        windows = make_windows(*split.ranges["valid"], split.horizon)
        for number, (first, _) in enumerate(windows, 1):
            origin = first - 1
            train = common_training_table(long, origin, FIRST_DAY, split.horizon,
                                          qcfg.origin_stride, features)
            future = common_forecast_table(long, origin, FIRST_DAY, split.horizon, features)
            ref = audit.loc[number]
            if (ref.origin_day != origin or len(train) != ref.train_rows
                    or train.day.max() != origin or train.day.min() != ref.first_label_day
                    or not train.groupby("id").size().eq(ref.train_rows_per_sku).all()):
                raise ValueError("Training grid differs from E0")
            for method in METHODS:
                directory = checkpoints / method / f"window_{number:02d}"
                directory.mkdir(parents=True, exist_ok=False)

                def save(name, model, folder=directory):
                    path = folder / f"{name}.txt"
                    model.booster_.save_model(str(path))
                    records.append({"file": path.relative_to(checkpoints).as_posix(),
                                    "sha256": sha256(path)})

                start = time.perf_counter()
                predicted, levels = fit_window(train, future, method, qcfg, features, save)
                elapsed = time.perf_counter() - start
                write_json(directory / "categories.json", levels)
                predicted["window"] = number
                predicted.to_parquet(directory / "forecast.parquet", index=False)
                timings.append({"window": number, "method": method, "origin": origin,
                                "train_rows": len(train), "fit_predict_save_seconds": elapsed})
                print(f"{method} {number}/{len(windows)} d_{origin}: "
                      f"{len(train)} rows, {elapsed:.1f}s", flush=True)
        for method in METHODS:
            parts = [pd.read_parquet(checkpoints / method / f"window_{n:02d}/forecast.parquet")
                     for n in range(1, len(windows) + 1)]
            pd.concat(parts, ignore_index=True).to_parquet(output / f"{method}.parquet", index=False)
        pd.DataFrame(timings).to_csv(output / "timing.csv", index=False)
        pd.DataFrame(records).to_csv(output / "models.csv", index=False)
        summary = evaluate(output, E0, long, dates, split, FIRST_DAY)
        check_hashes(hashes)
        write_json(output / "run_info.json", {
            "status": "FINISHED", "run_id": run.info.run_id, "e0_run": E0.name,
            "first_day": FIRST_DAY, "split": asdict(split), "features": asdict(features),
            "config": asdict(qcfg), "model_fits": len(records), "test_evaluated": False,
            "lightgbm": lgb.__version__, "numpy": np.__version__, "pandas": pd.__version__,
            "input_sha256": {str(p.relative_to(REPO_ROOT)): h for p, h in hashes.items()},
            "artifact_sha256": {p.name: sha256(p) for p in output.iterdir() if p.is_file()},
        })
        for row in summary.itertuples():
            mlflow.log_metric(f"{row.method}_pinball", row.pinball_mean_four)
        mlflow.log_artifacts(str(output), artifact_path="results")
        mlflow.log_artifacts(str(checkpoints), artifact_path="models")
        print(summary.to_string(index=False))
        print("FINISHED. Validation only. Report:", output / "report.md")
        return output


if __name__ == "__main__":
    run_experiment()
