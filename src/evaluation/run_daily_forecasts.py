"""Run paired daily point and interval experiments on common-window validation."""
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict

import lightgbm as lgb
import mlflow
import numpy as np
import pandas as pd
import statsforecast

from src.data.common_window_features import common_forecast_table, common_training_table
from src.data.daily_features import EXTRA, enrich
from src.data.features import SOURCE_COLUMNS
from src.data.split import (
    LONG_PATH,
    REPO_ROOT,
    closed_days,
    load_day_dates,
    make_windows,
)
from src.evaluation.common_point import (
    POINT_METRICS,
    baseline_predictions,
    score_points,
)
from src.evaluation.compare_quantile_baseline import (
    empirical_forecast,
    sha256,
    write_json,
)
from src.evaluation.quantile_scaling_report import (
    LOSS,
    METRICS,
    score_method,
    volume_groups,
)
from src.evaluation.run_quantile_scaling import (
    E0,
    FIRST_DAY,
    check_hashes,
    load_reference,
)
from src.forecast.daily_model import POINT_METHODS, POINT_PARAMS, fit_daily, ordered
from src.tracking import TrackingConfig, configure_tracking


def summarize(output, task, rows, groups, metrics):
    data = rows.merge(groups, on="id", validate="many_to_one")
    data.to_parquet(output / f"{task}_scores.parquet", index=False)
    for key in ("window", "volume_group", "id"):
        by = data.groupby(["method", key], observed=True)[metrics].mean()
        by.to_csv(output / f"{task}_by_{key}.csv")
    summary = data.groupby("method")[metrics].mean().sort_values(metrics[0])
    summary["defined_sku_windows"] = data.groupby("method")[metrics[0]].count()
    summary["total_sku_windows"] = data.groupby("method").size()
    summary.to_csv(output / f"{task}_summary.csv")
    print(summary.to_string(), flush=True)
    for method, row in summary.iterrows():
        mlflow.log_metric(f"{method}_{metrics[0]}", row[metrics[0]])


def evaluate(output, points, interval, wide, dates, split, qcfg, extra_intervals=None):
    closed = closed_days(dates, split)
    groups = volume_groups(wide, closed, FIRST_DAY, split.train_end)
    summarize(output, "point", score_points(points, wide, dates, split, FIRST_DAY),
              groups, POINT_METRICS)
    ref = pd.read_csv(E0 / "forecasts_valid.csv", float_precision="round_trip")
    empirical = pd.concat([
        empirical_forecast(wide, dates, closed, start - 1, split.horizon).assign(window=n)
        for n, (start, _) in enumerate(make_windows(*split.ranges["valid"], split.horizon), 1)
    ], ignore_index=True)
    saved = pd.read_csv(E0 / "summary.csv").set_index(["method", "metric"])["mean"]
    scores = []
    for name, frame in {
        "empirical_56d": empirical,
        "lightgbm_common_window": ref,
        "E0_ordered": ordered(ref, qcfg.quantiles),
        "enriched": interval,
        "enriched_ordered": ordered(interval, qcfg.quantiles),
        **(extra_intervals or {}),
    }.items():
        _, rows, _ = score_method(frame, wide, dates, closed, split)
        clipped = rows.loc[rows.variant.eq("clipped")].assign(method=name)
        if name in ("empirical_56d", "lightgbm_common_window"):
            np.testing.assert_allclose(clipped[LOSS].mean(), saved.loc[(name, LOSS)], atol=1e-12, rtol=0)
        scores.append(clipped)
    summarize(output, "interval", pd.concat(scores, ignore_index=True), groups,
              [LOSS, *[m for m in METRICS if m != LOSS]])


