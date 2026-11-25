"""Cost and service metrics for one consecutive, single-series inventory ledger.

Run the invented example without flags; --m5-demo scores the saved week 5
ledger. This module does not calibrate or compare the three policies.
"""

from __future__ import annotations

import argparse
import json
import math
import tomllib
from dataclasses import asdict, dataclass
from pathlib import Path
from uuid import uuid4

import numpy as np
import pandas as pd

from src.data.split import LONG_PATH, REPO_ROOT
from src.simulation.holding_cost import (
    DEFAULT_CONFIG as DEFAULT_COST_CONFIG,
)
from src.simulation.holding_cost import (
    HoldingCostConfig,
    _nonnegative_finite,
    daily_unit_holding_cost,
    m5_price_at_origin,
)
from src.simulation.inventory import _integer, simulate_inventory
from src.simulation.policies import SSPolicy

DEFAULT_SERVICE_CONFIG = REPO_ROOT / "configs" / "inventory_service.toml"
DEFAULT_OUTPUT = REPO_ROOT / "reports" / "simulation" / "week6_metrics"
WEEK5_RUN = REPO_ROOT / "reports" / "simulation" / "week5_demo" / "d38860b57d5740e3b2ad561ed53dd68f"
LEDGER_COLUMNS = (
    "day", "opening_stock", "received", "available_stock", "demand", "fulfilled",
    "lost_sales", "closing_stock", "order_placed", "on_order", "inventory_position",
)


def _target_rate(value, name="target_fill_rate"):
    rate = _nonnegative_finite(value, name)
    if not 0 < rate <= 1:
        raise ValueError(f"{name} must be > 0 and <= 1")
    return rate


@dataclass(frozen=True)
class ServiceConfig:
    metric: str
    primary_target: float
    sensitivity_targets: tuple[float, ...]

    def __post_init__(self):
        if self.metric != "unit_fill_rate":
            raise ValueError("service metric must be unit_fill_rate")
        target = _target_rate(self.primary_target)
        values = tuple(_target_rate(v, "sensitivity target") for v in self.sensitivity_targets)
        if not values or values != tuple(sorted(set(values))) or target not in values:
            raise ValueError("Sensitivity targets must be unique, increasing and include primary_target")
        object.__setattr__(self, "primary_target", target)
        object.__setattr__(self, "sensitivity_targets", values)


@dataclass(frozen=True)
class InventoryCostConfig:
    holding: HoldingCostConfig
    fixed_order_cost: float = 0.0

    def __post_init__(self):
        if not isinstance(self.holding, HoldingCostConfig):
            raise TypeError("holding must be a HoldingCostConfig")
        object.__setattr__(self, "fixed_order_cost",
                           _nonnegative_finite(self.fixed_order_cost, "fixed_order_cost"))


@dataclass(frozen=True)
class InventoryEvaluation:
    daily: pd.DataFrame
    summary: dict


def load_inventory_cost_config(path=DEFAULT_COST_CONFIG):
    with open(path, "rb") as file:
        raw = tomllib.load(file)
    return InventoryCostConfig(
        HoldingCostConfig(**raw["holding"]), raw["ordering"]["fixed_cost_per_order"],
    )


def load_service_config(path=DEFAULT_SERVICE_CONFIG):
    with open(path, "rb") as file:
        return ServiceConfig(**tomllib.load(file)["service"])


