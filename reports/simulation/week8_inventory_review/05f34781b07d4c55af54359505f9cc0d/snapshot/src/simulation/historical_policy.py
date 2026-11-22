"""Fit a historical daily (s, S) rule without reading future sales.

Run without flags for an invented hand-calculated case. --m5 prints fitted
thresholds for one series at the training cutoff; it does not tune or score.
"""

from __future__ import annotations

import argparse
import math
import tomllib
from collections.abc import Iterable
from dataclasses import dataclass
from numbers import Real
from pathlib import Path

import numpy as np
import pandas as pd

from src.data.split import LONG_PATH, REPO_ROOT, SplitConfig, closed_days, load_config
from src.simulation.inventory import _integer, simulate_inventory
from src.simulation.policies import SSPolicy

DEFAULT_CONFIG = REPO_ROOT / "configs" / "inventory_historical.toml"


@dataclass(frozen=True)
class HistoricalSSConfig:
    history_days: int
    safety_multiplier: float
    order_cover_days: int

    def __post_init__(self) -> None:
        _integer(self.history_days, "history_days", minimum=2)
        _integer(self.order_cover_days, "order_cover_days", minimum=1)
        k = self.safety_multiplier
        if isinstance(k, bool) or not isinstance(k, Real) or not math.isfinite(k) or k < 0:
            raise ValueError("safety_multiplier must be a finite nonnegative number")


def load_historical_ss_config(path: Path = DEFAULT_CONFIG) -> HistoricalSSConfig:
    with open(path, "rb") as file:
        raw = tomllib.load(file)
    return HistoricalSSConfig(**raw["historical"])


