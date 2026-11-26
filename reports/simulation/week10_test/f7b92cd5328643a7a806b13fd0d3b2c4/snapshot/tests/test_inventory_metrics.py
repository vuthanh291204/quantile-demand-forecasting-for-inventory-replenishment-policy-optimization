"""Check inventory cost units, service denominators and ledger integrity."""

import json
from dataclasses import replace

import pandas as pd
import pytest

from src.simulation.holding_cost import HoldingCostConfig
from src.simulation.inventory import simulate_inventory
from src.simulation.metrics import (
    InventoryCostConfig,
    ServiceConfig,
    evaluate_inventory,
    load_inventory_cost_config,
    load_service_config,
    write_evaluation,
)
from src.simulation.policies import SSPolicy


@pytest.fixture
def sample_ledger():
    return simulate_inventory(
        [3, 4, 2, 7, 3], initial_stock=7, lead_time_days=2, start_day=5,
        policy=SSPolicy(6, 12),
    ).daily


@pytest.fixture
def costs():
    return InventoryCostConfig(HoldingCostConfig(0.20, 365), 0.0)


def score(ledger, costs, **overrides):
    options = {"unit_value": 10.0, "cost_config": costs, "target_fill_rate": 0.95}
    options.update(overrides)
    return evaluate_inventory(ledger, **options)


def test_metrics_and_holding_cost_match_hand_calculated_ledger(sample_ledger, costs):
    original = sample_ledger.copy(deep=True)
    result = score(sample_ledger.sample(frac=1, random_state=29), costs)
    s = result.summary
    # Closing stock [4,0,6,0,3] = 13 unit-days; h = USD 2/unit/year.
    assert s["closing_stock_unit_days"] == 13
    assert s["holding_cost"] == pytest.approx(26 / 365)
    assert s["ordering_cost"] == 0
    assert s["total_cost"] == pytest.approx(26 / 365)
    assert s["cost_scope"] == "holding_only"
    assert (s["total_demand"], s["total_fulfilled"], s["total_lost_sales"]) == (19, 18, 1)
    assert s["unit_fill_rate"] == pytest.approx(18 / 19)
    assert s["target_met"] is False
    assert s["stockout_days"] == 1 and s["stockout_day_rate"] == pytest.approx(1 / 5)
    assert s["n_orders"] == 3 and s["total_ordered"] == 20
    assert s["ending_stock"] == 3 and s["ending_on_order"] == 6
    assert result.daily["holding_cost"].tolist() == pytest.approx([8/365, 0, 12/365, 0, 6/365])
    pd.testing.assert_frame_equal(sample_ledger, original)
    repeated = score(result.daily, costs)
    pd.testing.assert_frame_equal(result.daily, repeated.daily)
    assert result.summary == repeated.summary


def test_positive_order_fee_charges_placements_including_orders_due_after_period(sample_ledger, costs):
    result = score(sample_ledger, replace(costs, fixed_order_cost=0.5))
    assert result.daily["ordering_cost"].tolist() == [0.5, 0, 0.5, 0.5, 0]
    assert result.summary["ordering_cost"] == 1.5
    assert result.summary["total_cost"] == pytest.approx(1.5 + 26 / 365)
    assert result.summary["cost_scope"] == "holding_plus_ordering"
    # Receiving an order placed before the evaluation period does not incur a new fee.
    receipt = simulate_inventory([1], initial_stock=0, lead_time_days=1, initial_orders={1: 3})
    assert score(receipt.daily, replace(costs, fixed_order_cost=0.5)).summary["ordering_cost"] == 0