def _validated_ledger(daily):
    if daily.empty or daily.columns.has_duplicates or not set(LEDGER_COLUMNS).issubset(daily.columns):
        raise ValueError("Need a nonempty ledger with unique columns and all simulator quantities")
    frame = daily.copy(deep=True)
    if "id" in frame and (frame["id"].isna().any() or frame["id"].nunique() != 1):
        raise ValueError("Evaluate exactly one non-missing series id at a time")
    for col in LEDGER_COLUMNS:
        frame[col] = [_integer(v, col, minimum=1 if col == "day" else 0) for v in frame[col]]
    frame = frame.sort_values("day").reset_index(drop=True)
    first = int(frame["day"].iloc[0])
    if frame["day"].tolist() != list(range(first, first + len(frame))):
        raise ValueError("Ledger days must be unique and consecutive")
    if "date" in frame:
        frame["date"] = pd.to_datetime(frame["date"])
        steps = np.diff(frame["date"].to_numpy(dtype="datetime64[ns]"))
        if frame["date"].isna().any() or not (steps == np.timedelta64(1, "D")).all():
            raise ValueError("Ledger dates must be consecutive calendar days")
    if "is_closed" not in frame:
        frame["is_closed"] = False
    if frame["is_closed"].isna().any() or not frame["is_closed"].isin([0, 1]).all():
        raise ValueError("is_closed must contain only booleans or 0/1")
    frame["is_closed"] = frame["is_closed"].astype(bool)
    if (frame.loc[frame["is_closed"], ["demand", "order_placed"]] != 0).any().any():
        raise ValueError("Closed days must have zero demand and no new orders")
    checks = (
        frame["available_stock"].eq(frame["opening_stock"] + frame["received"]),
        frame["fulfilled"].eq(np.minimum(frame["available_stock"], frame["demand"])),
        frame["lost_sales"].eq(frame["demand"] - frame["fulfilled"]),
        frame["closing_stock"].eq(frame["available_stock"] - frame["fulfilled"]),
        frame["inventory_position"].eq(frame["closing_stock"] + frame["on_order"]),
        frame["on_order"].ge(frame["order_placed"]),
        frame["opening_stock"].iloc[1:].to_numpy() == frame["closing_stock"].iloc[:-1].to_numpy(),
        frame["on_order"].iloc[1:].to_numpy()
        == (frame["on_order"].iloc[:-1].to_numpy() - frame["received"].iloc[1:].to_numpy()
            + frame["order_placed"].iloc[1:].to_numpy()),
    )
    if not all(np.asarray(check).all() for check in checks):
        raise ValueError("Ledger violates inventory or lost-sales conservation")
    return frame


def evaluate_inventory(daily, *, unit_value, cost_config, target_fill_rate):
    """Score one series over the supplied period, without currency rounding.

    Stockout-day rate means days with actual lost sales / open days. It is
    not time out of stock or 1-fill_rate. Holding charges every calendar day
    on closing stock. Order fees count positive placements inside the period.
    Undefined service ratios and target attainment return None, JSON-safe.
    """
    target = _target_rate(target_fill_rate)
    frame = _validated_ledger(daily)
    h_day = daily_unit_holding_cost(unit_value, cost_config.holding)
    if not math.isfinite(h_day):
        raise ValueError("Daily holding cost must be finite")
    frame["is_stockout"] = frame["lost_sales"].gt(0)
    frame["holding_cost"] = frame["closing_stock"] * h_day
    frame["ordering_cost"] = frame["order_placed"].gt(0).astype(int) * cost_config.fixed_order_cost
    frame["total_cost"] = frame["holding_cost"] + frame["ordering_cost"]
    if not np.isfinite(frame[["holding_cost", "ordering_cost", "total_cost"]].to_numpy()).all():
        raise ValueError("Daily costs must be finite")
    demand = int(frame["demand"].sum())
    fulfilled = int(frame["fulfilled"].sum())
    open_days = int((~frame["is_closed"]).sum())
    demand_days = int(frame["demand"].gt(0).sum())
    stockout_days = int(frame["is_stockout"].sum())
    fill_rate = fulfilled / demand if demand else None
    stock_unit_days = int(frame["closing_stock"].sum())
    n_orders = int(frame["order_placed"].gt(0).sum())
    # Price and rates are fixed in a period: identical unit-days/order counts
    # must have identical summary costs regardless of their daily distribution.
    holding_cost = float(stock_unit_days * h_day)
    ordering_cost = float(n_orders * cost_config.fixed_order_cost)
    summary = {
        "cost_scope": "holding_only" if cost_config.fixed_order_cost == 0 else "holding_plus_ordering",
        "currency": "USD", "unit_value": float(unit_value),
        "cost_config": asdict(cost_config),
        "n_calendar_days": len(frame), "n_open_days": open_days, "n_demand_days": demand_days,
        "first_day": int(frame["day"].iloc[0]), "last_day": int(frame["day"].iloc[-1]),
        "total_demand": demand, "total_fulfilled": fulfilled,
        "total_lost_sales": int(frame["lost_sales"].sum()),
        "unit_fill_rate": fill_rate, "target_fill_rate": target,
        "target_met": bool(fill_rate >= target) if fill_rate is not None else None,
        "stockout_days": stockout_days,
        "stockout_day_rate": stockout_days / open_days if open_days else None,
        "stockout_demand_day_rate": stockout_days / demand_days if demand_days else None,
        "closing_stock_unit_days": stock_unit_days,
        "mean_closing_stock": float(frame["closing_stock"].mean()),
        "n_orders": n_orders,
        "total_ordered": int(frame["order_placed"].sum()),
        "ending_stock": int(frame["closing_stock"].iloc[-1]),
        "ending_on_order": int(frame["on_order"].iloc[-1]),
        "daily_unit_holding_cost": h_day, "holding_cost": holding_cost,
        "ordering_cost": ordering_cost, "total_cost": holding_cost + ordering_cost,
    }
    if not math.isfinite(summary["total_cost"]):
        raise ValueError("Total cost must be finite")
    return InventoryEvaluation(frame, summary)


