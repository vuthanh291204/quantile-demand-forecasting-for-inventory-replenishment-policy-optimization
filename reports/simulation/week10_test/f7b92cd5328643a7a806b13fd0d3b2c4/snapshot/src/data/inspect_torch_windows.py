"""Audit window data on train/validation only; no model fitting or scoring.

Run: python -m src.data.inspect_torch_windows
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
from dataclasses import asdict
from importlib.metadata import version
from pathlib import Path
from uuid import uuid4

import numpy as np
import pandas as pd
from pandas.testing import assert_frame_equal

from src.data.direct_features import (
    EVENT_FEATURES,
    STATIC_FEATURES,
    build_direct_training_table,
)
from src.data.features import load_feature_config
from src.data.split import LONG_PATH, REPO_ROOT, load_config
from src.data.torch_windows import (
    CALENDAR_COLUMNS,
    HISTORY_COLUMNS,
    build_prediction_windows,
    build_training_windows,
    load_window_config,
)


def dataset_digest(dataset):
    """Hash every sample/field, including labels if this is a training dataset."""
    digest = hashlib.sha256()
    for index in range(len(dataset)):
        for name, value in sorted(dataset[index].items()):
            digest.update(name.encode())
            if isinstance(value, str):
                digest.update(json.dumps(value).encode())
            else:
                array = np.ascontiguousarray(value)
                digest.update(str((array.dtype.str, array.shape)).encode())
                digest.update(array.tobytes())
    return digest.hexdigest()


def _poison_future(long, origin):
    changed = long.copy(deep=True)
    future = changed["d"].str.slice(2).astype(int).gt(origin)
    changed.loc[future, "sales"] = -999
    changed.loc[future, "sell_price"] = np.inf
    return changed


def _batch_shapes(dataset, cfg, *, shuffle):
    import torch
    from torch.utils.data import DataLoader

    batch = next(iter(DataLoader(
        dataset, batch_size=cfg.batch_size, shuffle=shuffle, num_workers=0,
        generator=torch.Generator().manual_seed(cfg.seed),
    )))
    return {
        name: {"shape": list(value.shape), "dtype": str(value.dtype)}
        for name, value in batch.items() if isinstance(value, torch.Tensor)
    }


def run_window_audit(long, split, cfg, feature_cfg, output_root, source=None):
    if cfg.horizon != split.horizon:
        raise ValueError("Window horizon must match the time-split horizon")
    train, vocabulary = build_training_windows(long, split.train_end, cfg, feature_cfg)
    # Independently compare complete example keys with the existing daily
    # LightGBM table, rather than assuming equal counts mean equal samples.
    reference = build_direct_training_table(
        long, split.train_end, cfg.horizon, cfg.origin_stride, feature_cfg,
    )[["id", "origin_day"]].drop_duplicates().reset_index(drop=True)
    assert_frame_equal(train.keys, reference)
    print(f"Train windows: {len(train)}; series: {train.keys['id'].nunique()}", flush=True)
    print(f"Train labels end: d_{train.window_index()['target_last_day'].max()}", flush=True)
    signature = dataset_digest(train)
    changed, changed_vocabulary = build_training_windows(
        _poison_future(long, split.train_end), split.train_end, cfg, feature_cfg,
    )
    if vocabulary != changed_vocabulary or signature != dataset_digest(changed):
        raise AssertionError("Data after the fitting cutoff changed training windows")
    del changed
    train_shapes = _batch_shapes(train, cfg, shuffle=True)
    forecast_indices, checks, prediction_shapes = [], [], None
    ids = sorted(long["id"].unique())
    for origin in range(split.train_end, split.valid_end, cfg.horizon):
        if origin + cfg.horizon > split.valid_end:
            raise ValueError("A validation window would extend into test")
        prediction = build_prediction_windows(long, origin, cfg, feature_cfg, vocabulary)
        changed = build_prediction_windows(
            _poison_future(long, origin), origin, cfg, feature_cfg, vocabulary,
        )
        expected_keys = pd.DataFrame({"id": ids, "origin_day": origin})
        assert_frame_equal(prediction.keys, expected_keys)
        if dataset_digest(prediction) != dataset_digest(changed):
            raise AssertionError(f"Future sales/prices leaked at d_{origin}")
        if "target" in prediction[0]:
            raise AssertionError("Prediction dataset exposes held-out labels")
        forecast_indices.append(prediction.window_index())
        checks.append({"origin_day": origin, "n_series": len(prediction),
                       "future_perturbation_passed": True, "target_exposed": False})
        if prediction_shapes is None:
            prediction_shapes = _batch_shapes(prediction, cfg, shuffle=False)
        print(f"d_{origin}: {len(prediction)} forecast windows; future perturbation PASS", flush=True)
        del changed, prediction

    forecast_index = pd.concat(forecast_indices, ignore_index=True)
    directory = Path(output_root) / uuid4().hex
    directory.mkdir(parents=True, exist_ok=False)
    train.window_index().to_csv(directory / "train_windows.csv", index=False)
    forecast_index.to_csv(directory / "validation_windows.csv", index=False)
    (directory / "vocabulary.json").write_text(
        json.dumps(asdict(vocabulary), indent=2, ensure_ascii=False), encoding="utf-8",
    )
    info = {
        "schema_version": 1, "stage": "window_data_audit", "source": source,
        "split": asdict(split), "window_config": asdict(cfg), "features": asdict(feature_cfg),
        "train_windows": len(train), "train_series": train.keys["id"].nunique(),
        "train_origins": sorted(map(int, train.keys["origin_day"].unique())),
        "train_target_days": len(train) * cfg.horizon,
        "validation_windows": len(forecast_index),
        "validation_target_days": len(forecast_index) * cfg.horizon,
        "training_matches_lightgbm_keys": True, "training_future_perturbation_passed": True,
        "training_dataset_sha256": signature, "validation_checks": checks,
        "train_batch": train_shapes, "prediction_batch": prediction_shapes,
        "history_columns": list(HISTORY_COLUMNS), "calendar_columns": list(CALENDAR_COLUMNS),
        "event_columns": list(EVENT_FEATURES), "static_columns": list(STATIC_FEATURES),
        "scaling": "sales / max(mean of open-day sales in origin lookback, 1); price / origin price",
        "target_units": "raw daily sales; no scaling; closed days retained",
        "calendar_known_ahead": "assumption", "unknown_category_code": 0,
        "audit_vocabulary_fit_end_day": vocabulary.fit_end_day,
        "vocabulary_note": "First-cutoff vocabulary reused to audit inputs; refit with each model later",
        "model_trained": False, "validation_scored": False, "test_evaluated": False,
        "python": platform.python_version(),
        "libraries": {name: version(name) for name in ("numpy", "pandas", "torch")},
        "code_sha256": {
            name: hashlib.sha256((REPO_ROOT / name).read_bytes()).hexdigest()
            for name in (
                "src/data/torch_windows.py", "src/data/inspect_torch_windows.py",
                "src/data/direct_features.py", "src/data/features.py", "src/data/split.py",
                "configs/torch_windows.toml", "configs/features.toml", "configs/split.toml",
            )
        },
    }
    payload = json.dumps(info, indent=2, ensure_ascii=False)
    (directory / "run_info.json").write_text(payload, encoding="utf-8")
    info = json.loads(payload)
    print("History batch:", train_shapes["past_numeric"])
    print("Target batch:", train_shapes["target"])
    print("Training keys match LightGBM: PASS; training future perturbation: PASS")
    print(f"Validation windows: {len(forecast_index)}; target days: {len(forecast_index) * cfg.horizon}")
    print("Model trained: false; validation/test scored: false; MLflow run created: false")
    print("Saved audit:", directory)
    return directory, info


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    long = pd.read_parquet(LONG_PATH)
    subset_path = REPO_ROOT / "configs" / "subset_ids.csv"
    ids = pd.read_csv(subset_path)["id"]
    if ids.duplicated().any() or set(long["id"]) != set(ids):
        raise ValueError("Input series do not match configs/subset_ids.csv")
    run_window_audit(
        long, load_config(), load_window_config(), load_feature_config(),
        REPO_ROOT / "reports" / "pytorch" / "window_data",
        source={"path": str(LONG_PATH),
                "sha256": hashlib.sha256(LONG_PATH.read_bytes()).hexdigest(),
                "subset_sha256": hashlib.sha256(subset_path.read_bytes()).hexdigest()},
    )


if __name__ == "__main__":
    main()
