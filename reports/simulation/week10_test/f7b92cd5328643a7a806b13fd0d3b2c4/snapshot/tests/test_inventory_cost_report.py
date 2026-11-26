"""Check matched populations, aggregation weights, missing costs and provenance."""

import json
from dataclasses import asdict
from html.parser import HTMLParser
from xml.etree import ElementTree

import numpy as np
import pandas as pd
import pytest

from src.simulation.metrics import ServiceConfig
from src.simulation.report_costs import (
    build_cost_tables,
    load_report_inputs,
    plot_cost_tables,
    write_html_report,
)
from src.simulation.service_sanity import (
    audit_service_targets,
    load_calibration_source,
    select_service_targets,
)

TARGETS = (.9, .95, .98)


@pytest.fixture
def candidates():
    """Invented candidate outcomes; numbers here are not measured M5 results."""
    rows = []
    for p, family in enumerate(("fixed", "historical", "quantile")):
        curves = {
            "a": (100, [90, 95, 99], [1+p, 2+p, 3+p]),
            "b": (1000, [900, 960+10*p if p < 2 else 1000, 960+10*p if p < 2 else 1000],
                  [100+100*p, 120+100*p, 140+100*p] if p < 2 else [10, 11, 12]),
            "limited": (100, [80, 85, 89] if p == 0 else [90, 95, 99], [1000, 2000, 3000]),
            "zero": (0, [0, 0, 0], [1, 2, 3]),
        }
        for series_id, (demand, filled, costs) in curves.items():
            for i, (units, cost) in enumerate(zip(filled, costs)):
                rows.append({"id": series_id, "policy": family, "candidate_id": f"{family}_{i}",
                             "total_demand": demand, "total_fulfilled": units, "total_lost_sales": demand-units,
                             "unit_fill_rate": units/demand if demand else np.nan,
                             "total_cost": float(cost), "holding_cost": float(cost), "ordering_cost": 0.,
                             "n_orders": i+1, "initial_stock": 0, "unit_value": 1825.,
                             "closing_stock_unit_days": cost, "n_calendar_days": 2,
                             "stockout_day_rate": .5 if units < demand else 0.,
                             "currency": "USD", "cost_scope": "holding_only"})
    return pd.DataFrame(rows)


@pytest.fixture
def selections(candidates):
    return select_service_targets(candidates, TARGETS)


@pytest.fixture
def protocol():
    return {"test_evaluated": False, "service": asdict(ServiceConfig("unit_fill_rate", .95, TARGETS)),
            "costs": {"holding": {"annual_holding_rate": .2, "days_per_year": 365}, "fixed_order_cost": 0.},
            "split": {"train_end": 10, "valid_end": 12}, "calibration": {"lead_time_days": 1}}


def test_primary_comparison_uses_same_series_and_preserves_all_statuses(selections):
    tables, summary = build_cost_tables(selections, .95)
    main = tables["costs_primary.csv"].set_index("policy")
    assert summary["primary_common_series"] == 2
    assert main["n_series"].eq(2).all()
    assert main.loc["fixed", "mean_total_cost"] == 61  # (2 + 120) / 2, exclude limited/zero.
    assert main.loc["historical", "sum_total_cost"] == 223
    assert main.loc["quantile", "mean_total_cost"] == 7.5
    primary = tables["selected_policies_primary.csv"]
    assert len(primary) == 12
    assert set(primary.loc[primary["in_primary_common_cohort"], "id"]) == {"a", "b"}
    assert primary.query("id == 'limited' and policy == 'fixed'")["total_cost"].isna().all()
    zero = primary.query("id == 'zero'")
    assert zero["unit_fill_rate"].isna().all() and zero["target_met"].isna().all()
    assert zero["total_cost"].eq(1).all()  # Recorded costs survive; excluded from service comparisons.
    coverage = tables["coverage_by_target.csv"].query("target_fill_rate == .95 and policy == 'fixed'").iloc[0]
    assert (coverage.n_selected, coverage.n_no_feasible_candidate, coverage.n_no_demand) == (2, 1, 1)


