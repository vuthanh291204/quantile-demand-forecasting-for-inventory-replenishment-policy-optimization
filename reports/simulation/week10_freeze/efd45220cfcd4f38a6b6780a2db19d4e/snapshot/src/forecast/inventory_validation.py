"""Cached rolling-origin cumulative forecasts for inventory validation only."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict
from importlib.metadata import version
from pathlib import Path

import mlflow
import numpy as np
import pandas as pd

from src.data.split import REPO_ROOT
from src.forecast.cumulative_quantiles import (
    fit_cumulative_quantiles,
    predict_cumulative_batch,
)
from src.forecast.quantile_model import quantile_name
from src.tracking import configure_tracking

DEFAULT_CACHE = REPO_ROOT / "data" / "processed" / "inventory_validation"


def sha256_file(path):
    with open(path, "rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def validation_protocol(long_path, ids, split, cfg, feature_cfg, periods, refit_days):
    return {
        "schema_version": 1, "input_sha256": sha256_file(long_path), "ids": sorted(ids),
        "split": asdict(split), "forecast_config": asdict(cfg), "features": asdict(feature_cfg),
        "period_days": list(periods), "refit_days": refit_days,
        "libraries": {name: version(name) for name in ("numpy", "pandas", "lightgbm")},
        "code_sha256": {name: sha256_file(REPO_ROOT / name) for name in (
            "src/forecast/inventory_validation.py", "src/forecast/cumulative_quantiles.py",
            "src/forecast/quantile_model.py", "src/data/direct_features.py", "src/data/features.py",
        )},
    }


def validate_validation_forecasts(forecasts, ids, split, periods, quantiles, refit_days):
    expected = pd.MultiIndex.from_product(
        [sorted(ids), range(split.train_end + 1, split.valid_end + 1), periods],
        names=["id", "origin_day", "period_days"],
    )
    actual = pd.MultiIndex.from_frame(forecasts[["id", "origin_day", "period_days"]])
    if actual.has_duplicates or not actual.sort_values().equals(expected.sort_values()):
        raise ValueError("Incomplete or duplicate validation forecast keys")
    fits = split.train_end + ((forecasts["origin_day"] - split.train_end - 1) // refit_days) * refit_days
    if (not forecasts["target"].eq("cumulative_demand").all()
            or not forecasts["fit_end_day"].eq(fits).all()
            or not forecasts["end_day"].eq(forecasts["origin_day"] + forecasts["period_days"]).all()):
        raise ValueError("Forecast provenance disagrees with the validation protocol")
    columns = [f"{quantile_name(q)}_sum" for q in quantiles]
    if not np.isfinite(forecasts[columns].to_numpy()).all() or (forecasts[columns] < 0).any().any():
        raise ValueError("Invalid cumulative quantiles")
    if (np.diff(forecasts[columns].to_numpy(), axis=1) < 0).any():
        raise ValueError("Repaired quantiles must be ordered")


def get_validation_forecasts(long, long_path, split, cfg, feature_cfg, periods,
                             refit_days, tracking_cfg, cache_root=DEFAULT_CACHE):
    """A content-addressed cache is reusable only for identical data/code/settings."""
    protocol = validation_protocol(long_path, long["id"].unique(), split, cfg, feature_cfg, periods, refit_days)
    payload = json.dumps(protocol, sort_keys=True)
    key = hashlib.sha256(payload.encode()).hexdigest()
    directory = Path(cache_root) / key
    parquet, manifest = directory / "forecasts.parquet", directory / "manifest.json"
    if parquet.exists() and manifest.exists():
        info = json.loads(manifest.read_text(encoding="utf-8"))
        if info.get("cache_key") == key and info.get("forecasts_sha256") == sha256_file(parquet):
            forecasts = pd.read_parquet(parquet)
            validate_validation_forecasts(forecasts, protocol["ids"], split, periods, cfg.quantiles, refit_days)
            print(f"Forecast cache hit: {key[:12]}; rows={len(forecasts)}", flush=True)
            return forecasts, info
    client, experiment_id = configure_tracking(tracking_cfg)
    parts, fits = [], []
    with mlflow.start_run(experiment_id=experiment_id, run_name="inventory-validation-forecasts",
                          tags={"stage": "inventory_validation_forecasts", "test_evaluated": "false"}) as run:
        starts = list(range(split.train_end + 1, split.valid_end + 1, refit_days))
        for number, first in enumerate(starts, 1):
            cutoff = first - 1
            last = min(first + refit_days - 1, split.valid_end)
            print(f"Forecast block {number}/{len(starts)}: fit through d_{cutoff}; decisions d_{first}..d_{last}", flush=True)

            def save_model(name, model, end=cutoff):
                mlflow.log_text(model.booster_.model_to_string(), f"models/d_{end}/{name}.txt")

            bundle, fit_info = fit_cumulative_quantiles(long, cutoff, periods, cfg, feature_cfg, save_model)
            forecasts = predict_cumulative_batch(bundle, long, list(range(first, last + 1)))
            parts.append(forecasts)
            fits.append(fit_info)
            mlflow.log_dict(bundle.category_levels, f"models/d_{cutoff}/category_levels.json")
        forecasts = pd.concat(parts, ignore_index=True).sort_values(
            ["id", "origin_day", "period_days"],
        ).reset_index(drop=True)
        validate_validation_forecasts(forecasts, protocol["ids"], split, periods, cfg.quantiles, refit_days)
        directory.mkdir(parents=True, exist_ok=True)
        forecasts.to_parquet(parquet, index=False)
        info = {"cache_key": key, "protocol": protocol, "forecast_run_id": run.info.run_id,
                "rows": len(forecasts), "fit_windows": fits, "test_evaluated": False,
                "forecasts_sha256": sha256_file(parquet), "cache_path": str(parquet)}
        manifest.write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
        mlflow.log_dict(info, "forecast_manifest.json")
        mlflow.log_artifact(str(parquet))
        mlflow.log_metrics({"forecast_rows": len(forecasts), "n_refits": len(fits),
                            "quantile_rearranged_rows": int(forecasts["quantile_rearranged"].sum())})
        for relative in protocol["code_sha256"]:
            mlflow.log_artifact(str(REPO_ROOT / relative), artifact_path="snapshot")
    print(f"Forecast run: {info['forecast_run_id']}; status={client.get_run(info['forecast_run_id']).info.status}", flush=True)
    return forecasts, info


def cumulative_validation_diagnostics(forecasts, data, split, quantiles):
    """Never score a cumulative target extending past validation into test."""
    scored = forecasts.loc[forecasts["end_day"].le(split.valid_end)].copy()
    mapping = {series_id: i for i, series_id in enumerate(data["ids"])}
    series = scored["id"].map(mapping).to_numpy(int)
    origin = scored["origin_day"].to_numpy(int) - split.first_day
    end = scored["end_day"].to_numpy(int) - split.first_day
    cumulative = np.pad(data["demand"].cumsum(axis=1), ((0, 0), (1, 0)))
    y = cumulative[series, end + 1] - cumulative[series, origin + 1]
    rows = []
    for q in quantiles:
        for variant, suffix in (("raw", "_raw"), ("rearranged", "")):
            prediction = scored[f"{quantile_name(q)}_sum{suffix}"].to_numpy(float)
            error = y - prediction
            scores = scored[["id", "period_days"]].assign(
                pinball=np.maximum(q * error, (q - 1) * error),
                coverage_le=y <= prediction, coverage_lt=y < prediction,
            )
            for period, block in scores.groupby("period_days", sort=True):
                macro = block.groupby("id", observed=True)[["pinball", "coverage_le", "coverage_lt"]].mean().mean()
                rows.append({"period_days": int(period), "quantile": q, "variant": variant,
                             "n_observations": len(block), "n_series": block["id"].nunique(),
                             **macro.to_dict()})
    return pd.DataFrame(rows)
