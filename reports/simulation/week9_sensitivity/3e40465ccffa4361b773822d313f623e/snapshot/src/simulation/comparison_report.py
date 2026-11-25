"""Tables and HTML for confirmed matched-service validation results."""

from __future__ import annotations

import json
from html import escape
from pathlib import Path

import numpy as np
import pandas as pd

from src.forecast.demo_artifacts import sha256
from src.simulation.service_matching import (
    POLICIES,
    matching_fraction,
    summarize_matches,
)

LABELS = {"fixed": "Ngưỡng cố định", "historical": "Thống kê lịch sử (s,S)", "quantile": "Theo phân vị tổng"}
MODELS = {"fixed": "Không dùng mô hình dự báo", "historical": "Không dùng mô hình dự báo",
          "quantile": "LightGBM phân vị tổng"}
STATUS_LABELS = {"matched": "Ghép được", "unmatched_target": "Chưa đủ cách đạt mục tiêu",
                 "unmatched_service": "Chưa ghép được mức đáp ứng", "no_demand": "Không có nhu cầu"}


def verify_saved_run(directory):
    """Verify archived bytes; never require a live training/tracking service."""
    directory = Path(directory)
    info_path = directory / "run_info.json"
    info = json.loads(info_path.read_text(encoding="utf-8"))
    if (info.get("status") != "FINISHED" or info.get("run_id") != directory.name
            or info.get("test_evaluated") is not False or info.get("model_trained") is not False):
        raise ValueError("Need a FINISHED validation-only saved run")
    hashes = {**info.get("artifact_sha256", {}), **info.get("snapshot_sha256", {})}
    if not info.get("artifact_sha256"):
        raise ValueError("Source run has no artifact manifest")
    for name, digest in hashes.items():
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("Source artifact path must stay within its run directory")
        path = directory / relative
        if not path.is_file() or sha256(path) != digest:
            raise ValueError(f"Source artifact missing or checksum mismatch: {name}")
    return info


def build_comparison_tables(selected, statuses, archived_summary, protocol):
    """Recompute summaries before exporting; never merge different cohorts."""
    key = ["id", "matching_tolerance"]
    if (selected.empty or statuses.empty or statuses.duplicated(key).any()
            or selected.duplicated([*key, "policy"]).any()):
        raise ValueError("Need unique nonempty series/tolerance/policy keys")
    if set(selected["policy"]) != set(POLICIES):
        raise ValueError("Need all three policy families")
    if not statuses["match_status"].isin(STATUS_LABELS).all():
        raise ValueError("Unknown matching status")
    tolerances = sorted(statuses["matching_tolerance"].unique())
    ids = set(statuses["id"])
    expected = {(series, tolerance, family) for series in ids for tolerance in tolerances for family in POLICIES}
    if (set(selected[[*key, "policy"]].itertuples(index=False, name=None)) != expected
            or len(statuses) != len(ids) * len(tolerances) or not tolerances or tolerances[0] != 0):
        raise ValueError("Every tolerance must retain every series and policy, starting with exact")
    check = selected.merge(statuses[key + ["match_status"]], on=key, suffixes=("", "_status"), validate="many_to_one")
    if not check["match_status"].eq(check["match_status_status"]).all():
        raise ValueError("Selected candidate statuses disagree with the cohort table")
    matched = selected["match_status"].eq("matched")
    numeric = ["total_demand", "total_fulfilled", "unit_fill_rate", "total_cost", "holding_cost", "ordering_cost"]
    if not np.isfinite(selected.loc[matched, numeric].to_numpy(float)).all():
        raise ValueError("Matched rows must retain defined outcomes and costs")
    absent = selected.loc[~matched]
    if absent[["candidate_id", "total_cost", "unit_fill_rate"]].notna().any().any():
        raise ValueError("Unmatched rows cannot be presented as selected configurations")
    exact_ids = set(statuses.loc[statuses.matching_tolerance.eq(0) & statuses.match_status.eq("matched"), "id"])
    computed, costs, coverage, pairs = [], [], [], []
    n_days = protocol["split"]["valid_end"] - protocol["split"]["train_end"]
    scope = "holding_only" if protocol["costs"]["fixed_order_cost"] == 0 else "holding_plus_ordering"
    for tolerance in tolerances:
        fraction = matching_fraction(tolerance, "matching tolerance")
        choice = selected.loc[selected["matching_tolerance"].eq(tolerance)]
        status = statuses.loc[statuses["matching_tolerance"].eq(tolerance)]
        for _, group in choice.loc[choice.match_status.eq("matched")].groupby("id", sort=True):
            demand = int(group["total_demand"].iloc[0])
            counts = group["total_fulfilled"].to_numpy(float)
            target = matching_fraction(float(group["target_fill_rate"].iloc[0]), "target", positive=True)
            if (demand <= 0 or not group.total_demand.eq(demand).all() or not (counts == np.floor(counts)).all()
                    or min(counts) < target * demand or max(counts) > demand
                    or max(counts) - min(counts) > fraction * demand
                    or not np.array_equal(counts / demand, group["unit_fill_rate"].to_numpy(float))):
                raise ValueError("Matched configurations violate their target, denominator or tolerance")
        own = summarize_matches(choice, status)
        fixed = summarize_matches(choice, status, cohort=exact_ids)
        computed.append({"matching_tolerance": float(tolerance), "matched_cohort": own, "on_exact_cohort": fixed})
        populations = [("exact" if tolerance == 0 else "within_tolerance", own)]
        if tolerance != 0:
            populations.append(("within_tolerance_on_exact_cohort", fixed))
        for population, summary in populations:
            for row in summary["costs"]:
                costs.append({"population": population, "matching_tolerance": float(tolerance), **row,
                              "policy_label": LABELS[row["policy"]], "forecast_model": MODELS[row["policy"]],
                              "n_calendar_days": n_days, "currency": "USD", "cost_scope": scope,
                              "max_gap_percentage_points": summary["max_gap_percentage_points"]})
            pairs.extend({"population": population, "matching_tolerance": float(tolerance), **row}
                         for row in summary["quantile_vs_baselines"])
        coverage.extend({"matching_tolerance": float(tolerance), "status": name,
                         "status_label": STATUS_LABELS[name], "n_series": own["statuses"][name],
                         "n_series_total": len(ids)} for name in STATUS_LABELS)
    if computed != archived_summary:
        raise ValueError("Recomputed comparison summaries differ from the confirmed source")
    wide = statuses.copy()
    for family in POLICIES:
        columns = ["candidate_id", "unit_fill_rate", "total_cost", "total_fulfilled"]
        block = selected.loc[selected["policy"].eq(family), key + columns]
        wide = wide.merge(block.rename(columns={name: f"{family}_{name}" for name in columns}), on=key, validate="one_to_one")
    return {"comparison_costs.csv": pd.DataFrame(costs), "coverage.csv": pd.DataFrame(coverage),
            "paired_costs.csv": pd.DataFrame(pairs), "series_comparison.csv": wide}