def test_sensitivity_keeps_one_cohort_instead_of_dropping_expensive_series(selections):
    tables, summary = build_cost_tables(selections, .95)
    assert summary["all_targets_common_series"] == 1  # b drops out at 98%, limited never shared.
    curve = tables["costs_by_target_fixed_cohort.csv"]
    assert curve["n_series"].eq(1).all()
    assert curve.query("policy == 'fixed'")["mean_total_cost"].tolist() == [1., 2., 3.]
    # A changing cohort would misleadingly fall from a high 90% average to 3 at 98%.
    assert tables["costs_primary.csv"].query("policy == 'fixed'")["mean_total_cost"].iloc[0] > 3


def test_macro_and_pooled_service_and_stock_cost_aggregation_are_distinct(selections):
    tables, _ = build_cost_tables(selections, .95)
    row = tables["costs_primary.csv"].query("policy == 'fixed'").iloc[0]
    assert row["macro_unit_fill_rate"] == pytest.approx((.95+.96)/2)
    assert row["pooled_unit_fill_rate"] == pytest.approx((95+960)/(100+1000))
    assert row["total_demand"] == 1100 and row["total_lost_sales"] == 45
    assert row["mean_closing_stock"] == (2+120)/(2*2)
    assert row["mean_stockout_day_rate"] == .5
    assert row["sum_ordering_cost"] == 0
    assert row["mean_total_cost"] == row["mean_holding_cost"]


def test_paired_costs_use_same_sku_and_report_actual_fill_gap(selections):
    tables, summary = build_cost_tables(selections, .95)
    pairs = tables["paired_costs_primary.csv"]
    assert len(pairs) == 4
    a = pairs.query("id == 'a' and baseline_policy == 'fixed'").iloc[0]
    b = pairs.query("id == 'b' and baseline_policy == 'fixed'").iloc[0]
    assert a["cost_change_usd"] == 2 and a["relative_cost_change"] == 1
    assert a["cost_result"] == "more_expensive"
    assert b["cost_change_usd"] == -109 and b["fill_gap_percentage_points"] == pytest.approx(4)
    fixed = summary["paired_comparisons"][0]
    assert fixed["n_quantile_cheaper"] == 1 and fixed["n_quantile_more_expensive"] == 1
    assert fixed["relative_total_cost_change"] == pytest.approx((15-122)/122)


def test_zero_baseline_cost_does_not_create_infinite_percentage(selections):
    changed = selections.copy()
    changed.loc[changed["policy"].eq("fixed"), ["total_cost", "holding_cost"]] = 0.
    tables, summary = build_cost_tables(changed, .95)
    assert tables["paired_costs_primary.csv"].query("baseline_policy == 'fixed'")["relative_cost_change"].isna().all()
    assert summary["paired_comparisons"][0]["relative_total_cost_change"] is None
    json.dumps(summary, allow_nan=False)


def test_empty_common_cohort_has_undefined_costs_and_no_empty_plots(selections, protocol, tmp_path):
    changed = selections.copy()
    mask = changed["policy"].eq("fixed") & changed["status"].eq("selected")
    changed.loc[mask, "status"] = "no_feasible_candidate"
    changed.loc[mask, ["unit_fill_rate", "total_cost", "holding_cost", "ordering_cost"]] = np.nan
    tables, summary = build_cost_tables(changed, .95)
    assert summary["primary_common_series"] == 0
    assert tables["costs_primary.csv"][["sum_total_cost", "mean_total_cost", "macro_unit_fill_rate"]].isna().all().all()
    assert tables["paired_costs_primary.csv"].empty
    assert plot_cost_tables(tables, protocol, tmp_path) == []
    json.dumps(summary, allow_nan=False)


@pytest.mark.parametrize("corruption", ["duplicate", "missing", "bad_status", "missing_rate", "below_target"])
def test_invalid_selection_table_cannot_become_a_report(selections, corruption):
    if corruption == "duplicate":
        selections = pd.concat([selections, selections.iloc[:1]])
    elif corruption == "missing":
        selections = selections.iloc[1:]
    elif corruption == "bad_status":
        selections.loc[0, "status"] = "unknown"
    else:
        selections.loc[0, "unit_fill_rate"] = np.nan if corruption == "missing_rate" else .5
    with pytest.raises(ValueError):
        build_cost_tables(selections, .95)


