"""Export week 6 preliminary cost tables from confirmed validation runs.

Run: python -m src.simulation.report_costs
Uses saved candidate outcomes only; does not train, simulate or evaluate test.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import replace
from html import escape
from pathlib import Path

import matplotlib
import mlflow
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

from src.data.split import REPO_ROOT
from src.forecast.inventory_validation import sha256_file
from src.simulation.metrics import ServiceConfig
from src.simulation.service_sanity import (
    CALIBRATION_ROOT,
    DEFAULT_SOURCE_RUN,
    audit_service_targets,
    load_calibration_source,
    verify_primary_selection,
)
from src.tracking import configure_tracking, load_tracking_config

DEFAULT_SANITY_RUN = "5802ea6a56ff4eecbd0e2cae9226889b"
SANITY_ROOT = REPO_ROOT / "reports" / "simulation" / "week6_service_sanity"
POLICIES = ("fixed", "historical", "quantile")
LABELS = {"fixed": "Ngưỡng cố định", "historical": "Thống kê lịch sử (s,S)", "quantile": "Dự báo phân vị"}


def load_report_inputs(calibration_dir, sanity_dir):
    candidates, primary, protocol, source_info, hashes = load_calibration_source(calibration_dir)
    sanity_dir = Path(sanity_dir)
    info = json.loads((sanity_dir / "run_info.json").read_text(encoding="utf-8"))
    if (info.get("status") != "passed" or info.get("n_violations") != 0
            or info.get("test_evaluated") is not False or info.get("primary_selection_matches") is not True
            or info.get("run_id") != sanity_dir.name
            or info.get("source_calibration_run") != source_info["run_id"]
            or info.get("source_sha256") != hashes or info.get("source_protocol") != protocol):
        raise ValueError("Sanity run must pass and refer to the exact confirmed calibration files")
    service = ServiceConfig(**protocol["service"])
    if info.get("targets") != list(service.sensitivity_targets):
        raise ValueError("Sanity targets disagree with the source protocol")
    selections = pd.read_csv(sanity_dir / "selected_by_target.csv", float_precision="round_trip")
    verify_primary_selection(selections, primary, service.primary_target)
    checks, audit = audit_service_targets(candidates, selections, service.sensitivity_targets)
    if audit["status"] != "passed":
        raise ValueError("Saved target selections fail independent minimum-cost checks")
    saved_checks = pd.read_csv(sanity_dir / "adjacent_target_checks.csv", float_precision="round_trip")
    try:
        pd.testing.assert_frame_equal(checks, saved_checks, check_dtype=False, check_exact=True)
    except AssertionError as exc:
        raise ValueError("Saved sanity checks do not match their selected policies") from exc
    provenance = {"calibration_run": source_info["run_id"], "sanity_run": info["run_id"],
                  "calibration_sha256": hashes,
                  "sanity_sha256": {name: sha256_file(sanity_dir / name) for name in
                                    ("run_info.json", "selected_by_target.csv", "adjacent_target_checks.csv")},
                  "forecast_run": source_info["forecast_run_id"]}
    return selections, protocol, source_info, audit, provenance


def _cost_summary(block, *, family, target, population, n_all):
    n = len(block)
    demand = int(block["total_demand"].sum()) if n else None
    filled = int(block["total_fulfilled"].sum()) if n else None
    record = {"policy": family, "target_fill_rate": target, "population": population,
              "n_series": n, "n_series_total": n_all, "n_calendar_days": int(block["n_calendar_days"].iloc[0]) if n else None,
              "currency": block["currency"].iloc[0] if n else None,
              "cost_scope": block["cost_scope"].iloc[0] if n else None,
              "total_demand": demand, "total_fulfilled": filled,
              "total_lost_sales": int(block["total_lost_sales"].sum()) if n else None,
              "macro_unit_fill_rate": float(block["unit_fill_rate"].mean()) if n else None,
              "pooled_unit_fill_rate": filled / demand if demand else None,
              "min_unit_fill_rate": float(block["unit_fill_rate"].min()) if n else None,
              "max_unit_fill_rate": float(block["unit_fill_rate"].max()) if n else None,
              "mean_stockout_day_rate": float(block["stockout_day_rate"].mean()) if n else None,
              "mean_n_orders": float(block["n_orders"].mean()) if n else None,
              "mean_closing_stock": float(block["closing_stock_unit_days"].sum() / block["n_calendar_days"].sum()) if n else None}
    for cost in ("holding_cost", "ordering_cost", "total_cost"):
        record["sum_" + cost] = float(block[cost].sum()) if n else None
        record["mean_" + cost] = float(block[cost].mean()) if n else None
    return record


def build_cost_tables(selections, primary_target):
    """Use matched series, not each policy's different set of successful series."""
    keys = ["id", "policy", "target_fill_rate"]
    if selections.empty or selections[keys].isna().any().any() or selections.duplicated(keys).any():
        raise ValueError("Selections must have nonempty unique series/policy/target keys")
    ids = sorted(selections["id"].unique())
    targets = sorted(selections["target_fill_rate"].unique())
    if (set(selections["policy"]) != set(POLICIES) or primary_target not in targets
            or len(selections) != len(ids) * len(POLICIES) * len(targets)):
        raise ValueError("Every series must retain all policies and targets")
    if not selections["status"].isin(("selected", "no_demand", "no_feasible_candidate")).all():
        raise ValueError("Unknown selection status")
    successes = selections["status"].eq("selected")
    successful = selections.loc[successes]
    if (successful[["unit_fill_rate", "holding_cost", "ordering_cost", "total_cost", "total_demand"]].isna().any().any()
            or (successful["unit_fill_rate"] < successful["target_fill_rate"]).any()
            or (successful["unit_fill_rate"] > 1).any() or (successful["total_demand"] <= 0).any()):
        raise ValueError("Successful selections must attain the unrounded target")
    primary = selections.loc[selections["target_fill_rate"].eq(primary_target)].copy()
    statuses = primary.pivot(index="id", columns="policy", values="status")
    common = set(statuses.index[statuses.eq("selected").all(axis=1)])
    stable_counts = successes.groupby(selections["id"]).sum()
    stable = set(stable_counts.index[stable_counts.eq(len(POLICIES) * len(targets))])
    primary["in_primary_common_cohort"] = primary["id"].isin(common)
    primary["in_all_targets_common_cohort"] = primary["id"].isin(stable)
    coverage = []
    for (target, family), block in selections.groupby(["target_fill_rate", "policy"], sort=True):
        coverage.append({"target_fill_rate": target, "policy": family, "n_series": len(block),
                         **{"n_" + name: int(block["status"].eq(name).sum()) for name in
                            ("selected", "no_feasible_candidate", "no_demand")}})
    matched = primary.loc[primary["in_primary_common_cohort"]]
    main = pd.DataFrame([_cost_summary(matched.loc[matched["policy"].eq(family)], family=family,
                         target=primary_target, population="common_feasible_all_policies_at_primary_target", n_all=len(ids))
                         for family in POLICIES])
    sensitivity = pd.DataFrame([
        _cost_summary(selections.loc[selections["id"].isin(stable) & selections["policy"].eq(family)
                                     & selections["target_fill_rate"].eq(target)], family=family, target=target,
                      population="common_feasible_all_policies_all_targets", n_all=len(ids))
        for target in targets for family in POLICIES
    ])
    pair_columns = ["id", "baseline_policy", "target_fill_rate", "baseline_cost", "quantile_cost",
                    "cost_change_usd", "relative_cost_change", "baseline_fill_rate", "quantile_fill_rate",
                    "fill_gap_percentage_points", "cost_result"]
    pairs = []
    indexed = matched.set_index(["id", "policy"])
    for series_id in sorted(common):
        q = indexed.loc[(series_id, "quantile")]
        for family in ("fixed", "historical"):
            base = indexed.loc[(series_id, family)]
            delta = float(q["total_cost"] - base["total_cost"])
            pairs.append({"id": series_id, "baseline_policy": family, "target_fill_rate": primary_target,
                          "baseline_cost": base["total_cost"], "quantile_cost": q["total_cost"],
                          "cost_change_usd": delta,
                          "relative_cost_change": delta / base["total_cost"] if base["total_cost"] > 0 else np.nan,
                          "baseline_fill_rate": base["unit_fill_rate"], "quantile_fill_rate": q["unit_fill_rate"],
                          "fill_gap_percentage_points": 100 * (q["unit_fill_rate"] - base["unit_fill_rate"]),
                          "cost_result": "cheaper" if delta < 0 else "more_expensive" if delta > 0 else "equal"})
    pairs = pd.DataFrame(pairs, columns=pair_columns)
    paired_summary = []
    for family in ("fixed", "historical"):
        block = pairs.loc[pairs["baseline_policy"].eq(family)]
        base = float(block["baseline_cost"].sum()) if len(block) else None
        delta = float(block["cost_change_usd"].sum()) if len(block) else None
        paired_summary.append({"baseline_policy": family, "n_series": len(block),
                               **{"n_quantile_" + name: int(block["cost_result"].eq(name).sum()) for name in
                                  ("cheaper", "equal", "more_expensive")},
                               "sum_cost_change_usd": delta,
                               "relative_total_cost_change": delta / base if base else None,
                               "mean_abs_fill_gap_percentage_points": float(block["fill_gap_percentage_points"].abs().mean()) if len(block) else None})
    rates = matched.pivot(index="id", columns="policy", values="unit_fill_rate")
    spread = rates.max(axis=1) - rates.min(axis=1)
    summary = {"n_series": len(ids), "primary_target": float(primary_target), "targets": [float(v) for v in targets],
               "primary_common_series": len(common), "all_targets_common_series": len(stable),
               "mean_fill_spread_percentage_points": float(100 * spread.mean()) if len(spread) else None,
               "max_fill_spread_percentage_points": float(100 * spread.max()) if len(spread) else None,
               "paired_comparisons": paired_summary,
               "comparison_scope": "same_target_not_necessarily_equal_actual_fill_rate", "test_evaluated": False}
    tables = {"costs_primary.csv": main, "coverage_by_target.csv": pd.DataFrame(coverage),
              "costs_by_target_fixed_cohort.csv": sensitivity,
              "selected_policies_primary.csv": primary.sort_values(["id", "policy"]).reset_index(drop=True),
              "paired_costs_primary.csv": pairs}
    return tables, summary


