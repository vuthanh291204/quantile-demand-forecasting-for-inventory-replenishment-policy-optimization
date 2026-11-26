"""Ordering interface, fixed reorder point and (s, S) daily inventory rules."""

from __future__ import annotations

from collections.abc import Callable, Iterable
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


def _closed_order_days(values: Iterable[int]) -> frozenset[int]:
    try:
        days = tuple(values)
    except TypeError as exc:
        raise ValueError("closed_days must contain positive integer day numbers") from exc
    if any(isinstance(d, bool) or not isinstance(d, Integral) or d < 1 for d in days):
        raise ValueError("closed_days must contain positive integer day numbers")
    return frozenset(int(d) for d in days)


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
        object.__setattr__(self, "closed_days", _closed_order_days(self.closed_days))

    def __call__(self, state: InventoryState) -> int:
        if state.day in self.closed_days:
            return 0
        if state.inventory_position <= self.reorder_point:
            return self.order_quantity
        return 0


@dataclass(frozen=True)
class SSPolicy:
    """At each open day's end, order up to S only when position is <= s.

    Parameters stay fixed between fits. The caller supplies absolute closed
    day numbers and handles zero demand on assumed closed days, as with
    FixedReorderPolicy. The rule itself does not estimate the thresholds.
    """

    reorder_point: int
    order_up_to: int
    closed_days: frozenset[int] = frozenset()

    def __post_init__(self) -> None:
        for name in ("reorder_point", "order_up_to"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, Integral) or value < 0:
                raise ValueError(f"{name} must be a nonnegative integer")
            object.__setattr__(self, name, int(value))
        if self.order_up_to <= self.reorder_point:
            raise ValueError("order_up_to must be greater than reorder_point")
        object.__setattr__(self, "closed_days", _closed_order_days(self.closed_days))

    def __call__(self, state: InventoryState) -> int:
        if state.day in self.closed_days:
            return 0
        position = state.inventory_position
        if position <= self.reorder_point:
            return self.order_up_to - position
        return 0
