"""Past-only baselines, hand-computed scores and isolated retrospective artifacts."""
import json

import numpy as np
import pandas as pd
import pytest
from pandas.testing import assert_frame_equal

from src.data.split import SplitConfig, closed_days, day_columns, make_windows
from src.evaluation.backtest_quantiles import aggregate_quantile_windows
from src.evaluation.compare_quantile_baseline import (
    BASELINE,
    MODEL,
    check_summary,
    comparison_table,
    empirical_forecast,
    run_comparison,
    score_split,
    sha256,
)
from src.evaluation.score_quantiles import (
    score_quantile_window,
    summarize_quantile_scores,
)


def test_empirical_quantiles_keep_zero_exclude_closure_and_ignore_future():
    dates = pd.Series(pd.date_range("2020-01-01", periods=6), index=range(1, 7))
    closed = pd.Series([False, False, True, False, False, False], index=dates.index)
    wide = pd.DataFrame([[0., 2., 999., 4., 50., 100.]],
                        index=pd.Index(["a"], name="id"), columns=day_columns(1, 6))
    original = wide.copy(deep=True)
    result = empirical_forecast(wide, dates, closed, 4, 2, history_days=4)
    # Quantiles of [0, 2, 4], linear interpolation: positions .1, 1, 1.8, 1.9.
    assert result[["q05", "q50", "q90", "q95"]].to_numpy().tolist() == [
        pytest.approx([.2, 2., 3.6, 3.8]), pytest.approx([.2, 2., 3.6, 3.8])
    ]
    assert_frame_equal(wide, original)
    wide.loc[:, ["d_5", "d_6"]] = [np.nan, -999.]
    assert_frame_equal(result, empirical_forecast(wide, dates, closed, 4, 2, history_days=4))


def test_window_is_recent_calendar_days_not_expanding_history():
    dates = pd.Series(pd.date_range("2020-01-01", periods=6), index=range(1, 7))
    closed = pd.Series(False, index=dates.index)
    wide = pd.DataFrame([[999., 0., 2., 4., 6., 0.]], index=["a"], columns=day_columns(1, 6))
    result = empirical_forecast(wide, dates, closed, 5, 1, history_days=4)
    assert result.loc[0, "q50"] == 3
    wide.loc["a", "d_1"] = -999.
    assert_frame_equal(result, empirical_forecast(wide, dates, closed, 5, 1, history_days=4))


def test_baseline_hand_scores_and_closed_evaluation_day():
    dates = pd.Series(pd.date_range("2020-01-01", periods=6), index=range(1, 7))
    closed = pd.Series([False] * 5 + [True], index=dates.index)
    wide = pd.DataFrame([[0., 2., 4., 6., 3., 999.]],
                        index=pd.Index(["a"], name="id"), columns=day_columns(1, 6))
    forecast = empirical_forecast(wide, dates, closed, 4, 2, history_days=4)
    scores, _, _ = score_quantile_window(wide, forecast, 4, 2, dates, closed)
    row = scores.query("variant == 'clipped'").iloc[0]
    # Quantiles of [0,2,4,6] = [.3,3,5.4,5.7], evaluated actual = 3.
    assert row.n_evaluated == 1
    assert row.pinball_q05 == pytest.approx(.135)
    assert row.pinball_q50 == 0
    assert row.pinball_q90 == pytest.approx(.24)
    assert row.pinball_q95 == pytest.approx(.135)
    assert row.interval90_coverage == 1
    assert row.interval90_mean_width_ordered == pytest.approx(5.4)
    assert row.crossing_rate == 0


@pytest.mark.parametrize("problem", ["no_open_days", "invalid_sales", "missing_calendar"])
def test_invalid_past_cannot_silently_produce_a_baseline(problem):
    dates = pd.Series(pd.date_range("2020-01-01", periods=5), index=range(1, 6))
    closed = pd.Series(False, index=dates.index)
    wide = pd.DataFrame([[0., 1., 2., 3., 4.]], index=["a"], columns=day_columns(1, 5))
    if problem == "no_open_days":
        closed.loc[1:4] = True
    elif problem == "invalid_sales":
        wide.loc["a", "d_2"] = -1
    else:
        closed = closed.drop(2)
    with pytest.raises(ValueError):
        empirical_forecast(wide, dates, closed, 4, 1, history_days=4)


def test_summary_tampering_and_zero_baseline_relative_change():
    summary = pd.DataFrame({"variant": ["clipped"], "metric": ["pinball_q50"],
                            "mean": [0.], "median": [0.], "n_series_defined": [3]})
    check_summary(summary, summary.copy())
    changed = summary.copy()
    changed.loc[0, "mean"] = .1
    with pytest.raises(ValueError, match="differs"):
        check_summary(summary, changed)
    table = comparison_table(pd.concat([
        summary.assign(split="test", method=BASELINE),
        changed.assign(split="test", method=MODEL),
    ]))
    assert table.loc[0, "lightgbm_minus_baseline"] == pytest.approx(.1)
    assert pd.isna(table.loc[0, "lightgbm_relative_change_pct"])


