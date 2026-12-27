"""Retrospective M5 test for the three frozen daily replenishment policies.

Run via python -m src.evaluation.run_daily_holdout. No parameter search.
Each run writes to its own directory, including a snapshot before fitting.
"""
from dataclasses import asdict
from pathlib import Path
from uuid import uuid4

import lightgbm as lgb
import numpy as np
import pandas as pd

from src.data.common_window_features import (
    _common_snapshots,
    common_forecast_table,
    common_training_table,
)
from src.data.daily_features import EXTRA, enrich
from src.data.direct_features import FORECAST_KEYS
from src.data.features import SOURCE_COLUMNS
from src.data.split import (
    LONG_PATH,
    REPO_ROOT,
    closed_days,
    load_day_dates,
    make_windows,
)
from src.evaluation.compare_quantile_baseline import sha256, write_json
from src.evaluation.run_quantile_scaling import FIRST_DAY, check_hashes, load_reference
from src.forecast.daily_rate import PARAMS, design
from src.forecast.quantile_model import model_inputs, quantile_name
from src.forecast.weighted_quantiles import HALF_LIVES, training_weights
from src.simulation.daily_policy_inputs import (
    CALENDAR,
    COVER,
    HISTORY,
    LEAD,
    QUANTILES,
    SPAN,
    components,
    forecast_grid,
)
from src.simulation.metrics import load_inventory_cost_config
from src.simulation.reproduction import extend_known_calendar

SOURCE = REPO_ROOT / "reports/simulation/daily_policies/720b52d9631245bdb4e84d9838e06f90"
FROZEN = {"P3a": .11, "P1": .17, "H": .46}
TARGET = .95


def freeze(output, split, qcfg, cfg, hashes):
    selection = SOURCE / "later_comparison.csv"
    selected = pd.read_csv(selection).query("early_floor == 0.955").set_index("method")
    if selected.loc[list(FROZEN), "k"].to_dict() != FROZEN:
        raise ValueError("Frozen k does not match the validation record")
    if (split.ranges["test"] != (1774, 1941) or split.horizon != 28 or FIRST_DAY != 942
            or qcfg.origin_stride != 28 or HALF_LIVES["E5"] != 365
            or (LEAD, COVER, HISTORY) != (3, 7, 56)):
        raise ValueError("Unexpected test protocol")
    for path in (selection, CALENDAR, REPO_ROOT / "configs/inventory_costs.toml",
                 REPO_ROOT / "configs/split.toml", Path(__file__).resolve()):
        hashes[path] = sha256(path)
    write_json(output / "protocol.json", {
        "split": asdict(split), "history_start": FIRST_DAY, "k": FROZEN,
        "target": TARGET, "valuation_day": split.valid_end, "initial_safety": 2,
        "lead": LEAD, "cover": COVER, "history": HISTORY, "point": PARAMS,
        "costs": asdict(load_inventory_cost_config()), "quantiles": asdict(qcfg),
        "features": asdict(cfg), "half_life": HALF_LIVES["E5"],
        "retrospective": True, "test_previously_seen_in_other_experiments": True,
        "input_sha256": {p.relative_to(REPO_ROOT).as_posix(): h for p, h in hashes.items()},
    })
    (output / "runner.py").write_bytes(Path(__file__).read_bytes())


def fit(train, cutoff, cfg, qcfg, folder):
    """Match daily_rate.block_rate and weighted_quantiles.E5 without tuning variants."""
    if train.day.max() != cutoff or not train.day.gt(train.origin_day).all():
        raise ValueError("Training labels outside observed blocks")
    x, levels = design(train, cfg)
    scale = train.ewm_10.clip(lower=.1)
    errors = (train.sales - scale) ** 2
    rmse = np.sqrt(errors.groupby([train.id, train.origin_day]).transform("mean"))
    point = lgb.LGBMRegressor(**PARAMS)
    point.fit(x, train.sales / scale, sample_weight=scale * np.sqrt(scale) / rmse.clip(lower=.25))
    models = {"point": point}
    x, _ = model_inputs(train, cfg, levels)
    weights = training_weights(train, cutoff, "E5")
    for alpha in qcfg.quantiles:
        if alpha == .9:
            x[EXTRA] = train[EXTRA]
        model = lgb.LGBMRegressor(**qcfg.model_params, alpha=alpha)
        model.fit(x, train.sales.to_numpy(dtype=float), sample_weight=weights)
        models[quantile_name(alpha)] = model
    if [m.n_features_in_ for m in models.values()] != [13, 23, 23, 36, 36]:
        raise ValueError("Feature set changed")
    write_json(folder / "categories.json", levels)
    for name, model in models.items():
        model.booster_.save_model(str(folder / f"{name}.txt"))
    return models, levels


