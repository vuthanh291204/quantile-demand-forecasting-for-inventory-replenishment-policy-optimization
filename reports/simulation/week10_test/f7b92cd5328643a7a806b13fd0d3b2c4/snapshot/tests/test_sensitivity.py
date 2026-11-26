"""Independent matching/cost oracles and replay checks for the week 9 batch."""

import hashlib
import json
import shutil
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from src.data.features import SOURCE_COLUMNS, FeatureConfig
from src.data.split import SplitConfig
from src.simulation import run_sensitivity as runner
from src.simulation.calibration import (
    CalibrationConfig,
    build_candidate_levels,
    prepare_calibration_data,
)
from src.simulation.holding_cost import HoldingCostConfig
from src.simulation.metrics import (
    InventoryCostConfig,
    ServiceConfig,
    evaluate_inventory,
)
from src.simulation.run_calibration import candidate_results, replay_selected
from src.simulation.sensitivity import (
    PATH_KEY,
    audit_holding_rescaling,
    evaluate_lead_scenarios,
    replay_unique_choices,
    reprice_candidates,
    scenario_grid,
    summarize_scenarios,
)
from src.simulation.sensitivity_plan import load_sensitivity_config
from src.simulation.service_matching import match_service_candidates


@pytest.fixture
def tiny():
    split = SplitConfig(1, 60, 88, 116, 28)
    cfg = CalibrationConfig(3, 14, 56, 3, 1.0, (28,), (0.0, 1.0), (1, 3), (0.5, 0.95), (1.0,))
    frames = []
    for i, sid in enumerate(("a", "b")):
        sales = np.tile([1, 3, 0, 4], 29)
        if sid == "b":
            sales[60:] = 0
        frame = pd.DataFrame({"id": sid, "d": [f"d_{d}" for d in range(1, 117)],
                              "date": pd.date_range("2015-01-01", periods=116),
                              "sales": sales, "sell_price": float(i + 2)})
        for name in SOURCE_COLUMNS:
            if name not in frame:
                frame[name] = 0 if name.startswith("snap_") else "none"
        frames.append(frame)
    long = pd.concat(frames, ignore_index=True)
    return long, split, cfg