def test_holding_charges_closed_days_but_stockout_denominator_counts_open_days(costs):
    daily = simulate_inventory(
        [2, 0, 5, 1], initial_stock=3, lead_time_days=1, order_quantities=[3, 0, 0, 0],
    ).daily.assign(date=pd.date_range("2015-12-24", periods=4), is_closed=[False, True, False, False])
    result = score(daily, costs)
    assert result.daily["closing_stock"].tolist() == [1, 4, 0, 0]
    assert result.daily["holding_cost"].iloc[1] == pytest.approx(8 / 365)
    assert result.summary["holding_cost"] == pytest.approx(10 / 365)
    assert result.summary["n_calendar_days"] == 4 and result.summary["n_open_days"] == 3
    assert result.summary["stockout_day_rate"] == pytest.approx(2 / 3)
    assert result.summary["unit_fill_rate"] == pytest.approx(6 / 8)


def test_zero_closing_stock_is_not_itself_a_stockout_and_denominators_are_distinct(costs):
    daily = simulate_inventory([0, 2, 0, 2], initial_stock=2, lead_time_days=1).daily
    result = score(daily, costs)
    assert result.daily["closing_stock"].eq(0).sum() == 3
    assert result.summary["stockout_days"] == 1
    assert result.summary["stockout_day_rate"] == pytest.approx(1 / 4)
    assert result.summary["stockout_demand_day_rate"] == pytest.approx(1 / 2)
    assert result.summary["unit_fill_rate"] == pytest.approx(1 / 2)


@pytest.mark.parametrize("all_closed", [False, True])
def test_no_demand_has_undefined_fill_rate_but_retains_cost_and_day_counts(costs, all_closed):
    daily = simulate_inventory([0, 0], initial_stock=3, lead_time_days=1).daily
    daily["is_closed"] = all_closed
    s = score(daily, costs).summary
    assert s["unit_fill_rate"] is None and s["target_met"] is None
    assert s["stockout_demand_day_rate"] is None
    if all_closed:
        assert s["stockout_day_rate"] is None
    else:
        assert s["stockout_day_rate"] == 0
    assert s["holding_cost"] == pytest.approx(12 / 365)


@pytest.mark.parametrize("demand,stock,met", [(19, 18, False), (20, 19, True), (20, 20, True)])
def test_target_attainment_is_checked_before_display_rounding(costs, demand, stock, met):
    daily = simulate_inventory([demand], initial_stock=stock, lead_time_days=1).daily
    assert score(daily, costs).summary["target_met"] is met


def test_rate_scaling_and_zero_rate_do_not_change_operational_metrics(sample_ledger, costs):
    base = score(sample_ledger, costs).summary
    doubled = score(sample_ledger, replace(costs, holding=HoldingCostConfig(0.40, 365))).summary
    zero = score(sample_ledger, replace(costs, holding=HoldingCostConfig(0, 365))).summary
    assert doubled["total_cost"] == pytest.approx(2 * base["total_cost"])
    assert zero["total_cost"] == 0
    assert base["unit_fill_rate"] == doubled["unit_fill_rate"] == zero["unit_fill_rate"]


def test_outputs_keep_undefined_metrics_as_json_null_without_overwriting(costs, tmp_path):
    result = score(simulate_inventory([0], initial_stock=3, lead_time_days=1).daily, costs)
    first = write_evaluation(result, tmp_path, {"kind": "invented"})
    second = write_evaluation(result, tmp_path, {"kind": "invented"})
    assert first != second
    text = (first / "metrics.json").read_text(encoding="utf-8")
    assert "NaN" not in text and json.loads(text)["metrics"]["unit_fill_rate"] is None
    pd.testing.assert_frame_equal(result.daily, pd.read_csv(first / "daily_costs.csv"))


