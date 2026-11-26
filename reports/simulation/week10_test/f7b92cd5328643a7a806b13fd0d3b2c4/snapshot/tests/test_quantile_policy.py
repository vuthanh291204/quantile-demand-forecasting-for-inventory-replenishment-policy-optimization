"""Daily cumulative-quantile decisions and explicit repairs, without M5 files."""

import pandas as pd
import pytest

from src.simulation.inventory import simulate_inventory
from src.simulation.policies import InventoryState
from src.simulation.quantile_policy import QuantilePolicyConfig, make_quantile_ss_policy


@pytest.fixture
def cumulative_forecasts():
    return pd.DataFrame([
        {"id": "a", "origin_day": day, "period_days": period,
         "end_day": day + period, "fit_end_day": 4,
         "target": "cumulative_demand", "q95_sum": value}
        for day in range(5, 10) for period, value in ((2, 6.0), (5, 12.0))
    ])


def make_example(forecasts, **overrides):
    settings = {"series_id": "a", "config": QuantilePolicyConfig(2, 3, 0.95)}
    settings.update(overrides)
    return make_quantile_ss_policy(forecasts, **settings)


def test_cumulative_forecast_policy_matches_hand_calculated_orders(cumulative_forecasts):
    original = cumulative_forecasts.copy(deep=True)
    policy, levels = make_example(cumulative_forecasts)
    result = simulate_inventory(
        [3, 4, 2, 7, 3], initial_stock=7, lead_time_days=2, start_day=5, policy=policy,
    )
    assert result.daily["order_placed"].tolist() == [8, 0, 6, 6, 0]
    assert result.daily["fulfilled"].sum() == 18
    assert result.daily["lost_sales"].sum() == 1
    assert result.daily["closing_stock"].tolist() == [4, 0, 6, 0, 3]
    assert result.pending_orders == {10: 6}
    assert not levels["horizon_crossing"].any() and not levels["minimum_gap_applied"].any()
    pd.testing.assert_frame_equal(cumulative_forecasts, original)


def test_decision_uses_current_origin_and_cannot_be_changed_by_future_forecasts(cumulative_forecasts):
    before, _ = make_example(cumulative_forecasts)
    changed = cumulative_forecasts.copy()
    changed.loc[changed["origin_day"].gt(5), "q95_sum"] = 1000
    changed = pd.concat([changed, changed.assign(id="b", q95_sum=9999)], ignore_index=True)
    after, _ = make_example(changed.sample(frac=1, random_state=29))
    state = InventoryState(5, 2, 4, (), (3,))
    assert before(state) == after(state) == 8
    assert after(InventoryState(6, 2, 4, (), (3, 4))) == 997
    # Mutating the source or returned diagnostics cannot alter an already built policy.
    cumulative_forecasts.loc[:, "q95_sum"] = 0
    assert before(state) == 8


def test_horizon_crossing_and_minimum_gap_are_visible(cumulative_forecasts):
    cumulative_forecasts.loc[cumulative_forecasts["period_days"].eq(5), "q95_sum"] = 3
    _, levels = make_example(cumulative_forecasts)
    assert levels["horizon_crossing"].all() and levels["minimum_gap_applied"].all()
    assert levels["reorder_point"].eq(6).all() and levels["order_up_to"].eq(7).all()
    cumulative_forecasts.loc[:, "q95_sum"] = 0
    _, levels = make_example(cumulative_forecasts)
    assert not levels["horizon_crossing"].any()
    assert levels["minimum_gap_applied"].all() and levels["order_up_to"].eq(1).all()


def test_missing_origin_is_not_filled_from_future_and_closed_days_skip_orders(cumulative_forecasts):
    forecasts = cumulative_forecasts.loc[cumulative_forecasts["origin_day"].ne(6)]
    policy, _ = make_example(forecasts)
    state = InventoryState(6, 2, 0, (), ())
    with pytest.raises(ValueError, match="Missing cumulative forecasts"):
        policy(state)
    closed, _ = make_example(forecasts, closed_order_days=[6])
    assert closed(state) == 0
    with pytest.raises(ValueError, match="lead time"):
        closed(InventoryState(6, 3, 0, (), ()))


def test_threshold_scale_changes_control_levels_without_relabeling_raw_quantiles(cumulative_forecasts):
    policy, levels = make_example(cumulative_forecasts, config=QuantilePolicyConfig(2, 3, 0.95, 0.5))
    assert levels["short_sum_quantile"].eq(6).all()
    assert levels["long_sum_quantile"].eq(12).all()
    assert levels["reorder_point"].eq(3).all() and levels["order_up_to"].eq(6).all()
    assert policy(InventoryState(5, 2, 4, (), ())) == 0
    with pytest.raises(ValueError, match="threshold_scale"):
        QuantilePolicyConfig(2, 3, 0.95, 0)


@pytest.mark.parametrize(
    "problem",
    ["daily_target", "missing_period", "duplicate", "future_fit", "mixed_fits",
     "bad_end", "missing_provenance", "negative", "nan", "infinite", "boolean"],
)
def test_invalid_forecasts_are_rejected(cumulative_forecasts, problem):
    f = cumulative_forecasts.copy()
    if problem == "daily_target":
        f["target"] = "daily_sales"
    elif problem == "missing_period":
        f = f.drop(index=0)
    elif problem == "duplicate":
        f = pd.concat([f, f.iloc[[0]]], ignore_index=True)
    elif problem == "future_fit":
        f.loc[0, "fit_end_day"] = 6
    elif problem == "mixed_fits":
        f.loc[0, "fit_end_day"] = 3
    elif problem == "bad_end":
        f.loc[0, "end_day"] = 999
    elif problem == "missing_provenance":
        f = f.drop(columns="fit_end_day")
    else:
        f["q95_sum"] = f["q95_sum"].astype(object)
        f.loc[0, "q95_sum"] = {"negative": -1, "nan": float("nan"),
                                  "infinite": float("inf"), "boolean": True}[problem]
    with pytest.raises((TypeError, ValueError)):
        make_example(f)


@pytest.mark.parametrize(
    "lead,cover,q", [(0, 3, 0.95), (2, 0, 0.95), (True, 3, 0.95),
                     (2, 3, 0), (2, 3, 1), (2, 3, True), (2, 3, float("nan"))],
)
def test_invalid_quantile_policy_settings_are_rejected(lead, cover, q):
    with pytest.raises(ValueError):
        QuantilePolicyConfig(lead, cover, q)