def fake_forecasts(split, cfg):
    return pd.DataFrame([
        {"id": sid, "origin_day": day, "period_days": p, "end_day": day + p,
         "fit_end_day": split.train_end + ((day - split.train_end - 1) // cfg.model_refit_days) * cfg.model_refit_days,
         "target": "cumulative_demand", "q50_sum": float(p), "q95_sum": float(3*p),
         "q50_sum_raw": float(p), "q95_sum_raw": float(3*p)}
        for sid in ("a", "b") for day in range(split.train_end + 1, split.valid_end + 1) for p in cfg.period_days
    ])


def build_paths(tiny, lead=3):
    long, split, cfg = tiny
    cfg = replace(cfg, lead_time_days=lead)
    forecasts = fake_forecasts(split, cfg)
    data = prepare_calibration_data(long, split)
    levels, actions, records, initial = build_candidate_levels(data, split, cfg, forecasts)
    costs = InventoryCostConfig(HoldingCostConfig(0.2, 365), 0.0)
    paths = candidate_results(data, split, cfg, levels, actions, records, initial, costs)
    return cfg, data, levels, actions, initial, costs, paths, forecasts


def small_config(leads=(3,)):
    return replace(load_sensitivity_config(), lead_time_days=leads, annual_holding_rates=(0.1, 0.2, 0.3),
                   target_fill_rates=(0.9, 0.95), fixed_order_costs=(0.0, 0.1, 1.0))


@pytest.mark.parametrize("lead", [3, 7, 14])
def test_every_scenario_matches_original_week8_matcher_and_preserves_failures(tiny, lead):
    _, _, _, _, _, costs, paths, _ = build_paths(tiny, lead)
    config = small_config((lead,))
    scenarios = scenario_grid(config)
    choices, statuses = evaluate_lead_scenarios(paths, scenarios, config.tolerances, costs)
    for row in scenarios.to_dict("records"):
        new_costs = replace(costs, holding=replace(costs.holding, annual_holding_rate=row["annual_holding_rate"]),
                            fixed_order_cost=row["fixed_order_cost"])
        priced = reprice_candidates(paths, new_costs)
        for tolerance in config.tolerances:
            expected, state = match_service_candidates(priced, target=row["target_fill_rate"], tolerance=tolerance)
            sel = choices.loc[choices.scenario_id.eq(row["scenario_id"]) & choices.matching_tolerance.eq(tolerance)]
            status = statuses.loc[statuses.scenario_id.eq(row["scenario_id"]) & statuses.matching_tolerance.eq(tolerance)]
            runner.compare_frames(sel, expected, ["id", "policy"])
            runner.compare_frames(status, state, ["id"])
    assert statuses.loc[statuses.id.eq("b"), "match_status"].eq("no_demand").all()
    assert choices.loc[choices.id.eq("b"), ["candidate_id", "total_cost", "unit_fill_rate"]].isna().all().all()
    audit = audit_holding_rescaling(choices, statuses, scenarios, base_rate=0.2)
    assert audit.passed.all()


@pytest.mark.parametrize("lead", [3, 7, 14])
def test_unique_replay_agrees_with_scalar_quantile_policy_and_original_cost_metrics(tiny, lead):
    cfg, data, levels, actions, initial, costs, paths, forecasts = build_paths(tiny, lead)
    scenarios = scenario_grid(small_config((lead,)))
    choices, _ = evaluate_lead_scenarios(paths, scenarios, (0.0,), costs)
    iterator = replay_unique_choices(choices, paths, data=data, split=tiny[1], config=cfg,
                                      levels=levels, actions=actions, initial=initial, costs=costs)
    ledgers = list(iterator)
    assert len(ledgers) == len(choices.loc[choices.match_status.eq("matched"), PATH_KEY].drop_duplicates())
    # Compare each saved path with the old replay adapter, including its independent
    # make_quantile_ss_policy lookup rather than the new precomputed-level callback.
    selected = paths.merge(choices.loc[choices.match_status.eq("matched"), PATH_KEY].drop_duplicates(), on=PATH_KEY)
    selected["status"], selected["target_met"] = "selected", selected.unit_fill_rate.ge(0.9)
    canonical, _ = replay_selected(selected, data, tiny[1], cfg, levels, actions, initial, costs, 0.9, forecasts)
    for daily, proof in ledgers:
        assert proof["verified"]
        old = canonical.loc[canonical.id.eq(proof["id"]) & canonical.candidate_id.eq(proof["candidate_id"])]
        pd.testing.assert_frame_equal(daily[old.columns.intersection(daily.columns)].reset_index(drop=True),
                                      old[old.columns.intersection(daily.columns)].reset_index(drop=True), check_dtype=False)
        # Validate positive fees from actual order events, not a winner-only cost rescale.
        for fee in (0.1, 1.0):
            priced = reprice_candidates(paths, replace(costs, fixed_order_cost=fee))
            expected = priced.loc[priced.id.eq(proof["id"]) & priced.candidate_id.eq(proof["candidate_id"])].iloc[0]
            measured = evaluate_inventory(daily, unit_value=expected.unit_value,
                                          cost_config=replace(costs, fixed_order_cost=fee), target_fill_rate=0.9)
            assert measured.summary["total_cost"] == expected.total_cost


def test_positive_order_fee_can_change_selection_without_changing_service_window():
    paths = pd.DataFrame([
        {"id": "tradeoff", "policy": policy, "candidate_id": f"{policy}_{i}",
         "total_demand": 100, "total_fulfilled": 95, "total_lost_sales": 5,
         "unit_fill_rate": 0.95, "n_orders": orders, "closing_stock_unit_days": stock,
         "unit_value": 10.0, "total_cost": 0.0, "holding_cost": 0.0, "ordering_cost": 0.0,
         "n_calendar_days": 168, "currency": "USD", "cost_scope": "holding_only"}
        for policy in ("fixed", "historical", "quantile") for i, (stock, orders) in enumerate(((100, 10), (200, 1)))
    ])
    costs = InventoryCostConfig(HoldingCostConfig(0.2, 365), 0.0)
    config = replace(small_config(), annual_holding_rates=(0.2,), target_fill_rates=(0.95,), fixed_order_costs=(0.0, 1.0))
    choices, _ = evaluate_lead_scenarios(reprice_candidates(paths, costs), scenario_grid(config), (0.0,), costs)
    assert choices.loc[choices.fixed_order_cost.eq(0), "candidate_id"].str.endswith("_0").all()
    assert choices.loc[choices.fixed_order_cost.eq(1), "candidate_id"].str.endswith("_1").all()
    assert choices.total_fulfilled.eq(95).all()


def test_future_labels_are_erased_and_cannot_change_validation_preparation(tiny):
    long, split, _ = tiny
    changed = long.copy()
    future = changed.d.str.slice(2).astype(int).gt(split.valid_end)
    changed.loc[future, ["sales", "sell_price"]] = 999999
    pd.testing.assert_frame_equal(runner.redact_test_labels(changed, split), runner.redact_test_labels(long, split))
    frame = runner.redact_test_labels(changed, split)
    assert frame.loc[future, ["sales", "sell_price"]].isna().all().all()
    assert set(frame.columns) == set(SOURCE_COLUMNS)


def test_empty_base_intersection_has_null_cost_and_keeps_status_counts(tiny):
    _, _, _, _, _, costs, paths, _ = build_paths(tiny)
    scenarios = scenario_grid(small_config())
    choices, statuses = evaluate_lead_scenarios(paths, scenarios, (0.0,), costs)
    base = scenarios.scenario_id.iloc[0]
    statuses.loc[statuses.scenario_id.eq(base), "match_status"] = "unmatched_target"
    choices.loc[choices.scenario_id.eq(base), "match_status"] = "unmatched_target"
    tables = summarize_scenarios(choices, statuses, scenarios, (0.0,), base)
    assert tables["base_intersections.csv"].n_series.eq(0).all()
    assert tables["base_intersections.csv"].mean_total_cost.isna().all()
    assert tables["coverage.csv"].groupby("scenario_id").n_series.sum().eq(2).all()


def test_corrupt_cache_is_not_replaced(tiny, tmp_path, monkeypatch):
    protocol = {"fixed": "protocol"}
    key = hashlib.sha256(json.dumps(protocol, sort_keys=True).encode()).hexdigest()
    cache = tmp_path / key
    cache.mkdir()
    (cache / "manifest.json").write_text("{}", encoding="utf-8")
    (cache / "forecasts.parquet").write_bytes(b"corrupted-source")
    monkeypatch.setattr(runner, "DEFAULT_CACHE", tmp_path)
    monkeypatch.setattr(runner, "validation_protocol", lambda *a: protocol)
    def forbidden(*args):
        raise AssertionError("Corrupt archived cache must not trigger training/overwrite")
    monkeypatch.setattr(runner, "get_validation_forecasts", forbidden)
    with pytest.raises(ValueError, match="no automatic overwrite"):
        runner.verified_forecasts(tiny[0], tiny[1], None, None, tiny[2], None)
    assert (cache / "forecasts.parquet").read_bytes() == b"corrupted-source"


@pytest.mark.parametrize("from_json", [False, True])
def test_fresh_and_json_loaded_forecast_protocols_are_equivalent(tiny, tmp_path, monkeypatch, from_json):
    protocol = {"period_days": (3, 4), "forecast": {"quantiles": (0.5, 0.95)}}
    returned_protocol = runner.normalized(protocol) if from_json else protocol
    info = {"protocol": returned_protocol, "test_evaluated": False}
    monkeypatch.setattr(runner, "DEFAULT_CACHE", tmp_path)
    monkeypatch.setattr(runner, "validation_protocol", lambda *a: protocol)
    monkeypatch.setattr(runner, "get_validation_forecasts", lambda *a: (pd.DataFrame(), info))
    _, actual = runner.verified_forecasts(tiny[0], tiny[1], None, None, tiny[2], None)
    assert actual == info


class LocalTracking:
    """File-backed tracking test double, including persisted artifact downloads."""
    def __init__(self, root):
        self.root, self.status = root, "RUNNING"
    def create_run(self, *args, **kwargs):
        return SimpleNamespace(info=SimpleNamespace(run_id="a" * 32))
    def get_run(self, run_id):
        return SimpleNamespace(info=SimpleNamespace(status="FINISHED" if run_id == "f" * 32 else self.status),
                               data=SimpleNamespace(tags={"test_evaluated": "false"}))
    def log_dict(self, run_id, value, name):
        self.root.mkdir(parents=True, exist_ok=True)
        runner.write_json(self.root / name, value)
    def log_param(self, *args):
        pass
    def log_metric(self, *args):
        pass
    def log_artifact(self, run_id, path, artifact_path=None):
        destination = self.root / (artifact_path or "") / Path(path).name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, destination)
    def download_artifacts(self, run_id, name, dst_path):
        destination = Path(dst_path) / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(self.root / name, destination)
        return str(destination)
    def set_terminated(self, run_id, status):
        self.status = status


