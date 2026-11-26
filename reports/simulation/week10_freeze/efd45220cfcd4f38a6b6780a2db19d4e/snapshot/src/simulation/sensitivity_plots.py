"""Validated, common-cohort tables and static figures for week 9 item 3."""

from __future__ import annotations

import hashlib
import json
import math
from html import escape
from itertools import product
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import TwoSlopeNorm

from src.simulation.run_sensitivity import verify_saved_sensitivity_run
from src.simulation.service_matching import (
    POLICIES,
    matching_fraction,
    summarize_matches,
)

LABELS = {"fixed": "Ngưỡng cố định", "historical": "Thống kê lịch sử", "quantile": "Phân vị tổng LightGBM"}
COLORS = {"fixed": "#315c84", "historical": "#a55f29", "quantile": "#14766e"}
MARKERS = {"fixed": "o", "historical": "s", "quantile": "^"}
STATUS_LABELS = {"matched": "Ghép đúng", "unmatched_target": "Chưa đủ cách đạt mục tiêu",
                 "unmatched_service": "Chưa có mức đáp ứng chung", "no_demand": "Không có nhu cầu"}
SPECS = {
    "holding_rate": ("annual_holding_rate", "lead_time_days", "fixed_order_cost", "Tỷ lệ lưu kho (%/năm)"),
    "order_fee": ("fixed_order_cost", "lead_time_days", "target_fill_rate", "Phí đặt (USD/lần/SKU–cửa hàng)"),
    "lead_time": ("lead_time_days", "fixed_order_cost", "target_fill_rate", "Thời gian chờ (ngày lịch)"),
    "service_target": ("target_fill_rate", "lead_time_days", "fixed_order_cost", "Mục tiêu đáp ứng theo lượng (%)"),
}


def cohort_digest(ids):
    return hashlib.sha256(json.dumps(sorted(ids)).encode()).hexdigest()


