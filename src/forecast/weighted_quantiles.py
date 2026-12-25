"""Sample weights for the mixed daily quantile model, training only."""
import lightgbm as lgb
import numpy as np

from src.data.daily_features import EXTRA
from src.data.direct_features import FORECAST_KEYS
from src.forecast.quantile_model import model_inputs, quantile_name

HALF_LIVES = {"E5": 365, "E6": 180}
METHODS = (*HALF_LIVES, "E7")


def training_weights(train, cutoff, method):
    """Age is label age. Volume is the open-day mean known at each sample's origin."""
    if (train.empty or not np.isfinite(train.day).all() or (train.day > cutoff).any()
            or not train.day.gt(train.origin_day).all()):
        raise ValueError("Training labels must follow their origin and end by the cutoff")
    if method in HALF_LIVES:
        age = cutoff - train.day.to_numpy(dtype=float)
        w = np.exp2(-age / HALF_LIVES[method])
    elif method == "E7":
        mean = train.origin_sales_roll_mean_28.to_numpy(dtype=float)
        if not np.isfinite(mean).all() or (mean < 0).any():
            raise ValueError("Invalid historical mean")
        w = 1 / np.sqrt(np.maximum(1., mean))
    else:
        raise ValueError("Expected E5, E6 or E7")
    if not np.isfinite(w).all() or np.any(w <= 0):
        raise ValueError("Invalid sample weights")
    return w / w.mean()


def fit_window(train, future, qcfg, cfg, save):
    if future.origin_day.nunique() != 1 or "sales" in future:
        raise ValueError("Expected one redacted forecast origin")
    cutoff = int(future.origin_day.iloc[0])
    y = train.sales.to_numpy(dtype=float)
    if not np.isfinite(y).all() or (y < 0).any():
        raise ValueError("Invalid labels")
    x, levels = model_inputs(train, cfg)
    z, _ = model_inputs(future, cfg, levels)
    base = list(x)
    x[EXTRA], z[EXTRA] = train[EXTRA], future[EXTRA]
    forecasts, audit = {}, []
    for method in METHODS:
        weights = training_weights(train, cutoff, method)
        result = future[FORECAST_KEYS].copy()
        for alpha in qcfg.quantiles:
            name = quantile_name(alpha)
            cols = base if alpha <= .5 else list(x)
            model = lgb.LGBMRegressor(**qcfg.model_params, alpha=alpha)
            model.fit(x[cols], y, sample_weight=weights)
            values = model.predict(z[cols], validate_features=True)
            if not np.isfinite(values).all():
                raise ValueError("Invalid forecast")
            result[f"{name}_raw"] = values
            result[name] = np.maximum(values, 0.)
            save(method, name, model)
        forecasts[method] = result
        audit.append({"origin": cutoff, "method": method, "train_rows": len(train),
                      "first_label": int(train.day.min()), "last_label": int(train.day.max()),
                      "min_weight": weights.min(), "mean_weight": weights.mean(),
                      "max_weight": weights.max(), "predictions": len(result)})
        print(f"d_{cutoff} {method} complete", flush=True)
    return forecasts, audit, levels
