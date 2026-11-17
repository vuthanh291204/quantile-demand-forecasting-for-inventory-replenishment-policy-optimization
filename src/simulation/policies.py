"""Ordering policy interface and fixed reorder rule for the daily simulator."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from numbers import Integral


@dataclass(frozen=True)
class InventoryState:
    """End-of-day observations before placing the current day's order.

    ``pending_orders`` contains (arrival_day, quantity) pairs in date order.
    ``demand_history`` contains observed demand from the simulation start
    through the current day, inclusive. Both collections are immutable.
    """

    day: int
    lead_time_days: int
    on_hand: int
    pending_orders: tuple[tuple[int, int], ...]
    demand_history: tuple[int, ...]

    @property
    def on_order(self) -> int:
        return sum(quantity for _, quantity in self.pending_orders)

    @property
    def inventory_position(self) -> int:
        return self.on_hand + self.on_order


OrderingPolicy = Callable[[InventoryState], int]


@dataclass(frozen=True)
class FixedReorderPolicy:
    """Daily-review reorder point with one fixed-size order per open day.

    Order ``order_quantity`` if the end-of-day inventory position before
    ordering is <= ``reorder_point``; otherwise order zero. Both parameters
    stay fixed over the run. This is a daily-review (r, Q) variant, not a
    continuous-review model that may order several batches at one instant.

    ``closed_days`` contains absolute simulator day numbers on which no new
    order may be placed. Demand on those days must be handled by the caller;
    the simulator still receives due orders and advances calendar time.
    """

    reorder_point: int
    order_quantity: int
    closed_days: frozenset[int] = frozenset()

    def __post_init__(self) -> None:
        for name, minimum in (("reorder_point", 0), ("order_quantity", 1)):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, Integral) or value < minimum:
                raise ValueError(f"{name} must be an integer >= {minimum}")
            object.__setattr__(self, name, int(value))
        try:
            days = tuple(self.closed_days)
        except TypeError as exc:
            raise ValueError("closed_days must contain positive integer day numbers") from exc
        if any(isinstance(d, bool) or not isinstance(d, Integral) or d < 1 for d in days):
            raise ValueError("closed_days must contain positive integer day numbers")
        object.__setattr__(self, "closed_days", frozenset(int(d) for d in days))

    def __call__(self, state: InventoryState) -> int:
        if state.day in self.closed_days:
            return 0
        if state.inventory_position <= self.reorder_point:
            return self.order_quantity
        return 0
