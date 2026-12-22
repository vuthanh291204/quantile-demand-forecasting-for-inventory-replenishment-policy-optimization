"""Compare saved daily LightGBM quantiles with a fixed 56-day empirical baseline.

python -m src.evaluation.compare_quantile_baseline
No training, model selection, MLflow runs or changes to historical artifacts.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import subprocess
import time
import tomllib
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import numpy as np
import pandas as pd

from src.data.split import (
    REPO_ROOT,
    closed_days,
    day_columns,
    load_config,
    load_day_dates,
    make_windows,
)
from src.evaluation.backtest_quantiles import aggregate_quantile_windows
from src.evaluation.plot_quantiles import training_volume_stats
from src.evaluation.score_quantiles import (
    QUANTILES,
    score_quantile_window,
    summarize_quantile_scores,
)
from src.forecast.quantile_model import quantile_name

DEFAULT_CONFIG = REPO_ROOT / "configs/quantile_baseline_comparison.toml"
BASELINE = "empirical_56d"
MODEL = "lightgbm_saved"
PINBALL = [f"pinball_{quantile_name(q)}" for q in QUANTILES]
REPORT_METRICS = [*PINBALL, "pinball_mean_four", "interval90_coverage",
                  "interval90_mean_width_ordered", "crossing_rate"]


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False)
                          + "\n", encoding="utf-8")


def empirical_forecast(wide, dates, closed, origin, horizon, history_days=56):
    """Read only the fixed past calendar window; never refresh within the horizon."""
    if type(history_days) is not int or history_days < 1 or origin < history_days:
        raise ValueError("Need a positive history window entirely before the forecast")
    if wide.empty or wide.index.has_duplicates:
        raise ValueError("Need unique, non-empty series")
    history_days_index = list(range(origin - history_days + 1, origin + 1))
    flags = closed.reindex(history_days_index)
    if flags.isna().any():
        raise ValueError("Missing closure flags in the historical window")
    history = wide.loc[:, day_columns(history_days_index[0], origin)].to_numpy(dtype=float)
    if not np.isfinite(history).all() or (history < 0).any():
        raise ValueError("Historical sales must be finite and non-negative")
    history = history[:, ~flags.to_numpy(dtype=bool)]
    if not history.shape[1]:
        raise ValueError("No open historical days")
    values = np.quantile(history, QUANTILES, axis=1, method="linear")
    days = np.arange(origin + 1, origin + horizon + 1)
    frame = pd.DataFrame({
        "id": np.repeat(wide.index.to_numpy(), horizon),
        "origin_day": origin,
        "day": np.tile(days, len(wide)),
        "horizon": np.tile(np.arange(1, horizon + 1), len(wide)),
    })
    frame["date"] = frame["day"].map(dates)
    for alpha, row in zip(QUANTILES, values, strict=True):
        name = quantile_name(alpha)
        frame[name] = np.repeat(row, horizon)
        frame[f"{name}_raw"] = frame[name]
    return frame


def check_summary(recomputed, saved):
    """Require every archived metric/variant and its defined-series count to match."""
    keys = ["variant", "metric"]
    if saved.duplicated(keys).any() or recomputed.duplicated(keys).any():
        raise ValueError("Summary metric keys must be unique")
    left = recomputed.set_index(keys).sort_index()
    right = saved.set_index(keys).sort_index()
    if not left.index.equals(right.index):
        raise ValueError("Recomputed LightGBM summary has different metric keys")
    for column in ("mean", "median", "n_series_defined"):
        if not np.allclose(left[column], right[column], rtol=1e-10, atol=1e-12,
                           equal_nan=True):
            raise ValueError(f"Recomputed LightGBM summary differs: {column}")


def score_split(wide, dates, split, split_name, saved_forecasts, saved_summary, window_info):
    closed = closed_days(dates, split)
    if split_name not in ("valid", "test"):
        raise ValueError("Comparison split must be valid or test")
    expected = make_windows(*split.ranges[split_name], split.horizon)
    if set(saved_forecasts["window"]) != set(range(1, len(expected) + 1)):
        raise ValueError("Saved forecast windows do not match the split")
    if window_info["window"].duplicated().any() or set(window_info["window"]) != set(
        range(1, len(expected) + 1)
    ):
        raise ValueError("Saved training schedule does not match the split")
    info = window_info.set_index("window")
    parts = {method: [] for method in (BASELINE, MODEL)}
    forecasts, horizons, history_audit = [], [], []
    for number, (first, last) in enumerate(expected, start=1):
        origin = first - 1
        row = info.loc[number]
        if (row.origin_day != origin or row.first_day != first or row.last_day != last
                or row.last_training_target > origin
                or row.closed_days_excluded != int(closed.loc[first:last].sum())):
            raise ValueError("Saved training cutoff/calendar does not match the comparison")
        baseline = empirical_forecast(wide, dates, closed, origin, split.horizon)
        forecasts.append(baseline.assign(window=number))
        history_audit.append({
            "window": number, "origin_day": origin, "history_first_day": origin - 55,
            "history_last_day": origin,
            "history_open_days": int((~closed.loc[origin - 55:origin]).sum()),
            "forecast_first_day": first, "forecast_last_day": last,
            "excluded_evaluation_days": int(closed.loc[first:last].sum()),
        })
        source = saved_forecasts.loc[saved_forecasts["window"].eq(number)]
        for method, frame in ((BASELINE, baseline), (MODEL, source)):
            scores, steps, _ = score_quantile_window(
                wide, frame, origin, split.horizon, dates, closed
            )
            parts[method].append(scores.assign(window=number, origin_day=origin))
            horizons.append(steps.query("variant == 'clipped'").assign(
                method=method, window=number, origin_day=origin
            ))
    series_parts, summary_parts, window_parts = [], [], []
    for method, frames in parts.items():
        windows = pd.concat(frames, ignore_index=True)
        metrics = [c for c in windows if c not in (
            "id", "variant", "n_evaluated", "n_ordered_interval", "window", "origin_day"
        )]
        series = aggregate_quantile_windows(windows, wide.index, len(expected), metrics)
        summary = summarize_quantile_scores(series, metrics)
        if method == MODEL:
            check_summary(summary, saved_summary)
        series = series.query("variant == 'clipped'").copy()
        series["pinball_mean_four"] = series[PINBALL].mean(axis=1)
        summary = summarize_quantile_scores(series, [*metrics, "pinball_mean_four"])
        series_parts.append(series.assign(method=method))
        summary_parts.append(summary.query("variant == 'clipped'").assign(method=method))
        window_parts.append(windows.query("variant == 'clipped'").assign(method=method))
    return {
        "per_series": pd.concat(series_parts, ignore_index=True),
        "summary": pd.concat(summary_parts, ignore_index=True),
        "per_window": pd.concat(window_parts, ignore_index=True),
        "per_horizon": pd.concat(horizons, ignore_index=True),
        "baseline_forecasts": pd.concat(forecasts, ignore_index=True),
        "history_audit": pd.DataFrame(history_audit),
    }


def comparison_table(summary):
    table = summary.pivot(index=["split", "metric"], columns="method", values="mean")
    table["lightgbm_minus_baseline"] = table[MODEL] - table[BASELINE]
    # A zero baseline has no defined relative improvement; keep it null.
    table["lightgbm_relative_change_pct"] = 100 * table["lightgbm_minus_baseline"].div(
        table[BASELINE].where(table[BASELINE].ne(0))
    )
    return table.reset_index().rename_axis(columns=None)


def write_report(output, summary, series, groups, elapsed):
    lines = ["# Đối chiếu dự báo doanh số từng ngày: LightGBM và phân vị lịch sử",
             "", "**Đối chiếu bổ sung hồi cứu.** Không chọn lại mô hình/tham số bằng test.",
             "Không đánh giá đặt hàng hoặc chi phí tồn kho.", "",
             "Baseline tính q05/q50/q90/q95 bằng nội suy linear từ 56 ngày lịch trước và",
             "bao gồm mốc dự báo; giữ ngày bán 0, loại ngày đóng cửa. Giữ dự báo cố định",
             "trong 28 ngày; cập nhật tại mốc tiếp theo. Không phân biệt thứ trong tuần.",
             "LightGBM dùng nguyên dự báo tuần 4, clipped, không sắp xếp lại phân vị.", "",
             "Điểm tính từng SKU/cửa sổ, trung bình đều các cửa sổ trong SKU rồi trung bình",
             "đều qua SKU. Không cộng pinball khác mức để gọi một phân vị tốt hơn mức khác.",
             "Trung bình bốn pinball dùng cùng bốn mức cho cả hai phương pháp.", ""]
    names = {**dict(zip(PINBALL, ("Pinball q05", "Pinball q50", "Pinball q90", "Pinball q95"),
                       strict=True)), "pinball_mean_four": "Pinball trung bình bốn mức",
             "interval90_coverage": "Độ phủ khoảng danh nghĩa 90% (%)",
             "interval90_mean_width_ordered": "Độ rộng trung bình (đơn vị hàng)",
             "crossing_rate": "Đảo thứ tự phân vị (%)"}
    for split_name in ("valid", "test"):
        lines += [f"## {'Validation' if split_name == 'valid' else 'Test đã xem'}", "",
                  "| Chỉ số | Lịch sử 56 ngày | LightGBM đã lưu |",
                  "|---|---:|---:|"]
        pivot = summary.loc[summary.split.eq(split_name)].pivot(
            index="metric", columns="method", values="mean"
        )
        for metric in REPORT_METRICS:
            scale = 100 if metric in ("interval90_coverage", "crossing_rate") else 1
            a, b = pivot.loc[metric, [BASELINE, MODEL]] * scale
            lines.append(f"| {names[metric]} | {a:.6f} | {b:.6f} |")
        a, b = pivot.loc["pinball_mean_four", [BASELINE, MODEL]]
        if a > 0:
            change = 100 * (b / a - 1)
            lines += ["", (f"Pinball trung bình LightGBM so baseline: **{change:+.4f}%** "
                           "(âm là lỗi thấp hơn).")]
        lines += ["", "| Phương pháp | Quan sát được chấm | SKU coverage dưới 90% |",
                  "|---|---:|---:|"]
        for method in (BASELINE, MODEL):
            rows = series.loc[series.split.eq(split_name) & series.method.eq(method)]
            lines.append(f"| {method} | {rows.n_evaluated.sum()} | "
                         f"{rows.interval90_coverage.lt(.9).sum()}/{len(rows)} |")
        lines += ["", "### Theo mức bán chỉ tính từ train", "",
                  "| Nhóm | Phương pháp | Số SKU | Pinball 4 mức | Độ phủ (%) | Độ rộng |",
                  "|---|---|---:|---:|---:|---:|"]
        for row in groups.loc[groups.split.eq(split_name)].itertuples():
            lines.append(f"| {row.volume_group} | {row.method} | {row.n_series} | "
                         f"{row.pinball_mean_four:.6f} | {100 * row.coverage_mean:.4f} | "
                         f"{row.width_mean:.6f} |")
        lines.append("")
    lines += ["## Cách đọc và giới hạn", "",
              "- Pinball thấp hơn là tốt hơn ở cùng mức phân vị/cùng dữ liệu. Độ phủ càng",
              "  cao hoặc độ rộng càng thấp riêng lẻ chưa chứng minh khoảng tốt hơn.",
              "- Sales rời rạc, nhiều số 0; q05 bằng 0 có thể làm độ phủ vượt danh nghĩa.",
              "- Chênh pinball đơn vị hàng giữa nhóm có quy mô bán khác nhau chưa thể dùng",
              "  xếp hạng nhóm nào dễ dự báo. So hai phương pháp trong cùng nhóm.",
              "- Một baseline phân vị thực nghiệm chưa đại diện mọi phương pháp thống kê.",
              "  Chưa kiểm định ý nghĩa thống kê hoặc chứng minh khả năng ngoài mẫu mới.",
              "- Tập con ban đầu dùng thông tin toàn kỳ; sales đại diện nhu cầu, ngày",
              "  đóng cửa là giả định. Test đã xem không trở lại thành holdout mới.",
              "- Điểm LightGBM tính lại khớp summary gốc, mọi checksum nguồn giữ nguyên.",
              "- `comparison.csv`: chênh = LightGBM − baseline; tỷ lệ khi baseline bằng 0",
              "  giữ null. `history_audit.csv`: cutoff và số ngày lịch sử từng cửa sổ.",
              "", f"Thời gian tính/ghi CSV: {elapsed:.2f} giây (không gồm khởi động Python).",
              "Kết quả cục bộ; chờ sinh viên chạy/xem và xác nhận trước commit.", ""]
    (output / "report.md").write_text("\n".join(lines), encoding="utf-8")


def run_comparison(config_path=DEFAULT_CONFIG, root=REPO_ROOT):
    started = time.perf_counter()
    root, config_path = Path(root).resolve(), Path(config_path).resolve()
    settings = tomllib.loads(config_path.read_text(encoding="utf-8"))
    if settings["baseline"] != {"history_days": 56, "quantile_method": "linear"}:
        raise ValueError("This fixed experiment requires 56 calendar days and linear quantiles")
    source_ids = {"valid": settings["sources"]["validation_run_id"],
                  "test": settings["sources"]["test_run_id"]}
    if any(len(value) != 32 or any(c not in "0123456789abcdef" for c in value)
           for value in source_ids.values()):
        raise ValueError("Source run IDs must be 32-character lowercase UUID hex strings")
    inputs = {"comparison_config": config_path,
              "split_config": root / "configs/split.toml",
              "subset_ids": root / "configs/subset_ids.csv",
              "wide_sales": root / "data/processed/sales_subset_wide.parquet",
              "long_calendar": root / "data/processed/subset_long.parquet"}
    for name, source_id in source_ids.items():
        base = root / "reports/quantiles" / source_id
        for artifact in ("forecasts", "summary", "window_info"):
            inputs[f"{name}_{artifact}"] = base / f"{artifact}_{name}.csv"
    for relative in ("src/evaluation/compare_quantile_baseline.py",
                     "src/evaluation/score_quantiles.py", "src/evaluation/backtest_quantiles.py",
                     "src/evaluation/quantile_metrics.py", "src/evaluation/metrics.py",
                     "src/evaluation/plot_quantiles.py", "src/data/split.py",
                     "docs/daily_quantile_baseline.md"):
        inputs[relative] = REPO_ROOT / relative
    source_hashes = {key: sha256(path) for key, path in inputs.items()}
    run_id = uuid4().hex
    output = root / "reports/quantiles/baseline_comparison" / run_id
    output.mkdir(parents=True, exist_ok=False)
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root,
                            capture_output=True, text=True, check=False).stdout.strip()
    metadata = {"run_id": run_id, "status": "RUNNING", "git_commit": commit,
                "created_at_utc": datetime.now(UTC).isoformat(),
                "sources": {key: str(path) for key, path in inputs.items()},
                "source_sha256": source_hashes, "model_trained": False,
                "mlflow_run_created": False, "retrospective_comparison": True,
                "selection_uses_test_results": False,
                "python": platform.python_version(), "numpy": np.__version__,
                "pandas": pd.__version__}
    write_json(output / "run_info.json", metadata)
    try:
        split = load_config(inputs["split_config"])
        wide = pd.read_parquet(inputs["wide_sales"]).set_index("id").sort_index()
        ids = pd.read_csv(inputs["subset_ids"])["id"]
        if (wide.index.has_duplicates or ids.isna().any() or ids.duplicated().any()
                or set(ids) != set(wide.index)):
            raise ValueError("Actual series must match unique configured subset IDs")
        dates = load_day_dates(inputs["long_calendar"])
        if dates.index.has_duplicates or dates.reindex(
            range(split.first_day, split.last_day + 1)
        ).isna().any():
            raise ValueError("Need a unique calendar for every split day")
        stats = training_volume_stats(wide, split, dates).sort_values(
            ["train_mean", "id"]
        ).reset_index(drop=True)
        stats["volume_group"] = pd.qcut(np.arange(len(stats)), 3,
                                        labels=["low", "middle", "high"])
        combined = {}
        for split_name in ("valid", "test"):
            saved = pd.read_csv(inputs[f"{split_name}_forecasts"])
            result = score_split(wide, dates, split, split_name, saved,
                                 pd.read_csv(inputs[f"{split_name}_summary"]),
                                 pd.read_csv(inputs[f"{split_name}_window_info"]))
            for name, frame in result.items():
                if name == "baseline_forecasts":
                    frame.to_csv(output / f"baseline_forecasts_{split_name}.csv", index=False)
                else:
                    combined.setdefault(name, []).append(frame.assign(split=split_name))
            print(f"{split_name}: LightGBM scores match archived summary; "
                  f"{len(saved)} forecasts per method", flush=True)
        tables = {name: pd.concat(frames, ignore_index=True) for name, frames in combined.items()}
        tables["per_series"] = tables["per_series"].merge(stats, on="id", validate="many_to_one")
        groups = tables["per_series"].groupby(
            ["split", "volume_group", "method"], observed=True, sort=True
        ).agg(n_series=("id", "size"), pinball_mean_four=("pinball_mean_four", "mean"),
              coverage_mean=("interval90_coverage", "mean"),
              width_mean=("interval90_mean_width_ordered", "mean"),
              crossing_mean=("crossing_rate", "mean")).reset_index()
        tables["per_volume_group"] = groups
        tables["training_volume_groups"] = stats
        tables["comparison"] = comparison_table(tables["summary"])
        for name, frame in tables.items():
            frame.to_csv(output / f"{name}.csv", index=False)
        write_json(output / "protocol.json", {
            "settings": settings, "split": asdict(split), "quantiles": list(QUANTILES),
            "history_window": "56 calendar days ending at origin; exclude closed days; keep zeros",
            "forecast_update": "once per 28-day block; same quantiles at every horizon",
            "aggregation": "mean windows within SKU then equal-weight mean/median across SKUs",
            "primary_variant": "clipped; no rearrangement",
            "mean_pinball_weights": "equal weight over q05,q50,q90,q95",
            "volume_groups": "train-only mean since first sale; sort by mean/id; three equal groups",
            "test_status": "previously viewed; additional retrospective comparison",
            "parameter_search": False,
        })
        elapsed = time.perf_counter() - started
        write_report(output, tables["summary"], tables["per_series"], groups, elapsed)
        unchanged = all(sha256(path) == source_hashes[key] for key, path in inputs.items())
        if not unchanged:
            raise ValueError("An input artifact changed during the comparison")
        metadata.update(status="FINISHED", input_hashes_unchanged=True,
                        archived_scores_reproduced=True, elapsed_seconds=elapsed,
                        n_series=len(wide),
                        n_windows_per_split={name: len(make_windows(*split.ranges[name], split.horizon))
                                             for name in ("valid", "test")},
                        artifact_sha256={p.name: sha256(p) for p in sorted(output.iterdir())
                                         if p.name != "run_info.json"})
        write_json(output / "run_info.json", metadata)
    except Exception as error:
        metadata.update(status="FAILED", error=f"{type(error).__name__}: {error}")
        write_json(output / "run_info.json", metadata)
        raise
    print(tables["comparison"].query("metric in @REPORT_METRICS").to_string(index=False))
    print(f"Status: FINISHED; inputs unchanged; no training; elapsed: {elapsed:.2f}s")
    print("Report:", output / "report.md")
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    args = parser.parse_args()
    run_comparison(args.config)


if __name__ == "__main__":
    main()
