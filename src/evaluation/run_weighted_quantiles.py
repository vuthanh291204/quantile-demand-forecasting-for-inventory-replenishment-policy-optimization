"""Run E5/E6/E7 on the frozen common-window mixed model, validation only."""
import json
from dataclasses import asdict

import lightgbm as lgb
import mlflow
import numpy as np
import pandas as pd

from src.data.common_window_features import common_forecast_table, common_training_table
from src.data.daily_features import EXTRA, enrich
from src.data.direct_features import direct_feature_columns
from src.data.features import SOURCE_COLUMNS
from src.data.split import (
    LONG_PATH,
    REPO_ROOT,
    closed_days,
    load_day_dates,
    make_windows,
)
from src.evaluation.calibrate_daily import RATES
from src.evaluation.compare_quantile_baseline import sha256, write_json
from src.evaluation.refine_daily import REFERENCE
from src.evaluation.run_quantile_scaling import (
    E0,
    FIRST_DAY,
    check_hashes,
    load_reference,
)
from src.evaluation.weighted_quantile_report import evaluate
from src.forecast.weighted_quantiles import HALF_LIVES, METHODS, fit_window
from src.tracking import TrackingConfig, configure_tracking


def reference_inputs():
    split, qcfg, cfg, hashes = load_reference()
    for source, parent, parent_key, files in [
        (REFERENCE, E0, "e0_run", ["quantiles.parquet", "audit.csv"]),
        (RATES, REFERENCE, "reference", ["mixed.parquet", "interval_summary.csv"]),
    ]:
        info = json.loads((source / "run_info.json").read_text(encoding="utf-8"))
        if (info["status"] != "FINISHED" or info["test_evaluated"] or info["run_id"] != source.name
                or info[parent_key] != parent.name or info["split"] != asdict(split)):
            raise ValueError("Incompatible reference")
        hashes.update({source / name: info["artifact_sha256"][name] for name in files})
    check_hashes(hashes)
    return split, qcfg, cfg, hashes


def run():
    split, qcfg, cfg, hashes = reference_inputs()
    dates = load_day_dates()
    closed = closed_days(dates, split)
    # Earlier observations only certify launch before d_942 in common_training_table.
    long = pd.read_parquet(LONG_PATH, columns=list(SOURCE_COLUMNS),
                           filters=[("date", "<=", dates.loc[split.valid_end])])
    wide = long.pivot(index="id", columns="d", values="sales").sort_index()
    audit = pd.read_csv(REFERENCE / "audit.csv").set_index("window")
    tracking = TrackingConfig("daily-mixed-weighted-validation", REPO_ROOT / "mlruns")
    _, experiment = configure_tracking(tracking)
    with mlflow.start_run(experiment_id=experiment, run_name="E5-E6-E7",
                          tags={"reference": RATES.name, "test_evaluated": "false"}) as run:
        output = REPO_ROOT / "reports/quantiles/weighted_validation" / run.info.run_id
        output.mkdir(parents=True, exist_ok=False)
        print("Output:", output, flush=True)
        checkpoints = tracking.storage_dir / "weighted_models" / run.info.run_id
        models, records = [], []
        parts = {method: [] for method in METHODS}
        windows = make_windows(*split.ranges["valid"], split.horizon)
        for n, (start, _) in enumerate(windows, 1):
            origin = start - 1
            train = common_training_table(long, origin, FIRST_DAY, split.horizon,
                                          qcfg.origin_stride, cfg)
            future = common_forecast_table(long, origin, FIRST_DAY, split.horizon, cfg)
            ref = audit.loc[n]
            if (len(train) != ref.train_rows or train.day.max() != ref.last_label
                    or origin != ref.origin or len(future) != ref.predictions):
                raise ValueError("Daily forecast grid changed")
            train = enrich(train, wide, closed, FIRST_DAY, split.horizon)
            future = enrich(future, wide, closed, FIRST_DAY, split.horizon)
            directory = checkpoints / f"window_{n:02d}"
            directory.mkdir(parents=True, exist_ok=False)

            def save(method, name, model, folder=directory):
                path = folder / f"{method}_{name}.txt"
                model.booster_.save_model(str(path))
                models.append({"file": path.relative_to(checkpoints).as_posix(),
                               "features": model.n_features_in_, "sha256": sha256(path)})

            forecasts, weights, levels = fit_window(train, future, qcfg, cfg, save)
            write_json(directory / "categories.json", levels)
            records.extend(dict(window=n, **row) for row in weights)
            for method, forecast in forecasts.items():
                frame = forecast.assign(window=n)
                frame.to_parquet(directory / f"{method}.parquet", index=False)
                parts[method].append(frame)
        for method in METHODS:
            pd.concat(parts[method], ignore_index=True).to_parquet(output / f"{method}.parquet", index=False)
        pd.DataFrame(models).to_csv(output / "models.csv", index=False)
        pd.DataFrame(records).to_csv(output / "weights.csv", index=False)
        summary = evaluate(output, wide, dates, split, qcfg)
        for row in summary.itertuples():
            mlflow.log_metric(f"{row.method}_pinball", row.pinball_mean_four)
        check_hashes(hashes)
        base = direct_feature_columns(cfg)
        write_json(output / "run_info.json", {
            "status": "FINISHED", "run_id": run.info.run_id, "reference": RATES.name,
            "common_first_day": FIRST_DAY, "split": asdict(split), "quantiles": asdict(qcfg),
            "inputs_q05_q50": base, "inputs_q90_q95": base + EXTRA,
            "label_age_half_lives": HALF_LIVES, "E7": "1/sqrt(max(1, origin_sales_roll_mean_28))",
            "normalization": "divide by training mean weight in each window",
            "model_fits": len(models), "test_evaluated": False,
            "lightgbm": lgb.__version__, "numpy": np.__version__, "pandas": pd.__version__,
            "input_sha256": {p.relative_to(REPO_ROOT).as_posix(): h for p, h in hashes.items()},
            "artifact_sha256": {p.name: sha256(p) for p in output.iterdir() if p.is_file()},
        })
        mlflow.log_artifacts(str(output), artifact_path="results")
        print(summary.to_string())
        print("PASS", run.info.run_id)


if __name__ == "__main__":
    run()
