import importlib
import json
from dataclasses import replace

import numpy as np
import pandas as pd
import pytest
from pandas.testing import assert_frame_equal

from src.data.features import FeatureConfig
from src.data.split import SplitConfig
from src.data.torch_windows import WindowConfig

torch = pytest.importorskip("torch")
training = importlib.import_module("src.forecast.train_gru")
scoring = importlib.import_module("src.evaluation.gru_validation")
gru = importlib.import_module("src.forecast.gru_model")


@pytest.fixture(scope="module", autouse=True)
def single_thread():
    previous = torch.get_num_threads()
    torch.set_num_threads(1)
    yield
    torch.set_num_threads(previous)


@pytest.fixture
def long_data():
    days = np.arange(1, 89)
    parts = []
    for name, state, scale in (("a", "CA", 1), ("b", "TX", 2)):
        parts.append(pd.DataFrame({
            "id": name, "d": [f"d_{d}" for d in days],
            "date": pd.date_range("2015-11-01", periods=len(days)),
            "sales": (days % 4) * scale, "sell_price": 2.0,
            "item_id": name, "dept_id": "FOODS_1", "store_id": state, "state_id": state,
            "event_name_1": np.where(days == 65, "new_future_event", None),
            "event_type_1": None, "event_name_2": None, "event_type_2": None,
            "snap_CA": 1, "snap_TX": 0, "snap_WI": 0,
        }))
    return pd.concat(parts, ignore_index=True)


def test_early_stopping_counts_ties_and_restores_a_copy_of_best_weights(monkeypatch):
    model = torch.nn.Linear(1, 1)
    scores = iter([0.9, 0.8, 0.8, 0.81, 0.1])
    epochs, evaluated = [], []

    def train(candidate, loader, optimizer, settings):
        epochs.append(len(epochs) + 1)
        with torch.no_grad():
            candidate.weight.fill_(epochs[-1])
        return {"train_raw_pinball": 1.0}

    def evaluate(candidate):
        assert not candidate.training and not torch.is_grad_enabled()
        evaluated.append(candidate.weight.item())
        value = next(scores)
        return {"clipped_pinball": value, "raw_pinball": value}

    def after_epoch(row, candidate):
        # Mutating the live model must not corrupt an earlier best snapshot.
        with torch.no_grad():
            candidate.weight.add_(100)

    monkeypatch.setattr(training, "train_epoch", train)
    history, result = training.fit_gru(
        model, None, training.TrainingConfig(max_epochs=8, patience_epochs=2), evaluate, after_epoch,
    )
    assert evaluated == [1, 2, 3, 4]
    assert history.epochs_without_improvement.tolist() == [0, 0, 1, 2]
    assert result == {"best_epoch": 2, "best_validation_pinball": 0.8,
                      "stopped_epoch": 4, "stop_reason": "patience"}
    assert model.weight.item() == 2


def test_budget_stop_does_not_claim_patience_or_convergence(monkeypatch):
    monkeypatch.setattr(training, "train_epoch", lambda *args: {"train_raw_pinball": 1.0})
    scores = iter([0.9, 0.8, 0.7])
    def evaluate(model):
        value = next(scores)
        return {"clipped_pinball": value, "raw_pinball": value}
    _, result = training.fit_gru(torch.nn.Linear(1, 1), None,
                                 training.TrainingConfig(max_epochs=3, patience_epochs=5), evaluate)
    assert result["stop_reason"] == "max_epochs"
    assert result["best_epoch"] == 3


@pytest.mark.parametrize("score", [float("nan"), float("inf"), -1.0])
def test_invalid_validation_scores_abort(monkeypatch, score):
    monkeypatch.setattr(training, "train_epoch", lambda *args: {"train_raw_pinball": 1.0})
    with pytest.raises(ValueError, match="Validation"):
        training.fit_gru(torch.nn.Linear(1, 1), None, training.TrainingConfig(max_epochs=1),
                         lambda model: {"clipped_pinball": score, "raw_pinball": score})


