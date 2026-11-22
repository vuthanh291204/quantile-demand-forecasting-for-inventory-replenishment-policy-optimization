"""Check train-only sampling and that arithmetic review catches real mistakes."""

from copy import deepcopy

import numpy as np
import pandas as pd
import pytest

from src.data.split import SplitConfig
from src.simulation.inventory import simulate_inventory
from src.simulation.inventory_review import audit_replay, select_review_cases
from src.simulation.planning import POLICIES, PlanningReplay
from src.simulation.policies import FixedReorderPolicy, InventoryState, SSPolicy


@pytest.fixture
def selection_data():
    parts = []
    for store in ("WI_1", "TX_2", "CA_3"):
        for number in range(3):
            parts.append(pd.DataFrame({"id": f"{store}_{number}", "store_id": store,
                                       "d": [f"d_{day}" for day in range(1, 29)],
                                       "date": pd.date_range("2015-01-01", periods=28),
                                       "sales": number + 1}))
    return pd.concat(parts, ignore_index=True), SplitConfig(1, 14, 21, 28, 7)


def test_cases_are_selected_by_recent_train_sales_and_ignore_future_values(selection_data):
    data, split = selection_data
    expected = select_review_cases(data, split, 4)
    assert [row["id"] for row in expected] == ["WI_1_0", "TX_2_1", "CA_3_2"]
    assert [row["train_mean"] for row in expected] == [1, 2, 3]
    assert all(row["selection_last_day"] == 14 for row in expected)
    changed = data.copy()
    changed["sales"] = changed["sales"].astype(float)
    changed.loc[changed.d.str.slice(2).astype(int).gt(14), "sales"] = np.inf
    assert select_review_cases(changed, split, 4) == expected
    assert select_review_cases(data.sample(frac=1, random_state=29), split, 4) == expected


def test_sampling_keeps_deterministic_id_order_when_means_tie(selection_data):
    data, split = selection_data
    data["sales"] = 1
    choices = select_review_cases(data, split, 4)
    assert [row["id"] for row in choices] == ["WI_1_0", "TX_2_1", "CA_3_2"]


@pytest.mark.parametrize("kind", ["missing_store", "missing_day", "duplicate", "negative", "wrong_date"])
def test_incomplete_or_invalid_train_sampling_is_rejected(selection_data, kind):
    data, split = selection_data
    if kind == "missing_store":
        data = data.loc[~data.store_id.eq("WI_1")]
    elif kind == "missing_day":
        data = data.loc[~(data.id.eq("WI_1_0") & data.d.eq("d_12"))]
    elif kind == "duplicate":
        data = pd.concat([data, data.loc[data.d.eq("d_12")].iloc[:1]])
    elif kind == "negative":
        data.loc[data.d.eq("d_12"), "sales"] = -1
    else:
        data.loc[data.d.eq("d_12"), "date"] = pd.Timestamp("2020-01-01")
    with pytest.raises(ValueError):
        select_review_cases(data, split, 4)


@pytest.fixture
def replay():
    ledgers, decisions, pending = [], [], {}
    for family in POLICIES:
        policy = FixedReorderPolicy(1, 3) if family == "fixed" else SSPolicy(1, 4)

        def record(state, name=family, rule=policy):
            quantity = rule(state)
            decisions.append({"policy": name, "origin_day": state.day, "on_hand": state.on_hand,
                              "on_order_before": state.on_order, "inventory_position_before": state.inventory_position,
                              "order_quantity": quantity, "arrival_day": state.day + 2 if quantity else None,
                              "is_closed": False, "reorder_point": 1, "fixed_order_quantity": 3,
                              "order_up_to": 4, "short_sum_quantile": 1.0, "long_sum_quantile": 4.0,
                              "threshold_scale": 1.0, "fit_end_day": 8})
            return quantity

        record(InventoryState(10, 2, 2, ((11, 1),), ()))
        result = simulate_inventory([1, 4, 1], initial_stock=2, initial_orders={11: 1},
                                    lead_time_days=2, start_day=11, policy=record)
        ledgers.append(result.daily.assign(policy=family))
        pending[family] = result.pending_orders
    return PlanningReplay(pd.concat(ledgers, ignore_index=True), pd.DataFrame(decisions), [], pending)


def audit(replay):
    return audit_replay(replay, origin_day=10, on_hand=2, pending_orders={11: 1}, lead_time_days=2)


def test_arithmetic_audit_matches_receipts_and_selects_first_positive_focus(replay):
    original = deepcopy(replay)
    checks, focus = audit(replay)
    assert len(checks) == 9 and checks.passed.all()
    assert focus.origin_day.eq(12).all()
    assert focus.expected_order_quantity.tolist() == [3, 4, 4]
    pd.testing.assert_frame_equal(replay.daily, original.daily)
    pd.testing.assert_frame_equal(replay.decisions, original.decisions)
    assert replay.pending_orders == original.pending_orders


@pytest.mark.parametrize("kind", ["receipt", "stock", "pipeline", "arrival", "quantity", "missing_decision", "demand", "quantile_level"])
def test_audit_detects_corrupt_event_arithmetic(replay, kind):
    if kind == "receipt":
        replay.daily.loc[0, "received"] += 1
    elif kind == "stock":
        replay.daily.loc[0, "closing_stock"] += 1
    elif kind == "pipeline":
        replay.pending_orders["fixed"][14] += 1
    elif kind == "arrival":
        replay.decisions.loc[replay.decisions.order_quantity.gt(0), "arrival_day"] += 1
    elif kind == "quantity":
        replay.decisions.loc[0, "order_quantity"] = 10
    elif kind == "missing_decision":
        replay.decisions = replay.decisions.iloc[1:]
    elif kind == "demand":
        replay.daily.loc[3, "demand"] += 1
    else:
        replay.decisions.loc[replay.decisions.policy.eq("quantile"), "long_sum_quantile"] = 5.0
    with pytest.raises(ValueError):
        audit(replay)


def test_focus_falls_back_to_initial_decision_when_no_order_is_placed(replay):
    # High stock with an empty three-day demand path produces no replenishment.
    for family in POLICIES:
        subset = replay.daily.policy.eq(family)
        replay.daily.loc[subset, "opening_stock"] = 100
        replay.daily.loc[subset, "received"] = 0
        replay.daily.loc[subset, "available_stock"] = 100
        replay.daily.loc[subset, ["demand", "fulfilled", "lost_sales", "order_placed", "on_order"]] = 0
        replay.daily.loc[subset, ["closing_stock", "inventory_position"]] = 100
    replay.decisions[["on_hand", "inventory_position_before"]] = 100
    replay.decisions[["on_order_before", "order_quantity"]] = 0
    replay.decisions["arrival_day"] = np.nan
    replay.pending_orders = {family: {} for family in POLICIES}
    checks, focus = audit_replay(replay, origin_day=10, on_hand=100, pending_orders={}, lead_time_days=2)
    assert checks.passed.all()
    assert focus.origin_day.eq(10).all() and focus.order_quantity.eq(0).all()
