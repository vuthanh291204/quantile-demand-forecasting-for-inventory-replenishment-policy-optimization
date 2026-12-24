"""Checks for E1/E2 model input boundaries and scoring in original units."""
import numpy as np
import pandas as pd
import pytest
from pandas.testing import assert_frame_equal

from src.data.common_window_features import common_forecast_table, common_training_table
from src.data.features import FeatureConfig
from src.data.split import SplitConfig, closed_days
from src.evaluation.quantile_scaling_report import score_method, volume_groups
from src.evaluation.run_quantile_scaling import (
    fit_window,
    inverse_target,
    transform_inputs,
    transform_target,
)
from src.forecast.quantile_model import QuantileConfig


def test_e1_only_scales_sales_and_preserves_inputs():
    frame = pd.DataFrame({
        "origin_sales": [0, 2, 9], "origin_sales_roll_mean_28": [0, .5, 3],
        "origin_sales_lag_7": [0, 1, 6], "origin_sell_price": [1, 2, 3],
        "horizon": [1, 2, 3], "item_id": pd.Categorical(["a", "b", "c"]),
    }, index=[8, 11, 15])
    before = frame.copy()
    result, scale = transform_inputs(frame, "E1")
    np.testing.assert_array_equal(scale, [1, 1, 3])
    np.testing.assert_array_equal(result.sales_scale, scale)
    np.testing.assert_array_equal(result.origin_sales, [0, 2, 3])
    np.testing.assert_array_equal(result.origin_sales_lag_7, [0, 1, 2])
    np.testing.assert_array_equal(result.origin_sales_roll_mean_28, [0, .5, 1])
    other = ["origin_sell_price", "horizon", "item_id"]
    assert_frame_equal(result[other], frame[other])
    assert_frame_equal(before, frame)


@pytest.mark.parametrize("method", ["E1", "E2"])
def test_label_round_trip_with_zeros_and_large_values(method):
    frame = pd.DataFrame({"origin_sales_roll_mean_28": [0, 2, 120]})
    x, scale = transform_inputs(frame, method)
    sales = np.array([0, 3, 763])
    y = transform_target(sales, scale)
    if method == "E2":
        assert scale is None
        assert_frame_equal(x, frame)
        np.testing.assert_allclose(y, np.log1p(sales))
    else:
        np.testing.assert_allclose(y, [0, 1.5, 763 / 120])
    np.testing.assert_allclose(inverse_target(y, scale), sales, rtol=1e-6)


@pytest.mark.parametrize("value", [-1, np.inf, np.nan])
def test_invalid_sales_are_rejected(value):
    with pytest.raises(ValueError):
        transform_target([value], None)


def test_train_groups_use_only_common_open_days_including_leading_zero():
    wide = pd.DataFrame({"id": ["a", "b", "c"], "d_1": [99, 1, 2], "d_2": [0, 2, 4],
                         "d_3": [99, 0, 0], "d_4": [0, 0, 0], "d_5": [99, 0, 0]}).set_index("id")
    groups = volume_groups(wide, pd.Series({2: False, 3: True, 4: False}), 2, 4)
    assert groups.train_mean.tolist() == [0, 1, 2]
    assert groups.volume_group.tolist() == ["low", "middle", "high"]


@pytest.mark.parametrize("method, n_features", [("E1", 24), ("E2", 23)])
def test_small_fit_and_future_mutation(method, n_features):
    days = np.arange(1, 100)
    frame = pd.DataFrame({
        "d": [f"d_{d}" for d in days], "date": pd.date_range("2015-01-01", periods=len(days)),
        "id": "a", "sales": (days % 8).astype(float), "sell_price": 2.0,
        "item_id": "a", "dept_id": "FOODS_1", "store_id": "WI_1", "state_id": "WI",
        "event_name_1": None, "event_type_1": None, "event_name_2": None, "event_type_2": None,
        "snap_CA": 1, "snap_TX": 0, "snap_WI": 0,
    })
    cfg = FeatureConfig()
    qcfg = QuantileConfig((.05, .5, .9, .95), 4, {
        "objective": "quantile", "n_estimators": 2, "n_jobs": 1, "verbosity": -1,
    }, "tiny")
    train = common_training_table(frame, 92, 10, 4, 4, cfg)
    future = common_forecast_table(frame, 92, 10, 4, cfg)
    frame.loc[days > 92, ["sales", "sell_price"]] = 99999
    assert_frame_equal(future, common_forecast_table(frame, 92, 10, 4, cfg))
    assert_frame_equal(train, common_training_table(frame, 92, 10, 4, 4, cfg))
    models = {}
    pred, _ = fit_window(train, future, method, qcfg, cfg, models.__setitem__)
    assert set(models) == {"q05", "q50", "q90", "q95"}
    for name, model in models.items():
        assert len(model.feature_name_) == n_features
        assert ("sales_scale" in model.feature_name_) == (method == "E1")
        np.testing.assert_array_equal(pred[name], pred[name + "_raw"].clip(lower=0))
    assert "sales" not in pred


def test_score_uses_original_units_and_masks_closure():
    split = SplitConfig(1, 1, 3, 5, 2)
    dates = pd.Series(pd.date_range("2015-12-23", periods=5), index=range(1, 6))
    wide = pd.DataFrame({"d_2": [3], "d_3": [99]}, index=pd.Index(["a"], name="id"))
    pred = pd.DataFrame({"id": "a", "window": 1, "origin_day": 1, "day": [2, 3],
                         "horizon": [1, 2], "date": dates.loc[[2, 3]].to_numpy()})
    for q, value in (("q05", 0), ("q50", 1), ("q90", 5), ("q95", 4)):
        pred[q] = pred[q + "_raw"] = float(value)
    scores, _, _ = score_method(pred, wide, dates, closed_days(dates, split), split)
    assert scores.mae_q50.eq(2).all()
    assert scores.crossing_rate.eq(1).all()
    assert scores.n_evaluated.eq(1).all()
    with pytest.raises(ValueError, match="grid"):
        score_method(pred.iloc[:1], wide, dates, closed_days(dates, split), split)
