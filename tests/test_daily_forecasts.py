"""Past-only inputs, intermittent histories, quantile repair and paired daily metrics."""
import numpy as np
import pandas as pd
import pytest
from pandas.testing import assert_frame_equal

from src.data.common_window_features import common_forecast_table, common_training_table
from src.data.daily_features import EXTRA, enrich, history_features
from src.data.features import FeatureConfig
from src.data.split import SplitConfig, day_columns
from src.evaluation.calibrate_daily import walk_forward
from src.evaluation.common_point import score_points, series_scores
from src.forecast.daily_model import (
    POINT_METHODS,
    POINT_PARAMS,
    fit_daily,
    level,
    ordered,
)
from src.forecast.daily_rate import METHODS, PARAMS, fit_rates, mixed_quantiles
from src.forecast.quantile_model import QuantileConfig


def test_same_weekday_wraps_without_using_future_and_skips_closure():
    sales = np.arange(1, 36)[None, :]
    closed = np.zeros(35, bool)
    closed[0] = True
    frame = history_features(sales, closed, 28)
    assert frame.weekday_mean.iloc[0] == np.mean([8, 15, 22, 29])
    assert frame.weekday_mean.iloc[6] == np.mean([7, 14, 21, 28, 35])
    assert frame.weekday_mean.iloc[7] == frame.weekday_mean.iloc[0]
    assert frame.mean_112.iloc[0] == np.mean(sales[:, 1:])


def test_iqr_only_changes_robust_features():
    data = np.zeros((4, 56))
    data[0, -21:] = [1, 3] * 10 + [100]
    data[1, -2:] = [1, 100]
    data[2, -21:] = [1] * 20 + [100]
    original = data.copy()
    frame = history_features(data, np.zeros(56, bool), 1)
    np.testing.assert_array_equal(data, original)
    np.testing.assert_array_equal(frame.iqr_origin_spike, [1, 0, 0, 0])
    np.testing.assert_allclose(frame.mean_56, data.mean(axis=1))
    assert frame.iqr_mean_56.iloc[0] == pytest.approx(46 / 56)
    np.testing.assert_allclose(frame.iqr_mean_56[1:], frame.mean_56[1:])
    assert frame.days_since_sale_112.iloc[3] == 56
    assert frame.zero_share_56.iloc[3] == 1
    assert frame.positive_mean_56.iloc[3] == 0
    assert np.isfinite(frame.to_numpy()).all()


def test_origin_and_earliest_boundary_are_respected_even_with_shuffled_ids():
    wide = pd.DataFrame(np.arange(160).reshape(2, 80), index=["x", "y"], columns=day_columns(1, 80))
    closed = pd.Series(False, index=range(1, 81))
    table = pd.DataFrame({"id": ["y", "x"], "origin_day": [61, 51], "horizon": [2, 1]})
    result = enrich(table, wide, closed, 10, 2)
    assert result.id.tolist() == ["y", "x"]
    assert result.mean_112.iloc[0] == np.mean(np.arange(89, 141))
    wide[day_columns(1, 9)] = -99
    wide.loc["x", day_columns(52, 80)] = 9999
    wide.loc["y", day_columns(62, 80)] = 9999
    assert_frame_equal(result, enrich(table, wide, closed, 10, 2))


def test_rmsse_retains_leading_zeros_and_keeps_constant_series_for_mae():
    scores = series_scores([[2, 7], [1, 2]], np.zeros((2, 2)),
                           [[0, 0, 2, 2], [0, 0, 0, 0]], [True, False])
    assert scores.rmsse.iloc[0] == pytest.approx(np.sqrt(3))
    assert np.isnan(scores.rmsse.iloc[1])
    assert scores.mae.tolist() == [2, 1]


def test_paired_grid_checks_keys_and_uses_expanding_history():
    split = SplitConfig(1, 3, 5, 6, 1)
    dates = pd.Series(pd.date_range("2015-01-01", periods=6), index=range(1, 7))
    wide = pd.DataFrame([[0, 0, 0, 2, 2]], columns=day_columns(1, 5), index=["a"])
    points = pd.DataFrame({"id": "a", "window": [1, 2], "day": [4, 5], "test": 0.})
    rows = score_points(points, wide, dates, split, 1)
    assert np.isnan(rows.rmsse.iloc[0])
    assert rows.rmsse.iloc[1] == pytest.approx(np.sqrt(3))
    with pytest.raises(ValueError):
        score_points(points.assign(day=5), wide, dates, split, 1)


def test_ordering_preserves_original_forecasts():
    forecast = pd.DataFrame({"q05_raw": [-1.], "q50_raw": [1.], "q90_raw": [5.], "q95_raw": [3.]})
    result = ordered(forecast, (.05, .5, .9, .95))
    assert result[["q05", "q50", "q90", "q95"]].iloc[0].tolist() == [0, 1, 3, 5]
    assert forecast.q90_raw.iloc[0] == 5