def plot_cost_tables(tables, protocol, output, source_run=""):
    """Export thesis-friendly PNG/SVG; each comparison keeps the same SKU cohort."""
    output = Path(output)
    main, sensitivity = tables["costs_primary.csv"], tables["costs_by_target_fixed_cohort.csv"]
    files = []
    split = protocol["split"]
    span = f"validation d_{split['train_end'] + 1}–d_{split['valid_end']}"
    holding = protocol["costs"]["holding"]
    caption = (f"{span}; lưu kho {holding['annual_holding_rate']:.0%}/năm; "
               f"L={protocol['calibration']['lead_time_days']} ngày; giá bán tại d_{split['train_end']} dùng làm giá trị hàng giả định.\n"
               f"Nguồn: calibration {source_run[:12]}. Tổng chi phí = lưu kho + phí đặt trong mô hình; chưa đánh giá test.")
    if main["n_series"].gt(0).all():
        fig, axes = plt.subplots(1, 2, figsize=(12, 5.5), layout="constrained")
        x, labels = np.arange(3), [LABELS[p] for p in main["policy"]]
        axes[0].bar(x, main["mean_total_cost"], color="#476c8a", width=.6)
        axes[0].bar_label(axes[0].containers[0], fmt="%.3f", padding=4)
        axes[0].set(ylabel=f"USD / chuỗi / {int(main['n_calendar_days'].iloc[0])} ngày", title="Chi phí trung bình trong mô hình")
        axes[0].set_ylim(0, main["mean_total_cost"].max() * 1.18 if main["mean_total_cost"].max() else 1)
        axes[1].scatter(x, main["macro_unit_fill_rate"], color="#476c8a", s=60, zorder=3)
        axes[1].axhline(main["target_fill_rate"].iloc[0], color="#a45342", linestyle="--", label="Mục tiêu")
        for i, value in enumerate(main["macro_unit_fill_rate"]):
            axes[1].annotate(f"{value:.2%}", (i, value), xytext=(0, 9), textcoords="offset points", ha="center")
        axes[1].yaxis.set_major_formatter(PercentFormatter(1))
        axes[1].set(ylabel="Unit fill rate, trung bình đều qua chuỗi", title="Mức đáp ứng thực tế còn khác nhau",
                    ylim=(min(main["target_fill_rate"].min(), main["macro_unit_fill_rate"].min()) - .01, 1.005))
        axes[1].legend(loc="lower right")
        for ax in axes:
            ax.set_xticks(x, labels, fontsize=9)
            ax.grid(axis="y", alpha=.2)
            ax.set_axisbelow(True)
        fig.suptitle(f"Cùng mục tiêu {main['target_fill_rate'].iloc[0]:.0%}, cùng {int(main['n_series'].iloc[0])} chuỗi khả thi")
        fig.supxlabel(caption, fontsize=8)
        for suffix in ("png", "svg"):
            path = output / f"primary_costs_and_service.{suffix}"
            fig.savefig(path, dpi=180)
            files.append(path.name)
        plt.close(fig)
    if sensitivity["n_series"].gt(0).all():
        fig, ax = plt.subplots(figsize=(9, 5.5), layout="constrained")
        for family, marker, color in zip(POLICIES, ("o", "s", "^"), ("#476c8a", "#a45342", "#617653")):
            block = sensitivity.loc[sensitivity["policy"].eq(family)].sort_values("target_fill_rate")
            ax.plot(block["target_fill_rate"], block["mean_total_cost"], marker=marker, color=color, label=LABELS[family])
        ax.set(xlabel="Mức đáp ứng mục tiêu", ylabel="Chi phí trung bình (USD / chuỗi / cả kỳ validation)",
               title=f"Giữ cùng {int(sensitivity['n_series'].iloc[0])} chuỗi khả thi ở cả ba cách và mọi mục tiêu")
        ax.set_xticks(sorted(sensitivity["target_fill_rate"].unique()))
        ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
        ax.set_ylim(bottom=0)
        ax.grid(alpha=.2)
        ax.legend()
        fig.supxlabel(caption + "\nNhóm chuỗi này có thể khác nhóm của bảng chính tại 95%.", fontsize=8)
        for suffix in ("png", "svg"):
            path = output / f"cost_by_service_target.{suffix}"
            fig.savefig(path, dpi=180)
            files.append(path.name)
        plt.close(fig)
    return files


