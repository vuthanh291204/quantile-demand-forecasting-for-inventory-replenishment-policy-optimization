"""Export pinned validation forecasts for the demo, without training or scoring.

Run: python -m src.forecast.export_demo
Check an existing export offline: python -m src.forecast.export_demo --check DIRECTORY
"""

from __future__ import annotations

import argparse
import hashlib
import json
import tempfile
import tomllib
import uuid
from dataclasses import asdict
from pathlib import Path

import pandas as pd

from src.data.split import LONG_PATH, REPO_ROOT, load_config
from src.forecast.demo_artifacts import (
    DAILY_MODELS,
    PERIODS,
    load_bundle,
    sha256,
    supported_origins,
    validate_cumulative,
    validate_daily,
    validate_fit_windows,
)

DEFAULT_CONFIG = REPO_ROOT / "configs" / "demo_artifacts.toml"
OUTPUT_ROOT = REPO_ROOT / "reports" / "demo" / "forecast_bundles"
STAGES = {"lightgbm_daily": "quantile_validation_backtest",
          "gru_daily": "gru_quantile_validation_comparison",
          "lightgbm_cumulative": "inventory_validation_forecasts"}


def export_bundle(client, source_ids, ids, split, input_sha256, day_one, output_root):
    """Read three FINISHED MLflow sources; publish a new, self-contained bundle."""
    if set(source_ids) != set(STAGES) or len(set(source_ids.values())) != 3:
        raise ValueError("Need three explicitly pinned source runs")
    if not ids or ids != sorted(set(ids)):
        raise ValueError("Need sorted unique subset ids")
    provenance = {}
    for key, stage in STAGES.items():
        source = client.get_run(source_ids[key])
        if (source.info.status != "FINISHED" or source.info.lifecycle_stage != "active"
                or source.data.tags.get("stage") != stage
                or source.data.tags.get("test_evaluated") != "false"):
            raise ValueError(f"{key}: need an active FINISHED validation source with stage {stage}")
        provenance[key] = {"run_id": source_ids[key], "stage": stage, "artifacts_sha256": {}}

    with tempfile.TemporaryDirectory(prefix="forecast-export-") as scratch:
        def receive(key, artifact):
            destination = Path(scratch) / key
            destination.mkdir(exist_ok=True)
            path = Path(client.download_artifacts(source_ids[key], artifact, str(destination)))
            provenance[key]["artifacts_sha256"][artifact] = sha256(path)
            return path

        daily_path = receive("lightgbm_daily", "results/forecasts_valid.csv")
        daily_config = json.loads(receive("lightgbm_daily", "effective_config.json").read_text(encoding="utf-8"))
        fit_windows = {
            DAILY_MODELS[0]: pd.read_csv(receive("lightgbm_daily", "results/window_info_valid.csv")),
            DAILY_MODELS[1]: pd.read_csv(receive("gru_daily", "results/window_info.csv")),
        }
        comparison_path = receive("gru_daily", "results/forecasts_valid.csv")
        comparison_info = json.loads(receive("gru_daily", "results/run_info.json").read_text(encoding="utf-8"))
        sum_path = receive("lightgbm_cumulative", "forecasts.parquet")
        sum_info = json.loads(receive("lightgbm_cumulative", "forecast_manifest.json").read_text(encoding="utf-8"))
        protocol = sum_info["protocol"]
        if (daily_config["split"] != asdict(split)
                or daily_config != comparison_info["provenance"]["lightgbm_effective_config"]
                or comparison_info["effective_config"]["split"] != asdict(split)
                or protocol["split"] != asdict(split)
                or protocol["ids"] != ids or protocol["input_sha256"] != input_sha256
                or protocol["period_days"] != list(PERIODS) or protocol["refit_days"] != split.horizon
                or protocol["forecast_config"]["quantiles"] != [0.5, 0.9, 0.95]):
            raise ValueError("Source split, subset, input checksum or cumulative protocol differs")
        cache_key = hashlib.sha256(json.dumps(protocol, sort_keys=True).encode()).hexdigest()
        if (sum_info["forecast_run_id"] != source_ids["lightgbm_cumulative"]
                or sum_info["test_evaluated"] is not False or sum_info["cache_key"] != cache_key
                or sum_info["forecasts_sha256"] != sha256(sum_path)):
            raise ValueError("Cumulative source manifest/checksum disagrees with forecast artifact")
        if (comparison_info["status"] != "FINISHED" or comparison_info["test_evaluated"] is not False
                or comparison_info["run_id"] != source_ids["gru_daily"]
                or comparison_info["artifact_sha256"]["forecasts_valid.csv"] != sha256(comparison_path)
                or comparison_info["provenance"]["lightgbm_validation_run_id"] != source_ids["lightgbm_daily"]
                or comparison_info["provenance"]["lightgbm_artifact_sha256"]["results/forecasts_valid.csv"]
                != sha256(daily_path)):
            raise ValueError("GRU comparison source provenance/checksum disagrees with artifacts")
        daily = {DAILY_MODELS[0]: pd.read_csv(daily_path, parse_dates=["date"], float_precision="round_trip")}
        comparison = pd.read_csv(comparison_path, parse_dates=["date"], float_precision="round_trip")
        if set(comparison["model"].unique()) != set(DAILY_MODELS):
            raise ValueError("Comparison source must contain exactly LightGBM and GRU")
        keys = ["id", "origin_day", "day"]
        archived = comparison.loc[comparison["model"].eq(DAILY_MODELS[0])].drop(columns="model")
        pd.testing.assert_frame_equal(
            daily[DAILY_MODELS[0]].sort_values(keys).reset_index(drop=True),
            archived.sort_values(keys).reset_index(drop=True), check_exact=True, check_dtype=False,
        )
        daily[DAILY_MODELS[1]] = comparison.loc[comparison["model"].eq(DAILY_MODELS[1])].drop(columns="model")
        cumulative = pd.read_parquet(sum_path)
        for frame in fit_windows.values():
            validate_fit_windows(frame, split)
        for frame in daily.values():
            validate_daily(frame, ids, split, day_one)
        validate_cumulative(cumulative, ids, split, day_one, protocol["refit_days"])
        if len(cumulative) != sum_info["rows"]:
            raise ValueError("Cumulative source row count disagrees with manifest")
        forecast_only = {"id", "origin_day", "day", "date", "horizon", "window",
                         "q05", "q50", "q90", "q95", "q05_raw", "q50_raw", "q90_raw", "q95_raw"}
        sum_only = {"id", "origin_day", "period_days", "end_day", "end_date", "fit_end_day",
                    "target", "quantile_rearranged", "q50_sum", "q90_sum", "q95_sum",
                    "q50_sum_raw", "q90_sum_raw", "q95_sum_raw"}
        if any(set(frame) - forecast_only for frame in daily.values()) or set(cumulative) - sum_only:
            raise ValueError("Source artifacts contain columns outside the forecast-only schema")

        # All source checks precede output creation. Never overwrite a prior run.
        output = Path(output_root) / uuid.uuid4().hex
        output.mkdir(parents=True, exist_ok=False)
        frames = {f"{model}.parquet": frame.sort_values(keys).reset_index(drop=True)
                  for model, frame in daily.items()}
        frames["cumulative.parquet"] = cumulative.sort_values(["id", "origin_day", "period_days"]).reset_index(drop=True)
        files = {}
        for name, frame in frames.items():
            frame.to_parquet(output / name, index=False)
            files[name] = {"sha256": sha256(output / name), "rows": len(frame)}
        info = {"schema_version": 1, "status": "FINISHED", "bundle_id": output.name,
                "model_trained": False, "test_evaluated": False, "demand_labels_included": False,
                "split": asdict(split), "ids": ids, "day_one": str(pd.Timestamp(day_one).date()),
                "input_sha256": input_sha256, "refit_days": protocol["refit_days"],
                "supported_origins": supported_origins(split), "files": files, "sources": provenance,
                "daily_fit_windows": {model: frame[["origin_day", "last_training_target"]].to_dict("records")
                                      for model, frame in fit_windows.items()},
                "scenarios": {"lead_time_days": [3], "order_cover_days": [1, 3, 7],
                              "quantiles": [0.5, 0.9, 0.95], "period_days": list(PERIODS)},
                "daily_postprocessing": "maximum(raw, 0); no sorting",
                "cumulative_postprocessing": "sort(maximum(raw, 0)); retain rearrangement flag",
                "daily_backend": "lightgbm_quantile", "cumulative_backend": "lightgbm_quantile",
                "gru_role": "daily_display_comparison_only; no cumulative policy backend",
                "validation_use": "development; first GRU window used for epoch selection",
                "code_sha256": {name: sha256(REPO_ROOT / name) for name in (
                    "src/forecast/demo_artifacts.py", "src/forecast/export_demo.py")}}
        (output / "manifest.json").write_text(json.dumps(info, indent=2, allow_nan=False), encoding="utf-8")
        load_bundle(output)
    return output


