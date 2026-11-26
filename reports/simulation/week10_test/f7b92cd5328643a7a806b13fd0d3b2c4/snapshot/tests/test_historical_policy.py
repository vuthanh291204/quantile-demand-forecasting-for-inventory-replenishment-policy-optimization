"""Hand-calculated (s, S) levels, order quantities and cutoff isolation."""

from dataclasses import FrozenInstanceError

import numpy as np
import pandas as pd
import pytest

from src.data.split import SplitConfig
from src.simulation.historical_policy import HistoricalSSConfig, fit_historical_ss
from src.simulation.inventory import simulate_inventory
from src.simulation.policies import InventoryState, SSPolicy


@pytest.fixture
def invented_history():
    long = pd.DataFrame({
        "id": "a",
        "d": [f"d_{d}" for d in range(1, 15)],
        "date": pd.date_range("2015-01-01", periods=14),
        "sales": [1, 1, 3, 3, 3, 4, 2, 7, 3, 99, 99, 99, 99, 99],
    })
    return long, SplitConfig(1, 4, 9, 14, 5)


def fit_example(long, split, **overrides):
    options = {
        "series_id": "a", "origin_day": 4, "lead_time_days": 2,
        "config": HistoricalSSConfig(4, 1.0, 3),
    }
    options.update(overrides)
    return fit_historical_ss(long, split, **options)


def test_historical_levels_and_daily_ledger_match_hand_calculation(invented_history):
    long, split = invented_history
    original = long.copy(deep=True)
    policy, info = fit_example(long, split)
    # History [1,1,3,3] has two-day sums [2,4,6], mean 4, sample std 2.
    assert info["mean_daily_demand"] == 2
    assert info["lead_window_count"] == 3
    assert info["mean_lead_demand"] == 4
    assert info["std_lead_demand"] == 2
    assert info["safety_stock"] == 2
    assert info["order_up_to_gap"] == 6
    assert policy.reorder_point == 6 and policy.order_up_to == 12
    result = simulate_inventory(
        [3, 4, 2, 7, 3], initial_stock=7, lead_time_days=2, start_day=5, policy=policy,
    )
    expected = pd.DataFrame(
        [
            [5, 7, 0, 7, 3, 3, 0, 4, 8, 8, 12],
            [6, 4, 0, 4, 4, 4, 0, 0, 0, 8, 8],
            [7, 0, 8, 8, 2, 2, 0, 6, 6, 6, 12],
            [8, 6, 0, 6, 7, 6, 1, 0, 6, 12, 12],
            [9, 0, 6, 6, 3, 3, 0, 3, 0, 6, 9],
        ],
        columns=[
            "day", "opening_stock", "received", "available_stock", "demand",
            "fulfilled", "lost_sales", "closing_stock", "order_placed",
            "on_order", "inventory_position",
        ],
    )
    pd.testing.assert_frame_equal(result.daily, expected)
    assert result.pending_orders == {10: 6}
    pd.testing.assert_frame_equal(long, original)
    with pytest.raises(FrozenInstanceError):
        policy.order_up_to = 999


def test_future_sales_dates_and_other_series_do_not_change_fitted_levels(invented_history):
    long, split = invented_history
    before, before_info = fit_example(long, split)
    changed = long.copy()
    changed["date"] = changed["date"].astype(object)
    changed.loc[4:, "sales"] = 999999
    changed.loc[4:, "date"] = "invalid future date"
    changed = pd.concat([changed, long.assign(id="b", sales=999999)], ignore_index=True)
    after, after_info = fit_example(changed.sample(frac=1, random_state=29), split)
    assert after == before
    assert after_info == before_info
    # Fitting on a dataset physically truncated at the origin is equivalent.
    truncated, truncated_info = fit_example(long.iloc[:4], split)
    assert truncated == before and truncated_info == before_info


def test_only_recent_window_is_used_and_zero_history_has_explicit_minimum_gap(invented_history):
    long, split = invented_history
    long.loc[:3, "sales"] = [999, 999, 999, 999]
    long.loc[4:7, "sales"] = [1, 1, 3, 3]
    policy, info = fit_example(long, split, origin_day=8)
    assert info["history_start"] == 5
    assert info["mean_lead_demand"] == 4
    assert (policy.reorder_point, policy.order_up_to) == (6, 12)
    long.loc[4:7, "sales"] = 0  # Already launched in earlier observed history.
    zero, zero_info = fit_example(long, split, origin_day=8)
    assert zero_info["safety_stock"] == zero_info["std_lead_demand"] == 0
    assert (zero.reorder_point, zero.order_up_to) == (0, 1)


