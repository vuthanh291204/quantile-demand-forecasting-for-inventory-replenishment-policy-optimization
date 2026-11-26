"""Check exported populations, unrounded data, nulls and archived provenance."""

import json

import numpy as np
import pandas as pd
import pytest
from pandas.testing import assert_frame_equal

from src.forecast.demo_artifacts import sha256
from src.simulation.comparison_report import (
    build_comparison_tables,
    verify_saved_run,
    write_comparison_html,
)
from src.simulation.service_matching import (
    POLICIES,
    match_service_candidates,
    summarize_matches,
)


@pytest.fixture
def inputs():
    rows = []
    for index, family in enumerate(POLICIES):
        for name, demand, filled, cost in (
            ("same", 1000, 950, index + 1),
            ("relax", 1000, 950 + 2 * index, 10 * (index + 1)),
            ("below", 1000, 900 if index == 0 else 950, 1),
            ("zero", 0, 0, 1),
        ):
            rows.append(
                {
                    "id": name,
                    "policy": family,
                    "candidate_id": f"{family}_{name}",
                    "total_demand": demand,
                    "total_fulfilled": filled,
                    "total_lost_sales": demand - filled,
                    "unit_fill_rate": filled / demand if demand else np.nan,
                    "n_orders": 1,
                    "holding_cost": float(cost),
                    "ordering_cost": 0.0,
                    "total_cost": float(cost),
                    "currency": "USD",
                    "cost_scope": "holding_only",
                    "n_calendar_days": 14,
                }
            )
    candidates = pd.DataFrame(rows)
    chosen, statuses, summaries, exact = [], [], [], None
    for tolerance in (0.0, 0.005):
        choice, status = match_service_candidates(candidates, tolerance=tolerance)
        if exact is None:
            exact = set(status.loc[status.match_status.eq("matched"), "id"])
        summaries.append(
            {
                "matching_tolerance": tolerance,
                "matched_cohort": summarize_matches(choice, status),
                "on_exact_cohort": summarize_matches(choice, status, cohort=exact),
            }
        )
        chosen.append(choice)
        statuses.append(status)
    protocol = {
        "split": {"train_end": 10, "valid_end": 24},
        "service": {"primary_target": 0.95},
        "calibration": {"lead_time_days": 3},
        "costs": {
            "holding": {"annual_holding_rate": 0.2, "days_per_year": 365},
            "fixed_order_cost": 0.0,
        },
    }
    return (
        pd.concat(chosen, ignore_index=True),
        pd.concat(statuses, ignore_index=True),
        summaries,
        protocol,
    )


def test_export_keeps_distinct_populations_and_same_cohort_between_policies(inputs):
    tables = build_comparison_tables(*inputs)
    costs = tables["comparison_costs.csv"]
    assert len(costs) == 9 and len(tables["coverage.csv"]) == 8
    assert (
        len(tables["paired_costs.csv"]) == 6
        and len(tables["series_comparison.csv"]) == 8
    )
    main = costs.loc[costs.population.eq("exact")]
    near = costs.loc[costs.population.eq("within_tolerance")]
    fixed = costs.loc[costs.population.eq("within_tolerance_on_exact_cohort")]
    assert (
        main.n_series.eq(1).all()
        and near.n_series.eq(2).all()
        and fixed.n_series.eq(1).all()
    )
    assert (
        main.mean_total_cost.tolist()
        == fixed.mean_total_cost.tolist()
        == [1.0, 2.0, 3.0]
    )
    assert near.mean_total_cost.tolist() == [5.5, 11.0, 16.5]
    assert main.macro_unit_fill_rate.eq(0.95).all()
    assert (
        main.loc[main.policy.eq("quantile"), "forecast_model"].iloc[0]
        == "LightGBM phân vị tổng"
    )
    assert (
        main.loc[~main.policy.eq("quantile"), "forecast_model"]
        .eq("Không dùng mô hình dự báo")
        .all()
    )
    wide = tables["series_comparison.csv"]
    excluded = wide.loc[~wide.match_status.eq("matched")]
    assert (
        excluded[["fixed_total_cost", "historical_total_cost", "quantile_total_cost"]]
        .isna()
        .all()
        .all()
    )


