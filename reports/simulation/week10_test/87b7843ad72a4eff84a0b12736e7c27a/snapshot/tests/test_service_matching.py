"""Invented candidate outcomes; exhaustive checks of matched-service selection."""

import itertools
import math
from fractions import Fraction

import numpy as np
import pandas as pd
import pytest
from pandas.testing import assert_frame_equal

from src.simulation.service_matching import (
    POLICIES,
    match_service_candidates,
    summarize_matches,
)


def make_candidates(curves):
    rows = []
    for series_id, (demand, groups) in curves.items():
        for family, values in zip(POLICIES, groups, strict=True):
            for number, (filled, cost) in enumerate(values):
                rows.append(
                    {
                        "id": series_id,
                        "policy": family,
                        "candidate_id": f"{family}_{number:02d}",
                        "total_demand": demand,
                        "total_fulfilled": filled,
                        "total_lost_sales": demand - filled,
                        "unit_fill_rate": filled / demand if demand else np.nan,
                        "n_orders": number + 1,
                        "total_cost": float(cost),
                        "holding_cost": float(cost),
                        "ordering_cost": 0.0,
                        "n_calendar_days": 168,
                        "currency": "USD",
                        "cost_scope": "holding_only",
                        "initial_stock": 5,
                        "unit_value": 2.0,
                    }
                )
    return pd.DataFrame(rows)


@pytest.fixture
def candidates():
    return make_candidates(
        {
            "same": (
                1000,
                [[(950, 10 + p), (960 + p, 2 + p), (1000, 1 + p)] for p in range(3)],
            ),
            "relax": (1000, [[(950 + p, 2 + p), (1000, 9 + p)] for p in range(3)]),
            "unmatched": (1000, [[(950 + 20 * p, 1 + p)] for p in range(3)]),
            "below": (1000, [[(940, 1)], [(950, 1)], [(950, 1)]]),
            "tiny": (20, [[(19, 1)], [(20, 1)], [(20, 1)]]),
            "zero": (0, [[(0, 1)], [(0, 2)], [(0, 3)]]),
        }
    )


def test_exact_matches_fulfilled_counts_and_prefers_first_common_service_before_cost(
    candidates,
):
    selected, status = match_service_candidates(candidates)
    assert len(selected) == 18 and len(status) == 6
    assert status.set_index("id").match_status.to_dict() == {
        "below": "unmatched_target",
        "relax": "matched",
        "same": "matched",
        "tiny": "unmatched_service",
        "unmatched": "unmatched_service",
        "zero": "no_demand",
    }
    same = selected.loc[selected.id.eq("same")]
    assert same.total_fulfilled.eq(
        950
    ).all()  # Cheaper 100% candidates do not move the declared anchor.
    assert same.total_cost.tolist() == [10.0, 11.0, 12.0]
    relax = selected.loc[selected.id.eq("relax")]
    assert relax.total_fulfilled.eq(1000).all()
    matched = status.loc[status.match_status.eq("matched")]
    assert matched.attained_gap_units.eq(0).all()


def test_tolerance_matches_units_without_turning_near_service_into_exact(candidates):
    selected, status = match_service_candidates(candidates, tolerance=0.005)
    relax = selected.loc[selected.id.eq("relax")]
    assert relax.total_fulfilled.tolist() == [950, 951, 952]
    row = status.set_index("id").loc["relax"]
    assert row.attained_gap_units == 2 and row.allowed_gap_units == 5
    assert row.attained_gap_percentage_points == pytest.approx(0.2)
    assert status.set_index("id").loc["tiny", "match_status"] == "unmatched_service"


def test_no_demand_and_unmatched_candidates_remain_null_and_are_excluded_from_costs(
    candidates,
):
    selected, status = match_service_candidates(candidates)
    not_chosen = selected.loc[~selected.match_status.eq("matched")]
    assert not_chosen.candidate_id.isna().all()
    assert not_chosen.total_cost.isna().all() and not_chosen.unit_fill_rate.isna().all()
    assert not_chosen.target_met.isna().all()
    assert status.set_index("id").loc["below", "unmatched_target_families"] == "fixed"
    summary = summarize_matches(selected, status)
    assert summary["n_series"] == 2 and summary["statuses"]["no_demand"] == 1
    assert [r["mean_total_cost"] for r in summary["costs"]] == [9.5, 10.5, 11.5]
    rates = [r["macro_unit_fill_rate"] for r in summary["costs"]]
    assert rates == [0.975, 0.975, 0.975]


@pytest.mark.parametrize(
    "demand,tolerance,matched",
    [(200, 0.005, True), (200, 0.004999, False), (199, 0.005, False)],
)
def test_tolerance_boundary_uses_exact_decimal_fraction(demand, tolerance, matched):
    filled = math.ceil(Fraction("0.95") * demand)
    frame = make_candidates(
        {"a": (demand, [[(filled, 1)], [(filled + 1, 1)], [(filled, 1)]])}
    )
    _, status = match_service_candidates(frame, tolerance=tolerance)
    assert (status.match_status.iloc[0] == "matched") == matched


def test_display_rounding_must_not_create_an_exact_match():
    frame = make_candidates({"a": (10000, [[(9500, 1)], [(9501, 1)], [(9500, 1)]])})
    _, status = match_service_candidates(frame)
    assert status.match_status.iloc[0] == "unmatched_service"


