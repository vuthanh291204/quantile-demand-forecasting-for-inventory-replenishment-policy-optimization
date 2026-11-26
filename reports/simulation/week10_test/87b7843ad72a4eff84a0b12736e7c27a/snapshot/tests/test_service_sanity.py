"""Hand-checked invented curves and deliberately broken selections/source files."""

import json
from dataclasses import asdict

import numpy as np
import pandas as pd
import pytest

from src.simulation.metrics import ServiceConfig
from src.simulation.service_sanity import (
    audit_service_targets,
    load_calibration_source,
    select_service_targets,
    validate_candidates,
    verify_primary_selection,
)

TARGETS = (.90, .95, .98)


@pytest.fixture
def candidates():
    rows = []
    # Invented outcomes, not M5 measurements. Holding coefficient = 1 USD/unit/day.
    curves = {
        "increasing": ([90, 95, 98, 100], [1, 2, 4, 4]),
        "plateau": ([80, 96, 99, 100], [0, 2, 2, 4]),
        "limited": ([85, 92, 94, 94], [1, 2, 3, 4]),
        "no_demand": ([0, 0, 0, 0], [0, 1, 2, 3]),
    }
    for policy in ("fixed", "historical", "quantile"):
        for series_id, (filled, costs) in curves.items():
            demand = 0 if series_id == "no_demand" else 100
            for i, (units, cost) in enumerate(zip(filled, costs)):
                rows.append({
                    "id": series_id, "policy": policy, "candidate_id": f"{policy}_{i}",
                    "total_demand": demand, "total_fulfilled": units, "total_lost_sales": demand-units,
                    "total_cost": float(cost), "unit_fill_rate": units/demand if demand else np.nan,
                    "n_orders": [1, 2, 1, 4][i], "initial_stock": 0, "unit_value": 1825.,
                    "n_calendar_days": 3, "closing_stock_unit_days": cost,
                    "holding_cost": float(cost), "ordering_cost": 0.,
                    "cost_scope": "holding_only", "currency": "USD",
                })
    return pd.DataFrame(rows)


def test_hand_checked_curves_keep_plateaus_infeasibility_and_undefined_service(candidates):
    selected = select_service_targets(candidates, TARGETS)
    checks, info = audit_service_targets(candidates, selected, TARGETS)
    assert len(selected) == 36 and len(checks) == 24
    assert info == {
        "status": "passed", "n_adjacent_checks": 24, "n_violations": 0,
        "n_comparable_cost_pairs": 12, "n_no_demand_pairs": 6,
        "transitions": {"cost_increased": 6, "cost_unchanged": 6, "became_infeasible": 3,
                        "both_infeasible": 3, "no_demand": 6},
    }
    increasing = selected.query("id == 'increasing' and policy == 'fixed'")
    assert increasing["total_cost"].tolist() == [1, 2, 4]
    # Equal cost at 98%/100%: preserve the declared lower-achieved-fill tie break.
    assert increasing["candidate_id"].tolist() == ["fixed_0", "fixed_1", "fixed_2"]
    limited = selected.query("id == 'limited' and policy == 'fixed'")
    assert limited["status"].tolist() == ["selected", "no_feasible_candidate", "no_feasible_candidate"]
    assert limited["total_cost"].iloc[1:].isna().all()
    no_demand = selected.query("id == 'no_demand'")
    assert no_demand["target_met"].isna().all() and no_demand["unit_fill_rate"].isna().all()
    excluded = checks.query("transition == 'no_demand' or transition == 'both_infeasible'")
    assert excluded[["lower_cost", "higher_cost", "cost_change", "cost_nondecreasing"]].isna().all().all()


def test_oracle_detects_cost_reversal_and_nonminimum_selection(candidates):
    selected = select_service_targets(candidates, TARGETS)
    # Pretend the selector wrongly used the expensive 100% candidate at target 90%.
    low = selected["id"].eq("increasing") & selected["policy"].eq("fixed") & selected["target_fill_rate"].eq(.9)
    selected.loc[low, ["candidate_id", "unit_fill_rate", "total_cost"]] = ["fixed_3", 1., 4.]
    checks, info = audit_service_targets(candidates, selected, TARGETS)
    bad = checks.loc[checks["transition"].eq("cost_decreased_violation")]
    assert info["status"] == "failed" and info["n_violations"] == 1
    assert len(bad) == 1 and not bad["lower_selection_valid"].iloc[0]
    assert not bad["cost_nondecreasing"].iloc[0]


def test_oracle_detects_false_attainment_and_wrong_tie_even_without_cost_reversal(candidates):
    selected = select_service_targets(candidates, TARGETS)
    mask = selected["id"].eq("increasing") & selected["policy"].eq("fixed") & selected["target_fill_rate"].eq(.98)
    selected.loc[mask, ["candidate_id", "unit_fill_rate"]] = ["fixed_3", 1.]
    _, info = audit_service_targets(candidates, selected, TARGETS)
    assert info["status"] == "failed"  # Same minimum cost but the declared tie rule was ignored.
    selected = select_service_targets(candidates, TARGETS)
    selected.loc[mask, "target_met"] = False
    _, info = audit_service_targets(candidates, selected, TARGETS)
    assert info["status"] == "failed"


