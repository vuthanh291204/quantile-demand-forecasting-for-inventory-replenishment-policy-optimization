"""Train a separate equal-history daily quantile model on validation only.

python -m src.evaluation.run_common_window_quantiles
Historical forecasts/models and the original split/features stay unchanged.
"""
from __future__ import annotations

import argparse
import json
import platform
import subprocess
import time
import tomllib
from dataclasses import asdict
from pathlib import Path

import lightgbm
import matplotlib
import mlflow
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from src.data.common_window_features import (
    active_before_start,
    common_forecast_table,
    common_training_table,
)
from src.data.direct_features import direct_feature_columns
from src.data.features import SOURCE_COLUMNS, FeatureConfig
from src.data.split import (
    REPO_ROOT,
    closed_days,
    day_columns,
    load_config,
    load_day_dates,
    make_windows,
)
from src.evaluation.backtest_quantiles import aggregate_quantile_windows
from src.evaluation.compare_quantile_baseline import (
    BASELINE,
    MODEL,
    PINBALL,
    REPORT_METRICS,
    score_split,
    sha256,
    write_json,
)
from src.evaluation.plot_quantiles import training_volume_stats
from src.evaluation.score_quantiles import (
    score_quantile_window,
    summarize_quantile_scores,
)
from src.forecast.quantile_model import QuantileConfig, fit_quantiles, predict_quantiles
from src.tracking import TrackingConfig, configure_tracking

DEFAULT_CONFIG = REPO_ROOT / "configs/common_window_quantiles.toml"
NEW_MODEL = "lightgbm_common_window"
METHODS = (BASELINE, MODEL, NEW_MODEL)
LABELS = {BASELINE: "Phân vị lịch sử 56 ngày", MODEL: "LightGBM gốc",
          NEW_MODEL: "LightGBM lịch sử chung"}


def pair_comparisons(summary):
    pivot = summary.pivot(index="metric", columns="method", values="mean")
    parts = []
    for reference in (MODEL, BASELINE):
        frame = pivot[[reference, NEW_MODEL]].rename(
            columns={reference: "reference_value", NEW_MODEL: "common_value"}
        )
        frame["difference"] = frame["common_value"] - frame["reference_value"]
        frame["relative_change_pct"] = 100 * frame["difference"].div(
            frame["reference_value"].where(frame["reference_value"].ne(0))
        )
        parts.append(frame.reset_index().assign(reference=reference))
    return pd.concat(parts, ignore_index=True)


def comparison_figure(summary, windows, output):
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.6), layout="constrained")
    colors = ("#8594a7", "#2666a4", "#de892e")
    names = ["q05", "q50", "q90", "q95"]
    for offset, (method, color) in enumerate(zip(METHODS, colors, strict=True)):
        rows = summary.loc[summary.method.eq(method)].set_index("metric")
        axes[0].bar(np.arange(4) + (offset - 1) * .24,
                    rows.loc[PINBALL, "mean"], width=.24, color=color, label=LABELS[method])
        per_window = windows.loc[windows.method.eq(method)].copy()
        per_window["pinball_mean_four"] = per_window[PINBALL].mean(axis=1)
        trend = per_window.groupby("window")["pinball_mean_four"].mean()
        axes[1].plot(trend.index, trend, marker="o", color=color, label=LABELS[method])
    axes[0].set(xticks=np.arange(4), xticklabels=names,
                title="Pinball từng mức · validation", ylabel="Pinball loss (thấp hơn tốt hơn)")
    axes[1].set(title="Pinball trung bình bốn mức theo cửa sổ",
                xlabel="Cửa sổ validation", ylabel="Pinball loss", xticks=range(1, 7))
    for axis in axes:
        axis.grid(axis="y", alpha=.2)
        axis.set_axisbelow(True)
        axis.legend(fontsize=8)
    fig.savefig(output, dpi=160)
    plt.close(fig)


