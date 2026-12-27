"""Tests of the frozen test runner without reading test labels."""
import json

import numpy as np
import pandas as pd
import pytest

from src.data.split import SplitConfig, day_columns
from src.evaluation import daily_holdout_scores, run_daily_holdout
from src.evaluation.daily_holdout_scores import score_inventory
from src.evaluation.run_daily_holdout import FROZEN, TARGET
from src.simulation.inventory import simulate_inventory


def test_fresh_run_saves_protocol_before_training_and_scores_after_baselines(tmp_path, monkeypatch):
    steps = []
    monkeypatch.setattr(run_daily_holdout, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(run_daily_holdout, "load_reference", lambda: (None, None, None, {}))
    for module, name in [(run_daily_holdout, "freeze"), (run_daily_holdout, "generate"),
                         (daily_holdout_scores, "prepare_baselines"), (daily_holdout_scores, "evaluate")]:
        monkeypatch.setattr(module, name, lambda *args, step=name: steps.append(step))
    run_daily_holdout.run()
    assert steps == ["freeze", "generate", "prepare_baselines", "evaluate"]
    metadata = next(tmp_path.rglob("run_info.json"))
    assert json.loads(metadata.read_text())["status"] == "FINISHED"


def episode():
    split = SplitConfig(942, 969, 997, 1053, 28)
    days = np.arange(942, 1054)
    ids = pd.Index(["example"], name="id")
    wide = pd.DataFrame([days % 5], index=ids, columns=day_columns(942, 1053))
    flags = pd.Series(days == 1023, index=days)
    origins = days[days > 997]
    frame = pd.DataFrame({
        "id": "example", "origin_day": origins,
        "model_cutoff": np.where(origins < 1025, 997, 1025),
        "point_lead": 6., "point_cover": 14., "e5_spread": 8.,
    })
    return frame, wide, pd.Series([2.], index=ids), flags, split


def test_holdout_k_and_daily_accounting():
    frame, wide, prices, closed, split = episode()
    paths, summary = score_inventory(frame, wide, prices, closed, split, FROZEN, TARGET)
    assert summary.set_index("method").k.to_dict() == {"H": .46, "P1": .17, "P3a": .11}
    assert paths.initial_stock.nunique() == 1
    row = paths.loc[paths.method.eq("P3a")].iloc[0]
    demand = [0 if closed[d] else d % 5 for d in range(998, 1054)]

    def order(state):
        if closed[state.day] or state.inventory_position > 7:
            return 0
        return 21 - state.inventory_position

    ledger = simulate_inventory(demand, initial_stock=int(row.initial_stock),
                                lead_time_days=3, start_day=998, policy=order).daily
    assert ledger.fulfilled.sum() == row.total_fulfilled
    assert ledger.order_placed.sum() == row.total_ordered
    assert ledger.closing_stock.sum() == row.closing_stock_unit_days
    assert row.cost_usd == pytest.approx(ledger.closing_stock.sum() * 2 * .2 / 365)


@pytest.mark.parametrize("fault", ["early_model", "missing", "duplicate", "nan"])
def test_holdout_rejects_invalid_daily_inputs(fault):
    frame, wide, prices, closed, split = episode()
    if fault == "early_model":
        frame.loc[frame.origin_day.eq(1024), "model_cutoff"] = 1025
    elif fault == "missing":
        frame = frame.iloc[:-1]
    elif fault == "duplicate":
        frame = pd.concat([frame, frame.iloc[:1]])
    else:
        frame.loc[0, "e5_spread"] = np.nan
    with pytest.raises(ValueError):
        score_inventory(frame, wide, prices, closed, split, FROZEN, TARGET)