def write_evaluation(evaluation, output_root, source):
    output = Path(output_root) / uuid4().hex
    output.mkdir(parents=True, exist_ok=False)
    evaluation.daily.to_csv(output / "daily_costs.csv", index=False)
    (output / "metrics.json").write_text(
        json.dumps({"source": source, "metrics": evaluation.summary},
                   indent=2, ensure_ascii=False, allow_nan=False), encoding="utf-8",
    )
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--m5-demo", action="store_true", help="score the saved week 5 ledger")
    parser.add_argument("--cost-config", type=Path, default=DEFAULT_COST_CONFIG)
    parser.add_argument("--service-config", type=Path, default=DEFAULT_SERVICE_CONFIG)
    args = parser.parse_args()
    costs = load_inventory_cost_config(args.cost_config)
    service = load_service_config(args.service_config)
    if args.m5_demo:
        ledger = pd.read_csv(WEEK5_RUN / "daily.csv", parse_dates=["date"])
        saved = json.loads((WEEK5_RUN / "run_info.json").read_text(encoding="utf-8"))
        if ledger["day"].tolist() != list(range(saved["first_day"], saved["last_day"] + 1)):
            raise ValueError("Saved M5 ledger does not cover the declared demo period")
        origin = saved["first_day"] - 1
        price = m5_price_at_origin(
            pd.read_parquet(LONG_PATH, columns=["id", "d", "sell_price"]),
            series_id=saved["series_id"], origin_day=origin,
        )
        source = {"kind": "saved_week5_m5_demo", "run_id": WEEK5_RUN.name,
                  "series_id": saved["series_id"], "price_origin_day": origin}
        print("M5 week 5 ledger; retail-price valuation and cost parameters are assumptions.")
    else:
        ledger = simulate_inventory(
            [3, 4, 2, 7, 3], initial_stock=7, lead_time_days=2,
            start_day=5, policy=SSPolicy(6, 12),
        ).daily
        price = 10.0
        source = {"kind": "invented", "assumptions": "all quantities, policy and unit value invented"}
        print("Synthetic example; unit value=10 USD and all other inputs are illustrative assumptions.")
    result = evaluate_inventory(
        ledger, unit_value=price, cost_config=costs, target_fill_rate=service.primary_target,
    )
    s = result.summary
    print(f"Cost scope: {s['cost_scope']}; annual holding rate={costs.holding.annual_holding_rate:.2%}; "
          f"fixed order cost={costs.fixed_order_cost:.6f} USD/positive order")
    print(f"Demand={s['total_demand']}, fulfilled={s['total_fulfilled']}, lost sales={s['total_lost_sales']}")
    print(f"Unit fill rate={s['unit_fill_rate']:.12f}; target={s['target_fill_rate']:.2%}; "
          f"target met={s['target_met']}")
    print(f"Stockout days={s['stockout_days']}/{s['n_open_days']} open days; "
          f"stockout day rate={s['stockout_day_rate']:.12f}")
    print(f"Closing-stock unit-days={s['closing_stock_unit_days']}; orders={s['n_orders']}")
    print(f"Holding cost={s['holding_cost']:.12f} USD; ordering cost={s['ordering_cost']:.12f} USD; "
          f"total cost={s['total_cost']:.12f} USD")
    print(f"Ending stock={s['ending_stock']}; ending on order={s['ending_on_order']}")
    print(f"Output directory: {write_evaluation(result, DEFAULT_OUTPUT, source)}")


if __name__ == "__main__":
    main()
