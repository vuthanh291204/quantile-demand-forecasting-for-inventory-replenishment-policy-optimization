"""Verified local inputs for point forecasts, E5 bands and daily (s,S) decisions."""
from __future__ import annotations

import math
import tomllib
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from hashlib import sha256
from numbers import Real
from pathlib import Path

import numpy as np
import pandas as pd

from app.planner import LABELS, PRIMARY, DailyPlanner
from src.data.split import DEFAULT_CONFIG as SPLIT_CONFIG
from src.data.split import LONG_PATH, REPO_ROOT, SplitConfig, load_config
from src.simulation.holding_cost import m5_price_at_origin
from src.simulation.inventory import _integer
from src.simulation.metrics import (
    DEFAULT_COST_CONFIG,
    DEFAULT_SERVICE_CONFIG,
    InventoryCostConfig,
    load_inventory_cost_config,
    load_service_config,
)
from src.simulation.planning import normalize_pending, simulate_plan

DEFAULT_CONFIG = REPO_ROOT / "configs/demo.toml"
METADATA = REPO_ROOT / "configs/subset_ids.csv"
STATUS = {"target_met": "Đạt 95%", "below_target": "Dưới 95%", "no_demand": "Không có nhu cầu"}
QUANTILES = ["q05", "q50", "q90", "q95"]


def read_settings(path=DEFAULT_CONFIG):
    with Path(path).open("rb") as stream:
        return tomllib.load(stream)


def source_fingerprint(config_path=DEFAULT_CONFIG):
    settings = read_settings(config_path)
    paths = [Path(config_path), LONG_PATH, METADATA, SPLIT_CONFIG, DEFAULT_COST_CONFIG,
             DEFAULT_SERVICE_CONFIG, *[REPO_ROOT / f for f in settings["files"].values()]]
    return tuple((str(p.resolve()), p.stat().st_size, p.stat().st_mtime_ns) for p in paths)


@dataclass(frozen=True)
class DemoSources:
    forecast: pd.DataFrame
    inputs: pd.DataFrame
    history: pd.DataFrame
    metadata: pd.DataFrame
    comparison: pd.DataFrame
    defaults: dict
    cost: InventoryCostConfig
    target: float
    split: SplitConfig
    day_one: date
    multipliers: dict
    provenance: dict

    @property
    def origins(self):
        return self.defaults["origins"]

    def calendar_date(self, day):
        return self.day_one + timedelta(days=int(day) - 1)

    def daily(self, series_id, origin):
        return self.forecast.loc[(series_id, origin)].reset_index()


def load_sources(config_path=DEFAULT_CONFIG):
    settings = read_settings(config_path)
    files = {name: REPO_ROOT / f for name, f in settings["files"].items()}
    for name, path in {**files, "history": LONG_PATH}.items():
        if sha256(path.read_bytes()).hexdigest() != settings["sha256"][name]:
            raise ValueError(f"Dữ liệu không khớp bản đã xác nhận ({path.name}).")
    defaults = settings["demo"]
    split = load_config()
    origins = defaults["origins"]
    if origins != [1689, 1717, 1745] or split.valid_end != 1773 or split.train_end != 1605:
        raise ValueError("Mốc dự báo không khớp giai đoạn đã hiệu chỉnh.")
    comparison = pd.read_csv(files["validation"])
    comparison = comparison.loc[comparison.early_floor.eq(defaults["calibration_floor"])]
    comparison = comparison.set_index("method").loc[list(LABELS)].reset_index()
    multipliers = comparison.set_index("method").k.to_dict()
    if multipliers != {"P3a": .11, "P1": .17, "H": .46}:
        raise ValueError("Hệ số k khác cấu hình đã khóa.")
    metadata = pd.read_csv(METADATA, usecols=["id", "item_id", "store_id"])
    ids = sorted(metadata.id)
    if len(ids) != 297 or metadata.id.duplicated().any() or defaults["series_id"] not in ids:
        raise ValueError("Danh sách sản phẩm không khớp.")
    history = pd.read_parquet(LONG_PATH, columns=["id", "d", "date", "sales", "sell_price"],
                              filters=[("d", "in", [f"d_{d}" for d in range(split.train_end, split.valid_end + 1)])])
    history["day"] = history.d.str.slice(2).astype(int)
    history = history.sort_values(["id", "day"]).reset_index(drop=True)
    day_one = history.date.iloc[0].date() - timedelta(days=split.train_end - 1)
    inputs = pd.read_parquet(files["inputs"])
    inputs = inputs.loc[inputs.origin_day.ge(origins[0])].set_index(["id", "origin_day"]).sort_index()
    expected = pd.MultiIndex.from_product([ids, range(origins[0], split.valid_end + 1)])
    if not inputs.index.equals(expected) or (inputs.model_cutoff > inputs.index.get_level_values(1)).any():
        raise ValueError("Thiếu dữ liệu quyết định hằng ngày.")
    e5 = pd.read_parquet(files["e5"], filters=[("origin_day", "in", origins)])
    e5[QUANTILES] = np.maximum(0., np.sort(e5[QUANTILES].to_numpy(), axis=1))
    point = pd.read_parquet(files["point"], columns=["id", "day", "block_rate"])
    daily = e5[["id", "origin_day", "day", "date", "horizon", *QUANTILES]].merge(
        point, on=["id", "day"], validate="one_to_one")
    daily = daily.set_index(["id", "origin_day", "horizon"]).sort_index()
    if (not daily.index.equals(pd.MultiIndex.from_product([ids, origins, range(1, 29)]))
            or not np.isfinite(daily[["block_rate", *QUANTILES]].to_numpy()).all()):
        raise ValueError("Thiếu dự báo ngày.")
    # The decision components must reproduce the chart at every selectable date.
    pivot = daily.block_rate.to_numpy().reshape(-1, 28)
    spread = (daily.q95 - daily.q50).to_numpy().reshape(-1, 28)
    shown = inputs.loc[pd.MultiIndex.from_product([ids, origins])]
    checks = np.column_stack([pivot[:, :3].sum(axis=1), pivot[:, 3:10].sum(axis=1),
                              np.linalg.norm(spread[:, :3], axis=1)])
    if not np.allclose(shown[["point_lead", "point_cover", "e5_spread"]], checks, atol=1e-10, rtol=0):
        raise ValueError("Dữ liệu biểu đồ không khớp ngưỡng đặt hàng.")
    return DemoSources(daily, inputs, history, metadata, comparison, defaults,
                       load_inventory_cost_config(), load_service_config().primary_target,
                       split, day_one, multipliers, {("quantiles" if k == "e5" else k): f.parent.name for k, f in files.items()})


