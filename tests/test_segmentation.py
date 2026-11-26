"""Independent training-only grouping and archived segment accounting checks."""

import json

import numpy as np
import pandas as pd
import pytest

from src.forecast.demo_artifacts import sha256
from src.simulation import run_segmentation as runner
from src.simulation.segmentation import (
    GROUPS,
    segment_comparisons,
    segment_forecast_summary,
    segment_profile,
    training_segments,
)


@pytest.fixture
def history():
    rows = []
    for name, values in {"a": [0, 2, 0, 99, 0, 2], "b": [1, 0, 0, 99, 0, 0],
                         "c": [4, 4, 4, 99, 4, 4]}.items():
        rows.extend({"id": name, "day": day, "date": date, "sales": value}
                    for day, date, value in zip(range(1, 7), pd.date_range("2015-12-22", periods=6), values))
    split = {"first_day": 1, "train_end": 6, "closed_month": 12, "closed_day": 25}
    return pd.DataFrame(rows), split


def test_training_means_zero_days_first_sale_and_closed_day_have_hand_oracles(history):
    frame, split = history
    segments = training_segments(frame, split).set_index("id")
    assert segments.loc["a", "train_mean"] == 1.
    assert segments.loc["a", "train_open_days"] == 4
    assert segments.loc["a", "train_zero_days"] == 2
    assert segments.loc["a", "first_positive_day"] == 2
    assert segments.loc["a", "train_zero_share"] == .5
    assert segments.loc["a", "train_zero_group"] == "many_zero_days"
    assert segments.loc["b", "train_mean"] == .2
    assert segments.loc["b", "train_zero_share"] == .8
    assert segments.loc["c", "train_mean"] == 4.
    assert segments.train_volume_group.to_dict() == {"b": "low", "a": "middle", "c": "high"}


def test_future_labels_eda_and_unseen_future_series_cannot_change_groups(history):
    frame, split = history
    expected = training_segments(frame, split)
    poisoned = pd.concat([frame, pd.DataFrame([{"id": name, "day": 7, "date": "2016-01-01", "sales": value}
                                              for name, value in [("a", 999999), ("b", np.nan), ("new", -100)]])])
    poisoned["volume_group"] = 999
    poisoned["mean_live"] = -1
    pd.testing.assert_frame_equal(training_segments(poisoned, split), expected)


def test_ties_are_stable_by_id_and_do_not_depend_on_input_row_order(history):
    frame, split = history
    same = frame.loc[frame.id.eq("c")]
    tied = pd.concat([same.assign(id=name) for name in ["f", "a", "e", "c", "b", "d"]], ignore_index=True)
    expected = training_segments(tied, split)
    actual = training_segments(tied.sample(frac=1, random_state=29), split)
    pd.testing.assert_frame_equal(actual, expected)
    assert actual.id.tolist() == list("abcdef")
    assert actual.train_volume_group.tolist() == ["low", "low", "middle", "middle", "high", "high"]


@pytest.mark.parametrize("corruption", ["duplicate", "missing", "negative", "fractional", "never_sold", "date"])
def test_invalid_training_histories_are_rejected(history, corruption):
    frame, split = history
    if corruption == "duplicate":
        frame = pd.concat([frame, frame.iloc[:1]])
    elif corruption == "missing":
        frame = frame.iloc[1:]
    elif corruption == "never_sold":
        frame.loc[frame.id.eq("a"), "sales"] = 0
    elif corruption == "date":
        frame.loc[0, "date"] = pd.Timestamp("2015-01-01")
    else:
        frame["sales"] = frame.sales.astype(float)
        frame.loc[0, "sales"] = -1 if corruption == "negative" else .5
    with pytest.raises(ValueError):
        training_segments(frame, split)


def comparison_fixture(segments):
    params = {"scenario_id": "s1", "lead_time_days": 3, "annual_holding_rate": .2,
              "fixed_order_cost": 0., "target_fill_rate": .95}
    states = pd.DataFrame([{**params, "id": name, "match_status": status}
                           for name, status in [("a", "matched"), ("b", "no_demand"), ("c", "unmatched_target")]])
    pairs = pd.DataFrame([{**params, "id": "a", "baseline_policy": baseline, "q_total_cost": 3.,
                           "b_total_cost": 2., "cost_change_usd": 1., "holding_change_usd": 1.,
                           "ordering_change_usd": 0., "q_total_fulfilled": 20, "q_total_demand": 20,
                           "cost_result": "more_expensive"} for baseline in ("fixed", "historical")])
    return pairs, states


def test_complete_segments_keep_empty_cross_cells_and_unmatched_costs_undefined(history):
    segments = training_segments(*history)
    pairs, states = comparison_fixture(segments)
    comparisons = segment_comparisons(pairs, states, segments)
    assert len(comparisons) == 24
    joint = comparisons.loc[comparisons.dimension.eq("train_joint_group") & comparisons.baseline_policy.eq("historical")]
    assert joint.n_total.sum() == 3 and joint.n_matched.sum() == 1
    assert joint.n_total.eq(0).sum() == 3
    assert joint.loc[joint.n_matched.eq(0), "cost_change_usd"].isna().all()
    assert joint.cost_change_usd.sum() == 1.
    profile = segment_profile(segments)
    assert len(profile) == 11
    assert profile.loc[profile.n_series.eq(0), "train_mean_min"].isna().all()


