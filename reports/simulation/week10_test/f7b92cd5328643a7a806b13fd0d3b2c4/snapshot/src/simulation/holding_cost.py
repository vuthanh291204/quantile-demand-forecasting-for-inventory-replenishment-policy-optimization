"""Assumed annual holding rate and origin-only M5 inventory valuation.

Run: python -m src.simulation.holding_cost
This prints unit costs; simulation-level cost and service metrics follow later.
"""

from __future__ import annotations

import argparse
import math
import tomllib
from dataclasses import dataclass
from numbers import Real
from pathlib import Path

import pandas as pd

from src.data.split import LONG_PATH, REPO_ROOT, load_config
from src.simulation.inventory import _integer

DEFAULT_CONFIG = REPO_ROOT / "configs" / "inventory_costs.toml"
DEFAULT_SERIES = "FOODS_2_148_WI_1_evaluation"


def _nonnegative_finite(value: object, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, Real):
        raise TypeError(f"{name} must be a finite nonnegative number")
    result = float(value)
    if not math.isfinite(result) or result < 0:
        raise ValueError(f"{name} must be a finite nonnegative number")
    return result


@dataclass(frozen=True)
class HoldingCostConfig:
    """Rate is a decimal fraction; year length is an explicit assumption."""

    annual_holding_rate: float
    days_per_year: int

    def __post_init__(self) -> None:
        _nonnegative_finite(self.annual_holding_rate, "annual_holding_rate")
        _integer(self.days_per_year, "days_per_year", minimum=1)


def load_holding_cost_config(path: Path = DEFAULT_CONFIG) -> HoldingCostConfig:
    with open(path, "rb") as file:
        raw = tomllib.load(file)
    return HoldingCostConfig(**raw["holding"])


def daily_unit_holding_cost(unit_value: float, config: HoldingCostConfig) -> float:
    """Return USD per unit per calendar day without currency rounding.

    Unit value must be positive. The rate may be zero for sensitivity runs.
    This is an assumed cost model, not an observed operating expense.
    """
    value = _nonnegative_finite(unit_value, "unit_value")
    if value == 0:
        raise ValueError("unit_value must be positive")
    return value * config.annual_holding_rate / config.days_per_year


def m5_price_at_origin(long: pd.DataFrame, *, series_id: str, origin_day: int) -> float:
    """Read exactly one known origin-day price, never a future price.

    M5 sell_price is a retail price, used here as a unit-value proxy. Missing
    or invalid origin prices are errors; no future fill or cross-series fill.
    The caller keeps this value fixed over its evaluation period.
    """
    origin = _integer(origin_day, "origin_day", minimum=1)
    required = {"id", "d", "sell_price"}
    if not required.issubset(long.columns):
        raise ValueError(f"Missing price columns: {sorted(required - set(long.columns))}")
    price = long.loc[
        long["id"].eq(series_id) & long["d"].eq(f"d_{origin}"), "sell_price"
    ]
    if len(price) != 1:
        raise ValueError("Need exactly one origin-day price for the selected series")
    value = _nonnegative_finite(price.iloc[0], "origin sell_price")
    if value == 0:
        raise ValueError("origin sell_price must be positive")
    return value


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--series-id", default=DEFAULT_SERIES)
    parser.add_argument("--cost-config", type=Path, default=DEFAULT_CONFIG)
    args = parser.parse_args()
    config = load_holding_cost_config(args.cost_config)
    origin = load_config().train_end
    long = pd.read_parquet(LONG_PATH, columns=["id", "d", "sell_price"])
    value = m5_price_at_origin(long, series_id=args.series_id, origin_day=origin)
    daily_cost = daily_unit_holding_cost(value, config)
    print("Holding-cost setup: rate, year length and retail-price valuation are assumptions.")
    print(f"Annual holding rate: {config.annual_holding_rate:.2%}")
    print(f"Days per year: {config.days_per_year}")
    print(f"Series: {args.series_id}")
    print(f"Price origin: d_{origin} (training cutoff)")
    print(f"M5 sell_price used as fixed unit value: {value:.6f} USD/unit")
    print(f"Annual unit holding cost: {daily_cost * config.days_per_year:.12f} USD/unit/year")
    print(f"Daily unit holding cost: {daily_cost:.12f} USD/unit/day")


if __name__ == "__main__":
    main()
