"""Equal active histories, preserved zero sales, causal labels and isolated fits."""
import json
from dataclasses import asdict

import numpy as np
import pandas as pd
import pytest
from pandas.testing import assert_frame_equal

from src.data.common_window_features import (
    active_before_start,
    common_forecast_table,
    common_training_table,
)
from src.data.direct_features import build_direct_training_table
from src.data.features import FeatureConfig
from src.data.split import SplitConfig, closed_days, day_columns, make_windows
from src.evaluation.backtest_quantiles import aggregate_quantile_windows
from src.evaluation.compare_quantile_baseline import empirical_forecast, sha256
from src.evaluation.run_common_window_quantiles import NEW_MODEL, run_experiment
from src.evaluation.score_quantiles import (
    score_quantile_window,
    summarize_quantile_scores,
)


@pytest.fixture
def panel():
    days = np.arange(1, 185)
    parts = []
    for name, state, start, scale in (("a", "CA", 1, 1), ("b", "TX", 20, 3), ("c", "WI", 5, 10)):
        sales = (1 + days % 5).astype(float) * scale
        sales[days < start] = 0
        if name == "c":
            sales[(days >= 25) & (days <= 60)] = 0
        parts.append(pd.DataFrame({
            "id": name, "d": [f"d_{day}" for day in days],
            "date": pd.date_range("2015-11-01", periods=len(days)),
            "sales": sales, "sell_price": 2 + days / 100,
            "item_id": f"item_{name}", "dept_id": "FOODS_1",
            "store_id": f"{state}_1", "state_id": state,
            "event_name_1": None, "event_type_1": None,
            "event_name_2": None, "event_type_2": None,
            "snap_CA": 1, "snap_TX": 0, "snap_WI": 0,
            "mean_live": 999999, "volume_group": 2,
        }))
    return pd.concat(parts, ignore_index=True)


def test_leading_zero_days_still_produce_equal_training_samples(panel):
    before = panel.copy(deep=True)
    table = common_training_table(panel, 136, 25, 4, 4, FeatureConfig())
    assert_frame_equal(before, panel)
    assert table.groupby("id").size().nunique() == 1
    assert table.origin_day.min() == 56
    assert table.day.max() == 136
    assert table.origin_day.min() - 28 >= 25
    c = table.loc[table.id.eq("c") & table.origin_day.eq(56)]
    assert len(c) == 4
    assert c.sales.eq(0).all()
    assert c.origin_sales.eq(0).all()
    assert c.origin_sales_lag_28.eq(0).all()
    assert c.origin_sales_roll_mean_28.eq(0).all()
    assert not {"mean_live", "volume_group"} & set(table)


def test_pre_window_magnitudes_do_not_enter_features(panel):
    expected = common_training_table(panel, 136, 25, 4, 4, FeatureConfig())
    changed = panel.copy()
    changed.loc[changed.d.str.slice(2).astype(int).lt(25), ["sales", "sell_price"]] = 12345.
    assert_frame_equal(expected, common_training_table(changed, 136, 25, 4, 4, FeatureConfig()))


def test_future_sales_prices_cannot_change_train_or_predictions(panel):
    expected = common_training_table(panel, 136, 25, 4, 4, FeatureConfig())
    forecast = common_forecast_table(panel, 136, 25, 4, FeatureConfig())
    changed = panel.copy()
    future = changed.d.str.slice(2).astype(int).gt(136)
    changed.loc[future, "sales"] = -999.
    changed.loc[future, "sell_price"] = np.inf
    assert_frame_equal(expected, common_training_table(changed, 136, 25, 4, 4, FeatureConfig()))
    assert_frame_equal(forecast, common_forecast_table(changed, 136, 25, 4, FeatureConfig()))


def test_training_label_cannot_change_features_of_earlier_origins(panel):
    expected = common_training_table(panel, 136, 25, 4, 4, FeatureConfig())
    changed = panel.copy()
    changed.loc[changed.d.eq("d_136"), "sales"] = 12345.
    actual = common_training_table(changed, 136, 25, 4, 4, FeatureConfig())
    assert_frame_equal(expected.drop(columns="sales"), actual.drop(columns="sales"))
    assert actual.loc[actual.day.eq(136), "sales"].eq(12345).all()