@pytest.mark.parametrize(
    "problem", ["empty", "missing_column", "duplicate_day", "missing_day", "bad_balance",
                "bad_continuity", "bad_pipeline", "negative", "fractional", "boolean", "mixed_series"],
)
def test_invalid_or_mixed_ledgers_are_rejected(sample_ledger, costs, problem):
    daily = sample_ledger.copy()
    if problem == "empty":
        daily = daily.iloc[:0]
    elif problem == "missing_column":
        daily = daily.drop(columns="received")
    elif problem == "duplicate_day":
        daily = pd.concat([daily, daily.iloc[[0]]])
    elif problem == "missing_day":
        daily = daily.drop(index=1)
    elif problem == "bad_balance":
        daily.loc[0, "lost_sales"] = 1
    elif problem == "bad_continuity":
        daily.loc[1, "opening_stock"] += 1
        daily.loc[1, "available_stock"] += 1
        daily.loc[1, "closing_stock"] += 1
        daily.loc[1, "inventory_position"] += 1
    elif problem == "bad_pipeline":
        daily.loc[1, "on_order"] += 1
        daily.loc[1, "inventory_position"] += 1
    elif problem == "mixed_series":
        daily["id"] = ["a", "b", "a", "a", "a"]
    else:
        daily["demand"] = daily["demand"].astype(object)
        daily.loc[0, "demand"] = {"negative": -1, "fractional": 1.5, "boolean": True}[problem]
    with pytest.raises((TypeError, ValueError)):
        score(daily, costs)


@pytest.mark.parametrize("problem", ["closed_demand", "closed_order", "missing_flag", "date_gap"])
def test_invalid_calendar_or_closed_day_operations_are_rejected(sample_ledger, costs, problem):
    daily = sample_ledger.copy()
    daily["is_closed"] = False
    if problem == "closed_demand":
        daily.loc[0, "is_closed"] = True
    elif problem == "closed_order":
        daily = simulate_inventory([0], initial_stock=0, lead_time_days=1, order_quantities=[1]).daily
        daily["is_closed"] = True
    elif problem == "missing_flag":
        daily["is_closed"] = daily["is_closed"].astype(object)
        daily.loc[0, "is_closed"] = None
    else:
        daily["date"] = pd.date_range("2015-01-01", periods=len(daily))
        daily.loc[1, "date"] = pd.Timestamp("2000-01-01")
    with pytest.raises(ValueError):
        score(daily, costs)


@pytest.mark.parametrize("fee", [-1, True, float("nan"), float("inf")])
def test_invalid_order_costs_are_rejected(fee):
    with pytest.raises((TypeError, ValueError)):
        InventoryCostConfig(HoldingCostConfig(0.20, 365), fee)


@pytest.mark.parametrize("target", [0, 1.01, True, float("nan"), float("inf")])
def test_invalid_service_targets_are_rejected(sample_ledger, costs, target):
    with pytest.raises((TypeError, ValueError)):
        score(sample_ledger, costs, target_fill_rate=target)


def test_config_loaders_keep_cost_scope_and_service_metric_explicit(tmp_path):
    c = tmp_path / "costs.toml"
    c.write_text("[holding]\nannual_holding_rate=0.3\ndays_per_year=360\n"
                 "[ordering]\nfixed_cost_per_order=0.25\n")
    assert load_inventory_cost_config(c) == InventoryCostConfig(HoldingCostConfig(0.3, 360), 0.25)
    s = tmp_path / "service.toml"
    s.write_text('[service]\nmetric="unit_fill_rate"\nprimary_target=0.95\n'
                 'sensitivity_targets=[0.90,0.95,0.98]\n')
    assert load_service_config(s) == ServiceConfig("unit_fill_rate", 0.95, (0.9, 0.95, 0.98))


@pytest.mark.parametrize(
    "metric,primary,grid", [("coverage", 0.95, [0.95]), ("unit_fill_rate", 0.95, []),
                           ("unit_fill_rate", 0.95, [0.9]), ("unit_fill_rate", 0.95, [0.95, 0.95]),
                           ("unit_fill_rate", 0.95, [0.98, 0.95])],
)
def test_invalid_service_configuration_is_rejected(metric, primary, grid):
    with pytest.raises(ValueError):
        ServiceConfig(metric, primary, grid)