def validate_plot_inputs(choices, statuses, scenarios, protocol, cost_summary, coverage):
    """Check complete keys, service/count/cost semantics and archived aggregates."""
    config = protocol["sensitivity"]
    tuples = set(product(config["lead_time_days"], config["annual_holding_rates"],
                         config["fixed_order_costs"], config["target_fill_rates"]))
    columns = ["lead_time_days", "annual_holding_rate", "fixed_order_cost", "target_fill_rate"]
    if scenarios.scenario_id.duplicated().any() or len(scenarios) != len(tuples) or set(
            scenarios[columns].itertuples(index=False, name=None)) != tuples:
        raise ValueError("Scenarios must cover the full declared operational grid")
    ids = sorted(statuses.id.unique())
    tol = config["tolerances"]
    keys = ["scenario_id", "matching_tolerance", "id"]
    expected = pd.MultiIndex.from_product([scenarios.scenario_id, tol, ids], names=keys)
    actual = pd.MultiIndex.from_frame(statuses[keys])
    if actual.has_duplicates or not actual.sort_values().equals(expected.sort_values()):
        raise ValueError("Missing or duplicate scenario/tolerance/series statuses")
    selected_keys = pd.MultiIndex.from_frame(choices[[*keys, "policy"]])
    expected_selected = pd.MultiIndex.from_tuples([(*k, p) for k in expected for p in POLICIES],
                                                 names=[*keys, "policy"])
    if selected_keys.has_duplicates or not selected_keys.sort_values().equals(expected_selected.sort_values()):
        raise ValueError("Every scenario/tolerance must retain all three policies and every series")
    if not statuses.match_status.isin(STATUS_LABELS).all():
        raise ValueError("Unknown cohort status")
    check = choices.merge(statuses[keys + ["match_status", "total_demand"]], on=keys,
                           suffixes=("", "_status"), validate="many_to_one")
    if (not check.match_status.eq(check.match_status_status).all()
            or not check.total_demand.eq(check.total_demand_status).all()):
        raise ValueError("Choices must agree with their cohort status and demand")
    metadata = choices.merge(scenarios, on="scenario_id", suffixes=("", "_scenario"), validate="many_to_one")
    if any(not metadata[c].eq(metadata[c + "_scenario"]).all() for c in columns):
        raise ValueError("Choice metadata disagrees with scenario parameters")
    absent = choices.loc[choices.match_status.ne("matched")]
    if absent[["candidate_id", "total_cost", "unit_fill_rate"]].notna().any().any():
        raise ValueError("Unmatched cost/service must remain undefined")
    if not statuses.loc[statuses.match_status.eq("no_demand"), "total_demand"].eq(0).all():
        raise ValueError("No-demand status requires zero total demand")
    matched = choices.loc[choices.match_status.eq("matched")]
    numeric = ["total_demand", "total_fulfilled", "unit_fill_rate", "unit_value", "total_cost",
               "holding_cost", "ordering_cost", "closing_stock_unit_days", "n_orders"]
    if not np.isfinite(matched[numeric].to_numpy(float)).all():
        raise ValueError("Matched results must have finite quantities, rates and costs")
    if ((matched.total_demand <= 0).any() or (matched.total_fulfilled > matched.total_demand).any()
            or (matched[numeric] < 0).any().any()
            or not np.array_equal(matched.total_fulfilled / matched.total_demand, matched.unit_fill_rate)):
        raise ValueError("Invalid demand denominator or attained fill rate")
    holding = (matched.closing_stock_unit_days
               * (matched.unit_value * matched.annual_holding_rate / protocol["costs"]["holding"]["days_per_year"]))
    ordering = matched.n_orders * matched.fixed_order_cost
    if any(not np.allclose(matched[name], value, rtol=1e-12, atol=1e-12) for name, value in (
            ("holding_cost", holding), ("ordering_cost", ordering), ("total_cost", holding + ordering))):
        raise ValueError("Scenario costs disagree with their operational assumptions")
    grouped = matched.groupby(keys).agg(demand=("total_demand", "first"), lo=("total_fulfilled", "min"),
                                        hi=("total_fulfilled", "max"), target=("target_fill_rate", "first"))
    for (_, tolerance, _), row in grouped.iterrows():
        if (row.lo < math.ceil(matching_fraction(row.target, "target", positive=True) * int(row.demand))
                or row.hi - row.lo > math.floor(matching_fraction(tolerance, "tolerance") * int(row.demand))):
            raise ValueError("Matched choices violate their target or tolerance")
    # Check source summaries independently from the plot-specific cohort selection.
    for (sid, tolerance), state in statuses.groupby(["scenario_id", "matching_tolerance"], sort=True):
        selected = choices.loc[choices.scenario_id.eq(sid) & choices.matching_tolerance.eq(tolerance)]
        summary = summarize_matches(selected, state)
        archived = cost_summary.loc[cost_summary.scenario_id.eq(sid)
                                    & cost_summary.matching_tolerance.eq(tolerance)
                                    & cost_summary.population.eq("matched_cohort")].set_index("policy")
        if set(archived.index) != set(POLICIES):
            raise ValueError("Missing archived cost aggregate")
        for record in summary["costs"]:
            for name in ("n_series", "mean_total_cost", "sum_total_cost", "macro_unit_fill_rate", "pooled_unit_fill_rate"):
                value = record[name]
                saved = archived.loc[record["policy"], name]
                if not (pd.isna(saved) if value is None else np.isclose(saved, value, rtol=1e-12, atol=1e-12)):
                    raise ValueError("Archived cost/service summary differs from selected paths")
        archived_status = coverage.loc[coverage.scenario_id.eq(sid)
                                       & coverage.matching_tolerance.eq(tolerance)].set_index("match_status")
        if set(archived_status.index) != set(STATUS_LABELS) or any(
                archived_status.loc[name, "n_series"] != value for name, value in summary["statuses"].items()):
            raise ValueError("Archived cohort coverage differs from series statuses")


def load_plot_inputs(directory):
    directory = Path(directory)
    info = verify_saved_sensitivity_run(directory)
    protocol = json.loads((directory / "protocol.json").read_text(encoding="utf-8"))
    if protocol.get("test_evaluated") is not False or protocol.get("scope") != "retrospective_validation_matching_not_a_policy_recommendation":
        raise ValueError("Plot only the declared retrospective validation comparison")
    choices = pd.concat([pd.read_parquet(directory / f"lead_{lead:02d}/matched_candidates.parquet")
                         for lead in protocol["sensitivity"]["lead_time_days"]], ignore_index=True)
    statuses = pd.concat([pd.read_parquet(directory / f"lead_{lead:02d}/cohort_status.parquet")
                          for lead in protocol["sensitivity"]["lead_time_days"]], ignore_index=True)
    tables = {name: pd.read_csv(directory / name, float_precision="round_trip") for name in (
        "scenarios.csv", "cost_summary.csv", "coverage.csv")}
    validate_plot_inputs(choices, statuses, tables["scenarios.csv"], protocol, tables["cost_summary.csv"], tables["coverage.csv"])
    return info, protocol, choices, statuses, tables["scenarios.csv"]


