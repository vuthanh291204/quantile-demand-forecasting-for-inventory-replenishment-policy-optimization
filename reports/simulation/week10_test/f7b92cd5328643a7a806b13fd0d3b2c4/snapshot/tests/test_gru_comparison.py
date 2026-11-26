import importlib
import json
from dataclasses import asdict

import mlflow
import numpy as np
import pandas as pd
import pytest
from pandas.testing import assert_frame_equal

from src.data.features import FeatureConfig
from src.data.split import SplitConfig, closed_days, day_columns
from src.data.torch_windows import (
    WindowConfig,
    build_prediction_windows,
    build_training_windows,
)
from src.tracking import TrackingConfig, configure_tracking

torch = pytest.importorskip("torch")
backtest = importlib.import_module("src.evaluation.backtest_gru")
comparison = importlib.import_module("src.evaluation.gru_comparison")
gru = importlib.import_module("src.forecast.gru_model")
validation = importlib.import_module("src.evaluation.gru_validation")
training = importlib.import_module("src.forecast.train_gru")


@pytest.fixture(scope="module", autouse=True)
def single_thread():
    previous = torch.get_num_threads()
    torch.set_num_threads(1)
    yield
    torch.set_num_threads(previous)


@pytest.fixture
def daily_data():
    days = np.arange(1, 89)
    parts = []
    for name, state, scale in (("a", "CA", 1), ("b", "TX", 2)):
        parts.append(pd.DataFrame({
            "id": name, "d": [f"d_{day}" for day in days],
            "date": pd.date_range("2015-11-01", periods=len(days)),
            "sales": scale * (days % 4), "sell_price": 2.0,
            "item_id": name, "dept_id": "foods", "store_id": state, "state_id": state,
            "event_name_1": None, "event_type_1": None, "event_name_2": None, "event_type_2": None,
            "snap_CA": 1, "snap_TX": 0, "snap_WI": 0,
        }))
    return pd.concat(parts, ignore_index=True)


def test_fixed_epoch_fit_never_uses_labels_after_origin(daily_data, monkeypatch):
    cfg = gru.GRUConfig(horizon=7, hidden_size=8, embedding_dim=3, decoder_hidden_size=8)
    windows = WindowConfig(horizon=7, origin_stride=7, batch_size=3)
    settings = training.TrainingConfig(cpu_threads=1)
    def forbidden(*args):
        raise AssertionError("Do not perform validation selection in a fixed refit")
    monkeypatch.setattr(training, "fit_gru", forbidden)
    a, history, info = backtest.fit_fixed_epochs(daily_data, 60, cfg, windows, FeatureConfig(), settings, 2)
    changed = daily_data.copy()
    future = changed.d.str.slice(2).astype(int).gt(60)
    changed.loc[future, "sales"] = -999
    changed.loc[future, "sell_price"] = np.inf
    b, other, _ = backtest.fit_fixed_epochs(changed, 60, cfg, windows, FeatureConfig(), settings, 2)
    assert len(history) == 2 and "validation_clipped_pinball" not in history
    assert info["last_training_target"] == 60
    assert all(torch.equal(a.state_dict()[key], b.state_dict()[key]) for key in a.state_dict())
    assert history.train_raw_pinball.tolist() == other.train_raw_pinball.tolist()
    data_a = build_prediction_windows(daily_data, 60, windows, FeatureConfig(), a.vocabulary)
    data_b = build_prediction_windows(changed, 60, windows, FeatureConfig(), b.vocabulary)
    dates = daily_data.drop_duplicates("d").assign(day=lambda f: f.d.str.slice(2).astype(int)).set_index("day").date
    assert_frame_equal(validation.predict_window_frame(a, data_a, 3, dates),
                       validation.predict_window_frame(b, data_b, 3, dates), check_exact=True)


