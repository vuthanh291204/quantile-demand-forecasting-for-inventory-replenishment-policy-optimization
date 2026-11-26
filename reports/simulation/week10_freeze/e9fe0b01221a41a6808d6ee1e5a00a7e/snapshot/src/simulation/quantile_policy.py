"""Daily (s,S) decisions from directly predicted cumulative demand quantiles.

Run the invented case without flags; --m5 fits a new cumulative model on
train and previews thresholds for the end of the first validation day.
"""

from __future__ import annotations

import argparse
import math
import tomllib
from dataclasses import dataclass, replace
from numbers import Real
from pathlib import Path

import numpy as np
import pandas as pd

from src.data.split import LONG_PATH, REPO_ROOT, load_config
from src.forecast.quantile_model import quantile_name
from src.simulation.inventory import _integer, simulate_inventory
from src.simulation.policies import SSPolicy, _closed_order_days

DEFAULT_CONFIG = REPO_ROOT / "configs" / "inventory_quantile.toml"


@dataclass(frozen=True)
class QuantilePolicyConfig:
    lead_time_days: int
    order_cover_days: int
    quantile: float
    threshold_scale: float = 1.0

    def __post_init__(self):
        _integer(self.lead_time_days, "lead_time_days", minimum=1)
        _integer(self.order_cover_days, "order_cover_days", minimum=1)
        q = self.quantile
        if isinstance(q, bool) or not isinstance(q, Real) or not math.isfinite(q) or not 0 < q < 1:
            raise ValueError("quantile must be finite and strictly between zero and one")
        scale = self.threshold_scale
        if (isinstance(scale, bool) or not isinstance(scale, Real)
                or not math.isfinite(scale) or scale <= 0):
            raise ValueError("threshold_scale must be finite and positive")

    @property
    def period_days(self):
        return (self.lead_time_days, self.lead_time_days + self.order_cover_days)


def load_quantile_policy_config(path=DEFAULT_CONFIG):
    with open(path, "rb") as file:
        return QuantilePolicyConfig(**tomllib.load(file)["policy"])


