"""Causal locked paths, passive comparisons and the pre-label execution seal."""

import json
from contextlib import contextmanager
from dataclasses import asdict
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from src.data.features import FeatureConfig
from src.data.split import SplitConfig
from src.forecast.demo_artifacts import sha256
from src.forecast.quantile_model import QuantileConfig
from src.simulation.calibration import CalibrationConfig
from src.simulation.experiment_freeze import PARAMETERS, audit_freeze
from src.simulation.frozen_test import (
    METRICS,
    POLICIES,
    attach_frozen_results,
    build_frozen_levels,
    simulate_frozen_paths,
    summarize_frozen_test,
    unique_frozen_paths,
)
from src.simulation.frozen_test_sources import (
    EXPECTED_TEST,
    execution_git_state,
    load_test_settings,
    verify_archive,
    verify_context_unchanged,
)
from src.simulation.holding_cost import HoldingCostConfig
from src.simulation.metrics import InventoryCostConfig
from src.simulation.run_frozen_test import fit_test_forecasts, run_execution


@pytest.fixture
def locked_case():
    # Invented 4-day test; d_9 is 25 December. These are hand-checkable inputs.
    split = SplitConfig(first_day=1, train_end=2, valid_end=6, last_day=10, horizon=2)
    cfg = CalibrationConfig(lead_time_days=2, model_refit_days=2, initial_history_days=4,
        initial_cover_days=1, initial_safety_multiplier=1., history_days=(4,), safety_multipliers=(0.,),
        order_cover_days=(1,), quantiles=(.5, .9, .95), forecast_scales=(1.,))
    observed = np.array([[1, 1, 1, 1, 2, 2, 3, 4, 0, 0], [1, 1, 1, 1, 0, 0, 0, 0, 0, 0], [0]*6 + [5]*4])
    closed = np.array([False]*8 + [True, False])
    data = {"ids": ("a", "b", "c"), "observed": observed, "demand": np.where(closed[None, :], 0, observed),
        "dates": pd.date_range("2015-12-17", periods=10).to_numpy(), "closed": closed, "prices": np.array([10.]*3)}
    scenarios = pd.DataFrame([{"scenario_id": f"scenario_{i:03d}", "lead_time_days": 2, "annual_holding_rate": .2,
        "fixed_order_cost": fee, "target_fill_rate": .95} for i, fee in ((10, 0.), (11, 1.))])
    rows = []
    for scenario in scenarios.to_dict("records"):
        for name in data["ids"]:
            for policy in POLICIES:
                valid = name != "c"
                rows.append({**scenario, "id": name, "policy": policy, "candidate_id": f"{policy}_1" if valid else None,
                    "history_days": 4. if valid and policy != "quantile" else np.nan,
                    "safety_multiplier": 0. if valid and policy != "quantile" else np.nan,
                    "order_cover_days": 1. if valid else np.nan, "quantile": .95 if valid and policy == "quantile" else np.nan,
                    "forecast_scale": 1. if valid and policy == "quantile" else np.nan,
                    "validation_status": "selected" if valid else "no_demand", "validated_recommendation": valid,
                    "validation_fill_rate": 1. if valid else np.nan, "validation_cost": 1. if valid else np.nan,
                    "validation_demand": 4 if valid else 0, "test_initial_stock": 2 if valid else 0,
                    "test_initial_on_order": 0, "test_unit_value": 10., "test_valuation_day": 6,
                    "test_fixed_reorder_point": 2. if valid and policy == "fixed" else np.nan,
                    "test_fixed_order_quantity": 3. if valid and policy == "fixed" else np.nan})
    frozen = pd.DataFrame(rows)
    _, cohorts = audit_freeze(frozen, scenarios, data["ids"])
    forecasts = []
    target_dates = pd.date_range("2015-12-17", periods=13)
    for name in data["ids"]:
        for origin in range(7, 11):
            for period in cfg.period_days:
                record = {"id": name, "origin_day": origin, "period_days": period, "end_day": origin + period,
                    "end_date": target_dates[origin + period - 1],
                    "fit_end_day": 6 + ((origin - 7)//2)*2, "target": "cumulative_demand", "quantile_rearranged": False}
                for q, value in ((50, 1.), (90, 2.), (95, 3.)):
                    for suffix in ("", "_raw"):
                        record[f"q{q}_sum{suffix}"] = value * (1 if period == 2 else 2)
                forecasts.append(record)
    return frozen, data, split, cfg, pd.DataFrame(forecasts), cohorts


def run_locked(case):
    frozen, data, split, cfg, forecasts, cohorts = case
    paths, r, action = build_frozen_levels(frozen, data, split, cfg, forecasts)
    outcomes, ledger = simulate_frozen_paths(paths, r, action, data, split,
        InventoryCostConfig(HoldingCostConfig(.2, 365), 0.))
    return paths, r, action, outcomes, ledger, attach_frozen_results(frozen, outcomes, cohorts, 365)


def test_hand_oracles_for_fixed_historical_and_cumulative_thresholds(locked_case):
    paths, r, action, _, _, _ = run_locked(locked_case)
    assert len(paths) == 6  # Two scenarios share the same six frozen paths.
    indices = paths.loc[paths.id.eq("a")].reset_index().set_index("policy")["index"]
    assert r[indices.fixed].tolist() == [2]*4 and action[indices.fixed].tolist() == [3]*4
    assert r[indices.historical, :2].tolist() == [4, 6]
    assert action[indices.historical, :2].tolist() == [6, 9]
    assert r[indices["quantile"]].tolist() == [3]*4 and action[indices["quantile"]].tolist() == [6]*4


def test_future_observations_cannot_change_previous_levels_or_fixed_rq(locked_case):
    frozen, data, split, cfg, forecasts, _ = locked_case
    _, r, action = build_frozen_levels(frozen, data, split, cfg, forecasts)
    changed = {**data, "demand": data["demand"].copy(), "prices": np.array([99999.]*3)}
    changed["demand"][:, -1] = 99999
    paths2, r2, action2 = build_frozen_levels(frozen, changed, split, cfg, forecasts)
    assert np.array_equal(r[:, :3], r2[:, :3]) and np.array_equal(action[:, :3], action2[:, :3])
    fixed = paths2.policy.eq("fixed")
    assert np.array_equal(r[fixed], r2[fixed]) and np.array_equal(action[fixed], action2[fixed])


def test_continuous_canonical_ledger_closed_receipts_and_cost_hand_oracle(locked_case):
    _, _, _, outcomes, ledger, evaluated = run_locked(locked_case)
    fixed = outcomes.loc[outcomes.id.eq("a") & outcomes.policy.eq("fixed")].iloc[0]
    assert fixed.total_fulfilled == 2 and fixed.total_lost_sales == 5 and fixed.closing_stock_unit_days == 6
    assert fixed.ending_stock == 3 and fixed.n_orders == 1
    daily = ledger.loc[ledger.id.eq("a") & ledger.policy.eq("fixed")].set_index("day")
    assert daily.loc[9, "received"] == 3 and daily.loc[9, "order_placed"] == 0
    row = evaluated.loc[evaluated.scenario_id.eq("scenario_010") & evaluated.id.eq("a") & evaluated.policy.eq("fixed")].iloc[0]
    assert row.total_cost == 6 * (10 * .2 / 365) and row.unit_fill_rate == 2/7


def test_no_recommendation_and_no_test_demand_have_different_cost_semantics(locked_case):
    *_, evaluated = run_locked(locked_case)
    refused = evaluated.loc[evaluated.id.eq("c")]
    assert refused[METRICS + ["total_cost", "unit_fill_rate", "target_met"]].isna().all().all()
    assert refused.evaluation_status.eq("no_recommendation").all()
    zero = evaluated.loc[evaluated.id.eq("b")]
    assert zero.total_cost.gt(0).all() and zero.unit_fill_rate.isna().all() and zero.target_met.isna().all()
    assert zero.evaluation_status.eq("no_demand").all()


def test_passive_equal_service_retains_target_failures_and_never_reselects(locked_case):
    *_, evaluated = run_locked(locked_case)
    passive = evaluated.loc[evaluated.passive_equal_fulfilled_positive_demand]
    assert set(passive.id) == {"a"} and passive.evaluation_status.eq("target_missed").all()
    assert evaluated.loc[evaluated.id.eq("b"), "common_validation_recommendation"].all()
    summary, pairs = summarize_frozen_test(evaluated)
    p = pairs.loc[pairs.cohort.eq("passive_equal_fulfilled_positive_demand")]
    assert p.n_series.eq(1).all() and p.pooled_fill_difference.eq(0).all()
    assert summary.loc[summary.cohort.eq("common_validation_recommendation"), "n_series"].eq(2).all()


def test_order_fee_only_reprices_the_frozen_path(locked_case):
    *_, evaluated = run_locked(locked_case)
    a = evaluated.loc[evaluated.scenario_id.eq("scenario_010") & evaluated.validated_recommendation].set_index(["id", "policy"])
    b = evaluated.loc[evaluated.scenario_id.eq("scenario_011") & evaluated.validated_recommendation].set_index(["id", "policy"]).reindex(a.index)
    assert np.allclose(b.total_cost - a.total_cost, a.n_orders, rtol=1e-12, atol=1e-12)
    assert np.array_equal(a.total_fulfilled, b.total_fulfilled) and np.array_equal(a.candidate_id, b.candidate_id)


def test_comparison_cannot_silently_drop_a_validation_eligible_series(locked_case):
    frozen, _, _, _, _, cohorts = locked_case
    _, _, _, outcomes, _, _ = run_locked(locked_case)
    changed = cohorts.copy()
    changed.loc[changed.id.eq("a"), "common_validation_recommendation"] = False
    with pytest.raises(ValueError, match="full intersection"):
        attach_frozen_results(frozen, outcomes, changed, 365)


def test_empty_comparison_cohort_reports_null_money_instead_of_zero(locked_case):
    frozen, data, split, cfg, forecasts, _ = locked_case
    frozen = frozen.copy()
    invalid = frozen.policy.eq("quantile")
    frozen.loc[invalid, "validated_recommendation"] = False
    frozen.loc[invalid, "validation_status"] = "no_feasible_candidate"
    frozen.loc[invalid, PARAMETERS + ["validation_fill_rate", "validation_cost"]] = None
    cohorts = frozen[["scenario_id", "id"]].drop_duplicates().assign(common_validation_recommendation=False)
    *_, evaluated = run_locked((frozen, data, split, cfg, forecasts, cohorts))
    summary, pairs = summarize_frozen_test(evaluated)
    assert pairs.n_series.eq(0).all() and pairs[["baseline_cost", "quantile_cost", "cost_difference"]].isna().all().all()
    assert summary.loc[summary.cohort.ne("own_validation_recommended"), "total_cost"].isna().all()


@pytest.mark.parametrize("corruption", ["conflicting_state", "fractional_fixed", "missing_forecast", "future_fit"])
def test_corrupt_locked_paths_or_forecast_provenance_are_rejected(locked_case, corruption):
    frozen, data, split, cfg, forecasts, _ = locked_case
    frozen, forecasts = frozen.copy(), forecasts.copy()
    if corruption == "conflicting_state":
        frozen.loc[0, "test_initial_stock"] = 3
    elif corruption == "fractional_fixed":
        frozen.loc[frozen.policy.eq("fixed") & frozen.validated_recommendation, "test_fixed_order_quantity"] = 1.5
    elif corruption == "missing_forecast":
        forecasts = forecasts.iloc[1:]
    else:
        forecasts.loc[0, "fit_end_day"] = 7
    with pytest.raises(ValueError):
        build_frozen_levels(frozen, data, split, cfg, forecasts)


@pytest.mark.parametrize("extra", [False, True])
def test_test_cannot_omit_a_locked_choice_or_add_an_unselected_candidate(locked_case, extra):
    frozen, _, _, _, _, cohorts = locked_case
    _, _, _, outcomes, _, _ = run_locked(locked_case)
    changed = pd.concat([outcomes, outcomes.iloc[:1].assign(candidate_id="unselected_999")]) if extra else outcomes.iloc[1:]
    with pytest.raises(ValueError, match="exactly the selected"):
        attach_frozen_results(frozen, changed, cohorts, 365)


def test_execute_gate_blocks_before_any_label_loader_or_seal(tmp_path, monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Uncommitted execution must not reach audit/label loading")
    monkeypatch.setattr("src.simulation.run_frozen_test.audit_past_test_state", forbidden)
    monkeypatch.setattr("src.simulation.run_frozen_test.load_execution_observations", forbidden)
    with pytest.raises(ValueError, match="code is committed"):
        run_execution({}, {}, {"execution_code_committed": False}, tmp_path / "out")
    assert not (tmp_path / "out").exists()


def test_seal_is_persisted_before_label_load_and_failure_is_preserved(tmp_path, monkeypatch):
    (tmp_path / "executor.py").write_text("fixed executor")
    for folder in ("freeze", "reproduction"):
        (tmp_path / folder).mkdir()
        (tmp_path / folder / "run_info.json").write_text("{}")
    context = {"root": tmp_path, "freeze": tmp_path / "freeze", "reproduction": tmp_path / "reproduction",
        "settings": {}, "manifest": {"libraries": {}, "input_sha256": "input", "known_calendar_sha256": "calendar"}}
    (tmp_path / "freeze/frozen_choices.parquet").write_bytes(b"fixed choices")
    monkeypatch.setattr("src.simulation.run_frozen_test.audit_past_test_state", lambda ctx: (None, None, None))
    monkeypatch.setattr("src.simulation.run_frozen_test.verify_context_unchanged", lambda *args: None)
    output_root = tmp_path / "out"
    def stop_at_loader(ctx):
        output = next(output_root.iterdir())
        seal = json.loads((output / "execution_seal.json").read_text())
        assert seal["git_commit"] == "committed" and seal["test_labels_loaded_at_seal"] is False
        assert (output / "snapshot/executor.py").read_text() == "fixed executor"
        raise RuntimeError("synthetic stop before loading labels")
    monkeypatch.setattr("src.simulation.run_frozen_test.load_execution_observations", stop_at_loader)
    with pytest.raises(RuntimeError, match="synthetic stop"):
        run_execution(context, {"executor.py": sha256(tmp_path / "executor.py")},
            {"execution_code_committed": True, "commit": "committed"}, output_root)
    output = next(output_root.iterdir())
    receipt = json.loads((output / "run_info.json").read_text())
    assert receipt["status"] == "FAILED" and receipt["test_label_load_started"] is True
    assert receipt["test_labels_loaded"] is False and (output / "execution_seal.json").is_file()


@pytest.mark.parametrize("mode", ["untracked", "changed", "clean"])
def test_execution_git_gate_accounts_for_untracked_and_modified_code(monkeypatch, mode):
    def fake(root, *args):
        if args[0] == "ls-files":
            return "executor.py" if mode != "untracked" else ""
        if args[0] == "diff":
            return "executor.py" if mode == "changed" else ""
        return "commit"
    monkeypatch.setattr("src.simulation.frozen_test_sources.git", fake)
    state = execution_git_state(None, {"executor.py": "hash"})
    assert state["execution_code_committed"] is (mode == "clean")


@pytest.mark.parametrize("unsafe", [False, True])
def test_archive_checksum_and_path_guards(tmp_path, unsafe):
    folder = tmp_path / "archive"
    folder.mkdir()
    (folder / "data").write_text("source")
    info = {"run_id": "archive", "status": "FINISHED", "artifact_sha256": {"data": sha256(folder / "data")}}
    (folder / "run_info.json").write_text(json.dumps(info))
    verify_archive(folder)
    if unsafe:
        info["artifact_sha256"] = {"../escape": "bad"}
        (folder / "run_info.json").write_text(json.dumps(info))
    else:
        (folder / "data").write_text("changed")
    with pytest.raises(ValueError):
        verify_archive(folder)


def test_source_metadata_cannot_change_while_artifacts_stay_equal(tmp_path):
    context = {"source_metadata_sha256": {}}
    for name in ("freeze", "reproduction", "source"):
        folder = tmp_path / name
        folder.mkdir()
        (folder / "run_info.json").write_text("{}")
        context[name] = folder
        context["source_metadata_sha256"][name] = sha256(folder / "run_info.json")
    (context["freeze"] / "run_info.json").write_text('{"changed":true}')
    with pytest.raises(ValueError, match="metadata changed"):
        verify_context_unchanged(context, {})


@pytest.mark.parametrize("key,value", [("selection", "minimum_test_cost"), ("equal_service", "matcher"),
                                      ("execute_requires_committed_code", False), ("last_day", 1900)])
def test_execution_protocol_cannot_silently_change_meaning(tmp_path, key, value):
    settings = dict(EXPECTED_TEST)
    settings[key] = value
    def toml(value):
        return json.dumps(value) if not isinstance(value, bool) else str(value).lower()
    text = '[sources]\nfreeze_run="' + 'a'*32 + '"\nreproduction_run="' + 'b'*32 + '"\nreproduction_commit="' + 'c'*40 + '"\n[test]\n'
    path = tmp_path / "bad.toml"
    path.write_text(text + "\n".join(f"{name}={toml(v)}" for name, v in settings.items()))
    with pytest.raises(ValueError, match="complete predeclared"):
        load_test_settings(path)


def test_test_fit_cutoffs_and_prediction_redaction_with_synthetic_models(locked_case, tmp_path, monkeypatch):
    _, data, split, cfg, forecasts, _ = locked_case
    long = []
    dates = pd.date_range("2015-12-17", periods=13)
    for si, name in enumerate(data["ids"]):
        for day in range(1, 14):
            row = {"id": name, "d": f"d_{day}", "date": dates[day-1],
                "sales": float(data["observed"][si, day-1]) if day <= 10 else np.nan, "sell_price": float(day),
                "item_id": name, "dept_id": "FOODS", "store_id": "CA_3", "state_id": "CA",
                **{event: None for event in ("event_name_1", "event_name_2", "event_type_1", "event_type_2")},
                **{snap: 0 for snap in ("snap_CA", "snap_TX", "snap_WI")}}
            long.append(row)
    long = pd.DataFrame(long)
    cuts, origins = [], []
    def fit(frame, cutoff, *args):
        assert frame.d.str.slice(2).astype(int).max() == cutoff
        cuts.append(cutoff)
        return SimpleNamespace(category_levels={}), {"fit_end_day": cutoff, "max_training_target_day": cutoff}
    def predict(bundle, frame, days):
        origins.append(days)
        later = frame.d.str.slice(2).astype(int).gt(max(days))
        assert frame.loc[later, "sales"].isna().all()
        assert frame.loc[later, "sell_price"].eq(float(max(days))).all()  # held at last observed origin price
        return forecasts.loc[forecasts.origin_day.isin(days)]
    @contextmanager
    def run(**kwargs):
        yield SimpleNamespace(info=SimpleNamespace(run_id="synthetic"))
    monkeypatch.setattr("src.simulation.run_frozen_test.configure_tracking", lambda cfg: (None, "synthetic"))
    monkeypatch.setattr("src.simulation.run_frozen_test.fit_cumulative_quantiles", fit)
    monkeypatch.setattr("src.simulation.run_frozen_test.predict_cumulative_batch", predict)
    monkeypatch.setattr("src.simulation.run_frozen_test.mlflow.start_run", run)
    monkeypatch.setattr("src.simulation.run_frozen_test.mlflow.log_dict", lambda *args: None)
    monkeypatch.setattr("src.simulation.run_frozen_test.mlflow.log_artifact", lambda *args: None)
    model = QuantileConfig((.5, .9, .95), 1, {"objective": "quantile"}, "synthetic")
    _, info = fit_test_forecasts(long, split, model, FeatureConfig(), cfg.period_days, 2, None, tmp_path / "fresh")
    assert cuts == [6, 8] and origins == [[7, 8], [9, 10]] and info["n_model_fits"] == 6


def test_complete_executor_on_81_synthetic_scenarios_without_real_test_labels(locked_case, tmp_path, monkeypatch):
    frozen0, data0, _, cfg, _, _ = locked_case
    split = SplitConfig(first_day=1, train_end=2, valid_end=6, last_day=18, horizon=2)
    pieces, scenario_rows = [], []
    for lead in (1, 2, 3):
        for rate in (.1, .2, .3):
            for fee in (0., 1., 2.):
                for target in (.9, .95, .98):
                    scenario = {"scenario_id": f"scenario_{len(pieces):03d}", "lead_time_days": lead,
                                "annual_holding_rate": rate, "fixed_order_cost": fee, "target_fill_rate": target}
                    pieces.append(frozen0.loc[frozen0.scenario_id.eq("scenario_010")].assign(**scenario))
                    scenario_rows.append(scenario)
    frozen, scenarios = pd.concat(pieces, ignore_index=True), pd.DataFrame(scenario_rows)
    coverage, cohorts = audit_freeze(frozen, scenarios, data0["ids"])
    data = {**data0, "demand": np.pad(data0["demand"], ((0, 0), (0, 8))),
        "closed": np.array([False]*8 + [True] + [False]*9),
        "dates": pd.date_range("2015-12-17", periods=18).to_numpy()}
    (tmp_path / "executor.py").write_text("synthetic committed executor")
    source_metadata, archive_infos = {}, {}
    for name in ("freeze", "reproduction", "source"):
        folder = tmp_path / name
        folder.mkdir()
        artifact = "frozen_choices.parquet" if name == "freeze" else "evidence"
        (folder / artifact).write_bytes(b"unchanged synthetic validation evidence")
        info = {"artifact_sha256": {artifact: sha256(folder / artifact)}}
        (folder / "run_info.json").write_text(json.dumps(info))
        source_metadata[name], archive_infos[name] = sha256(folder / "run_info.json"), info
    for name in ("data/processed/subset_long.parquet", "data/raw/calendar.csv"):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"synthetic input; not project test labels")
    model = QuantileConfig((.5, .9, .95), 1, {"objective": "quantile"}, "synthetic")
    context = {"root": tmp_path, "freeze": tmp_path / "freeze", "reproduction": tmp_path / "reproduction",
        "source": tmp_path / "source", "freeze_info": archive_infos["freeze"], "reproduction_info": archive_infos["reproduction"],
        "source_info": archive_infos["source"], "source_metadata_sha256": source_metadata,
        "settings": {}, "split": split, "calibration": cfg, "frozen": frozen, "scenarios": scenarios,
        "manifest": {"libraries": {}, "input_sha256": sha256(tmp_path / "data/processed/subset_long.parquet"),
            "known_calendar_sha256": sha256(tmp_path / "data/raw/calendar.csv"), "source_protocol": {
                "forecast": asdict(model), "features": asdict(FeatureConfig()), "costs": {"holding": {"days_per_year": 365}}}}}
    output_root = tmp_path / "test-output"
    def load_after_seal(ctx):
        output = next(output_root.iterdir())
        seal = json.loads((output / "execution_seal.json").read_text())
        assert seal["test_labels_loaded_at_seal"] is False
        return None, data
    def fixed_synthetic_forecasts(long, split, model, features, periods, refit, tracking, directory):
        records = []
        for name in data["ids"]:
            for origin in range(7, 19):
                for period in periods:
                    row = {"id": name, "origin_day": origin, "period_days": period, "end_day": origin + period,
                        "fit_end_day": 6 + ((origin - 7)//2)*2, "target": "cumulative_demand"}
                    for q, value in ((50, 1.), (90, 2.), (95, 3.)):
                        for suffix in ("", "_raw"):
                            row[f"q{q}_sum{suffix}"] = value * (1 if period == min(periods) else 2)
                    records.append(row)
        frame = pd.DataFrame(records)
        directory.mkdir()
        frame.to_parquet(directory / "forecasts.parquet", index=False)
        return frame, {"n_model_fits": 18, "forecast_rows": len(frame)}
    state = {"execution_code_committed": True, "commit": "synthetic-commit"}
    monkeypatch.setattr("src.simulation.run_frozen_test.audit_past_test_state", lambda ctx: (coverage, cohorts, unique_frozen_paths(frozen)))
    monkeypatch.setattr("src.simulation.run_frozen_test.load_execution_observations", load_after_seal)
    monkeypatch.setattr("src.simulation.run_frozen_test.fit_test_forecasts", fixed_synthetic_forecasts)
    monkeypatch.setattr("src.simulation.run_frozen_test.execution_git_state", lambda *args: state)
    output = run_execution(context, {"executor.py": sha256(tmp_path / "executor.py")}, state, output_root)
    info = json.loads((output / "run_info.json").read_text())
    assert info["status"] == "FINISHED" and info["n_model_fits"] == 54 and info["n_scenarios"] == 81
    assert info["n_unique_frozen_paths"] == 18 and info["n_frozen_choices"] == 729
    assert len(pd.read_csv(output / "summary.csv")) == 729 and len(pd.read_csv(output / "paired_summary.csv")) == 324
    assert not info["selection_uses_test_results"]
    for name, digest in info["artifact_sha256"].items():
        assert sha256(output / name) == digest
