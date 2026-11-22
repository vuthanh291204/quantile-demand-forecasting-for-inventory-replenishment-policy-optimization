"""Small invented forecasts exercise export boundaries, not forecast quality."""

import hashlib
import json
import shutil
from dataclasses import asdict
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
from pandas.testing import assert_frame_equal

from src.data.split import SplitConfig
from src.forecast.demo_artifacts import (
    DAILY_LEVELS,
    DAILY_MODELS,
    PERIODS,
    load_bundle,
    sha256,
    validate_cumulative,
    validate_daily,
)
from src.forecast.export_demo import STAGES, export_bundle


def write_json(path, info):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(info), encoding="utf-8")


@pytest.fixture
def source(tmp_path):
    split = SplitConfig(1, 20, 28, 36, 4)
    ids = ["a", "b"]
    base = pd.Timestamp("2015-01-01")
    daily = pd.DataFrame([
        {"id": name, "origin_day": origin, "day": day,
         "date": datetime(2015, 1, 1) + timedelta(days=day - 1), "horizon": day - origin,
         "window": 1 + (origin - split.train_end) // split.horizon}
        for name in ids for origin in (20, 24) for day in range(origin + 1, origin + 5)
    ])
    for name, value in zip(DAILY_LEVELS, (-1.0, 2.0, 1.0, 4.0)):
        daily[f"{name}_raw"] = value
        daily[name] = max(value, 0)
    cumulative = pd.DataFrame([
        {"id": name, "origin_day": day, "period_days": period,
         "end_day": day + period, "end_date": datetime(2015, 1, 1) + timedelta(days=day + period - 1),
         "fit_end_day": 20 + ((day - 21) // 4) * 4, "target": "cumulative_demand",
         "q50_sum_raw": 2.0, "q90_sum_raw": -1.0, "q95_sum_raw": 5.0,
         "q50_sum": 0.0, "q90_sum": 2.0, "q95_sum": 5.0, "quantile_rearranged": True}
        for name in ids for day in range(21, 29) for period in PERIODS
    ])
    source_ids = {key: key + "_run" for key in STAGES}
    root = tmp_path / "sources"
    for key in STAGES:
        (root / key / "results").mkdir(parents=True)
    lgb_path = root / "lightgbm_daily" / "results" / "forecasts_valid.csv"
    daily.to_csv(lgb_path, index=False)
    daily_config = {"split": asdict(split)}
    write_json(root / "lightgbm_daily" / "effective_config.json", daily_config)
    gru = daily.copy()
    gru["q95"] += 1
    gru["q95_raw"] += 1
    joined = pd.concat([daily.assign(model=DAILY_MODELS[0]), gru.assign(model=DAILY_MODELS[1])])
    joined_path = root / "gru_daily" / "results" / "forecasts_valid.csv"
    joined.to_csv(joined_path, index=False)
    window = pd.DataFrame({"origin_day": [20, 24], "last_training_target": [20, 24]})
    for key, filename in (("lightgbm_daily", "window_info_valid.csv"), ("gru_daily", "window_info.csv")):
        window.to_csv(root / key / "results" / filename, index=False)
    write_json(root / "gru_daily" / "results" / "run_info.json", {
        "status": "FINISHED", "run_id": source_ids["gru_daily"], "test_evaluated": False,
        "effective_config": {"split": asdict(split)},
        "artifact_sha256": {"forecasts_valid.csv": sha256(joined_path)},
        "provenance": {"lightgbm_validation_run_id": source_ids["lightgbm_daily"],
                       "lightgbm_effective_config": daily_config,
                       "lightgbm_artifact_sha256": {"results/forecasts_valid.csv": sha256(lgb_path)}},
    })
    sum_path = root / "lightgbm_cumulative" / "forecasts.parquet"
    cumulative.to_parquet(sum_path, index=False)
    protocol = {"split": asdict(split), "ids": ids, "input_sha256": "invented-input-hash",
                "period_days": list(PERIODS), "refit_days": 4,
                "forecast_config": {"quantiles": [0.5, 0.9, 0.95]}}
    write_json(root / "lightgbm_cumulative" / "forecast_manifest.json", {
        "protocol": protocol, "forecast_run_id": source_ids["lightgbm_cumulative"],
        "test_evaluated": False, "rows": len(cumulative), "forecasts_sha256": sha256(sum_path),
        "cache_key": hashlib.sha256(json.dumps(protocol, sort_keys=True).encode()).hexdigest(),
    })

    class Client:
        def __init__(self):
            self.runs = {source_ids[key]: SimpleNamespace(
                info=SimpleNamespace(status="FINISHED", lifecycle_stage="active"),
                data=SimpleNamespace(tags={"stage": stage, "test_evaluated": "false"}),
            ) for key, stage in STAGES.items()}

        def get_run(self, run_id):
            return self.runs[run_id]

        def download_artifacts(self, run_id, artifact, destination):
            key = next(key for key in STAGES if source_ids[key] == run_id)
            original = root / key / artifact
            target = Path(destination) / artifact
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(original, target)
            return str(target)

    return SimpleNamespace(client=Client(), source_ids=source_ids, root=root, daily=daily,
                           cumulative=cumulative, ids=ids, split=split, base=base,
                           output=tmp_path / "exports")


def export(source):
    return export_bundle(source.client, source.source_ids, source.ids, source.split,
                         "invented-input-hash", source.base, source.output)


def test_export_roundtrip_is_offline_preserves_values_and_does_not_overwrite(source):
    before = {str(path): sha256(path) for path in source.root.rglob("*") if path.is_file()}
    output = export(source)
    other = export(source)
    assert output != other
    bundle = load_bundle(output)  # No MLflow client or training code is involved.
    for name in bundle.manifest["files"]:
        assert sha256(output / name) == sha256(other / name)
    assert before == {str(path): sha256(path) for path in source.root.rglob("*") if path.is_file()}
    assert bundle.manifest["supported_origins"] == [24]
    assert_frame_equal(bundle.daily[DAILY_MODELS[0]], source.daily, check_dtype=False)
    assert_frame_equal(bundle.cumulative, source.cumulative, check_dtype=False)
    chosen = bundle.select("a", 24, model="gru_quantile")
    assert chosen["daily_model"] == "gru_quantile"
    assert chosen["cumulative_model"] == "lightgbm_quantile"
    assert chosen["daily"].origin_day.eq(24).all()
    assert chosen["cumulative"].period_days.tolist() == [3, 10]
    # Crossing is retained for the daily series; it is not silently repaired.
    assert chosen["daily"].q50.gt(chosen["daily"].q90).all()
    chosen["daily"].loc[:, "q50"] = 999
    assert bundle.select("a", 24)["daily"].q50.eq(2).all()
    assert bundle.manifest["demand_labels_included"] is False


@pytest.mark.parametrize("kwargs,match", [
    ({"series_id": "unknown"}, "Unknown series"),
    ({"origin_day": 20}, "Unsupported decision origin"),
    ({"origin_day": 25}, "Unsupported decision origin"),
    ({"origin_day": 28}, "Unsupported decision origin"),
    ({"origin_day": 24.0}, "Unsupported decision origin"),
    ({"origin_day": True}, "Unsupported decision origin"),
    ({"model": "unknown"}, "Unsupported daily model"),
    ({"lead_time_days": 7}, "Unsupported lead_time_days"),
    ({"lead_time_days": 3.0}, "Unsupported lead_time_days"),
    ({"order_cover_days": True}, "Unsupported order_cover_days"),
    ({"order_cover_days": 2}, "Unsupported order_cover_days"),
    ({"quantile": 0.98}, "Unsupported cumulative quantile"),
])
def test_selection_never_substitutes_unsupported_inputs(source, kwargs, match):
    bundle = load_bundle(export(source))
    with pytest.raises(ValueError, match=match):
        bundle.select(**({"series_id": "a", "origin_day": 24} | kwargs))


@pytest.mark.parametrize("kind", ["missing", "duplicate", "future_fit", "fractional_origin", "bad_date", "nan", "wrong_repair", "wrong_flag"])
def test_cumulative_rejects_corrupt_coverage_provenance_and_values(source, kind):
    frame = source.cumulative.copy()
    if kind == "missing":
        frame = frame.iloc[1:]
    elif kind == "duplicate":
        frame = pd.concat([frame, frame.iloc[:1]])
    elif kind == "future_fit":
        frame.loc[0, "fit_end_day"] = 25
    elif kind == "fractional_origin":
        frame["origin_day"] = frame["origin_day"].astype(float)
        frame.loc[0, "origin_day"] += 0.5
    elif kind == "bad_date":
        frame.loc[0, "end_date"] = pd.Timestamp("2099-01-01")
    elif kind == "nan":
        frame.loc[0, "q50_sum_raw"] = np.nan
    elif kind == "wrong_repair":
        frame.loc[0, "q90_sum"] = 3.0
    else:
        frame.loc[0, "quantile_rearranged"] = False
    with pytest.raises(ValueError):
        validate_cumulative(frame, source.ids, source.split, source.base, 4)


@pytest.mark.parametrize("kind", ["missing", "duplicate", "wrong_origin", "wrong_horizon", "bad_date", "sorted_daily", "infinite"])
def test_daily_rejects_missing_keys_stale_origin_and_silent_value_changes(source, kind):
    frame = source.daily.copy()
    if kind == "missing":
        frame = frame.iloc[1:]
    elif kind == "duplicate":
        frame = pd.concat([frame, frame.iloc[:1]])
    elif kind == "wrong_origin":
        frame.loc[0, "origin_day"] += 1
    elif kind == "wrong_horizon":
        frame.loc[0, "horizon"] += 1
    elif kind == "bad_date":
        frame.loc[0, "date"] = pd.Timestamp("2099-01-01")
    elif kind == "sorted_daily":
        frame.loc[0, ["q50", "q90"]] = [1.0, 2.0]
    else:
        frame.loc[0, "q95_raw"] = np.inf
    with pytest.raises(ValueError):
        validate_daily(frame, source.ids, source.split, source.base)


@pytest.mark.parametrize("kind", ["status", "stage", "test", "deleted", "checksum", "input", "fit_cutoff"])
def test_invalid_source_fails_before_creating_bundle(source, kind):
    run = source.client.runs[source.source_ids["lightgbm_daily"]]
    if kind == "status":
        run.info.status = "FAILED"
    elif kind == "stage":
        run.data.tags["stage"] = "quantile_test"
    elif kind == "test":
        run.data.tags["test_evaluated"] = "true"
    elif kind == "deleted":
        run.info.lifecycle_stage = "deleted"
    elif kind in ("checksum", "input"):
        path = source.root / "lightgbm_cumulative" / "forecast_manifest.json"
        info = json.loads(path.read_text())
        if kind == "checksum":
            info["forecasts_sha256"] = "incorrect"
        else:
            info["protocol"]["input_sha256"] = "another-input"
        write_json(path, info)
    else:
        path = source.root / "lightgbm_daily" / "results" / "window_info_valid.csv"
        frame = pd.read_csv(path)
        frame.loc[0, "last_training_target"] = 28
        frame.to_csv(path, index=False)
    with pytest.raises(ValueError):
        export(source)
    assert not source.output.exists()


@pytest.mark.parametrize("kind", ["missing", "checksum", "rows", "scenarios", "fit_cutoff", "origin_list"])
def test_loader_refuses_damaged_or_inconsistent_bundle(source, kind):
    output = export(source)
    info_path = output / "manifest.json"
    info = json.loads(info_path.read_text())
    file = output / "cumulative.parquet"
    if kind == "missing":
        file.unlink()
    elif kind == "checksum":
        file.write_bytes(file.read_bytes() + b"changed")
    elif kind == "rows":
        info["files"]["cumulative.parquet"]["rows"] -= 1
    elif kind == "scenarios":
        info["scenarios"]["lead_time_days"] = [7]
    elif kind == "fit_cutoff":
        info["daily_fit_windows"][DAILY_MODELS[0]][0]["last_training_target"] = 21
    else:
        info["supported_origins"] = [20, 24]
    write_json(info_path, info)
    with pytest.raises((ValueError, FileNotFoundError)):
        load_bundle(output)
