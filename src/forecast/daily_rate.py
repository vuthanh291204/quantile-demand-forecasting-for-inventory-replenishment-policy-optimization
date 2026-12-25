"""Low-complexity LightGBM adjustments to a short exponential demand level."""
import lightgbm as lgb
import numpy as np

from src.forecast.daily_model import ordered
from src.forecast.quantile_model import model_inputs

PARAMS = {"objective": "regression", "n_estimators": 100, "learning_rate": .04,
          "num_leaves": 9, "min_child_samples": 500, "random_state": 29,
          "n_jobs": 4, "verbosity": -1}
CONTEXT = ["store_id", "dept_id", "day_of_week", "day_of_month", "has_event", "is_closed",
           "snap", "horizon"]
HISTORY = ["ewm_10", "zero_share_56", "weekday_ratio", "recent_ratio", "days_since_sale_112"]
METHODS = ("calendar_rate", "history_rate", "block_rate")


def design(frame, cfg, levels=None):
    base, levels = model_inputs(frame, cfg, levels)
    x = base[CONTEXT].copy()
    x[HISTORY] = frame[HISTORY]
    return x, levels


def fit_rates(train, future, cfg, save):
    if (train.day.max() > future.origin_day.min() or "sales" in future
            or not np.isfinite(train.sales).all() or train.sales.min() < 0):
        raise ValueError("Training labels must be valid and observed by the origin")
    x, levels = design(train, cfg)
    z, _ = design(future, cfg, levels)
    scale = train.ewm_10.clip(lower=.1)
    y = train.sales / scale
    # One reweighting step around the initial level for a block RMSE objective.
    # Label-derived weights are computed ONLY over complete blocks in the training set.
    errors = (train.sales - scale) ** 2
    block_rmse = np.sqrt(errors.groupby([train.id, train.origin_day]).transform("mean"))
    weights = scale * np.sqrt(scale) / block_rmse.clip(lower=.25)
    result = future[["id", "day", "ewm_10"]].copy()
    for name in METHODS:
        cols = CONTEXT if name == "calendar_rate" else CONTEXT + HISTORY
        model = lgb.LGBMRegressor(**PARAMS)
        model.fit(x[cols], y, sample_weight=weights if name == "block_rate" else scale)
        result[name] = (model.predict(z[cols], validate_features=True)
                        * future.ewm_10.clip(lower=.1)).clip(lower=0)
        save(name, model)
    return result, levels


def mixed_quantiles(base, enriched, quantiles):
    """Keep E0's center and the enriched upper tail, paired by series and target."""
    keys = ["id", "day", "origin_day", "horizon", "window"]
    cols = ["q05_raw", "q50_raw"]
    mixed = enriched.drop(columns=cols).merge(base[keys + cols], on=keys, how="left",
                                             validate="one_to_one")
    if mixed[cols].isna().any().any() or len(base) != len(enriched):
        raise ValueError("Unpaired quantile rows")
    return ordered(mixed, quantiles)