@pytest.mark.parametrize("break_base", [False, True])
def test_batch_persists_verified_results_or_failed_diagnosis_without_overwriting(tiny, tmp_path, monkeypatch, break_base):
    cfg, _, _, _, _, costs, paths, forecasts = build_paths(tiny)
    long, split, _ = tiny
    config = replace(small_config(), annual_holding_rates=(0.2,), fixed_order_costs=(0.0, 0.1))
    source = tmp_path / "long.parquet"
    long.to_parquet(source, index=False)
    reference = tmp_path / "reference"
    reference.mkdir()
    sels, states = [], []
    for tolerance in config.tolerances:
        sel, state = match_service_candidates(paths, target=0.95, tolerance=tolerance)
        sels.append(sel)
        states.append(state)
    pd.concat(sels).to_csv(reference / "matched_candidates.csv", index=False)
    pd.concat(states).to_csv(reference / "cohort_status.csv", index=False)
    original = source.read_bytes()
    tracking = LocalTracking(tmp_path / "tracking")
    for name, value in (("load_sensitivity_config", config), ("load_calibration_config", cfg),
                        ("load_config", split), ("load_inventory_cost_config", costs),
                        ("load_service_config", ServiceConfig("unit_fill_rate", 0.95, (0.9, 0.95))),
                        ("load_feature_config", FeatureConfig())):
        monkeypatch.setattr(runner, name, lambda *args, v=value: v)
    monkeypatch.setattr(runner, "LONG_PATH", source)
    monkeypatch.setattr(runner, "configure_tracking", lambda _: (tracking, "experiment"))
    monkeypatch.setattr(runner, "_git_tags", dict)
    pd_read_csv = pd.read_csv
    monkeypatch.setattr(runner.pd, "read_csv", lambda p, **kw: pd.DataFrame({"id": ["a", "b"]})
                        if Path(p).name == "subset_ids.csv" else pd_read_csv(p, **kw))
    monkeypatch.setattr(runner, "verified_forecasts", lambda *args: (forecasts, {"forecast_run_id": "f" * 32}))
    expected_paths = paths.copy()
    if break_base:
        expected_paths.loc[0, "total_fulfilled"] += 1
    monkeypatch.setattr(runner, "verify_references", lambda *args: (expected_paths, reference, {}))
    if break_base:
        with pytest.raises(AssertionError):
            runner.run_sensitivity(output_root=tmp_path / "output")
        info = json.loads((tmp_path / "output" / ("a" * 32) / "run_info.json").read_text(encoding="utf-8"))
        assert info["status"] == "FAILED" and tracking.status == "FAILED"
        assert info["base_reproduced"] is False
    else:
        output = runner.run_sensitivity(output_root=tmp_path / "output")
        info = runner.verify_saved_sensitivity_run(output)
        assert info["scenario_count"] == 4 and info["comparisons"] == 8
        assert tracking.status == "FINISHED" and info["base_reproduced"]
        assert info["canonical_paths_verified"] > 0
        intersections = pd_read_csv(output / "base_intersections.csv")
        assert intersections.loc[intersections.side.eq("base"), "evaluated_target_fill_rate"].eq(0.95).all()
        (output / "coverage.csv").write_text("tampered", encoding="utf-8")
        with pytest.raises(ValueError, match="checksum"):
            runner.verify_saved_sensitivity_run(output)
    assert source.read_bytes() == original
    assert (reference / "matched_candidates.csv").is_file()
