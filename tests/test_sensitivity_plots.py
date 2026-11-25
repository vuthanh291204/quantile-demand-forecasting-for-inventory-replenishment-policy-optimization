"""Cohort, null-ratio, source-integrity and export checks for week 9 figures."""

import json
from dataclasses import asdict

import pandas as pd
import pytest

from src.forecast.demo_artifacts import sha256
from src.simulation import run_sensitivity_plots as exporter
from src.simulation.sensitivity import scenario_grid
from src.simulation.sensitivity_plan import load_sensitivity_config
from src.simulation.sensitivity_plots import (
    build_plot_tables,
    load_plot_inputs,
    validate_plot_inputs,
)
from src.simulation.service_matching import POLICIES, summarize_matches


@pytest.fixture
def inputs():
    config = load_sensitivity_config()
    scenarios = scenario_grid(config)
    choices, statuses, costs, coverage = [], [], [], []
    for scenario in scenarios.to_dict("records"):
        for tolerance in config.tolerances:
            rows, states = [], []
            for sid in ("a", "b", "zero"):
                demand = 0 if sid == "zero" else 100
                matched = demand > 0 and (sid == "a" or scenario["lead_time_days"] < 14 and scenario["target_fill_rate"] < 0.98)
                status = "no_demand" if not demand else "matched" if matched else "unmatched_target"
                state = {**scenario, "matching_tolerance": tolerance, "id": sid,
                         "total_demand": demand, "match_status": status,
                         "attained_gap_percentage_points": 0.0 if matched else None}
                states.append(state)
                for i, policy in enumerate(POLICIES):
                    fulfilled = min(100, round(100 * scenario["target_fill_rate"]) + scenario["lead_time_days"] // 7)
                    stock_days, orders = (12 + (900 if sid == "b" else 0)) * (i+1), 3-i
                    holding = stock_days * (2 * scenario["annual_holding_rate"] / 365)
                    ordering = orders * scenario["fixed_order_cost"]
                    rows.append({**state, "policy": policy, "candidate_id": policy if matched else None,
                                 "total_fulfilled": fulfilled if matched else None,
                                 "unit_fill_rate": fulfilled / demand if matched else None,
                                 "unit_value": 2 if matched else None, "n_orders": orders if matched else None,
                                 "closing_stock_unit_days": stock_days if matched else None,
                                 "holding_cost": holding if matched else None,
                                 "ordering_cost": ordering if matched else None,
                                 "total_cost": holding + ordering if matched else None})
            frame, state = pd.DataFrame(rows), pd.DataFrame(states)
            summary = summarize_matches(frame, state)
            metadata = {**scenario, "matching_tolerance": tolerance, "population": "matched_cohort"}
            costs.extend({**metadata, **r} for r in summary["costs"])
            coverage.extend({**scenario, "matching_tolerance": tolerance, "match_status": name,
                             "n_series": n} for name, n in summary["statuses"].items())
            choices.extend(rows)
            statuses.extend(states)
    protocol = {"sensitivity": asdict(config), "base_scenario_id": "scenario_010",
                "split": {"train_end": 1605, "valid_end": 1773},
                "costs": {"holding": {"days_per_year": 365, "annual_holding_rate": 0.2}},
                "service": {"primary_target": 0.95},
                "scope": "retrospective_validation_matching_not_a_policy_recommendation", "test_evaluated": False}
    return pd.DataFrame(choices), pd.DataFrame(statuses), scenarios, protocol, pd.DataFrame(costs), pd.DataFrame(coverage)


def test_curve_intersection_prevents_changing_series_population(inputs):
    choices, statuses, scenarios, protocol, *_ = inputs
    tables = build_plot_tables(choices, statuses, scenarios, protocol)
    points = tables["plot_points.csv"]
    lead = points.loc[points.family.eq("lead_time") & points.fixed_order_cost.eq(0) & points.target_fill_rate.eq(0.95)]
    assert lead.n_series.eq(1).all()
    ids = tables["plot_cohorts.csv"].loc[tables["plot_cohorts.csv"].panel.isin(lead.panel), "id"]
    assert set(ids) == {"a"}
    # The independently declared unit-days of a are 12/24/36; b must not enter
    # the shorter-lead means just because b is feasible at those points.
    for row in lead.to_dict("records"):
        i = POLICIES.index(row["policy"])
        assert row["mean_total_cost"] == 12 * (i+1) * (2 * 0.2 / 365)
    holding = points.loc[points.family.eq("holding_rate") & points.lead_time_days.eq(3) & points.fixed_order_cost.eq(0)]
    assert holding.n_series.eq(2).all()


def test_zero_reference_cost_is_undefined_ratio_and_empty_intersection_is_not_zero(inputs):
    choices, statuses, scenarios, protocol, *_ = inputs
    choices = choices.copy()
    historical = choices.policy.eq("historical") & choices.match_status.eq("matched")
    choices.loc[historical, ["total_cost", "holding_cost", "ordering_cost", "n_orders", "closing_stock_unit_days"]] = 0
    # Remove a at L14; lead-time curves then have no common matched series.
    later = choices.lead_time_days.eq(14)
    choices.loc[later, "match_status"] = "unmatched_target"
    states = statuses.copy()
    states.loc[states.lead_time_days.eq(14), "match_status"] = "unmatched_target"
    tables = build_plot_tables(choices, states, scenarios, protocol)
    assert tables["grid_overview.csv"].quantile_vs_historical_percent.isna().all()
    lead = tables["plot_points.csv"].loc[tables["plot_points.csv"].family.eq("lead_time")]
    assert lead.n_series.eq(0).all() and lead.mean_total_cost.isna().all()


def test_cost_dependent_coverage_cannot_silently_be_collapsed(inputs):
    choices, statuses, scenarios, protocol, *_ = inputs
    states = statuses.copy()
    states.loc[states.scenario_id.eq("scenario_000") & states.id.eq("a"), "match_status"] = "unmatched_target"
    with pytest.raises(ValueError, match="cannot collapse"):
        build_plot_tables(choices, states, scenarios, protocol)


@pytest.mark.parametrize("corruption", ["summary", "cost", "key", "service"])
def test_semantic_inconsistency_rejected_even_before_plotting(inputs, corruption):
    choices, statuses, scenarios, protocol, costs, coverage = inputs
    choices, costs = choices.copy(), costs.copy()
    if corruption == "summary":
        costs.loc[0, "mean_total_cost"] += 1
    elif corruption == "cost":
        choices.loc[0, "holding_cost"] += 1
    elif corruption == "key":
        choices = choices.iloc[1:]
    else:
        choices.loc[0, "unit_fill_rate"] = 0.01
    with pytest.raises(ValueError):
        validate_plot_inputs(choices, statuses, scenarios, protocol, costs, coverage)


def save_source(inputs, root):
    choices, statuses, scenarios, protocol, costs, coverage = inputs
    source = root / ("b" * 32)
    source.mkdir(parents=True)
    for lead in protocol["sensitivity"]["lead_time_days"]:
        folder = source / f"lead_{lead:02d}"
        folder.mkdir()
        choices.loc[choices.lead_time_days.eq(lead)].to_parquet(folder / "matched_candidates.parquet", index=False)
        statuses.loc[statuses.lead_time_days.eq(lead)].to_parquet(folder / "cohort_status.parquet", index=False)
    for name, frame in (("scenarios.csv", scenarios), ("cost_summary.csv", costs), ("coverage.csv", coverage)):
        frame.to_csv(source / name, index=False)
    (source / "protocol.json").write_text(json.dumps(protocol), encoding="utf-8")
    info = {"status": "FINISHED", "run_id": source.name, "base_reproduced": True, "test_evaluated": False,
            "artifact_sha256": {p.relative_to(source).as_posix(): sha256(p) for p in source.rglob("*") if p.is_file()}}
    (source / "run_info.json").write_text(json.dumps(info), encoding="utf-8")
    return source


def test_loader_verifies_archived_bytes_and_never_accepts_tampered_source(inputs, tmp_path):
    source = save_source(inputs, tmp_path)
    info, *_ = load_plot_inputs(source)
    assert info["status"] == "FINISHED"
    (source / "coverage.csv").write_text("tampered", encoding="utf-8")
    with pytest.raises(ValueError, match="checksum"):
        load_plot_inputs(source)


def test_export_creates_all_figures_and_traceable_html_without_training(inputs, tmp_path, monkeypatch):
    source = save_source(inputs, tmp_path / "source")
    config = tmp_path / "plots.toml"
    config.write_text(f'[source]\nrun_id = "{source.name}"\n', encoding="utf-8")
    monkeypatch.setattr(exporter, "SOURCE_ROOT", source.parent)
    def forbidden(*args, **kwargs):
        raise AssertionError("Plot export must not run experiments or open a GUI")
    for name in ("mlflow.start_run", "matplotlib.pyplot.show", "src.simulation.inventory.simulate_inventory",
                 "src.forecast.cumulative_quantiles.fit_cumulative_quantiles"):
        monkeypatch.setattr(name, forbidden)
    original = {p.relative_to(source): sha256(p) for p in source.rglob("*") if p.is_file()}
    output = exporter.run_plots(config, tmp_path / "output")
    info = json.loads((output / "run_info.json").read_text(encoding="utf-8"))
    assert info["status"] == "FINISHED" and info["human_visual_confirmation"] == "pending"
    assert len(list(output.glob("*.png"))) == len(list(output.glob("*.svg"))) == 8
    assert info["table_rows"]["grid_overview.csv"] == 81
    assert info["table_rows"]["plot_points.csv"] == 324
    html = (output / "report.html").read_text(encoding="utf-8")
    assert html.count("<img ") == 8 and "chưa xác định" in html
    for name, digest in info["artifact_sha256"].items():
        assert sha256(output / name) == digest
    assert all(sha256(source / name) == digest for name, digest in original.items())
    for svg in output.glob("*.svg"):
        assert "<dc:date>" not in svg.read_text(encoding="utf-8")
