"""Past-only selection, explicit refusal and service-aware development gates."""

import numpy as np
import pandas as pd
import pytest

from src.simulation.calibration import simulate_candidates
from src.simulation.holding_cost import HoldingCostConfig
from src.simulation.metrics import InventoryCostConfig
from src.simulation.policy_selection import (
    adoption_gate,
    attach_evaluation,
    initial_from_past,
    select_from_past,
    summarize_evaluation,
)
from src.simulation.run_calibration import candidate_results
from src.simulation.run_policy_selection import calibrate_past_episode, replay_choices


def calibration_fixture():
    return pd.DataFrame([{"id": name, "candidate_id": policy + suffix, "policy": policy,
                          "total_demand": demand, "unit_fill_rate": fill,
                          "total_cost": cost, "n_orders": orders}
                         for name, demand in [("a", 100), ("b", 0)]
                         for policy, cost in [("fixed", 5.), ("historical", 3.), ("quantile", 2.)]
                         for suffix, fill, orders in [("_1", .96 if demand else np.nan, 2),
                                                      ("_2", .8 if demand else np.nan, 1)]])


def test_combined_chooses_feasible_past_candidate_and_no_demand_refuses():
    candidates = calibration_fixture()
    choices = select_from_past(candidates, .95)
    assert len(choices) == 8
    union = choices.loc[choices.id.eq("a") & choices.method.eq("combined")].iloc[0]
    assert union.candidate_id == "quantile_1" and union.source_policy == "quantile"
    assert choices.loc[choices.id.eq("b"), "candidate_id"].isna().all()
    assert choices.loc[choices.id.eq("b"), "calibration_status"].eq("no_demand").all()


def test_combined_falls_back_to_other_family_but_no_feasible_is_not_recommended():
    candidates = calibration_fixture()
    candidates.loc[candidates.policy.eq("quantile"), "unit_fill_rate"] = .7
    choice = select_from_past(candidates, .95)
    assert choice.loc[choice.id.eq("a") & choice.method.eq("combined"), "source_policy"].iloc[0] == "historical"
    assert choice.loc[choice.method.eq("quantile"), "candidate_id"].isna().all()
    candidates["unit_fill_rate"] = .8
    choice = select_from_past(candidates, .95)
    assert choice.candidate_id.isna().all()
    assert choice.calibration_status.eq("no_feasible_candidate").all()


def test_exact_ties_use_lower_feasible_fill_then_orders_then_id():
    candidates = calibration_fixture()
    candidates["total_cost"] = 1.
    candidates.loc[candidates.id.eq("a"), "unit_fill_rate"] = [.97, .96, .96, .96, .98, .96]
    choice = select_from_past(candidates.sample(frac=1, random_state=29), .95)
    assert choice.loc[choice.id.eq("a") & choice.method.eq("combined"), "candidate_id"].iloc[0] == "fixed_2"


def test_future_outcomes_do_not_change_frozen_choices_and_failures_remain():
    choices = select_from_past(calibration_fixture(), .95)
    future = calibration_fixture().drop(columns=["total_cost", "unit_fill_rate", "n_orders"]).assign(
        total_fulfilled=90, unit_fill_rate=.9, total_cost=1., holding_cost=1., ordering_cost=0.,
        n_orders=1, stockout_days=1, ending_stock=1, ending_on_order=1)
    before = choices.copy(deep=True)
    evaluated = attach_evaluation(choices, future, .95)
    assert evaluated.loc[evaluated.id.eq("a"), "evaluation_status"].eq("target_missed").all()
    future["total_cost"] = 99999.
    attach_evaluation(choices, future, .95)
    pd.testing.assert_frame_equal(choices, before)


def test_initial_stock_only_uses_history_at_or_before_cutoff():
    demand = np.array([[1, 1, 3, 3, 10000, 10000]])
    actual = initial_from_past(demand, 3, 2, history_days=4, cover_days=3, safety=1.)
    # Last-four mean=2, lead sums=[2,4,6], sample std=2 => ceil(2*5+2)=12.
    assert actual.tolist() == [12]
    demand[:, 4:] = 0
    assert initial_from_past(demand, 3, 2, history_days=4, cover_days=3, safety=1.).tolist() == [12]


def evaluation_fixture():
    rows = []
    for name in ("a", "b"):
        for method in ("combined", "historical"):
            rows.append({"id": name, "method": method, "calibration_status": "selected",
                         "evaluation_status": "target_met", "total_demand": 100., "total_fulfilled": 96.,
                         "unit_fill_rate": .96, "total_cost": 1. if method == "combined" else 2.})
    return pd.DataFrame(rows)


def test_gate_compares_same_preselected_ids_and_detects_service_cost_tradeoff():
    frame = evaluation_fixture()
    gate, summary = adoption_gate(frame)
    assert gate["passed"] and gate["n_common_calibration_selected"] == 2
    assert set(summary.n_total) == {2}
    frame.loc[frame.method.eq("combined"), ["unit_fill_rate", "total_fulfilled", "evaluation_status"]] = [.9, 90, "target_missed"]
    gate, _ = adoption_gate(frame)
    assert not gate["passed"] and gate["checks"]["strictly_lower_total_cost"]
    assert not gate["checks"]["no_fewer_target_met"]
    assert not gate["checks"]["no_lower_macro_fill"]
    assert not gate["checks"]["no_lower_pooled_fill"]


