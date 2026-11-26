"""Explain costlier quantile inventory policies from confirmed validation data.

Run: python -m src.simulation.run_loss_analysis
This is retrospective diagnosis, with no training, simulation or test tuning.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import tomllib
from html import escape
from pathlib import Path
from uuid import uuid4

import matplotlib
import pandas as pd

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt

from src.data.split import REPO_ROOT
from src.forecast.demo_artifacts import sha256
from src.simulation.loss_analysis import (
    DRIVERS,
    inspect_case,
    paired_decomposition,
    select_diagnostic_cases,
    summarize_decomposition,
)
from src.simulation.sensitivity_plots import LABELS, load_plot_inputs

DEFAULT_CONFIG = REPO_ROOT / "configs/inventory_loss_analysis.toml"
SIMULATION_ROOT = REPO_ROOT / "reports/simulation"
OUTPUT_ROOT = SIMULATION_ROOT / "week9_loss_analysis"


def _json(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")


def _number(value, digits=6):
    return "Không xác định" if pd.isna(value) else f"{value:,.{digits}f}"


def plot_case(case, daily, forecasts, explanation, output, source_run):
    name = case["case_name"]
    with plt.rc_context({"font.family": "DejaVu Sans", "font.size": 9, "svg.hashsalt": source_run + name}):
        fig, axes = plt.subplots(4, 1, figsize=(14, 12), sharex=True)
        fig.subplots_adjust(top=.875, bottom=.135, left=.095, right=.985, hspace=.3)
        date = pd.to_datetime(daily.date)
        axes[0].bar(date, daily.demand, color="#d4d7da", label="Nhu cầu ngày (M5 đại diện)")
        axes[0].plot(date, daily.q_closing_stock, color="#14766e", label="Tồn cuối ngày: phân vị")
        axes[0].plot(date, daily.b_closing_stock, color="#a55f29", label="Tồn cuối ngày: " + LABELS[case["baseline_policy"]])
        axes[0].set(ylabel="Đơn vị hàng", title="Tồn và nhu cầu trong cùng kỳ")
        axes[0].set_ylim(bottom=0)
        for field, color, label in (("holding_change_usd", "#315c84", "Chênh lưu kho"),
                                     ("ordering_change_usd", "#a55f29", "Chênh phí đặt"),
                                     ("cost_change_usd", "#222222", "Chênh tổng")):
            axes[1].plot(date, daily[field].cumsum(), color=color, label=label)
        axes[1].axhline(0, color="#999999", linewidth=.7)
        axes[1].set(ylabel="USD tích lũy", title="Chi phí phân vị trừ baseline: dương là tốn hơn")
        for prefix, color, label in (("q", "#14766e", "Phân vị"), ("b", "#a55f29", LABELS[case["baseline_policy"]])):
            axes[2].plot(date, daily[prefix + "_order_placed"].gt(0).cumsum(), color=color, label=label)
        axes[2].set(ylabel="Số lần đặt tích lũy", title="Đếm ngày có lượng đặt dương, mỗi SKU–cửa hàng một lần/ngày")
        axes[2].set_ylim(bottom=0)
        long = forecasts.loc[forecasts.period_days.eq(explanation["long_period_days"])].sort_values("origin_day")
        axes[3].plot(date, daily.q_action_level, color="#14766e", label="S từ phân vị × hệ số, có làm tròn/khoảng cách tối thiểu")
        axes[3].plot(date, long.actual_future_sum.to_numpy(), color="#666666", label=f"Nhu cầu {explanation['long_period_days']} ngày sau mốc (hậu kiểm)")
        axes[3].set(ylabel="Đơn vị hàng", title="Ngưỡng S và tổng nhu cầu về sau; đoạn vượt validation để trống")
        axes[3].set_ylim(bottom=0)
        for ax in axes:
            ax.legend(loc="upper left", fontsize=8, frameon=False, ncols=2)
            ax.grid(alpha=.18)
        locator = mdates.AutoDateLocator(minticks=5, maxticks=8)
        axes[-1].xaxis.set_major_locator(locator)
        axes[-1].xaxis.set_major_formatter(mdates.ConciseDateFormatter(locator))
        fig.suptitle(f"{case['id']} — {case['scenario_id']} / so với {LABELS[case['baseline_policy']]}", fontsize=13, y=.985)
        fig.text(.5, .93, f"L={case['lead_time_days']:g}; lưu kho={case['annual_holding_rate']:.0%}/năm; "
                 f"phí đặt={case['fixed_order_cost']:g} USD; mục tiêu={case['target_fill_rate']:.0%}; ghép đúng\n"
                 f"Chênh chi phí: {_number(case['cost_change_usd'])} USD = lưu kho {_number(case['holding_change_usd'])} "
                 f"+ phí đặt {_number(case['ordering_change_usd'])}", ha="center", fontsize=10)
        fig.text(.5, .035, f"Nguồn {source_run}; validation d_{int(daily.day.min())}–d_{int(daily.day.max())}. "
                 "Tham số vận hành/giá trị hàng là giả định.\n"
                 "Ca được chọn hậu kiểm theo chênh tuyệt đối, không đại diện toàn tập hoặc quy tắc đề xuất trước kỳ.\n"
                 "S là ngưỡng vị thế kho của chính sách; đường nhu cầu về sau chỉ dùng giải thích, không đưa vào quyết định.",
                 ha="center", fontsize=8)
        for extension in ("png", "svg"):
            metadata = {"Software": "inventory-loss-analysis"} if extension == "png" else {"Date": None, "Creator": "inventory-loss-analysis"}
            fig.savefig(output / f"{name}.{extension}", dpi=160, metadata=metadata)
        plt.close(fig)


def write_report(output, source_run, summary, cases, explanations, skipped):
    sections = []
    for case in cases.to_dict("records"):
        note = explanations[case["case_name"]]
        driver = DRIVERS[case["accounting_driver"]]
        sections.append(f'''<section><h2>{escape(case["case_name"])} · {escape(case["id"])}</h2>
<p>{escape(case["scenario_id"])}; so với {escape(LABELS[case["baseline_policy"]])}; cùng đáp ứng
{case["q_total_fulfilled"]:g}/{case["q_total_demand"]:g} đơn vị. Nhánh phân vị có chi phí
{_number(case["q_total_cost"])} USD, baseline {_number(case["b_total_cost"])} USD trong cả kỳ.</p>
<p><b>Quan sát kế toán:</b> chênh {_number(case["cost_change_usd"])} USD = phần giữ hàng
{_number(case["holding_change_usd"])} + phần đặt hàng {_number(case["ordering_change_usd"])}.
{escape(driver)}. Tồn trung bình phân vị/baseline {_number(note["q_mean_closing_stock"], 3)}/{_number(note["b_mean_closing_stock"], 3)};
số lần đặt {note["q_n_orders"]}/{note["b_n_orders"]}. Đây là phân rã chi phí, chưa quy nguyên nhân gốc cho mô hình.</p>
<p><b>Một quyết định đã lưu:</b> cuối d_{note["decision_day"]}, vị thế trước đặt {note["inventory_position_before_order"]},
s={note["s"]}, S={note["S"]}; đặt {note["order_quantity"]}, về d_{note["arrival_day"]}. Quy tắc kiểm tra trên đủ mọi ngày.</p>
<p>Ứng viên phân vị: q={case["q_quantile"]:g}, scale={case["q_forecast_scale"]:g}, bù={case["q_order_cover_days"]:g} ngày.
Scale không phải thay đổi xác suất phân vị. {note["n_unscored_future_totals"]} tổng nhu cầu vượt ranh giới validation không được chấm.</p>
<p>Nhu cầu bằng 0: {note["zero_demand_days"]}/{note["n_calendar_days"]} ngày ({note["zero_demand_fraction"]:.1%});
thiếu hàng phân vị/baseline {note["q_total_lost_sales"]}/{note["b_total_lost_sales"]} đơn vị,
trong {note["q_stockout_days"]}/{note["b_stockout_days"]} ngày có thiếu.
Tồn cuối kỳ {case["q_ending_stock"]:g}/{case["b_ending_stock"]:g}; hàng còn đang về {case["q_ending_on_order"]:g}/{case["b_ending_on_order"]:g}.
Không có thanh lý cuối kỳ; chưa tách riêng tác động của tồn đầu.</p>
<a href="{case["case_name"]}.png"><img src="{case["case_name"]}.png" alt="Nhật ký và phân rã chi phí {escape(case["case_name"])}"></a>
<p><a href="{case["case_name"]}.svg">SVG</a> · <a href="{case["case_name"]}_daily.csv">Nhật ký hai cách</a> ·
<a href="{case["case_name"]}_forecasts.csv">Dự báo/nhãn validation dùng chẩn đoán</a></p></section>''')
    primary = summary.loc[summary.matching_tolerance.eq(0)]
    counts = []
    for baseline, block in primary.groupby("baseline_policy", sort=True):
        comparable = block.cost_change_usd.notna()
        counts.append({"Baseline": LABELS[baseline], "Kịch bản có nhóm ghép": int(comparable.sum()),
                       "Phân vị đắt hơn (tổng nhóm)": int(block.cost_change_usd.gt(0).sum()),
                       "Rẻ hơn": int(block.cost_change_usd.lt(0).sum()), "Bằng": int(block.cost_change_usd.eq(0).sum())})
    view = primary[["scenario_id", "baseline_policy", "n_series", "n_more_expensive", "n_cheaper", "n_equal",
                    "holding_change_usd", "ordering_change_usd", "cost_change_usd", "relative_cost_change"]].copy()
    view["baseline_policy"] = view.baseline_policy.map(LABELS)
    html = f'''<!doctype html><html lang="vi"><meta charset="utf-8"><title>Tuần 9 — Chẩn đoán ca phân vị tốn hơn</title>
<style>body{{font:16px/1.6 system-ui;max-width:1250px;margin:32px auto;padding:0 20px;color:#26343c}}img{{width:100%;height:auto}}section{{margin-top:32px;padding-top:20px;border-top:1px solid #ddd}}table{{border-collapse:collapse;font-size:13px}}th,td{{padding:7px;border:1px solid #ddd;text-align:right}}.scroll{{overflow:auto}}.note{{padding:16px;background:#f1f4f6}}</style>
<h1>Tuần 9, mục 4 — Các trường hợp nhánh phân vị tốn chi phí hơn</h1>
<p>Nguồn đã xác nhận: <code>{escape(source_run)}</code>. Chỉ đọc kết quả đã lưu; không học/mô phỏng/chọn tham số mới.</p>
<div class="note">Validation d_1606–d_1773, 168 ngày. Chi phí/lưu kho/L/phí đặt/giá trị hàng là giả định;
đây không phải tiền tiết kiệm ở doanh nghiệp. Phần chính ghép đúng lượng đáp ứng trong từng chuỗi.
Các ca được chọn sau khi biết kết quả để giải thích, không dùng làm khuyến nghị ở đầu kỳ hoặc kết luận đại diện toàn tập.</div>
<h2>Phạm vi kết quả</h2><div class="scroll">{pd.DataFrame(counts).to_html(index=False,border=0)}</div>
<p>Mỗi kịch bản dùng nhóm ghép riêng. Không cộng chi phí 81 kịch bản thành một hóa đơn;
các lượt chuỗi/kịch bản lặp lại không phải các mẫu độc lập. Dung sai bổ sung có dữ liệu riêng trong CSV.</p>
<h2>Phần chênh được kiểm chứng bằng công thức</h2><p>ΔC = Δ(tồn đơn vị-ngày) × giá trị hàng × tỷ lệ lưu kho / 365
+ Δ(số lần đặt dương) × phí đặt. Phí đặt 0: phần chênh chỉ từ giữ hàng. Phí đặt dương:
giữ ít hàng hơn vẫn có thể tốn hơn nếu phải đặt nhiều lần; giữ nhiều hàng hơn có thể rẻ hơn nếu tiết kiệm phí đặt đủ lớn.
Các dấu và số tiền ở từng ca bên dưới được tính từ nhật ký thật của mô phỏng đã lưu.</p>
{''.join(sections)}<h2>Giả thuyết cần thử ở thí nghiệm mới</h2>
<p>Ngưỡng phân vị/hệ số/bù hàng và việc ghép tại mức service chung có thể góp phần tạo tồn hoặc tần suất đặt khác.
Quan sát ngưỡng cao chưa chứng minh mô hình dự báo sai: phân vị, scale, quy tắc chính sách và ràng buộc service cùng tác động.
Muốn phân biệt cần thay từng yếu tố trên validation, giữ nguồn cũ và đo lại; không chọn bằng test.</p>
<h2>Hàm ý cho sản phẩm</h2><ul><li>Hiển thị riêng lưu kho, số lần đặt và phí đặt theo giả định để người dùng thấy nguồn chênh chi phí.</li>
<li>Giữ cảnh báo chưa đạt/chưa so được/không nhu cầu. Không biến cấu hình thua hậu kiểm thành kết luận rằng mọi SKU phải bỏ phân vị.</li>
<li>Ưu tiên thử có đo lường hiệu chỉnh ngưỡng hoặc quy tắc chọn chính sách trên validation trước đóng băng tuần 10.
PyTorch vẫn là ứng viên; chỉ tích hợp đặt hàng sau khi có phân vị tổng và đánh giá kho tương ứng.</li></ul>
<h2>Toàn bộ bảng phần chính</h2><div class="scroll">{view.to_html(index=False,border=0,float_format=lambda x:f"{x:.6g}",na_rep="Không xác định")}</div>
<p><a href="paired_decomposition.parquet">Từng cặp ở cả hai dung sai</a> · <a href="scenario_decomposition.csv">Tổng hợp</a> ·
<a href="loss_drivers.csv">Số ca theo phần chi phí</a> · <a href="coverage.csv">Đủ trạng thái</a> ·
<a href="case_manifest.csv">Quy tắc và ca được chọn</a> · <a href="protocol.json">Giao thức</a></p>
<p>Quy tắc không có ca phù hợp: {escape(json.dumps(skipped, ensure_ascii=False))}.</p></html>'''
    (output / "report.html").write_text(html, encoding="utf-8")


def run_analysis(config_path=DEFAULT_CONFIG, output_root=OUTPUT_ROOT):
    with Path(config_path).open("rb") as stream:
        settings = tomllib.load(stream)
    sources = settings["sources"]
    if any(not isinstance(v, str) or not re.fullmatch("[0-9a-f]{32}", v) for v in sources.values()):
        raise ValueError("Need pinned source run ids")
    source = SIMULATION_ROOT / "week9_sensitivity" / sources["sensitivity_run"]
    plot_source = SIMULATION_ROOT / "week9_sensitivity_plots" / sources["plot_run"]
    plot_info = json.loads((plot_source / "run_info.json").read_text(encoding="utf-8"))
    if plot_info["status"] != "FINISHED" or plot_info["source_run"] != source.name:
        raise ValueError("Plot source must be FINISHED and refer to the same sensitivity run")
    for name, digest in plot_info["artifact_sha256"].items():
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts or sha256(plot_source / relative) != digest:
            raise ValueError("Confirmed plot source checksum/path mismatch")
    print("[1/3] Verifying saved validation sources", flush=True)
    info, protocol, choices, _statuses, scenarios = load_plot_inputs(source)
    output = Path(output_root) / uuid4().hex
    output.mkdir(parents=True, exist_ok=False)
    receipt = {"schema_version": 1, "status": "RUNNING", "run_id": output.name, "sources": sources,
               "model_trained": False, "inventory_simulated": False, "test_evaluated": False,
               "case_selection": "posthoc_validation_diagnostics_not_recommendations"}
    try:
        _json(output / "protocol.json", {"source_protocol": protocol, "settings": settings,
                                        "source_info_sha256": sha256(source / "run_info.json"),
                                        "plot_info_sha256": sha256(plot_source / "run_info.json")})
        print("[2/3] Decomposing every matched cost pair", flush=True)
        pairs = paired_decomposition(choices, protocol["costs"]["holding"]["days_per_year"])
        archived = pd.read_csv(source / "paired_summary.csv", float_precision="round_trip")
        summary, drivers = summarize_decomposition(pairs, archived)
        cases, skipped = select_diagnostic_cases(pairs, settings["cases"], scenarios.scenario_id)
        pairs.to_parquet(output / "paired_decomposition.parquet", index=False)
        summary.to_csv(output / "scenario_decomposition.csv", index=False)
        drivers.to_csv(output / "loss_drivers.csv", index=False)
        cases.to_csv(output / "case_manifest.csv", index=False)
        shutil.copyfile(source / "coverage.csv", output / "coverage.csv")
        for name in ("src/simulation/loss_analysis.py", "src/simulation/run_loss_analysis.py",
                     "src/simulation/sensitivity_plots.py", "src/simulation/metrics.py"):
            path = output / "snapshot" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(REPO_ROOT / name, path)
        path = output / "snapshot/configs/inventory_loss_analysis.toml"
        path.parent.mkdir(parents=True)
        shutil.copyfile(config_path, path)
        print("[3/3] Checking archived case ledgers and origin-specific forecasts", flush=True)
        cache, explanations = {}, {}
        for case in cases.to_dict("records"):
            lead = int(case["lead_time_days"])
            if lead not in cache:
                folder = source / f"lead_{lead:02d}"
                cache[lead] = pd.read_parquet(folder / "selected_daily.parquet"), pd.read_parquet(folder / "cumulative_forecasts.parquet")
            daily, forecast = cache[lead]
            paired, diagnostic, explanation = inspect_case(case, daily, forecast, protocol)
            explanations[case["case_name"]] = explanation
            paired.to_csv(output / f"{case['case_name']}_daily.csv", index=False)
            diagnostic.to_csv(output / f"{case['case_name']}_forecasts.csv", index=False)
            _json(output / f"{case['case_name']}_decision.json", explanation)
            plot_case(case, paired, diagnostic, explanation, output, source.name)
        write_report(output, source.name, summary, cases, explanations, skipped)
        for name, digest in info["artifact_sha256"].items():
            if sha256(source / name) != digest:
                raise RuntimeError("Sensitivity source changed during diagnosis")
        receipt.update(status="FINISHED", n_pairs=len(pairs), n_summary_rows=len(summary), n_cases=len(cases),
                       skipped_cases=skipped, artifact_sha256={p.relative_to(output).as_posix(): sha256(p)
                                                              for p in output.rglob("*") if p.is_file()})
    except Exception as error:
        receipt.update(status="FAILED", error=f"{type(error).__name__}: {error}")
        raise
    finally:
        _json(output / "run_info.json", receipt)
    print(f"Analysis run: {output.name}; status: FINISHED; source: {source.name}")
    print(f"Matched pair rows (both tolerances): {len(pairs)}; scenario/baseline summaries: {len(summary)}")
    print(f"Diagnostic cases: {len(cases)}; skipped rules: {len(skipped)}; no test evaluation/training/simulation")
    print(f"Open report: {output / 'report.html'}")
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    args = parser.parse_args()
    run_analysis(args.config)


if __name__ == "__main__":
    main()