def write_report(output, summary, series, groups, audit, first_sale, first_day, split, elapsed):
    pivot = summary.pivot(index="metric", columns="method", values="mean")
    labels = {**dict(zip(PINBALL, ("Pinball q05", "Pinball q50", "Pinball q90", "Pinball q95"),
                       strict=True)), "pinball_mean_four": "Pinball trung bình bốn mức",
              "interval90_coverage": "Coverage danh nghĩa 90% (%)",
              "interval90_mean_width_ordered": "Độ rộng (đơn vị hàng)",
              "crossing_rate": "Crossing (%)"}
    lines = ["# Dự báo phân vị ngày: so sánh lịch sử chung và bản gốc", "",
             "**Chỉ validation; không nạp/chấm nhãn test.** Một cấu hình đã khai báo, không tuning.",
             "", (f"Cửa sổ chung: d_{first_day}–d_{split.last_day}; train ban đầu "
                  f"d_{first_day}–d_{split.train_end} ({split.train_end - first_day + 1} ngày lịch)."),
             (f"Ngày bán dương đầu tiên muộn nhất: d_{int(first_sale.first_sale_day.max())}; "
              f"tất cả {len(first_sale)} SKU đã bán trước ngày đầu cửa sổ."),
             "Giữ ngày bán 0 sau khi đã bắt đầu bán, warm-up trong cửa sổ chung và nhãn ngày gốc.",
             "Mô hình, 23 đặc trưng, stride, mốc dự báo và hậu xử lý giữ theo cấu hình gốc.",
             "", "## Kết quả trên cùng SKU/ngày validation", "",
             "| Chỉ số | Phân vị 56 ngày | LightGBM gốc | LightGBM lịch sử chung |",
             "|---|---:|---:|---:|"]
    for metric in REPORT_METRICS:
        scale = 100 if metric in ("interval90_coverage", "crossing_rate") else 1
        values = pivot.loc[metric, list(METHODS)] * scale
        lines.append(f"| {labels[metric]} | " + " | ".join(f"{v:.6f}" for v in values) + " |")
    lines += ["", "Trung bình bốn pinball dùng trọng số đều q05/q50/q90/q95. Chỉ số được",
              "tính từng SKU/cửa sổ, trung bình đều cửa sổ trong SKU rồi trung bình đều qua SKU.", ""]
    for reference in (MODEL, BASELINE):
        new, old = pivot.loc["pinball_mean_four", [NEW_MODEL, reference]]
        if old > 0:
            lines.append(f"- Pinball trung bình bản lịch sử chung so {LABELS[reference]}: "
                         f"**{100 * (new / old - 1):+.4f}%** (âm là lỗi thấp hơn).")
    lines += ["", "| Phương pháp | Số SKU | Quan sát chấm | SKU coverage dưới 90% |",
              "|---|---:|---:|---:|"]
    for method in METHODS:
        rows = series.loc[series.method.eq(method)]
        lines.append(f"| {LABELS[method]} | {len(rows)} | {rows.n_evaluated.sum()} | "
                     f"{rows.interval90_coverage.lt(.9).sum()} |")
    lines += ["", "![So sánh pinball và diễn biến validation](comparison.png)", "",
              "## Số mẫu huấn luyện của cửa sổ chung", "",
              "| Cửa sổ | Cutoff | Origin nhỏ nhất | Số origin/SKU | Nhãn/SKU | Tổng dòng |",
              "|---|---:|---:|---:|---:|---:|"]
    for row in audit.itertuples():
        lines.append(f"| {row.window} | {row.origin_day} | {row.min_train_origin} | "
                     f"{row.train_origins_per_sku} | {row.train_rows_per_sku} | {row.train_rows} |")
    lines += ["", "Các khối nhãn được căn lùi từ cutoff như bản gốc. Một số ngày đầu cửa sổ",
              "chỉ dùng warm-up hoặc không được dùng do căn khối stride 28; xem",
              "`training_audit.csv` để biết ngày đặc trưng/nhãn thực sự được dùng.", "",
              "## Theo nhóm mức bán từ train gốc", "",
              "| Nhóm | Phương pháp | Số SKU | Pinball 4 mức | Coverage (%) | Độ rộng |",
              "|---|---|---:|---:|---:|---:|"]
    for row in groups.itertuples():
        lines.append(f"| {row.volume_group} | {LABELS[row.method]} | {row.n_series} | "
                     f"{row.pinball_mean_four:.6f} | {100 * row.coverage_mean:.4f} | "
                     f"{row.width_mean:.6f} |")
    lines += ["", "## Phạm vi kết luận", "",
              "- Đây là thay đổi cửa sổ lịch sử và số mẫu/SKU, không phải tối ưu tham số mô hình.",
              "- Ít lịch sử hơn có thể bỏ thông tin hữu ích hoặc giảm chênh số mẫu giữa SKU.",
              "  Kết quả chưa tách riêng hai ảnh hưởng đó.",
              "- Coverage cao hơn/hẹp hơn riêng lẻ không chứng minh khoảng tốt hơn; sales rời",
              "  rạc và nhiều số 0 ảnh hưởng diễn giải các đầu mút phân vị.",
              "- Nhóm chỉ để mô tả, không dùng xếp hạng SKU hoặc lựa chọn bằng test.",
              "- Validation đã dùng phát triển; chưa kiểm định ý nghĩa thống kê hoặc có holdout mới.",
              "- Giữ hạn chế tập con ban đầu có nhìn toàn kỳ; sales đại diện nhu cầu thực.",
              "- Điểm LightGBM gốc tính lại khớp summary lưu; nguồn giữ nguyên checksum.",
              "- Không thay demo, pipeline đặt hàng, nguồn dữ liệu hoặc mô hình cũ.", "",
              f"Thời gian thí nghiệm: {elapsed:.2f} giây, chưa gồm khởi động Python.",
              "Kết quả cục bộ; xem `run_info.json`, `model_manifest.csv` và `protocol.json` để truy vết.", ""]
    (output / "report.md").write_text("\n".join(lines), encoding="utf-8")