def test_target_boundary_never_admits_below_target():
    frame = make_candidates({"a": (100000, [[(94999, 1)]] * 3)})
    selected, status = match_service_candidates(frame, tolerance=0.005)
    assert status.match_status.iloc[0] == "unmatched_target"
    assert selected.candidate_id.isna().all()


def test_cost_ties_break_by_fulfilled_orders_then_candidate_id():
    frame = make_candidates({"a": (1000, [[(950, 1), (951, 1), (951, 2)]] * 3)})
    frame.loc[frame.candidate_id.str.endswith("00"), "n_orders"] = 2
    # Equal cost/window: fewer fulfilled wins even when it has more orders.
    selected, _ = match_service_candidates(frame, tolerance=0.005)
    assert selected.candidate_id.str.endswith("00").all()
    frame["total_fulfilled"] = 950
    frame["total_lost_sales"] = 50
    frame["unit_fill_rate"] = 0.95
    frame["n_orders"] = 1
    selected, _ = match_service_candidates(frame)
    assert selected.candidate_id.str.endswith("00").all()


def test_selection_is_deterministic_under_row_shuffle_and_does_not_mutate_source(
    candidates,
):
    before = candidates.copy(deep=True)
    a, b = match_service_candidates(candidates, tolerance=0.005)
    c, d = match_service_candidates(
        candidates.sample(frac=1, random_state=29), tolerance=0.005
    )
    assert_frame_equal(a, c)
    assert_frame_equal(b, d)
    assert_frame_equal(candidates, before)


def test_selector_matches_independent_exhaustive_triples():
    rng = np.random.default_rng(29)
    for _ in range(15):
        curves = [
            [
                (int(f), int(c))
                for f, c in zip(rng.integers(948, 960, 4), rng.integers(0, 10, 4))
            ]
            for _ in POLICIES
        ]
        frame = make_candidates({"a": (1000, curves)})
        groups = [frame.loc[frame.policy.eq(f)].to_dict("records") for f in POLICIES]
        for tolerance in (0.0, 0.005):
            feasible = []
            for triple in itertools.product(*groups):
                counts = [r["total_fulfilled"] for r in triple]
                if min(counts) < 950 or Fraction(
                    max(counts) - min(counts), 1000
                ) > Fraction(str(tolerance)):
                    continue
                feasible.append(triple)
            selected, status = match_service_candidates(frame, tolerance=tolerance)
            if not feasible:
                assert status.match_status.iloc[0] in (
                    "unmatched_target",
                    "unmatched_service",
                )
                continue
            oracle = min(
                feasible,
                key=lambda triple: (
                    max(r["total_fulfilled"] for r in triple),
                    sum(r["total_cost"] for r in triple),
                    tuple(
                        (
                            r["total_cost"],
                            r["total_fulfilled"],
                            r["n_orders"],
                            r["candidate_id"],
                        )
                        for r in triple
                    ),
                ),
            )
            assert selected.candidate_id.tolist() == [r["candidate_id"] for r in oracle]


def test_empty_matched_population_has_null_costs_and_relative_zero_baseline_is_null(
    candidates,
):
    limited = candidates.loc[candidates.id.eq("unmatched")]
    selected, status = match_service_candidates(limited)
    summary = summarize_matches(selected, status)
    assert summary["n_series"] == 0 and summary["max_gap_percentage_points"] is None
    assert all(r["mean_total_cost"] is None for r in summary["costs"])
    frame = make_candidates({"a": (1000, [[(950, 0)], [(950, 0)], [(950, 2)]])})
    selected, status = match_service_candidates(frame)
    summary = summarize_matches(selected, status)
    assert all(
        r["relative_sum_cost_change"] is None for r in summary["quantile_vs_baselines"]
    )


def test_fixed_cohort_never_silently_drops_unmatched_series(candidates):
    selected, status = match_service_candidates(candidates)
    summary = summarize_matches(selected, status, cohort={"same"})
    assert summary["n_series"] == 1
    assert all(row["n_series"] == 1 for row in summary["costs"])
    with pytest.raises(ValueError, match="unmatched"):
        summarize_matches(selected, status, cohort={"unmatched"})


@pytest.mark.parametrize(
    "kwargs",
    [
        {"target": 0},
        {"target": 1.01},
        {"target": True},
        {"tolerance": -0.1},
        {"tolerance": np.nan},
        {"tolerance": True},
    ],
)
def test_invalid_matching_fractions_are_rejected(candidates, kwargs):
    with pytest.raises(ValueError):
        match_service_candidates(candidates, **kwargs)


@pytest.mark.parametrize(
    "kind",
    [
        "missing_family",
        "duplicate",
        "mixed_demand",
        "mixed_currency",
        "bad_fill",
        "bad_cost",
    ],
)
def test_corrupt_or_incomparable_candidates_are_rejected(candidates, kind):
    frame = candidates.copy()
    if kind == "missing_family":
        frame = frame.loc[~(frame.id.eq("same") & frame.policy.eq("fixed"))]
    elif kind == "duplicate":
        frame = pd.concat([frame, frame.iloc[:1]])
    elif kind == "mixed_demand":
        frame.loc[0, "total_demand"] += 1
    elif kind == "mixed_currency":
        frame.loc[0, "currency"] = "VND"
    elif kind == "bad_fill":
        frame.loc[0, "unit_fill_rate"] = 0.99
    else:
        frame.loc[0, "total_cost"] = np.inf
    with pytest.raises(ValueError):
        match_service_candidates(frame)