def run():
    split, qcfg, cfg, hashes = load_reference()
    dates = load_day_dates()
    closed = closed_days(dates, split)
    long = pd.read_parquet(LONG_PATH, columns=list(SOURCE_COLUMNS),
                           filters=[("date", "<=", dates.loc[split.valid_end])])
    wide = long.pivot(index="id", columns="d", values="sales").sort_index()
    audit = pd.read_csv(E0 / "training_audit.csv").set_index("window")
    tracking = TrackingConfig("daily-common-point-interval-validation", REPO_ROOT / "mlruns")
    _, experiment = configure_tracking(tracking)
    with mlflow.start_run(experiment_id=experiment, run_name="daily-enriched",
                          tags={"e0_run": E0.name, "test_evaluated": "false"}) as run:
        output = REPO_ROOT / "reports/daily_validation" / run.info.run_id
        output.mkdir(parents=True, exist_ok=False)
        print("Output:", output, flush=True)
        checkpoints = tracking.storage_dir / "daily_models" / run.info.run_id
        windows = make_windows(*split.ranges["valid"], split.horizon)
        point_parts, quantile_parts, models, records = [], [], [], []
        with ProcessPoolExecutor(max_workers=1) as pool:
            baseline = pool.submit(baseline_predictions, wide, dates, split, FIRST_DAY)
            for n, (start, _) in enumerate(windows, 1):
                origin = start - 1
                train = common_training_table(long, origin, FIRST_DAY, split.horizon,
                                              qcfg.origin_stride, cfg)
                future = common_forecast_table(long, origin, FIRST_DAY, split.horizon, cfg)
                ref = audit.loc[n]
                if (ref.origin_day != origin or len(train) != ref.train_rows
                        or train.day.max() != origin or train.day.min() != ref.first_label_day
                        or not train.groupby("id").size().eq(ref.train_rows_per_sku).all()):
                    raise ValueError("Training grid differs from E0")
                train = enrich(train, wide, closed, FIRST_DAY, split.horizon)
                future = enrich(future, wide, closed, FIRST_DAY, split.horizon)
                directory = checkpoints / f"window_{n:02d}"
                directory.mkdir(parents=True, exist_ok=False)

                def save(name, model, folder=directory):
                    path = folder / f"{name}.txt"
                    model.booster_.save_model(str(path))
                    models.append({"file": path.relative_to(checkpoints).as_posix(),
                                   "sha256": sha256(path)})

                point, quantile, levels = fit_daily(train, future, qcfg, cfg, save)
                write_json(directory / "categories.json", levels)
                point_parts.append(point.assign(window=n))
                quantile_parts.append(quantile.assign(window=n))
                point.to_parquet(directory / "point.parquet", index=False)
                quantile.to_parquet(directory / "quantiles.parquet", index=False)
                records.append({"window": n, "origin": origin, "train_rows": len(train),
                                "last_label": int(train.day.max()), "predictions": len(future),
                                "spike_origins": int(future.iqr_origin_spike.sum() / split.horizon)})
                print(f"LightGBM {n}/{len(windows)} d_{origin}: {len(train)} rows", flush=True)
            keys = ["id", "window", "day"]
            points = baseline.result().merge(pd.concat(point_parts)[keys + list(POINT_METHODS)],
                                             on=keys, validate="one_to_one")
        interval = pd.concat(quantile_parts, ignore_index=True)
        points.to_parquet(output / "points.parquet", index=False)
        interval.to_parquet(output / "quantiles.parquet", index=False)
        pd.DataFrame(records).to_csv(output / "audit.csv", index=False)
        pd.DataFrame(models).to_csv(output / "models.csv", index=False)
        evaluate(output, points, interval, wide, dates, split, qcfg)
        check_hashes(hashes)
        write_json(output / "run_info.json", {
            "status": "FINISHED", "run_id": run.info.run_id, "e0_run": E0.name,
            "first_day": FIRST_DAY, "split": asdict(split), "features": asdict(cfg),
            "extra_features": EXTRA, "quantile_config": asdict(qcfg), "point_params": POINT_PARAMS,
            "point_methods": POINT_METHODS, "model_fits": len(models), "test_evaluated": False,
            "lightgbm": lgb.__version__, "numpy": np.__version__, "pandas": pd.__version__,
            "statsforecast": statsforecast.__version__,
            "input_sha256": {str(p.relative_to(REPO_ROOT)): h for p, h in hashes.items()},
            "artifact_sha256": {p.name: sha256(p) for p in output.iterdir() if p.is_file()},
        })
        mlflow.log_artifacts(str(output), artifact_path="results")
        print("PASS", run.info.run_id)


if __name__ == "__main__":
    run()
