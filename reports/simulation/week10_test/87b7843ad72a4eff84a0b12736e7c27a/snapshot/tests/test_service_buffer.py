"""Fixed-cohort gates prevent service buffers from hiding rejected SKUs."""

import json

import numpy as np
import pandas as pd
import pytest

from src.forecast.demo_artifacts import sha256
from src.simulation.policy_selection import select_from_past
from src.simulation.run_service_buffer import (
    compare_reference,
    run_trial,
    verify_selection_source,
    write_report,
)
from src.simulation.service_buffer import fixed_reference_gate


def reference_fixture():
    return pd.DataFrame([{"id": name, "method": "historical", "calibration_status": "selected",
                          "evaluation_status": "target_met", "total_demand": 100., "total_fulfilled": 96.,
                          "unit_fill_rate": .96, "total_cost": 2.} for name in ("a", "b")])


def candidate_fixture():
    return reference_fixture().assign(method="combined", total_cost=1.)


def test_full_reference_coverage_same_service_lower_cost_passes():
    gate, summary = fixed_reference_gate(candidate_fixture(), reference_fixture())
    assert gate["passed"] and gate["n_reference"] == gate["n_reference_recommended"] == 2
    assert gate["cost_change_usd"] == -2. and gate["relative_cost_change"] == -.5
    assert summary.n_total.eq(2).all()


def test_rejecting_hard_sku_cannot_manufacture_savings_or_change_denominator():
    candidate = candidate_fixture()
    candidate.loc[candidate.id.eq("b"), "calibration_status"] = "no_feasible_candidate"
    candidate.loc[candidate.id.eq("b"), "evaluation_status"] = "no_recommendation"
    candidate.loc[candidate.id.eq("b"), ["total_demand", "total_fulfilled", "unit_fill_rate", "total_cost"]] = np.nan
    gate, summary = fixed_reference_gate(candidate, reference_fixture())
    assert not gate["passed"] and gate["n_reference"] == 2 and gate["n_reference_recommended"] == 1
    assert gate["cost_change_usd"] is None and gate["relative_cost_change"] is None
    assert not gate["checks"]["strictly_lower_total_cost"]
    assert not gate["checks"]["no_lower_macro_fill"]
    assert summary.n_total.eq(2).all()


def test_evaluation_failure_stays_in_reference_cohort():
    candidate = candidate_fixture()
    candidate.loc[candidate.id.eq("b"), ["unit_fill_rate", "total_fulfilled", "evaluation_status"]] = [.8, 80, "target_missed"]
    gate, summary = fixed_reference_gate(candidate, reference_fixture())
    assert not gate["passed"] and gate["n_reference_recommended"] == 2
    assert not gate["checks"]["no_fewer_target_met"]
    assert summary.loc[summary.method.eq("combined"), "n_target_missed"].iloc[0] == 1


def test_missing_reference_row_is_rejected_instead_of_silently_intersecting():
    with pytest.raises(ValueError, match="Do not drop"):
        fixed_reference_gate(candidate_fixture().iloc[:1], reference_fixture())


def test_different_evaluation_demand_cannot_be_compared_as_policy_effect():
    with pytest.raises(ValueError, match="identical evaluation demand"):
        fixed_reference_gate(candidate_fixture().assign(total_demand=99.), reference_fixture())


def test_no_demand_and_zero_cost_do_not_create_fake_ratios():
    reference = reference_fixture().assign(total_demand=0., total_fulfilled=0., unit_fill_rate=np.nan,
                                          evaluation_status="no_demand", total_cost=0.)
    candidate = reference.assign(method="combined")
    gate, summary = fixed_reference_gate(candidate, reference)
    assert not gate["passed"] and gate["relative_cost_change"] is None
    assert summary.pooled_fill.isna().all() and summary.macro_fill.isna().all()


def test_higher_calibration_threshold_is_not_a_changed_future_target():
    candidates = pd.DataFrame([{"id": "a", "candidate_id": family + suffix, "policy": family,
                                 "total_demand": 100, "unit_fill_rate": fill, "total_cost": cost, "n_orders": 1}
                                for family in ("fixed", "historical", "quantile")
                                for suffix, fill, cost in [("_1", .96, 1.), ("_2", .99, 2.)]])
    low = select_from_past(candidates, .95)
    high = select_from_past(candidates, .98)
    full = select_from_past(candidates, 1.)
    assert low.candidate_id.str.endswith("_1").all()
    assert high.candidate_id.str.endswith("_2").all()
    assert full.candidate_id.isna().all()
    assert full.calibration_status.eq("no_feasible_candidate").all()


def test_reference_reproduction_is_order_independent_but_exact():
    saved = pd.DataFrame({"id": ["a", "b"], "cost": [1., 2.]})
    compare_reference(saved.iloc[::-1].assign(profile=.95), saved, ["id"])
    changed = saved.copy()
    changed.loc[0, "cost"] += 1e-10
    with pytest.raises(AssertionError):
        compare_reference(changed, saved, ["id"])


def test_selection_source_checksum_and_wrong_batch_are_rejected(tmp_path):
    path = tmp_path / ("a" * 32)
    path.mkdir()
    (path / "choices.csv").write_text("id,candidate\na,q1\n", encoding="utf-8")
    info = {"status": "FINISHED", "run_id": path.name, "source_run": "batch", "test_evaluated": False,
            "selection_uses_evaluation_labels": False, "artifact_sha256": {"choices.csv": sha256(path / "choices.csv")}}
    (path / "run_info.json").write_text(json.dumps(info), encoding="utf-8")
    assert verify_selection_source(path, "batch")["status"] == "FINISHED"
    with pytest.raises(ValueError, match="same batch"):
        verify_selection_source(path, "wrong")
    (path / "choices.csv").write_text("changed", encoding="utf-8")
    with pytest.raises(ValueError, match="checksum"):
        verify_selection_source(path, "batch")


def test_trial_rejects_grid_expansion_before_loading_sources(tmp_path):
    config = tmp_path / "bad.toml"
    config.write_text('[sources]\nsensitivity_run="' + 'a'*32 + '"\nselection_run="' + 'b'*32 + '"\n'
                      '[experiment]\nsplit="valid"\ncalibration_thresholds=[0.95,0.97,0.98,1.0]\n[gate]\nx=true\n')
    with pytest.raises(ValueError, match="three-profile"):
        run_trial(config, tmp_path / "out")
    assert not (tmp_path / "out").exists()


def test_report_includes_every_profile_and_coverage_caveat(tmp_path):
    candidate, reference = candidate_fixture(), reference_fixture()
    gates, summaries = [], []
    for threshold in (.95, .98, 1.):
        gate, summary = fixed_reference_gate(candidate, reference)
        gates.append({"calibration_threshold": threshold, **gate})
        summaries.append(summary.assign(calibration_threshold=threshold))
    frame = pd.concat(summaries, ignore_index=True)
    write_report(tmp_path, gates, frame, frame, {"sensitivity_run": "source", "selection_run": "prior"})
    text = (tmp_path / "report.html").read_text(encoding="utf-8")
    assert text.count("<table") == 3 and "chênh tổng tiền để null" in text
    assert "0.95" in text and "0.98" in text and "1" in text
