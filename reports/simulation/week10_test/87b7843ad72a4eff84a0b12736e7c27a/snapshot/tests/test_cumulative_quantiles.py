"""Cumulative labels, cutoff isolation and a persisted small quantile fit."""

import json
from dataclasses import replace

import mlflow
import numpy as np
import pandas as pd
import pytest

import src.forecast.cumulative_quantiles as cumulative_module
from src.data.direct_features import build_direct_forecast_table, direct_feature_columns
from src.data.features import CATEGORICAL_FEATURES, FeatureConfig
from src.data.split import SplitConfig
from src.forecast.cumulative_quantiles import (
    CumulativeQuantileBundle,
    build_cumulative_training_table,
    fit_cumulative_quantiles,
    predict_cumulative_batch,
    predict_cumulative_quantiles,
    run_first_decision,
)
from src.forecast.quantile_model import load_quantile_config
from src.simulation.quantile_policy import DEFAULT_CONFIG
from src.tracking import TrackingConfig, configure_tracking


@pytest.fixture
def cumulative_data():
    days = np.arange(1, 121)
    return pd.concat([pd.DataFrame({
        "id": name, "d": [f"d_{d}" for d in days],
        "date": pd.date_range("2015-11-01", periods=120),
        "sales": days * scale, "sell_price": 2.0,
        "item_id": name, "dept_id": "FOODS_1", "store_id": "CA_1", "state_id": "CA",
        "event_name_1": None, "event_type_1": None, "event_name_2": None, "event_type_2": None,
        "snap_CA": 0, "snap_TX": 0, "snap_WI": 0,
    }) for name, scale in (("a", 1), ("b", 10))], ignore_index=True)


def test_sum_labels_exclude_origin_and_include_all_calendar_days_with_closure(cumulative_data):
    cfg = FeatureConfig()
    table = build_cumulative_training_table(cumulative_data, 60, (2, 7), 7, cfg)
    assert set(table["horizon"]) == {2, 7}
    assert table["day"].max() <= 60
    assert "sales" not in table.columns
    assert "demand_sum" not in direct_feature_columns(cfg)
    for row in table.itertuples():
        scale = 1 if row.id == "a" else 10
        # d_55 is Christmas; it contributes zero even though invented sales are positive.
        expected = scale * sum(d for d in range(row.origin_day + 1, row.day + 1) if d != 55)
        assert row.demand_sum == expected
    a = table.loc[table["id"].eq("a") & table["origin_day"].eq(53)]
    assert a.set_index("horizon")["demand_sum"].to_dict() == {2: 54, 7: 344}


def test_future_mutations_do_not_change_training_and_target_is_not_an_origin_feature(cumulative_data):
    cfg = FeatureConfig()
    before = build_cumulative_training_table(cumulative_data, 60, (2, 7), 7, cfg)
    changed = cumulative_data.copy()
    future = changed["d"].str.slice(2).astype(int).gt(60)
    changed.loc[future, "sales"] = -999999
    changed.loc[future, "sell_price"] = np.inf
    pd.testing.assert_frame_equal(
        before, build_cumulative_training_table(changed, 60, (2, 7), 7, cfg),
    )
    changed = cumulative_data.copy()
    changed.loc[changed["d"].eq("d_60"), "sales"] = 999999
    after = build_cumulative_training_table(changed, 60, (2, 7), 7, cfg)
    pd.testing.assert_frame_equal(before.drop(columns="demand_sum"), after.drop(columns="demand_sum"))
    assert not before["demand_sum"].equals(after["demand_sum"])


def small_settings():
    cfg = load_quantile_config(DEFAULT_CONFIG)
    return replace(cfg, quantiles=(0.5, 0.95), origin_stride=7, model_params={
        **cfg.model_params, "n_estimators": 8, "min_child_samples": 2, "n_jobs": 1,
    })


def test_predictions_redact_future_sales_prices_and_reject_backdated_model_use(cumulative_data):
    bundle, info = fit_cumulative_quantiles(
        cumulative_data, 60, (2, 7), small_settings(), FeatureConfig(),
    )
    expected = predict_cumulative_quantiles(bundle, cumulative_data, 61)
    assert info["target"] == "cumulative_demand"
    assert info["max_training_target_day"] <= 60
    assert len(expected) == 4
    assert expected["fit_end_day"].eq(60).all()
    assert expected["origin_day"].eq(61).all()
    assert expected["target"].eq("cumulative_demand").all()
    assert expected["end_day"].eq(expected["origin_day"] + expected["period_days"]).all()
    assert expected[["q50_sum", "q95_sum"]].ge(0).all().all()
    changed = cumulative_data.copy()
    future = changed["d"].str.slice(2).astype(int).gt(61)
    changed.loc[future, "sales"] = -999999
    changed.loc[future, "sell_price"] = np.inf
    pd.testing.assert_frame_equal(expected, predict_cumulative_quantiles(bundle, changed, 61))
    with pytest.raises(ValueError, match="cutoff"):
        predict_cumulative_quantiles(bundle, cumulative_data, 59)


