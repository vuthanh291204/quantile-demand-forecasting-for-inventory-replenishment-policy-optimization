"""Direct forecasts of daily means and quantiles, sharing an origin and target grid."""
import lightgbm as lgb
import numpy as np

from src.data.daily_features import EXTRA
from src.data.direct_features import FORECAST_KEYS
from src.forecast.quantile_model import model_inputs, quantile_name

POINT_PARAMS = {"n_estimators": 160, "learning_rate": .04, "num_leaves": 15,
                    "min_child_samples": 250, "random_state": 29, "n_jobs": 4, "verbosity": -1}
POINT_METHODS = ("direct_l2", "enriched_l2", "scaled_l2", "scaled_poisson")


def level(frame):
    """Stabilize the exposure of slow sellers without using any target-day observations."""
    return (.5 * frame.ewm_14 + .3 * frame.origin_sales_roll_mean_28
            + .2 * frame.mean_112).to_numpy(dtype=float).clip(min=.25)


def ordered(forecast, quantiles):
    result = forecast.copy()
    names = [quantile_name(alpha) for alpha in quantiles]
    raw = [f"{name}_raw" for name in names]
    values = np.sort(forecast[raw].to_numpy(), axis=1)
    result[raw] = values
    result[names] = np.maximum(values, 0.)
    return result


def fit_daily(train, future, qcfg, cfg, save):
    if train.day.max() > future.origin_day.min() or "sales" in future:
        raise ValueError("Labels must end by the forecast origin")
    x, levels = model_inputs(train, cfg)
    z, _ = model_inputs(future, cfg, levels)
    base = list(x)
    x[EXTRA], z[EXTRA] = train[EXTRA], future[EXTRA]
    y = train.sales.to_numpy(dtype=float)
    if not np.isfinite(y).all() or (y < 0).any():
        raise ValueError("Invalid sales labels")
    points = future[FORECAST_KEYS].copy()
    for name in POINT_METHODS:
        cols = base if name == "direct_l2" else list(x)
        scaled = name.startswith("scaled")
        scale = level(train) if scaled else None
        objective = "poisson" if name == "scaled_poisson" else "regression"
        model = lgb.LGBMRegressor(**POINT_PARAMS, objective=objective)
        model.fit(x[cols], y / scale if scaled else y, sample_weight=scale)
        values = model.predict(z[cols], validate_features=True)
        points[name] = np.maximum(values * level(future) if scaled else values, 0.)
        save(name, model)

    interval = future[FORECAST_KEYS].copy()
    for alpha in qcfg.quantiles:
        name = quantile_name(alpha)
        model = lgb.LGBMRegressor(**qcfg.model_params, alpha=alpha)
        model.fit(x, y)
        values = model.predict(z, validate_features=True)
        interval[f"{name}_raw"] = values
        interval[name] = np.maximum(values, 0.)
        save(name, model)
    return points, interval, levels
