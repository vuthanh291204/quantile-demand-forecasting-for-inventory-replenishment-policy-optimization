"""GRU encoder and direct daily quantile head; no future targets in forward.

Architecture check: python -m src.forecast.check_gru
Full training and validation early stopping belong to week 7, item 4.
"""

from __future__ import annotations

import math
import tomllib
from dataclasses import asdict, dataclass

import torch
from torch import nn

from src.data.direct_features import EVENT_FEATURES, STATIC_FEATURES
from src.data.split import REPO_ROOT
from src.data.torch_windows import (
    CALENDAR_COLUMNS,
    HISTORY_COLUMNS,
    WindowVocabulary,
    load_window_config,
)


def _quantile_levels(values):
    levels = tuple(values)
    if not levels or any(
        isinstance(q, bool) or not isinstance(q, (int, float))
        or not math.isfinite(q) or not 0 < q < 1 for q in levels
    ) or levels != tuple(sorted(set(levels))):
        raise ValueError("Quantiles must be unique, increasing and strictly between 0 and 1")
    return levels


@dataclass(frozen=True)
class GRUConfig:
    lookback_days: int = 28
    horizon: int = 28
    quantiles: tuple[float, ...] = (0.05, 0.50, 0.90, 0.95)
    hidden_size: int = 64
    num_layers: int = 1
    embedding_dim: int = 8
    decoder_hidden_size: int = 64
    dropout: float = 0.0

    def __post_init__(self):
        for name in ("lookback_days", "horizon", "hidden_size", "num_layers",
                     "embedding_dim", "decoder_hidden_size"):
            if type(getattr(self, name)) is not int or getattr(self, name) < 1:
                raise ValueError(f"{name} must be a positive integer")
        if isinstance(self.dropout, bool) or not math.isfinite(self.dropout) or not 0 <= self.dropout < 1:
            raise ValueError("dropout must be finite and in [0, 1)")
        object.__setattr__(self, "quantiles", _quantile_levels(self.quantiles))


def load_gru_config(path=REPO_ROOT / "configs" / "gru.toml"):
    with open(path, "rb") as file:
        parameters = tomllib.load(file)["model"]
    with open(REPO_ROOT / "configs" / "quantiles.toml", "rb") as file:
        quantiles = tomllib.load(file)["forecast"]["quantiles"]
    windows = load_window_config()
    return GRUConfig(lookback_days=windows.lookback_days, horizon=windows.horizon,
                     quantiles=tuple(quantiles), **parameters)


def pinball_loss(prediction, target, quantiles, mask=None):
    """Mean raw-unit pinball over B samples, H days and Q quantiles.

    Optional boolean mask has shape (B, H); excluded days do not contribute
    to the numerator or denominator. A completely empty mask is an error.
    """
    levels = _quantile_levels(quantiles)
    if prediction.ndim != 3 or prediction.shape[-1] != len(levels):
        raise ValueError("Prediction must have shape (batch, horizon, quantiles)")
    if target.shape != prediction.shape[:-1] or prediction.numel() == 0:
        raise ValueError("Target must match the prediction batch and horizon")
    if not prediction.is_floating_point() or target.dtype != prediction.dtype:
        raise ValueError("Prediction and target must have the same floating dtype")
    if target.device != prediction.device:
        raise ValueError("Prediction and target must be on the same device")
    if not torch.isfinite(prediction).all() or not torch.isfinite(target).all():
        raise ValueError("Prediction and target must be finite")
    q = prediction.new_tensor(levels)
    error = target.unsqueeze(-1) - prediction
    loss = torch.maximum(q * error, (q - 1) * error)
    if mask is not None:
        if mask.shape != target.shape or mask.dtype != torch.bool or mask.device != target.device:
            raise ValueError("Mask must be boolean and match target shape/device")
        if not mask.any():
            raise ValueError("Cannot score a mask with no observed days")
        loss = loss[mask]
    return loss.mean()


