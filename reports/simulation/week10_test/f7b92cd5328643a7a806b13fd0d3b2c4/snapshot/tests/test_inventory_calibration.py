"""Independent oracle checks for batch arithmetic, causal levels and selection."""

from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from src.data.split import SplitConfig
from src.forecast.inventory_validation import cumulative_validation_diagnostics
from src.simulation.calibration import (
    CalibrationConfig,
    build_candidate_levels,
    choose_candidates,
    historical_statistics,
    prepare_calibration_data,
    simulate_candidates,
)
from src.simulation.historical_policy import HistoricalSSConfig, fit_historical_ss
from src.simulation.holding_cost import HoldingCostConfig
from src.simulation.inventory import simulate_inventory
from src.simulation.metrics import InventoryCostConfig, evaluate_inventory
from src.simulation.policies import FixedReorderPolicy, SSPolicy
from src.simulation.run_calibration import (
    candidate_results,
    replay_selected,
    summarize_selection,
)


@pytest.mark.parametrize("lead", [1, 3, 15])
def test_batch_arithmetic_matches_original_simulator_for_every_candidate_and_series(lead):
    rng = np.random.default_rng(29)
    c, n, days = 4, 3, 11
    closed = np.array([False, True, False, False, False, False, True, False, False, False, False])
    demand = rng.integers(0, 8, size=(n, days))
    demand[:, closed] = 0
    initial = rng.integers(0, 12, size=n)
    levels = rng.integers(0, 10, size=(c, n, days))
    actions = levels + rng.integers(1, 8, size=(c, n, days))
    for i in range(2):
        levels[i] = levels[i, :, :1]
        actions[i] = rng.integers(1, 8, size=(n, 1))
    fixed = np.array([True, True, False, False])
    result = simulate_candidates(demand, initial, lead, levels, actions, fixed, closed)
    costs = InventoryCostConfig(HoldingCostConfig(0.20, 365), 0.25)
    for i in range(c):
        for j in range(n):
            if fixed[i]:
                policy = FixedReorderPolicy(int(levels[i, j, 0]), int(actions[i, j, 0]),
                                            frozenset((np.flatnonzero(closed) + 1).tolist()))
            else:
                def policy(state, ci=i, si=j):
                    t = state.day - 1
                    if closed[t]:
                        return 0
                    return SSPolicy(int(levels[ci, si, t]), int(actions[ci, si, t]))(state)
            expected = simulate_inventory(demand[j], initial_stock=int(initial[j]),
                                           lead_time_days=lead, policy=policy)
            summary = evaluate_inventory(expected.daily.assign(is_closed=closed), unit_value=10,
                                          cost_config=costs, target_fill_rate=0.95).summary
            for name in result:
                target = expected.daily["received"].sum() if name == "total_received" else summary[name]
                assert result[name][i, j] == target


@pytest.fixture
def tiny_calibration():
    split = SplitConfig(1, 60, 68, 76, 8)
    cfg = CalibrationConfig(2, 4, 14, 3, 1.0, (7, 14), (0.0, 1.0), (1, 3), (0.5, 0.95), (0.5, 1.0))
    parts = []
    for name, scale in (("a", 1), ("b", 2)):
        values = np.tile([1, 3, 2, 4], 20) * scale
        if name == "b":
            values[60:] = 0
        parts.append(pd.DataFrame({"id": name, "d": [f"d_{d}" for d in range(1, 81)],
                                   "date": pd.date_range("2015-05-01", periods=80),
                                   "sales": values, "sell_price": 2.0 * scale}))
    long = pd.concat(parts, ignore_index=True)
    forecasts = pd.DataFrame([
        {"id": series, "origin_day": day, "period_days": p, "end_day": day + p,
         "fit_end_day": 60 if day <= 64 else 64, "target": "cumulative_demand",
         "q50_sum": float(p), "q95_sum": float(3*p),
         "q50_sum_raw": float(p), "q95_sum_raw": float(3*p)}
        for series in ("a", "b") for day in range(61, 69) for p in cfg.period_days
    ])
    return long, split, cfg, forecasts


