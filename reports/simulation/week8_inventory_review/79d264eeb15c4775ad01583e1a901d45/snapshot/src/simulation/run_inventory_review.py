"""Review three train-selected SKUs with plots and hand-checkable decisions.

Run: python -m src.simulation.run_inventory_review
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
import tomllib
from dataclasses import asdict
from html import escape
from pathlib import Path
from uuid import uuid4

import matplotlib
import pandas as pd

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator

from src.data.split import LONG_PATH, REPO_ROOT, SplitConfig
from src.forecast.demo_artifacts import load_bundle, sha256
from src.simulation.historical_policy import fit_historical_ss
from src.simulation.holding_cost import _nonnegative_finite, m5_price_at_origin
from src.simulation.inventory import _integer
from src.simulation.inventory_review import audit_replay, select_review_cases
from src.simulation.metrics import load_inventory_cost_config, load_service_config
from src.simulation.planning import (
    POLICIES,
    InventoryPlanner,
    PlanningConfig,
    simulate_plan,
)

DEFAULT_CONFIG = REPO_ROOT / "configs" / "inventory_review.toml"
OUTPUT_ROOT = REPO_ROOT / "reports" / "simulation" / "week8_inventory_review"
LABELS = {"fixed": "Ngưỡng cố định", "historical": "Thống kê lịch sử", "quantile": "Phân vị tổng LightGBM"}


def plot_review(result, case, path, *, origin_day, lead_time_days):
    """One comparable column per policy; same vertical scale within each row."""
    with plt.rc_context({"font.family": "DejaVu Sans", "font.size": 10}):
        fig, axes = plt.subplots(3, 3, figsize=(15, 10), sharex=True, sharey="row", layout="constrained")
        first, last = pd.Timestamp(result.daily["date"].min()), pd.Timestamp(result.daily["date"].max())
        fig.suptitle(f"Kiểm tra tồn kho · {case['id']} · {first:%d/%m/%Y}–{last:%d/%m/%Y}\n"
                     f"Tồn cuối d_{origin_day} = {case['on_hand']} · Hàng đang về = {case['pending_orders']} · L={lead_time_days}\n"
                     "Chọn chuỗi từ train; tồn đầu/pipeline/L là giả định minh họa", fontsize=13)
        for col, family in enumerate(POLICIES):
            daily = result.daily.loc[result.daily["policy"].eq(family)]
            x = mdates.date2num(pd.to_datetime(daily["date"]).to_numpy())
            summary = next(row for row in result.summaries if row["policy"] == family)
            fill = summary["unit_fill_rate"]
            service = "không có nhu cầu" if fill is None else f"đáp ứng {fill:.2%}"
            axes[0, col].set_title(f"{LABELS[family]}\n{service}", fontsize=11)
            axes[0, col].step(x, daily["closing_stock"], where="mid", color="#2364AA", label="Tồn cuối ngày")
            axes[0, col].step(x, daily["on_order"], where="mid", color="#6B7280", linestyle="--", label="Đang về sau đặt")
            axes[1, col].bar(x, daily["fulfilled"], width=.7, color="#2364AA", label="Đáp ứng")
            axes[1, col].bar(x, daily["lost_sales"], bottom=daily["fulfilled"], width=.7, color="#D97934", label="Bán mất")
            axes[2, col].bar(x-.18, daily["received"], width=.35, color="#2364AA", label="Nhận đầu ngày")
            axes[2, col].bar(x+.18, daily["order_placed"], width=.35, color="#6B7280", label="Đặt cuối ngày")
            axes[2, col].set_xlabel("Ngày (ngày/tháng)")
            axes[2, col].xaxis.set_major_locator(mdates.WeekdayLocator(byweekday=mdates.MO))
            axes[2, col].xaxis.set_major_formatter(mdates.DateFormatter("%d/%m"))
        for row, label in enumerate(("Lượng hàng (đơn vị)", "Nhu cầu (đơn vị/ngày)", "Nhận / đặt (đơn vị/ngày)")):
            axes[row, 0].set_ylabel(label)
            axes[row, 0].legend(loc="upper right", frameon=False, fontsize=8)
        for ax in axes.flat:
            ax.margins(y=.25)
            ax.set_ylim(bottom=0)
            ax.yaxis.set_major_locator(MaxNLocator(nbins=5, integer=True))
            ax.grid(axis="y", alpha=.18)
            ax.spines[["top", "right"]].set_visible(False)
        if result.daily["demand"].eq(0).all():
            axes[1, 0].set_ylim(0, 1)
            for ax in axes[1]:
                ax.text(.5, .45, "Nhu cầu mô phỏng = 0", transform=ax.transAxes, ha="center", color="#6B7280")
        fig.supxlabel("Nguồn: M5 và mô phỏng validation; cột dùng cùng trục tung trong mỗi hàng. Đơn ban đầu ở t có trong CSV quyết định.", fontsize=10)
        fig.savefig(path, dpi=150)
        plt.close(fig)


def write_report(output, cases, summaries, focus):
    sections = []
    for case in cases:
        events = []
        for row in focus.loc[focus["case"].eq(case["case"])].to_dict("records"):
            target = f"Q={int(row['fixed_order_quantity'])}" if row["policy"] == "fixed" else f"S={int(row['order_up_to'])}"
            arrival = f"về d_{int(row['arrival_day'])}" if row["order_quantity"] else "không có đơn mới"
            events.append(f"<li><b>{escape(LABELS[row['policy']])}, d_{int(row['origin_day'])}</b>: "
                          f"IP={int(row['on_hand'])}+{int(row['on_order_before'])}={int(row['inventory_position_before'])}; "
                          f"r/s={int(row['reorder_point'])}; {target}; đặt {int(row['order_quantity'])}, {arrival}. "
                          f"{escape(row['reason'])}</li>")
        outcomes = []
        for row in summaries:
            if row["case"] != case["case"]:
                continue
            rate = row["unit_fill_rate"]
            fill = "không xác định (không nhu cầu)" if rate is None else f"{rate:.2%}"
            outcomes.append(f"<p><b>{escape(LABELS[row['policy']])}</b>: "
                            f"đáp ứng {row['total_fulfilled']}/{row['total_demand']}, fill rate {fill}, "
                            f"trạng thái {escape(row['status'])}; chi phí {row['decision_and_future_total_cost']:.6f} USD.</p>")
        sections.append(f"<section><h2>{escape(case['case'])} · {escape(case['id'])}</h2>"
                        f"<p>Trung bình train 56 ngày: {case['train_mean']:.6f} đơn vị/ngày. "
                        f"Tồn đầu giả định {case['on_hand']}; hàng đang về {escape(str(case['pending_orders']))}.</p>"
                        f"<img src='{escape(case['case'])}.png' alt='Tồn, nhu cầu và đơn đặt theo ngày của ba chính sách'>"
                        + "".join(outcomes) + "<h3>Quyết định đầu tiên có đặt hàng (hoặc quyết định đầu nếu không đặt)</h3><ul>"
                        + "".join(events) + "</ul></section>")
    text = ("<!doctype html><html lang='vi'><meta charset='utf-8'><title>Kiểm tra tồn kho tuần 8</title>"
            "<style>body{font:16px/1.55 'Segoe UI',sans-serif;max-width:1500px;margin:32px auto;padding:0 20px;color:#20252b}"
            "img{width:100%;height:auto}section{margin:40px 0}h1,h2,h3{font-weight:600}li{margin:10px 0}</style>"
            "<h1>Kiểm tra ba chuỗi trước khi ghép demo</h1>"
            "<p>Ba trường hợp chẩn đoán chọn bằng train, không phải nhóm đại diện hay cấu hình tối ưu. "
            "Cùng tham số nhưng mức đáp ứng thực tế có thể khác. Chi phí mô hình theo giả định, không phải tổng chi phí doanh nghiệp.</p>"
            "<p>Đối chiếu số học tự động đạt không có nghĩa chính sách đã tốt về nghiệp vụ; "
            "cần xem hình và nhật ký, giữ cả trường hợp không đạt hoặc không có nhu cầu.</p>"
            "<p><a href='daily.csv'>Nhật ký đầy đủ</a> · <a href='decisions.csv'>Các quyết định</a> · "
            "<a href='focus_decisions.csv'>Các quyết định tính tay</a> · <a href='ledger_checks.csv'>Kiểm tra bảo toàn</a></p>"
            + "".join(sections) + "</html>")
    (output / "report.html").write_text(text, encoding="utf-8")


def run_review(config_path=DEFAULT_CONFIG, output_root=OUTPUT_ROOT):
    with Path(config_path).open("rb") as stream:
        raw = tomllib.load(stream)
    bundle_dir = REPO_ROOT / raw["source"]["bundle"]
    bundle = load_bundle(bundle_dir)
    if sha256(LONG_PATH) != bundle.manifest["input_sha256"]:
        raise ValueError("Review data checksum differs from the confirmed bundle")
    split = SplitConfig(**bundle.manifest["split"])
    config = PlanningConfig(**raw["policy"])
    settings = raw["review"]
    _integer(settings["origin_day"], "origin_day", minimum=1)
    _integer(settings["simulation_days"], "simulation_days", minimum=1)
    _integer(settings["initial_cover_days"], "initial_cover_days", minimum=1)
    _nonnegative_finite(settings["initial_safety_multiplier"], "initial_safety_multiplier")
    if (settings["origin_day"] not in bundle.manifest["supported_origins"]
            or settings["origin_day"] + settings["simulation_days"] > split.valid_end):
        raise ValueError("Review must use a supported origin and end within validation")
    long = pd.read_parquet(LONG_PATH, columns=["id", "store_id", "d", "date", "sales", "sell_price"])
    cases = select_review_cases(long, split, config.history_days)
    costs, service = load_inventory_cost_config(), load_service_config()
    output = Path(output_root) / uuid4().hex
    output.mkdir(parents=True, exist_ok=False)
    ledgers, decisions, audits, focus_events, summaries = [], [], [], [], []
    for case in cases:
        data = long.loc[long["id"].eq(case["id"])]
        _, stats = fit_historical_ss(data, split, series_id=case["id"], origin_day=split.train_end,
                                     lead_time_days=config.lead_time_days, config=config.historical_config())
        stock = math.ceil(stats["mean_daily_demand"] * (config.lead_time_days + settings["initial_cover_days"])
                          + settings["initial_safety_multiplier"] * stats["std_lead_demand"])
        pending_quantity = math.ceil(stats["mean_daily_demand"] * config.lead_time_days)
        pending = [(settings["origin_day"] + 2, pending_quantity)] if pending_quantity else []
        case.update(on_hand=stock, pending_orders=pending, initial_statistics=stats)
        planner = InventoryPlanner(bundle, data, series_id=case["id"], origin_day=settings["origin_day"], config=config)
        result = simulate_plan(planner, data, on_hand=stock, pending_orders=pending, simulation_days=settings["simulation_days"],
                               unit_value=m5_price_at_origin(data, series_id=case["id"], origin_day=split.train_end),
                               cost_config=costs, target_fill_rate=service.primary_target)
        checks, focus = audit_replay(result, origin_day=settings["origin_day"], on_hand=stock,
                                     pending_orders=pending, lead_time_days=config.lead_time_days)
        ledgers.append(result.daily.assign(case=case["case"]))
        decisions.append(result.decisions.assign(case=case["case"]))
        audits.append(checks.assign(case=case["case"]))
        focus_events.append(focus.assign(case=case["case"]))
        summaries.extend({**row, "case": case["case"], "id": case["id"]} for row in result.summaries)
        plot_review(result, case, output / f"{case['case']}.png", origin_day=settings["origin_day"], lead_time_days=config.lead_time_days)
    focus = pd.DataFrame.from_records([row for frame in focus_events for row in frame.to_dict("records")])
    for name, frames in (("daily.csv", ledgers), ("decisions.csv", decisions), ("ledger_checks.csv", audits)):
        combined = pd.DataFrame.from_records([row for frame in frames for row in frame.to_dict("records")])
        combined.to_csv(output / name, index=False)
    focus.to_csv(output / "focus_decisions.csv", index=False)
    (output / "summary.json").write_text(json.dumps(summaries, indent=2, allow_nan=False), encoding="utf-8")
    write_report(output, cases, summaries, focus)
    for relative in ("src/simulation/inventory_review.py", "src/simulation/run_inventory_review.py",
                     "src/simulation/planning.py", "src/simulation/historical_policy.py"):
        path = output / "snapshot" / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPO_ROOT / relative, path)
    path = output / "snapshot" / "configs" / "inventory_review.toml"
    path.parent.mkdir(parents=True)
    shutil.copyfile(config_path, path)
    info = {"schema_version": 1, "status": "FINISHED", "run_id": output.name, "cases": cases,
            "review": settings, "policy_config": asdict(config), "cost_config": asdict(costs),
            "target_fill_rate": service.primary_target, "price_origin_day": split.train_end,
            "source_bundle": str(bundle_dir.relative_to(REPO_ROOT)), "source_manifest_sha256": sha256(bundle_dir / "manifest.json"),
            "input_sha256": bundle.manifest["input_sha256"], "model_trained": False, "test_evaluated": False,
            "selection": "WI_1 min, TX_2 lower median, CA_3 max mean of last history_days in train; ties id",
            "arithmetic_audit": "passed", "visual_review": "pending_manual_inspection",
            "artifact_sha256": {path.name: sha256(path) for path in output.iterdir() if path.is_file()},
            "snapshot_sha256": {path.relative_to(output).as_posix(): sha256(path)
                                for path in (output / "snapshot").rglob("*") if path.is_file()}}
    (output / "run_info.json").write_text(json.dumps(info, indent=2, allow_nan=False), encoding="utf-8")
    print(f"Output directory: {output}")
    for case in cases:
        print(f"{case['case']}: {case['id']}; train_mean={case['train_mean']:.6f}; on_hand={case['on_hand']}; pending={case['pending_orders']}")
        for row in summaries:
            if row["case"] == case["case"]:
                print(f"  {row['policy']}: fulfilled={row['total_fulfilled']}/{row['total_demand']}; status={row['status']}")
    print(f"Arithmetic audit: {sum(len(frame) for frame in audits)} daily rows passed; focus decisions={len(focus)}")
    print("Open report.html to inspect all three PNGs and decisions. Arithmetic checks do not replace visual review.")
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    args = parser.parse_args()
    run_review(args.config)


if __name__ == "__main__":
    main()