def run_experiment(config_path=DEFAULT_CONFIG, root=REPO_ROOT):
    started = time.perf_counter()
    root, config_path = Path(root).resolve(), Path(config_path).resolve()
    settings = tomllib.loads(config_path.read_text(encoding="utf-8"))
    split = load_config(root / "configs/split.toml")
    length, anchor = settings["window"]["calendar_days"], settings["window"]["anchor_last_day"]
    if type(length) is not int or length < 1 or anchor != split.last_day:
        raise ValueError("Need a positive common window anchored to the fixed last calendar day")
    first_day = anchor - length + 1
    if not split.first_day < first_day < split.train_end:
        raise ValueError("The common window needs prelaunch audit data and a non-empty train period")
    source_id = settings["sources"]["validation_run_id"]
    if len(source_id) != 32 or any(c not in "0123456789abcdef" for c in source_id):
        raise ValueError("Invalid validation source run ID")
    base = root / "reports/quantiles" / source_id
    inputs = {"experiment_config": config_path, "split_config": root / "configs/split.toml",
              "subset_ids": root / "configs/subset_ids.csv",
              "long_data": root / "data/processed/subset_long.parquet",
              "wide_data": root / "data/processed/sales_subset_wide.parquet",
              "source_effective_config": root / settings["sources"]["effective_config"]}
    for name in ("forecasts", "summary", "window_info"):
        inputs[f"source_{name}"] = base / f"{name}_valid.csv"
    for name in ("src/data/common_window_features.py", "src/evaluation/run_common_window_quantiles.py",
                 "src/data/features.py", "src/data/direct_features.py", "src/data/split.py",
                 "src/forecast/quantile_model.py", "src/evaluation/score_quantiles.py",
                 "src/evaluation/backtest_quantiles.py", "src/evaluation/quantile_metrics.py",
                 "src/evaluation/metrics.py", "src/evaluation/compare_quantile_baseline.py",
                 "src/evaluation/plot_quantiles.py", "docs/common_window_quantile_validation.md"):
        inputs[name] = REPO_ROOT / name
    source_hashes = {name: sha256(path) for name, path in inputs.items()}
    archived = json.loads(inputs["source_effective_config"].read_text(encoding="utf-8"))
    if archived["split"] != asdict(split):
        raise ValueError("Source split/calendar differs from the original split")
    qcfg = QuantileConfig(**{**archived["quantiles"],
                            "quantiles": tuple(archived["quantiles"]["quantiles"])})
    features = FeatureConfig(**archived["features"])
    if qcfg.quantiles != (.05, .5, .9, .95):
        raise ValueError("This comparison requires q05/q50/q90/q95")
    if (features.closed_month, features.closed_day) != (split.closed_month, split.closed_day):
        raise ValueError("Feature and evaluation closure policies must match")
    tracking = TrackingConfig(settings["tracking"]["experiment_name"], root / "mlruns")
    _, experiment_id = configure_tracking(tracking)
    with mlflow.start_run(experiment_id=experiment_id, run_name="common-history-validation",
                          tags={"stage": "common_window_quantile_validation",
                                "source_validation_run_id": source_id,
                                "test_evaluated": "false", "model_trained": "true"}) as run:
        run_id = run.info.run_id
        output = root / "reports/quantiles/common_window_validation" / run_id
        output.mkdir(parents=True, exist_ok=False)
        checkpoint_root = root / "mlruns/common_window_models" / run_id
        commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root,
                                capture_output=True, text=True, check=False).stdout.strip()
        metadata = {"run_id": run_id, "status": "RUNNING", "git_commit": commit,
                    "source_validation_run_id": source_id,
                    "source_paths": {name: str(path) for name, path in inputs.items()},
                    "source_sha256": source_hashes, "model_trained": True,
                    "test_labels_loaded": False, "test_evaluated": False,
                    "parameter_search": False, "python": platform.python_version(),
                    "lightgbm": lightgbm.__version__, "numpy": np.__version__,
                    "pandas": pd.__version__, "mlflow_artifact_uri": run.info.artifact_uri}
        write_json(output / "run_info.json", metadata)
        try:
            protocol = {"settings": settings, "source_config": archived,
                        "common_first_day": first_day,
                        "common_last_calendar_day": anchor,
                        "training_window": "expanding from common first day",
                        "warmup": "all lag/rolling history inside common window; retain leading zeros",
                        "comparison_methods": list(METHODS),
                        "evaluation_split": "valid only; fixed source validation windows",
                        "aggregation": "mean windows within SKU then equal-weight SKU",
                        "model_features": direct_feature_columns(features),
                        "baseline": "56 calendar days, linear empirical quantiles; unchanged rule",
                        "groups": "train-only groups from original full history; descriptive only",
                        "postprocessing": "clip negatives; no quantile rearrangement",
                        "test_labels_loaded": False}
            write_json(output / "protocol.json", protocol)
            for name, path in inputs.items():
                if path.suffix in (".py", ".md", ".toml"):
                    destination = output / "snapshot" / path.relative_to(
                        REPO_ROOT if name.startswith(("src/", "docs/")) else root
                    )
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    destination.write_bytes(path.read_bytes())
            write_json(output / "source_effective_config.json", archived)
            # Calendar can be read for all dates, but no test sales/prices are requested.
            dates = load_day_dates(inputs["long_data"])
            long = pd.read_parquet(inputs["long_data"], columns=list(SOURCE_COLUMNS),
                                   filters=[("date", "<=", dates.loc[split.valid_end])])
            if long["d"].str.slice(2).astype(int).max() > split.valid_end:
                raise ValueError("Validation reader loaded post-validation observations")
            wide = pd.read_parquet(inputs["wide_data"], columns=[
                "id", *day_columns(split.first_day, split.valid_end)
            ]).set_index("id").sort_index()
            ids = pd.read_csv(inputs["subset_ids"])["id"]
            if (ids.isna().any() or ids.duplicated().any() or wide.index.has_duplicates
                    or set(ids) != set(wide.index) or set(ids) != set(long["id"])):
                raise ValueError("Sources must match the same unique subset IDs")
            first_sale = active_before_start(long, first_day)
            first_sale.to_csv(output / "cohort_audit.csv", index=False)
            original = score_split(
                wide, dates, split, "valid", pd.read_csv(inputs["source_forecasts"]),
                pd.read_csv(inputs["source_summary"]), pd.read_csv(inputs["source_window_info"])
            )
            source_info = pd.read_csv(inputs["source_window_info"]).set_index("window")
            metrics = original["summary"]["metric"].drop_duplicates().tolist()
            window_parts, horizon_parts, forecasts, audits, model_records = [], [], [], [], []
            closed = closed_days(dates, split)
            for number, (first, last) in enumerate(make_windows(*split.ranges["valid"], split.horizon), 1):
                origin = first - 1
                train = common_training_table(long, origin, first_day, split.horizon,
                                              qcfg.origin_stride, features)
                future = common_forecast_table(long, origin, first_day, split.horizon, features)
                counts = train.groupby("id").size()
                audit = {"window": number, "origin_day": origin,
                         "common_first_day": first_day,
                         "nominal_history_days": origin - first_day + 1,
                         "min_train_origin": int(train.origin_day.min()),
                         "earliest_used_feature_day": int(train.origin_day.min() - features.history_days),
                         "train_origins_per_sku": int(train.origin_day.nunique()),
                         "train_rows_per_sku": int(counts.iloc[0]), "train_rows": len(train),
                         "first_label_day": int(train.day.min()), "last_label_day": int(train.day.max()),
                         "source_train_rows": int(source_info.loc[number, "train_rows"])}
                print(f"Validation {number}/6: cutoff d_{origin}; common train {len(train)} rows; "
                      f"{counts.iloc[0]} labels/SKU; source {audit['source_train_rows']} rows", flush=True)

                def persist(name, model, window=number):
                    path = checkpoint_root / f"window_{window:02d}" / f"{name}.txt"
                    path.parent.mkdir(parents=True, exist_ok=True)
                    model.booster_.save_model(str(path))
                    model_records.append({"window": window, "quantile": name,
                                          "path": str(path.relative_to(root)),
                                          "sha256": sha256(path), "bytes": path.stat().st_size})
                    mlflow.log_artifact(str(path), artifact_path=f"models/window_{window:02d}")

                fitted, levels = fit_quantiles(train, qcfg, features, on_fitted=persist)
                mlflow.log_dict(levels, f"models/window_{number:02d}/category_levels.json")
                predicted = predict_quantiles(fitted, future, features, levels).assign(window=number)
                forecasts.append(predicted)
                scores, steps, _ = score_quantile_window(wide, predicted, origin,
                                                         split.horizon, dates, closed)
                window_parts.append(scores.assign(window=number, origin_day=origin))
                horizon_parts.append(steps.query("variant == 'clipped'").assign(
                    window=number, origin_day=origin, method=NEW_MODEL))
                audits.append(audit)
                pd.DataFrame(audits).to_csv(output / "training_audit.csv", index=False)
                mlflow.log_metric("train_rows", len(train), step=number)
            all_windows = pd.concat(window_parts, ignore_index=True)
            new_series = aggregate_quantile_windows(all_windows, wide.index, len(audits),
                                                    [m for m in metrics if m != "pinball_mean_four"])
            new_series["pinball_mean_four"] = new_series[PINBALL].mean(axis=1)
            raw_summary = summarize_quantile_scores(new_series, metrics)
            new_series = new_series.query("variant == 'clipped'").assign(method=NEW_MODEL)
            summary = pd.concat([original["summary"], raw_summary.query(
                "variant == 'clipped'").assign(method=NEW_MODEL)], ignore_index=True)
            series = pd.concat([original["per_series"], new_series], ignore_index=True)
            stats = training_volume_stats(wide, split, dates).sort_values(
                ["train_mean", "id"]).reset_index(drop=True)
            stats["volume_group"] = pd.qcut(np.arange(len(stats)), 3, labels=["low", "middle", "high"])
            series = series.merge(stats, on="id", validate="many_to_one")
            groups = series.groupby(["volume_group", "method"], observed=True).agg(
                n_series=("id", "size"), pinball_mean_four=("pinball_mean_four", "mean"),
                coverage_mean=("interval90_coverage", "mean"),
                width_mean=("interval90_mean_width_ordered", "mean"),
                crossing_mean=("crossing_rate", "mean")).reset_index()
            windows = pd.concat([original["per_window"], all_windows.query(
                "variant == 'clipped'").assign(method=NEW_MODEL)], ignore_index=True)
            tables = {"summary.csv": summary, "per_series.csv": series,
                      "per_window.csv": windows, "per_volume_group.csv": groups,
                      "per_horizon.csv": pd.concat([original["per_horizon"], *horizon_parts]),
                      "forecasts_valid.csv": pd.concat(forecasts, ignore_index=True),
                      "baseline_forecasts_valid.csv": original["baseline_forecasts"],
                      "new_model_raw_and_clipped_summary.csv": raw_summary,
                      "comparison.csv": pair_comparisons(summary),
                      "model_manifest.csv": pd.DataFrame(model_records),
                      "baseline_history_audit.csv": original["history_audit"]}
            for name, frame in tables.items():
                frame.to_csv(output / name, index=False)
            comparison_figure(summary, windows, output / "comparison.png")
            elapsed = time.perf_counter() - started
            write_report(output, summary, series, groups, pd.DataFrame(audits), first_sale,
                         first_day, split, elapsed)
            if any(sha256(path) != source_hashes[name] for name, path in inputs.items()):
                raise ValueError("An original input artifact changed during this experiment")
            metadata.update(status="FINISHED", elapsed_seconds=elapsed,
                            n_series=len(wide), n_windows=len(audits), n_model_fits=len(model_records),
                            n_forecasts=sum(len(frame) for frame in forecasts),
                            evaluation_observations=int(new_series.n_evaluated.sum()),
                            common_first_day=first_day, original_summary_reproduced=True,
                            input_hashes_unchanged=True,
                            artifact_sha256={str(path.relative_to(output)): sha256(path)
                                             for path in sorted(output.rglob("*"))
                                             if path.is_file() and path.name != "run_info.json"})
            write_json(output / "run_info.json", metadata)
            mlflow.log_params({"common_first_day": first_day, "common_calendar_days": length,
                               "evaluation_split": "valid", "model_config_source": source_id,
                               **qcfg.model_params})
            for row in summary.itertuples():
                if np.isfinite(row.mean):
                    mlflow.log_metric(f"{row.method}_{row.metric}", float(row.mean))
            for name in ("run_info.json", "protocol.json", "summary.csv", "comparison.csv",
                         "training_audit.csv", "report.md", "comparison.png", "model_manifest.csv"):
                mlflow.log_artifact(str(output / name), artifact_path="results")
        except Exception as error:
            metadata.update(status="FAILED", error=f"{type(error).__name__}: {error}")
            write_json(output / "run_info.json", metadata)
            raise
    print(tables["comparison.csv"].query("metric in @REPORT_METRICS").to_string(index=False))
    print(f"Status: FINISHED; model fits: {len(model_records)}; test evaluated: False")
    print("Report:", output / "report.md")
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    args = parser.parse_args()
    run_experiment(args.config)


if __name__ == "__main__":
    main()
