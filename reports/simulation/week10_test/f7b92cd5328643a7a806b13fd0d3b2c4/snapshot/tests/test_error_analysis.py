"""Hand oracles for temporal accounting, coverage and validation boundaries."""

import json

import pandas as pd
import pytest

from src.forecast.demo_artifacts import sha256
from src.simulation import run_error_analysis as runner
from src.simulation.error_analysis import (
    group_comparisons,
    period_comparisons,
    score_cumulative_forecasts,
    summarize_forecasts,
    summarize_periods,
    window_path_totals,
    with_groups,
)
from src.simulation.loss_analysis import FIELDS, paired_decomposition


@pytest.fixture
def archive():
    split = {"train_end": 4, "valid_end": 8, "closed_month": 12, "closed_day": 25}
    daily, choices = [], []
    for policy in ("fixed", "historical", "quantile"):
        q = policy == "quantile"
        frame = pd.DataFrame({"id": "a", "policy": policy, "candidate_id": policy + "_1",
                              "day": [5, 6, 7, 8], "demand": [1, 1, 1, 1],
                              "fulfilled": [1, 0, 1, 1] if q else [0, 1, 1, 1],
                              "closing_stock": [2, 1, 4, 3] if q else [1, 2, 1, 2],
                              "order_placed": [2, 0, 2, 0] if q else [0, 2, 0, 0]})
        frame["lost_sales"] = frame.demand - frame.fulfilled
        daily.append(frame)
        record = {name: None for name in FIELDS}
        record.update(id="a", policy=policy, candidate_id=policy + "_1", scenario_id="s1",
                      matching_tolerance=0., match_status="matched", lead_time_days=1,
                      annual_holding_rate=.2, fixed_order_cost=.1, target_fill_rate=.7,
                      unit_value=10., initial_stock=5, total_demand=4, total_fulfilled=3,
                      n_calendar_days=4, closing_stock_unit_days=10 if q else 6,
                      n_orders=2 if q else 1, stockout_days=1)
        record["holding_cost"] = record["closing_stock_unit_days"] * 2 / 365
        record["ordering_cost"] = record["n_orders"] * .1
        record["total_cost"] = record["holding_cost"] + record["ordering_cost"]
        choices.append(record)
    return split, pd.concat(daily, ignore_index=True), pd.DataFrame(choices)


def test_period_costs_reconcile_but_service_is_not_equal_in_each_window(archive):
    split, daily, choices = archive
    windows = window_path_totals(daily, split, 2)
    pairs = period_comparisons(choices, windows, 365)
    rows = summarize_periods(pairs)
    hist = rows.loc[rows.baseline_policy.eq("historical")]
    assert hist.q_total_cost.tolist() == pytest.approx([6 / 365 + .1, 14 / 365 + .1])
    assert hist.b_total_cost.tolist() == pytest.approx([6 / 365 + .1, 6 / 365])
    assert hist.cost_change_usd.sum() == pytest.approx(8 / 365 + .1)
    assert hist.n_same_window_fulfilled.tolist() == [1, 1]
    # Shift a fulfilled unit across the boundary without changing whole-period service.
    changed = daily.copy()
    idx = changed.policy.eq("quantile")
    changed.loc[idx, "fulfilled"] = [1, 1, 0, 1]
    changed["lost_sales"] = changed.demand - changed.fulfilled
    second = summarize_periods(period_comparisons(choices, window_path_totals(changed, split, 2), 365))
    hist = second.loc[second.baseline_policy.eq("historical")]
    assert hist.n_same_window_fulfilled.tolist() == [0, 0]
    assert hist.q_pooled_fill_rate.tolist() == [1., .5]
    assert hist.b_pooled_fill_rate.tolist() == [.5, 1.]


@pytest.mark.parametrize("corruption", ["missing", "duplicate", "future", "demand", "negative"])
def test_reject_invalid_or_incomplete_daily_paths(archive, corruption):
    split, daily, _ = archive
    if corruption == "missing":
        daily = daily.iloc[1:]
    elif corruption == "duplicate":
        daily = pd.concat([daily, daily.iloc[:1]])
    elif corruption == "future":
        daily.loc[0, "day"] = 9
    elif corruption == "demand":
        daily.loc[0, ["demand", "lost_sales"]] = [2, 1]
    else:
        daily.loc[0, "closing_stock"] = -1
    with pytest.raises(ValueError):
        window_path_totals(daily, split, 2)