def test_exported_figures_and_html_have_readable_tables_and_scope(selections, protocol, tmp_path):
    tables, summary = build_cost_tables(selections, .95)
    files = plot_cost_tables(tables, protocol, tmp_path, "a"*32)
    assert len(files) == 4
    for name in files:
        assert (tmp_path / name).stat().st_size > 1000
        if name.endswith("svg"):
            ElementTree.parse(tmp_path / name)
    write_html_report(tables, summary, protocol, {"calibration_run": "a"*32, "sanity_run": "b"*32}, files, tmp_path)
    body = (tmp_path / "report.html").read_text(encoding="utf-8")
    HTMLParser().feed(body)
    assert body.count('<table') == 2 and body.count('<img') == 2
    assert "cả kỳ 2 ngày" in body and "Chưa đánh giá test tồn kho" in body
    assert "không phải giá mua thực tế" in body


@pytest.fixture
def saved_sources(tmp_path, candidates, selections, protocol):
    calibration, sanity = tmp_path / ("a"*32), tmp_path / ("b"*32)
    calibration.mkdir()
    sanity.mkdir()
    primary = selections.loc[selections["target_fill_rate"].eq(.95)]
    candidates.to_csv(calibration / "candidates_valid.csv", index=False)
    primary.to_csv(calibration / "selected_valid.csv", index=False)
    grid = candidates[["candidate_id", "policy"]].drop_duplicates()
    grid.to_csv(calibration / "candidate_grid.csv", index=False)
    source_info = {"status": "complete", "test_evaluated": False, "run_id": calibration.name,
                   "candidate_series_runs": len(candidates), "candidate_configurations": len(grid),
                   "n_series": 4, "validation_days": 2, "primary_target": .95, "forecast_run_id": "f"*32}
    for name, value in (("run_info.json", source_info), ("protocol.json", protocol)):
        (calibration / name).write_text(json.dumps(value), encoding="utf-8")
    *_, hashes = load_calibration_source(calibration)
    checks, audit = audit_service_targets(candidates, selections, TARGETS)
    selections.to_csv(sanity / "selected_by_target.csv", index=False)
    checks.to_csv(sanity / "adjacent_target_checks.csv", index=False)
    sanity_info = {**audit, "run_id": sanity.name, "test_evaluated": False, "primary_selection_matches": True,
                   "source_calibration_run": calibration.name, "source_sha256": hashes,
                   "source_protocol": protocol, "targets": list(TARGETS)}
    (sanity / "run_info.json").write_text(json.dumps(sanity_info), encoding="utf-8")
    return calibration, sanity


def test_report_links_to_exact_confirmed_source_files(saved_sources):
    selections, protocol, _, audit, provenance = load_report_inputs(*saved_sources)
    assert len(selections) == 36 and audit["status"] == "passed"
    assert provenance["calibration_run"] == "a"*32 and provenance["sanity_run"] == "b"*32
    assert len(provenance["calibration_sha256"]) == 5
    assert len(provenance["sanity_sha256"]) == 3
    assert protocol["costs"]["holding"]["annual_holding_rate"] == .2


@pytest.mark.parametrize("corruption", ["source_hash", "sanity_failed", "target_selection", "audit_file"])
def test_mismatched_or_modified_sources_are_rejected(saved_sources, corruption):
    calibration, sanity = saved_sources
    if corruption == "source_hash":
        with (calibration / "candidates_valid.csv").open("a", encoding="utf-8") as handle:
            handle.write("\n")  # Semantic table unchanged; source file checksum still must match.
    elif corruption == "sanity_failed":
        path = sanity / "run_info.json"
        raw = json.loads(path.read_text())
        raw["n_violations"] = 1
        path.write_text(json.dumps(raw))
    elif corruption == "target_selection":
        path = sanity / "selected_by_target.csv"
        table = pd.read_csv(path, float_precision="round_trip")
        table.loc[0, "total_cost"] = 9999
        table.to_csv(path, index=False)
    else:
        path = sanity / "adjacent_target_checks.csv"
        table = pd.read_csv(path, float_precision="round_trip")
        table.loc[0, "passed"] = False
        table.to_csv(path, index=False)
    with pytest.raises(ValueError):
        load_report_inputs(calibration, sanity)