def _editor_units(value):
    # A dynamic editor may return integral floats due to blank cells. Never round.
    if (isinstance(value, bool) or not isinstance(value, Real)
            or not math.isfinite(value) or value < 0 or value != math.floor(value)):
        raise ValueError("Lượng hàng đang về phải là số nguyên không âm.")
    return int(value)


def pending_from_editor(frame, *, origin_day, day_one):
    """Translate real dates to M5 days; reject partial, fractional or past rows."""
    required = {"arrival_date", "quantity"}
    if not required.issubset(frame):
        raise ValueError("Cần cả ngày nhận và số lượng hàng đang về.")
    pairs = []
    for arrival, quantity in frame[["arrival_date", "quantity"]].itertuples(index=False, name=None):
        missing_date, missing_units = pd.isna(arrival), pd.isna(quantity)
        if missing_date and missing_units:
            continue
        if missing_date or missing_units:
            raise ValueError("Mỗi dòng hàng đang về phải có đủ ngày nhận và số lượng.")
        if not isinstance(arrival, date) or isinstance(arrival, datetime) and arrival.time() != datetime.min.time():
            raise ValueError("Ngày nhận phải là ngày lịch, không có giờ.")
        arrival = arrival.date() if isinstance(arrival, datetime) else arrival
        day = (arrival - date.fromisoformat(day_one)).days + 1
        pairs.append((day, _editor_units(quantity)))
    try:
        return normalize_pending(pairs, origin_day)
    except ValueError as error:
        raise ValueError("Ngày nhận hàng đang về phải sau ngày quyết định.") from error


def evaluate_request(sources, *, series_id, origin_day, on_hand, pending_orders, simulation_days):
    """P3a is set before any future sales are used to score the three alternatives."""
    if series_id not in sources.metadata.id.values:
        raise ValueError("Mã sản phẩm không hợp lệ.")
    on_hand = _integer(on_hand, "Tồn cuối ngày")
    rows = sources.history.loc[sources.history.id.eq(series_id)]
    planner = DailyPlanner(sources, series_id, origin_day, rows)
    pending = normalize_pending(pending_orders, origin_day)
    decisions = [planner.recommend(p, on_hand=on_hand, pending_orders=pending) for p in LABELS]
    value = m5_price_at_origin(rows, series_id=series_id, origin_day=planner.split.train_end)
    replay = simulate_plan(planner, rows, on_hand=on_hand, pending_orders=pending,
                           simulation_days=simulation_days, unit_value=value, cost_config=sources.cost,
                           target_fill_rate=sources.target, policies=tuple(LABELS))
    return {"initial": decisions, "replay": replay, "unit_value": value,
            "request": {"series_id": series_id, "origin_day": origin_day, "on_hand": on_hand,
                        "pending_orders": pending, "order_cover_days": planner.config.order_cover_days,
                        "lead_time_days": planner.config.lead_time_days, "simulation_days": simulation_days}}


def summary_table(result):
    return pd.DataFrame([{
        "Cách đặt hàng": LABELS[row["policy"]],
        "Đặt ngay (đv)": row["initial_decision_order"],
        "Nhu cầu (đv)": row["total_demand"], "Đáp ứng (đv)": row["total_fulfilled"],
        "Thiếu (đv)": row["total_lost_sales"],
        "Đáp ứng (%)": None if row["unit_fill_rate"] is None else row["unit_fill_rate"] * 100,
        "Trạng thái": STATUS[row["status"]],
        "Chi phí (USD)": row["decision_and_future_total_cost"],
    } for row in result["replay"].summaries])


def plan_payload(result, sources):
    replay = result["replay"]

    def named_rows(rows):
        return [dict(row, policy=LABELS[row["policy"]]) for row in rows]

    return {"request": result["request"], "initial_decisions": named_rows(result["initial"]),
            "summaries": named_rows(replay.summaries),
            "pending_after_replay": {LABELS[k]: v for k, v in replay.pending_orders.items()},
            "sources": sources.provenance, "scope": "validation_demo", "test_evaluated": False,
            "primary_policy": LABELS[PRIMARY], "comparison_policies": [LABELS["P1"], LABELS["H"]],
            "selection_basis": "preset_before_replay",
            "multipliers": {LABELS[k]: v for k, v in sources.multipliers.items()},
            "calibration_floor": sources.defaults["calibration_floor"], "target": sources.target}