def test_rounding_is_applied_to_combined_threshold_and_gap(invented_history):
    long, split = invented_history
    long.loc[:3, "sales"] = [1, 1, 1, 2]
    policy, info = fit_example(long, split, config=HistoricalSSConfig(4, 1.0, 1))
    # Two-day sums [2,2,3]: 7/3 + sqrt(1/3) rounds up to 3, not 4.
    assert info["mean_lead_demand"] == pytest.approx(7 / 3)
    assert info["std_lead_demand"] == pytest.approx(np.sqrt(1 / 3))
    assert (policy.reorder_point, policy.order_up_to) == (3, 5)


def test_closed_history_stays_in_calendar_grid_and_has_zero_demand(invented_history):
    long, split = invented_history
    long["date"] = pd.date_range("2015-12-24", periods=14)
    long.loc[:3, "sales"] = [1, 999, 3, 3]
    policy, info = fit_example(long, split, config=HistoricalSSConfig(4, 0, 1))
    assert info["closed_history_days"] == 1
    assert info["lead_window_count"] == 3
    assert info["mean_daily_demand"] == 1.75
    assert info["mean_lead_demand"] == pytest.approx(10 / 3)
    assert info["safety_stock"] == 0
    assert (policy.reorder_point, policy.order_up_to) == (4, 6)


@pytest.mark.parametrize(
    "on_hand,pending,order",
    [(6, (), 6), (7, (), 0), (0, ((7, 6),), 6), (0, ((7, 7),), 0), (2, ((7, 2),), 8)],
)
def test_ss_rule_uses_position_boundary_and_variable_order_size(on_hand, pending, order):
    assert SSPolicy(6, 12)(InventoryState(5, 2, on_hand, pending, (3,))) == order


def test_closed_order_day_receives_due_stock_without_placing_order(invented_history):
    long, split = invented_history
    days = [5]
    policy, _ = fit_example(long, split, closed_order_days=days)
    days.clear()  # Caller mutation must not remove the recorded closure.
    result = simulate_inventory(
        [0, 1], initial_stock=1, initial_orders={5: 2}, lead_time_days=2,
        start_day=5, policy=policy,
    )
    assert result.daily["received"].tolist() == [2, 0]
    assert result.daily["order_placed"].tolist() == [0, 10]
    assert result.pending_orders == {8: 10}


@pytest.mark.parametrize(
    "problem",
    ["missing_day", "duplicate_day", "date_gap", "nan_sale", "negative_sale",
     "fractional_sale", "bool_sale", "not_launched", "missing_column"],
)
def test_invalid_history_is_rejected(invented_history, problem):
    long, split = invented_history
    if problem == "missing_day":
        long = long.drop(index=1)
    elif problem == "duplicate_day":
        long = pd.concat([long, long.iloc[[1]]], ignore_index=True)
    elif problem == "date_gap":
        long.loc[1, "date"] = pd.Timestamp("2000-01-01")
    elif problem in {"nan_sale", "negative_sale", "fractional_sale", "bool_sale"}:
        long["sales"] = long["sales"].astype(object)
        long.loc[1, "sales"] = {
            "nan_sale": float("nan"), "negative_sale": -1,
            "fractional_sale": 1.5, "bool_sale": True,
        }[problem]
    elif problem == "not_launched":
        long.loc[0, "sales"] = 0
    else:
        long = long.drop(columns="sales")
    with pytest.raises((TypeError, ValueError)):
        fit_example(long, split)


@pytest.mark.parametrize(
    "overrides",
    [{"history_days": 1}, {"history_days": True}, {"order_cover_days": 0},
     {"order_cover_days": 1.5}, {"safety_multiplier": -1}, {"safety_multiplier": True},
     {"safety_multiplier": float("nan")}, {"safety_multiplier": float("inf")}],
)
def test_invalid_history_settings_are_rejected(overrides):
    settings = {"history_days": 4, "safety_multiplier": 1.0, "order_cover_days": 3}
    settings.update(overrides)
    with pytest.raises(ValueError):
        HistoricalSSConfig(**settings)


@pytest.mark.parametrize("s,S", [(-1, 2), (1, 1), (2, 1), (1.5, 3), (True, 3), (1, 3.5)])
def test_invalid_ss_thresholds_are_rejected(s, S):
    with pytest.raises(ValueError):
        SSPolicy(s, S)


@pytest.mark.parametrize(
    "overrides",
    [{"lead_time_days": 4}, {"lead_time_days": 0}, {"origin_day": 2}, {"origin_day": 15}],
)
def test_insufficient_history_or_invalid_origin_and_lead_time_are_rejected(invented_history, overrides):
    long, split = invented_history
    with pytest.raises(ValueError):
        fit_example(long, split, **overrides)
