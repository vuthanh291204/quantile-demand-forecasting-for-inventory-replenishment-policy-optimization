"""Origin-specific demand features for daily point and quantile forecasts."""
import numpy as np
import pandas as pd

from src.data.split import day_columns

EXTRA = [
    "mean_56", "mean_112", "ewm_14", "recent_ratio", "std_56", "zero_share_56",
    "positive_mean_56", "days_since_sale_112", "weekday_mean", "weekday_ratio",
    "iqr_mean_56", "iqr_spikes_56", "iqr_origin_spike",
]


def history_features(sales, closed, horizon):
    """One origin, rows by SKU, most recent day on the right. No labels or prices."""
    sales = np.asarray(sales, dtype=float)
    closed = np.asarray(closed, dtype=bool)
    if (sales.ndim != 2 or closed.shape != (sales.shape[1],) or sales.shape[1] < 28
            or not np.isfinite(sales).all() or (sales < 0).any()):
        raise ValueError("Expected complete nonnegative histories of at least 28 days")
    data = np.where(closed[-112:], np.nan, sales[:, -112:])
    recent = data[:, -56:]
    if (~closed[-28:]).sum() == 0:
        raise ValueError("Missing open days")
    mean = np.nanmean(data, axis=1)
    positive = recent > 0
    count = positive.sum(axis=1)
    # Never treat zero sales as missing. Only use positives to estimate the upper fence.
    fence = np.full(len(data), np.inf)
    eligible = count >= 10
    if eligible.any():
        q1, q3 = np.nanquantile(np.where(positive, recent, np.nan)[eligible], [.25, .75], axis=1)
        fence[eligible] = np.where(q3 > q1, q3 + 1.5 * (q3 - q1), np.inf)
    spikes = recent > fence[:, None]
    ages = np.arange(data.shape[1])[::-1]
    weights = (0.5 ** (ages / 14)) * ~closed[-112:]
    features = {
        "mean_56": np.nanmean(recent, axis=1),
        "mean_112": mean,
        "ewm_14": np.nansum(data * weights, axis=1) / weights.sum(),
        "recent_ratio": (np.nanmean(data[:, -28:], axis=1) + .25) / (mean + .25),
        "std_56": np.nanstd(recent, axis=1),
        "zero_share_56": 1 - count / (~closed[-56:]).sum(),
        "positive_mean_56": np.nansum(recent, axis=1) / np.maximum(count, 1),
        "days_since_sale_112": np.where(data > 0, ages, len(ages)).min(axis=1),
        "iqr_mean_56": np.nanmean(np.minimum(recent, fence[:, None]), axis=1),
        "iqr_spikes_56": spikes.sum(axis=1),
        "iqr_origin_spike": spikes[:, -1],
    }
    # For day t+h use only observed t-a with (a+h) divisible by seven.
    weekday = np.column_stack([
        np.nanmean(data[:, (ages + h) % 7 == 0], axis=1) for h in range(1, 8)
    ])
    weekday = weekday[:, np.arange(horizon) % 7]
    result = {k: np.repeat(v, horizon) for k, v in features.items()}
    result["weekday_mean"] = weekday.ravel()
    result["weekday_ratio"] = ((weekday + .25) / (mean[:, None] + .25)).ravel()
    return pd.DataFrame(result, columns=EXTRA, dtype="float32")


def enrich(table, wide, closed, first_day, horizon, *, add_level=False):
    """Attach by explicit keys, irrespective of the order of the inputs."""
    blocks = []
    for origin in sorted(table.origin_day.unique()):
        start = max(first_day, origin - 111)
        days = day_columns(start, origin)
        block = history_features(wide[days], closed.loc[start:origin], horizon)
        if add_level:
            weights = 0.5 ** (np.arange(len(days))[::-1] / 10)
            weights *= ~closed.loc[start:origin].to_numpy()
            block["ewm_10"] = np.repeat(np.average(wide[days], axis=1, weights=weights), horizon)
        block["id"] = np.repeat(wide.index, horizon)
        block["origin_day"] = origin
        block["horizon"] = np.tile(np.arange(1, horizon + 1), len(wide))
        blocks.append(block)
    result = table.merge(pd.concat(blocks, ignore_index=True), how="left",
                         on=["id", "origin_day", "horizon"], validate="one_to_one")
    if not np.isfinite(result[EXTRA].to_numpy()).all():
        raise ValueError("Missing daily features")
    return result