def test_first_decision_run_persists_cumulative_target_and_models(cumulative_data, tmp_path):
    previous_uri = mlflow.get_tracking_uri()
    tracking = TrackingConfig("synthetic-cumulative", tmp_path / "tracking")
    try:
        forecasts, output, run_id = run_first_decision(
            cumulative_data, SplitConfig(1, 60, 88, 116, 28), small_settings(),
            FeatureConfig(), (2, 7), tracking, tmp_path / "reports", DEFAULT_CONFIG,
        )
        saved = pd.read_csv(output / "forecasts_cumulative.csv", parse_dates=["end_date"])
        pd.testing.assert_frame_equal(forecasts, saved, check_dtype=False)
        info = json.loads((output / "run_info.json").read_text(encoding="utf-8"))
        assert info["fit_end_day"] == 60 and info["decision_day"] == 61
        assert info["validation_scored"] is False and info["test_evaluated"] is False
        client, _ = configure_tracking(tracking)
        assert client.get_run(run_id).info.status == "FINISHED"
        assert {a.path for a in client.list_artifacts(run_id, "models")} == {
            "models/q50.txt", "models/q95.txt", "models/category_levels.json", "models/feature_schema.json",
        }
    finally:
        mlflow.set_tracking_uri(previous_uri)


def test_cumulative_quantile_repair_keeps_raw_values_and_marks_crossing(cumulative_data):
    class ConstantModel:
        def __init__(self, value):
            self.value = value

        def predict(self, X, validate_features=True):
            return np.full(len(X), self.value)

    levels = {c: cumulative_data[c].dropna().unique().tolist() for c in CATEGORICAL_FEATURES}
    bundle = CumulativeQuantileBundle(
        {"q50": ConstantModel(6), "q90": ConstantModel(2), "q95": ConstantModel(-1)},
        levels, FeatureConfig(), (2, 7), 60,
    )
    forecasts = predict_cumulative_quantiles(bundle, cumulative_data, 61)
    assert forecasts["quantile_rearranged"].all()
    assert forecasts["q50_sum_raw"].eq(6).all()
    assert forecasts["q90_sum_raw"].eq(2).all()
    assert forecasts["q95_sum_raw"].eq(-1).all()
    assert forecasts["q50_sum"].eq(0).all()
    assert forecasts["q90_sum"].eq(2).all()
    assert forecasts["q95_sum"].eq(6).all()


def test_batch_origin_features_match_independent_original_builder(cumulative_data, monkeypatch):
    features = FeatureConfig()
    bundle = CumulativeQuantileBundle({}, {}, features, (2, 7), 60)
    monkeypatch.setattr(cumulative_module, "_predict_table", lambda bundle, table: table)
    actual = predict_cumulative_batch(bundle, cumulative_data, [60, 61, 62])
    expected = pd.concat([
        build_direct_forecast_table(cumulative_data, day, 7, features) for day in (60, 61, 62)
    ])
    expected = expected.loc[expected["horizon"].isin([2, 7])]
    expected = expected.sort_values(["id", "origin_day", "horizon"]).reset_index(drop=True)
    pd.testing.assert_frame_equal(actual.reset_index(drop=True), expected)
    changed = cumulative_data.copy()
    later = changed["d"].str.slice(2).astype(int).gt(60)
    changed.loc[later, "sales"] = 999999
    changed.loc[later, "sell_price"] = 9999
    mutated = predict_cumulative_batch(bundle, changed, [60, 61, 62])
    pd.testing.assert_frame_equal(actual.loc[actual["origin_day"].eq(60)],
                                  mutated.loc[mutated["origin_day"].eq(60)])


def test_validation_cache_reuses_predictions_without_training(cumulative_data, tmp_path, monkeypatch):
    import src.forecast.inventory_validation as validation_module

    path = tmp_path / "input.parquet"
    cumulative_data.to_parquet(path, index=False)
    tracking = TrackingConfig("synthetic-inventory-validation", tmp_path / "tracking")
    previous_uri = mlflow.get_tracking_uri()
    try:
        args = (cumulative_data, path, SplitConfig(1, 60, 88, 116, 28), small_settings(),
                FeatureConfig(), (2, 7), 14, tracking, tmp_path / "cache")
        first, info = validation_module.get_validation_forecasts(*args)

        def unexpected_fit(*args, **kwargs):
            raise AssertionError("Cache hit must not train models")

        monkeypatch.setattr(validation_module, "fit_cumulative_quantiles", unexpected_fit)
        again, cached = validation_module.get_validation_forecasts(*args)
        pd.testing.assert_frame_equal(first, again)
        assert info["forecast_run_id"] == cached["forecast_run_id"]
        assert len(first) == 2 * 28 * 2
        assert first.loc[first["origin_day"].le(74), "fit_end_day"].eq(60).all()
        assert first.loc[first["origin_day"].gt(74), "fit_end_day"].eq(74).all()
    finally:
        mlflow.set_tracking_uri(previous_uri)


@pytest.mark.parametrize("periods", [(), (0,), (True,), (2.5,), (7, 2), (2, 2)])
def test_invalid_cumulative_periods_are_rejected(cumulative_data, periods):
    with pytest.raises(ValueError, match="period_days"):
        build_cumulative_training_table(cumulative_data, 60, periods, 7, FeatureConfig())
