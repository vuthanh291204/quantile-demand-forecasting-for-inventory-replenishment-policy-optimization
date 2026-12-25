"""Causal end-of-day replenishment decisions and fair-state validation replay.

Parameters are supplied explicitly. No policy is selected by future cost.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

import numpy as np
import pandas as pd

from src.data.split import SplitConfig
from src.simulation.historical_policy import HistoricalSSConfig, fit_historical_ss
from src.simulation.inventory import _integer, simulate_inventory
from src.simulation.metrics import evaluate_inventory
from src.simulation.policies import FixedReorderPolicy, InventoryState
from src.simulation.quantile_policy import QuantilePolicyConfig, make_quantile_ss_policy

POLICIES = ("fixed", "historical", "quantile")


@dataclass(frozen=True)
class PlanningConfig:
    lead_time_days: int = 3
    history_days: int = 56
    safety_multiplier: float = 1.0
    order_cover_days: int = 7
    quantile: float = 0.95
    threshold_scale: float = 1.0

    def __post_init__(self):
        self.historical_config()
        self.quantile_config()

    def historical_config(self):
        return HistoricalSSConfig(self.history_days, self.safety_multiplier, self.order_cover_days)

    def quantile_config(self):
        return QuantilePolicyConfig(self.lead_time_days, self.order_cover_days, self.quantile, self.threshold_scale)


def normalize_pending(pending_orders, day):
    """Aggregate (arrival day, units) pairs; already-received orders are errors."""
    day = _integer(day, "decision day", minimum=1)
    values = pending_orders.items() if isinstance(pending_orders, dict) else pending_orders
    pending = {}
    for arrival, quantity in values:
        arrival = _integer(arrival, "pending arrival_day", minimum=day + 1)
        quantity = _integer(quantity, "pending quantity")
        if quantity:
            pending[arrival] = pending.get(arrival, 0) + quantity
    return dict(sorted(pending.items()))


class InventoryPlanner:
    """One SKU/scenario with immutable past and saved, causally issued forecasts.

    Only observations through the request origin are kept from ``history``.
    Subsequent historical updates receive the simulator's observed prefix,
    never the complete future demand sequence.
    """

    def __init__(self, bundle, history, *, series_id, origin_day, config=None):
        config = PlanningConfig() if config is None else config
        selection = bundle.select(series_id, origin_day, lead_time_days=config.lead_time_days,
                                  order_cover_days=config.order_cover_days, quantile=config.quantile)
        self.split = SplitConfig(**bundle.manifest["split"])
        self.series_id, self.origin_day, self.config = series_id, int(origin_day), config
        self.day_one = date.fromisoformat(bundle.manifest["day_one"])
        required = {"id", "d", "date", "sales"}
        if not required.issubset(history):
            raise ValueError(f"Missing history columns: {sorted(required - set(history))}")
        rows = history.loc[history["id"].eq(series_id), list(required)].copy()
        if not rows["d"].str.fullmatch(r"d_[1-9][0-9]*").all():
            raise ValueError("History needs M5 day labels")
        numbers = rows["d"].str.slice(2).astype(int)
        rows = rows.loc[numbers.between(self.split.first_day, self.origin_day)]
        rows = rows.assign(day=rows["d"].str.slice(2).astype(int)).sort_values("day")
        if rows["day"].tolist() != list(range(self.split.first_day, self.origin_day + 1)):
            raise ValueError("Need exactly one history row per day through the decision origin")
        values = rows["sales"]
        if (values.map(lambda v: isinstance(v, (bool, np.bool_))).any()
                or not np.isfinite(values.to_numpy(float)).all()
                or values.lt(0).any() or not values.eq(np.floor(values)).all()):
            raise ValueError("History sales must be finite nonnegative whole units")
        rows["sales"] = values.astype(int)
        self._validate_dates(rows)
        self.past = rows.drop(columns="day").reset_index(drop=True)
        closed = frozenset(day for day in range(self.origin_day, self.split.valid_end + 1) if self.is_closed(day))
        # Same train-only r,Q throughout this run; historical thresholds update daily.
        fitted, self.fixed_info = fit_historical_ss(
            self.past, self.split, series_id=series_id, origin_day=self.split.train_end,
            lead_time_days=config.lead_time_days, config=config.historical_config(),
        )
        self.fixed = FixedReorderPolicy(fitted.reorder_point, self.fixed_info["order_up_to_gap"], closed)
        forecasts = bundle.cumulative.loc[
            bundle.cumulative["id"].eq(series_id)
            & bundle.cumulative["origin_day"].between(self.origin_day, self.split.valid_end)
            & bundle.cumulative["period_days"].isin(config.quantile_config().period_days)
        ]
        expected = pd.MultiIndex.from_product(
            [range(self.origin_day, self.split.valid_end + 1), config.quantile_config().period_days],
            names=["origin_day", "period_days"],
        )
        actual = pd.MultiIndex.from_frame(forecasts[["origin_day", "period_days"]])
        if actual.has_duplicates or not actual.sort_values().equals(expected.sort_values()):
            raise ValueError("Missing cumulative forecasts at a daily decision origin")
        self.quantile_policy, levels = make_quantile_ss_policy(
            forecasts, series_id=series_id, config=config.quantile_config(), closed_order_days=closed,
        )
        flags = forecasts.groupby("origin_day")["quantile_rearranged"].any()
        self.quantile_levels = levels.assign(quantile_rearranged=levels["origin_day"].map(flags)).set_index("origin_day")
        self.daily_forecast = selection["daily"]

    def calendar_date(self, day):
        return self.day_one + timedelta(days=int(day) - 1)

    def is_closed(self, day):
        value = self.calendar_date(day)
        return (value.month, value.day) == (self.split.closed_month, self.split.closed_day)

    def _validate_dates(self, rows):
        actual = pd.to_datetime(rows["date"], errors="raise")
        expected = pd.to_datetime([self.calendar_date(day) for day in rows["day"]])
        if actual.isna().any() or not np.array_equal(actual.to_numpy(dtype="datetime64[ns]"), expected.to_numpy()):
            raise ValueError("Observed dates disagree with the bundle calendar")

    def recommend(self, policy, *, on_hand, pending_orders=(), day=None, observed_demand=()):
        """Explain one order from end-of-day state; no future sales argument."""
        if policy not in POLICIES:
            raise ValueError(f"Unsupported policy: {policy}")
        day = self.origin_day if day is None else _integer(day, "decision day", minimum=self.origin_day)
        if day > self.split.valid_end:
            raise ValueError("Decision day exceeds validation; test replay is not enabled")
        on_hand = _integer(on_hand, "on_hand")
        pending = normalize_pending(pending_orders, day)
        observed = tuple(_integer(v, "observed demand") for v in observed_demand)
        if len(observed) != day - self.origin_day:
            raise ValueError("Observed demand must end exactly at this decision day")
        days = range(self.origin_day + 1, day + 1)
        if any(value and self.is_closed(d) for d, value in zip(days, observed, strict=True)):
            raise ValueError("Observed simulation demand must be zero on closed days")
        state = InventoryState(day, self.config.lead_time_days, on_hand, tuple(pending.items()), observed)
        info = {"reorder_point": None, "order_up_to": None, "fixed_order_quantity": None,
                "fit_end_day": None, "history_start": None, "history_end": None,
                "short_sum_quantile": None, "long_sum_quantile": None,
                "horizon_crossing": None, "minimum_gap_applied": None, "quantile_rearranged": None,
                "forecast_model": None, "quantile": None, "threshold_scale": None}
        if policy == "fixed":
            rule = self.fixed
            info.update(reorder_point=rule.reorder_point, fixed_order_quantity=rule.order_quantity,
                        history_start=self.fixed_info["history_start"], history_end=self.split.train_end)
        elif policy == "historical":
            extra = pd.DataFrame({"id": self.series_id, "d": [f"d_{d}" for d in days],
                                  "date": pd.to_datetime([self.calendar_date(d) for d in days]), "sales": observed})
            history = pd.concat([self.past, extra], ignore_index=True) if observed else self.past
            rule, fitted = fit_historical_ss(
                history, self.split, series_id=self.series_id, origin_day=day,
                lead_time_days=self.config.lead_time_days, config=self.config.historical_config(),
            )
            info.update(reorder_point=rule.reorder_point, order_up_to=rule.order_up_to,
                        history_start=fitted["history_start"], history_end=day)
        else:
            rule = self.quantile_policy
            saved = self.quantile_levels.loc[day].to_dict()
            info.update({key: saved[key] for key in info if key in saved})
            info.update(forecast_model="lightgbm_quantile", quantile=self.config.quantile,
                        threshold_scale=self.config.threshold_scale)
        quantity = 0 if self.is_closed(day) else _integer(rule(state), "recommended quantity")
        trigger = state.inventory_position <= info["reorder_point"]
        if self.is_closed(day):
            reason = "Ngày giả định đóng cửa: không đặt mới; hàng đang về vẫn được nhận."
        elif trigger:
            action = (f"đặt lô cố định {quantity}" if policy == "fixed"
                      else f"đặt bù tới S={info['order_up_to']}")
            reason = f"Vị thế {state.inventory_position} <= ngưỡng {info['reorder_point']}: {action}."
        else:
            reason = f"Vị thế {state.inventory_position} > ngưỡng {info['reorder_point']}: chưa đặt thêm."
        return {"id": self.series_id, "policy": policy, "origin_day": day,
                "decision_date": self.calendar_date(day).isoformat(), "on_hand": on_hand,
                "on_order_before": state.on_order, "inventory_position_before": state.inventory_position,
                "order_quantity": quantity, "arrival_day": day + self.config.lead_time_days if quantity else None,
                "arrival_date": self.calendar_date(day + self.config.lead_time_days).isoformat() if quantity else None,
                "is_closed": self.is_closed(day), "reason": reason, **info}


@dataclass
class PlanningReplay:
    daily: pd.DataFrame
    decisions: pd.DataFrame
    summaries: list[dict]
    pending_orders: dict[str, dict[int, int]]


def simulate_plan(planner, observations, *, on_hand, pending_orders=(), simulation_days,
                  unit_value, cost_config, target_fill_rate, policies=POLICIES):
    """Place the origin order once; replay t+1..end with common starting state.

    Daily metrics cover t+1..end. The order fee for t is shown separately and
    included in decision_and_future_total_cost, never silently omitted.
    """
    on_hand = _integer(on_hand, "on_hand")
    pending = normalize_pending(pending_orders, planner.origin_day)
    length = _integer(simulation_days, "simulation_days", minimum=1)
    end = planner.origin_day + length
    if end > planner.split.valid_end:
        raise ValueError("Replay must end within validation; test evaluation is not enabled")
    future = observations.loc[observations["id"].eq(planner.series_id), ["d", "date", "sales"]].copy()
    future["day"] = future["d"].str.slice(2).astype(int)
    future = future.loc[future["day"].between(planner.origin_day + 1, end)].sort_values("day")
    if future["day"].tolist() != list(range(planner.origin_day + 1, end + 1)):
        raise ValueError("Need exactly one observed row per replay day")
    planner._validate_dates(future)
    sales = [_integer(v, "observed sales") for v in future["sales"]]
    closed = [planner.is_closed(day) for day in future["day"]]
    demand = [0 if shut else value for value, shut in zip(sales, closed, strict=True)]
    ledgers, decisions, summaries, pipelines = [], [], [], {}
    for policy in policies:
        initial = planner.recommend(policy, on_hand=on_hand, pending_orders=pending)
        decisions.append(initial)
        pipeline = dict(pending)
        if initial["order_quantity"]:
            arrival = initial["arrival_day"]
            pipeline[arrival] = pipeline.get(arrival, 0) + initial["order_quantity"]

        def order(state, family=policy):
            decision = planner.recommend(family, day=state.day, on_hand=state.on_hand,
                                         pending_orders=state.pending_orders, observed_demand=state.demand_history)
            decisions.append(decision)
            return decision["order_quantity"]

        result = simulate_inventory(demand, initial_stock=on_hand, lead_time_days=planner.config.lead_time_days,
                                    initial_orders=pipeline, start_day=planner.origin_day + 1, policy=order)
        daily = result.daily.assign(id=planner.series_id, date=pd.to_datetime(future["date"].to_numpy()),
                                    observed_sales=sales, is_closed=closed, policy=policy)
        evaluated = evaluate_inventory(daily, unit_value=unit_value, cost_config=cost_config,
                                        target_fill_rate=target_fill_rate)
        initial_fee = cost_config.fixed_order_cost if initial["order_quantity"] else 0.0
        summary = {**evaluated.summary, "policy": policy,
                   "status": "no_demand" if evaluated.summary["unit_fill_rate"] is None else
                             ("target_met" if evaluated.summary["target_met"] else "below_target"),
                   "initial_decision_order": initial["order_quantity"], "initial_decision_ordering_cost": initial_fee,
                   "decision_and_future_total_cost": evaluated.summary["total_cost"] + initial_fee,
                   "order_count_including_decision": evaluated.summary["n_orders"] + int(initial["order_quantity"] > 0),
                   "ordered_units_including_decision": evaluated.summary["total_ordered"] + initial["order_quantity"]}
        ledgers.append(evaluated.daily)
        summaries.append(summary)
        pipelines[policy] = result.pending_orders
    return PlanningReplay(pd.concat(ledgers, ignore_index=True), pd.DataFrame(decisions), summaries, pipelines)