def test_common_and_original_features_match_for_identical_ready_origins(panel):
    cfg = FeatureConfig()
    common = common_training_table(panel, 136, 25, 4, 4, cfg)
    original = build_direct_training_table(panel, 136, 4, 4, cfg)
    original = original.loc[original.origin_day.isin(common.origin_day.unique())]
    # Known-active leading zero days remain valid in both builders when the
    # original sees the real pre-window launch evidence.
    assert_frame_equal(common.reset_index(drop=True), original.reset_index(drop=True))


def test_origin_mean_excludes_closure_but_keeps_zero_sales(panel):
    cfg = FeatureConfig(closed_month=2, closed_day=14)
    table = common_forecast_table(panel, 110, 25, 4, cfg)
    history = panel.loc[panel.id.eq("a")].set_index("d")
    # d_106 is 2016-02-14 and is excluded from the origin's 7-day mean.
    expected = history.loc[day_columns(104, 110)].drop("d_106").sales.mean()
    np.testing.assert_allclose(table.loc[table.id.eq("a"), "origin_sales_roll_mean_7"],
                               expected, rtol=1e-7)


@pytest.mark.parametrize("problem", ["not_launched", "calendar_gap", "short_history"])
def test_ineligible_cohort_or_incomplete_window_is_rejected(panel, problem):
    if problem == "not_launched":
        panel.loc[panel.id.eq("b") & panel.d.str.slice(2).astype(int).lt(25), "sales"] = 0
    elif problem == "calendar_gap":
        panel = panel.loc[~(panel.id.eq("b") & panel.d.eq("d_30"))]
    else:
        with pytest.raises(ValueError, match="short"):
            common_training_table(panel, 52, 25, 4, 4, FeatureConfig())
        return
    with pytest.raises(ValueError):
        common_training_table(panel, 136, 25, 4, 4, FeatureConfig())


def test_activity_audit_uses_only_pre_window_observations(panel):
    expected = active_before_start(panel, 25)
    assert expected.first_sale_day.tolist() == [1, 20, 5]
    panel.loc[panel.d.str.slice(2).astype(int).ge(25), "sales"] = np.nan
    assert_frame_equal(expected, active_before_start(panel, 25))


