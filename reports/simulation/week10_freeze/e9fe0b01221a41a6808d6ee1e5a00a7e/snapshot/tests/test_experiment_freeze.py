"""Known-past state, no-recommendation semantics and complete freeze coverage."""

from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from src.simulation.experiment_freeze import (
    annotate_test_state,
    audit_freeze,
    freeze_selections,
)
from src.simulation.run_experiment_freeze import load_past_inputs, run_freeze


@pytest.fixture
def frozen_case():
    rows = []
    for name in ("a", "b"):
        for policy in ("fixed", "historical", "quantile"):
            status = "selected" if name == "a" and policy != "quantile" else "no_demand" if name == "b" else "no_feasible_candidate"
            rows.append({"id": name, "policy": policy, "status": status, "candidate_id": policy + "_1",
                         "history_days": 4., "safety_multiplier": 1., "order_cover_days": 3.,
                         "quantile": .95, "forecast_scale": 1., "unit_fill_rate": 1. if name == "a" else np.nan,
                         "total_cost": 2., "feasible_candidates": int(status == "selected"),
                         "best_observed_fill": 1. if name == "a" else np.nan})
    selected = pd.DataFrame(rows)
    paths = pd.DataFrame({"id": ["a", "b"], "total_demand": [6, 0]})
    scenario = {"scenario_id": "s1", "lead_time_days": 2, "annual_holding_rate": .2,
                "fixed_order_cost": 0., "target_fill_rate": .95}
    data = {"ids": ("a", "b"), "demand": np.array([[0, 0, 1, 1, 3, 3], [0, 0, 0, 0, 0, 0]])}
    split = SimpleNamespace(first_day=1, valid_end=6)
    config = SimpleNamespace(lead_time_days=2, initial_history_days=4, initial_cover_days=3, initial_safety_multiplier=1.)
    return selected, paths, scenario, data, split, config


def make_frozen(case):
    selected, paths, scenario, data, split, config = case
    return annotate_test_state(freeze_selections(selected, paths, scenario), data, split, config, [10., 20.])


def test_no_demand_and_infeasible_never_become_test_recommendations(frozen_case):
    frozen, _ = make_frozen(frozen_case)
    assert len(frozen) == 6 and frozen.validated_recommendation.sum() == 2
    absent = frozen.loc[~frozen.validated_recommendation]
    assert absent.candidate_id.isna().all() and absent.validation_cost.isna().all()
    assert absent.test_fixed_order_quantity.isna().all()
    assert absent.validation_demand.tolist() == [6, 0, 0, 0]


def test_test_stock_fixed_rq_and_value_have_hand_oracles(frozen_case):
    frozen, state = make_frozen(frozen_case)
    # Past last four=[1,1,3,3]: mean=2, lead totals=[2,4,6], std=2.
    # Initial=ceil(2*(2+3)+1*2)=12; r=ceil(4+1*2)=6; Q=ceil(2*3)=6.
    row = frozen.loc[frozen.id.eq("a") & frozen.policy.eq("fixed")].iloc[0]
    assert row.test_initial_stock == 12 and row.test_fixed_reorder_point == 6 and row.test_fixed_order_quantity == 6
    assert row.test_unit_value == 10. and row.test_valuation_day == 6
    assert state.test_initial_on_order.eq(0).all()
    assert frozen.loc[frozen.policy.eq("historical"), "test_fixed_reorder_point"].isna().all()


def test_complete_cohorts_keep_unrecommended_rows(frozen_case):
    frozen, _ = make_frozen(frozen_case)
    summary, cohorts = audit_freeze(frozen, pd.DataFrame([frozen_case[2]]), ["a", "b"])
    assert len(summary) == 3 and summary.n_series.eq(2).all()
    assert not cohorts.common_validation_recommendation.any()
    assert summary.n_no_demand.sum() == 3 and summary.n_no_feasible_candidate.sum() == 1


@pytest.mark.parametrize("corruption", ["missing", "duplicate", "target", "scenario", "price", "recommendation"])
def test_corrupt_or_incomplete_freezes_are_rejected(frozen_case, corruption):
    frozen, _ = make_frozen(frozen_case)
    if corruption == "missing":
        frozen = frozen.iloc[1:]
    elif corruption == "duplicate":
        frozen = pd.concat([frozen, frozen.iloc[:1]])
    elif corruption == "target":
        frozen.loc[0, "validation_fill_rate"] = .9
    elif corruption == "scenario":
        frozen.loc[0, "lead_time_days"] = 3
    elif corruption == "price":
        frozen.loc[0, "test_unit_value"] = 999.
    else:
        frozen.loc[~frozen.validated_recommendation, "candidate_id"] = "bad"
    with pytest.raises(ValueError):
        audit_freeze(frozen, pd.DataFrame([frozen_case[2]]), ["a", "b"])


def test_test_state_rejects_future_labels_and_invalid_prices(frozen_case):
    selected, paths, scenario, data, split, cfg = frozen_case
    frozen = freeze_selections(selected, paths, scenario)
    future_data = {**data, "demand": np.pad(data["demand"], ((0, 0), (0, 1)), constant_values=999999)}
    with pytest.raises(ValueError, match="pre-test observation prefix"):
        annotate_test_state(frozen, future_data, split, cfg, [10., 20.])
    with pytest.raises(ValueError, match="positive valuation"):
        annotate_test_state(frozen, data, split, cfg, [0., 20.])


def test_past_loader_never_reads_sales_or_prices_after_validation(tmp_path):
    path = tmp_path / "data.parquet"
    pd.DataFrame({"id": "a", "d": ["d_1", "d_2", "d_3"], "date": pd.date_range("2015-01-01", periods=3),
                  "sales": [1, 2, 999999], "sell_price": [10., 10., -999.], "volume_group": 999}).to_parquet(path)
    frame = load_past_inputs(path, SimpleNamespace(first_day=1, valid_end=2))
    assert frame.d.tolist() == ["d_1", "d_2"] and frame.sales.sum() == 3
    assert "volume_group" not in frame


def test_stage_cannot_silently_become_ready_for_test(tmp_path):
    config = tmp_path / "bad.toml"
    config.write_text('[sources]\nsensitivity_run="' + 'a'*32 + '"\n[freeze]\nstage="ready_for_test"\n')
    with pytest.raises(ValueError, match="candidate freeze protocol"):
        run_freeze(config, tmp_path / "out")
    assert not (tmp_path / "out").exists()