def test_shared_scorer_mae_matches_median_pinball_and_excludes_closed_day(daily_data):
    split = SplitConfig(1, 50, 57, 64, 7)
    dates = daily_data.drop_duplicates("d").assign(day=lambda f: f.d.str.slice(2).astype(int)).set_index("day").date
    wide = daily_data.pivot(index="id", columns="d", values="sales")
    forecasts = pd.MultiIndex.from_product([["a", "b"], range(51, 58)], names=["id", "day"]).to_frame(index=False)
    forecasts = forecasts.assign(origin_day=50, horizon=lambda f: f.day - 50, date=lambda f: f.day.map(dates))
    for name, value in (("q05", 0.0), ("q50", 1.0), ("q90", 4.0), ("q95", 5.0)):
        forecasts[name] = value
        forecasts[f"{name}_raw"] = value
    scores, _ = comparison.score_comparison_window(wide, forecasts, 50, 7, dates, closed_days(dates, split))
    assert scores.n_evaluated.eq(6).all()  # Christmas d_55 is excluded.
    np.testing.assert_allclose(scores.mae_q50, 2 * scores.pinball_q50, rtol=0, atol=0)
    actual = daily_data.loc[daily_data.id.eq("a") & daily_data.d.isin([f"d_{x}" for x in (51, 52, 53, 54, 56, 57)])]
    assert scores.loc[scores.id.eq("a"), "mae_q50"].iloc[0] == pytest.approx(np.abs(actual.sales - 1).mean())


def test_aggregation_averages_windows_before_series_without_weighting_by_days():
    rows = []
    for model in backtest.MODELS:
        for variant in ("raw", "clipped"):
            for window in (1, 2):
                for name in ("a", "b"):
                    rows.append({"model": model, "variant": variant, "window": window, "id": name,
                                 "origin_day": 28 * window, "n_evaluated": 28 if window == 1 else 27,
                                 "n_ordered_interval": 28 if window == 1 else 27,
                                 "pinball_mean": (1 if name == "a" else 3) + (0 if window == 1 else 4),
                                 "interval90_mean_width_ordered": 1.0})
    rows = pd.DataFrame(rows)
    per_series, summary = comparison.summarize_comparison(rows, pd.Index(["a", "b"]), 2)
    assert summary.loc[summary.metric.eq("pinball_mean"), "mean"].eq(4).all()
    assert per_series.n_evaluated.eq(55).all()
    tail = comparison.tail_summary(rows, pd.Index(["a", "b"]), 2)
    assert tail.loc[tail.metric.eq("pinball_mean"), "mean"].eq(6).all()
    with pytest.raises(ValueError, match="exactly one"):
        comparison.summarize_comparison(rows.iloc[1:], pd.Index(["a", "b"]), 2)


def test_paired_comparison_keeps_zero_denominators_undefined():
    rows = []
    for model in backtest.MODELS:
        for name in ("a", "b"):
            value = (0 if name == "a" else 2) if model == "lightgbm_quantile" else 1
            rows.append({"model": model, "variant": "clipped", "id": name,
                         **{metric: value for metric in comparison.PRIMARY_METRICS}})
    frame = pd.DataFrame(rows)
    pairs = comparison.paired_comparison(frame)
    assert pairs.loc[pairs.id.eq("a"), "relative_difference"].isna().all()
    assert pairs.loc[pairs.id.eq("b"), "difference"].eq(-1).all()
    with pytest.raises(ValueError, match="same series"):
        comparison.paired_comparison(frame.iloc[1:])