def build_plot_tables(choices, statuses, scenarios, protocol):
    """Intersect IDs across x values in each panel before computing any curves."""
    exact = choices.loc[choices.matching_tolerance.eq(0)].copy()
    state = statuses.loc[statuses.matching_tolerance.eq(0)].copy()
    base = scenarios.set_index("scenario_id").loc[protocol["base_scenario_id"]]
    points, members, panels = [], [], []
    for family, (axis, row_name, col_name, _) in SPECS.items():
        fixed = "target_fill_rate" if family == "holding_rate" else "annual_holding_rate"
        slices = scenarios.loc[scenarios[fixed].eq(base[fixed])]
        for index, ((row_value, col_value), block) in enumerate(slices.groupby([row_name, col_name], sort=True)):
            panel = f"{family}_{index:02d}"
            sets = [set(state.loc[state.scenario_id.eq(sid) & state.match_status.eq("matched"), "id"])
                    for sid in block.scenario_id]
            ids = set.intersection(*sets)
            digest = cohort_digest(ids)
            panels.append({"family": family, "panel": panel, "row_name": row_name, "column_name": col_name,
                           "row_value": row_value, "column_value": col_value, "n_series": len(ids),
                           "cohort_sha256": digest})
            members.extend({"family": family, "panel": panel, "id": sid} for sid in sorted(ids))
            for scenario in block.sort_values(axis).to_dict("records"):
                for policy in POLICIES:
                    selected = exact.loc[exact.scenario_id.eq(scenario["scenario_id"])
                                         & exact.policy.eq(policy) & exact.id.isin(ids)]
                    n = len(selected)
                    demand, fulfilled = selected.total_demand.sum(), selected.total_fulfilled.sum()
                    points.append({**scenario, "family": family, "panel": panel, "axis_parameter": axis,
                                   "axis_value": scenario[axis], "policy": policy, "n_series": n,
                                   "cohort_sha256": digest, "mean_total_cost": selected.total_cost.mean() if n else None,
                                   "macro_unit_fill_rate": selected.unit_fill_rate.mean() if n else None,
                                   "pooled_unit_fill_rate": fulfilled / demand if demand else None})
    overview = []
    for scenario in scenarios.to_dict("records"):
        selected = exact.loc[exact.scenario_id.eq(scenario["scenario_id"]) & exact.match_status.eq("matched")]
        ids = set(selected.id)
        costs = {policy: selected.loc[selected.policy.eq(policy), "total_cost"].sum() if ids else None for policy in POLICIES}
        denominator = costs["historical"]
        overview.append({**scenario, "n_series": len(ids), "cohort_sha256": cohort_digest(ids),
                         **{f"sum_cost_{p}": value for p, value in costs.items()},
                         "quantile_vs_historical_percent": 100 * (costs["quantile"] / denominator - 1) if denominator else None})
    # Coverage is cost-independent; verify ID/status equality before collapsing costs.
    coverage = []
    for (lead, target), block in scenarios.groupby(["lead_time_days", "target_fill_rate"], sort=True):
        for tolerance in sorted(statuses.matching_tolerance.unique()):
            slices = [statuses.loc[statuses.scenario_id.eq(sid) & statuses.matching_tolerance.eq(tolerance)]
                      .set_index("id").match_status.sort_index() for sid in block.scenario_id]
            if any(not slices[0].equals(other) for other in slices[1:]):
                raise ValueError("Cost assumptions changed service-window coverage; cannot collapse coverage panels")
            coverage.extend({"lead_time_days": lead, "target_fill_rate": target, "matching_tolerance": tolerance,
                             "match_status": name, "n_series": int(slices[0].eq(name).sum()),
                             "n_series_total": len(slices[0])} for name in STATUS_LABELS)
    return {"plot_points.csv": pd.DataFrame(points), "plot_panels.csv": pd.DataFrame(panels),
            "plot_cohorts.csv": pd.DataFrame(members, columns=["family", "panel", "id"]),
            "grid_overview.csv": pd.DataFrame(overview), "plot_coverage.csv": pd.DataFrame(coverage)}


