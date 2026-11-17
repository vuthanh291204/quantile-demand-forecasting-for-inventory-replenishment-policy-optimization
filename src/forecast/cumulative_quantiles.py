"""Learn quantiles of cumulative demand directly, separately from daily models."""

from __future__ import annotations

import json
import platform
from dataclasses import asdict, dataclass
from pathlib import Path

import mlflow
import numpy as np
import pandas as pd

from src.data.direct_features import (
    _expand,
    _origin_snapshots,
    _through_day,
    build_direct_forecast_table,
    build_direct_training_table,
    direct_feature_columns,
)
from src.data.features import FeatureConfig, prepare_forecast_frame
from src.forecast.quantile_model import fit_quantiles, predict_quantiles
from src.tracking import configure_tracking


def _periods(period_days):
    values = tuple(period_days)
    if not values or any(type(v) is not int or v < 1 for v in values):
        raise ValueError("period_days must contain positive integers")
    if values != tuple(sorted(set(values))):
        raise ValueError("period_days must be unique and increasing")
    return values


def build_cumulative_training_table(long, end_day, period_days, origin_stride, feature_cfg):
    """Label each origin/period by sum of demand on origin+1..origin+period.

    Targets end by end_day. Closed days contribute zero and stay in the
    calendar. Origin features are reused without adding target sums to X.
    """
    periods = _periods(period_days)
    past = _through_day(long, end_day).copy()
    table = build_direct_training_table(
        past, end_day, max(periods), origin_stride, feature_cfg,
    )
    table = table.loc[table["horizon"].isin(periods)].drop(columns="sales").copy()
    past["day"] = past["d"].str.slice(2).astype(int)
    past = past.sort_values(["id", "day"])
    dates = pd.to_datetime(past["date"])
    closed = dates.dt.month.eq(feature_cfg.closed_month) & dates.dt.day.eq(feature_cfg.closed_day)
    demand = past["sales"].astype(float).where(~closed, 0.0)
    past["demand_cumsum"] = demand.groupby(past["id"], sort=False, observed=True).cumsum()
    lookup = past.set_index(["id", "day"])["demand_cumsum"]
    ends = pd.MultiIndex.from_arrays([table["id"], table["day"]])
    starts = pd.MultiIndex.from_arrays([table["id"], table["origin_day"]])
    target = lookup.reindex(ends).to_numpy() - lookup.reindex(starts).to_numpy()
    if not np.isfinite(target).all() or (target < 0).any():
        raise ValueError("Cumulative demand labels must be finite and nonnegative")
    table["demand_sum"] = target
    return table.reset_index(drop=True)


@dataclass(frozen=True)
class CumulativeQuantileBundle:
    models: dict
    category_levels: dict
    feature_config: FeatureConfig
    period_days: tuple[int, ...]
    fit_end_day: int


def fit_cumulative_quantiles(long, fit_end_day, period_days, cfg, feature_cfg, on_fitted=None):
    periods = _periods(period_days)
    train = build_cumulative_training_table(
        long, fit_end_day, periods, cfg.origin_stride, feature_cfg,
    )
    # Reuse the estimator API, whose label argument is named "sales".
    # Persisted target metadata and the public table name remain demand_sum.
    models, levels = fit_quantiles(
        train.rename(columns={"demand_sum": "sales"}), cfg, feature_cfg, on_fitted,
    )
    info = {
        "target": "cumulative_demand", "fit_end_day": fit_end_day,
        "max_training_target_day": int(train["day"].max()),
        "train_rows": len(train), "train_origins": train["origin_day"].nunique(),
        "n_features": len(direct_feature_columns(feature_cfg)), "period_days": periods,
    }
    return CumulativeQuantileBundle(models, levels, feature_cfg, periods, fit_end_day), info


def predict_cumulative_quantiles(bundle, long, origin_day):
    if type(origin_day) is not int or origin_day < bundle.fit_end_day:
        raise ValueError("Prediction origin must be an integer >= model fitting cutoff")
    future = build_direct_forecast_table(
        long, origin_day, max(bundle.period_days), bundle.feature_config,
    )
    future = future.loc[future["horizon"].isin(bundle.period_days)]
    return _predict_table(bundle, future)


def predict_cumulative_batch(bundle, long, origin_days):
    """Predict several causal origins in one pass, with fixed fitted weights.

    The maximum origin redacts later observations first. Snapshots at each
    earlier origin use only its causal lags/rolls and its observed price;
    only known calendar fields are taken from target dates. Category levels
    always come from the fitted model, never from the prediction block.
    """
    origins = list(origin_days)
    if (not origins or origins != sorted(set(origins))
            or any(type(d) is not int or d < bundle.fit_end_day for d in origins)):
        raise ValueError("Prediction origins must be unique increasing integers >= fitting cutoff")
    redacted = prepare_forecast_frame(long, max(origins), max(bundle.period_days))
    snapshots, calendar = _origin_snapshots(redacted, bundle.feature_config)
    snapshots = snapshots.loc[snapshots["origin_day"].isin(origins)]
    expected = pd.MultiIndex.from_product([redacted["id"].unique(), origins])
    actual = pd.MultiIndex.from_frame(snapshots[["id", "origin_day"]])
    if actual.has_duplicates or not actual.sort_values().equals(expected.sort_values()):
        raise ValueError("Every series needs sufficient history at every prediction origin")
    future = _expand(snapshots, calendar, max(bundle.period_days), bundle.feature_config, False)
    future = future.loc[future["horizon"].isin(bundle.period_days)]
    return _predict_table(bundle, future)


