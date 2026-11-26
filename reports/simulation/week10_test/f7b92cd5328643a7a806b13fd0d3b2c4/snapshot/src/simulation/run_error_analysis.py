"""Week 10 item 1: archived validation groups, periods and forecast errors.

Run: python -m src.simulation.run_error_analysis
No training, simulation, parameter selection or test evaluation.
"""

from __future__ import annotations

import argparse
import json
import platform
import re
import shutil
import tomllib
from html import escape
from importlib.metadata import version
from pathlib import Path
from uuid import uuid4

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from src.data.split import LONG_PATH, REPO_ROOT
from src.forecast.demo_artifacts import sha256
from src.simulation.error_analysis import (
    group_comparisons,
    period_comparisons,
    score_cumulative_forecasts,
    summarize_forecasts,
    summarize_periods,
    window_path_totals,
)
from src.simulation.loss_analysis import paired_decomposition
from src.simulation.sensitivity_plots import LABELS, load_plot_inputs

DEFAULT_CONFIG = REPO_ROOT / "configs/inventory_error_analysis.toml"
SOURCE_ROOT = REPO_ROOT / "reports/simulation/week9_sensitivity"
OUTPUT_ROOT = REPO_ROOT / "reports/simulation/week10_error_analysis"


def write_json(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")


def load_validation_demand(path, split):
    # Read only validation labels; whole-file hashing below is provenance, not label use.
    days = [f"d_{d}" for d in range(split["train_end"] + 1, split["valid_end"] + 1)]
    frame = pd.read_parquet(path, columns=["id", "d", "date", "sales"], filters=[("d", "in", days)])
    frame["day"] = frame.d.str.slice(2).astype(int)
    dates = pd.to_datetime(frame.date)
    closed = dates.dt.month.eq(split["closed_month"]) & dates.dt.day.eq(split["closed_day"])
    frame["demand"] = frame.sales.where(~closed, 0)
    return frame[["id", "day", "date", "demand"]]


def plot_diagnostics(output, groups, periods, base_id, source_id):
    base = groups.loc[groups.scenario_id.eq(base_id) & groups.baseline_policy.eq("historical")
                      & groups.dimension.ne("all")]
    timeline = periods.loc[periods.scenario_id.eq(base_id) & periods.baseline_policy.eq("historical")]
    with plt.rc_context({"font.family": "DejaVu Sans", "font.size": 10, "svg.hashsalt": source_id}):
        fig, axes = plt.subplots(3, 1, figsize=(12, 12))
        fig.subplots_adjust(top=.92, bottom=.15, hspace=.6, left=.12, right=.97)
        axes[0].bar(base.group, base.cost_change_usd, color="#315c84")
        axes[0].axhline(0, color="#777777", linewidth=.8)
        axes[0].set(title="Cơ sở: chênh tổng chi phí phân vị − lịch sử, cùng đáp ứng cả kỳ",
                    ylabel="Chênh chi phí (USD/168 ngày)", xlabel="Cửa hàng và nhóm hàng (hai cách chia riêng)")
        for i, row in enumerate(base.itertuples()):
            axes[0].annotate(f"n={row.n_matched}/{row.n_total}", (i, row.cost_change_usd),
                             xytext=(0, 5 if row.cost_change_usd >= 0 else -14),
                             textcoords="offset points", ha="center", fontsize=9)
        axes[0].margins(y=.25)
        axes[1].bar(timeline.window, timeline.cost_change_usd, color="#315c84")
        axes[1].axhline(0, color="#777777", linewidth=.8)
        axes[1].set(title="Cơ sở: đóng góp chi phí từng giai đoạn trên cùng nhóm ghép cả kỳ",
                    xlabel="Giai đoạn validation (28 ngày/giai đoạn)", ylabel="Chênh chi phí (USD/28 ngày)")
        for prefix, label, color in (("q", "Phân vị tổng LightGBM", "#14766e"),
                                     ("b", "Thống kê lịch sử", "#a55f29")):
            axes[2].plot(timeline.window, timeline[prefix + "_pooled_fill_rate"] * 100,
                         marker="o", label=label, color=color)
        axes[2].set(title="Mức đáp ứng có thể khác trong từng giai đoạn; không ghép lại theo cửa sổ",
                    xlabel="Giai đoạn validation (28 ngày/giai đoạn)", ylabel="Đáp ứng gộp theo lượng (%)")
        axes[2].legend(frameon=False)
        for ax in axes:
            ax.grid(axis="y", alpha=.18)
        fig.suptitle("Tuần 10, mục 1 — Chẩn đoán kết quả validation cơ sở", fontsize=14)
        fig.text(.5, .035, f"Nguồn: {source_id}; d_1606–d_1773. Chi phí/vận hành là giả định.\n"
                 "Cửa hàng và nhóm hàng là hai phân hoạch của cùng dữ liệu: không cộng hai nhóm cột.\n"
                 "Nhóm ghép giữ nguyên 168 ngày; không khẳng định so chi phí cùng service trong từng 28 ngày.\n"
                 "Đây là hậu kiểm phát triển, chưa là khuyến nghị trước kỳ hoặc kết quả test tồn kho.",
                 ha="center", fontsize=9)
        fig.savefig(output / "diagnostics.png", dpi=160, metadata={"Software": "inventory-error-analysis"})
        fig.savefig(output / "diagnostics.svg", metadata={"Date": None, "Creator": "inventory-error-analysis"})
        plt.close(fig)


def write_report(output, groups, periods, forecasts, protocol, source_id):
    base_id = protocol["base_scenario_id"]
    base = groups.loc[groups.scenario_id.eq(base_id)].copy()
    base["baseline_policy"] = base.baseline_policy.map(LABELS)
    time = periods.loc[periods.scenario_id.eq(base_id)].copy()
    time["baseline_policy"] = time.baseline_policy.map(LABELS)
    quality = forecasts.loc[forecasts.dimension.eq("all") & forecasts["quantile"].eq(.95)]

    def table(frame):
        return '<div class="scroll">' + frame.to_html(index=False, border=0, na_rep="Không xác định",
                                                       float_format=lambda n: f"{n:.6g}") + '</div>'

    html = f'''<!doctype html><html lang="vi"><meta charset="utf-8">
<title>Tuần 10 — Nhóm và giai đoạn thắng/thua</title>
<style>body{{font:16px/1.6 system-ui;max-width:1250px;margin:32px auto;padding:0 20px;color:#26343c}}
img{{width:100%;height:auto}}.scroll{{overflow:auto}}table{{border-collapse:collapse;font-size:13px}}
th,td{{padding:7px;border:1px solid #ddd;text-align:right}}.note{{background:#f1f4f6;padding:16px}}</style>
<h1>Tuần 10, mục 1 — Nhóm sản phẩm và giai đoạn thắng/thua</h1>
<p>Nguồn FINISHED: <code>{escape(source_id)}</code>; validation d_1606–d_1773, 168 ngày.</p>
<div class="note">Đây là chẩn đoán hậu kiểm dữ liệu validation đã dùng phát triển.
Không huấn luyện, mô phỏng, chọn tham số mới hoặc đánh giá test. Chi phí, thời gian chờ, tồn đầu,
quan sát đầy đủ nhu cầu và giá bán đại diện giá trị hàng là giả định của đồ án.</div>
<h2>Cách đọc</h2><ul>
<li>Chênh chi phí = phân vị trừ baseline: dương là tốn hơn, âm là rẻ hơn.
So theo cửa hàng/FOODS_1/2/3 dùng đúng cùng lượng đáp ứng của từng chuỗi trong cả 168 ngày.</li>
<li>Mỗi kịch bản có nhóm ghép riêng; không cộng tiền của 81 kịch bản hoặc hai cách phân nhóm.
Số chuỗi rẻ hơn khác với giảm tổng chi phí. Ca chưa đạt/chưa ghép/không nhu cầu được giữ trong mẫu số.</li>
<li>Chia thời gian giữ cấu hình và đường kho liên tục đã chọn trên cả validation, không khởi tạo lại hoặc
chọn lại mỗi cửa sổ. Mức đáp ứng từng 28 ngày có thể khác; bảng thời gian chỉ phân rã chi phí,
không trả lời riêng câu hỏi “cùng service” cho từng giai đoạn. Tồn và pipeline truyền qua ranh giới.</li>
<li>Điểm dự báo chấm phân vị <b>tổng nhu cầu chưa nhân scale</b> cho đủ 297 chuỗi,
tách theo kỳ tổng và cửa sổ mốc dự báo. Pinball thấp hơn là tốt hơn; đơn vị là lượng hàng.
coverage_le/lt là tỷ lệ nhu cầu ≤/&lt; phân vị, không phải mức đáp ứng kho.
mean_signed_error dương là dự báo cao hơn thực tế trung bình; đây không phải bias của dự báo trung bình.</li>
<li>Chỉ chấm tổng o+1..o+h khi kết thúc trong validation; tổng vượt d_1773 để trống,
không dùng nhãn test. Điểm trung bình đều qua chuỗi, báo n_scored/n_unscored.
Tổng chồng lấn và chuỗi cùng cửa hàng không độc lập; chưa có khoảng tin cậy hoặc kết luận nhân quả.</li></ul>
<h2>Kịch bản cơ sở: cửa hàng, nhóm hàng và toàn tập</h2>
{table(base)}
<p>n_total giữ mọi chuỗi; n_matched là mẫu số so chi phí. Nhóm không ghép được có tiền null.
relative_cost_change là tỷ lệ theo tổng tiền baseline, null khi tiền baseline bằng 0.</p>
<h2>Cơ sở: sáu giai đoạn 28 ngày</h2>{table(time)}
<p>n_same_window_fulfilled đếm chuỗi có đúng cùng lượng đáp ứng trong cửa sổ;
q/b_pooled_fill_rate là tổng đáp ứng/tổng nhu cầu, null khi không có nhu cầu.</p>
<a href="diagnostics.png"><img src="diagnostics.png" alt="Chênh chi phí theo nhóm và thời gian, kèm mức đáp ứng"></a>
<h2>Chẩn đoán q95 tổng chưa nhân hệ số, toàn bộ 297 chuỗi</h2>{table(quality)}
<p>Không so pinball của các kỳ tổng dài ngắn như một bảng xếp hạng mô hình.
Phân vị cao hơn nhu cầu thường xuyên có thể là hành vi phù hợp với q95; mức tồn còn chịu
ảnh hưởng scale, số ngày bù, tồn đầu và quy tắc ghép. Những số này chưa tách được nguyên nhân gốc.</p>
<h2>Đầu ra để kiểm tra và bước tiếp theo</h2><ul>
<li><a href="group_comparisons.csv">Nhóm đủ 81 kịch bản</a> · <a href="period_comparisons.csv">Thời gian đủ 81 kịch bản</a></li>
<li><a href="forecast_summary.csv">Chất lượng dự báo theo cửa hàng/nhóm hàng</a> ·
<a href="forecast_per_series.parquet">Điểm từng chuỗi</a> · <a href="period_pairs.parquet">Cặp từng chuỗi/cửa sổ</a></li>
<li><a href="protocol.json">Giao thức và nguồn</a> · <a href="run_info.json">Kiểm tra và checksum</a> ·
<a href="diagnostics.svg">Hình SVG</a></li></ul>
<p>Nhóm bán nhiều/ít/ngắt quãng thuộc mục 2; chỉ tính từ train, không tái dùng volume_group EDA toàn kỳ.
Sau phân tích cần thử cải tiến có đo lường trên validation và kiểm tra quy tắc lựa chọn/dự phòng trước
đóng băng/test tồn kho chính. PyTorch vẫn là ứng viên, chưa có backend phân vị tổng cho đặt hàng.</p></html>'''
    (output / "report.html").write_text(html, encoding="utf-8")


def run_analysis(config_path=DEFAULT_CONFIG, output_root=OUTPUT_ROOT):
    with Path(config_path).open("rb") as stream:
        settings = tomllib.load(stream)
    run_id = settings["sources"]["sensitivity_run"]
    analysis = settings["analysis"]
    if (not re.fullmatch(r"[0-9a-f]{32}", run_id) or analysis["split"] != "valid"
            or analysis["matching_tolerance"] != 0 or analysis["group_columns"] != ["store_id", "dept_id"]
            or analysis["window_days"] != 28):
        raise ValueError("Need the pinned validation, exact matching and declared diagnostic groups/windows")
    source = SOURCE_ROOT / run_id
    print("[1/4] Verifying confirmed validation source and label provenance", flush=True)
    info, protocol, choices, statuses, _ = load_plot_inputs(source)
    if sha256(LONG_PATH) != protocol["input_sha256"]:
        raise ValueError("Validation labels differ from the archived input checksum")
    metadata = pd.read_csv(source / "snapshot/configs/subset_ids.csv", usecols=["id", "store_id", "dept_id"])
    if metadata.id.duplicated().any() or set(metadata.id) != set(statuses.id):
        raise ValueError("Diagnostic metadata must match the complete frozen cohort")
    demand = load_validation_demand(LONG_PATH, protocol["split"])
    observed = demand.groupby("id").demand.sum()
    if not statuses.total_demand.eq(statuses.id.map(observed)).all():
        raise ValueError("Validation demand disagrees with archived scenario statuses")
    choices = choices.loc[choices.matching_tolerance.eq(0)].copy()
    statuses = statuses.loc[statuses.matching_tolerance.eq(0)].copy()
    pairs = paired_decomposition(choices, protocol["costs"]["holding"]["days_per_year"])
    output = Path(output_root) / uuid4().hex
    output.mkdir(parents=True, exist_ok=False)
    receipt = {"schema_version": 1, "status": "RUNNING", "run_id": output.name, "source_run": run_id,
               "model_trained": False, "inventory_simulated": False, "test_evaluated": False,
               "parameters_selected": False, "scope": "retrospective_validation_diagnostics"}
    try:
        write_json(output / "protocol.json", {"settings": settings, "source_protocol": protocol,
                                               "source_info_sha256": sha256(source / "run_info.json")})
        groups = group_comparisons(pairs, statuses, metadata, analysis["group_columns"])
        period_parts, score_parts = [], []
        for lead in protocol["sensitivity"]["lead_time_days"]:
            print(f"[2/4] Summing continuous paths and scoring bounded labels: L={lead}", flush=True)
            folder = source / f"lead_{lead:02d}"
            daily = pd.read_parquet(folder / "selected_daily.parquet")
            observed_daily = demand.set_index(["id", "day"]).demand.reindex(pd.MultiIndex.from_frame(daily[["id", "day"]]))
            if not np.array_equal(daily.demand.to_numpy(), observed_daily.to_numpy()):
                raise ValueError("Saved paths disagree with validation demand labels")
            windows = window_path_totals(daily, protocol["split"], analysis["window_days"])
            part = period_comparisons(choices.loc[choices.lead_time_days.eq(lead)], windows,
                                      protocol["costs"]["holding"]["days_per_year"])
            # Independent reconciliation: all windows must recover each whole-period pair.
            whole = part.groupby(["scenario_id", "baseline_policy", "id"]).cost_change_usd.sum()
            expected = pairs.loc[pairs.lead_time_days.eq(lead)].set_index(["scenario_id", "baseline_policy", "id"])
            if not np.allclose(whole.reindex(expected.index), expected.cost_change_usd, rtol=1e-12, atol=1e-12):
                raise ValueError("Window cost changes do not recover full-period cost changes")
            period_parts.append(part)
            forecasts = pd.read_parquet(folder / "cumulative_forecasts.parquet")
            scores = score_cumulative_forecasts(forecasts, demand, protocol["split"],
                                               protocol["forecast"]["quantiles"], analysis["window_days"])
            scores["lead_time_days"] = lead
            score_parts.append(scores)
        period_pairs = pd.concat(period_parts, ignore_index=True)
        periods = summarize_periods(period_pairs)
        scores = pd.concat(score_parts, ignore_index=True)
        quality = pd.concat([summarize_forecasts(part, metadata, analysis["group_columns"]).assign(lead_time_days=lead)
                             for lead, part in scores.groupby("lead_time_days", sort=True)], ignore_index=True)
        print("[3/4] Exporting grouped tables, continuous-window contributions and forecast diagnostics", flush=True)
        groups.to_csv(output / "group_comparisons.csv", index=False)
        periods.to_csv(output / "period_comparisons.csv", index=False)
        quality.to_csv(output / "forecast_summary.csv", index=False)
        period_pairs.to_parquet(output / "period_pairs.parquet", index=False)
        scores.to_parquet(output / "forecast_per_series.parquet", index=False)
        plot_diagnostics(output, groups, periods, protocol["base_scenario_id"], run_id)
        write_report(output, groups, periods, quality, protocol, run_id)
        for name in ("src/simulation/error_analysis.py", "src/simulation/run_error_analysis.py",
                     "tests/test_error_analysis.py", "requirements-lock.txt"):
            destination = output / "snapshot" / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(REPO_ROOT / name, destination)
        destination = output / "snapshot/configs/inventory_error_analysis.toml"
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(config_path, destination)
        print("[4/4] Confirming source bytes stayed unchanged", flush=True)
        for name, digest in info["artifact_sha256"].items():
            if sha256(source / name) != digest:
                raise ValueError("Archived source changed during diagnosis")
        if sha256(LONG_PATH) != protocol["input_sha256"]:
            raise ValueError("Input labels changed during diagnosis")
        receipt.update(status="FINISHED", n_series=len(metadata), n_scenarios=statuses.scenario_id.nunique(),
                       n_group_rows=len(groups), n_period_rows=len(periods), n_period_pairs=len(period_pairs),
                       n_forecast_scores=len(scores), n_forecast_summary_rows=len(quality),
                       python=platform.python_version(), libraries={n: version(n) for n in ("numpy", "pandas", "matplotlib")},
                       artifact_sha256={p.relative_to(output).as_posix(): sha256(p) for p in output.rglob("*") if p.is_file()})
    except Exception as error:
        receipt.update(status="FAILED", error=f"{type(error).__name__}: {error}")
        raise
    finally:
        write_json(output / "run_info.json", receipt)
    print(f"Error analysis run: {output.name}; status: FINISHED; source: {run_id}")
    print(f"Series: {len(metadata)}; scenarios: {receipt['n_scenarios']}; group rows: {len(groups)}; period rows: {len(periods)}")
    print(f"Period pairs: {len(period_pairs)}; forecast scores: {len(scores)}; no training/simulation/test/selection")
    print(f"Open report: {output / 'report.html'}")
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    run_analysis(parser.parse_args().config)


if __name__ == "__main__":
    main()
