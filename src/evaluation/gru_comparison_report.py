"""Export a validation comparison as HTML and standalone PNG/SVG figures."""

from __future__ import annotations

import html

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from src.evaluation.gru_comparison import PRIMARY_METRICS

LABELS = {"lightgbm_quantile": "LightGBM quantile", "gru_quantile": "GRU quantile"}


def write_report(directory, summary, per_window, provenance, split):
    models = list(LABELS)
    clipped = summary.loc[summary["variant"].eq("clipped")].set_index(["model", "metric"])
    panels = (
        ("pinball_mean", "Mean pinball, four quantiles", "Pinball loss (units/day)"),
        ("mae_q50", "MAE of median forecast", "MAE (units/day)"),
        ("interval90_coverage", "Coverage of nominal 90% interval", "Coverage (%)"),
        ("interval90_mean_width_ordered", "Mean width of ordered intervals", "Width (units/day)"),
    )
    fig, axes = plt.subplots(2, 2, figsize=(11, 7))
    for ax, (metric, title, unit) in zip(axes.flat, panels, strict=True):
        scale = 100 if metric == "interval90_coverage" else 1
        values = [clipped.loc[(name, metric), "mean"] * scale for name in models]
        bars = ax.bar([LABELS[name] for name in models], values, color=["#4c78a8", "#e08a37"])
        ax.bar_label(bars, fmt="%.3f", padding=3)
        ax.set_title(title)
        ax.set_ylabel(unit)
        ax.set_xlabel("Model")
        ax.set_ylim(0, max(values) * 1.17 if max(values) > 0 else 1)
        if metric == "interval90_coverage":
            ax.axhline(90, linestyle="--", color="gray", linewidth=1, label="Nominal coverage 90%")
            ax.legend(fontsize=8)
        ax.spines[["top", "right"]].set_visible(False)
    n = int(clipped["n_series_defined"].max())
    count = (split.valid_end - split.train_end) // split.horizon
    caption = (f"Validation d_{split.train_end + 1}..d_{split.valid_end}; {n} series, {count} windows of {split.horizon} days. "
               "Mean windows within series, then macro mean. Clipped; no quantile sorting.")
    fig.suptitle("Daily quantile forecast comparison", fontsize=14)
    fig.text(0.02, 0.02, caption, fontsize=8)
    fig.tight_layout(rect=(0, 0.05, 1, 0.96))
    for extension in ("png", "svg"):
        fig.savefig(directory / f"forecast_comparison.{extension}", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(9, 4))
    for name in models:
        data = per_window.loc[per_window["model"].eq(name) & per_window["variant"].eq("clipped")]
        values = data.groupby("window")["pinball_mean"].mean()
        ax.plot(values.index, values, marker="o", label=LABELS[name])
    ax.axvspan(0.8, 1.2, alpha=0.12, color="gray", label="Window used to select GRU epochs")
    ax.set_xticks(range(1, count + 1))
    ax.set_xlabel("Validation window (28 days each)" if split.horizon == 28 else f"Validation window ({split.horizon} days each)")
    ax.set_ylabel("Mean pinball, four quantiles (units/day)")
    ax.set_title("Validation pinball by forecast window")
    ax.legend(fontsize=8)
    ax.spines[["top", "right"]].set_visible(False)
    fig.text(0.02, 0.02, f"Source: archived LightGBM forecasts and fixed-epoch GRU; d_{split.train_end + 1}..d_{split.valid_end}.", fontsize=8)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    for extension in ("png", "svg"):
        fig.savefig(directory / f"pinball_by_window.{extension}", dpi=150)
    plt.close(fig)

    parts = []
    for variant in ("clipped", "raw"):
        table = summary.loc[summary["variant"].eq(variant) & summary["metric"].isin(PRIMARY_METRICS),
                            ["model", "metric", "mean", "median", "n_series_defined"]]
        parts.append(f"<h2>{variant}: trung bình / trung vị qua chuỗi</h2>" + table.to_html(index=False, float_format="%.6f", na_rep="không xác định"))
    source_text = "<br>".join(f"{html.escape(key)}: {html.escape(str(value))}" for key, value in provenance.items() if key.endswith("run_id"))
    text = f"""<!doctype html><html lang="vi"><meta charset="utf-8"><title>So sánh dự báo GRU và LightGBM</title>
<style>body{{font-family:Arial,sans-serif;max-width:1150px;margin:30px auto;line-height:1.55;padding:0 20px}}
table{{border-collapse:collapse;width:100%;font-size:14px}}th,td{{border:1px solid #ddd;padding:7px;text-align:right}}th:first-child,td:first-child{{text-align:left}}img{{width:100%;height:auto}}small{{color:#555}}</style>
<h1>So sánh dự báo phân vị ngày: GRU và LightGBM</h1>
<p>{n} chuỗi, {count} cửa sổ validation, d_{split.train_end + 1}–d_{split.valid_end}.
Mỗi metric tính từng chuỗi/cửa sổ, trung bình đều qua cửa sổ rồi qua chuỗi.</p>
<p><strong>Cửa sổ đầu đã dùng chọn số epoch GRU.</strong> Đây chưa phải đánh giá test độc lập.
GRU giữ số epoch đã chọn cho các lần refit sau; không chọn lại bằng nhãn tương lai từng cửa sổ.</p>
<img src="forecast_comparison.png" alt="Pinball, MAE của q50, coverage và độ rộng khoảng trên validation">
<img src="pinball_by_window.png" alt="Pinball theo cửa sổ validation">
{''.join(parts)}
<h2>Cách đọc và giới hạn</h2><p>Pinball và MAE thấp hơn là tốt hơn. Các cột coverage/crossing là tỷ lệ 0–1;
chỉ biểu đồ coverage đổi sang %. Coverage cần xem cùng độ rộng: cao hơn mức danh nghĩa 90% chưa tự động tốt hơn.
Độ rộng chỉ tính trên khoảng có thứ tự đúng; CSV lưu cả số chuỗi/quan sát xác định.</p>
<p>MAE là sai số của q50, không phải LightGBM regression tuần 3. Hai pipeline khác cách biểu diễn đặc trưng.
Chưa có kiểm định ý nghĩa thống kê; các chuỗi/cửa sổ không độc lập. Chưa chạy mô phỏng kho hoặc kết luận tiết kiệm chi phí.
Các phân vị ngày không được cộng để coi là phân vị tổng nhiều ngày.</p>
<p><a href="summary.csv">Bảng tổng hợp CSV</a> · <a href="paired.csv">So ghép cặp từng chuỗi</a> ·
<a href="summary_without_selection_window.csv">Chẩn đoán bỏ cửa sổ đầu</a> · <a href="run_info.json">Nguồn/cấu hình</a></p>
<small>{source_text}</small></html>"""
    (directory / "report.html").write_text(text, encoding="utf-8")