def test_evaluation_failures_are_not_removed_from_common_cohort():
    frame = evaluation_fixture()
    frame.loc[frame.id.eq("b") & frame.method.eq("combined"), "evaluation_status"] = "target_missed"
    gate, summary = adoption_gate(frame)
    assert gate["n_common_calibration_selected"] == 2
    assert summary.loc[summary.method.eq("combined"), "n_target_missed"].iloc[0] == 1
    frame.loc[frame.method.eq("historical"), "calibration_status"] = "no_feasible_candidate"
    gate, _ = adoption_gate(frame)
    assert gate["n_common_calibration_selected"] == 0 and not gate["passed"]


def test_no_demand_in_evaluation_keeps_cost_and_null_service():
    frame = evaluation_fixture()
    frame[["total_demand", "total_fulfilled"]] = 0.
    frame["unit_fill_rate"] = np.nan
    frame["evaluation_status"] = "no_demand"
    result = summarize_evaluation(frame)
    assert result.n_no_demand.eq(2).all() and result.macro_fill.isna().all()
    assert result.pooled_fill.isna().all() and result.total_cost.gt(0).all()
    assert not adoption_gate(frame)[0]["passed"]


def test_missing_selected_evaluation_path_is_rejected():
    choices = select_from_past(calibration_fixture(), .95)
    empty = pd.DataFrame(columns=["id", "candidate_id", "total_demand", "total_fulfilled", "unit_fill_rate",
                                  "total_cost", "holding_cost", "ordering_cost", "n_orders", "stockout_days",
                                  "ending_stock", "ending_on_order"])
    with pytest.raises(ValueError, match="no evaluation"):
        attach_evaluation(choices, empty, .95)


def test_canonical_replay_and_batch_agree_after_episode_reset():
    from types import SimpleNamespace

    # Four absolute days: calibration=1..2, evaluation=3..4; new common stock=5.
    data = {"ids": ("a",), "demand": np.array([[2, 3, 4, 2]]), "prices": np.array([10.]),
            "dates": pd.date_range("2015-01-01", periods=4).to_numpy(), "closed": np.zeros(4, dtype=bool)}
    grid = pd.DataFrame({"candidate_id": ["fixed_1", "historical_1", "quantile_1"],
                         "policy": ["fixed", "historical", "quantile"]})
    levels = np.full((3, 1, 4), 3, dtype=np.int64)
    actions = np.array([[[4] * 4], [[8] * 4], [[9] * 4]])
    costs = InventoryCostConfig(HoldingCostConfig(.2, 365), .1)
    cfg = SimpleNamespace(lead_time_days=2)
    split = SimpleNamespace(train_end=2, first_day=1)
    candidates = candidate_results(data, split, cfg, levels[:, :, 2:], actions[:, :, 2:], grid, np.array([5]), costs)
    choices = pd.DataFrame({"id": ["a"] * 4, "candidate_id": ["fixed_1", "historical_1", "quantile_1", "quantile_1"],
                            "calibration_status": ["selected"] * 4})
    ledgers, verified = replay_choices(choices, candidates, data, 3, 4, 2, grid, levels, actions, np.array([5]), costs, .95, 1)
    assert verified == 3 and len(ledgers) == 6
    assert ledgers.groupby("candidate_id").first().opening_stock.eq(5).all()
    oracle = simulate_candidates(data["demand"][:, 2:], np.array([5]), 2, levels[:, :, 2:], actions[:, :, 2:],
                                 grid.policy.eq("fixed").to_numpy(), data["closed"][2:])
    assert oracle["total_fulfilled"].ravel().tolist() == [5, 5, 5]


def test_change_all_later_labels_and_thresholds_cannot_change_past_choices():
    from types import SimpleNamespace

    from src.data.split import SplitConfig

    split = SplitConfig(1, 2, 6, 10, 2)
    data = {"ids": ("a",), "demand": np.array([[1, 1, 2, 1, 999, 999]]),
            "observed": np.array([[1, 1, 2, 1, 999, 999]]), "prices": np.array([10.]),
            "dates": pd.date_range("2015-01-01", periods=6).to_numpy(), "closed": np.zeros(6, dtype=bool)}
    grid = pd.DataFrame({"candidate_id": ["fixed_1", "historical_1", "quantile_1"],
                         "policy": ["fixed", "historical", "quantile"]})
    levels = np.full((3, 1, 4), 3, dtype=np.int64)
    actions = np.array([[[4] * 4], [[8] * 4], [[9] * 4]])
    costs = InventoryCostConfig(HoldingCostConfig(.2, 365), 0.)
    cfg = SimpleNamespace(lead_time_days=2)
    a = calibrate_past_episode(data, split, cfg, levels, actions, grid, np.array([5]), costs, 4)
    assert a.n_calendar_days.eq(2).all() and a.total_demand.eq(3).all()
    data["demand"][:, 4:] = 0
    data["observed"][:, 4:] = 0
    levels[:, :, 2:] = 10000
    actions[:, :, 2:] = 20000
    b = calibrate_past_episode(data, split, cfg, levels, actions, grid, np.array([5]), costs, 4)
    pd.testing.assert_frame_equal(a, b)
    pd.testing.assert_frame_equal(select_from_past(a, .95), select_from_past(b, .95))