def test_validation_runner_fits_separately_and_never_loads_test_labels(panel, tmp_path, monkeypatch):
    split = SplitConfig(1, 136, 160, 184, 4, closed_month=2, closed_day=14)
    cfg = FeatureConfig(closed_month=2, closed_day=14)
    source_id = "c" * 32
    dates = panel[["d", "date"]].drop_duplicates().assign(
        day=lambda x: x.d.str.slice(2).astype(int)).set_index("day").date
    closed = closed_days(dates, split)
    wide = panel.pivot(index="id", columns="d", values="sales")
    scores, forecasts, infos = [], [], []
    for number, (first, last) in enumerate(make_windows(*split.ranges["valid"], 4), 1):
        origin = first - 1
        frame = empirical_forecast(wide, dates, closed, origin, 4).assign(window=number)
        per_series, _, summary = score_quantile_window(wide, frame, origin, 4, dates, closed)
        scores.append(per_series.assign(window=number, origin_day=origin))
        forecasts.append(frame)
        infos.append({"window": number, "origin_day": origin, "first_day": first,
                      "last_day": last, "last_training_target": origin,
                      "train_rows": 9999, "closed_days_excluded": int(closed.loc[first:last].sum())})
    metrics = summary.metric.drop_duplicates().tolist()
    aggregate = aggregate_quantile_windows(pd.concat(scores), wide.index, 6, metrics)
    summary = summarize_quantile_scores(aggregate, metrics)
    base = tmp_path / "reports/quantiles" / source_id
    base.mkdir(parents=True)
    pd.concat(forecasts).to_csv(base / "forecasts_valid.csv", index=False)
    summary.to_csv(base / "summary_valid.csv", index=False)
    pd.DataFrame(infos).to_csv(base / "window_info_valid.csv", index=False)
    archived = {"split": asdict(split), "features": asdict(cfg), "quantiles": {
        "quantiles": [.05, .5, .9, .95], "origin_stride": 4,
        "model_params": {"objective": "quantile", "n_estimators": 2, "num_leaves": 3,
                         "min_child_samples": 2, "n_jobs": 1, "random_state": 29, "verbosity": -1},
        "experiment_name": "synthetic-quantile-source"}}
    (base / "effective_config.json").write_text(json.dumps(archived), encoding="utf-8")
    config_dir = tmp_path / "configs"
    config_dir.mkdir()
    (config_dir / "split.toml").write_text(
        "[split]\nfirst_day=1\ntrain_end=136\nvalid_end=160\nlast_day=184\nhorizon=4\n"
        "[calendar]\nclosed_month=2\nclosed_day=14\n", encoding="utf-8")
    pd.DataFrame({"id": wide.index}).to_csv(config_dir / "subset_ids.csv", index=False)
    path = config_dir / "experiment.toml"
    path.write_text(
        '[window]\ncalendar_days=160\nanchor_last_day=184\n[sources]\n'
        f'validation_run_id="{source_id}"\n'
        f'effective_config="reports/quantiles/{source_id}/effective_config.json"\n'
        '[tracking]\nexperiment_name="synthetic-common-window"\n', encoding="utf-8")
    processed = tmp_path / "data/processed"
    processed.mkdir(parents=True)
    # Invalid test labels/prices are a tripwire: they must never enter a builder/scorer.
    panel = panel.copy()
    future = panel.d.str.slice(2).astype(int).gt(split.valid_end)
    panel.loc[future, "sales"] = -999.
    panel.loc[future, "sell_price"] = np.inf
    panel.to_parquet(processed / "subset_long.parquet", index=False)
    panel.pivot(index="id", columns="d", values="sales").reset_index().to_parquet(
        processed / "sales_subset_wide.parquet", index=False)
    previous = {p: sha256(p) for p in tmp_path.rglob("*") if p.is_file()}
    parquet_reads = []
    read_parquet = pd.read_parquet

    def audited_read(path, *args, **kwargs):
        parquet_reads.append(kwargs)
        return read_parquet(path, *args, **kwargs)

    monkeypatch.setattr(pd, "read_parquet", audited_read)
    import mlflow

    previous_uri = mlflow.get_tracking_uri()
    try:
        output = run_experiment(path, tmp_path)
    finally:
        mlflow.set_tracking_uri(previous_uri)
    assert all(sha256(p) == digest for p, digest in previous.items())
    assert any(read.get("filters") for read in parquet_reads)
    wide_read = next(read for read in parquet_reads if "d_160" in read.get("columns", []))
    assert "d_161" not in wide_read["columns"]
    record = json.loads((output / "run_info.json").read_text(encoding="utf-8"))
    assert record["status"] == "FINISHED"
    assert record["n_model_fits"] == 24 and record["evaluation_observations"] == 72
    assert not record["test_labels_loaded"] and not record["test_evaluated"]
    assert record["original_summary_reproduced"] and record["input_hashes_unchanged"]
    for name, digest in record["artifact_sha256"].items():
        assert sha256(output / name) == digest
    manifest = pd.read_csv(output / "model_manifest.csv")
    assert len(manifest) == 24
    assert all(sha256(tmp_path / row.path) == row.sha256 for row in manifest.itertuples())
    series = pd.read_csv(output / "per_series.csv")
    assert series.method.nunique() == 3
    assert series.loc[series.method.eq(NEW_MODEL)].n_windows.eq(6).all()
    audit = pd.read_csv(output / "training_audit.csv")
    assert audit.earliest_used_feature_day.ge(25).all()
    assert audit.last_label_day.le(audit.origin_day).all()
