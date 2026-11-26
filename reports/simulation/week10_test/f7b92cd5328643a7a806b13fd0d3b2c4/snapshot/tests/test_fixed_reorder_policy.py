"""Check the fixed daily reorder policy against hand-calculated quantities."""

from dataclasses import FrozenInstanceError

import numpy as np
import pandas as pd
import pytest

from src.simulation.inventory import simulate_inventory
from src.simulation.policies import FixedReorderPolicy, InventoryState


def test_fixed_reorder_daily_ledger_matches_hand_calculation():
    result = simulate_inventory(
        [3, 4, 2, 7, 3], initial_stock=7, lead_time_days=2,
        policy=FixedReorderPolicy(reorder_point=4, order_quantity=6),
    )
    # day, opening, received, available, demand, filled, lost, closing,
    # ordered, on order, position after placing the day's order.
    expected = pd.DataFrame(
        [
            [1, 7, 0, 7, 3, 3, 0, 4, 6, 6, 10],
            [2, 4, 0, 4, 4, 4, 0, 0, 0, 6, 6],
            [3, 0, 6, 6, 2, 2, 0, 4, 6, 6, 10],
            [4, 4, 0, 4, 7, 4, 3, 0, 0, 6, 6],
            [5, 0, 6, 6, 3, 3, 0, 3, 6, 6, 9],
        ],
        columns=[
            "day", "opening_stock", "received", "available_stock", "demand",
            "fulfilled", "lost_sales", "closing_stock", "order_placed",
            "on_order", "inventory_position",
        ],
    )
    pd.testing.assert_frame_equal(result.daily, expected)
    assert result.pending_orders == {7: 6}


@pytest.mark.parametrize(
    "on_hand,pending,expected",
    [(4, (), 6), (5, (), 0), (0, ((3, 6),), 0), (1, ((3, 3),), 6), (0, (), 6)],
)
def test_threshold_includes_equality_and_counts_pending_orders(on_hand, pending, expected):
    state = InventoryState(1, 2, on_hand, pending, (3,))
    assert FixedReorderPolicy(4, 6)(state) == expected


def test_daily_review_orders_only_one_batch_even_if_position_remains_below_threshold():
    result = simulate_inventory(
        [0], initial_stock=0, lead_time_days=3, policy=FixedReorderPolicy(10, 3),
    )
    assert result.daily["order_placed"].tolist() == [3]
    assert result.daily["inventory_position"].tolist() == [3]
    assert result.pending_orders == {4: 3}


def test_closed_day_blocks_new_order_but_receipt_and_calendar_time_continue():
    result = simulate_inventory(
        [1, 0, 1], initial_stock=1, lead_time_days=1, start_day=24,
        policy=FixedReorderPolicy(4, 3, closed_days=frozenset({25})),
    )
    assert result.daily["received"].tolist() == [0, 3, 0]
    assert result.daily["closing_stock"].tolist() == [0, 3, 2]
    assert result.daily["order_placed"].tolist() == [3, 0, 3]
    assert result.pending_orders == {27: 3}


def test_zero_threshold_and_numpy_integer_quantities_are_supported():
    policy = FixedReorderPolicy(np.int64(0), np.int64(2))
    result = simulate_inventory([1, 0], initial_stock=1, lead_time_days=1, policy=policy)
    assert result.daily["order_placed"].tolist() == [2, 0]
    assert result.daily["closing_stock"].tolist() == [0, 2]


def test_policy_is_immutable_and_does_not_update_from_demand_history():
    days = [3]
    policy = FixedReorderPolicy(4, 6, closed_days=days)
    days.append(1)
    assert policy.closed_days == frozenset({3})
    with pytest.raises(FrozenInstanceError):
        policy.reorder_point = 999
    assert policy(InventoryState(1, 2, 4, (), (3,))) == 6
    assert policy(InventoryState(1, 2, 4, (), (999, 999))) == 6
    # Reusing the policy cannot carry decisions over from an earlier simulation.
    first = simulate_inventory([3, 4, 2], initial_stock=7, lead_time_days=2, policy=policy)
    second = simulate_inventory([3, 4, 2], initial_stock=7, lead_time_days=2, policy=policy)
    pd.testing.assert_frame_equal(first.daily, second.daily)
    assert first.pending_orders == second.pending_orders


@pytest.mark.parametrize(
    "overrides",
    [
        {"reorder_point": -1},
        {"reorder_point": 1.5},
        {"reorder_point": True},
        {"order_quantity": 0},
        {"order_quantity": -1},
        {"order_quantity": 1.5},
        {"order_quantity": True},
        {"order_quantity": float("nan")},
        {"order_quantity": float("inf")},
        {"closed_days": [0]},
        {"closed_days": [True]},
        {"closed_days": [1.5]},
        {"closed_days": None},
    ],
)
def test_invalid_fixed_policy_parameters_are_rejected(overrides):
    params = {"reorder_point": 4, "order_quantity": 6}
    params.update(overrides)
    with pytest.raises(ValueError):
        FixedReorderPolicy(**params)
