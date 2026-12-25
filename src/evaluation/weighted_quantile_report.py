"""Evaluate with identical, unweighted pinball metrics before and after ordering."""
import numpy as np
import pandas as pd

from src.data.split import closed_days
from src.evaluation.calibrate_daily import RATES
from src.evaluation.quantile_scaling_report import (
    LOSS,
    METRICS,
    score_method,
    volume_groups,
)
from src.evaluation.refine_daily import REFERENCE
from src.evaluation.run_quantile_scaling import E0, FIRST_DAY
from src.forecast.daily_model import ordered
from src.forecast.weighted_quantiles import METHODS


def unweighted_reference(quantiles):
    keys = ["id", "origin_day", "day", "window", "horizon"]
    centers = ["q05", "q05_raw", "q50", "q50_raw"]
    base = pd.read_csv(E0 / "forecasts_valid.csv", float_precision="round_trip")
    enriched = pd.read_parquet(REFERENCE / "quantiles.parquet")
    raw = enriched.drop(columns=centers).merge(base[keys + centers], on=keys, validate="one_to_one")
    frozen = pd.read_parquet(RATES / "mixed.parquet")
    pd.testing.assert_frame_equal(
        ordered(raw, quantiles).set_index(keys).sort_index().sort_index(axis=1),
        frozen.set_index(keys).sort_index().sort_index(axis=1), check_exact=True,
    )
    return raw


def evaluate(output, wide, dates, split, qcfg):
    closed = closed_days(dates, split)
    groups = volume_groups(wide, closed, FIRST_DAY, split.train_end)
    scores, windows, horizons = [], [], []
    for method in ("mixed", *METHODS):
        frame = (unweighted_reference(qcfg.quantiles) if method == "mixed"
                 else pd.read_parquet(output / f"{method}.parquet"))
        for stage, pred in (("before", frame), ("ordered", ordered(frame, qcfg.quantiles))):
            series, rows, steps = score_method(pred, wide, dates, closed, split)
            for parts, data in ((scores, series), (windows, rows), (horizons, steps)):
                parts.append(data.loc[data.variant.eq("clipped")].assign(method=method, stage=stage))
    by_sku = pd.concat(scores, ignore_index=True).merge(groups, on="id", validate="many_to_one")
    by_sku.to_csv(output / "by_sku.csv", index=False)
    pd.concat(horizons, ignore_index=True).to_csv(output / "by_horizon.csv", index=False)
    keys = ["stage", "method"]
    by_group = by_sku.groupby(keys + ["volume_group"], observed=True)[METRICS].mean()
    by_window = pd.concat(windows).groupby(keys + ["window"])[METRICS].mean()
    by_group.to_csv(output / "by_group.csv")
    by_window.to_csv(output / "by_window.csv")
    summary = by_sku.groupby(keys)[METRICS].mean()
    expected = pd.read_csv(RATES / "interval_summary.csv").set_index("method")
    np.testing.assert_allclose(summary.loc[("ordered", "mixed")].values,
                               expected.loc["mixed_ordered", METRICS].values, rtol=0, atol=1e-12)
    summary.to_csv(output / "all_stages.csv")
    result = summary.loc["ordered"].copy()
    result["change_pct"] = (result[LOSS] / result.loc["mixed", LOSS] - 1) * 100
    for label, data in [("window", by_window.reset_index()), ("id", by_sku)]:
        pivot = data.loc[data.stage.eq("ordered")].pivot(index=label, columns="method", values=LOSS)
        result[f"wins_by_{label}"] = pivot.lt(pivot.mixed, axis=0).sum()
    result = result.reset_index()
    result.to_csv(output / "summary.csv", index=False)
    return result
