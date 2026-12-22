"""Direct forecasting features for a cohort already active before a common start.

Pre-window sales only certify that each SKU was launched. All model inputs and
targets come from the common window, including its leading zero-sales days.
The original direct feature builder remains unchanged.
"""
from __future__ import annotations

import numpy as np

from src.data.direct_features import (
    STATIC_FEATURES,
    _expand,
    _positive_integer,
    _through_day,
)
from src.data.features import build_features, prepare_forecast_frame


def active_before_start(long, first_day):
    _positive_integer(first_day, "first_day")
    if first_day == 1:
        raise ValueError("Need pre-window observations to certify an already active cohort")
    history = _through_day(long, first_day - 1)
    observed = history["sales"].to_numpy(dtype=float)
    if not np.isfinite(observed).all() or (observed < 0).any():
        raise ValueError("Activity audit needs finite non-negative past sales")
    first = (history.loc[history["sales"].gt(0)].assign(
        first_sale_day=lambda frame: frame["d"].str.slice(2).astype(int)
    ).groupby("id", sort=True)["first_sale_day"].min())
    if set(first.index) != set(long["id"].unique()):
        raise ValueError("Every SKU must have started selling strictly before the common start")
    return first.rename_axis("id").reset_index()


def _common_snapshots(source, first_day, cfg):
    # build_features supplies the same calendar/category fields as the original.
    # Its prelaunch mask is deliberately not reused for known-active sales.
    base = build_features(source, cfg).merge(
        source[["id", "d", "sell_price"]], on=["id", "d"], validate="one_to_one"
    ).sort_values(["id", "day"]).reset_index(drop=True)
    expected_days = np.arange(first_day, int(base["day"].max()) + 1)
    counts = base.groupby("id", sort=False)["day"].agg(["min", "max", "count"])
    if not (counts["min"].eq(first_day) & counts["max"].eq(expected_days[-1])
            & counts["count"].eq(len(expected_days))).all():
        raise ValueError("Every SKU needs the same complete common calendar window")
    snapshots = base[["id", "day", *STATIC_FEATURES]].rename(columns={"day": "origin_day"})
    snapshots["origin_sales"] = base["sales"]
    snapshots["origin_sell_price"] = base["sell_price"]
    ids, sales = base["id"], base["sales"]
    for lag in cfg.lags:
        snapshots[f"origin_sales_lag_{lag}"] = sales.groupby(ids, sort=False).shift(lag).astype("float32")
    open_sales = sales.where(base["is_closed"].eq(0))
    for window in cfg.rolling_windows:
        snapshots[f"origin_sales_roll_mean_{window}"] = open_sales.groupby(
            ids, sort=False
        ).transform(lambda s, w=window: s.rolling(w, min_periods=1).mean()).astype("float32")
    preceding = sales.notna().groupby(ids, sort=False).transform(
        lambda s: s.shift(1, fill_value=False).rolling(cfg.history_days).sum()
    )
    ready = (preceding.eq(cfg.history_days) & sales.notna()
             & snapshots["origin_day"].ge(first_day + cfg.history_days))
    return snapshots.loc[ready].copy(), base


def common_training_table(long, end_day, first_day, horizon, origin_stride, cfg):
    _positive_integer(horizon, "horizon")
    _positive_integer(origin_stride, "origin_stride")
    past = _through_day(long, end_day)
    active_before_start(past, first_day)
    days = past["d"].str.slice(2).astype(int)
    snapshots, calendar = _common_snapshots(past.loc[days.ge(first_day)], first_day, cfg)
    origins = list(range(end_day - horizon, first_day + cfg.history_days - 1, -origin_stride))
    if not origins:
        raise ValueError("Common history is too short for complete training blocks")
    table = _expand(snapshots.loc[snapshots["origin_day"].isin(origins)], calendar,
                    horizon, cfg, with_labels=True)
    expected_rows = len(origins) * horizon
    counts = table.groupby("id", sort=False).size()
    if (set(counts.index) != set(past["id"].unique()) or not counts.eq(expected_rows).all()
            or not table.groupby(["id", "origin_day"], observed=True).size().eq(horizon).all()):
        raise ValueError("All SKUs must contribute the same complete origin/horizon blocks")
    return table


def common_forecast_table(long, origin_day, first_day, horizon, cfg):
    past = _through_day(long, origin_day)
    active_before_start(past, first_day)
    days = long["d"].str.slice(2).astype(int)
    # Erase held-out sales/prices before validating or building any features.
    redacted = prepare_forecast_frame(long.loc[days.ge(first_day)], origin_day, horizon)
    snapshots, calendar = _common_snapshots(redacted, first_day, cfg)
    snapshots = snapshots.loc[snapshots["origin_day"].eq(origin_day)]
    if set(snapshots["id"]) != set(past["id"].unique()):
        raise ValueError("Every forecast SKU needs complete in-window history")
    return _expand(snapshots, calendar, horizon, cfg, with_labels=False)