def test_forecast_segments_keep_boundary_nulls_and_empty_cells(history):
    segments = training_segments(*history)
    scores = pd.DataFrame([{"id": name, "lead_time_days": 3, "period_days": 10, "quantile": .95,
                            "window": 6, "n_total": 28, "n_scored": 0 if name == "c" else 18,
                            "mean_pinball": np.nan if name == "c" else 2.,
                            "coverage_le": np.nan if name == "c" else .9,
                            "coverage_lt": np.nan if name == "c" else .8,
                            "mean_signed_error": np.nan if name == "c" else 1.} for name in list("abc")])
    summary = segment_forecast_summary(scores, segments)
    assert len(summary) == 12
    overall = summary.loc[summary.dimension.eq("all")].iloc[0]
    assert overall.n_scored == 36 and overall.n_unscored == 48
    high = summary.loc[summary.dimension.eq("train_volume_group") & summary.group.eq("high")].iloc[0]
    assert high.n_scored == 0 and pd.isna(high.mean_pinball)
    for dimension in GROUPS:
        assert summary.loc[summary.dimension.eq(dimension), "n_scored"].sum() == overall.n_scored


def test_training_reader_only_requests_train_columns_and_rows(history, tmp_path):
    frame, split = history
    frame["d"] = "d_" + frame.day.astype(str)
    future = frame.copy().assign(d="d_7", sales=999999, volume_group=999)
    path = tmp_path / "labels.parquet"
    pd.concat([frame, future]).to_parquet(path, index=False)
    result = runner.load_training_history(path, split)
    assert len(result) == 18 and result.day.max() == 6
    assert "volume_group" not in result


def test_diagnostic_boundary_rejects_checksum_changes_and_wrong_split(tmp_path):
    path = tmp_path / ("a" * 32)
    path.mkdir()
    protocol = {"test_evaluated": False}
    diagnostic = {"source_protocol": protocol, "settings": {"analysis": {"split": "valid", "matching_tolerance": 0.}}}
    (path / "protocol.json").write_text(json.dumps(diagnostic), encoding="utf-8")
    info = {"status": "FINISHED", "run_id": path.name, "source_run": "batch",
            "test_evaluated": False, "parameters_selected": False,
            "artifact_sha256": {"protocol.json": sha256(path / "protocol.json")}}
    (path / "run_info.json").write_text(json.dumps(info), encoding="utf-8")
    assert runner.verify_diagnostic_source(path, "batch", protocol)["status"] == "FINISHED"
    with pytest.raises(ValueError, match="same validation"):
        runner.verify_diagnostic_source(path, "wrong", protocol)
    (path / "protocol.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="checksum"):
        runner.verify_diagnostic_source(path, "batch", protocol)


def test_exporter_only_uses_train_labels_and_archived_results(history, tmp_path, monkeypatch):
    frame, split = history
    segments = training_segments(frame, split)
    pairs, states = comparison_fixture(segments)
    batch_id, diag_id = "a" * 32, "b" * 32
    batch, diagnostic = tmp_path / "week9_sensitivity" / batch_id, tmp_path / "week10_error_analysis" / diag_id
    batch.mkdir(parents=True)
    diagnostic.mkdir(parents=True)
    for path in (batch, diagnostic):
        (path / "run_info.json").write_text("{}", encoding="utf-8")
    labels = tmp_path / "labels.parquet"
    frame.assign(d="d_" + frame.day.astype(str)).to_parquet(labels, index=False)
    scores = pd.DataFrame([{"id": name, "lead_time_days": 3, "period_days": 10, "quantile": .95,
                            "window": 1, "n_total": 28, "n_scored": 28, "mean_pinball": 2.,
                            "coverage_le": .9, "coverage_lt": .8, "mean_signed_error": 1.} for name in list("abc")])
    scores.to_parquet(diagnostic / "forecast_per_series.parquet", index=False)
    protocol = {"input_sha256": sha256(labels), "split": split, "base_scenario_id": "s1",
                "costs": {"holding": {"days_per_year": 365}}}
    monkeypatch.setattr(runner, "SIMULATION_ROOT", tmp_path)
    monkeypatch.setattr(runner, "LONG_PATH", labels)
    # Saved candidate selection is mocked; the grouping/accounting logic remains real.
    monkeypatch.setattr(runner, "load_plot_inputs", lambda _: ({"artifact_sha256": {}}, protocol,
                         states.assign(matching_tolerance=0.), states.assign(matching_tolerance=0.), None))
    monkeypatch.setattr(runner, "paired_decomposition", lambda *_: pairs)
    monkeypatch.setattr(runner, "verify_diagnostic_source", lambda *_: {
        "artifact_sha256": {"forecast_per_series.parquet": sha256(diagnostic / "forecast_per_series.parquet")},
        "n_forecast_scores": 3})
    import lightgbm

    from src.simulation import inventory, service_matching

    def forbidden(*args, **kwargs):
        pytest.fail("Training, simulation or parameter selection was invoked")
    monkeypatch.setattr(lightgbm.LGBMRegressor, "fit", forbidden)
    monkeypatch.setattr(inventory, "simulate_inventory", forbidden)
    monkeypatch.setattr(service_matching, "match_service_candidates", forbidden)
    config = tmp_path / "config.toml"
    config.write_text(f'[sources]\nsensitivity_run="{batch_id}"\nerror_analysis_run="{diag_id}"\n'
                      '[segmentation]\nsplit="valid"\nmatching_tolerance=0.0\n'
                      'volume_groups=["low","middle","high"]\nmany_zero_days_threshold=0.5\nexclude_closed_days=true\n')
    output = runner.run_segmentation(config, tmp_path / "out")
    receipt = json.loads((output / "run_info.json").read_text(encoding="utf-8"))
    assert receipt["status"] == "FINISHED" and receipt["n_comparison_rows"] == 24
    assert receipt["validation_labels_used_for_segmentation"] is False
    assert all(sha256(output / name) == digest for name, digest in receipt["artifact_sha256"].items())
    assert "nhóm rỗng" in (output / "report.html").read_text(encoding="utf-8")
