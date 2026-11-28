"""Offline demo boundary: verified inputs, explicit requests, validation replay.

No training, MLflow access, policy search or writes to archived results.
"""

from __future__ import annotations

import math
import tomllib
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from numbers import Real
from pathlib import Path

import pandas as pd

from src.data.split import LONG_PATH, REPO_ROOT
from src.forecast.demo_artifacts import FILES, ForecastBundle, load_bundle, sha256
from src.simulation.comparison_report import verify_saved_run
from src.simulation.holding_cost import m5_price_at_origin
from src.simulation.inventory import _integer
from src.simulation.metrics import (
    DEFAULT_COST_CONFIG,
    DEFAULT_SERVICE_CONFIG,
    InventoryCostConfig,
    load_inventory_cost_config,
    load_service_config,
)
from src.simulation.planning import (
    InventoryPlanner,
    PlanningConfig,
    normalize_pending,
    simulate_plan,
)

DEFAULT_CONFIG = REPO_ROOT / "configs" / "demo.toml"
METADATA = REPO_ROOT / "configs" / "subset_ids.csv"
LABELS = {"fixed": "Ngưỡng cố định", "historical": "Thống kê lịch sử", "quantile": "Theo phân vị tổng"}
STATUS = {"target_met": "Đạt trong mô phỏng", "below_target": "Chưa đạt mục tiêu", "no_demand": "Không có nhu cầu"}


def read_settings(path=DEFAULT_CONFIG):
    with Path(path).open("rb") as stream:
        return tomllib.load(stream)


def source_fingerprint(config_path=DEFAULT_CONFIG):
    """Invalidate Streamlit's cache on source changes, including missing files."""
    settings = read_settings(config_path)
    planning_path = REPO_ROOT / settings["sources"]["planning_config"]
    planning = read_settings(planning_path)
    bundle_dir = REPO_ROOT / planning["source"]["bundle"]
    paths = [Path(config_path), planning_path, LONG_PATH, METADATA,
             DEFAULT_COST_CONFIG, DEFAULT_SERVICE_CONFIG,
             bundle_dir / "manifest.json", *[bundle_dir / name for name in FILES]]
    return tuple((str(p.resolve()), p.stat().st_size, p.stat().st_mtime_ns) for p in paths)


@dataclass(frozen=True)
class DemoSources:
    bundle: ForecastBundle
    history: pd.DataFrame
    metadata: pd.DataFrame
    policy: PlanningConfig
    defaults: dict
    cost: InventoryCostConfig
    target: float

    def calendar_date(self, day):
        return date.fromisoformat(self.bundle.manifest["day_one"]) + timedelta(days=int(day) - 1)


def load_sources(config_path=DEFAULT_CONFIG):
    settings = read_settings(config_path)
    planning = read_settings(REPO_ROOT / settings["sources"]["planning_config"])
    bundle = load_bundle(REPO_ROOT / planning["source"]["bundle"])
    if sha256(LONG_PATH) != bundle.manifest["input_sha256"]:
        raise ValueError("Dữ liệu M5 không khớp checksum của gói dự báo đã xác nhận.")
    # EDA demand groups use full-period outcomes: only identity columns are read.
    metadata = pd.read_csv(METADATA, usecols=["id", "item_id", "store_id"])
    if metadata.id.duplicated().any() or set(metadata.id) != set(bundle.manifest["ids"]):
        raise ValueError("Danh sách sản phẩm không khớp gói dự báo.")
    history = pd.read_parquet(LONG_PATH, columns=["id", "d", "date", "sales", "sell_price"])
    days = history.d.str.slice(2).astype(int)
    # No test labels enter the app's planning or replay layer.
    history = history.loc[days.le(bundle.manifest["split"]["valid_end"])].copy()
    # Parquet stores microseconds; planner appends nanosecond calendar dates.
    # Use one unit at the app boundary without changing any date or sales value.
    history["date"] = history["date"].astype("datetime64[ns]")
    return DemoSources(bundle, history, metadata, PlanningConfig(**planning["policy"]),
                       {**planning["request"], "pending_orders": planning.get("pending_orders", [])},
                       load_inventory_cost_config(), load_service_config().primary_target)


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


def evaluate_request(sources, *, series_id, origin_day, on_hand, pending_orders,
                     order_cover_days, quantile, simulation_days):
    """Recommend using the past first; replay separately using validation only."""
    on_hand = _integer(on_hand, "Tồn cuối ngày")
    config = replace(sources.policy, order_cover_days=order_cover_days, quantile=quantile)
    rows = sources.history.loc[sources.history.id.eq(series_id)].copy()
    planner = InventoryPlanner(sources.bundle, rows, series_id=series_id, origin_day=origin_day, config=config)
    pending = normalize_pending(pending_orders, origin_day)
    decisions = [planner.recommend(policy, on_hand=on_hand, pending_orders=pending) for policy in LABELS]
    value = m5_price_at_origin(rows, series_id=series_id, origin_day=planner.split.train_end)
    replay = simulate_plan(planner, rows, on_hand=on_hand, pending_orders=pending,
                           simulation_days=simulation_days, unit_value=value, cost_config=sources.cost,
                           target_fill_rate=sources.target)
    return {"initial": decisions, "replay": replay, "unit_value": value, "review": review_replay(replay),
            "request": {"series_id": series_id, "origin_day": origin_day, "on_hand": on_hand,
                        "pending_orders": pending, "order_cover_days": order_cover_days,
                        "quantile": quantile, "simulation_days": simulation_days}}


def review_replay(replay):
    """Describe observed service without turning hindsight into a selector.

    Automatic selection has not passed the project's validation gates. Even
    equal service or a successful replay cannot authorize one of these plans.
    This refusal concerns automatic selection, not calculation of the three
    illustrative order quantities.
    """
    summaries = replay.summaries
    if all(row["total_demand"] == 0 for row in summaries):
        comparison = "no_demand"
    elif len({(row["total_demand"], row["total_fulfilled"]) for row in summaries}) == 1:
        comparison = "same_fulfilled_units"
    else:
        comparison = "different_fulfilled_units"
    return {"selection_status": "manual_review_required", "selected_policy": None,
            "reason": "automatic_selection_not_validated", "basis": "validation_replay_only",
            "service_comparison": comparison,
            "policy_status": {row["policy"]: row["status"] for row in summaries}}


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
    """Export the submitted plan and its limitations together."""
    replay = result["replay"]
    return {"request": result["request"], "initial_decisions": result["initial"],
            "summaries": replay.summaries, "pending_after_replay": replay.pending_orders,
            "bundle_id": sources.bundle.manifest["bundle_id"], "scope": "validation_demo",
            "decision_support": result["review"], "test_evaluated": False}


def load_comparison(config_path=DEFAULT_CONFIG):
    directory = REPO_ROOT / read_settings(config_path)["sources"]["comparison"]
    verify_saved_run(directory)
    costs = pd.read_csv(directory / "comparison_costs.csv")
    coverage = pd.read_csv(directory / "coverage.csv")
    return directory, costs, coverage