def write_html_report(tables, summary, protocol, provenance, images, output):
    """A readable export; rounding is only for display, never for selection."""
    main = tables["costs_primary.csv"]
    display = main[["policy", "n_series", "mean_total_cost", "mean_holding_cost", "mean_ordering_cost",
                    "macro_unit_fill_rate", "pooled_unit_fill_rate", "mean_stockout_day_rate"]].copy()
    display["policy"] = display["policy"].map(LABELS)
    for column in ("macro_unit_fill_rate", "pooled_unit_fill_rate", "mean_stockout_day_rate"):
        display[column] = display[column].map(lambda value: f"{value:.2%}" if pd.notna(value) else "—")
    display.columns = ["Cách đặt hàng", "Số chuỗi chung", "Chi phí / chuỗi (USD)", "Lưu kho / chuỗi (USD)",
                       "Phí đặt / chuỗi (USD)", "Đáp ứng trung bình đều", "Đáp ứng gộp theo lượng", "Tỷ lệ ngày thiếu TB"]
    coverage = tables["coverage_by_target.csv"].copy()
    coverage["policy"] = coverage["policy"].map(LABELS)
    coverage["target_fill_rate"] = coverage["target_fill_rate"].map(lambda value: f"{value:.0%}")
    coverage.columns = ["Mục tiêu", "Cách đặt", "Tổng chuỗi", "Có cấu hình đạt", "Chưa có cấu hình đạt", "Không nhu cầu"]
    primary = summary["primary_target"]
    days = protocol["split"]["valid_end"] - protocol["split"]["train_end"]
    assumptions = protocol["costs"]
    # Describe the measured outcome, including a negative result, without a hardcoded winner.
    paired = []
    for row in summary["paired_comparisons"]:
        change = row["relative_total_cost_change"]
        relation = f"{change:+.2%}" if change is not None else "không xác định tỷ lệ (mẫu số chi phí bằng 0 hoặc nhóm rỗng)"
        paired.append(f"<li>So với {LABELS[row['baseline_policy']]}: chênh chi phí tổng của phân vị {relation}; "
                      f"rẻ hơn ở {row['n_quantile_cheaper']} chuỗi, bằng ở {row['n_quantile_equal']}, "
                      f"đắt hơn ở {row['n_quantile_more_expensive']}. Đây là so sánh ghép cặp ở cùng mục tiêu.</li>")
    changes = [row["relative_total_cost_change"] for row in summary["paired_comparisons"]]
    interpretation = ("Kết quả sơ bộ này chưa cho thấy cách phân vị rẻ hơn hai cách đối chiếu trên nhóm chung."
                      if all(change is not None and change > 0 for change in changes) else
                      "Đây là kết quả mô tả trong lưới đang thử, chưa phải kết luận ngoài mẫu.")
    spread = summary["mean_fill_spread_percentage_points"]
    spread_text = f"{spread:.2f}" if spread is not None else "không xác định"
    figures = "".join(f'<figure><img src="{escape(name)}" alt="{escape(name)}"></figure>'
                      for name in images if name.endswith("svg"))
    links = "".join(f'<li><a href="{name}">{name}</a></li>' for name in tables)
    html = f"""<!doctype html><html lang="vi"><meta charset="utf-8"><title>Tuần 6 — Chi phí tồn kho sơ bộ</title>
<style>body{{font-family:Arial,sans-serif;max-width:1200px;margin:32px auto;padding:0 20px;line-height:1.6;color:#202830}}
table{{border-collapse:collapse;width:100%;font-size:14px}}th,td{{padding:9px;border-bottom:1px solid #ccd2d8;text-align:right}}
th:first-child,td:first-child{{text-align:left}}img{{width:100%}}figure{{margin:24px 0}}small{{color:#465464}}</style>
<h1>Tuần 6 — Bảng chi phí sơ bộ</h1>
<p>Validation d_{protocol['split']['train_end']+1}–d_{protocol['split']['valid_end']}, {days} ngày,
{summary['n_series']} chuỗi sản phẩm–cửa hàng. Mỗi cách chọn cấu hình có chi phí nhỏ nhất trong lưới đã khai báo,
đạt ít nhất {primary:.0%} lượng hàng được đáp ứng. <strong>Chưa đánh giá test tồn kho.</strong></p>
<h2>Ba cách trên cùng nhóm {summary['primary_common_series']} chuỗi khả thi</h2>
<p>Chi phí là USD cho <strong>cả kỳ {days} ngày</strong>, lấy trung bình đều qua chuỗi.
Không trộn nhóm thành công riêng của từng cách. Bảng giữ số chưa làm tròn trong CSV.</p>
{display.to_html(index=False, border=0, float_format=lambda x: f'{x:.6f}', na_rep='—')}
<p>Đáp ứng trung bình đều = trung bình tỷ lệ từng chuỗi. Đáp ứng gộp theo lượng = tổng hàng đáp ứng / tổng nhu cầu;
chuỗi bán nhiều có trọng số cao hơn. Ngày thiếu = có nhu cầu không được đáp ứng, chia số ngày mở cửa;
không phải tỷ lệ lượng hàng thiếu và không phải số ngày tồn cuối bằng 0.</p>
<h2>Diễn giải ghép cặp</h2><p>{interpretation}</p><ul>{''.join(paired)}</ul>
<p>Cùng vượt ngưỡng {primary:.0%} chưa bảo đảm mức đáp ứng thực tế bằng nhau. Chênh giữa mức cao nhất và thấp nhất
trong mỗi chuỗi trung bình {spread_text}
điểm phần trăm. Chưa được dùng bảng này làm kết luận cuối cho câu hỏi nghiên cứu.</p>
{figures}
<h2>Giữ cả những trường hợp chưa đạt</h2>{coverage.to_html(index=False, border=0)}
<p>Không có ứng viên đạt: giữ trạng thái và chi phí null. Không nhu cầu: mức đáp ứng/đạt mục tiêu null;
chi phí ứng viên rẻ nhất vẫn được giữ trong bảng từng chuỗi, nhưng loại khỏi nhóm so sánh chính.
Đường chi phí theo mục tiêu dùng cố định {summary['all_targets_common_series']} chuỗi khả thi ở cả ba cách và mọi mục tiêu,
để thay đổi mẫu không tạo xu hướng giả.</p>
<h2>Các giả định và giới hạn</h2><ul>
<li>Tỷ lệ lưu kho {assumptions['holding']['annual_holding_rate']:.0%}/năm, {assumptions['holding']['days_per_year']} ngày/năm;
giá bán M5 tại d_{protocol['split']['train_end']} được giữ làm giá trị hàng thay thế, không phải giá mua thực tế.</li>
<li>L = {protocol['calibration']['lead_time_days']} ngày; tồn đầu từ train, cùng tồn đầu mỗi chuỗi giữa mọi cấu hình, không có đơn đầu kỳ.</li>
<li>Phí đặt {assumptions['fixed_order_cost']} USD/lần. Giá trị 0 nghĩa là chưa mô hình hóa phí đặt.
Tổng hiện chỉ gồm lưu kho và phí đặt đang bật, không gồm mua hàng, lợi nhuận hay phạt thiếu hàng.</li>
<li>Lưu kho tính trên tồn cuối từng ngày trong kỳ, không tính hàng đang về.
Chưa có khoản điều chỉnh giá trị tồn hoặc hàng đang về tại cuối kỳ mô phỏng.</li>
<li>Doanh số đại diện nhu cầu; thiếu hàng là bán mất, không nợ lại. Giả định quan sát đầy đủ nhu cầu quá khứ.
Ngày 25/12 đóng cửa; đơn vẫn có thể về và chi phí giữ hàng vẫn phát sinh.</li>
<li>Tập con đã chọn với thông tin toàn giai đoạn, nên kết luận có điều kiện trên tập này.
Validation dùng cả chọn cấu hình lẫn báo kết quả; chỉ tối ưu trong lưới, chưa là kiểm định ngoài mẫu.</li>
<li>Cần kiểm tra mức đáp ứng thực tế gần nhau, đánh giá test với cấu hình đóng băng và độ nhạy chi phí/L ở các tuần sau.
Phân vị tổng được học trực tiếp, không cộng các phân vị ngày; sửa đảo thứ tự chưa bảo đảm hiệu chỉnh xác suất.</li></ul>
<h2>Dữ liệu để kiểm tra và đưa vào báo cáo</h2><ul>{links}<li><a href="run_info.json">Nguồn, checksum và giả định</a></li></ul>
<small>Calibration: {escape(provenance['calibration_run'])}; sanity: {escape(provenance['sanity_run'])}.
Các hình PNG/SVG và CSV là bản xuất để dùng trong báo cáo; không có kiểm định ý nghĩa thống kê.</small></html>"""
    (Path(output) / "report.html").write_text(html, encoding="utf-8")


