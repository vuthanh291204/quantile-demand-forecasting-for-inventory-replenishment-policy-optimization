import importlib
import json
from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from src.data.features import CATEGORICAL_FEATURES, FeatureConfig
from src.data.split import SplitConfig
from src.data.torch_windows import WindowConfig, WindowVocabulary
from src.evaluation.quantile_metrics import pinball_per_series

torch = pytest.importorskip("torch")
gru = importlib.import_module("src.forecast.gru_model")
check = importlib.import_module("src.forecast.check_gru")


@pytest.fixture(scope="module", autouse=True)
def single_thread():
    previous = torch.get_num_threads()
    torch.set_num_threads(1)
    yield
    torch.set_num_threads(previous)


@pytest.fixture
def model_and_batch():
    torch.manual_seed(29)
    cfg = gru.GRUConfig(lookback_days=3, horizon=4, hidden_size=8,
                        embedding_dim=3, decoder_hidden_size=8)
    vocab = WindowVocabulary(60, {name: ["known"] for name in CATEGORICAL_FEATURES})
    batch = {
        "past_numeric": torch.rand(2, 3, 11), "past_categorical": torch.ones(2, 3, 4, dtype=torch.int64),
        "future_numeric": torch.rand(2, 4, 9), "future_categorical": torch.ones(2, 4, 4, dtype=torch.int64),
        "static_categorical": torch.ones(2, 4, dtype=torch.int64),
        "scale": torch.tensor([[1.0], [3.0]]), "origin_price": torch.ones(2, 1),
        "target": torch.full((2, 4), 2.0),
    }
    return gru.GRUQuantileModel(cfg, vocab), batch


def test_pinball_hand_calculation_and_mask():
    target = torch.tensor([[2.0, 2.0]])
    prediction = torch.tensor([[[0.0, 4.0], [2.0, 2.0]]])
    assert gru.pinball_loss(prediction, target, (0.25, 0.75)).item() == 0.25
    assert gru.pinball_loss(prediction, target, (0.25, 0.75),
                            mask=torch.tensor([[True, False]])).item() == 0.5


def test_pinball_asymmetry_and_gradient_direction():
    target = torch.tensor([[10.0]])
    under = torch.tensor([[[0.0]]], requires_grad=True)
    over = torch.tensor([[[20.0]]], requires_grad=True)
    loss_under = gru.pinball_loss(under, target, (0.9,))
    loss_over = gru.pinball_loss(over, target, (0.9,))
    assert loss_under.item() == pytest.approx(9)
    assert loss_over.item() == pytest.approx(1)
    loss_under.backward()
    loss_over.backward()
    assert under.grad.item() == pytest.approx(-0.9)
    assert over.grad.item() == pytest.approx(0.1)


def test_pinball_matches_existing_numpy_metric():
    y = np.array([[0, 1, 4], [3, 0, 2]], dtype=float)
    forecasts = np.array([
        [[-1, 0, 2, 5], [-1, 1, 4, 6], [0, 3, 5, 8]],
        [[0, 2, 4, 7], [-1, 0, 1, 4], [0, 1, 3, 5]],
    ], dtype=float)
    quantiles = (0.05, 0.5, 0.9, 0.95)
    mask = np.array([[True, False, True], [True, False, True]])
    expected = np.mean([
        pinball_per_series(y, forecasts[:, :, i], q, mask).mean()
        for i, q in enumerate(quantiles)
    ])
    actual = gru.pinball_loss(torch.tensor(forecasts), torch.tensor(y), quantiles, torch.tensor(mask))
    assert actual.item() == pytest.approx(expected, abs=1e-12)