def print_summary(directory):
    bundle = load_bundle(directory)
    info = bundle.manifest
    print(f"Bundle: {directory}")
    print(f"Status: {info['status']}; series={len(info['ids'])}")
    for name, details in info["files"].items():
        print(f"{name}: rows={details['rows']}; sha256={details['sha256']}")
    print(f"Decision origins: {info['supported_origins']}")
    print("Supported: L=3; cover=1/3/7; cumulative quantile=0.50/0.90/0.95")
    print("LightGBM policy backend; GRU daily comparison only. No training, scoring or test evaluation.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--check", type=Path, help="verify a prepared bundle offline, without MLflow")
    args = parser.parse_args()
    if args.check is not None:
        print_summary(args.check)
        return
    from mlflow.tracking import MlflowClient

    from src.tracking import load_tracking_config

    with args.config.open("rb") as stream:
        sources = tomllib.load(stream)["sources"]
    calendar = pd.read_parquet(LONG_PATH, columns=["d", "date"]).drop_duplicates()
    days = calendar["d"].str.slice(2).astype(int)
    day_one = pd.to_datetime(calendar["date"]) - pd.to_timedelta(days - 1, unit="D")
    if day_one.isna().any() or day_one.nunique() != 1:
        raise ValueError("M5 calendar must have consistent day/date offsets")
    ids = pd.read_csv(REPO_ROOT / "configs" / "subset_ids.csv")["id"].tolist()
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate subset ids")
    output = export_bundle(
        MlflowClient(load_tracking_config().tracking_uri), sources, sorted(ids), load_config(),
        sha256(LONG_PATH), day_one.iloc[0], OUTPUT_ROOT,
    )
    print_summary(output)


if __name__ == "__main__":
    main()
