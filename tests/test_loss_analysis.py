"""Independent accounting oracles and checks of saved, causal decisions."""

import json

import numpy as np
import pandas as pd
import pytest

from src.forecast.demo_artifacts import sha256
from src.simulation import run_loss_analysis as runner
from src.simulation.holding_cost import HoldingCostConfig
from src.simulation.inventory import simulate_inventory
from src.simulation.loss_analysis import (
    FIELDS,
    inspect_case,
    paired_decomposition,
    select_diagnostic_cases,
    summarize_decomposition,
)
from src.simulation.metrics import InventoryCostConfig, evaluate_inventory
from src.simulation.policies import FixedReorderPolicy, SSPolicy


@pytest.fixture
def saved_case():
    costs = InventoryCostConfig(HoldingCostConfig(.2, 365), .1)
    choices, ledgers = [], []
    policies = {"quantile": SSPolicy(6, 12), "historical": SSPolicy(4, 10), "fixed": FixedReorderPolicy(4, 6)}
    for policy, rule in policies.items():
        ledger = simulate_inventory([1] * 5, initial_stock=7, lead_time_days=2, start_day=5, policy=rule).daily
        ledger = ledger.assign(id="a", policy=policy, candidate_id=policy + "_1", is_closed=False,
                               reorder_point=rule.reorder_point,
                               action_level=6 if policy == "fixed" else rule.order_up_to,
                               date=pd.date_range("2015-01-01", periods=5))
        summary = evaluate_inventory(ledger, unit_value=10, cost_config=costs, target_fill_rate=.95).summary
        record = {field: None for field in FIELDS}
        record.update({k: v for k, v in summary.items() if k in FIELDS})
        record.update(id="a", policy=policy, candidate_id=policy + "_1", initial_stock=7,
                      order_cover_days=1, quantile=.95 if policy == "quantile" else None,
                      forecast_scale=1.0 if policy == "quantile" else None, history_days=28,
                      safety_multiplier=1., scenario_id="scenario_000", match_status="matched",
                      matching_tolerance=0., lead_time_days=2, annual_holding_rate=.2,
                      fixed_order_cost=.1, target_fill_rate=.95)
        choices.append(record)
        ledgers.append(ledger)
    forecasts = pd.DataFrame([{"id": "a", "origin_day": d, "end_day": d+p, "period_days": p,
                               "fit_end_day": 4, "q95_sum": 6. if p == 2 else 12.}
                              for d in range(5, 10) for p in (2, 3)])
    protocol = {"split": {"train_end": 4, "valid_end": 9}, "costs": {"holding": {"days_per_year": 365}}}
    return pd.DataFrame(choices), pd.concat(ledgers, ignore_index=True), forecasts, protocol


def archive_summary(choices):
    """Hand-derived costs: q stocks 6,5,10,9,8; baselines 6,5,4,3,8."""
    params = choices.iloc[0][["scenario_id", "lead_time_days", "annual_holding_rate", "fixed_order_cost", "target_fill_rate"]].to_dict()
    return pd.DataFrame([{**params, "population": "matched_cohort", "matching_tolerance": 0.,
                          "baseline_policy": b, "n_series": 1, "quantile_cheaper": 0, "equal_cost": 0,
                          "quantile_more_expensive": 1, "sum_cost_change_usd": 24/365,
                          "relative_sum_cost_change": (24/365)/(52/365 + .1)} for b in ("fixed", "historical")])


def case_from(choices):
    pairs = paired_decomposition(choices, 365)
    return {"case_name": "example", **pairs.loc[pairs.baseline_policy.eq("historical")].iloc[0].to_dict()}


def test_hand_accounting_and_archived_summary(saved_case):
    choices, *_ = saved_case
    pairs = paired_decomposition(choices, 365)
    assert pairs.q_closing_stock_unit_days.tolist() == [38, 38]
    assert pairs.b_closing_stock_unit_days.tolist() == [26, 26]
    assert pairs.holding_change_usd.tolist() == pytest.approx([24/365] * 2)
    assert pairs.ordering_change_usd.eq(0).all()
    assert pairs.accounting_driver.eq("higher_holding").all()
    summary, drivers = summarize_decomposition(pairs, archive_summary(choices))
    assert summary.n_more_expensive.tolist() == [1, 1]
    assert drivers.n_costlier_series.sum() == 2


