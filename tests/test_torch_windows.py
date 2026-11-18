import json
from dataclasses import replace

import numpy as np
import pandas as pd
import pytest
from pandas.testing import assert_frame_equal

from src.data.direct_features import (
    build_direct_forecast_table,
    build_direct_training_table,
)
from src.data.features import FeatureConfig
from src.data.inspect_torch_windows import dataset_digest, run_window_audit
from src.data.split import SplitConfig
from src.data.torch_windows import (
    CALENDAR_COLUMNS,
    HISTORY_COLUMNS,
    WindowConfig,
    build_prediction_windows,
    build_training_windows,
    load_window_config,
)


@pytest.fixture
def daily_data():
    """Synthetic daily series, not M5: a sells d units, b sells 10*d."""
    days = np.arange(1, 121)
    parts = []
    for name, state, scale in (("a", "CA", 1), ("b", "TX", 10)):
        parts.append(pd.DataFrame({
            "id": name, "d": [f"d_{day}" for day in days],
            "date": pd.date_range("2015-11-01", periods=len(days)),
            "sales": days * scale, "sell_price": 2 + days / 100,
            "item_id": f"item_{name}", "dept_id": "FOODS_1",
            "store_id": f"{state}_1", "state_id": state,
            "event_name_1": np.where(days == 65, "new_future_event", None),
            "event_type_1": None, "event_name_2": None, "event_type_2": None,
            "snap_CA": 1, "snap_TX": 0, "snap_WI": 0,
            "mean_live": 99999, "volume_group": 2, "live": True,
        }))
    return pd.concat(parts, ignore_index=True)


@pytest.fixture
def cfg():
    return WindowConfig(lookback_days=28, horizon=7, origin_stride=7, batch_size=3)


def assert_same_items(left, right):
    assert_frame_equal(left.keys, right.keys)
    assert dataset_digest(left) == dataset_digest(right)


