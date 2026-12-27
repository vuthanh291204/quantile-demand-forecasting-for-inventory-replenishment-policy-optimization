"""Evaluation only: frozen forecasts, single continuous episode, no k sweep."""
from pathlib import Path

import numpy as np
import pandas as pd

from src.data.split import (
    LONG_PATH,
    closed_days,
    day_columns,
    load_day_dates,
    make_windows,
)
from src.evaluation.common_point import POINT_METRICS, point_baselines, series_scores
from src.evaluation.compare_quantile_baseline import PINBALL, empirical_forecast
from src.evaluation.run_quantile_scaling import FIRST_DAY
from src.evaluation.score_quantiles import score_quantile_window
from src.forecast.daily_model import ordered
from src.simulation.calibration import historical_statistics, simulate_candidates
from src.simulation.daily_policy_comparison import deltas, summarize, thresholds
from src.simulation.daily_policy_inputs import COVER, HISTORY, LEAD, QUANTILES
from src.simulation.metrics import load_inventory_cost_config
from src.simulation.policy_selection import initial_from_past


def score_inventory(inputs, wide, prices, closed, split, frozen, target):
    first, last = split.ranges["test"]
    days = last - first + 1
    inputs = inputs.sort_values(["id", "origin_day"])
    keys = pd.MultiIndex.from_product([wide.index, range(first, last + 1)])
    expected = np.minimum((inputs.origin_day - first + 1) // split.horizon,
                          days // split.horizon - 1) * split.horizon + first - 1
    if (not pd.MultiIndex.from_frame(inputs[["id", "origin_day"]]).equals(keys)
            or not inputs.model_cutoff.eq(expected).all()):
        raise ValueError("Missing or mistimed inventory forecast")
    flags = closed.loc[FIRST_DAY:last].to_numpy()
    values = wide[day_columns(FIRST_DAY, last)].to_numpy(dtype=float)
    if not np.isfinite(values).all() or (values < 0).any() or (values % 1).any():
        raise ValueError("Invalid demand")
    history = np.where(flags, 0, values).astype(np.int64)
    start = first - FIRST_DAY
    demand = history[:, start:]
    initial = initial_from_past(history, start - 1, LEAD, HISTORY, COVER, 2.)
    stats = historical_statistics(history, np.arange(start, start + days), HISTORY, LEAD)

    def matrix(name):
        x = inputs[name].to_numpy(float)
        if not np.isfinite(x).all() or (x < 0).any():
            raise ValueError(name)
        return x.reshape(demand.shape)

    mu, cover = matrix("point_lead"), matrix("point_cover")
    fields = {
        "H": (stats["mean_lead"], stats["mean_daily"] * COVER, stats["std_lead"]),
        "P1": (mu, cover, stats["std_lead"]),
        "P3a": (mu, cover, matrix("e5_spread")),
    }
    costs = load_inventory_cost_config()
    price = prices.reindex(wide.index).to_numpy(float)
    if not np.isfinite(price).all() or (price <= 0).any():
        raise ValueError("Invalid price at test origin")
    unit_cost = price * costs.holding.annual_holding_rate / costs.holding.days_per_year
    pieces = []
    for method, k in frozen.items():
        s, upper = thresholds(fields[method], [k])
        sim = simulate_candidates(demand, initial, LEAD, s, upper, np.array([False]), flags[start:])
        raw = {name: v[0] for name, v in sim.items()}
        np.testing.assert_array_equal(raw["total_fulfilled"] + raw["total_lost_sales"], demand.sum(1))
        np.testing.assert_array_equal(initial + raw["total_received"] - raw["total_fulfilled"],
                                      raw["ending_stock"])
        np.testing.assert_array_equal(raw["total_ordered"] - raw["total_received"],
                                      raw["ending_on_order"])
        pieces.append(pd.DataFrame({
            "method": method, "k": k, "id": wide.index, "total_demand": demand.sum(1),
            "initial_stock": initial, "price": price, **raw,
            "cost_usd": raw["closing_stock_unit_days"] * unit_cost
            + raw["n_orders"] * costs.fixed_order_cost,
        }))
    paths = pd.concat(pieces, ignore_index=True)
    summary = deltas(summarize(paths, days, target))
    summary["meets_target"] = summary.pooled_fill.ge(target)
    return paths, summary


def prepare_baselines(output, split):
    """Compute statistical comparators separately, using cutoffs identical to LightGBM."""
    dates = load_day_dates()
    closed = closed_days(dates, split)
    windows = make_windows(*split.ranges["test"], split.horizon)
    frames = []
    for n, (start, end) in enumerate(windows, 1):
        data = pd.read_parquet(LONG_PATH, columns=["id", "d", "sales"],
                               filters=[("d", "in", day_columns(FIRST_DAY, start - 1))])
        wide = data.pivot(index="id", columns="d", values="sales").sort_index()
        history = wide[day_columns(FIRST_DAY, start - 1)].to_numpy(float)
        baseline = point_baselines(history, split.horizon, closed.loc[FIRST_DAY:start - 1].to_numpy())
        frames.append(pd.DataFrame({
            "id": np.repeat(wide.index, split.horizon),
            "day": np.tile(np.arange(start, end + 1), len(wide)),
            "origin_day": start - 1,
            "ETS": baseline["ets_ZZZ_season7"].ravel(),
            "moving_avg_28d": baseline["moving_avg_28d"].ravel(),
        }))
        print(f"Statistical forecasts {n}/{len(windows)}", flush=True)
    pd.concat(frames, ignore_index=True).to_parquet(output / "baselines.parquet", index=False)


def evaluate(output, split, qcfg, frozen, target):
    (output / "scorer.py").write_bytes(Path(__file__).read_bytes())
    dates = load_day_dates()
    closed = closed_days(dates, split)
    long = pd.read_parquet(LONG_PATH, columns=["id", "d", "sales", "sell_price"])
    wide = long.pivot(index="id", columns="d", values="sales").sort_index()
    if len(wide) != 297:
        raise ValueError("Wrong cohort")
    prices = long.loc[long.d.eq(f"d_{split.valid_end}")].set_index("id").sell_price
    windows = make_windows(*split.ranges["test"], split.horizon)
    folders = [output / f"window_{n:02d}" for n in range(1, len(windows) + 1)]
    inputs = pd.concat([pd.read_parquet(d / "components.parquet") for d in folders],
                       ignore_index=True)
    paths, summary = score_inventory(inputs, wide, prices, closed, split, frozen, target)
    paths.to_csv(output / "inventory_by_sku.csv", index=False)
    summary.to_csv(output / "inventory.csv", index=False)
    print(summary.to_string(index=False), flush=True)
    baselines = pd.read_parquet(output / "baselines.parquet")
    points, intervals = [], []
    for n, (start, end) in enumerate(windows, 1):
        forecast = pd.read_parquet(folders[n - 1] / "forecast.parquet")
        forecast = forecast.sort_values(["id", "day"]).reset_index(drop=True)
        for name in QUANTILES:
            forecast[name + "_raw"] = forecast[name]
        pred = ordered(forecast, qcfg.quantiles)
        empirical = empirical_forecast(wide, dates, closed, start - 1, split.horizon)
        for name, frame in [("LightGBM", pred), ("history_56", empirical)]:
            rows, _, _ = score_quantile_window(wide, frame, start - 1, split.horizon, dates, closed)
            rows = rows.loc[rows.variant.eq("clipped")].copy()
            rows["pinball_mean_four"] = rows[PINBALL].mean(axis=1)
            intervals.append(rows.assign(method=name, window=n))
        history = wide[day_columns(FIRST_DAY, start - 1)].to_numpy(float)
        actual = wide[day_columns(start, end)].to_numpy(float)
        keep = ~closed.loc[start:end].to_numpy()
        baseline = baselines.loc[baselines.origin_day.eq(start - 1)].sort_values(["id", "day"])
        if not np.array_equal(baseline[["id", "day"]].to_numpy(), pred[["id", "day"]].to_numpy()):
            raise ValueError("Statistical forecasts and LightGBM must have identical keys")
        for name, y in [("LightGBM", pred.point.to_numpy().reshape(actual.shape)),
                        ("moving_avg_28d", baseline.moving_avg_28d.to_numpy().reshape(actual.shape)),
                        ("ETS", baseline.ETS.to_numpy().reshape(actual.shape))]:
            scores = series_scores(actual, y, history, keep)
            points.append(scores.assign(method=name, window=n, id=wide.index,
                                        sold=actual[:, keep].sum(1), predicted=y[:, keep].sum(1)))
        print(f"Scored window {n}/{len(windows)}", flush=True)
    point = pd.concat(points, ignore_index=True)
    quantile = pd.concat(intervals, ignore_index=True)
    for task, rows, metrics in [
        ("point", point, POINT_METRICS),
        ("quantile", quantile, [*PINBALL, "pinball_mean_four",
                                "interval90_coverage", "interval90_mean_width_ordered"]),
    ]:
        rows.to_csv(output / f"{task}_scores.csv", index=False)
        rows.groupby(["method", "window"])[metrics].mean().to_csv(output / f"{task}_windows.csv")
        stats = rows.groupby("method")[metrics].mean()
        if task == "point":
            totals = rows.groupby("method")[["sold", "predicted"]].sum()
            stats["bias_pct_open_days"] = 100 * (totals.predicted / totals.sold - 1)
            stats["defined_rmsse"] = rows.groupby("method").rmsse.count()
        stats.to_csv(output / f"{task}.csv")
        print(stats.to_string(), flush=True)