@pytest.mark.parametrize("q_h,b_h,q_n,b_n,fee,driver", [
    (100, 200, 10, 1, 1., "ordering_exceeds_holding_savings"),
    (200, 100, 1, 10, .01, "holding_exceeds_order_savings"),
    (200, 100, 10, 1, 1., "both_components_higher"),
    (100, 100, 10, 1, 1., "higher_ordering"),
    (100, 200, 10, 1, 0., "not_costlier"),
])
def test_separate_stock_and_order_effects(saved_case, q_h, b_h, q_n, b_n, fee, driver):
    choices = saved_case[0].copy()
    for policy in ("quantile", "fixed", "historical"):
        h, n = (q_h, q_n) if policy == "quantile" else (b_h, b_n)
        mask = choices.policy.eq(policy)
        choices.loc[mask, ["closing_stock_unit_days", "n_orders", "holding_cost", "ordering_cost", "total_cost"]] = [
            h, n, h*2/365, n*fee, h*2/365+n*fee]
    choices["fixed_order_cost"] = fee
    pairs = paired_decomposition(choices, 365)
    assert pairs.cost_change_usd.tolist() == pytest.approx([(q_h-b_h)*2/365 + (q_n-b_n)*fee]*2)
    assert pairs.accounting_driver.eq(driver).all()


def test_reject_cost_corruption_and_unequal_primary_service(saved_case):
    choices = saved_case[0].copy()
    choices.loc[choices.policy.eq("quantile"), "total_cost"] += 1
    with pytest.raises(ValueError, match="Cost decomposition"):
        paired_decomposition(choices, 365)
    choices = saved_case[0].copy()
    choices.loc[choices.policy.eq("fixed"), "total_fulfilled"] -= 1
    with pytest.raises(ValueError, match="exactly equal"):
        paired_decomposition(choices, 365)
    # Secondary tolerance is not represented as exactly equal service.
    choices["matching_tolerance"] = .005
    assert len(paired_decomposition(choices, 365)) == 2


def test_empty_cohort_and_zero_cost_denominator_remain_undefined(saved_case):
    choices = saved_case[0]
    pairs = paired_decomposition(choices, 365)
    empty = archive_summary(choices)
    empty[["n_series", "quantile_more_expensive"]] = 0
    empty[["sum_cost_change_usd", "relative_sum_cost_change"]] = np.nan
    summary, _ = summarize_decomposition(pairs.iloc[0:0], empty)
    assert summary.n_series.eq(0).all()
    assert summary.cost_change_usd.isna().all()
    zero = pairs.copy()
    zero["b_total_cost"] = 0.
    archived = archive_summary(choices)
    archived["relative_sum_cost_change"] = np.nan
    summary, _ = summarize_decomposition(zero, archived)
    assert summary.relative_cost_change.isna().all()
    archived["quantile_more_expensive"] = 0
    with pytest.raises(ValueError, match="counts"):
        summarize_decomposition(pairs, archived)


def test_case_selection_is_explicit_posthoc_deterministic_and_can_skip(saved_case):
    pairs = paired_decomposition(saved_case[0], 365)
    second = pairs.assign(id="z")
    rule = {"name": "largest", "scenario_id": "scenario_000", "baseline": "historical", "direction": "more_expensive"}
    chosen, skipped = select_diagnostic_cases(pd.concat([second, pairs]), [rule])
    assert chosen.id.tolist() == ["a"] and skipped == []
    assert chosen.selection_rule.str.startswith("posthoc").all()
    missing, skipped = select_diagnostic_cases(pairs, [{**rule, "direction": "cheaper"}])
    assert missing.empty and len(skipped) == 1
    with pytest.raises(ValueError, match="Unknown scenario"):
        select_diagnostic_cases(pairs, [{**rule, "scenario_id": "absent"}])
    with pytest.raises(ValueError, match="unique safe"):
        select_diagnostic_cases(pairs, [{**rule, "name": "../unsafe"}])


def test_saved_decision_and_future_sum_boundaries_have_hand_oracles(saved_case):
    choices, daily, forecasts, protocol = saved_case
    paired, diagnostics, explanation = inspect_case(case_from(choices), daily, forecasts, protocol)
    assert paired.q_closing_stock.tolist() == [6, 5, 10, 9, 8]
    assert paired.b_closing_stock.tolist() == [6, 5, 4, 3, 8]
    assert explanation["decision_day"] == 5
    assert explanation["inventory_position_before_order"] == 6
    assert explanation["s"] == 6 and explanation["S"] == 12
    assert explanation["order_quantity"] == 6 and explanation["arrival_day"] == 7
    assert explanation["n_unscored_future_totals"] == 5
    assert explanation["case_uses_validation_outcomes"] is True
    assert explanation["test_labels_used"] is False
    assert diagnostics.loc[diagnostics.label_available_in_validation & diagnostics.period_days.eq(2), "actual_future_sum"].tolist() == [2, 2, 2]
    assert diagnostics.loc[diagnostics.label_available_in_validation & diagnostics.period_days.eq(3), "actual_future_sum"].tolist() == [3, 3]
    assert diagnostics.loc[~diagnostics.label_available_in_validation, "actual_future_sum"].isna().all()


