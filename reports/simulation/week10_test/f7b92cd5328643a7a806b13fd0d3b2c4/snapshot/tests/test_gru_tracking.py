import importlib
import json
import shutil
from pathlib import Path

import mlflow
import pandas as pd
import pytest

from src.data.split import REPO_ROOT
from src.tracking import TrackingConfig, configure_tracking

pytest.importorskip("torch")
logger = importlib.import_module("src.forecast.log_gru")
gru = importlib.import_module("src.forecast.gru_model")
trainer = importlib.import_module("src.forecast.train_gru")
SOURCE = REPO_ROOT / "reports" / "pytorch" / "training_first_window" / "0b35bc95916a47cbbd179cfc0ed20738"


@pytest.fixture
def source(tmp_path):
    return Path(shutil.copytree(SOURCE, tmp_path / "source"))


@pytest.fixture
def store(tmp_path):
    previous = mlflow.get_tracking_uri()
    yield TrackingConfig("test-gru-import", tmp_path / "mlruns")
    mlflow.set_tracking_uri(previous)


def write_info(source, info):
    (source / "run_info.json").write_text(json.dumps(info), encoding="utf-8")


def test_default_config_pins_student_run_in_separate_experiment():
    cfg, source_id = logger.load_import_settings()
    assert cfg.experiment_name == "week7-pytorch-forecasting"
    assert source_id == SOURCE.name
    assert cfg.tracking_uri.endswith("/mlruns/mlflow.db")


def test_validate_training_source_keeps_original_metrics_and_archived_files():
    info, history, scores, files = logger.validate_training_source(SOURCE)
    assert info["best_epoch"] == 25 and info["stopped_epoch"] == 30
    assert info["fit_seconds"] == pytest.approx(71.06262910000078)
    assert len(history) == 30 and len(scores) == 594 and len(files) == 24
    assert "snapshot/src/forecast/train_gru.py" in files


def test_tracking_persists_curves_artifacts_and_distinct_runs_without_training(store, tmp_path, monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("Import must not fit, infer or read demand labels")
    monkeypatch.setattr(trainer, "fit_gru", forbidden)
    monkeypatch.setattr(gru.GRUQuantileModel, "forward", forbidden)
    monkeypatch.setattr(pd, "read_parquet", forbidden)
    before = {p.relative_to(SOURCE).as_posix(): logger._sha(p) for p in SOURCE.rglob("*") if p.is_file()}
    first, path = logger.record_training_run(SOURCE, store, tmp_path / "receipts")
    second, _ = logger.record_training_run(SOURCE, store, tmp_path / "receipts")
    assert first != second
    client, _ = configure_tracking(store)
    saved = client.get_run(first)
    assert saved.info.status == "FINISHED"
    assert saved.data.tags["source_training_run_id"] == SOURCE.name
    assert saved.data.tags["trained_in_this_command"] == "false"
    assert saved.data.tags["retrospective_import"] == "true"
    assert saved.data.tags["test_evaluated"] == "false"
    assert saved.data.tags["selection_is_independent_evaluation"] == "false"
    assert saved.data.params["model.hidden_size"] == "64"
    assert saved.data.params["training.max_epochs"] == "30"
    assert saved.data.metrics["best_epoch"] == 25
    assert saved.data.metrics["source_fit_seconds"] == pytest.approx(71.06262910000078)
    assert saved.data.metrics["selection_clipped_pinball"] == pytest.approx(0.38598380748500005)
    curve = sorted(client.get_metric_history(first, "epoch_validation_clipped_pinball"), key=lambda m: m.step)
    assert [m.step for m in curve] == list(range(1, 31))
    history = pd.read_csv(SOURCE / "history.csv")
    assert [m.value for m in curve] == history.validation_clipped_pinball.tolist()
    receipt = json.loads(path.read_text(encoding="utf-8"))
    assert receipt["epochs_verified"] == 30 and receipt["source_files_verified"] == 24
    assert receipt["persistence_verified"] and not receipt["training_rerun"]
    checkpoint = Path(client.download_artifacts(first, "source/model/best_checkpoint.pt", str(tmp_path)))
    assert logger._sha(checkpoint) == logger._sha(SOURCE / "best_checkpoint.pt")
    assert {p.relative_to(SOURCE).as_posix(): logger._sha(p) for p in SOURCE.rglob("*") if p.is_file()} == before


@pytest.mark.parametrize("problem", [
    "running", "test_used", "smoke", "artifact_changed", "snapshot_changed", "escape", "missing_manifest",
])
def test_invalid_source_is_rejected_before_creating_store(source, store, tmp_path, problem):
    info = json.loads((source / "run_info.json").read_text(encoding="utf-8"))
    if problem == "running":
        info["status"] = "RUNNING"
    elif problem == "test_used":
        info["test_evaluated"] = True
    elif problem == "smoke":
        info["full_training_completed"] = False
    elif problem == "artifact_changed":
        with (source / "history.csv").open("ab") as file:
            file.write(b"\n")
    elif problem == "snapshot_changed":
        with (source / "snapshot" / "configs" / "gru.toml").open("ab") as file:
            file.write(b"\n")
    elif problem == "escape":
        info["snapshot_sha256"]["../outside"] = "0" * 64
    else:
        del info["artifact_sha256"]["best_checkpoint.pt"]
    write_info(source, info)
    with pytest.raises(ValueError):
        logger.record_training_run(source, store, tmp_path / "receipts")
    assert not store.storage_dir.exists()


@pytest.mark.parametrize("problem", ["wrong_epoch", "wrong_counter", "wrong_score", "missing_forecast", "wrong_scores"])
def test_structural_audit_rejects_inconsistency_even_after_rehash(source, problem):
    info = json.loads((source / "run_info.json").read_text(encoding="utf-8"))
    if problem == "wrong_epoch":
        info["best_epoch"] = 30
    elif problem == "wrong_score":
        info["best_validation_pinball"] = 0.001
    elif problem == "wrong_counter":
        history = pd.read_csv(source / "history.csv")
        history.loc[29, "epochs_without_improvement"] = 0
        history.to_csv(source / "history.csv", index=False)
    elif problem == "missing_forecast":
        forecasts = pd.read_csv(source / "forecasts_valid_first_window.csv")
        forecasts.iloc[1:].to_csv(source / "forecasts_valid_first_window.csv", index=False)
    else:
        scores = pd.read_csv(source / "selection_per_series.csv")
        scores.loc[0, "pinball_mean"] += 1
        scores.to_csv(source / "selection_per_series.csv", index=False)
    for name in info["artifact_sha256"]:
        info["artifact_sha256"][name] = logger._sha(source / name)
    write_info(source, info)
    with pytest.raises(ValueError):
        logger.validate_training_source(source)


def test_persistence_failure_marks_only_the_new_import_failed(store, tmp_path, monkeypatch):
    from mlflow.tracking import MlflowClient
    original = MlflowClient.get_metric_history
    def missing_curve(self, run_id, key):
        if key == "epoch_train_raw_pinball":
            return []
        return original(self, run_id, key)
    monkeypatch.setattr(MlflowClient, "get_metric_history", missing_curve)
    with pytest.raises(RuntimeError, match="history differs"):
        logger.record_training_run(SOURCE, store, tmp_path / "receipts")
    client, experiment_id = configure_tracking(store)
    runs = client.search_runs([experiment_id])
    assert len(runs) == 1 and runs[0].info.status == "FAILED"