def test_calibration_never_uses_current_or_future_window():
    split = SplitConfig(1, 2, 8, 10, 2)
    wide = pd.DataFrame([[2, 2, 3, 1, 7, 7]], columns=day_columns(3, 8), index=["a"])
    rates = pd.DataFrame({"id": "a", "day": range(3, 9), "block_rate": 1.,
                          "window": [1, 1, 2, 2, 3, 3]})
    current, factors = walk_forward(rates, wide, split)
    assert factors.factor.tolist() == [1., 2., 2.]
    wide[["d_5", "d_6", "d_7", "d_8"]] = 100
    changed, _ = walk_forward(rates, wide, split)
    assert_frame_equal(current.iloc[:4], changed.iloc[:4])
    assert changed.calibrated.iloc[-1] == 51.
    with pytest.raises(ValueError, match="grid"):
        walk_forward(rates.assign(day=5), wide, split)


def test_mixed_quantiles_key_alignment_and_missing_id():
    base = pd.DataFrame({"id": ["a", "b"], "day": 5, "origin_day": 4, "horizon": 1,
                         "window": 1, "q05_raw": 0., "q50_raw": [2., 3.]})
    new = base.iloc[::-1].assign(q50_raw=1., q90_raw=4., q95_raw=8.)
    levels = (.05, .5, .9, .95)
    result = mixed_quantiles(base, new, levels)
    assert result.q50.tolist() == [3., 2.]
    with pytest.raises(ValueError, match="Unpaired"):
        mixed_quantiles(base.iloc[:1], new, levels)


def test_fit_daily_origin_cutoff_and_feature_sets(monkeypatch):
    days = np.arange(1, 97)
    frame = pd.DataFrame({
        "d": [f"d_{d}" for d in days], "date": pd.date_range("2015-01-01", periods=len(days)),
        "id": "a", "sales": (days % 8).astype(float), "sell_price": 2.,
        "item_id": "a", "dept_id": "FOODS_1", "store_id": "WI_1", "state_id": "WI",
        "event_name_1": None, "event_type_1": None, "event_name_2": None, "event_type_2": None,
        "snap_CA": 1, "snap_TX": 0, "snap_WI": 0,
    })
    cfg = FeatureConfig()
    qcfg = QuantileConfig((.05, .5, .9, .95), 4, {
        "objective": "quantile", "n_estimators": 2, "n_jobs": 1, "verbosity": -1,
    }, "tiny")
    monkeypatch.setitem(POINT_PARAMS, "n_estimators", 2)
    monkeypatch.setitem(POINT_PARAMS, "n_jobs", 1)
    wide = frame.pivot(index="id", columns="d", values="sales")
    closed = pd.Series(False, index=days)
    train = enrich(common_training_table(frame, 92, 10, 4, 4, cfg), wide, closed, 10, 4)
    future = enrich(common_forecast_table(frame, 92, 10, 4, cfg), wide, closed, 10, 4)
    frame.loc[days > 92, ["sales", "sell_price"]] = 99999
    changed = frame.pivot(index="id", columns="d", values="sales")
    assert_frame_equal(future, enrich(common_forecast_table(frame, 92, 10, 4, cfg),
                                      changed, closed, 10, 4))
    models = {}
    points, interval, _ = fit_daily(train, future, qcfg, cfg, models.__setitem__)
    assert len(models) == 8
    for name, model in models.items():
        assert set(EXTRA).issubset(model.feature_name_) == (name != "direct_l2")
        assert "sales" not in model.feature_name_
    assert (points[list(POINT_METHODS)] >= 0).all().all()
    assert len(interval) == len(future)
    assert (level(future) >= .25).all()
    with pytest.raises(ValueError, match="Labels"):
        fit_daily(train, future.assign(sales=0.), qcfg, cfg, models.__setitem__)
    monkeypatch.setitem(PARAMS, "n_estimators", 2)
    monkeypatch.setitem(PARAMS, "n_jobs", 1)
    history = enrich(train.drop(columns=EXTRA), wide, closed, 10, 4, add_level=True)
    target = enrich(future.drop(columns=EXTRA), changed, closed, 10, 4, add_level=True)
    expected = np.average(wide.loc["a", day_columns(10, 92)], weights=.5 ** (np.arange(83)[::-1] / 10))
    np.testing.assert_allclose(target.ewm_10, expected)
    rates, _ = fit_rates(history, target, cfg, models.__setitem__)
    assert (rates[list(METHODS)] >= 0).all().all()
    with pytest.raises(ValueError, match="labels"):
        fit_rates(history, target.assign(sales=1.), cfg, models.__setitem__)