def test_train_loss_weights_last_partial_batch_and_returns_train_mode():
    class FixedModel(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.value = torch.nn.Parameter(torch.zeros(()))
            self.cfg = gru.GRUConfig(lookback_days=1, horizon=1, quantiles=(0.5,))
        def forward(self, batch):
            assert self.training
            return self.value.expand(len(batch["target"]), 1, 1)
    dataset = [{"target": torch.tensor([value])} for value in (0.0, 0.0, 6.0)]
    model = FixedModel()
    model.eval()
    loader = torch.utils.data.DataLoader(dataset, batch_size=2)
    # lr=0 isolates aggregation; the user-facing config rejects a zero lr.
    optimizer = torch.optim.SGD(model.parameters(), lr=0)
    result = training.train_epoch(model, loader, optimizer, training.TrainingConfig())
    assert result["train_raw_pinball"] == pytest.approx(1)  # (0+0+3)/3, not batch mean 1.5.
    assert result["train_samples"] == 3 and result["optimizer_steps"] == 2
    with pytest.raises(ValueError, match="every sample"):
        training.train_epoch(model, torch.utils.data.DataLoader(dataset, batch_size=2, drop_last=True),
                             optimizer, training.TrainingConfig())
    handle = model.value.register_hook(lambda gradient: torch.full_like(gradient, float("nan")))
    with pytest.raises(RuntimeError, match="non-finite"):
        training.train_epoch(model, loader, optimizer, training.TrainingConfig())
    handle.remove()


def test_validation_is_key_aligned_and_excludes_closed_days(long_data):
    # d_55 is Christmas. Synthetic sales deliberately remain nonzero that day.
    truth = scoring.selection_targets(long_data, ["b", "a"], 50, 7, FeatureConfig())
    forecasts = truth[["id", "day", "date"]].assign(origin_day=50)
    forecasts["horizon"] = forecasts.day - 50
    forecasts["q50_raw"] = 0.0
    forecasts["q50"] = 0.0
    metrics, per_series = scoring.score_selection_forecasts(
        forecasts.sample(frac=1, random_state=29), truth.sample(frac=1, random_state=17), 50, 7, (0.5,),
    )
    expected = truth.loc[truth.is_open].groupby("id").sales.mean().mean() * 0.5
    assert metrics["clipped_pinball"] == pytest.approx(expected)
    assert per_series.n_evaluated.eq(6).all()
    changed = forecasts.copy()
    changed.loc[changed.day.eq(55), ["q50_raw", "q50"]] = 99999
    assert scoring.score_selection_forecasts(changed, truth, 50, 7, (0.5,))[0] == metrics


@pytest.mark.parametrize("kind", ["duplicate", "missing", "bad_horizon", "bad_clip", "nan", "bad_date"])
def test_validation_rejects_inconsistent_predictions(long_data, kind):
    truth = scoring.selection_targets(long_data, ["a", "b"], 60, 7, FeatureConfig())
    forecasts = truth[["id", "day", "date"]].assign(origin_day=60, q50_raw=0.0, q50=0.0)
    forecasts["horizon"] = forecasts.day - 60
    if kind == "duplicate":
        forecasts = pd.concat([forecasts, forecasts.iloc[[0]]])
    elif kind == "missing":
        forecasts = forecasts.iloc[1:]
    elif kind == "bad_horizon":
        forecasts.loc[0, "horizon"] = 99
    elif kind == "bad_clip":
        forecasts.loc[0, "q50"] = 1
    elif kind == "nan":
        forecasts.loc[0, "q50_raw"] = float("nan")
    else:
        dates = forecasts["date"].to_numpy(copy=True)
        dates[0] = np.datetime64("2099-01-01", "ns")
        forecasts["date"] = dates
    with pytest.raises(ValueError):
        scoring.score_selection_forecasts(forecasts, truth, 60, 7, (0.5,))


@pytest.mark.parametrize("kwargs", [
    {"max_epochs": 0}, {"patience_epochs": True}, {"learning_rate": 0},
    {"weight_decay": -1}, {"gradient_clip_norm": float("nan")}, {"cpu_threads": 0},
])
def test_invalid_training_config(kwargs):
    with pytest.raises(ValueError):
        training.TrainingConfig(**kwargs)


def test_training_is_reproducible_and_ignores_later_validation_test(long_data, tmp_path):
    split = SplitConfig(1, 60, 74, 88, 7)
    windows = WindowConfig(horizon=7, origin_stride=7, batch_size=3)
    cfg = gru.GRUConfig(horizon=7, hidden_size=8, embedding_dim=3, decoder_hidden_size=8)
    settings = training.TrainingConfig(max_epochs=3, patience_epochs=2, cpu_threads=1)
    first, a = training.run_training(long_data, split, windows, cfg, FeatureConfig(), settings, tmp_path)
    changed = long_data.copy()
    future = changed.d.str.slice(2).astype(int).gt(67)
    changed.loc[future, "sales"] = -999
    changed.loc[future, "sell_price"] = float("inf")
    changed.loc[future, "event_name_1"] = "not_yet_known"
    second, b = training.run_training(changed, split, windows, cfg, FeatureConfig(), settings, tmp_path)
    assert first != second and a["status"] == b["status"] == "FINISHED"
    assert a["best_epoch"] == b["best_epoch"]
    assert a["best_validation_pinball"] == b["best_validation_pinball"]
    ca = torch.load(first / "best_checkpoint.pt", weights_only=True)
    cb = torch.load(second / "best_checkpoint.pt", weights_only=True)
    assert all(torch.equal(ca["state_dict"][name], cb["state_dict"][name]) for name in ca["state_dict"])
    assert ca["metadata"]["full_training_completed"]
    assert ca["metadata"]["selection_end_day"] == 67
    assert not ca["metadata"]["test_evaluated"]
    assert a["checkpoint_reload_passed"] and not a["mlflow_run_created"]
    assert a["forecast_rows"] == 14
    forecasts = pd.read_csv(first / "forecasts_valid_first_window.csv", parse_dates=["date"])
    assert forecasts.shape == (14, 13)
    assert forecasts.day.between(61, 67).all()
    assert_frame_equal(forecasts, pd.read_csv(second / "forecasts_valid_first_window.csv", parse_dates=["date"]))
    history = pd.read_csv(first / "history.csv")
    assert history.validation_clipped_pinball.min() == pytest.approx(a["best_validation_pinball"])
    assert json.loads((first / "run_info.json").read_text(encoding="utf-8"))["status"] == "FINISHED"
    assert (first / "snapshot" / "src" / "forecast" / "train_gru.py").exists()


def test_failed_training_preserves_diagnostics_without_claiming_completion(long_data, tmp_path, monkeypatch):
    def fail(*args, **kwargs):
        raise RuntimeError("deliberate failure")
    monkeypatch.setattr(training, "fit_gru", fail)
    with pytest.raises(RuntimeError, match="deliberate"):
        training.run_training(long_data, SplitConfig(1, 60, 74, 88, 7),
                              WindowConfig(horizon=7), replace(gru.GRUConfig(), horizon=7), FeatureConfig(),
                              training.TrainingConfig(max_epochs=1, cpu_threads=1), tmp_path)
    directory = next(tmp_path.iterdir())
    info = json.loads((directory / "run_info.json").read_text(encoding="utf-8"))
    assert info["status"] == "FAILED" and info["error_type"] == "RuntimeError"
    assert not info.get("full_training_completed", False)
    assert not (directory / "forecasts_valid_first_window.csv").exists()


def test_selection_labels_affect_score_but_never_optimizer_weights(long_data, tmp_path):
    split = SplitConfig(1, 60, 74, 88, 7)
    windows = WindowConfig(horizon=7, origin_stride=7, batch_size=3)
    cfg = gru.GRUConfig(horizon=7, hidden_size=8, embedding_dim=3, decoder_hidden_size=8)
    settings = training.TrainingConfig(max_epochs=1, cpu_threads=1)
    first, a = training.run_training(long_data, split, windows, cfg, FeatureConfig(), settings, tmp_path)
    changed = long_data.copy()
    changed.loc[changed.d.str.slice(2).astype(int).between(61, 67), "sales"] = 99999
    second, b = training.run_training(changed, split, windows, cfg, FeatureConfig(), settings, tmp_path)
    ca = torch.load(first / "best_checkpoint.pt", weights_only=True)
    cb = torch.load(second / "best_checkpoint.pt", weights_only=True)
    assert all(torch.equal(ca["state_dict"][name], cb["state_dict"][name]) for name in ca["state_dict"])
    assert a["best_validation_pinball"] != b["best_validation_pinball"]
    assert_frame_equal(pd.read_csv(first / "forecasts_valid_first_window.csv"),
                       pd.read_csv(second / "forecasts_valid_first_window.csv"))
