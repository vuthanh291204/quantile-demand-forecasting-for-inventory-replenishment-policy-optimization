"""Fresh fitting, bounded observations and exact decision reproduction guards."""

import json
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from src.forecast.demo_artifacts import sha256
from src.simulation.reproduction import (
    EVENTS,
    SNAP,
    compare_forecasts,
    extend_known_calendar,
    load_validation_with_calendar,
    verify_freeze_candidate,
)
from src.simulation.run_reproduction import fit_in_empty_cache, run_reproduction


@pytest.fixture
def calendar_case():
    calendar = pd.DataFrame({"d": [f"d_{i}" for i in range(1, 6)],
                             "date": pd.date_range("2015-01-01", periods=5)})
    for name in EVENTS:
        calendar[name] = None
    for name in SNAP:
        calendar[name] = [0, 1, 0, 1, 0]
    calendar.loc[3, "event_name_1"] = "known_event"
    past = pd.concat([calendar.iloc[:3].assign(id=name, item_id=name, dept_id="foods",
        store_id="CA_3", state_id="CA", sales=[1, 2, 3], sell_price=10.) for name in ("a", "b")], ignore_index=True)
    return past, calendar


def test_future_extension_has_known_events_but_never_sales_or_prices(calendar_case):
    past, calendar = calendar_case
    calendar = calendar.assign(sales=999999, sell_price=-999., volume_group="forbidden")
    result = extend_known_calendar(past, calendar, 1, 3, 5)
    future = result.loc[result.d.isin(["d_4", "d_5"])]
    assert len(future) == 4 and future[["sales", "sell_price"]].isna().all().all()
    assert future.loc[future.d.eq("d_4"), "event_name_1"].eq("known_event").all()
    assert "volume_group" not in result
    pd.testing.assert_frame_equal(result.iloc[:len(past)][past.columns], past, check_dtype=False)


@pytest.mark.parametrize("corruption", ["future_observation", "missing_past", "metadata", "missing_calendar", "duplicate_calendar", "date"])
def test_invalid_observation_or_calendar_boundaries_are_rejected(calendar_case, corruption):
    past, calendar = calendar_case
    if corruption == "future_observation":
        past.loc[0, "d"] = "d_4"
    elif corruption == "missing_past":
        past = past.iloc[1:]
    elif corruption == "metadata":
        past.loc[0, "item_id"] = "changed"
    elif corruption == "missing_calendar":
        calendar = calendar.iloc[:-1]
    elif corruption == "duplicate_calendar":
        calendar = pd.concat([calendar, calendar.iloc[-1:]])
    else:
        calendar.loc[4, "date"] = pd.Timestamp("2016-01-01")
    with pytest.raises(ValueError):
        extend_known_calendar(past, calendar, 1, 3, 5)


def test_parquet_loader_filters_out_future_observations_and_eda_columns(calendar_case, tmp_path):
    past, calendar = calendar_case
    future = past.loc[past.d.eq("d_3")].assign(d="d_4", sales=999999, sell_price=-999.)
    path, calpath = tmp_path / "long.parquet", tmp_path / "calendar.csv"
    pd.concat([past, future]).assign(volume_group=999).to_parquet(path)
    calendar.to_csv(calpath, index=False)
    result = load_validation_with_calendar(path, calpath, SimpleNamespace(first_day=1, valid_end=3), 2)
    assert result.sales.dropna().sum() == 12 and "volume_group" not in result
    assert result.loc[result.d.isin(["d_4", "d_5"]), ["sales", "sell_price"]].isna().all().all()


@pytest.fixture
def forecasts():
    frame = pd.DataFrame({"id": ["a", "b"], "origin_day": [4, 4], "period_days": [2, 2],
        "end_day": [6, 6], "end_date": pd.to_datetime(["2015-01-06"] * 2),
        "fit_end_day": [3, 3], "target": "cumulative_demand", "quantile_rearranged": False})
    for q, value in ((50, 1.), (90, 2.), (95, 3.)):
        for suffix in ("", "_raw"):
            frame[f"q{q}_sum{suffix}"] = value
    return frame


def test_comparison_reports_tolerance_separately_from_exact_equality(forecasts):
    fresh = forecasts.iloc[::-1].copy()
    fresh.loc[0, "q50_sum_raw"] += 1e-13
    checks = compare_forecasts(fresh, forecasts, rtol=1e-12, atol=1e-12)
    assert len(checks) == 6 and all(row["within_tolerance"] for row in checks)
    changed = next(row for row in checks if row["column"] == "q50_sum_raw")
    assert not changed["bitwise_equal"] and 0 < changed["max_absolute_difference"] < 1e-12