@pytest.mark.parametrize("corruption", ["fit", "threshold", "rule", "missing_day"])
def test_saved_case_rejects_wrong_cutoff_threshold_order_rule_and_missing_day(saved_case, corruption):
    choices, daily, forecasts, protocol = saved_case
    if corruption == "fit":
        forecasts.loc[0, "fit_end_day"] = 6
    elif corruption == "threshold":
        forecasts.loc[0, "q95_sum"] = 7.
    elif corruption == "rule":
        daily.loc[daily.policy.eq("quantile"), "reorder_point"] = 0
    else:
        daily = daily.drop(index=0)
    with pytest.raises(ValueError):
        inspect_case(case_from(choices), daily, forecasts, protocol)


def test_export_only_reads_saved_paths_and_preserves_sources(saved_case, tmp_path, monkeypatch):
    choices, daily, forecasts, protocol = saved_case
    source_id, plot_id = "a"*32, "b"*32
    source = tmp_path / "week9_sensitivity" / source_id
    plot = tmp_path / "week9_sensitivity_plots" / plot_id
    (source / "lead_02").mkdir(parents=True)
    plot.mkdir(parents=True)
    daily.to_parquet(source / "lead_02/selected_daily.parquet", index=False)
    forecasts.to_parquet(source / "lead_02/cumulative_forecasts.parquet", index=False)
    archive_summary(choices).to_csv(source / "paired_summary.csv", index=False)
    pd.DataFrame({"match_status": ["matched", "unmatched_service", "no_demand"], "n_series": [1, 2, 1]}).to_csv(source / "coverage.csv", index=False)
    source_files = {p.relative_to(source).as_posix(): sha256(p) for p in source.rglob("*") if p.is_file()}
    info = {"artifact_sha256": source_files}
    (source / "run_info.json").write_text(json.dumps(info), encoding="utf-8")
    (plot / "report.html").write_text("saved plot", encoding="utf-8")
    plot_info = {"status": "FINISHED", "source_run": source_id, "artifact_sha256": {"report.html": sha256(plot / "report.html")}}
    (plot / "run_info.json").write_text(json.dumps(plot_info), encoding="utf-8")
    config = tmp_path / "cases.toml"
    config.write_text(f'''[sources]
sensitivity_run = "{source_id}"
plot_run = "{plot_id}"
[[cases]]
name = "example"
scenario_id = "scenario_000"
baseline = "historical"
direction = "more_expensive"
''', encoding="utf-8")
    monkeypatch.setattr(runner, "SIMULATION_ROOT", tmp_path)
    monkeypatch.setattr(runner, "load_plot_inputs", lambda _: (info, protocol, choices, None, pd.DataFrame({"scenario_id": ["scenario_000"]})))

    def forbid(*args, **kwargs):
        pytest.fail("Diagnostic exporter must not fit, simulate or open a new MLflow run")

    import lightgbm
    import mlflow

    from src.simulation import inventory

    monkeypatch.setattr(inventory, "simulate_inventory", forbid)
    monkeypatch.setattr(lightgbm.LGBMRegressor, "fit", forbid)
    monkeypatch.setattr(mlflow, "start_run", forbid)
    output = runner.run_analysis(config, tmp_path / "exports")
    receipt = json.loads((output / "run_info.json").read_text(encoding="utf-8"))
    assert receipt["status"] == "FINISHED" and receipt["n_pairs"] == 2 and receipt["n_cases"] == 1
    assert receipt["test_evaluated"] is False
    assert all(sha256(output / n) == digest for n, digest in receipt["artifact_sha256"].items())
    assert all(sha256(source / n) == digest for n, digest in source_files.items())
    assert (output / "example.png").stat().st_size > 10000
    assert (output / "example.svg").stat().st_size > 10000
    assert "unmatched_service" in (output / "coverage.csv").read_text(encoding="utf-8")
    with (plot / "report.html").open("a", encoding="utf-8") as stream:
        stream.write("corrupted")
    with pytest.raises(ValueError, match="checksum/path mismatch"):
        runner.run_analysis(config, tmp_path / "exports")