def test_reject_ledger_choice_disagreement(archive):
    split, daily, choices = archive
    choices.loc[0, "n_orders"] += 1
    with pytest.raises(ValueError, match="disagree"):
        period_comparisons(choices, window_path_totals(daily, split, 2), 365)


def test_group_coverage_keeps_unmatched_and_zero_denominator(archive):
    choices = archive[2]
    pairs = paired_decomposition(choices, 365)
    params = choices.iloc[0][["scenario_id", "lead_time_days", "annual_holding_rate", "fixed_order_cost", "target_fill_rate"]].to_dict()
    state = pd.DataFrame([{**params, "id": name, "match_status": status} for name, status in
                          [("a", "matched"), ("b", "no_demand"), ("c", "unmatched_target"), ("d", "unmatched_service")]])
    metadata = pd.DataFrame({"id": list("abcd"), "store_id": ["A", "B", "B", "B"], "dept_id": ["D"] * 4})
    groups = group_comparisons(pairs, state, metadata, ["store_id", "dept_id"])
    all_row = groups.loc[groups.dimension.eq("all")].iloc[0]
    assert all_row.n_total == 4 and all_row.n_matched == 1 and all_row.n_no_demand == 1
    empty = groups.loc[groups.group.eq("B")]
    assert empty.cost_change_usd.isna().all() and empty.n_matched.eq(0).all()
    pairs["b_total_cost"] = 0.
    assert group_comparisons(pairs, state, metadata, ["store_id"]).relative_cost_change.isna().all()
    with pytest.raises(ValueError, match="metadata"):
        with_groups(pairs, metadata.iloc[1:], ["store_id"])


def forecast_fixture():
    split = {"train_end": 4, "valid_end": 8}
    demand = pd.DataFrame({"id": "a", "day": [5, 6, 7, 8], "demand": [1, 0, 2, 1]})
    forecasts = pd.DataFrame([{"id": "a", "origin_day": d, "period_days": p, "end_day": d + p,
                               "fit_end_day": 4, "q50_sum": 2., "q95_sum": 3.}
                              for d in range(5, 9) for p in (1, 2)])
    return split, demand, forecasts


def test_cumulative_score_uses_next_day_and_keeps_boundary_labels_unscored():
    split, demand, forecasts = forecast_fixture()
    scores = score_cumulative_forecasts(forecasts, demand, split, [.5, .95], 2)
    first = scores.loc[scores.period_days.eq(1) & scores.window.eq(1) & scores["quantile"].eq(.5)].iloc[0]
    assert first.mean_pinball == .5 and first.coverage_le == 1. and first.coverage_lt == .5
    assert scores.loc[scores["quantile"].eq(.5), "n_scored"].sum() == 5
    boundary = scores.loc[scores.period_days.eq(2) & scores.window.eq(2)]
    assert boundary.n_scored.eq(0).all() and boundary.mean_pinball.isna().all()
    meta = pd.DataFrame({"id": ["a"], "store_id": ["A"]})
    summary = summarize_forecasts(scores, meta, ["store_id"])
    assert summary.loc[summary.dimension.eq("all"), "n_unscored"].sum() == 6


@pytest.mark.parametrize("corruption", ["future_label", "duplicate_forecast", "future_fit", "wrong_end"])
def test_cumulative_scores_reject_label_or_provenance_errors(corruption):
    split, demand, forecasts = forecast_fixture()
    if corruption == "future_label":
        demand = pd.concat([demand, pd.DataFrame([{"id": "a", "day": 9, "demand": 999999}])])
    elif corruption == "duplicate_forecast":
        forecasts = pd.concat([forecasts, forecasts.iloc[:1]])
    elif corruption == "future_fit":
        forecasts.loc[0, "fit_end_day"] = 6
    else:
        forecasts.loc[0, "end_day"] += 1
    with pytest.raises(ValueError):
        score_cumulative_forecasts(forecasts, demand, split, [.5], 2)


def test_zero_window_demand_service_is_undefined(archive):
    split, daily, choices = archive
    daily[["demand", "fulfilled", "lost_sales"]] = 0
    choices[["total_demand", "total_fulfilled", "stockout_days"]] = 0
    result = summarize_periods(period_comparisons(choices, window_path_totals(daily, split, 2), 365))
    assert result.q_pooled_fill_rate.isna().all() and result.b_pooled_fill_rate.isna().all()


