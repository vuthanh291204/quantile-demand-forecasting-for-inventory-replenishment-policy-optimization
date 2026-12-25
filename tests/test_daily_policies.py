"""Daily-origin causality, buffer isolation and inventory accounting."""
import numpy as np
import pandas as pd
import pytest

from src.data.common_window_features import _common_snapshots
from src.data.features import FeatureConfig
from src.data.split import SplitConfig
from src.simulation.daily_policy_comparison import (
    METHODS,
    choose,
    policy_parts,
    summarize,
    sweep,
    thresholds,
)
from src.simulation.daily_policy_inputs import components, forecast_grid
from src.simulation.inventory import simulate_inventory
from src.simulation.metrics import load_inventory_cost_config


def test_daily_features_do_not_see_later_sales_or_price():
    split = SplitConfig(1, 60, 88, 116, 28)
    days = np.arange(1, 99)
    cfg = FeatureConfig()
    frame = pd.DataFrame({
        "d": [f"d_{d}" for d in days], "date": pd.date_range("2015-01-01", periods=len(days)),
        "id": "a", "sales": (days % 8).astype(float), "sell_price": 2.,
        "item_id": "a", "dept_id": "FOODS_1", "store_id": "WI_1", "state_id": "WI",
        "event_name_1": None, "event_type_1": None, "event_name_2": None, "event_type_2": None,
        "snap_CA": 1, "snap_TX": 0, "snap_WI": 0,
    })

    def grid():
        wide = frame.pivot(index="id", columns="d", values="sales")
        panel = (*_common_snapshots(frame, 1, cfg), wide, pd.Series(False, index=days))
        return forecast_grid(panel, split, cfg, 60, 62)

    before = grid()
    assert len(before) == 30 and "sales" not in before
    frame.loc[days > 61, ["sales", "sell_price"]] = 9999.
    after = grid()
    pd.testing.assert_frame_equal(before.iloc[:20], after.iloc[:20])
    assert not before.iloc[20:].equals(after.iloc[20:])


def test_e5_buffer_and_nonoverlapping_point_spans():
    frame = pd.DataFrame({"id": "a", "origin_day": 60, "horizon": range(1, 11),
                          "point": range(1, 11), "q05": 0., "q50": 2.,
                          "q90": [5., 6., 2.] + [100.] * 7, "q95": 2.})
    result = components(frame, 1.1).iloc[0]
    assert result.point_lead == 6
    assert result.point_cover == 49
    assert result.e5_spread == 5
    with pytest.raises(ValueError, match="horizons"):
        components(frame.iloc[:-1], 1.)


def fixture():
    split = SplitConfig(1, 60, 88, 116, 28)
    data = {"ids": ("a",), "demand": (np.arange(88) % 5)[None, :],
            "closed": np.zeros(88, bool), "prices": np.array([3.])}
    inputs = pd.DataFrame({"id": "a", "origin_day": range(61, 89), "model_cutoff": 60,
                           "point_lead": 4., "point_cover": 10., "factor": 1.25, "e5_spread": 7.})
    return split, data, inputs


def test_only_p3_changes_with_e5_and_only_p2_p3b_scale_point():
    split, data, inputs = fixture()
    parts = policy_parts(inputs, data, split)
    changed = policy_parts(inputs.assign(e5_spread=12.), data, split)
    for method in METHODS:
        s, target = thresholds(parts[method], [.5])
        after, _ = thresholds(changed[method], [.5])
        assert np.all(target > s)
        assert np.array_equal(s, after) == (method in ["H", "P1", "P2"])
    for a, b in [("P1", "P3a"), ("P2", "P3b")]:
        np.testing.assert_array_equal(thresholds(parts[a], [0]), thresholds(parts[b], [0]))
    s, target = thresholds(parts["P3b"], [.5])
    assert (s == 9).all() and (target == 22).all()
    with pytest.raises(ValueError, match="before"):
        policy_parts(inputs.assign(model_cutoff=62), data, split)


def test_sweep_matches_daily_ledger_and_never_resets():
    split, data, inputs = fixture()
    parts = policy_parts(inputs, data, split)
    costs = load_inventory_cost_config()
    rows = sweep(data, split, parts, costs, 61, 88, {m: [.45] for m in METHODS})
    assert rows.initial_stock.nunique() == 1
    for row in rows.itertuples():
        s, target = thresholds(parts[row.method], [.45])

        def policy(state, levels=s, targets=target):
            t = state.day - 61
            pos = state.inventory_position
            return int(targets[0, 0, t] - pos) if pos <= levels[0, 0, t] else 0

        ledger = simulate_inventory(data["demand"][0, 60:].tolist(), initial_stock=row.initial_stock,
                                    start_day=61, lead_time_days=3, policy=policy).daily
        assert ledger.fulfilled.sum() == row.total_fulfilled
        assert ledger.order_placed.sum() == row.total_ordered
        assert ledger.closing_stock.sum() == row.closing_stock_unit_days
        assert row.cost_usd == pytest.approx(ledger.closing_stock.sum() * 3 * .2 / 365)
    early = sweep(data, split, parts, costs, 61, 74, {m: [.45] for m in METHODS})
    data["demand"][:, 74:] = 1000
    altered = sweep(data, split, policy_parts(inputs, data, split), costs, 61, 74,
                    {m: [.45] for m in METHODS})
    pd.testing.assert_frame_equal(early, altered)


def test_service_floor_and_infeasible_candidates():
    split, data, inputs = fixture()
    rows = sweep(data, split, policy_parts(inputs, data, split), load_inventory_cost_config(),
                 61, 88, {m: [0., 1.] for m in METHODS})
    table = summarize(rows, 28, .95)
    table["pooled_fill"] = np.where(table.k.eq(0), .949, .96)
    table.loc[table.method.eq("P1"), "pooled_fill"] = .94
    result = choose(table, .95)
    assert result.loc[result.feasible, "k"].eq(1.).all()
    assert result.loc[~result.feasible, "method"].tolist() == ["P1"]
