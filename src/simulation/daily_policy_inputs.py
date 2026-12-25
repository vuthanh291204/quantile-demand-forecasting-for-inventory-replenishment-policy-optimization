"""Replay saved daily validation models at each end-of-day inventory decision."""
import json
from dataclasses import asdict, replace

import lightgbm as lgb
import numpy as np
import pandas as pd

from src.data.common_window_features import _common_snapshots
from src.data.daily_features import EXTRA, enrich
from src.data.direct_features import _expand
from src.data.split import (
    LONG_PATH,
    REPO_ROOT,
    closed_days,
    load_day_dates,
    make_windows,
)
from src.evaluation.calibrate_daily import RATES, walk_forward
from src.evaluation.compare_quantile_baseline import sha256
from src.evaluation.run_quantile_scaling import FIRST_DAY, check_hashes, load_reference
from src.forecast.daily_rate import design
from src.forecast.quantile_model import model_inputs
from src.simulation.calibration import prepare_calibration_data
from src.simulation.reproduction import load_validation_with_calendar

E5 = REPO_ROOT / "reports/quantiles/weighted_validation/60927012ef3c48868659e0a59d0e3e0d"
CALENDAR = REPO_ROOT / "data/raw/calendar.csv"
LEAD, COVER, HISTORY = 3, 7, 56
SPAN = LEAD + COVER
QUANTILES = ["q05", "q50", "q90", "q95"]


def sources():
    split, _, cfg, hashes = load_reference()
    hashes[CALENDAR] = sha256(CALENDAR)
    for source, storage, names, artifact in [
        (RATES, "daily_models", ["block_rate"], "rates.parquet"),
        (E5, "weighted_models", ["E5_" + q for q in QUANTILES], "E5.parquet"),
    ]:
        info = json.loads((source / "run_info.json").read_text(encoding="utf-8"))
        if (info["split"] != asdict(split) or info["run_id"] != source.name
                or info["status"] != "FINISHED" or info["test_evaluated"]
                or (source == E5 and info["reference"] != RATES.name)):
            raise ValueError("Incompatible validation artifacts")
        for file in ("models.csv", artifact):
            hashes[source / file] = info["artifact_sha256"][file]
        check_hashes(hashes)
        models = pd.read_csv(source / "models.csv").set_index("file")
        for n in range(1, 7):
            directory = REPO_ROOT / "mlruns" / storage / source.name / f"window_{n:02d}"
            for name in names:
                path = directory / f"{name}.txt"
                hashes[path] = models.loc[f"{directory.name}/{path.name}", "sha256"]
    check_hashes(hashes)
    return replace(split, first_day=FIRST_DAY), cfg, hashes


def forecast_grid(panel, split, cfg, start, end):
    """Every rolling statistic is backward-looking. Targets contribute only calendar data."""
    snapshots, calendar, wide, closed = panel
    selected = snapshots.loc[snapshots.origin_day.between(start, end)]
    grid = _expand(selected, calendar, SPAN, cfg, with_labels=False)
    return enrich(grid, wide, closed, split.first_day, SPAN, add_level=True)


def predict_block(frame, cfg, n):
    subdir = f"window_{n:02d}"
    point = REPO_ROOT / "mlruns/daily_models" / RATES.name / subdir
    quantile = REPO_ROOT / "mlruns/weighted_models" / E5.name / subdir
    levels = json.loads((point / "categories.json").read_text(encoding="utf-8"))
    if levels != json.loads((quantile / "categories.json").read_text(encoding="utf-8")):
        raise ValueError("Inconsistent category levels")

    def predict(path, x):
        model = lgb.Booster(model_file=str(path))
        return model.predict(x, validate_features=True, num_threads=4)

    x, _ = design(frame, cfg, levels)
    rate = predict(point / "block_rate.txt", x)
    output = frame[["id", "origin_day", "horizon"]].copy()
    output["point"] = np.maximum(0, rate * frame.ewm_10.clip(lower=.1))
    x, _ = model_inputs(frame, cfg, levels)
    for q in QUANTILES:
        if q == "q90":
            x[EXTRA] = frame[EXTRA]
        output[q] = predict(quantile / f"E5_{q}.txt", x)
    if not np.isfinite(output[["point", *QUANTILES]].to_numpy()).all():
        raise ValueError("Non-finite predictions")
    output.loc[frame.is_closed.eq(1), ["point", *QUANTILES]] = 0.
    return output