def test_csv_roundtrip_keeps_original_numeric_results_and_does_not_mutate_inputs(
    inputs, tmp_path
):
    selected, status, summary, protocol = inputs
    original = selected.copy(deep=True)
    selected.to_csv(tmp_path / "selected.csv", index=False)
    status.to_csv(tmp_path / "status.csv", index=False)
    tables = build_comparison_tables(
        pd.read_csv(tmp_path / "selected.csv", float_precision="round_trip"),
        pd.read_csv(tmp_path / "status.csv", float_precision="round_trip"),
        summary,
        protocol,
    )
    assert tables["comparison_costs.csv"].query(
        "population == 'within_tolerance'"
    ).mean_total_cost.tolist() == [5.5, 11.0, 16.5]
    assert_frame_equal(original, selected)


@pytest.mark.parametrize(
    "kind",
    [
        "missing",
        "duplicate",
        "status",
        "null_cost",
        "unmatched_cost",
        "summary",
        "wrong_fill",
    ],
)
def test_report_rejects_missing_population_or_tampered_results(inputs, kind):
    selected, status, summary, protocol = inputs
    if kind == "missing":
        selected = selected.iloc[1:]
    elif kind == "duplicate":
        selected = pd.concat([selected, selected.iloc[:1]])
    elif kind == "status":
        status.loc[0, "match_status"] = "other"
    elif kind == "null_cost":
        selected.loc[selected.match_status.eq("matched"), "total_cost"] = np.nan
    elif kind == "unmatched_cost":
        selected.loc[~selected.match_status.eq("matched"), "total_cost"] = 0.0
    elif kind == "summary":
        summary[0]["matched_cohort"]["n_series"] = 100
    else:
        selected.loc[selected.match_status.eq("matched"), "unit_fill_rate"] = 0.999
    with pytest.raises(ValueError):
        build_comparison_tables(selected, status, summary, protocol)


def test_html_labels_scope_populations_and_keeps_no_demand_coverage(inputs, tmp_path):
    tables = build_comparison_tables(*inputs)
    output = tmp_path / "report.html"
    write_comparison_html(
        tables,
        {"source_protocol": inputs[3]},
        output,
        review_link="../../review/report.html",
    )
    text = output.read_text(encoding="utf-8")
    assert text.count("<table ") == 4
    assert "Không có nhu cầu" in text
    assert "Cùng 1 chuỗi" in text and "Cùng 2 chuỗi" in text
    assert "0.5 điểm phần trăm" in text and "0.005" in text
    assert "LightGBM phân vị tổng" in text and "Không dùng mô hình dự báo" in text
    assert "GRU hiện chỉ có phân vị ngày" in text
    assert "d_10" in text and "chưa là đánh giá test độc lập" in text
    assert "../../review/report.html" in text


@pytest.fixture
def saved_run(tmp_path):
    directory = tmp_path / ("a" * 32)
    directory.mkdir()
    (directory / "values.csv").write_text("measured\n1\n", encoding="utf-8")
    info = {
        "status": "FINISHED",
        "run_id": directory.name,
        "test_evaluated": False,
        "model_trained": False,
        "artifact_sha256": {"values.csv": sha256(directory / "values.csv")},
    }
    (directory / "run_info.json").write_text(json.dumps(info), encoding="utf-8")
    return directory, info


@pytest.mark.parametrize("kind", ["good", "checksum", "failed", "test", "path"])
def test_source_verification_checks_finished_scope_and_artifact_bytes(saved_run, kind):
    directory, info = saved_run
    if kind == "checksum":
        (directory / "values.csv").write_text("changed", encoding="utf-8")
    elif kind == "failed":
        info["status"] = "FAILED"
    elif kind == "test":
        info["test_evaluated"] = True
    elif kind == "path":
        info["artifact_sha256"] = {"../outside.csv": "hash"}
    (directory / "run_info.json").write_text(json.dumps(info), encoding="utf-8")
    if kind == "good":
        assert verify_saved_run(directory) == info
    else:
        with pytest.raises(ValueError):
            verify_saved_run(directory)