def test_label_reader_does_not_read_test_rows_or_eda(tmp_path):
    path = tmp_path / "long.parquet"
    pd.DataFrame({"id": "a", "d": ["d_5", "d_6", "d_7", "d_8", "d_9"],
                  "date": pd.date_range("2015-12-23", periods=5), "sales": [1, 2, 7, 4, 999999],
                  "volume_group": [999] * 5}).to_parquet(path)
    result = runner.load_validation_demand(path, {"train_end": 4, "valid_end": 8, "closed_month": 12, "closed_day": 25})
    assert result.day.tolist() == [5, 6, 7, 8]
    assert result.demand.tolist() == [1, 2, 0, 4]
    assert "volume_group" not in result


def test_runner_preserves_sources_and_only_exports_archived_diagnostics(archive, tmp_path, monkeypatch):
    split, daily, choices = archive
    # Expand the hand fixture to two real 28-day windows for the declared CLI protocol.
    daily = pd.concat([daily.assign(day=daily.day + 4 * i) for i in range(14)], ignore_index=True)
    split.update(valid_end=60)
    for name in ["total_demand", "total_fulfilled", "closing_stock_unit_days", "n_orders", "stockout_days",
                 "holding_cost", "ordering_cost", "total_cost", "n_calendar_days"]:
        choices[name] *= 14
    source_id = "a" * 32
    source = tmp_path / "sources" / source_id
    (source / "lead_01").mkdir(parents=True)
    (source / "snapshot/configs").mkdir(parents=True)
    daily.to_parquet(source / "lead_01/selected_daily.parquet", index=False)
    forecasts = pd.DataFrame([{"id": "a", "origin_day": d, "period_days": p, "end_day": d + p,
                               "fit_end_day": 4, "q50_sum": 2., "q95_sum": 3.}
                              for d in range(5, 61) for p in (1, 2)])
    forecasts.to_parquet(source / "lead_01/cumulative_forecasts.parquet", index=False)
    pd.DataFrame({"id": ["a"], "store_id": ["A"], "dept_id": ["D"]}).to_csv(source / "snapshot/configs/subset_ids.csv", index=False)
    labels = tmp_path / "labels.parquet"
    dates = pd.date_range("2015-06-01", periods=56)
    pd.DataFrame({"id": "a", "d": [f"d_{d}" for d in range(5, 61)], "date": dates, "sales": 1}).to_parquet(labels)
    protocol = {"split": split, "input_sha256": sha256(labels), "base_scenario_id": "s1",
                "costs": {"holding": {"days_per_year": 365}}, "sensitivity": {"lead_time_days": [1]},
                "forecast": {"quantiles": [.5, .95]}}
    info = {"artifact_sha256": {p.relative_to(source).as_posix(): sha256(p) for p in source.rglob("*") if p.is_file()}}
    (source / "run_info.json").write_text(json.dumps(info), encoding="utf-8")
    state = choices.loc[choices.policy.eq("quantile")].copy()
    monkeypatch.setattr(runner, "load_plot_inputs", lambda _: (info, protocol, choices, state, None))
    monkeypatch.setattr(runner, "SOURCE_ROOT", source.parent)
    monkeypatch.setattr(runner, "LONG_PATH", labels)
    config = tmp_path / "config.toml"
    config.write_text('[sources]\nsensitivity_run = "' + source_id + '"\n[analysis]\nsplit = "valid"\n'
                      'matching_tolerance = 0.0\ngroup_columns = ["store_id", "dept_id"]\nwindow_days = 28\n')
    # A downstream diagnostic must never invoke these mutation paths.
    def forbidden(*args, **kwargs):
        pytest.fail("Exporter invoked training, simulation or parameter selection")
    import lightgbm

    from src.simulation import inventory, service_matching
    monkeypatch.setattr(lightgbm.LGBMRegressor, "fit", forbidden)
    monkeypatch.setattr(inventory, "simulate_inventory", forbidden)
    monkeypatch.setattr(service_matching, "match_service_candidates", forbidden)
    result = runner.run_analysis(config, tmp_path / "out")
    receipt = json.loads((result / "run_info.json").read_text(encoding="utf-8"))
    assert receipt["status"] == "FINISHED" and receipt["parameters_selected"] is False
    assert receipt["n_period_rows"] == 4 and receipt["n_group_rows"] == 6
    assert all(sha256(source / name) == digest for name, digest in info["artifact_sha256"].items())
    assert all(sha256(result / name) == digest for name, digest in receipt["artifact_sha256"].items())
    assert "không trả lời riêng" in (result / "report.html").read_text(encoding="utf-8")
