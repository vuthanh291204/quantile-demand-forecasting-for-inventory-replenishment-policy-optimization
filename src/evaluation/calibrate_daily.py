"""Walk-forward volume calibration and a paired daily forecast export for validation."""
from __future__ import annotations

import json
from uuid import uuid4

import numpy as np
import pandas as pd

from src.data.split import (
    LONG_PATH,
    REPO_ROOT,
    closed_days,
    day_columns,
    load_day_dates,
    make_windows,
)
from src.evaluation.common_point import POINT_METRICS, score_points
from src.evaluation.compare_quantile_baseline import sha256, write_json
from src.evaluation.quantile_scaling_report import volume_groups
from src.evaluation.refine_daily import REFERENCE
from src.evaluation.run_quantile_scaling import FIRST_DAY, check_hashes, load_reference

RATES = REFERENCE.parent / "f2a4b6cabb564abda5ebfee262e953cb"
METHODS = ["block_rate", "calibrated", "ets_ZZZ_season7", "ewm_10", "moving_avg_28d"]


def walk_forward(frame, wide, split):
    """Use one pooled ratio from completed forecast windows only, starting at 1."""
    windows = make_windows(*split.ranges["valid"], split.horizon)
    if len(frame) != len(wide) * split.horizon * len(windows):
        raise ValueError("Incomplete forecast panel")
    past_actual = past_forecast = 0.
    records, forecasts = [], []
    for n, (start, end) in enumerate(windows, 1):
        current = frame.loc[frame.window.eq(n)].copy()
        expected = pd.MultiIndex.from_product([wide.index, range(start, end + 1)])
        keys = pd.MultiIndex.from_frame(current[["id", "day"]])
        if keys.has_duplicates or not keys.sort_values().equals(expected.sort_values()):
            raise ValueError("Unexpected validation grid")
        if not np.isfinite(current.block_rate).all() or current.block_rate.min() < 0:
            raise ValueError("Invalid uncalibrated forecast")
        factor = past_actual / past_forecast if past_forecast > 0 else 1.
        records.append({"window": n, "origin": start - 1, "prior_sales": past_actual,
                        "prior_prediction": past_forecast, "factor": factor})
        current["calibrated"] = current.block_rate * factor
        forecasts.append(current)
        # Advance only after recording the entire 28-day forecast.
        actual = wide[day_columns(start, end)].to_numpy(dtype=float)
        if not np.isfinite(actual).all() or actual.min() < 0:
            raise ValueError("Invalid validation sales")
        past_actual += actual.sum()
        past_forecast += current.block_rate.sum()
    return pd.concat(forecasts, ignore_index=True), pd.DataFrame(records)


def run():
    split, _, _, hashes = load_reference()
    for source, files in [(REFERENCE, ["points.parquet"]), (RATES, ["rates.parquet", "mixed.parquet"])]:
        info = json.loads((source / "run_info.json").read_text(encoding="utf-8"))
        if (info["status"] != "FINISHED" or info["test_evaluated"] or info["run_id"] != source.name
                or (source == RATES and info["reference"] != REFERENCE.name)):
            raise ValueError("Wrong validation run")
        hashes.update({source / name: info["artifact_sha256"][name] for name in files})
    check_hashes(hashes)
    dates = load_day_dates()
    data = pd.read_parquet(LONG_PATH, columns=["id", "d", "sales"],
                           filters=[("date", ">=", dates.loc[FIRST_DAY]),
                                    ("date", "<=", dates.loc[split.valid_end])])
    wide = data.pivot(index="id", columns="d", values="sales").sort_index()
    keys = ["id", "window", "day"]
    rates = pd.read_parquet(RATES / "rates.parquet")
    base = pd.read_parquet(REFERENCE / "points.parquet")
    mixed = pd.read_parquet(RATES / "mixed.parquet")
    frame = rates.merge(base[keys + ["ets_ZZZ_season7", "moving_avg_28d"]],
                        on=keys, validate="one_to_one")
    pred, factors = walk_forward(frame, wide, split)
    scores = score_points(pred[keys + METHODS], wide, dates, split, FIRST_DAY)
    groups = volume_groups(wide, closed_days(dates, split), FIRST_DAY, split.train_end)
    scores = scores.merge(groups, on="id", validate="many_to_one")
    export = mixed[keys + ["origin_day", "date", "horizon", "q05", "q50", "q90", "q95"]].merge(
        pred[keys + METHODS], on=keys, validate="one_to_one")
    if len(export) != len(pred) or not export.horizon.eq(export.day - export.origin_day).all():
        raise ValueError("Mismatched daily forecasts")
    actual = data.assign(day=data.d.str.slice(2).astype(int))
    joined = export.merge(actual, on=["id", "day"], validate="one_to_one")
    summary = scores.groupby("method")[POINT_METRICS].mean()
    for h in (3, 10, split.horizon):
        panel = joined.loc[joined.horizon.le(h)]
        summary[f"bias_pct_first_{h}d"] = 100 * (panel[METHODS].sum() / panel.sales.sum() - 1)
    output = REFERENCE.parent / uuid4().hex
    output.mkdir(exist_ok=False)
    summary.to_csv(output / "forecast_summary.csv")
    factors.to_csv(output / "factors.csv", index=False)
    for key in ("window", "volume_group"):
        scores.groupby(["method", key], observed=True)[POINT_METRICS].mean().to_csv(
            output / f"forecast_by_{key}.csv")
    export.to_parquet(output / "daily_valid.parquet", index=False)
    check_hashes(hashes)
    write_json(output / "run_info.json", {
        "status": "FINISHED", "reference": REFERENCE.name, "rates": RATES.name,
        "test_evaluated": False, "rows": len(export), "run_id": output.name,
        "input_sha256": {p.relative_to(REPO_ROOT).as_posix(): h for p, h in hashes.items()},
        "artifact_sha256": {p.name: sha256(p) for p in output.iterdir()},
    })
    print(summary.to_string())
    print("PASS", output)


if __name__ == "__main__":
    run()