def test_target_comparison_uses_unrounded_ratio(candidates):
    changed = candidates.copy()
    # 94.9999% prints as 95.00% but does not meet 95%.
    mask = changed["id"].eq("increasing") & changed["candidate_id"].eq("fixed_1")
    changed.loc[mask, ["total_demand", "total_fulfilled", "total_lost_sales"]] = [1000000, 949999, 50001]
    changed.loc[changed["id"].eq("increasing"), "total_demand"] = 1000000
    changed.loc[changed["id"].eq("increasing"), "total_fulfilled"] = (
        changed.loc[changed["id"].eq("increasing"), "unit_fill_rate"] * 1000000).astype(int)
    changed.loc[mask, "total_fulfilled"] = 949999
    changed["total_lost_sales"] = changed["total_demand"] - changed["total_fulfilled"]
    changed["unit_fill_rate"] = changed["total_fulfilled"].div(changed["total_demand"].replace(0, np.nan))
    selected = select_service_targets(changed, TARGETS)
    row = selected.query("id == 'increasing' and policy == 'fixed' and target_fill_rate == .95").iloc[0]
    assert row["candidate_id"] == "fixed_2"


@pytest.mark.parametrize("corruption", ["duplicate", "rounded_fill", "no_demand_as_one", "negative_cost", "mixed_state"])
def test_invalid_candidate_outcomes_are_rejected(candidates, corruption):
    if corruption == "duplicate":
        candidates = pd.concat([candidates, candidates.iloc[:1]])
    elif corruption == "rounded_fill":
        candidates.loc[0, "unit_fill_rate"] = .900001
    elif corruption == "no_demand_as_one":
        candidates.loc[candidates["id"].eq("no_demand"), "unit_fill_rate"] = 1.
    elif corruption == "negative_cost":
        candidates.loc[0, "total_cost"] = -1
    else:
        candidates.loc[0, "initial_stock"] = 1
    with pytest.raises(ValueError):
        validate_candidates(candidates)


@pytest.mark.parametrize("targets", [(.95,), (.95, .9), (.9, .9), (.9, 1.01), (.9, True)])
def test_invalid_target_grid_is_rejected(candidates, targets):
    with pytest.raises((TypeError, ValueError)):
        select_service_targets(candidates, targets)


def test_missing_or_duplicated_selection_cannot_pass(candidates):
    selected = select_service_targets(candidates, TARGETS)
    for broken in (selected.iloc[1:], pd.concat([selected, selected.iloc[:1]])):
        with pytest.raises(ValueError):
            audit_service_targets(candidates, broken, TARGETS)


@pytest.fixture
def saved_run(tmp_path, candidates):
    directory = tmp_path / ("a" * 32)
    directory.mkdir()
    primary = select_service_targets(candidates, TARGETS).query("target_fill_rate == .95")
    grid = candidates[["candidate_id", "policy"]].drop_duplicates()
    candidates.to_csv(directory / "candidates_valid.csv", index=False)
    primary.to_csv(directory / "selected_valid.csv", index=False)
    grid.to_csv(directory / "candidate_grid.csv", index=False)
    info = {"status": "complete", "test_evaluated": False, "run_id": directory.name,
            "candidate_series_runs": 48, "candidate_configurations": 12, "n_series": 4,
            "validation_days": 3, "primary_target": .95}
    protocol = {"test_evaluated": False, "service": asdict(ServiceConfig("unit_fill_rate", .95, TARGETS)),
                "costs": {"holding": {"annual_holding_rate": .2, "days_per_year": 365}, "fixed_order_cost": 0}}
    for name, value in (("run_info.json", info), ("protocol.json", protocol)):
        (directory / name).write_text(json.dumps(value), encoding="utf-8")
    return directory


def test_saved_source_round_trip_preserves_primary_selection_and_provenance(saved_run):
    candidates, primary, _, info, hashes = load_calibration_source(saved_run)
    selected = select_service_targets(candidates, TARGETS)
    verify_primary_selection(selected, primary, .95)
    _, result = audit_service_targets(candidates, selected, TARGETS)
    assert result["status"] == "passed" and info["n_series"] == 4
    assert len(hashes) == 5 and all(len(value) == 64 for value in hashes.values())
    primary.loc[0, "total_cost"] = 999
    with pytest.raises(ValueError, match="Primary-target"):
        verify_primary_selection(selected, primary, .95)


@pytest.mark.parametrize("corruption", ["partial_grid", "grid_policy", "test_used", "cost_changed"])
def test_corrupted_saved_source_is_rejected(saved_run, corruption):
    if corruption == "test_used":
        path = saved_run / "run_info.json"
        raw = json.loads(path.read_text())
        raw["test_evaluated"] = True
        path.write_text(json.dumps(raw))
    else:
        path = saved_run / ("candidate_grid.csv" if corruption == "grid_policy" else "candidates_valid.csv")
        table = pd.read_csv(path, float_precision="round_trip")
        if corruption == "partial_grid":
            table = table.iloc[1:]
        elif corruption == "grid_policy":
            table.loc[0, "policy"] = "historical"
        else:
            table.loc[0, "total_cost"] = 999
        table.to_csv(path, index=False)
    with pytest.raises(ValueError):
        load_calibration_source(saved_run)