def _value(name, value):
    if name == "annual_holding_rate":
        return f"Lưu kho={100 * value:g}%/năm"
    if name == "target_fill_rate":
        return f"Mục tiêu={100 * value:g}%"
    if name == "lead_time_days":
        return f"L={value:g} ngày"
    return f"Phí đặt={value:g} USD"


def _save(fig, directory, name):
    for suffix in ("png", "svg"):
        metadata = {"Software": "inventory-sensitivity-plots"} if suffix == "png" else {"Date": None, "Creator": "inventory-sensitivity-plots"}
        fig.savefig(directory / f"{name}.{suffix}", dpi=165, metadata=metadata)
    plt.close(fig)


def plot_sensitivity(tables, protocol, directory, source_run):
    """Eight publication-style figures; no learning, simulation or policy choice."""
    directory = Path(directory)
    points, panels = tables["plot_points.csv"], tables["plot_panels.csv"]
    days = protocol["split"]["valid_end"] - protocol["split"]["train_end"]
    caption = (f"Nguồn: {source_run}; validation d_{protocol['split']['train_end']+1}–d_{protocol['split']['valid_end']}.\n"
               "Tham số vận hành là giả định; đối chiếu hậu kiểm. Mỗi khung giữ giao chuỗi qua các điểm trên trục x.")
    figures = []
    with plt.rc_context({"font.family": "DejaVu Sans", "font.size": 9, "svg.hashsalt": source_run}):
        for family, (axis, row_name, col_name, xlabel) in SPECS.items():
            block = points.loc[points.family.eq(family)]
            panel_info = panels.loc[panels.family.eq(family)]
            rows, cols = sorted(panel_info.row_value.unique()), sorted(panel_info.column_value.unique())
            metrics = ["cost"] + (["service"] if family in ("lead_time", "service_target") else [])
            for metric in metrics:
                fig, axes = plt.subplots(len(rows), len(cols), figsize=(14.4, 11.4), squeeze=False)
                fig.subplots_adjust(left=.085, right=.985, top=.855, bottom=.16, hspace=.48, wspace=.28)
                handles = []
                for ri, row in enumerate(rows):
                    for ci, col in enumerate(cols):
                        ax = axes[ri, ci]
                        meta = panel_info.loc[panel_info.row_value.eq(row) & panel_info.column_value.eq(col)].iloc[0]
                        data = block.loc[block.panel.eq(meta.panel)]
                        ax.set_title(f"{_value(row_name, row)}; {_value(col_name, col)}\nCùng {meta.n_series} chuỗi", fontsize=10)
                        if meta.n_series == 0:
                            ax.text(.5, .5, "Không có nhóm chuỗi chung", ha="center", va="center", transform=ax.transAxes)
                            ax.set_xticks([])
                            ax.set_yticks([])
                            continue
                        if metric == "cost":
                            handles = []
                            for policy in POLICIES:
                                line = data.loc[data.policy.eq(policy)].sort_values("axis_value")
                                x = line.axis_value * (100 if axis in ("annual_holding_rate", "target_fill_rate") else 1)
                                handle, = ax.plot(x, line.mean_total_cost, marker=MARKERS[policy], color=COLORS[policy],
                                                  label=LABELS[policy], linewidth=1.7, markersize=4)
                                handles.append(handle)
                            maximum = data.mean_total_cost.max()
                            ax.set_ylim(0, maximum * 1.08 if maximum > 0 else 1)
                        else:
                            spread = data.groupby("scenario_id").macro_unit_fill_rate.agg(["min", "max"])
                            if (spread["max"] - spread["min"]).gt(1e-12).any():
                                raise ValueError("Exact matched policies disagree on attained service")
                            line = data.loc[data.policy.eq("fixed")].sort_values("axis_value")
                            x = line.axis_value * (100 if axis == "target_fill_rate" else 1)
                            actual, = ax.plot(x, 100 * line.macro_unit_fill_rate, "o-", color="#315c84", label="Đạt thực tế (ba cách bằng nhau)")
                            target, = ax.plot(x, 100 * line.target_fill_rate, "--", color="#777777", label="Mục tiêu")
                            handles = [actual, target]
                            ax.set_ylim(88, 100.5)
                        ticks = sorted(data.axis_value.unique())
                        ticks = [v * (100 if axis in ("annual_holding_rate", "target_fill_rate") else 1) for v in ticks]
                        ax.set_xticks(ticks)
                        ax.grid(axis="both", alpha=.2)
                title = ("Chi phí theo " if metric == "cost" else "Mức đáp ứng thực tế theo ") + {
                    "holding_rate": "tỷ lệ lưu kho", "order_fee": "phí đặt hàng", "lead_time": "thời gian chờ",
                    "service_target": "mục tiêu đáp ứng",
                }[family]
                fixed = "target_fill_rate" if family == "holding_rate" else "annual_holding_rate"
                fixed_value = protocol["service"]["primary_target"] if fixed == "target_fill_rate" else protocol["costs"]["holding"]["annual_holding_rate"]
                fig.suptitle(title, fontsize=16, y=.985)
                fig.text(.5, .948, _value(fixed, fixed_value) + "; ghép đúng mức đáp ứng trong mỗi kịch bản", ha="center", fontsize=11)
                if handles:
                    fig.legend(handles=handles, loc="upper center", bbox_to_anchor=(.5, .925), ncols=len(handles), frameon=False)
                fig.supxlabel(xlabel, y=.105)
                fig.supylabel(f"Chi phí TB (USD/chuỗi/{days} ngày)" if metric == "cost" else "Lượng đáp ứng / nhu cầu (%), TB đều qua chuỗi", x=.015)
                note = caption
                if family in ("lead_time", "service_target"):
                    note += "\nMức đáp ứng có thể đổi giữa các điểm x. Đổi L cũng đổi tồn đầu theo cùng quy tắc train."
                else:
                    note += "\nLát cắt giữ mục tiêu cơ sở khi đổi lưu kho; giữ tỷ lệ lưu kho cơ sở khi đổi phí đặt."
                fig.text(.5, .025, note, ha="center", va="bottom", fontsize=8)
                name = f"{metric}_by_{family}"
                _save(fig, directory, name)
                figures.append({"name": name, "title": title})
        grid = tables["grid_overview.csv"]
        leads, targets = sorted(grid.lead_time_days.unique()), sorted(grid.target_fill_rate.unique())
        rates, fees = sorted(grid.annual_holding_rate.unique()), sorted(grid.fixed_order_cost.unique())
        finite = grid.quantile_vs_historical_percent.dropna().abs()
        limit = max(1.0, float(finite.max())) if len(finite) else 1.0
        norm = TwoSlopeNorm(vmin=-limit, vcenter=0, vmax=limit)
        cmap = plt.get_cmap("RdBu_r").with_extremes(bad="#eeeeee")
        fig, axes = plt.subplots(len(leads), len(targets), figsize=(14.4, 11.4), squeeze=False)
        fig.subplots_adjust(left=.08, right=.86, top=.89, bottom=.16, hspace=.48, wspace=.3)
        for ri, lead in enumerate(leads):
            for ci, target in enumerate(targets):
                ax = axes[ri, ci]
                block = grid.loc[grid.lead_time_days.eq(lead) & grid.target_fill_rate.eq(target)]
                matrix = block.pivot(index="annual_holding_rate", columns="fixed_order_cost", values="quantile_vs_historical_percent").reindex(index=rates, columns=fees)
                image = ax.imshow(np.ma.masked_invalid(matrix.to_numpy(float)), cmap=cmap, norm=norm, aspect="auto")
                for r, rate in enumerate(rates):
                    for c, fee in enumerate(fees):
                        value = matrix.loc[rate, fee]
                        if pd.isna(value):
                            text = "Không xác định"
                        elif 0 < abs(value) < .005:
                            text = ("-" if value < 0 else "+") + "<0.01%"
                        else:
                            text = f"{value:+.{2 if 0 < abs(value) < .1 else 1}f}%"
                        ax.text(c, r, text, ha="center", va="center", fontsize=9,
                                color="white" if pd.notna(value) and abs(value) > limit * .65 else "#222222")
                ns = sorted(block.n_series.unique())
                ax.set_title(f"L={lead} ngày; mục tiêu {target:.0%}\nn riêng trong ô: " + "/".join(map(str, ns)), fontsize=10)
                ax.set_xticks(range(len(fees)), [f"{fee:g}" for fee in fees])
                ax.set_yticks(range(len(rates)), [f"{100*rate:g}" for rate in rates])
        cax = fig.add_axes([.89, .25, .018, .52])
        fig.colorbar(image, cax=cax, label="(Tổng chi phí phân vị / lịch sử − 1) × 100 (%)")
        fig.suptitle(f"Toàn bộ {len(grid)} kịch bản: chênh chi phí phân vị so với lịch sử", fontsize=15, y=.98)
        fig.supxlabel("Phí đặt (USD/lần/SKU–cửa hàng)", y=.11)
        fig.supylabel("Tỷ lệ lưu kho (%/năm)", x=.015)
        fig.text(.5, .025, caption.split("\n")[0] + "\nTham số vận hành là giả định; đối chiếu hậu kiểm validation.\n"
                 "Số dương: phân vị đắt hơn; số âm: rẻ hơn. Mỗi ô so trên nhóm ghép đúng riêng; xem cả độ bao phủ.\n"
                 "Tỷ lệ không xác định khi chi phí lịch sử bằng 0 hoặc không có nhóm ghép; không gán 0%.", ha="center", fontsize=8)
        _save(fig, directory, "cost_gap_all_scenarios")
        figures.append({"name": "cost_gap_all_scenarios", "title": f"Chênh chi phí trong đủ {len(grid)} kịch bản"})
        coverage = tables["plot_coverage.csv"]
        labels = [(lead, target) for lead in leads for target in targets]
        x = np.arange(len(labels))
        fig, axes = plt.subplots(1, 2, figsize=(15.5, 6.4))
        fig.subplots_adjust(left=.055, right=.985, top=.78, bottom=.24, wspace=.22)
        bottom = np.zeros(len(x))
        for status, color in zip(STATUS_LABELS, ("#14766e", "#ba884b", "#879bb0", "#d0d0d0")):
            values = [int(coverage.loc[coverage.lead_time_days.eq(l) & coverage.target_fill_rate.eq(t)
                                     & coverage.matching_tolerance.eq(0) & coverage.match_status.eq(status), "n_series"].iloc[0]) for l, t in labels]
            axes[0].bar(x, values, bottom=bottom, color=color, label=STATUS_LABELS[status])
            bottom += values
        axes[0].set_title(f"Trên {int(max(bottom))} chuỗi: đủ mọi trạng thái, dung sai 0")
        for i, tolerance in enumerate(sorted(coverage.matching_tolerance.unique())):
            values = [int(coverage.loc[coverage.lead_time_days.eq(l) & coverage.target_fill_rate.eq(t)
                                     & coverage.matching_tolerance.eq(tolerance) & coverage.match_status.eq("matched"), "n_series"].iloc[0]) for l, t in labels]
            bars = axes[1].bar(x + (i - .5) * .36, values, width=.34,
                               color=("#315c84", "#b6c4d0")[i], label="Ghép đúng" if tolerance == 0 else f"Chênh tối đa {100*tolerance:g} điểm %")
            axes[1].bar_label(bars, fontsize=7, padding=2)
        axes[1].set_title("Số chuỗi ghép được: đúng và dung sai bổ sung")
        for ax in axes:
            ax.set_xticks(x, [f"L={l}\n{t:.0%}" for l, t in labels], fontsize=8)
            ax.set_xlabel("Thời gian chờ (ngày) / mục tiêu đáp ứng (%)")
            ax.set_ylabel("Số chuỗi sản phẩm–cửa hàng")
            ax.set_ylim(0, max(bottom) * 1.12)
            ax.grid(axis="y", alpha=.2)
            ax.set_axisbelow(True)
            ax.legend(fontsize=8, loc="upper center", bbox_to_anchor=(.5, 1.28), ncols=2, frameon=False)
        fig.text(.5, .045, caption.split("\n")[0] + "\nTham số vận hành là giả định; đối chiếu hậu kiểm validation.\n"
                 "Trạng thái không đổi qua tỷ lệ lưu kho/phí đặt đã được kiểm tra trước khi gộp.\n"
                 "Dung sai có thể thêm chuỗi; không dùng chênh chi phí giữa hai nhóm làm hiệu ứng riêng của dung sai.", ha="center", fontsize=8)
        _save(fig, directory, "coverage_and_tolerance")
        figures.append({"name": "coverage_and_tolerance", "title": "Độ bao phủ so sánh và dung sai"})
    return figures