def fit_historical_ss(
    long: pd.DataFrame,
    split: SplitConfig,
    *,
    series_id: str,
    origin_day: int,
    lead_time_days: int,
    config: HistoricalSSConfig,
    closed_order_days: Iterable[int] = (),
) -> tuple[SSPolicy, dict]:
    """Fit heuristic thresholds from recent observed calendar-day demand.

    Use overlapping length-L sums inside the history ending at origin_day.
    Their sample std (ddof=1) measures variability directly over that span;
    no independence or normal-quantile interpretation is assigned to k.
    Assumed closed history days become zero demand but remain in the grid.
    The returned policy is frozen until the caller explicitly fits again.
    """
    origin = _integer(origin_day, "origin_day", minimum=split.first_day)
    lead_time = _integer(lead_time_days, "lead_time_days", minimum=1)
    first = origin - config.history_days + 1
    if origin > split.last_day or first < split.first_day:
        raise ValueError("History window must lie within the available split calendar")
    if config.history_days <= lead_time:
        raise ValueError("Need at least two complete lead-time windows in history")
    required = {"id", "d", "date", "sales"}
    if not required.issubset(long.columns):
        raise ValueError(f"Missing history columns: {sorted(required - set(long.columns))}")
    selected = long.loc[long["id"].eq(series_id)]
    labels = [f"d_{day}" for day in range(first, origin + 1)]
    history = selected.loc[selected["d"].isin(labels), ["d", "date", "sales"]].copy()
    history["day"] = history["d"].str.slice(2).astype(int)
    history = history.sort_values("day")
    if history["day"].tolist() != list(range(first, origin + 1)):
        raise ValueError("Need exactly one row per history day for the selected series")
    history["date"] = pd.to_datetime(history["date"])
    steps = np.diff(history["date"].to_numpy(dtype="datetime64[ns]"))
    if history["date"].isna().any() or not (steps == np.timedelta64(1, "D")).all():
        raise ValueError("History dates must be consecutive calendar days")
    sales = history["sales"].to_numpy(dtype=float)
    if (
        history["sales"].map(lambda v: isinstance(v, (bool, np.bool_))).any()
        or not np.isfinite(sales).all() or (sales < 0).any()
        or (sales != np.floor(sales)).any()
    ):
        raise ValueError("History sales must be finite nonnegative whole-unit quantities")
    prior_labels = [f"d_{day}" for day in range(split.first_day, first + 1)]
    prior_sales = selected.loc[selected["d"].isin(prior_labels), "sales"]
    if not prior_sales.gt(0).any():
        raise ValueError("Series must have started selling by the history window start")
    closed = closed_days(history["date"], split)
    demand = pd.Series(np.where(closed.to_numpy(), 0.0, sales))
    lead_sums = demand.rolling(lead_time).sum().dropna()
    mean_daily = float(demand.mean())
    mean_lead = float(lead_sums.mean())
    std_lead = float(lead_sums.std(ddof=1))
    safety_stock = float(config.safety_multiplier * std_lead)
    s = math.ceil(mean_lead + safety_stock)
    order_gap = max(1, math.ceil(mean_daily * config.order_cover_days))
    policy = SSPolicy(s, s + order_gap, closed_days=closed_order_days)
    info = {
        "series_id": series_id,
        "origin_day": origin,
        "history_start": first,
        "history_end": origin,
        "history_days": config.history_days,
        "closed_history_days": int(closed.sum()),
        "lead_time_days": lead_time,
        "lead_window_count": len(lead_sums),
        "mean_daily_demand": mean_daily,
        "mean_lead_demand": mean_lead,
        "std_lead_demand": std_lead,
        "safety_multiplier": config.safety_multiplier,
        "safety_stock": safety_stock,
        "order_cover_days": config.order_cover_days,
        "order_up_to_gap": order_gap,
        "reorder_point": policy.reorder_point,
        "order_up_to": policy.order_up_to,
    }
    return policy, info


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--m5", action="store_true", help="fit one M5 series on train only")
    parser.add_argument(
        "--config", type=Path, default=DEFAULT_CONFIG,
        help="M5 fit settings; the synthetic example uses its own invented settings",
    )
    args = parser.parse_args()
    if args.m5:
        split = load_config()
        config = load_historical_ss_config(args.config)
        long = pd.read_parquet(LONG_PATH, columns=["id", "d", "date", "sales"])
        series_id = "FOODS_2_148_WI_1_evaluation"
        origin, lead_time = split.train_end, 3
        print("M5 train-only fit; L=3, history settings and threshold formulas are assumptions.")
    else:
        split = SplitConfig(1, 4, 9, 14, 5)
        config = HistoricalSSConfig(history_days=4, safety_multiplier=1.0, order_cover_days=3)
        long = pd.DataFrame({
            "id": "invented",
            "d": [f"d_{day}" for day in range(1, 10)],
            "date": pd.date_range("2015-01-01", periods=9),
            "sales": [1, 1, 3, 3, 3, 4, 2, 7, 3],
        })
        series_id, origin, lead_time = "invented", 4, 2
        print("Synthetic example: all quantities and parameters are illustrative assumptions.")
    policy, info = fit_historical_ss(
        long, split, series_id=series_id, origin_day=origin,
        lead_time_days=lead_time, config=config,
    )
    print(f"Series: {series_id}; history=d_{info['history_start']}..d_{info['history_end']}")
    print(f"History days={info['history_days']}, L={lead_time}, k={config.safety_multiplier}, "
          f"cover days={config.order_cover_days}, closed history days={info['closed_history_days']}")
    print(f"Daily mean={info['mean_daily_demand']:.6f}; lead windows={info['lead_window_count']}")
    print(f"Lead-sum mean={info['mean_lead_demand']:.6f}, std={info['std_lead_demand']:.6f}, "
          f"safety stock before rounding={info['safety_stock']:.6f}")
    print(f"s={policy.reorder_point}, S={policy.order_up_to}, gap={info['order_up_to_gap']}")
    if args.m5:
        print("Fit only: no validation/test scoring, service calibration or cost comparison.")
        return
    result = simulate_inventory(
        [3, 4, 2, 7, 3], initial_stock=7, lead_time_days=lead_time,
        start_day=origin + 1, policy=policy,
    )
    daily = result.daily
    print(daily.to_string(index=False))
    print(f"Demand={daily['demand'].sum()}, fulfilled={daily['fulfilled'].sum()}, "
          f"lost sales={daily['lost_sales'].sum()}, ending stock={daily['closing_stock'].iloc[-1]}")
    print(f"Orders by day: {daily['order_placed'].tolist()}")
    print(f"Pending orders (arrival day -> quantity): {result.pending_orders}")


if __name__ == "__main__":
    main()