def test_vectorized_statistics_match_historical_fit_and_ignore_future(tiny_calibration):
    long, split, cfg, _ = tiny_calibration
    data = prepare_calibration_data(long, split)
    days = [60, 61, 64]
    for w in cfg.history_days:
        stats = historical_statistics(data["demand"], np.array(days)-1, w, 2)
        for j, name in enumerate(data["ids"]):
            for k, day in enumerate(days):
                scalar_policy, info = fit_historical_ss(long, split, series_id=name, origin_day=day,
                                                        lead_time_days=2, config=HistoricalSSConfig(w, 1, 3))
                for field, reference in (("mean_daily", "mean_daily_demand"),
                                         ("mean_lead", "mean_lead_demand"), ("std_lead", "std_lead_demand")):
                    assert stats[field][j, k] == pytest.approx(info[reference], abs=1e-12)
                s = int(np.ceil(stats["mean_lead"][j, k] + stats["std_lead"][j, k]))
                S = s + max(1, int(np.ceil(stats["mean_daily"][j, k] * 3)))
                assert (s, S) == (scalar_policy.reorder_point, scalar_policy.order_up_to)
    changed = data["demand"].copy()
    changed[:, 61:] = 9999
    expected = historical_statistics(data["demand"], np.array([60]), 14, 2)
    actual = historical_statistics(changed, np.array([60]), 14, 2)
    for key in expected:
        np.testing.assert_array_equal(expected[key], actual[key])


def test_candidate_search_replays_winners_and_keeps_undefined_service(tiny_calibration):
    long, split, cfg, forecasts = tiny_calibration
    data = prepare_calibration_data(long, split)
    levels, actions, records, initial = build_candidate_levels(data, split, cfg, forecasts)
    assert records.groupby("policy").size().to_dict() == {"fixed": 8, "historical": 8, "quantile": 8}
    costs = InventoryCostConfig(HoldingCostConfig(0.20, 365), 0.25)
    candidates = candidate_results(data, split, cfg, levels, actions, records, initial, costs)
    selected = choose_candidates(candidates, 0.95)
    assert len(selected) == 6
    assert selected.loc[selected["id"].eq("b"), "status"].eq("no_demand").all()
    ledgers, verified = replay_selected(selected, data, split, cfg, levels, actions, initial, costs, 0.95, forecasts)
    assert verified == 6 and len(ledgers) == 6 * 8
    summary = summarize_selection(selected)
    assert summary["common_feasible_series"] == 1
    assert all(v["n_no_demand"] == 1 for v in summary["policies"].values())
    # A future test demand or future price must not alter the validation data/valuation.
    changed = long.copy()
    later = changed["d"].str.slice(2).astype(int).gt(split.valid_end)
    changed.loc[later, "sales"] = 999999
    changed.loc[changed["d"].str.slice(2).astype(int).gt(split.train_end), "sell_price"] = np.inf
    another = prepare_calibration_data(changed, split)
    np.testing.assert_array_equal(data["demand"], another["demand"])
    np.testing.assert_array_equal(data["prices"], another["prices"])


def test_selection_never_chooses_cheaper_infeasible_and_has_deterministic_ties():
    candidates = pd.DataFrame([
        {"id": "a", "policy": "fixed", "candidate_id": "cheap", "unit_fill_rate": .94, "total_cost": 1, "n_orders": 1},
        {"id": "a", "policy": "fixed", "candidate_id": "overshoot", "unit_fill_rate": 1., "total_cost": 2, "n_orders": 1},
        {"id": "a", "policy": "fixed", "candidate_id": "winner", "unit_fill_rate": .95, "total_cost": 2, "n_orders": 2},
        {"id": "a", "policy": "historical", "candidate_id": "fail", "unit_fill_rate": .94, "total_cost": 1, "n_orders": 1},
    ])
    result = choose_candidates(candidates, .95).set_index("policy")
    assert result.loc["fixed", "candidate_id"] == "winner"
    assert result.loc["historical", "status"] == "no_feasible_candidate"
    assert pd.isna(result.loc["historical", "total_cost"])
    assert result.loc["historical", "best_observed_fill"] == .94


def test_forecast_diagnostics_exclude_totals_extending_into_test(tiny_calibration):
    long, split, cfg, forecasts = tiny_calibration
    data = prepare_calibration_data(long, split)
    scores = cumulative_validation_diagnostics(forecasts, data, split, cfg.quantiles)
    expected = {p: 2 * max(8-p, 0) for p in cfg.period_days}
    for row in scores.itertuples():
        assert row.n_observations == expected[row.period_days]
    changed = forecasts.copy()
    changed.loc[changed["end_day"].gt(split.valid_end), ["q50_sum", "q95_sum"]] = 999999
    pd.testing.assert_frame_equal(scores, cumulative_validation_diagnostics(changed, data, split, cfg.quantiles))


@pytest.mark.parametrize("field,value", [("lead_time_days", 0), ("history_days", (2,)),
                                         ("forecast_scales", (0.,)), ("quantiles", (1.,)),
                                         ("order_cover_days", (3, 1))])
def test_invalid_calibration_protocol_is_rejected(tiny_calibration, field, value):
    _, _, cfg, _ = tiny_calibration
    with pytest.raises(ValueError):
        replace(cfg, **{field: value})