class GRUQuantileModel(nn.Module):
    """Encode past sequence, then predict every future day from known inputs.

    Outputs are RAW quantiles in daily sales units. No nonnegative or order
    constraint is imposed on the four heads. Keep raw and clipped variants.
    """

    def __init__(self, cfg: GRUConfig, vocabulary: WindowVocabulary):
        super().__init__()
        self.cfg = cfg
        self.vocabulary = vocabulary
        self.embeddings = nn.ModuleDict({
            name: nn.Embedding(len(levels) + 1, cfg.embedding_dim, padding_idx=0)
            for name, levels in vocabulary.category_levels.items()
        })
        self.encoder = nn.GRU(
            len(HISTORY_COLUMNS) + len(EVENT_FEATURES) * cfg.embedding_dim,
            cfg.hidden_size, num_layers=cfg.num_layers, batch_first=True,
            dropout=cfg.dropout if cfg.num_layers > 1 else 0.0,
        )
        # Last history state + static groups + known future calendar/events +
        # horizon fraction + log1p(history scale) + log1p(observed origin price).
        decoder_inputs = (cfg.hidden_size + len(STATIC_FEATURES) * cfg.embedding_dim
                          + len(CALENDAR_COLUMNS) + len(EVENT_FEATURES) * cfg.embedding_dim + 3)
        self.decoder = nn.Sequential(
            nn.Linear(decoder_inputs, cfg.decoder_hidden_size), nn.ReLU(),
            nn.Dropout(cfg.dropout), nn.Linear(cfg.decoder_hidden_size, len(cfg.quantiles)),
        )

    def _validate_batch(self, batch):
        required = ("past_numeric", "past_categorical", "future_numeric", "future_categorical",
                    "static_categorical", "scale", "origin_price")
        if any(name not in batch or not isinstance(batch[name], torch.Tensor) for name in required):
            raise ValueError("Missing required tensor inputs for GRU")
        past = batch["past_numeric"]
        if past.ndim != 3 or past.shape[0] == 0:
            raise ValueError("Past numeric inputs must have shape (batch, lookback, features)")
        size = past.shape[0]
        shapes = {
            "past_numeric": (size, self.cfg.lookback_days, len(HISTORY_COLUMNS)),
            "past_categorical": (size, self.cfg.lookback_days, len(EVENT_FEATURES)),
            "future_numeric": (size, self.cfg.horizon, len(CALENDAR_COLUMNS)),
            "future_categorical": (size, self.cfg.horizon, len(EVENT_FEATURES)),
            "static_categorical": (size, len(STATIC_FEATURES)),
            "scale": (size, 1), "origin_price": (size, 1),
        }
        reference = next(self.parameters())
        for name, shape in shapes.items():
            value = batch[name]
            expected_dtype = torch.int64 if "categorical" in name else reference.dtype
            if tuple(value.shape) != shape or value.dtype != expected_dtype or value.device != reference.device:
                raise ValueError(f"Invalid shape, dtype or device for {name}; expected {shape}")
            if value.is_floating_point() and not torch.isfinite(value).all():
                raise ValueError(f"Nonfinite input: {name}")
        if (batch["scale"] <= 0).any() or (batch["origin_price"] <= 0).any():
            raise ValueError("Scale and origin price must be positive")

    def _embed(self, values, columns):
        return torch.cat([self.embeddings[name](values[..., i]) for i, name in enumerate(columns)], dim=-1)

    def forward(self, batch):
        self._validate_batch(batch)
        # Only the seven allowlisted fields are read. Targets, future sales,
        # masks and row identifiers are never fed to the network.
        past = torch.cat([
            batch["past_numeric"], self._embed(batch["past_categorical"], EVENT_FEATURES),
        ], dim=-1)
        _, hidden = self.encoder(past)
        static = self._embed(batch["static_categorical"], STATIC_FEATURES)
        context = torch.cat([
            hidden[-1], static, torch.log1p(batch["scale"]), torch.log1p(batch["origin_price"]),
        ], dim=-1)
        horizon = torch.arange(1, self.cfg.horizon + 1, device=past.device, dtype=past.dtype)
        horizon = (horizon / self.cfg.horizon).view(1, -1, 1).expand(len(past), -1, -1)
        decoder_inputs = torch.cat([
            context.unsqueeze(1).expand(-1, self.cfg.horizon, -1),
            batch["future_numeric"], self._embed(batch["future_categorical"], EVENT_FEATURES), horizon,
        ], dim=-1)
        normalized_raw = self.decoder(decoder_inputs)
        return normalized_raw * batch["scale"].unsqueeze(-1)


@torch.no_grad()
def predict_gru(model, batch):
    """Use eval mode; retain independent raw heads and their clipped values."""
    model.eval()
    raw = model(batch)
    if not torch.isfinite(raw).all():
        raise ValueError("GRU produced nonfinite quantiles")
    return {"raw": raw, "clipped": raw.clamp_min(0)}


def input_schema():
    return {"history": list(HISTORY_COLUMNS), "calendar": list(CALENDAR_COLUMNS),
            "events": list(EVENT_FEATURES), "static": list(STATIC_FEATURES)}


def save_gru_checkpoint(model, path, metadata):
    """Save tensors and plain metadata; the vocabulary belongs to these weights."""
    torch.save({
        "schema_version": 1, "model_config": asdict(model.cfg),
        "vocabulary": asdict(model.vocabulary), "input_schema": input_schema(),
        "state_dict": model.state_dict(), "metadata": metadata,
    }, path)


def load_gru_checkpoint(path, device="cpu"):
    saved = torch.load(path, map_location=device, weights_only=True)
    if saved.get("schema_version") != 1 or saved.get("input_schema") != input_schema():
        raise ValueError("Checkpoint input schema/version does not match this implementation")
    model = GRUQuantileModel(
        GRUConfig(**saved["model_config"]), WindowVocabulary(**saved["vocabulary"]),
    ).to(device=device, dtype=saved["state_dict"]["encoder.weight_ih_l0"].dtype)
    model.load_state_dict(saved["state_dict"], strict=True)
    model.eval()
    return model, saved["metadata"]
