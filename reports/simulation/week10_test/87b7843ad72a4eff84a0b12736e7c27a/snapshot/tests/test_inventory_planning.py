"""Invented cases check timing, pipeline arithmetic and causal replay."""

from dataclasses import asdict, replace
from datetime import datetime, timedelta
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
from pandas.testing import assert_frame_equal

from src.data.split import SplitConfig
from src.forecast.demo_artifacts import DAILY_LEVELS, DAILY_MODELS, ForecastBundle
from src.simulation.holding_cost import HoldingCostConfig
from src.simulation.metrics import InventoryCostConfig
from src.simulation.planning import (
    POLICIES,
    InventoryPlanner,
    PlanningConfig,
    normalize_pending,
    simulate_plan,
)


@pytest.fixture
def case():
    split = SplitConfig(1, 14, 28, 42, 7)
    base = datetime(2015, 12, 3)  # d_21 is Dec 23; d_23 is the assumed closure.
    origin = 21
    history = pd.DataFrame({
        "id": "a", "d": [f"d_{day}" for day in range(1, 43)],
        "date": [base + timedelta(days=day - 1) for day in range(1, 43)],
        "sales": [1] * 42, "sell_price": 10.0,
    })
    history.loc[17:20, "sales"] = [1, 1, 3, 3]
    history.loc[21:24, "sales"] = [3, 8, 2, 4]  # Closed-day observed 8 becomes zero demand.
    daily = pd.DataFrame({"id": "a", "origin_day": origin, "day": range(22, 29),
                          "horizon": range(1, 8), "date": history.loc[21:27, "date"].tolist()})
    for name, value in zip(DAILY_LEVELS, (0.0, 1.0, 2.0, 3.0)):
        daily[name] = daily[f"{name}_raw"] = value
    cumulative = []
    for day in range(origin, split.valid_end + 1):
        for period, value in ((3, 6.0), (4, 10.0), (6, 20.0), (10, 30.0)):
            row = {"id": "a", "origin_day": day, "period_days": period,
                   "end_day": day + period, "end_date": base + timedelta(days=day + period - 1),
                   "fit_end_day": 14 if day == origin else 21,
                   "target": "cumulative_demand", "quantile_rearranged": False}
            for name, scale in (("q50", 0.5), ("q90", 0.9), ("q95", 1.0)):
                row[f"{name}_sum"] = row[f"{name}_sum_raw"] = value * scale
            cumulative.append(row)
    bundle = ForecastBundle({name: daily.copy() for name in DAILY_MODELS}, pd.DataFrame(cumulative), {
        "ids": ["a"], "split": asdict(split), "supported_origins": [origin],
        "day_one": "2015-12-03",
    })
    config = PlanningConfig(history_days=4, order_cover_days=1)
    costs = InventoryCostConfig(HoldingCostConfig(0.20, 365))
    return SimpleNamespace(bundle=bundle, history=history, split=split, origin=origin, config=config, costs=costs)


def planner(case, history=None):
    return InventoryPlanner(case.bundle, case.history if history is None else history,
                            series_id="a", origin_day=case.origin, config=case.config)


def replay(case, history=None, **kwargs):
    observations = case.history if history is None else history
    args = {"on_hand": 2, "pending_orders": [(22, 1)], "simulation_days": 4,
            "unit_value": 10.0, "cost_config": case.costs, "target_fill_rate": 0.95} | kwargs
    return simulate_plan(planner(case, observations), observations, **args)