@pytest.mark.parametrize("corruption", ["raw", "repaired", "nan", "metadata", "missing_key", "duplicate", "missing_quantile"])
def test_forecast_corruption_cannot_be_hidden_by_aggregate_scores(forecasts, corruption):
    fresh = forecasts.copy()
    if corruption in ("raw", "repaired", "nan"):
        column = "q95_sum_raw" if corruption == "raw" else "q95_sum"
        fresh.loc[0, column] = np.nan if corruption == "nan" else 10.
    elif corruption == "metadata":
        fresh.loc[0, "fit_end_day"] = 4
    elif corruption == "missing_key":
        fresh = fresh.iloc[:1]
    elif corruption == "duplicate":
        fresh = pd.concat([fresh, fresh.iloc[:1]])
    else:
        fresh = fresh.drop(columns="q50_sum_raw")
    with pytest.raises((ValueError, AssertionError)):
        compare_forecasts(fresh, forecasts, rtol=1e-12, atol=1e-12)


def test_missing_raw_columns_on_both_sides_still_rejected(forecasts):
    frame = forecasts.drop(columns="q50_sum_raw")
    with pytest.raises(ValueError, match="raw and repaired"):
        compare_forecasts(frame, frame, rtol=1e-12, atol=1e-12)


@pytest.fixture
def freeze_case(tmp_path):
    root, directory = tmp_path / "repo", tmp_path / ("a" * 32)
    root.mkdir()
    directory.mkdir()
    (root / "model.py").write_text("fixed model\n")
    manifest = {"ready_for_test": False, "fresh_training_reproduction_required": True,
                "code_sha256": {"model.py": sha256(root / "model.py")}}
    (directory / "freeze_manifest.json").write_text(json.dumps(manifest))
    info = {"run_id": directory.name, "status": "FINISHED", "test_evaluated": False,
            "test_labels_loaded": False, "stage": "candidate_before_fresh_training_reproduction",
            "artifact_sha256": {"freeze_manifest.json": sha256(directory / "freeze_manifest.json")}}
    (directory / "run_info.json").write_text(json.dumps(info))
    return directory, root, info


def test_freeze_integrity_checks_include_original_model_code(freeze_case):
    directory, root, _ = freeze_case
    verify_freeze_candidate(directory, root)
    (root / "model.py").write_text("different model\n")
    with pytest.raises(ValueError, match="implementation changed"):
        verify_freeze_candidate(directory, root)


@pytest.mark.parametrize("corruption", ["artifact", "stage", "test_read", "unsafe_path"])
def test_unverified_or_changed_sources_cannot_start_reproduction(freeze_case, corruption):
    directory, root, info = freeze_case
    if corruption == "artifact":
        (directory / "freeze_manifest.json").write_text("{}")
    elif corruption == "stage":
        info["stage"] = "ready_for_test"
    elif corruption == "test_read":
        info["test_labels_loaded"] = True
    else:
        info["artifact_sha256"] = {"../escape": "bad"}
    (directory / "run_info.json").write_text(json.dumps(info))
    with pytest.raises(ValueError):
        verify_freeze_candidate(directory, root)


def test_existing_even_empty_cache_is_rejected_before_forecast_call(tmp_path, monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("An existing cache root must be rejected before forecasting")
    monkeypatch.setattr("src.simulation.run_reproduction.get_validation_forecasts", forbidden)
    with pytest.raises(ValueError, match="does not exist"):
        fit_in_empty_cache(None, None, None, None, None, None, None, tmp_path)


@pytest.mark.parametrize("future_training", [False, True])
def test_fresh_call_requires_all_validation_refits_and_bounded_training(tmp_path, monkeypatch, future_training):
    calls = []
    def fake(*args, **kwargs):
        calls.append(kwargs["cache_root"])
        return pd.DataFrame(), {"fit_windows": [
            {"fit_end_day": i, "max_training_target_day": i + int(future_training)} for i in range(3, 9)],
            "test_evaluated": False}
    monkeypatch.setattr("src.simulation.run_reproduction.get_validation_forecasts", fake)
    cache = tmp_path / "fresh"
    args = (None, SimpleNamespace(train_end=3, valid_end=9), None, None, (2,), 1, None, cache)
    if future_training:
        with pytest.raises(ValueError, match="training cutoffs"):
            fit_in_empty_cache(*args)
    else:
        fit_in_empty_cache(*args)
    assert calls == [cache]


def test_reproduction_cannot_silently_drop_exact_checks_or_open_test(tmp_path):
    config = tmp_path / "bad.toml"
    config.write_text('[source]\nfreeze_run="' + 'a'*32 + '"\n[reproduction]\nsplit="test"\n')
    with pytest.raises(ValueError, match="complete fixed"):
        run_reproduction(config, tmp_path / "out")
    assert not (tmp_path / "out").exists()
