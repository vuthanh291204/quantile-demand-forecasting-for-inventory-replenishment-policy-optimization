"""Paired validation diagnostics in original units for common-window E0, E1 and E2."""
import numpy as np
import pandas as pd

from src.data.split import closed_days, make_windows
from src.evaluation.backtest_quantiles import aggregate_quantile_windows
from src.evaluation.compare_quantile_baseline import PINBALL, REPORT_METRICS
from src.evaluation.score_quantiles import score_quantile_window

COVERAGE = "interval90_coverage"
WIDTH = "interval90_mean_width_ordered"
LOSS = "pinball_mean_four"
METRICS = [*REPORT_METRICS, "mae_q50"]


def volume_groups(wide, closed, first_day, train_end):
    """All SKUs already active at first_day, including those with leading zeros."""
    days = [f"d_{d}" for d in range(first_day, train_end + 1) if not closed.loc[d]]
    stats = wide[days].mean(axis=1).rename("train_mean").reset_index()
    stats = stats.sort_values(["train_mean", "id"])
    stats["volume_group"] = pd.qcut(np.arange(len(stats)), 3, labels=["low", "middle", "high"])
    return stats


def score_method(forecasts, wide, dates, closed, split):
    windows = make_windows(*split.ranges["valid"], split.horizon)
    if len(forecasts) != len(wide) * len(windows) * split.horizon:
        raise ValueError("Expected the full validation grid only")
    scores, steps = [], []
    for n, (first, _) in enumerate(windows, 1):
        pred = forecasts.loc[forecasts.window.eq(n)]
        rows, horizons, _ = score_quantile_window(wide, pred, first - 1, split.horizon, dates, closed)
        for table in (rows, horizons):
            table["window"] = n
            table[LOSS] = table[PINBALL].mean(axis=1)
            # At the median, pinball is exactly half the absolute error.
            table["mae_q50"] = 2 * table.pinball_q50
        scores.append(rows)
        steps.append(horizons)
    by_window = pd.concat(scores, ignore_index=True)
    by_series = aggregate_quantile_windows(by_window, wide.index, len(windows), METRICS)
    return by_series, by_window, pd.concat(steps, ignore_index=True)


def evaluate(output, reference, long, dates, split, first_day):
    closed = closed_days(dates, split)
    wide = long.pivot(index="id", columns="d", values="sales").sort_index()
    groups = volume_groups(wide, closed, first_day, split.train_end)
    saved = pd.read_csv(reference / "summary.csv")
    expected = saved.loc[saved.method.eq("lightgbm_common_window")].set_index("metric")["mean"]
    series, windows, horizons = [], [], []
    for method in ("E0", "E1", "E2"):
        forecasts = (pd.read_csv(reference / "forecasts_valid.csv", float_precision="round_trip")
                     if method == "E0" else pd.read_parquet(output / f"{method}.parquet"))
        by_sku, by_window, by_step = score_method(forecasts, wide, dates, closed, split)
        if method == "E0":
            actual = by_sku.loc[by_sku.variant.eq("clipped"), REPORT_METRICS].mean()
            np.testing.assert_allclose(actual, expected.loc[REPORT_METRICS], rtol=0, atol=1e-12)
        for parts, frame in ((series, by_sku), (windows, by_window), (horizons, by_step)):
            parts.append(frame.loc[frame.variant.eq("clipped")].assign(method=method))
    per_sku = pd.concat(series, ignore_index=True).merge(groups, on="id", validate="many_to_one")
    per_window = pd.concat(windows).groupby(["method", "window"])[METRICS].mean().reset_index()
    by_group = per_sku.groupby(["method", "volume_group"], observed=True)[METRICS].mean().reset_index()
    summary = per_sku.groupby("method")[METRICS].mean()
    summary["below_90_skus"] = per_sku[COVERAGE].lt(.90).groupby(per_sku.method).sum()
    summary["pinball_change_pct"] = (summary[LOSS] / summary.loc["E0", LOSS] - 1) * 100
    summary = summary.reset_index()
    for name, table in {"summary": summary, "by_group": by_group, "by_window": per_window,
                        "by_sku": per_sku, "by_horizon": pd.concat(horizons)}.items():
        table.to_csv(output / f"{name}.csv", index=False)
    write_report(output, summary, by_group, per_window)
    return summary


def write_report(output, summary, groups, windows):
    lines = [
        "# So sánh chuẩn hóa cho dự báo phân vị từng ngày",
        "",
        "297 chuỗi · 6 đợt validation · 49.896 dự báo mỗi phương pháp · không chấm test.",
        "Cửa sổ d_942–d_1941, train ban đầu đến d_1605. Cùng 500 cây và stride 28 ngày.",
        "",
        "- E0 dùng dự báo đã lưu của cửa sổ chung. Điểm tính lại khớp báo cáo nguồn.",
        ("- E1 chia sáu đặc trưng lượng bán và nhãn cho s = max(1, trung bình 28 ngày tại mốc). "
        "Thêm s vào đầu vào và nhân dự báo với s."),
        "- E2 giữ nguyên 23 đặc trưng, học log1p của nhãn rồi dùng expm1 để đổi ngược.",
        "",
        ("Điểm chấm trên đơn vị gốc sau khi chặn âm, không sắp xếp lại các phân vị. "
        "Lấy trung bình các đợt trong từng SKU, rồi trung bình đều giữa các SKU."),
        "",
        "| Phương pháp | Pinball 4 mức | So E0 | MAE q50 | Độ phủ | Độ rộng | Đảo thứ tự | SKU phủ <90% |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in summary.itertuples():
        lines.append(f"| {r.method} | {r.pinball_mean_four:.6f} | {r.pinball_change_pct:+.3f}% | "
                     f"{r.mae_q50:.6f} | {r.interval90_coverage:.3%} | "
                     f"{r.interval90_mean_width_ordered:.4f} | {r.crossing_rate:.3%} | "
                     f"{r.below_90_skus} |")
    lines += ["", "## Pinball theo phân vị", "",
              "| Phương pháp | q05 | q50 | q90 | q95 |", "|---|---:|---:|---:|---:|"]
    for method, row in summary.set_index("method").iterrows():
        lines.append(f"| {method} | " + " | ".join(f"{row[c]:.6f}" for c in PINBALL) + " |")
    for title, frame, key in [
        ("Mức bán từ train d_942–d_1605, 99 SKU mỗi nhóm", groups, "volume_group"),
        ("Đợt validation", windows, "window"),
    ]:
        lines += ["", f"## {title}", "", "| Nhóm hoặc đợt | E0 | E1 | E2 |", "|---|---:|---:|---:|"]
        for label, row in frame.pivot(index=key, columns="method", values=LOSS).iterrows():
            lines.append(f"| {label} | {row.E0:.6f} | {row.E1:.6f} | {row.E2:.6f} |")
    lines += ["", ("Đây là kết quả dự báo ngày trên validation. Chưa kiểm định ý nghĩa thống kê "
              "hoặc đo tác động lên quyết định đặt hàng.")]
    (output / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