def test_one_decision_uses_existing_stock_and_pipeline_with_train_frozen_fixed_levels(case):
    fitted = planner(case)
    decisions = {name: fitted.recommend(name, on_hand=2, pending_orders={22: 1}) for name in POLICIES}
    assert decisions["fixed"]["reorder_point"] == 3
    assert decisions["fixed"]["fixed_order_quantity"] == decisions["fixed"]["order_quantity"] == 1
    assert decisions["fixed"]["history_end"] == 14
    assert decisions["historical"]["reorder_point"] == 8
    assert decisions["historical"]["order_up_to"] == 10
    assert decisions["historical"]["order_quantity"] == 7
    assert decisions["historical"]["history_end"] == 21
    assert decisions["quantile"]["reorder_point"] == 6
    assert decisions["quantile"]["order_up_to"] == 10
    assert decisions["quantile"]["order_quantity"] == 7
    assert decisions["quantile"]["fit_end_day"] == 14
    assert decisions["quantile"]["forecast_model"] == "lightgbm_quantile"
    for name, decision in decisions.items():
        assert decision["inventory_position_before"] == 3
        assert decision["arrival_day"] == 24
        assert "Vị thế 3 <=" in decision["reason"]
        skipped = fitted.recommend(name, on_hand=2, pending_orders=[(22, 100)])
        assert skipped["order_quantity"] == 0 and skipped["arrival_day"] is None


def test_quantile_replay_matches_hand_calculation_and_does_not_repeat_origin_order(case):
    result = replay(case)
    daily = result.daily.loc[result.daily.policy.eq("quantile")]
    assert daily.day.tolist() == [22, 23, 24, 25]
    assert daily.demand.tolist() == [3, 0, 2, 4]
    assert daily.received.tolist() == [1, 0, 7, 0]
    assert daily.order_placed.tolist() == [0, 0, 5, 4]
    assert daily.closing_stock.tolist() == [0, 0, 5, 1]
    assert result.pending_orders["quantile"] == {27: 5, 28: 4}
    summary = next(s for s in result.summaries if s["policy"] == "quantile")
    assert summary["total_demand"] == summary["total_fulfilled"] == 9
    assert summary["initial_decision_order"] == 7
    assert summary["order_count_including_decision"] == 3
    assert summary["ordered_units_including_decision"] == 16
    assert summary["holding_cost"] == pytest.approx(6 * 10 * 0.20 / 365)
    decisions = result.decisions.loc[result.decisions.policy.eq("quantile")]
    assert decisions.origin_day.tolist() == [21, 22, 23, 24, 25]
    assert decisions.fit_end_day.tolist() == [14, 21, 21, 21, 21]  # Refit keeps stock/pipeline.


def test_receipts_continue_on_closed_days_and_duplicate_arrivals_are_aggregated(case):
    result = replay(case, pending_orders=[(23, 2), (23, 3), (40, 2)])
    closed = result.daily.loc[result.daily.day.eq(23)]
    assert closed.received.eq(5).all()
    assert closed.demand.eq(0).all() and closed.order_placed.eq(0).all()
    assert all(pipeline[40] == 2 for pipeline in result.pending_orders.values())


def test_all_policies_share_conditions_and_conserve_units_including_origin_order(case):
    result = replay(case)
    for summary in result.summaries:
        rows = result.daily.loc[result.daily.policy.eq(summary["policy"])]
        assert rows.day.tolist() == [22, 23, 24, 25]
        assert rows.opening_stock.iloc[0] == 2 and rows.received.iloc[0] == 1
        assert summary["total_demand"] == 9
        assert summary["unit_value"] == 10
        assert 2 + 1 + summary["ordered_units_including_decision"] == (
            summary["total_fulfilled"] + summary["ending_stock"] + summary["ending_on_order"])


def test_positive_order_fee_includes_origin_decision_once(case):
    costs = replace(case.costs, fixed_order_cost=2.5)
    result = replay(case, cost_config=costs)
    summary = next(s for s in result.summaries if s["policy"] == "quantile")
    assert summary["ordering_cost"] == 5.0  # Two subsequent orders, t+1..end.
    assert summary["initial_decision_ordering_cost"] == 2.5
    assert summary["decision_and_future_total_cost"] == pytest.approx(summary["holding_cost"] + 7.5)


def test_no_demand_keeps_service_and_target_undefined(case):
    changed = case.history.copy()
    changed.loc[21:, "sales"] = 0
    result = replay(case, changed)
    for summary in result.summaries:
        assert summary["unit_fill_rate"] is None and summary["target_met"] is None
        assert summary["status"] == "no_demand"
        assert summary["decision_and_future_total_cost"] >= 0