def _number(value, *, percent=False, signed=False):
    if pd.isna(value):
        return "Không xác định"
    return f"{value * 100:{'+' if signed else ''}.6f}%" if percent else f"{value:.6f}"


def write_comparison_html(tables, info, path, *, review_link):
    costs, coverage, pairs = (tables[name] for name in ("comparison_costs.csv", "coverage.csv", "paired_costs.csv"))
    blocks = []
    for population, title in (("exact", "So sánh chính: cùng mức đáp ứng thực tế"),
                              ("within_tolerance", "Đối chiếu bổ sung: cho phép chênh tối đa 0,5 điểm phần trăm"),
                              ("within_tolerance_on_exact_cohort", "Đối chiếu bổ sung trên nhóm chuỗi cố định của phần chính")):
        frame = costs.loc[costs.population.eq(population)]
        if frame.empty:
            continue
        if population == "within_tolerance":
            title = f"Đối chiếu bổ sung: cho phép chênh tối đa {100 * frame.matching_tolerance.iloc[0]:g} điểm phần trăm"
        n = int(frame.n_series.iloc[0])
        display = pd.DataFrame({
            "Cách đặt hàng": frame.policy_label, "Nguồn dự báo": frame.forecast_model,
            f"Chi phí TB (USD/chuỗi/{int(frame.n_calendar_days.iloc[0])} ngày)": frame.mean_total_cost.map(_number),
            "Tổng chi phí (USD)": frame.sum_total_cost.map(_number),
            "Đáp ứng TB theo chuỗi": frame.macro_unit_fill_rate.map(lambda value: _number(value, percent=True)),
            "Đáp ứng gộp theo lượng": frame.pooled_unit_fill_rate.map(lambda value: _number(value, percent=True)),
        })
        blocks.append(f"<section><h2>{escape(title)}</h2><p>Cùng {n} chuỗi giữa ba cách; "
                      f"tổng tập con {int(frame.n_series_total.iloc[0])} chuỗi.</p><div class='scroll'>"
                      + display.to_html(index=False, escape=True, border=0) + "</div></section>")
    coverage_view = coverage[["matching_tolerance", "status_label", "n_series"]].rename(columns={
        "matching_tolerance": "Dung sai (tỷ lệ)", "status_label": "Trạng thái", "n_series": "Số chuỗi"})
    primary_pairs = pairs.loc[pairs.population.eq("exact")]
    if all(pd.notna(value) and value > 0 for value in primary_pairs["sum_cost_change_usd"]):
        finding = "Trên nhóm ghép đúng, nhánh phân vị có tổng chi phí cao hơn cả hai baseline."
    else:
        finding = "Đọc chênh lệch chi phí cùng mức đáp ứng và độ bao phủ; kết luận có điều kiện trên nhóm/lưới đang xét."
    notes = []
    for row in primary_pairs.to_dict("records"):
        difference = _number(row["relative_sum_cost_change"], percent=True, signed=True)
        notes.append(f"<li>Phân vị so với {escape(LABELS[row['baseline_policy']])}: chênh tổng chi phí {difference}; "
                     f"rẻ hơn {row['quantile_cheaper']}, bằng {row['equal_cost']}, đắt hơn {row['quantile_more_expensive']} chuỗi.</li>")
    protocol = info["source_protocol"]
    assumptions = protocol["costs"]
    body = ("<!doctype html><html lang='vi'><meta charset='utf-8'><meta name='viewport' content='width=device-width, initial-scale=1'>"
            "<title>Bảng tổng hợp tồn kho tuần 8</title><style>body{font:16px/1.55 'Segoe UI',sans-serif;"
            "max-width:1350px;margin:32px auto;padding:0 20px;color:#20252b}h1,h2{font-weight:600}"
            "section{margin:32px 0}.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%}"
            "th,td{padding:10px 12px;text-align:left;border-bottom:1px solid #d7dce1}th{background:#f3f5f7}"
            "li{margin:8px 0}.note{border-left:3px solid #2364AA;padding-left:14px}</style>"
            "<h1>So sánh ba cách đặt hàng trên validation</h1>"
            "<p class='note'>Đây là đối chiếu hậu kiểm trong lưới đã thử, chưa là khuyến nghị có thể sinh ra ở đầu kỳ "
            f"và chưa là đánh giá test độc lập. {escape(finding)}</p>"
            f"<p>Nguồn: M5, d_{protocol['split']['train_end']+1}–d_{protocol['split']['valid_end']}; "
            f"mục tiêu tối thiểu {protocol['service']['primary_target']:.0%}. "
            "Mỗi chuỗi được giữ cùng nhu cầu/trạng thái đầu/pipeline/thời gian chờ/định giá giữa ba cách.</p>"
            + "".join(blocks) + "<h2>Độ bao phủ và trường hợp không so được</h2><div class='scroll'>"
            + coverage_view.to_html(index=False, escape=True, border=0) + "</div>"
            "<p>Không có nhu cầu: fill rate không xác định. Chưa đủ đạt hoặc chưa ghép được: không gán chi phí so sánh bằng 0. "
            "Nhóm ghép có thể thiên về chuỗi dễ ghép; không đại diện cho mọi sản phẩm.</p>"
            "<h2>Đọc kết quả chính</h2><ul>" + "".join(notes) + "</ul>"
            "<p>Trung bình theo chuỗi: mỗi chuỗi có trọng số ngang nhau. Gộp theo lượng: tổng lượng đáp ứng chia tổng nhu cầu, "
            "nên chuỗi bán nhiều có ảnh hưởng lớn hơn. Không so trung bình giữa hai nhóm khác nhau như một cải thiện mô hình.</p>"
            "<h2>Giả định và phạm vi chi phí</h2>"
            f"<p>L={protocol['calibration']['lead_time_days']} ngày; lưu kho {assumptions['holding']['annual_holding_rate']:.0%}/năm, "
            f"{assumptions['holding']['days_per_year']} ngày/năm; phí đặt {assumptions['fixed_order_cost']} USD/lần. "
            f"Dùng giá bán M5 tại d_{protocol['split']['train_end']} làm giá trị hàng đại diện, không phải giá vốn. "
            + ("Chỉ tính lưu kho; " if assumptions['fixed_order_cost'] == 0 else "Gồm lưu kho và phí đặt hàng đang bật; ") +
            "chưa phải tổng chi phí kinh doanh. Doanh số đại diện nhu cầu là giả định.</p>"
            "<p>GRU hiện chỉ có phân vị ngày, chưa có phân vị tổng cho chính sách đặt hàng nên không có dòng chi phí GRU. "
            "Cố định/lịch sử không dùng mô hình dự báo; không nhân bản hai cách này thành các cặp mô hình giả.</p>"
            "<p>Nhóm chẩn đoán ba sản phẩm ở mục 4 dùng trạng thái đầu và kỳ 28 ngày riêng; "
            f"<a href='{escape(review_link, quote=True)}'>xem hình và nhật ký đã xác nhận</a>. Không gộp các ví dụ đó vào bảng so sánh chính.</p>"
            "<p><a href='comparison_costs.csv'>Bảng chi phí đầy đủ</a> · <a href='coverage.csv'>Độ bao phủ</a> · "
            "<a href='paired_costs.csv'>Đối chiếu ghép cặp</a> · <a href='series_comparison.csv'>Trạng thái từng chuỗi</a></p>"
            "<p>Bước tiếp theo là demo Streamlit tối thiểu; Mốc 2 sản phẩm chưa hoàn tất ở bảng này.</p></html>")
    Path(path).write_text(body, encoding="utf-8")