def write_plot_html(path, figures, tables, source_run, source_link):
    sections = "\n".join(f'<section><h2>{escape(f["title"])}</h2><a href="{f["name"]}.png"><img src="{f["name"]}.png" '
                           f'alt="{escape(f["title"])}"></a><p><a href="{f["name"]}.svg">SVG</a> · '
                           f'<a href="{f["name"]}.png">PNG</a></p></section>' for f in figures)
    grid = tables["grid_overview.csv"]
    display = grid[["scenario_id", "lead_time_days", "annual_holding_rate", "fixed_order_cost", "target_fill_rate",
                    "n_series", "quantile_vs_historical_percent"]].rename(columns={
        "scenario_id": "Kịch bản", "lead_time_days": "Chờ (ngày)", "annual_holding_rate": "Lưu kho (tỷ lệ/năm)",
        "fixed_order_cost": "Phí đặt (USD/lần)", "target_fill_rate": "Mục tiêu (tỷ lệ)",
        "n_series": "Chuỗi ghép đúng", "quantile_vs_historical_percent": "Chênh phân vị/lịch sử (%)"})
    html = f'''<!doctype html><html lang="vi"><meta charset="utf-8"><title>Tuần 9 — Biểu đồ độ nhạy</title>
<style>body{{font:16px/1.6 system-ui;margin:32px auto;max-width:1240px;padding:0 20px;color:#24313c}}h1{{font-size:28px}}h2{{font-size:22px}}img{{width:100%;height:auto}}section{{margin:36px 0;border-top:1px solid #ddd;padding-top:20px}}.note{{padding:16px;background:#f2f5f7}}table{{border-collapse:collapse;font-size:13px}}td,th{{padding:7px;border:1px solid #ddd;text-align:right}}.scroll{{overflow:auto}}</style>
<h1>Tuần 9, mục 3 — Biểu đồ độ nhạy</h1><p>Nguồn đã xác nhận: <code>{escape(source_run)}</code> · <a href="{escape(source_link)}">metadata nguồn</a>.</p>
<div class="note">Validation d_1606–d_1773, 168 ngày. Lưu kho, thời gian chờ, mức đáp ứng mục tiêu và phí đặt là giả định.
Chi phí chỉ gồm lưu kho và phí đặt trong mô hình, chưa phải tiết kiệm ở doanh nghiệp. Các đường chi phí dùng ghép đúng
mức đáp ứng giữa ba cách trong mỗi kịch bản. Trong từng khung, giữ giao chuỗi qua các điểm x; mức đáp ứng vẫn có thể đổi
giữa các điểm khi đổi L hoặc mục tiêu. Dùng hình mức đáp ứng đi kèm. Kết quả là hậu kiểm validation đã dùng phát triển,
không phải test độc lập hoặc quy tắc tự khuyến nghị trước kỳ. Không có khoảng tin cậy được ước lượng trong các hình này.</div>
<p>Chi phí là trung bình đều theo chuỗi. Tỷ lệ đáp ứng trên hình là trung bình đều qua chuỗi;
CSV còn lưu tỷ lệ gộp theo lượng. Ngưỡng cố định/lịch sử không có mô hình dự báo; nhánh phân vị dùng LightGBM tổng.</p>
<p>Phép ghép chọn mức đáp ứng chung nhỏ nhất đạt mục tiêu, rồi ứng viên rẻ nhất tại mức đó;
đây không phải cực tiểu chi phí trên mọi mức đáp ứng. Vì vậy không ép đường chi phí tăng theo mục tiêu.
Đọc cùng hình mức đáp ứng và số chuỗi, giữ nguyên các số quan sát được.</p>
{sections}<section><h2>Đủ {len(grid)} kịch bản</h2><p>Các ô tổng quan dùng nhóm ghép riêng của từng kịch bản; xem số chuỗi cạnh chênh chi phí.
Trống nghĩa là chưa xác định, không phải bằng 0.</p><div class="scroll">{display.to_html(index=False, float_format=lambda v: f"{v:.6g}", na_rep="Không xác định", border=0)}</div></section>
<section><h2>Dữ liệu để kiểm tra hình</h2><ul>{''.join(f'<li><a href="{name}">{name}</a></li>' for name in tables)}</ul>
<p>plot_points giữ số chưa làm tròn; plot_cohorts ghi từng định danh trong giao nhóm. Chỉ phần chữ/số trên hình được làm tròn.</p></section></html>'''
    Path(path).write_text(html, encoding="utf-8")