def test_future_history_sales_and_prices_never_change_current_recommendations(case):
    changed = case.history.copy()
    changed["sales"] = changed["sales"].astype(float)
    changed.loc[21:, "sales"] = np.inf
    changed.loc[21:, "sell_price"] = -999
    before, after = planner(case), planner(case, changed)
    for name in POLICIES:
        assert before.recommend(name, on_hand=2) == after.recommend(name, on_hand=2)


def test_changing_later_demand_does_not_change_earlier_decisions_or_ledger(case):
    changed = case.history.copy()
    changed.loc[24:, "sales"] = 200  # First changed demand is d_25.
    a, b = replay(case), replay(case, changed)
    assert_frame_equal(a.decisions.loc[a.decisions.origin_day.le(24)], b.decisions.loc[b.decisions.origin_day.le(24)])
    assert_frame_equal(a.daily.loc[a.daily.day.le(24)], b.daily.loc[b.daily.day.le(24)])
    assert a.daily.lost_sales.sum() < b.daily.lost_sales.sum()


def test_horizon_crossing_and_minimum_gap_are_explained(case):
    rows = case.bundle.cumulative.period_days.eq(4)
    names = [f"q{q}_sum{suffix}" for q in (50, 90, 95) for suffix in ("", "_raw")]
    case.bundle.cumulative.loc[rows, names] = 3.0
    decision = planner(case).recommend("quantile", on_hand=2)
    assert decision["horizon_crossing"] and decision["minimum_gap_applied"]
    assert decision["reorder_point"] == 6 and decision["order_up_to"] == 7
    assert decision["order_quantity"] == 5


@pytest.mark.parametrize("pending", [[(21, 1)], [(20, 0)], [(22, -1)], [(22, 1.5)], [(True, 2)], [(22, True)]])
def test_invalid_pending_state_is_rejected(pending):
    with pytest.raises(ValueError):
        normalize_pending(pending, 21)


@pytest.mark.parametrize("kwargs", [
    {"on_hand": -1}, {"on_hand": 1.5}, {"on_hand": True},
    {"day": 29}, {"day": 22, "observed_demand": ()},
    {"observed_demand": (1,)}, {"day": 23, "observed_demand": (1, 1)},
])
def test_invalid_decision_state_or_future_history_is_rejected(case, kwargs):
    with pytest.raises(ValueError):
        planner(case).recommend("quantile", **({"on_hand": 2} | kwargs))


@pytest.mark.parametrize("kind", ["history_missing", "history_date", "unknown_series", "unsupported_lead", "missing_forecast", "future_fit"])
def test_planner_rejects_unavailable_or_inconsistent_inputs(case, kind):
    if kind == "history_missing":
        case.history = case.history.drop(index=2)
    elif kind == "history_date":
        case.history.loc[2, "date"] = datetime(2020, 1, 1)
    elif kind == "unknown_series":
        case.bundle.manifest["ids"] = ["other"]
    elif kind == "unsupported_lead":
        case.config = replace(case.config, lead_time_days=7)
    elif kind == "missing_forecast":
        case.bundle.cumulative = case.bundle.cumulative.loc[~case.bundle.cumulative.origin_day.eq(25)]
    else:
        case.bundle.cumulative.loc[0, "fit_end_day"] = 22
    with pytest.raises(ValueError):
        planner(case)


@pytest.mark.parametrize("kwargs", [{"simulation_days": 8}, {"simulation_days": 0}, {"simulation_days": 2.5}])
def test_replay_rejects_test_period_or_invalid_length(case, kwargs):
    with pytest.raises(ValueError):
        replay(case, **kwargs)


def test_replay_rejects_missing_future_observation(case):
    with pytest.raises(ValueError, match="observed row"):
        replay(case, case.history.drop(index=24))


def test_replay_never_mutates_caller_inputs(case):
    history = case.history.copy(deep=True)
    cumulative = case.bundle.cumulative.copy(deep=True)
    pending = {22: 1}
    replay(case, pending_orders=pending)
    assert pending == {22: 1}
    assert_frame_equal(history, case.history)
    assert_frame_equal(cumulative, case.bundle.cumulative)
