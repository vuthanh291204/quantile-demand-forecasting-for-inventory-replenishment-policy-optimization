"""Check monetary units and origin-only valuation with invented prices."""

import pandas as pd
import pytest

from src.simulation.holding_cost import (
    HoldingCostConfig,
    daily_unit_holding_cost,
    load_holding_cost_config,
    m5_price_at_origin,
)


def test_daily_cost_matches_hand_calculated_annual_cost_and_zero_rate():
    # Invented example: a USD 10 item costs USD 2 to hold for 365 days at 20%.
    cost = daily_unit_holding_cost(10, HoldingCostConfig(0.20, 365))
    assert cost * 365 == pytest.approx(2)
    # Five units held for 73 calendar days cost exactly USD 2 in this model.
    assert 5 * 73 * cost == pytest.approx(2)
    assert daily_unit_holding_cost(10, HoldingCostConfig(0, 365)) == 0
    assert daily_unit_holding_cost(10, HoldingCostConfig(0.20, 366)) * 366 == pytest.approx(2)


def test_config_reads_explicit_rate_and_year_length(tmp_path):
    path = tmp_path / "costs.toml"
    path.write_text("[holding]\nannual_holding_rate = 0.30\ndays_per_year = 360\n")
    assert load_holding_cost_config(path) == HoldingCostConfig(0.30, 360)


def test_price_uses_selected_series_and_origin_without_future_information():
    prices = pd.DataFrame({
        "id": ["a", "a", "a", "b"],
        "d": ["d_1", "d_2", "d_3", "d_2"],
        "sell_price": [4.0, 5.0, 99.0, 100.0],
    })
    original = prices.copy(deep=True)
    assert m5_price_at_origin(prices, series_id="a", origin_day=2) == 5
    pd.testing.assert_frame_equal(prices, original)
    prices.loc[2, "sell_price"] = 9999
    assert m5_price_at_origin(prices, series_id="a", origin_day=2) == 5
    assert m5_price_at_origin(original.sample(frac=1, random_state=29),
                              series_id="a", origin_day=2) == 5


@pytest.mark.parametrize("price", [0, -1, float("nan"), float("inf"), True, "5"])
def test_invalid_unit_values_are_rejected_even_when_rate_is_zero(price):
    with pytest.raises((TypeError, ValueError)):
        daily_unit_holding_cost(price, HoldingCostConfig(0, 365))
    prices = pd.DataFrame({"id": ["a"], "d": ["d_2"], "sell_price": [price]})
    with pytest.raises((TypeError, ValueError)):
        m5_price_at_origin(prices, series_id="a", origin_day=2)


@pytest.mark.parametrize(
    "rate,year_length",
    [(-0.1, 365), (float("nan"), 365), (float("inf"), 365), (True, 365),
     ("0.2", 365), (0.2, 0), (0.2, 365.5), (0.2, True)],
)
def test_invalid_cost_assumptions_are_rejected(rate, year_length):
    with pytest.raises((TypeError, ValueError)):
        HoldingCostConfig(rate, year_length)


@pytest.mark.parametrize("problem", ["missing_origin", "duplicate_origin", "missing_column"])
def test_missing_or_ambiguous_price_never_falls_back_to_future(problem):
    prices = pd.DataFrame({"id": ["a"], "d": ["d_3"], "sell_price": [99.0]})
    if problem == "duplicate_origin":
        prices = pd.concat([prices.assign(d="d_2")] * 2, ignore_index=True)
    elif problem == "missing_column":
        prices = prices.drop(columns="sell_price")
    with pytest.raises(ValueError):
        m5_price_at_origin(prices, series_id="a", origin_day=2)