def run_report(calibration_run=DEFAULT_SOURCE_RUN, sanity_run=DEFAULT_SANITY_RUN):
    for value in (calibration_run, sanity_run):
        if len(value) != 32 or any(c not in "0123456789abcdef" for c in value):
            raise ValueError("Run ids must contain 32 lowercase hexadecimal characters")
    selections, protocol, source, audit, provenance = load_report_inputs(
        CALIBRATION_ROOT / calibration_run, SANITY_ROOT / sanity_run,
    )
    tables, summary = build_cost_tables(selections, source["primary_target"])
    cfg = replace(load_tracking_config(), experiment_name="week6-inventory-preliminary-report")
    client, experiment_id = configure_tracking(cfg)
    with mlflow.start_run(experiment_id=experiment_id, run_name="validation-preliminary-cost-report",
                          tags={"stage": "inventory_preliminary_report", "test_evaluated": "false",
                                "source_calibration_run": calibration_run, "source_sanity_run": sanity_run}) as run:
        output = REPO_ROOT / "reports" / "simulation" / "week6_cost_report" / run.info.run_id
        output.mkdir(parents=True, exist_ok=False)
        for name, table in tables.items():
            table.to_csv(output / name, index=False)
        images = plot_cost_tables(tables, protocol, output, calibration_run)
        write_html_report(tables, summary, protocol, provenance, images, output)
        info = {"status": "complete", "run_id": run.info.run_id, **summary,
                "provenance": provenance, "source_protocol": protocol, "service_sanity": audit,
                "table_rows": {name: len(table) for name, table in tables.items()}, "figures": images}
        (output / "run_info.json").write_text(json.dumps(info, indent=2, allow_nan=False), encoding="utf-8")
        mlflow.log_params({"calibration_run": calibration_run, "sanity_run": sanity_run,
                           "cost_scope": tables["costs_primary.csv"]["cost_scope"].dropna().iloc[0]
                           if summary["primary_common_series"] else "no_common_cohort"})
        mlflow.log_metrics({"primary_common_series": summary["primary_common_series"],
                            "all_targets_common_series": summary["all_targets_common_series"]})
        for path in output.iterdir():
            mlflow.log_artifact(str(path))
        mlflow.log_artifact(str(REPO_ROOT / "src" / "simulation" / "report_costs.py"), artifact_path="snapshot")
        run_id = run.info.run_id
    print(f"Run ID: {run_id}; status: {client.get_run(run_id).info.status}")
    print(f"Primary target: {summary['primary_target']:.0%}; common feasible series: {summary['primary_common_series']}")
    print(f"Fixed cohort across all targets: {summary['all_targets_common_series']} series")
    for row in tables["costs_primary.csv"].itertuples():
        if pd.isna(row.mean_total_cost):
            print(f"{row.policy}: no common feasible cohort; cost and fill are undefined")
        else:
            print(f"{row.policy}: mean cost={row.mean_total_cost:.6f} USD/series/full validation; "
                  f"macro fill={row.macro_unit_fill_rate:.6%}")
    print("Cost scope and operating parameters are assumptions. Same target is not equal actual fill rate.")
    print("No training or resimulation. Test evaluated: false")
    print(f"Output directory: {output}")
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--calibration-run", default=DEFAULT_SOURCE_RUN)
    parser.add_argument("--sanity-run", default=DEFAULT_SANITY_RUN)
    args = parser.parse_args()
    run_report(args.calibration_run, args.sanity_run)


if __name__ == "__main__":
    main()