def make_quantile_ss_policy(forecasts, *, series_id, config, closed_order_days=()):
    """Use only forecasts issued at the current end-of-day decision origin.

    Quantiles are of the next L and L+cover days' TOTAL demand. The longer
    level is raised to at least s+1, with every adjustment exposed in the
    returned ledger. Missing origins raise an error, never a future fallback.
    """
    value_col = f"{quantile_name(config.quantile)}_sum"
    columns = {"id", "origin_day", "period_days", "end_day", "fit_end_day", "target", value_col}
    if not columns.issubset(forecasts.columns):
        raise ValueError("Need cumulative quantiles with target, period and fitting provenance")
    rows = forecasts.loc[forecasts["id"].eq(series_id)].copy()
    if rows.empty or not rows["target"].eq("cumulative_demand").all():
        raise ValueError("Need cumulative_demand forecasts for the selected series")
    for col in ("origin_day", "period_days", "end_day", "fit_end_day"):
        rows[col] = [_integer(v, col, minimum=1) for v in rows[col]]
    if (rows["fit_end_day"] > rows["origin_day"]).any():
        raise ValueError("Model fitting cutoff cannot be later than a decision origin")
    if not rows["end_day"].eq(rows["origin_day"] + rows["period_days"]).all():
        raise ValueError("Forecast end_day must equal origin_day + period_days")
    rows = rows.loc[rows["period_days"].isin(config.period_days)]
    if rows.empty or rows.duplicated(["origin_day", "period_days"]).any():
        raise ValueError("Need unique cumulative forecast keys")
    values = rows[value_col].to_numpy(dtype=float)
    if (rows[value_col].map(lambda v: isinstance(v, (bool, np.bool_))).any()
            or not np.isfinite(values).all() or (values < 0).any()):
        raise ValueError("Cumulative quantiles must be finite and nonnegative after clipping")
    closed = _closed_order_days(closed_order_days)
    by_day, records = {}, []
    for day, block in rows.groupby("origin_day", sort=True):
        if set(block["period_days"]) != set(config.period_days) or block["fit_end_day"].nunique() != 1:
            raise ValueError("Need both periods from the same fitted model at every origin")
        lookup = block.set_index("period_days")[value_col]
        short, longer = (float(lookup.loc[p]) for p in config.period_days)
        s = math.ceil(short * config.threshold_scale)
        S = max(s + 1, math.ceil(longer * config.threshold_scale))
        by_day[int(day)] = SSPolicy(s, S)
        records.append({
            "id": series_id, "origin_day": int(day), "fit_end_day": int(block["fit_end_day"].iloc[0]),
            "quantile": config.quantile, "threshold_scale": config.threshold_scale,
            "short_sum_quantile": short,
            "long_sum_quantile": longer, "reorder_point": s, "order_up_to": S,
            "horizon_crossing": longer < short,
            "minimum_gap_applied": math.ceil(longer * config.threshold_scale) < s + 1,
        })

    def policy(state):
        if state.lead_time_days != config.lead_time_days:
            raise ValueError("Simulation lead time differs from cumulative forecast periods")
        if state.day in closed:
            return 0
        if state.day not in by_day:
            raise ValueError(f"Missing cumulative forecasts at decision day {state.day}")
        return by_day[state.day](state)

    return policy, pd.DataFrame.from_records(records)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--m5", action="store_true", help="train and preview first M5 decision")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    args = parser.parse_args()
    if args.m5:
        from src.data.features import load_feature_config
        from src.forecast.cumulative_quantiles import run_first_decision
        from src.forecast.quantile_model import load_quantile_config
        from src.tracking import load_tracking_config

        config = load_quantile_policy_config(args.config)
        cfg = load_quantile_config(args.config)
        if config.quantile not in cfg.quantiles:
            raise ValueError("Policy quantile must be among the fitted quantiles")
        tracking = replace(load_tracking_config(), experiment_name=cfg.experiment_name)
        forecasts, output, _ = run_first_decision(
            pd.read_parquet(LONG_PATH), load_config(), cfg, load_feature_config(),
            config.period_days, tracking, REPO_ROOT / "reports" / "simulation" / "cumulative_quantiles",
            args.config,
        )
        _, levels = make_quantile_ss_policy(
            forecasts, series_id="FOODS_2_148_WI_1_evaluation", config=config,
        )
        levels.to_csv(output / "policy_levels_preview.csv", index=False)
        print(levels.to_string(index=False))
        print("Threshold preview only; quantile and policy settings are not service-calibrated.")
        return
    config = QuantilePolicyConfig(2, 3, 0.95)
    forecasts = pd.DataFrame([
        {"id": "invented", "origin_day": day, "period_days": period,
         "end_day": day + period, "fit_end_day": 4,
         "target": "cumulative_demand", "q95_sum": value}
        for day in range(5, 10) for period, value in ((2, 6.0), (5, 12.0))
    ])
    policy, levels = make_quantile_ss_policy(forecasts, series_id="invented", config=config)
    result = simulate_inventory(
        [3, 4, 2, 7, 3], initial_stock=7, lead_time_days=2, start_day=5, policy=policy,
    )
    print("Synthetic example: cumulative forecasts and all other inputs are invented.")
    print("Each decision uses its own origin: next-2-day q95=6, next-5-day q95=12.")
    print(levels.to_string(index=False))
    print(result.daily.to_string(index=False))
    daily = result.daily
    print(f"Demand={daily['demand'].sum()}, fulfilled={daily['fulfilled'].sum()}, "
          f"lost sales={daily['lost_sales'].sum()}, ending stock={daily['closing_stock'].iloc[-1]}")
    print(f"Orders by day: {daily['order_placed'].tolist()}")
    print(f"Pending orders (arrival day -> quantity): {result.pending_orders}")


if __name__ == "__main__":
    main()