@pytest.mark.parametrize("case", ["shape", "quantile_count", "nan", "target_dtype", "mask_shape", "empty_mask"])
def test_invalid_loss_inputs_are_rejected(case):
    prediction, target = torch.zeros(2, 3, 2), torch.ones(2, 3)
    quantiles, mask = (0.5, 0.9), None
    if case == "shape":
        target = target[:, :2]
    elif case == "quantile_count":
        quantiles = (0.5,)
    elif case == "nan":
        prediction[0, 0, 0] = float("nan")
    elif case == "target_dtype":
        target = target.double()
    elif case == "mask_shape":
        mask = torch.ones(2, 3, 1, dtype=torch.bool)
    else:
        mask = torch.zeros(2, 3, dtype=torch.bool)
    with pytest.raises(ValueError):
        gru.pinball_loss(prediction, target, quantiles, mask)


def test_model_shape_gradients_and_label_exclusion(model_and_batch):
    model, batch = model_and_batch
    model.eval()
    expected = model(batch)
    assert expected.shape == (2, 4, 4)
    poisoned = {**batch, "target": torch.full((2, 4), float("nan")),
                "future_sales": torch.full((2, 4), 99999), "id": ["changed", "changed"]}
    torch.testing.assert_close(expected, model(poisoned), rtol=0, atol=0)
    loss = gru.pinball_loss(expected, batch["target"], model.cfg.quantiles)
    loss.backward()
    assert torch.isfinite(model.encoder.weight_ih_l0.grad).all()
    assert model.encoder.weight_ih_l0.grad.abs().sum() > 0
    assert model.embeddings["item_id"].weight.grad.abs().sum() > 0
    assert model.decoder[-1].weight.grad.abs().sum() > 0


def test_raw_units_clipping_and_crossing_are_preserved(model_and_batch):
    model, batch = model_and_batch
    with torch.no_grad():
        model.decoder[-1].weight.zero_()
        model.decoder[-1].bias.copy_(torch.tensor([-1.0, 2.0, 4.0, 3.0]))
    prediction = gru.predict_gru(model, batch)
    torch.testing.assert_close(prediction["raw"][0, 0], torch.tensor([-1.0, 2.0, 4.0, 3.0]))
    torch.testing.assert_close(prediction["raw"][1, 0], torch.tensor([-3.0, 6.0, 12.0, 9.0]))
    torch.testing.assert_close(prediction["clipped"][1, 0], torch.tensor([0.0, 6.0, 12.0, 9.0]))
    assert not prediction["raw"].requires_grad


def test_unknown_category_codes_and_last_partial_batch(model_and_batch):
    model, batch = model_and_batch
    for name in ("past_categorical", "future_categorical", "static_categorical"):
        batch[name].zero_()
    small = {name: value[:1] for name, value in batch.items()}
    prediction = gru.predict_gru(model, small)
    assert prediction["raw"].shape == (1, 4, 4)
    assert torch.isfinite(prediction["raw"]).all()


@pytest.mark.parametrize("case", ["missing", "horizon", "categorical_dtype", "scale_zero", "price_nan"])
def test_invalid_model_inputs_are_rejected(model_and_batch, case):
    model, batch = model_and_batch
    if case == "missing":
        del batch["past_numeric"]
    elif case == "horizon":
        batch["future_numeric"] = batch["future_numeric"][:, :2]
    elif case == "categorical_dtype":
        batch["static_categorical"] = batch["static_categorical"].float()
    elif case == "scale_zero":
        batch["scale"].zero_()
    else:
        batch["origin_price"].fill_(float("nan"))
    with pytest.raises(ValueError):
        model(batch)


def test_loss_can_decrease_on_small_synthetic_task(model_and_batch):
    model, batch = model_and_batch
    optimizer = torch.optim.Adam(model.parameters(), lr=0.01)
    initial = gru.pinball_loss(model(batch), batch["target"], model.cfg.quantiles).item()
    for _ in range(30):
        optimizer.zero_grad()
        loss = gru.pinball_loss(model(batch), batch["target"], model.cfg.quantiles)
        loss.backward()
        optimizer.step()
    final = gru.pinball_loss(model(batch), batch["target"], model.cfg.quantiles).item()
    assert final < initial / 2