def make_sources(daily_data, tmp_path):
    split = SplitConfig(1, 60, 81, 88, 7)
    windows = WindowConfig(horizon=7, origin_stride=7, batch_size=3)
    cfg = gru.GRUConfig(horizon=7, hidden_size=8, embedding_dim=3, decoder_hidden_size=8)
    settings = training.TrainingConfig(cpu_threads=1)
    features = FeatureConfig()
    model, _, first_info = backtest.fit_fixed_epochs(daily_data, 60, cfg, windows, features, settings, 1)
    dates = daily_data.drop_duplicates("d").assign(day=lambda f: f.d.str.slice(2).astype(int)).set_index("day").date
    dataset = build_prediction_windows(daily_data, 60, windows, features, model.vocabulary)
    first = validation.predict_window_frame(model, dataset, 3, dates)
    checkpoint = tmp_path / "source.pt"
    gru.save_gru_checkpoint(model, checkpoint, {"test_evaluated": False})
    baseline, windows_info, archived_scores = [], [], []
    wide = daily_data.pivot(index="id", columns="d", values="sales")
    for number, origin in enumerate((60, 67, 74), 1):
        table = first.copy()
        table["origin_day"] = origin
        table["day"] = table.horizon + origin
        table["date"] = table.day.map(dates)
        for name in ("q05", "q50", "q90", "q95"):
            table[name] = 1.0
            table[f"{name}_raw"] = 1.0
        table["window"] = number
        baseline.append(table)
        train, _ = build_training_windows(daily_data, origin, windows, features)
        windows_info.append({"window": number, "train_rows": len(train) * 7})
        # Archive the pre-existing scorer schema, with no new MAE/mean columns.
        scorer = importlib.import_module("src.evaluation.score_quantiles")
        scores, _, _ = scorer.score_quantile_window(wide, table, origin, 7, dates, closed_days(dates, split))
        archived_scores.append(scores.assign(window=number, origin_day=origin))
    return {
        "info": {"effective_config": {"split": asdict(split), "model": asdict(cfg), "windows": asdict(windows),
                                      "training": asdict(settings), "features": asdict(features)},
                 "best_epoch": 1, "train_windows": first_info["train_windows"], "fit_seconds": first_info["fit_seconds"]},
        "first_forecasts": first, "first_checkpoint": checkpoint,
        "lightgbm_forecasts": pd.concat(baseline, ignore_index=True),
        "lightgbm_scores": pd.concat(archived_scores, ignore_index=True),
        "lightgbm_window_info": pd.DataFrame(windows_info),
        "provenance": {"gru_training_run_id": "synthetic", "lightgbm_validation_run_id": "synthetic"},
    }


def test_backtest_reuses_first_window_refits_later_and_saves_reproducible_scores(daily_data, tmp_path):
    sources = make_sources(daily_data, tmp_path)
    previous = mlflow.get_tracking_uri()
    try:
        tracking = TrackingConfig("test-gru-comparison", tmp_path / "mlruns")
        run_id, directory = backtest.run_comparison(daily_data, sources, tracking, tmp_path / "reports")
        info = json.loads((directory / "run_info.json").read_text(encoding="utf-8"))
        assert info["status"] == "FINISHED" and info["n_windows"] == 3
        assert info["fixed_epochs"] == 1 and not info["test_evaluated"]
        assert info["lightgbm_archived_scores_match"]
        forecasts = pd.read_csv(directory / "forecasts_valid.csv")
        assert len(forecasts) == 2 * 2 * 3 * 7
        assert forecasts.day.between(61, 81).all()
        for window, origin in enumerate((60, 67, 74), 1):
            model, _ = gru.load_gru_checkpoint(directory / "models" / f"window_{window}" / "model.pt")
            assert model.vocabulary.fit_end_day == origin
        assert (directory / "report.html").exists() and (directory / "forecast_comparison.png").exists()
        per_window = pd.read_csv(directory / "per_window.csv")
        actual = per_window.loc[per_window.model.eq("lightgbm_quantile")]
        comparison.assert_archived_lightgbm_scores(actual, sources["lightgbm_scores"])
        assert configure_tracking(tracking)[0].get_run(run_id).info.status == "FINISHED"
    finally:
        mlflow.set_tracking_uri(previous)


def test_corrupted_archived_baseline_is_rejected(daily_data, tmp_path):
    sources = make_sources(daily_data, tmp_path)
    source = sources["lightgbm_forecasts"].iloc[1:]
    split = SplitConfig(**sources["info"]["effective_config"]["split"])
    dates = daily_data.drop_duplicates("d").assign(day=lambda f: f.d.str.slice(2).astype(int)).set_index("day").date
    wide = daily_data.pivot(index="id", columns="d", values="sales")[day_columns(61, 81)]
    with pytest.raises(ValueError, match="every series"):
        backtest._validate_baseline(source, wide, split, dates)
