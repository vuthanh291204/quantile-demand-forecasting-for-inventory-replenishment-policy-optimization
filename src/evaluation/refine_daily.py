"""Compare daily rate corrections against the fixed full-panel validation run."""
import json

import lightgbm as lgb
import mlflow
import pandas as pd

from src.data.common_window_features import common_forecast_table, common_training_table
from src.data.daily_features import enrich
from src.data.features import SOURCE_COLUMNS
from src.data.split import (
    LONG_PATH,
    REPO_ROOT,
    closed_days,
    load_day_dates,
    make_windows,
)
from src.evaluation.compare_quantile_baseline import sha256, write_json
from src.evaluation.run_daily_forecasts import evaluate
from src.evaluation.run_quantile_scaling import (
    E0,
    FIRST_DAY,
    check_hashes,
    load_reference,
)
from src.forecast.daily_rate import CONTEXT, HISTORY, PARAMS, fit_rates, mixed_quantiles
from src.tracking import TrackingConfig, configure_tracking

REFERENCE = REPO_ROOT / "reports/daily_validation/b2f564cc44ab42cba78cdfc8edebae00"


def run():
    split, qcfg, cfg, hashes = load_reference()
    source = json.loads((REFERENCE / "run_info.json").read_text(encoding="utf-8"))
    if source["status"] != "FINISHED" or source["e0_run"] != E0.name or source["test_evaluated"]:
        raise ValueError("Need a completed daily validation reference")
    for name in ("points.parquet", "quantiles.parquet", "audit.csv"):
        hashes[REFERENCE / name] = source["artifact_sha256"][name]
    check_hashes(hashes)
    audit = pd.read_csv(REFERENCE / "audit.csv").set_index("window")
    dates = load_day_dates()
    closed = closed_days(dates, split)
    long = pd.read_parquet(LONG_PATH, columns=list(SOURCE_COLUMNS),
                           filters=[("date", "<=", dates.loc[split.valid_end])])
    wide = long.pivot(index="id", columns="d", values="sales").sort_index()
    tracking = TrackingConfig("daily-common-point-interval-validation", REPO_ROOT / "mlruns")
    _, experiment = configure_tracking(tracking)
    with mlflow.start_run(experiment_id=experiment, run_name="daily-rate",
                          tags={"reference": REFERENCE.name, "test_evaluated": "false"}) as run:
        output = REFERENCE.parent / run.info.run_id
        output.mkdir(parents=True, exist_ok=False)
        print("Output:", output, flush=True)
        checkpoints = tracking.storage_dir / "daily_models" / run.info.run_id
        models, parts = [], []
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
            train = enrich(train, wide, closed, FIRST_DAY, split.horizon, add_level=True)
            future = enrich(future, wide, closed, FIRST_DAY, split.horizon, add_level=True)
            directory = checkpoints / f"window_{n:02d}"
            directory.mkdir(parents=True, exist_ok=False)

            def save(name, model, folder=directory):
                path = folder / f"{name}.txt"
                model.booster_.save_model(str(path))
                models.append({"file": path.relative_to(checkpoints).as_posix(),
                               "sha256": sha256(path)})

            point, levels = fit_rates(train, future, cfg, save)
            write_json(directory / "categories.json", levels)
            parts.append(point.assign(window=n))
            print(f"Rate {n}/{len(windows)} d_{origin}", flush=True)
        rates = pd.concat(parts, ignore_index=True)
        points = pd.read_parquet(REFERENCE / "points.parquet").merge(
            rates, on=["id", "day", "window"], validate="one_to_one")
        interval = pd.read_parquet(REFERENCE / "quantiles.parquet")
        base = pd.read_csv(E0 / "forecasts_valid.csv", float_precision="round_trip")
        mixed = mixed_quantiles(base, interval, qcfg.quantiles)
        rates.to_parquet(output / "rates.parquet", index=False)
        mixed.to_parquet(output / "mixed.parquet", index=False)
        pd.DataFrame(models).to_csv(output / "models.csv", index=False)
        evaluate(output, points, interval, wide, dates, split, qcfg, {"mixed_ordered": mixed})
        check_hashes(hashes)
        write_json(output / "run_info.json", {
            "status": "FINISHED", "run_id": run.info.run_id, "reference": REFERENCE.name,
            "first_day": FIRST_DAY, "split": source["split"], "lightgbm": lgb.__version__,
            "context": CONTEXT, "history": HISTORY, "params": PARAMS,
            "model_fits": len(models), "test_evaluated": False,
            "input_sha256": {str(p.relative_to(REPO_ROOT)): h for p, h in hashes.items()},
            "artifact_sha256": {p.name: sha256(p) for p in output.iterdir() if p.is_file()},
        })
        mlflow.log_artifacts(str(output), artifact_path="results")
        print("PASS", run.info.run_id)


if __name__ == "__main__":
    run()