def test_hand_calculated_history_scaling_targets_and_boundaries(daily_data, cfg):
    before = daily_data.copy(deep=True)
    train, vocab = build_training_windows(daily_data, 60, cfg, FeatureConfig())
    assert_frame_equal(daily_data, before)
    assert train.keys.origin_day.unique().tolist() == [32, 39, 46, 53]
    first = train[0]  # a, origin d_32: history d_5..d_32, target d_33..d_39
    assert first["id"] == "a" and first["origin_day"] == 32
    assert first["past_numeric"].shape == (28, 11)
    assert first["future_numeric"].shape == (7, 9)
    assert first["past_categorical"].shape == (28, 4)
    assert first["static_categorical"].shape == (4,)
    assert first["scale"].item() == pytest.approx(18.5)
    np.testing.assert_allclose(first["past_numeric"][:, 0], np.arange(5, 33) / 18.5)
    np.testing.assert_allclose(
        first["past_numeric"][:, 1], (2 + np.arange(5, 33) / 100) / 2.32, rtol=2e-7,
    )
    np.testing.assert_array_equal(first["target"], np.arange(33, 40))
    np.testing.assert_array_equal(first["target_days"], np.arange(33, 40))
    b = train[len(train) // 2]
    assert b["id"] == "b"
    np.testing.assert_allclose(b["past_numeric"][:, 0], first["past_numeric"][:, 0])
    np.testing.assert_array_equal(b["target"], 10 * first["target"])
    assert train.window_index().target_last_day.max() == vocab.fit_end_day == 60
    assert first["target"].dtype == np.float32
    assert first["static_categorical"].dtype == np.int64


def test_train_and_forecast_example_keys_match_existing_lightgbm(daily_data, cfg):
    train, vocab = build_training_windows(daily_data, 60, cfg, FeatureConfig())
    reference = build_direct_training_table(daily_data, 60, 7, 7, FeatureConfig())
    assert_frame_equal(train.keys, reference[["id", "origin_day"]].drop_duplicates().reset_index(drop=True))
    predict = build_prediction_windows(daily_data, 60, cfg, FeatureConfig(), vocab)
    reference = build_direct_forecast_table(daily_data, 60, 7, FeatureConfig())
    for item in (predict[i] for i in range(len(predict))):
        expected = reference.loc[reference.id.eq(item["id"]), "day"]
        np.testing.assert_array_equal(item["target_days"], expected)


def test_future_sales_prices_and_eda_never_enter_prediction(daily_data, cfg):
    _, vocab = build_training_windows(daily_data, 60, cfg, FeatureConfig())
    expected = build_prediction_windows(daily_data, 60, cfg, FeatureConfig(), vocab)
    before = daily_data.copy(deep=True)
    changed = daily_data.copy()
    future = changed.d.str.slice(2).astype(int).gt(60)
    changed.loc[future, "sales"] = -99999
    changed.loc[future, "sell_price"] = np.inf
    changed["mean_live"] = -1
    changed["volume_group"] = -1
    changed["live"] = False
    changed["first_date"] = pd.Timestamp("2099-01-01")
    actual = build_prediction_windows(changed, 60, cfg, FeatureConfig(), vocab)
    assert_same_items(expected, actual)
    assert_frame_equal(daily_data, before)
    assert all("target" not in expected[i] for i in range(len(expected)))


def test_cutoff_applied_before_validation_and_vocabulary_fit(daily_data, cfg):
    expected, vocab = build_training_windows(daily_data, 60, cfg, FeatureConfig())
    changed = daily_data.copy()
    future = changed.d.str.slice(2).astype(int).gt(60)
    changed.loc[future, "sales"] = -1
    changed.loc[future, "sell_price"] = np.inf
    changed.loc[future, "event_name_1"] = "later_event"
    actual, actual_vocab = build_training_windows(changed, 60, cfg, FeatureConfig())
    assert_same_items(expected, actual)
    assert actual_vocab == vocab
    assert "later_event" not in vocab.category_levels["event_name_1"]


def test_later_training_target_cannot_change_earlier_origin_features(daily_data, cfg):
    before, _ = build_training_windows(daily_data, 60, cfg, FeatureConfig())
    changed = daily_data.copy()
    changed.loc[changed.d.eq("d_60"), "sales"] = 99999
    after, _ = build_training_windows(changed, 60, cfg, FeatureConfig())
    for i in range(len(before)):
        expected, actual = before[i], after[i]
        for field in expected.keys() - {"target"}:
            np.testing.assert_array_equal(expected[field], actual[field])
    assert after[3]["target"][-1] == 99999


def test_unknown_future_event_uses_zero_without_refitting_categories(daily_data, cfg):
    _, vocab = build_training_windows(daily_data, 60, cfg, FeatureConfig())
    future = build_prediction_windows(daily_data, 60, cfg, FeatureConfig(), vocab)
    sample = future[0]
    assert "new_future_event" not in vocab.category_levels["event_name_1"]
    assert sample["future_categorical"][4, 0] == 0  # d_65
    assert sample["future_numeric"][4, CALENDAR_COLUMNS.index("has_event")] == 1
    assert sample["future_categorical"][0, 0] > 0  # Known 'none' category.
    with pytest.raises(ValueError, match="fitted after"):
        build_prediction_windows(daily_data, 50, cfg, FeatureConfig(), vocab)


def test_known_future_calendar_can_change_features(daily_data, cfg):
    _, vocab = build_training_windows(daily_data, 60, cfg, FeatureConfig())
    before = build_prediction_windows(daily_data, 60, cfg, FeatureConfig(), vocab)
    changed = daily_data.copy()
    changed.loc[changed.d.eq("d_65"), "snap_CA"] = 0
    after = build_prediction_windows(changed, 60, cfg, FeatureConfig(), vocab)
    assert before[0]["future_numeric"][4, CALENDAR_COLUMNS.index("snap")] == 1
    assert after[0]["future_numeric"][4, CALENDAR_COLUMNS.index("snap")] == 0
    np.testing.assert_array_equal(before[0]["past_numeric"], after[0]["past_numeric"])


def test_prelaunch_days_cannot_supply_sequence_history(daily_data, cfg):
    changed = daily_data.copy()
    changed.loc[changed.id.eq("b") & changed.d.str.slice(2).astype(int).lt(35), "sales"] = 0
    train, vocab = build_training_windows(changed, 60, cfg, FeatureConfig())
    assert set(train.keys.id) == {"a"}
    with pytest.raises(ValueError, match="Every forecast series"):
        build_prediction_windows(changed, 60, cfg, FeatureConfig(), vocab)


def test_closed_day_kept_in_sequence_and_raw_labels_but_not_local_mean(daily_data, cfg):
    train, _ = build_training_windows(daily_data, 90, cfg, FeatureConfig())
    _, vocab = build_training_windows(daily_data, 50, cfg, FeatureConfig())
    past = build_prediction_windows(daily_data, 60, cfg, FeatureConfig(), vocab)[0]
    # d_55 is Christmas, inside history d_33..d_60.
    expected_scale = np.mean([d for d in range(33, 61) if d != 55])
    assert past["scale"].item() == pytest.approx(expected_scale)
    assert past["past_numeric"][22, 0] == pytest.approx(55 / expected_scale)
    future = build_prediction_windows(daily_data, 50, cfg, FeatureConfig(), vocab)[0]
    assert not future["is_open"][4]  # d_55
    assert len(future["target_days"]) == 7
    i = train.keys.index[train.keys.id.eq("a") & train.keys.origin_day.eq(48)][0]
    assert train[i]["target"][-1] == 55  # Synthetic raw sale is deliberately nonzero.
    assert not train[i]["is_open"][-1]


def test_zero_history_scale_is_one_and_sample_arrays_are_independent(daily_data, cfg):
    changed = daily_data.copy()
    changed.loc[changed.d.str.slice(2).astype(int).between(33, 60), "sales"] = 0
    _, vocab = build_training_windows(changed, 60, cfg, FeatureConfig())
    data = build_prediction_windows(changed, 60, cfg, FeatureConfig(), vocab)
    item = data[0]
    assert item["scale"].item() == 1
    assert np.isfinite(item["past_numeric"]).all()
    item["past_numeric"][:] = -1
    item["future_numeric"][:] = -1
    item["static_categorical"][:] = -1
    assert (data[0]["past_numeric"][:, 0] == 0).all()
    assert (data[0]["future_numeric"][:, -3:] >= 0).all()
    assert (data[0]["static_categorical"] > 0).all()


@pytest.mark.parametrize("kind", ["missing_day", "duplicate_day", "missing_price", "negative_sales", "static_change"])
def test_invalid_history_or_calendar_is_rejected(daily_data, cfg, kind):
    _, vocab = build_training_windows(daily_data, 60, cfg, FeatureConfig())
    bad = daily_data.copy()
    if kind == "missing_day":
        bad = bad.loc[~(bad.id.eq("a") & bad.d.eq("d_67"))]
    elif kind == "duplicate_day":
        bad = pd.concat([bad, bad.iloc[[40]]], ignore_index=True)
    elif kind == "missing_price":
        bad.loc[bad.d.eq("d_40"), "sell_price"] = np.nan
    elif kind == "negative_sales":
        bad.loc[bad.d.eq("d_40"), "sales"] = -1
    else:
        bad.loc[bad.id.eq("a") & bad.d.eq("d_40"), "item_id"] = "other"
    with pytest.raises(ValueError):
        build_prediction_windows(bad, 60, cfg, FeatureConfig(), vocab)


def test_row_order_and_pandas_categories_do_not_change_windows(daily_data, cfg):
    expected, _ = build_training_windows(daily_data, 60, cfg, FeatureConfig())
    changed = daily_data.sample(frac=1, random_state=29).copy()
    changed["item_id"] = changed.item_id.astype("category")
    actual, _ = build_training_windows(changed, 60, cfg, FeatureConfig())
    assert_same_items(expected, actual)


@pytest.mark.parametrize("kwargs", [
    {"lookback_days": 0}, {"horizon": -1}, {"origin_stride": 1.5},
    {"batch_size": True}, {"seed": -1},
])
def test_invalid_window_config(kwargs):
    with pytest.raises(ValueError):
        WindowConfig(**kwargs)


def test_default_config_matches_existing_horizon_and_stride():
    cfg = load_window_config()
    assert cfg.lookback_days == cfg.horizon == cfg.origin_stride == 28
    assert len(HISTORY_COLUMNS) == 11 and len(CALENDAR_COLUMNS) == 9


def test_dataloader_batches_keep_order_and_no_prediction_labels(daily_data, cfg):
    torch = pytest.importorskip("torch")
    train, vocab = build_training_windows(daily_data, 60, cfg, FeatureConfig())
    batches = list(torch.utils.data.DataLoader(train, batch_size=3, shuffle=False, num_workers=0))
    assert batches[0]["past_numeric"].shape == (3, 28, 11)
    assert batches[0]["target"].shape == (3, 7)
    assert batches[-1]["target"].shape[0] == 2
    assert batches[0]["past_numeric"].dtype == torch.float32
    assert batches[0]["static_categorical"].dtype == torch.int64
    np.testing.assert_array_equal(batches[0]["target"][0].numpy(), np.arange(33, 40))
    prediction = build_prediction_windows(daily_data, 60, cfg, FeatureConfig(), vocab)
    batch = next(iter(torch.utils.data.DataLoader(prediction, batch_size=3)))
    assert "target" not in batch
    assert batch["id"] == ["a", "b"]


def test_audit_exports_new_directories_and_does_not_train_or_score(daily_data, cfg, tmp_path):
    pytest.importorskip("torch")
    split = SplitConfig(1, 60, 74, 88, 7)
    first, info = run_window_audit(daily_data, split, cfg, FeatureConfig(), tmp_path)
    second, _ = run_window_audit(daily_data, split, cfg, FeatureConfig(), tmp_path)
    assert first != second
    assert len(pd.read_csv(first / "train_windows.csv")) == 8
    assert len(pd.read_csv(first / "validation_windows.csv")) == 4
    saved = json.loads((first / "run_info.json").read_text(encoding="utf-8"))
    assert saved == info
    assert saved["train_target_days"] == 56
    assert saved["validation_target_days"] == 28
    assert saved["training_matches_lightgbm_keys"]
    assert saved["training_future_perturbation_passed"]
    assert all(row["future_perturbation_passed"] for row in saved["validation_checks"])
    assert not any(saved[name] for name in ("model_trained", "validation_scored", "test_evaluated"))
    assert "target" not in saved["prediction_batch"]
    with pytest.raises(ValueError, match="Vocabulary"):
        build_prediction_windows(daily_data, 50, replace(cfg, horizon=7), FeatureConfig(),
                                 build_training_windows(daily_data, 60, cfg, FeatureConfig())[1])
