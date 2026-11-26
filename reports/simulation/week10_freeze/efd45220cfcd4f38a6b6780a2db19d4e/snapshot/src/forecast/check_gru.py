"""Week 7 item 3: one train-batch optimizer step and unscored inference.

Run: python -m src.forecast.check_gru
The saved checkpoint is an architecture smoke check, not a trained candidate.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import asdict
from importlib.metadata import version
from pathlib import Path
from uuid import uuid4

import numpy as np
import pandas as pd
import torch
from torch.utils.data import DataLoader

from src.data.features import load_feature_config
from src.data.split import LONG_PATH, REPO_ROOT, load_config
from src.data.torch_windows import (
    build_prediction_windows,
    build_training_windows,
    load_window_config,
)
from src.forecast.gru_model import (
    GRUQuantileModel,
    input_schema,
    load_gru_checkpoint,
    load_gru_config,
    pinball_loss,
    predict_gru,
    save_gru_checkpoint,
)


def run_gru_check(long, split, windows, cfg, feature_cfg, output_root, source=None):
    if (cfg.lookback_days, cfg.horizon) != (windows.lookback_days, windows.horizon):
        raise ValueError("GRU input sizes must match the window configuration")
    if cfg.horizon != split.horizon or split.train_end + cfg.horizon > split.valid_end:
        raise ValueError("Architecture check must stay within the first validation window")
    torch.manual_seed(windows.seed)
    train, vocabulary = build_training_windows(long, split.train_end, windows, feature_cfg)
    batch = next(iter(DataLoader(
        train, batch_size=windows.batch_size, shuffle=True, num_workers=0,
        generator=torch.Generator().manual_seed(windows.seed),
    )))
    model = GRUQuantileModel(cfg, vocabulary)
    optimizer = torch.optim.Adam(model.parameters(), lr=0.001)
    model.train()
    optimizer.zero_grad()
    before = model(batch)
    loss = pinball_loss(before, batch["target"], cfg.quantiles)
    loss.backward()
    gradients = [p.grad.detach() for p in model.parameters() if p.grad is not None]
    if not gradients or not all(torch.isfinite(g).all() for g in gradients):
        raise AssertionError("Missing or nonfinite gradients")
    gradient_norm = torch.stack([g.norm() for g in gradients]).norm().item()
    if gradient_norm <= 0:
        raise AssertionError("Architecture check has no nonzero gradients")
    old_weight = model.decoder[-1].weight.detach().clone()
    optimizer.step()  # Exactly ONE update on train data. This is not a full fit.
    if torch.equal(old_weight, model.decoder[-1].weight):
        raise AssertionError("Optimizer did not update the quantile head")
    after = predict_gru(model, batch)["raw"]
    after_loss = pinball_loss(after, batch["target"], cfg.quantiles).item()

    future = build_prediction_windows(long, split.train_end, windows, feature_cfg, vocabulary)
    future_batches = list(DataLoader(future, batch_size=windows.batch_size, shuffle=False, num_workers=0))
    shapes = []
    for inputs in future_batches:
        if "target" in inputs:
            raise AssertionError("Forecast inputs contain a target")
        prediction = predict_gru(model, inputs)
        shapes.append(list(prediction["raw"].shape))
        if (prediction["clipped"] < 0).any():
            raise AssertionError("Clipped forecast is negative")
    # End-to-end check: poisonous held-out values must not change predictions.
    changed = long.copy(deep=True)
    mask = changed["d"].str.slice(2).astype(int).gt(split.train_end)
    changed.loc[mask, "sales"] = -999
    changed.loc[mask, "sell_price"] = np.inf
    changed_future = build_prediction_windows(changed, split.train_end, windows, feature_cfg, vocabulary)
    changed_batches = DataLoader(changed_future, batch_size=windows.batch_size, shuffle=False, num_workers=0)
    for expected, actual in zip(future_batches, changed_batches, strict=True):
        torch.testing.assert_close(
            predict_gru(model, expected)["raw"], predict_gru(model, actual)["raw"], rtol=0, atol=0,
        )

    directory = Path(output_root) / uuid4().hex
    directory.mkdir(parents=True, exist_ok=False)
    checkpoint_metadata = {"stage": "architecture_smoke", "optimizer_steps": 1,
                           "full_training_completed": False, "fit_end_day": split.train_end}
    checkpoint = directory / "smoke_checkpoint.pt"
    save_gru_checkpoint(model, checkpoint, checkpoint_metadata)
    restored, restored_metadata = load_gru_checkpoint(checkpoint)
    if restored_metadata != checkpoint_metadata:
        raise AssertionError("Checkpoint metadata changed")
    for inputs in future_batches:
        torch.testing.assert_close(
            predict_gru(model, inputs)["raw"], predict_gru(restored, inputs)["raw"], rtol=0, atol=0,
        )
    info = {
        "schema_version": 1, **checkpoint_metadata, "source": source,
        "model_config": asdict(cfg), "windows": asdict(windows), "split": asdict(split),
        "features": asdict(feature_cfg), "input_schema": input_schema(),
        "parameter_count": sum(p.numel() for p in model.parameters()),
        "train_batch_shape": list(before.shape), "prediction_batch_shapes": shapes,
        "train_batch_samples": len(batch["target"]), "prediction_samples": len(future),
        "train_batch_pinball_before_step": loss.item(),
        "train_batch_pinball_after_step": after_loss, "gradient_l2_norm": gradient_norm,
        "gradient_check_passed": True, "parameter_update_passed": True,
        "future_perturbation_passed": True, "checkpoint_reload_passed": True,
        "checkpoint_sha256": hashlib.sha256(checkpoint.read_bytes()).hexdigest(),
        "output_units": "raw daily sales", "clipping": "max(raw, 0); no quantile sorting",
        "validation_scored": False, "test_evaluated": False, "mlflow_run_created": False,
        "libraries": {name: version(name) for name in ("torch", "numpy", "pandas")},
        "code_sha256": {
            name: hashlib.sha256((REPO_ROOT / name).read_bytes()).hexdigest()
            for name in (
                "src/forecast/gru_model.py", "src/forecast/check_gru.py",
                "src/data/torch_windows.py", "src/data/direct_features.py", "src/data/features.py",
                "src/data/split.py", "configs/gru.toml", "configs/torch_windows.toml",
                "configs/quantiles.toml", "configs/features.toml", "configs/split.toml",
            )
        },
    }
    payload = json.dumps(info, indent=2, ensure_ascii=False)
    (directory / "run_info.json").write_text(payload, encoding="utf-8")
    print(f"Model: GRU; quantiles: {cfg.quantiles}; parameters: {info['parameter_count']}")
    print(f"Train output: {tuple(before.shape)}; prediction batches: {shapes}")
    print(f"ONE train-batch update: pinball {loss.item():.8f} -> {after_loss:.8f}")
    print(f"Finite nonzero gradients: PASS; norm={gradient_norm:.8f}")
    print("Parameter update: PASS; future perturbation: PASS; checkpoint reload: PASS")
    print("Full training: false; validation/test scored: false; MLflow run created: false")
    print("Saved architecture check:", directory)
    return directory, json.loads(payload)


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    torch.set_num_threads(4)
    run_gru_check(
        pd.read_parquet(LONG_PATH), load_config(), load_window_config(), load_gru_config(),
        load_feature_config(), REPO_ROOT / "reports" / "pytorch" / "architecture_smoke",
        source={"path": str(LONG_PATH), "sha256": hashlib.sha256(LONG_PATH.read_bytes()).hexdigest()},
    )


if __name__ == "__main__":
    main()
