"""Compare central 80% and 90% quantile intervals on a saved validation backtest.

Run: python -m src.evaluation.analyze_interval80 --validation-run-id <run-id>
Reads validation actuals only. It does not fit models or read test labels.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import replace
from pathlib import Path

import mlflow
import numpy as np
import pandas as pd

from src.data.split import (
    REPO_ROOT,
    WIDE_PATH,
    closed_days,
    day_columns,
    load_config,
    load_day_dates,
    make_windows,
)
from src.evaluation.quantile_metrics import (
    interval_diagnostics_per_series,
    pinball_per_series,
    quantile_coverage_per_series,
)
from src.forecast.quantile_model import load_quantile_config, quantile_name
from src.tracking import configure_tracking, load_tracking_config

INTERVALS = {
    "80": (0.10, 0.90),
    "90": (0.05, 0.95),
}
VARIANTS = ("clipped", "raw")
SCORE_COLUMNS = (
    "coverage", "below_rate", "above_rate", "invalid_rate", "mean_width_ordered",
    "pinball_lower", "pinball_upper", "cdf_le_lower", "cdf_lt_lower",
    "cdf_le_upper", "cdf_lt_upper",
)


def validate_source(client, experiment_id, run_id, split):
    source = client.get_run(run_id)
    if source.info.status != "FINISHED" or source.info.experiment_id != experiment_id:
        raise ValueError("Source must be a finished run in the quantile experiment")
    tags = source.data.tags
    if tags.get("stage") != "quantile_validation_backtest":
        raise ValueError("Source must be a completed validation backtest")
    if tags.get("test_evaluated") != "false" or source.data.params.get("evaluation_split") != "valid":
        raise ValueError("This analysis only accepts validation runs that did not evaluate test")
    config_path = Path(client.download_artifacts(run_id, "effective_config.json"))
    forecast_path = Path(client.download_artifacts(run_id, "results/forecasts_valid.csv"))
    archived = json.loads(config_path.read_text(encoding="utf-8"))
    if archived["split"] != {
        "first_day": split.first_day,
        "train_end": split.train_end,
        "valid_end": split.valid_end,
        "last_day": split.last_day,
        "horizon": split.horizon,
        "closed_month": split.closed_month,
        "closed_day": split.closed_day,
    }:
        raise ValueError("Split/calendar settings changed since the source run")
    trained_quantiles = set(archived["quantiles"]["quantiles"])
    required = {0.05, 0.10, 0.90, 0.95}
    if not required.issubset(trained_quantiles):
        raise ValueError("Source must include q05, q10, q90 and q95")
    return pd.read_csv(forecast_path), forecast_path, config_path


def _wide_prediction(frame, id_index, days, column):
    values = frame.pivot(index="id", columns="day", values=column)
    values = values.reindex(index=id_index, columns=days)
    if values.isna().any().any():
        raise ValueError(f"Saved forecasts are incomplete for {column}")
    return values


def score_window(forecasts, wide, ids, first, last, window, closed):
    days = list(range(first, last + 1))
    actual = wide.loc[ids, day_columns(first, last)]
    # Forecast pivots use integer M5 day numbers; actuals are named d_<number>.
    # Give both tables the same labels because the metric helpers align by labels.
    actual.columns = days
    keep = ~closed.reindex(days).to_numpy(dtype=bool)
    parts = []

    for variant in VARIANTS:
        for interval_name, (low, high) in INTERVALS.items():
            lower_name, upper_name = quantile_name(low), quantile_name(high)
            suffix = "" if variant == "clipped" else "_raw"
            lower = _wide_prediction(forecasts, ids, days, lower_name + suffix)
            upper = _wide_prediction(forecasts, ids, days, upper_name + suffix)
            diag = interval_diagnostics_per_series(actual, lower, upper, keep)
            diag = diag.rename(columns={
                "interval_coverage": "coverage",
                "interval_below_rate": "below_rate",
                "interval_above_rate": "above_rate",
                "interval_invalid_rate": "invalid_rate",
                "interval_mean_width_ordered": "mean_width_ordered",
            })
            diag["pinball_lower"] = pinball_per_series(actual, lower, low, keep)
            diag["pinball_upper"] = pinball_per_series(actual, upper, high, keep)
            diag["cdf_le_lower"] = quantile_coverage_per_series(actual, lower, keep)
            diag["cdf_lt_lower"] = quantile_coverage_per_series(actual, lower, keep, strict=True)
            diag["cdf_le_upper"] = quantile_coverage_per_series(actual, upper, keep)
            diag["cdf_lt_upper"] = quantile_coverage_per_series(actual, upper, keep, strict=True)
            parts.append(diag.reset_index().assign(
                window=window, interval=interval_name, variant=variant,
                nominal_coverage=1 - high + low,
            ))
    return pd.concat(parts, ignore_index=True)


def aggregate_results(per_window, n_windows):
    grouped = per_window.groupby(["interval", "variant", "id"], sort=True)
    means = grouped[list(SCORE_COLUMNS)].mean()
    counts = grouped[list(SCORE_COLUMNS)].count()
    per_series = means.where(counts.eq(n_windows)).reset_index()
    per_series["n_windows"] = n_windows

    summary_rows = []
    for (interval, variant), rows in per_series.groupby(["interval", "variant"], sort=True):
        nominal = 0.8 if interval == "80" else 0.9
        record = {
            "interval": interval,
            "variant": variant,
            "nominal_coverage": nominal,
            "n_series": int(rows["coverage"].notna().sum()),
        }
        for metric in SCORE_COLUMNS:
            record[f"{metric}_mean"] = rows[metric].mean()
            record[f"{metric}_median"] = rows[metric].median()
        record["coverage_gap_pp"] = 100 * (record["coverage_mean"] - nominal)
        summary_rows.append(record)
    summary = pd.DataFrame(summary_rows)

    window_summary = per_window.groupby(
        ["interval", "variant", "window"], sort=True
    )[list(SCORE_COLUMNS)].mean().reset_index()
    window_summary["coverage_gap_pp"] = window_summary.apply(
        lambda row: 100 * (row["coverage"] - (0.8 if row["interval"] == "80" else 0.9)),
        axis=1,
    )
    return summary, per_series, window_summary


def run_analysis(validation_run_id):
    split = load_config()
    tracking = replace(
        load_tracking_config(), experiment_name=load_quantile_config().experiment_name
    )
    client, experiment_id = configure_tracking(tracking)
    forecasts, forecast_path, config_path = validate_source(
        client, experiment_id, validation_run_id, split
    )

    valid_first, valid_last = split.ranges["valid"]
    windows = make_windows(valid_first, valid_last, split.horizon)
    expected_windows = set(range(1, len(windows) + 1))
    if set(forecasts["window"].unique()) != expected_windows:
        raise ValueError("Saved forecast windows do not match the validation split")
    ids = pd.Index(forecasts["id"].drop_duplicates().sort_values(), name="id")
    columns = [*day_columns(valid_first, valid_last)]
    wide = pd.read_parquet(WIDE_PATH, columns=["id", *columns]).set_index("id")
    if set(ids) != set(wide.index) or len(ids) != len(wide):
        raise ValueError("Saved forecast series differ from the configured M5 subset")
    required_cols = {
        "id", "day", "window", "q05", "q05_raw", "q10", "q10_raw",
        "q90", "q90_raw", "q95", "q95_raw",
    }
    if not required_cols.issubset(forecasts.columns):
        raise ValueError(f"Missing saved forecast columns: {sorted(required_cols - set(forecasts.columns))}")
    if forecasts.duplicated(["id", "day", "window"]).any():
        raise ValueError("Saved forecast keys must be unique")
    for name in ("q05", "q10", "q90", "q95"):
        clipped = forecasts[name].to_numpy(dtype=float)
        raw = forecasts[f"{name}_raw"].to_numpy(dtype=float)
        if not np.isfinite(clipped).all() or not np.isfinite(raw).all():
            raise ValueError(f"Saved {name} forecasts must be finite")
        if not np.allclose(clipped, np.maximum(raw, 0), rtol=1e-12, atol=0):
            raise ValueError(f"Saved {name} forecasts do not match the clipping rule")
    dates = load_day_dates()
    closed = closed_days(dates, split)

    window_parts = []
    for number, (first, last) in enumerate(windows, start=1):
        frame = forecasts.loc[forecasts["window"].eq(number)]
        if len(frame) != len(ids) * split.horizon:
            raise ValueError(f"Window {number} does not contain every series/day")
        if set(frame["day"].unique()) != set(range(first, last + 1)):
            raise ValueError(f"Window {number} forecast days do not match the split")
        window_parts.append(score_window(frame, wide, ids, first, last, number, closed))
    per_window = pd.concat(window_parts, ignore_index=True)
    summary, per_series, window_summary = aggregate_results(per_window, len(windows))

    source_hashes = {
        "effective_config.json": hashlib.sha256(config_path.read_bytes()).hexdigest(),
        "forecasts_valid.csv": hashlib.sha256(forecast_path.read_bytes()).hexdigest(),
    }
    with mlflow.start_run(
        experiment_id=experiment_id,
        run_name="quantile-interval-80-validation-analysis",
        tags={
            "stage": "quantile_interval80_validation_analysis",
            "source_validation_run_id": validation_run_id,
            "test_evaluated": "false",
            "model_trained": "false",
        },
    ) as active:
        output_dir = REPO_ROOT / "reports" / "quantiles" / "interval80" / active.info.run_id
        output_dir.mkdir(parents=True, exist_ok=False)
        for name, frame in (
            ("summary.csv", summary),
            ("per_series.csv", per_series),
            ("per_window.csv", per_window),
            ("window_summary.csv", window_summary),
        ):
            path = output_dir / name
            frame.to_csv(path, index=False)
            mlflow.log_artifact(str(path), artifact_path="results")
        mlflow.log_dict({
            "source_validation_run_id": validation_run_id,
            "source_sha256": source_hashes,
            "evaluation_split": "valid",
            "intervals": {name: list(bounds) for name, bounds in INTERVALS.items()},
            "aggregation": "mean_windows_within_series_then_equal_weight_series",
            "closed_day_policy": "exclude configured closed days from scoring",
        }, "analysis_provenance.json")
        mlflow.log_params({
            "source_validation_run_id": validation_run_id,
            "evaluation_split": "valid",
            "n_windows": len(windows),
            "n_series": len(ids),
            "intervals": "80:[q10,q90];90:[q05,q95]",
        })
        metrics = {}
        for row in summary.itertuples(index=False):
            prefix = f"interval{row.interval}_{row.variant}"
            for metric in ("coverage_mean", "mean_width_ordered_mean", "below_rate_mean",
                           "above_rate_mean", "invalid_rate_mean", "pinball_lower_mean",
                           "pinball_upper_mean"):
                value = getattr(row, metric)
                if np.isfinite(value):
                    metrics[f"{prefix}_{metric}"] = float(value)
        metrics["n_windows"] = len(windows)
        metrics["n_series"] = len(ids)
        mlflow.log_metrics(metrics)
        output_path = output_dir
        analysis_run_id = active.info.run_id

    print("Validation interval analysis; no test labels read")
    print(f"Source validation run: {validation_run_id}")
    print(f"Windows: {len(windows)}; series: {len(ids)}")
    print("Aggregation: average six windows within each series, then equal-weight series")
    display_cols = [
        "interval", "variant", "nominal_coverage", "coverage_mean", "coverage_median",
        "coverage_gap_pp", "mean_width_ordered_mean", "below_rate_mean", "above_rate_mean",
        "invalid_rate_mean", "pinball_lower_mean", "pinball_upper_mean", "n_series",
    ]
    display = summary[display_cols].copy()
    for col in ("nominal_coverage", "coverage_mean", "coverage_median", "below_rate_mean",
                "above_rate_mean", "invalid_rate_mean"):
        display[col] *= 100
    print(display.to_string(index=False, float_format=lambda value: f"{value:.4f}"))
    print("Coverage/tail columns are percentages; width and pinball are sales units.")
    print("Analysis run ID:", analysis_run_id)
    print("Saved results:", output_path)
    return analysis_run_id, output_path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--validation-run-id", required=True,
                        help="Completed validation backtest containing q10 and q90 forecasts")
    args = parser.parse_args()
    run_analysis(args.validation_run_id)


if __name__ == "__main__":
    main()