def verify_replay(outputs, rates, e5, origin):
    """Require the first ten leads at each refit to reproduce archived daily forecasts."""
    keys = ["id", "horizon"]
    current = outputs.loc[outputs.origin_day.eq(origin)].set_index(keys).sort_index()
    obs = rates.loc[rates.day.between(origin + 1, origin + SPAN)].copy()
    obs["horizon"] = obs.day - origin
    point = obs.set_index(keys).sort_index()
    ref = e5.loc[e5.origin_day.eq(origin) & e5.horizon.le(SPAN)].set_index(keys).sort_index()
    if not current.index.equals(ref.index) or not current.index.equals(point.index):
        raise ValueError("Daily replay keys differ")
    np.testing.assert_allclose(current.point, point.block_rate, rtol=0, atol=1e-10)
    np.testing.assert_allclose(current[QUANTILES], ref[[q + "_raw" for q in QUANTILES]],
                               rtol=0, atol=1e-10)


def components(output, factor):
    """E5 upper spreads are risk scores, never interpreted as quantiles of a sum."""
    frame = output.sort_values(["id", "origin_day", "horizon"])
    if not np.array_equal(frame.horizon, np.tile(np.arange(1, SPAN + 1), len(frame) // SPAN)):
        raise ValueError("Need complete, unique forecast horizons")
    keys = ["id", "origin_day"]
    result = frame.drop_duplicates(keys)[keys].reset_index(drop=True)
    if len(result) * SPAN != len(frame):
        raise ValueError("Unexpected origin count")
    means = frame.point.to_numpy().reshape(-1, SPAN)
    q = np.maximum(0, np.sort(frame[QUANTILES].to_numpy(), axis=1)).reshape(-1, SPAN, 4)
    result["point_lead"] = means[:, :LEAD].sum(axis=1)
    result["point_cover"] = means[:, LEAD:].sum(axis=1)
    result["factor"] = factor
    result["e5_spread"] = np.linalg.norm(q[:, :LEAD, 3] - q[:, :LEAD, 1], axis=1)
    return result


def replay(split, cfg):
    long = load_validation_with_calendar(LONG_PATH, CALENDAR, split, SPAN)
    data = prepare_calibration_data(long, split)
    wide = long.pivot(index="id", columns="d", values="sales").sort_index()
    rates = pd.read_parquet(RATES / "rates.parquet")
    e5 = pd.read_parquet(E5 / "E5.parquet")
    _, factors = walk_forward(rates, wide, split)
    snapshots, calendar = _common_snapshots(long, split.first_day, cfg)
    panel = snapshots, calendar, wide, closed_days(load_day_dates(), split)
    windows = make_windows(*split.ranges["valid"], split.horizon)
    chunks = []
    for n, (start, end) in enumerate(windows, 1):
        # The next model can be used as soon as its cutoff day has been observed.
        origin = start - 1
        last = end if n == len(windows) else end - 1
        frame = forecast_grid(panel, split, cfg, origin, last)
        forecasts = predict_block(frame, cfg, n)
        verify_replay(forecasts, rates, e5, origin)
        values = components(forecasts, factors.iloc[n - 1].factor)
        chunks.append(values.assign(model_cutoff=origin))
        print(f"Verified {n}/{len(windows)}, d_{origin}..d_{last}", flush=True)
    inputs = pd.concat(chunks, ignore_index=True).query("origin_day > @split.train_end")
    return inputs.sort_values(["id", "origin_day"]).reset_index(drop=True), data, factors
