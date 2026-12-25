"""End-of-day policies frozen at the 95.5% calibration floor."""
from dataclasses import dataclass
from math import ceil

import numpy as np

from src.simulation.calibration import historical_statistics
from src.simulation.inventory import _integer
from src.simulation.planning import normalize_pending

PRIMARY = "P3a"
LABELS = {PRIMARY: "Dự báo điểm + phân vị", "P1": "Dự báo điểm + dự phòng lịch sử",
          "H": "Thống kê lịch sử"}


@dataclass(frozen=True)
class Parameters:
    lead_time_days: int = 3
    order_cover_days: int = 7
    history_days: int = 56


class DailyPlanner:
    """Use only the recorded origin inputs and sales already observed at that decision."""

    config = Parameters()

    def __init__(self, sources, series_id, origin_day, history):
        self.series_id = series_id
        self.origin_day = _integer(origin_day, "Ngày quyết định")
        self.split = sources.split
        self.calendar_date = sources.calendar_date
        if self.origin_day not in sources.origins:
            raise ValueError("Ngày quyết định ngoài các mốc đã chuẩn bị.")
        self.k = sources.multipliers
        self.features = sources.inputs.loc[series_id]
        past = history.loc[history.day.between(origin_day - self.config.history_days + 1, origin_day)]
        if past.day.tolist() != list(range(origin_day - self.config.history_days + 1, origin_day + 1)):
            raise ValueError("Thiếu lịch sử 56 ngày.")
        self._validate_dates(past)
        self.history = tuple(0 if self.is_closed(day) else _integer(q, "Doanh số")
                             for day, q in zip(past.day, past.sales, strict=True))

    def is_closed(self, day):
        value = self.calendar_date(day)
        return (value.month, value.day) == (self.split.closed_month, self.split.closed_day)

    def _validate_dates(self, rows):
        if rows.date.dt.date.tolist() != [self.calendar_date(d) for d in rows.day]:
            raise ValueError("Ngày quan sát không khớp lịch M5.")

    def recommend(self, policy, *, on_hand, pending_orders=(), day=None, observed_demand=()):
        if policy not in LABELS:
            raise ValueError("Phương án không được hỗ trợ.")
        t = self.origin_day if day is None else _integer(day, "Ngày chốt", self.origin_day)
        if t > self.split.valid_end or len(observed_demand) != t - self.origin_day:
            raise ValueError("Lịch sử phải kết thúc đúng ngày chốt.")
        stock = _integer(on_hand, "Tồn cuối ngày")
        incoming = sum(normalize_pending(pending_orders, t).values())
        position = stock + incoming
        row = self.features.loc[t]
        lead = self.config.lead_time_days
        mean, cover, risk = float(row.point_lead), float(row.point_cover), float(row.e5_spread)
        if policy != PRIMARY:
            values = (self.history + tuple(observed_demand))[-self.config.history_days:]
            stats = historical_statistics(np.array([values]), [len(values) - 1], len(values), lead)
            risk = float(stats["std_lead"][0, 0])
            if policy == "H":
                mean = float(stats["mean_lead"][0, 0])
                cover = float(stats["mean_daily"][0, 0]) * self.config.order_cover_days
        buffer = self.k[policy] * risk
        threshold = ceil(mean + buffer)
        target = threshold + max(1, ceil(cover))
        closed = self.is_closed(t)
        quantity = target - position if not closed and position <= threshold else 0
        arrival = t + lead if quantity else None
        return {
            "id": self.series_id, "policy": policy, "origin_day": t,
            "decision_date": self.calendar_date(t).isoformat(), "on_hand": stock,
            "on_order_before": incoming, "inventory_position_before": position,
            "order_quantity": quantity, "arrival_day": arrival,
            "arrival_date": self.calendar_date(arrival).isoformat() if arrival else None,
            "reorder_point": threshold, "order_up_to": target, "is_closed": closed,
            "lead_demand": mean, "cover_demand": cover, "risk": risk, "safety_stock": buffer,
            "risk_source": "Chênh lệch Q95 − Q50" if policy == PRIMARY else "Độ lệch chuẩn lịch sử",
            "demand_source": "Thống kê lịch sử" if policy == "H" else "Dự báo điểm LightGBM",
            "k": self.k[policy],
        }