def source_fixture(root):
    """Synthetic archive: six 4-day windows, three distinct sales scales, closure."""
    split = SplitConfig(1, 60, 84, 108, 4, closed_month=1, closed_day=29)
    dates = pd.Series(pd.date_range("2015-11-01", periods=108), index=range(1, 109))
    closed = closed_days(dates, split)
    wide = pd.DataFrame(
        [np.arange(108) % 4, 1 + np.arange(108) % 6, 5 + np.arange(108) % 10],
        index=pd.Index(["a", "b", "c"], name="id"), columns=day_columns(1, 108),
    )
    processed = root / "data/processed"
    processed.mkdir(parents=True)
    wide.reset_index().to_parquet(processed / "sales_subset_wide.parquet", index=False)
    pd.DataFrame({"d": day_columns(1, 108), "date": dates.to_numpy()}).to_parquet(
        processed / "subset_long.parquet", index=False
    )
    config = root / "configs"
    config.mkdir()
    (config / "split.toml").write_text(
        "[split]\nfirst_day=1\ntrain_end=60\nvalid_end=84\nlast_day=108\nhorizon=4\n"
        "[calendar]\nclosed_month=1\nclosed_day=29\n", encoding="utf-8"
    )
    pd.DataFrame({"id": wide.index}).to_csv(config / "subset_ids.csv", index=False)
    settings = config / "quantile_baseline_comparison.toml"
    settings.write_text(
        '[baseline]\nhistory_days=56\nquantile_method="linear"\n[sources]\n'
        f'validation_run_id="{"a" * 32}"\ntest_run_id="{"b" * 32}"\n', encoding="utf-8"
    )
    split_sources = {}
    for name, source in (("valid", "a" * 32), ("test", "b" * 32)):
        scores, forecasts, infos = [], [], []
        for number, (first, last) in enumerate(make_windows(*split.ranges[name], 4), start=1):
            origin = first - 1
            forecast = empirical_forecast(wide, dates, closed, origin, 4).assign(window=number)
            frame, _, summary = score_quantile_window(wide, forecast, origin, 4, dates, closed)
            scores.append(frame.assign(window=number, origin_day=origin))
            forecasts.append(forecast)
            infos.append({"window": number, "origin_day": origin, "first_day": first,
                          "last_day": last, "last_training_target": origin,
                          "closed_days_excluded": int(closed.loc[first:last].sum())})
        per_window = pd.concat(scores, ignore_index=True)
        metrics = summary.metric.tolist()[:len(summary) // 2]
        per_series = aggregate_quantile_windows(per_window, wide.index, 6, metrics)
        summary = summarize_quantile_scores(per_series, metrics)
        forecast = pd.concat(forecasts, ignore_index=True)
        info = pd.DataFrame(infos)
        base = root / "reports/quantiles" / source
        base.mkdir(parents=True)
        forecast.to_csv(base / f"forecasts_{name}.csv", index=False)
        summary.to_csv(base / f"summary_{name}.csv", index=False)
        info.to_csv(base / f"window_info_{name}.csv", index=False)
        split_sources[name] = (forecast, summary, info)
    return settings, split, wide, dates, split_sources


def test_runner_keeps_sources_and_previous_runs_immutable(tmp_path, monkeypatch):
    import mlflow

    def no_mlflow(*args, **kwargs):
        pytest.fail("Standalone comparison must not create MLflow runs")

    monkeypatch.setattr(mlflow, "start_run", no_mlflow)
    config, _, _, _, _ = source_fixture(tmp_path)
    before = {path: sha256(path) for path in tmp_path.rglob("*") if path.is_file()}
    first = run_comparison(config, tmp_path)
    assert all(sha256(path) == digest for path, digest in before.items())
    info = json.loads((first / "run_info.json").read_text(encoding="utf-8"))
    assert info["status"] == "FINISHED"
    assert info["input_hashes_unchanged"] and info["archived_scores_reproduced"]
    assert not info["model_trained"] and not info["mlflow_run_created"]
    assert all(sha256(first / name) == digest for name, digest in info["artifact_sha256"].items())
    previous = {path: sha256(path) for path in first.iterdir()}
    second = run_comparison(config, tmp_path)
    assert first != second
    assert all(sha256(path) == digest for path, digest in previous.items())
    for name in ("summary.csv", "comparison.csv", "baseline_forecasts_test.csv"):
        assert sha256(first / name) == sha256(second / name)
    rows = pd.read_csv(first / "per_series.csv")
    assert rows.loc[rows.split.eq("test")].n_evaluated.eq(23).all()


@pytest.mark.parametrize("problem", ["future_cutoff", "missing_forecast", "wrong_origin"])
def test_saved_source_mismatch_is_rejected(tmp_path, problem):
    _, split, wide, dates, sources = source_fixture(tmp_path)
    forecasts, summary, info = sources["test"]
    if problem == "future_cutoff":
        info.loc[0, "last_training_target"] += 1
    elif problem == "missing_forecast":
        forecasts = forecasts.iloc[1:]
    else:
        forecasts.loc[0, "origin_day"] += 1
    with pytest.raises(ValueError):
        score_split(wide, dates, split, "test", forecasts, summary, info)


def test_failed_comparison_keeps_failure_record_without_rewriting_source(tmp_path):
    config, _, _, _, _ = source_fixture(tmp_path)
    source = tmp_path / "reports/quantiles" / ("b" * 32) / "summary_test.csv"
    saved = pd.read_csv(source)
    saved.loc[0, "mean"] += .1
    saved.to_csv(source, index=False)
    before = sha256(source)
    with pytest.raises(ValueError, match="differs"):
        run_comparison(config, tmp_path)
    failures = list((tmp_path / "reports/quantiles/baseline_comparison").glob("*/run_info.json"))
    assert len(failures) == 1
    assert json.loads(failures[0].read_text(encoding="utf-8"))["status"] == "FAILED"
    assert sha256(source) == before