def _predict_table(bundle, future):
    result = predict_quantiles(
        bundle.models, future, bundle.feature_config, bundle.category_levels,
    )
    # Finite-grid monotone repair for the NEW cumulative forecasts only.
    # Model insertion order follows cfg.quantiles (validated as increasing).
    names = list(bundle.models)
    clipped = result[names].to_numpy(dtype=float)
    result["quantile_rearranged"] = (np.diff(clipped, axis=1) < 0).any(axis=1)
    result[names] = np.sort(clipped, axis=1)
    rename = {"day": "end_day", "date": "end_date", "horizon": "period_days"}
    for name in bundle.models:
        rename[name] = f"{name}_sum"
        rename[f"{name}_raw"] = f"{name}_sum_raw"
    return result.rename(columns=rename).assign(
        fit_end_day=bundle.fit_end_day, target="cumulative_demand",
    ).reset_index(drop=True)


def run_first_decision(long, split, cfg, feature_cfg, period_days, tracking_cfg,
                       output_root, config_path):
    """Train through train_end; predict at END of the first validation day.

    The first validation day's observed sales are allowed as past information
    for that day's order. They are not training labels or scoring targets.
    """
    client, experiment_id = configure_tracking(tracking_cfg)
    with mlflow.start_run(
        experiment_id=experiment_id, run_name="cumulative-first-decision",
        tags={"stage": "cumulative_quantile_first_decision", "target": "cumulative_demand",
              "validation_scored": "false", "test_evaluated": "false"},
    ) as run:
        def save_model(name, model):
            mlflow.log_text(model.booster_.model_to_string(), f"models/{name}.txt")
            mlflow.log_metric(f"{name}_iterations", model.booster_.current_iteration())

        bundle, info = fit_cumulative_quantiles(
            long, split.train_end, period_days, cfg, feature_cfg, save_model,
        )
        forecasts = predict_cumulative_quantiles(bundle, long, split.train_end + 1)
        info.update({
            "decision_day": split.train_end + 1, "forecast_rows": len(forecasts),
            "forecast_series": forecasts["id"].nunique(),
            "quantiles": list(cfg.quantiles), "validation_scored": False,
            "test_evaluated": False, "python": platform.python_version(),
            "closed_target_days": "zero demand; calendar days retained",
            "postprocessing": "clip negatives, sort cumulative quantiles per row; keep raw values",
            "quantile_crossing_rows_before_repair": int(forecasts["quantile_rearranged"].sum()),
            "quantile_crossing_rows_after_repair": 0,
            "effective_config": {"forecast": asdict(cfg), "features": asdict(feature_cfg),
                                 "split": asdict(split)},
        })
        output = Path(output_root) / run.info.run_id
        output.mkdir(parents=True, exist_ok=False)
        forecasts.to_csv(output / "forecasts_cumulative.csv", index=False)
        (output / "run_info.json").write_text(
            json.dumps(info, indent=2, ensure_ascii=False, allow_nan=False), encoding="utf-8",
        )
        mlflow.log_params({**cfg.model_params, "quantiles": str(cfg.quantiles),
                           "period_days": str(bundle.period_days),
                           "origin_stride": cfg.origin_stride, "fit_end_day": split.train_end,
                           "target": "cumulative_demand"})
        mlflow.log_metrics({
            "train_rows": info["train_rows"], "forecast_rows": len(forecasts),
            "quantile_crossing_rows_before_repair": info["quantile_crossing_rows_before_repair"],
            "quantile_crossing_rows_after_repair": info["quantile_crossing_rows_after_repair"],
        })
        mlflow.log_dict(bundle.category_levels, "models/category_levels.json")
        mlflow.log_dict({"feature_columns": direct_feature_columns(feature_cfg)},
                        "models/feature_schema.json")
        mlflow.log_artifact(str(config_path), artifact_path="snapshot")
        for name in ("forecasts_cumulative.csv", "run_info.json"):
            mlflow.log_artifact(str(output / name))
        for module in ("src/forecast/cumulative_quantiles.py", "src/data/direct_features.py",
                       "src/data/features.py", "src/forecast/quantile_model.py",
                       "src/simulation/quantile_policy.py", "src/simulation/policies.py",
                       "configs/subset_ids.csv"):
            mlflow.log_artifact(str(Path(__file__).resolve().parents[2] / module),
                                artifact_path="snapshot")
        run_id = run.info.run_id
    print(f"Run ID: {run_id}; status: {client.get_run(run_id).info.status}")
    print(f"Training target: cumulative demand; fit through d_{split.train_end}")
    print(f"Train rows={info['train_rows']}; origins={info['train_origins']}; "
          f"max target day={info['max_training_target_day']}")
    print(f"Decision origin=d_{split.train_end + 1}; forecast rows={len(forecasts)}; "
          f"series={info['forecast_series']}; periods={bundle.period_days}")
    print(f"Quantile crossing rows: {info['quantile_crossing_rows_before_repair']} before repair, "
          f"{info['quantile_crossing_rows_after_repair']} after repair; raw values retained")
    print(f"Output directory: {output}")
    return forecasts, output, run_id
