"""Validate time cutoffs, volume weighting and per-quantile inputs."""
import numpy as np
import pandas as pd
import pytest

from src.data.daily_features import EXTRA
from src.data.direct_features import direct_feature_columns
from src.data.features import CATEGORICAL_FEATURES, FeatureConfig
from src.forecast.quantile_model import QuantileConfig
from src.forecast.weighted_quantiles import METHODS, fit_window, training_weights


def sample():
    return pd.DataFrame({"origin_day": [1, 366, 546, 726], "day": [2, 367, 547, 727],
                         "origin_sales_roll_mean_28": [0., .5, 4., 100.]})


@pytest.mark.parametrize(("method", "older", "newer"), [("E5", 0, 1), ("E6", 1, 2)])
def test_half_life_is_label_age(method, older, newer):
    frame = sample()
    weights = training_weights(frame, 727, method)
    assert weights.mean() == pytest.approx(1)
    assert weights[older] / weights[newer] == pytest.approx(.5)
    assert (np.diff(weights) > 0).all()
    # Neither training targets nor volumes enter recency weights.
    frame["sales"] = 1000
    frame["origin_sales_roll_mean_28"] = 0.
    frame.loc[2, "origin_day"] -= 10
    np.testing.assert_array_equal(training_weights(frame, 727, method), weights)


def test_e7_prefers_low_volume_without_infinite_weights_or_label_use():
    frame = sample()
    weights = training_weights(frame, 727, "E7")
    assert weights.mean() == pytest.approx(1)
    np.testing.assert_allclose(weights / weights[0], [1., 1., .5, .1])
    frame["sales"] = [0, 10, 100, 999]
    np.testing.assert_array_equal(training_weights(frame, 727, "E7"), weights)
    for invalid in (-1, np.nan, np.inf):
        with pytest.raises(ValueError, match="historical mean"):
            training_weights(frame.assign(origin_sales_roll_mean_28=invalid), 727, "E7")


@pytest.mark.parametrize("method", METHODS)
def test_no_future_or_nonpositive_horizons(method):
    with pytest.raises(ValueError, match="cutoff"):
        training_weights(sample(), 726, method)
    with pytest.raises(ValueError, match="cutoff"):
        training_weights(sample().assign(origin_day=728), 727, method)


def test_real_lightgbm_receives_weights_with_correct_feature_sets(monkeypatch):
    import lightgbm as lgb

    cfg = FeatureConfig()
    qcfg = QuantileConfig((.05, .5, .9, .95), 28, {
        "objective": "quantile", "n_estimators": 3, "n_jobs": 1, "min_child_samples": 2,
        "verbosity": -1,
    }, "test")
    base = direct_feature_columns(cfg)
    idx = np.arange(84)
    train = pd.DataFrame({col: idx % 5 for col in base + EXTRA})
    for col in CATEGORICAL_FEATURES:
        train[col] = "a"
    train["id"] = "item"
    train["horizon"] = idx % 28 + 1
    train["origin_day"] = 100 + (idx // 28) * 28
    train["day"] = train.origin_day + train.horizon
    train["date"] = pd.date_range("2016-01-01", periods=len(train))
    train["sales"] = idx % 11
    future = train.iloc[:28].drop(columns="sales").copy()
    future["origin_day"] = 184
    future["day"] = future.horizon + 184
    future["date"] = pd.date_range("2016-03-25", periods=28)
    future["event_name_1"] = "new"
    observed = []
    original = lgb.LGBMRegressor.fit

    def capture(self, x, y, **kwargs):
        observed.append(kwargs["sample_weight"].copy())
        return original(self, x, y, **kwargs)

    monkeypatch.setattr(lgb.LGBMRegressor, "fit", capture)
    models = {}

    def save(method, name, model):
        models[method, name] = model.feature_name_

    frames, audit, levels = fit_window(train, future, qcfg, cfg, save)
    assert "new" not in levels["event_name_1"]
    assert len(models) == len(observed) == 12
    assert len(audit) == 3
    for i, method in enumerate(METHODS):
        for k, name in enumerate(["q05", "q50", "q90", "q95"]):
            assert models[method, name] == (base if k < 2 else base + EXTRA)
            np.testing.assert_allclose(observed[i * 4 + k], training_weights(train, 184, method))
            np.testing.assert_allclose(frames[method][name], frames[method][name + "_raw"].clip(lower=0))
    with pytest.raises(ValueError, match="redacted"):
        fit_window(train, future.assign(sales=1.), qcfg, cfg, save)