@pytest.mark.parametrize("dtype", [torch.float32, torch.float64])
def test_checkpoint_retains_weights_units_schema_and_vocabulary(model_and_batch, dtype, tmp_path):
    model, batch = model_and_batch
    model.to(dtype=dtype)
    batch = {name: value.to(dtype=dtype) if value.is_floating_point() else value
             for name, value in batch.items()}
    expected = gru.predict_gru(model, batch)["raw"]
    path = tmp_path / "model.pt"
    metadata = {"stage": "synthetic-test", "full_training_completed": False}
    gru.save_gru_checkpoint(model, path, metadata)
    restored, actual_metadata = gru.load_gru_checkpoint(path)
    assert actual_metadata == metadata and restored.vocabulary == model.vocabulary
    assert restored.cfg == model.cfg
    assert next(restored.parameters()).dtype == dtype
    torch.testing.assert_close(expected, gru.predict_gru(restored, batch)["raw"], rtol=0, atol=0)
    saved = torch.load(path, weights_only=True)
    saved["input_schema"]["history"] = list(reversed(saved["input_schema"]["history"]))
    torch.save(saved, path)
    with pytest.raises(ValueError, match="schema"):
        gru.load_gru_checkpoint(path)


@pytest.mark.parametrize("kwargs", [
    {"quantiles": ()}, {"quantiles": (0.9, 0.5)}, {"quantiles": (0.5, 0.5)},
    {"quantiles": (0.0, 0.9)}, {"quantiles": (float("nan"),)},
    {"hidden_size": 0}, {"num_layers": True}, {"embedding_dim": 2.5},
    {"dropout": float("nan")}, {"dropout": 1.0},
])
def test_invalid_architecture_config(kwargs):
    with pytest.raises(ValueError):
        gru.GRUConfig(**kwargs)


def test_config_reuses_current_window_and_quantile_settings():
    cfg = gru.load_gru_config()
    assert cfg.lookback_days == cfg.horizon == 28
    assert cfg.quantiles == (0.05, 0.5, 0.9, 0.95)
    assert cfg.hidden_size == 64 and cfg.num_layers == 1


def test_architecture_check_persists_only_a_smoke_checkpoint(tmp_path):
    days = np.arange(1, 89)
    parts = []
    for name, state in (("a", "CA"), ("b", "TX")):
        parts.append(pd.DataFrame({
            "id": name, "d": [f"d_{day}" for day in days],
            "date": pd.date_range("2015-11-01", periods=len(days)),
            "sales": days % 5, "sell_price": 2.0,
            "item_id": name, "dept_id": "foods", "store_id": state, "state_id": state,
            "event_name_1": None, "event_type_1": None, "event_name_2": None, "event_type_2": None,
            "snap_CA": 1, "snap_TX": 0, "snap_WI": 0,
        }))
    long = pd.concat(parts, ignore_index=True)
    windows = WindowConfig(horizon=7, origin_stride=7, batch_size=3)
    cfg = replace(gru.GRUConfig(), horizon=7, hidden_size=8, embedding_dim=3, decoder_hidden_size=8)
    directory, info = check.run_gru_check(
        long, SplitConfig(1, 60, 74, 88, 7), windows, cfg, FeatureConfig(), tmp_path,
    )
    assert info == json.loads((directory / "run_info.json").read_text(encoding="utf-8"))
    assert (directory / "smoke_checkpoint.pt").exists()
    assert info["optimizer_steps"] == 1 and not info["full_training_completed"]
    assert info["train_batch_shape"] == [3, 7, 4]
    assert info["prediction_batch_shapes"] == [[2, 7, 4]]
    assert info["checkpoint_reload_passed"] and info["future_perturbation_passed"]
    assert not info["validation_scored"] and not info["test_evaluated"]
    assert not info["mlflow_run_created"]