def predict(frame, cfg, models, levels):
    if "sales" in frame or not (frame.day == frame.origin_day + frame.horizon).all():
        raise ValueError("Future inputs must have no labels and correct dates")
    result = frame[FORECAST_KEYS].copy()
    x, _ = design(frame, cfg, levels)
    rate = models["point"].predict(x, validate_features=True)
    result["point"] = np.maximum(0., rate * frame.ewm_10.clip(lower=.1))
    x, _ = model_inputs(frame, cfg, levels)
    for name in QUANTILES:
        if name == "q90":
            x[EXTRA] = frame[EXTRA]
        result[name] = models[name].predict(x, validate_features=True)
    if not np.isfinite(result[["point", *QUANTILES]]).all().all():
        raise ValueError("Invalid predictions")
    return result


def generate(output, split, cfg, qcfg):
    dates = load_day_dates()
    closed = closed_days(dates, split)
    calendar = pd.read_csv(CALENDAR)
    windows = make_windows(*split.ranges["test"], split.horizon)
    for n, (start, end) in enumerate(windows, 1):
        cutoff = start - 1
        folder = output / f"window_{n:02d}"
        folder.mkdir()
        print(f"Window {n}: fitting through d_{cutoff}", flush=True)
        past = pd.read_parquet(LONG_PATH, columns=list(SOURCE_COLUMNS),
                               filters=[("date", "<=", dates.loc[cutoff])])
        wide = past.pivot(index="id", columns="d", values="sales").sort_index()
        train = common_training_table(past, cutoff, FIRST_DAY, split.horizon, qcfg.origin_stride, cfg)
        train = enrich(train, wide, closed, FIRST_DAY, split.horizon, add_level=True)
        models, levels = fit(train, cutoff, cfg, qcfg, folder)
        known = extend_known_calendar(past, calendar, 1, cutoff, end)
        future = common_forecast_table(known, cutoff, FIRST_DAY, split.horizon, cfg)
        future = enrich(future, wide, closed, FIRST_DAY, split.horizon, add_level=True)
        pred = predict(future, cfg, models, levels)
        if len(pred) != 297 * 28:
            raise ValueError("Incomplete forecast window")
        pred.to_parquet(folder / "forecast.parquet", index=False)
        print(f"Window {n}: {len(train)} labels, {len(pred)} forecasts", flush=True)
        del train, known, past
        # Daily review only after the origin forecast has been recorded. The next
        # cutoff uses the next refit. The final day still has a closing decision.
        last = end if n == len(windows) else end - 1
        observed = pd.read_parquet(LONG_PATH, columns=list(SOURCE_COLUMNS),
                                   filters=[("date", ">=", dates.loc[FIRST_DAY]),
                                            ("date", "<=", dates.loc[last])])
        long = extend_known_calendar(observed, calendar, FIRST_DAY, last, last + SPAN)
        wide = observed.pivot(index="id", columns="d", values="sales").sort_index()
        panel = (*_common_snapshots(long, FIRST_DAY, cfg), wide, closed)
        frame = forecast_grid(panel, split, cfg, cutoff, last)
        daily = predict(frame, cfg, models, levels)
        cols = ["point", *QUANTILES]
        keys = ["id", "horizon"]
        pd.testing.assert_frame_equal(
            pred.loc[pred.horizon.le(SPAN)].set_index(keys)[cols].sort_index(),
            daily.loc[daily.origin_day.eq(cutoff)].set_index(keys)[cols].sort_index(),
            check_exact=True,
        )
        daily.loc[frame.is_closed.eq(1), cols] = 0.
        parts = components(daily, 1.).assign(model_cutoff=cutoff)
        parts.loc[parts.origin_day.gt(split.valid_end)].to_parquet(
            folder / "components.parquet", index=False)
        print(f"Window {n}: daily review complete through d_{last}", flush=True)


def run():
    from src.evaluation.daily_holdout_scores import evaluate, prepare_baselines

    split, qcfg, cfg, hashes = load_reference()
    output = REPO_ROOT / "reports/daily_test" / uuid4().hex
    output.mkdir(parents=True, exist_ok=False)
    print("Output:", output, flush=True)
    try:
        freeze(output, split, qcfg, cfg, hashes)
        generate(output, split, cfg, qcfg)
        prepare_baselines(output, split)
        evaluate(output, split, qcfg, FROZEN, TARGET)
        check_hashes(hashes)
        write_json(output / "run_info.json", {
            "status": "FINISHED", "run_id": output.name, "test_evaluated": True,
            "artifact_sha256": {p.relative_to(output).as_posix(): sha256(p)
                                for p in output.rglob("*") if p.is_file()},
        })
        print("PASS", output.name)
    except Exception as exc:
        write_json(output / "failed.json", {"status": "FAILED", "error": str(exc)})
        raise


if __name__ == "__main__":
    run()
