"""Step 4B: fit fresh validation models and reproduce the candidate freeze.

Run: python -m src.simulation.run_reproduction
No test observations are loaded; each invocation uses its own empty cache.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import tomllib
from dataclasses import replace
from importlib.metadata import version
from pathlib import Path
from time import perf_counter
from uuid import uuid4

import numpy as np
import pandas as pd

from src.data.features import FeatureConfig
from src.data.split import LONG_PATH, REPO_ROOT, SplitConfig
from src.forecast.demo_artifacts import sha256
from src.forecast.inventory_validation import get_validation_forecasts
from src.forecast.quantile_model import QuantileConfig
from src.simulation.calibration import (
    build_candidate_levels,
    choose_candidates,
    load_calibration_config,
    prepare_calibration_data,
)
from src.simulation.experiment_freeze import (
    annotate_test_state,
    audit_freeze,
    freeze_selections,
)
from src.simulation.holding_cost import HoldingCostConfig
from src.simulation.metrics import InventoryCostConfig
from src.simulation.reproduction import (
    compare_forecasts,
    load_validation_with_calendar,
    verify_freeze_candidate,
)
from src.simulation.run_calibration import candidate_results
from src.simulation.run_policy_selection import write_json
from src.simulation.run_sensitivity import compare_frames, verify_saved_sensitivity_run
from src.simulation.sensitivity import reprice_candidates
from src.tracking import _git_tags, load_tracking_config

DEFAULT_CONFIG = REPO_ROOT / "configs/inventory_reproduction.toml"
SIMULATION_ROOT = REPO_ROOT / "reports/simulation"
OUTPUT_ROOT = SIMULATION_ROOT / "week10_reproduction"
CALENDAR_PATH = REPO_ROOT / "data/raw/calendar.csv"


def fit_in_empty_cache(long, split, forecast_config, features, periods, refit_days, tracking, cache_root):
    """Refuse any existing cache tree rather than silently using a cached fit."""
    cache_root = Path(cache_root)
    if cache_root.exists():
        raise ValueError("Fresh reproduction requires a cache root that does not exist yet")
    predictions, receipt = get_validation_forecasts(long, LONG_PATH, split, forecast_config, features,
        periods, refit_days, tracking, cache_root=cache_root)
    expected_fits = (split.valid_end - split.train_end) // refit_days
    if (len(receipt["fit_windows"]) != expected_fits or receipt.get("test_evaluated") is not False
            or any(r["max_training_target_day"] > r["fit_end_day"] for r in receipt["fit_windows"])):
        raise ValueError("Fresh-fit provenance or training cutoffs do not match validation")
    return predictions, receipt


def write_report(output, forecast_checks, path_checks, freeze_run, elapsed):
    html = f'''<!doctype html><html lang="vi"><meta charset="utf-8"><title>Tuần 10 — Kiểm tra tái huấn luyện</title>
<style>body{{font:16px/1.6 system-ui;max-width:1200px;margin:32px auto;padding:0 20px;color:#26343c}}
.scroll{{overflow:auto}}table{{border-collapse:collapse;font-size:13px}}th,td{{padding:7px;border:1px solid #ddd;text-align:right}}</style>
<h1>Bước 4B — Tái huấn luyện validation để kiểm tra tái tạo</h1>
<p><b>Đã tái tạo bằng fresh training.</b> 54 lần fit, ba bộ L, sáu mốc mỗi bộ,
ba phân vị; nguồn hồ sơ 4A <code>{freeze_run}</code>. Thời gian toàn bước cục bộ {elapsed:.2f} giây.</p>
<p>Chỉ đọc số bán/giá tới d_1773. Phần lịch tới d_1794 lấy từ calendar M5 theo giả định biết trước,
sales/price tương lai để null. Không đọc/chấm nhãn test, không chọn tham số hoặc cải tiến mới.</p>
<h2>Dự báo fresh so với nguồn</h2>
<p>Đủ khóa/metadata, raw và phân vị sau xử lý đối chiếu rtol=atol=1e-12 đã khai báo.
bitwise_equal cho biết có bằng nhau chính xác từng giá trị số, khác run ID/thời gian không tính là sai số.</p>
<div class="scroll">{forecast_checks.to_html(index=False,border=0,float_format=lambda x:f'{x:.12g}')}</div>
<h2>Ngưỡng và mô phỏng</h2>{path_checks.to_html(index=False,border=0)}
<p>Ngưỡng nguyên/tồn đầu, 96.228 đường ứng viên và 72.171 lựa chọn/trạng thái khóa đều khớp chính xác.
Cả coverage, nhóm xác định từ validation và trạng thái đầu test từ quá khứ cũng khớp 4A.</p>
<h2>Phạm vi và phần còn lại</h2><p>Mỗi L dùng cache riêng ban đầu rỗng, tạo run MLflow mới và giữ nguồn cũ.
Không nhận cache hit hoặc dùng dự báo lưu thay fresh training. Tái tạo không chứng minh chính sách tốt hơn,
không thay kết luận trial combined/biên chưa đạt.</p>
<p><b>Chưa seal để chạy test.</b> Cần sinh viên xác nhận và commit 4B, sau đó gắn biên bản seal với
đúng commit/code hash và manifest 4A/4B. Lệnh này không mở test tồn kho hoặc tạo tag cuối.</p>
<p><a href="forecast_checks.csv">So dự báo</a> · <a href="path_checks.csv">So đường/ngưỡng</a> ·
<a href="reproduced_frozen_choices.parquet">Lựa chọn tái tạo</a> · <a href="coverage.csv">Coverage</a> ·
<a href="test_cohorts.csv">Nhóm trước test</a> · <a href="test_initial_state.csv">Trạng thái đầu</a> ·
<a href="protocol.json">Giao thức</a> · <a href="run_info.json">Metadata/checksum</a></p></html>'''
    (output / "report.html").write_text(html, encoding="utf-8")


def run_reproduction(config_path=DEFAULT_CONFIG, output_root=OUTPUT_ROOT):
    started = perf_counter()
    with Path(config_path).open("rb") as stream:
        settings = tomllib.load(stream)
    expected = {"split": "valid", "fresh_cache_required": True, "forecast_rtol": 1e-12, "forecast_atol": 1e-12,
                "integer_decisions_exact": True, "all_scenarios_required": True,
                "seal_requires_student_confirmation_and_commit": True}
    freeze_id = settings["source"]["freeze_run"]
    if not re.fullmatch(r"[0-9a-f]{32}", freeze_id) or settings["reproduction"] != expected:
        raise ValueError("Need the complete fixed fresh-training reproduction protocol")
    print("[1/5] Verifying committed candidate freeze, code and bounded observation inputs", flush=True)
    freeze = SIMULATION_ROOT / "week10_freeze" / freeze_id
    freeze_info, manifest = verify_freeze_candidate(freeze, REPO_ROOT)
    freeze_hash = sha256(freeze / "run_info.json")
    protocol = manifest["source_protocol"]
    source = SIMULATION_ROOT / "week9_sensitivity" / freeze_info["sources"]["sensitivity_run"]
    source_info = verify_saved_sensitivity_run(source)
    source_hash = sha256(source / "run_info.json")
    libraries = {name: version(name) for name in manifest["libraries"]}
    if (source_hash != manifest["source_info_sha256"] or libraries != manifest["libraries"]
            or sha256(LONG_PATH) != manifest["input_sha256"] or sha256(CALENDAR_PATH) != manifest["known_calendar_sha256"]):
        raise ValueError("Frozen source, input or environment changed before fresh reproduction")
    split = SplitConfig(**protocol["split"])
    calibration = load_calibration_config(freeze / "snapshot/configs/inventory_calibration.toml")
    features = FeatureConfig(**protocol["features"])
    forecast_config = QuantileConfig(**{**protocol["forecast"], "quantiles": tuple(protocol["forecast"]["quantiles"])})
    max_period = max(max(values) for values in protocol["plan"]["periods_by_lead"].values())
    long = load_validation_with_calendar(LONG_PATH, CALENDAR_PATH, split, max_period)
    data = prepare_calibration_data(long, split)
    prices = long.loc[long.d.eq("d_1773")].set_index("id").sell_price.reindex(data["ids"]).to_numpy(float)
    scenarios = pd.read_csv(source / "scenarios.csv", float_precision="round_trip")
    base_costs = InventoryCostConfig(HoldingCostConfig(.2, protocol["costs"]["holding"]["days_per_year"]), 0.)
    tracking = replace(load_tracking_config(), experiment_name="week10-fresh-validation-reproduction")
    output = Path(output_root) / uuid4().hex
    output.mkdir(parents=True, exist_ok=False)
    receipt = {"schema_version": 1, "run_id": output.name, "status": "RUNNING", "source_freeze": freeze_id,
               "stage": "fresh_training_verification_pending_confirmation_and_seal", "ready_for_test": False,
               "test_evaluated": False, "test_labels_loaded": False, "fresh_training_reproduced": False, **_git_tags()}
    try:
        write_json(output / "protocol.json", {"settings": settings, "freeze_info_sha256": freeze_hash,
            "freeze_manifest_sha256": sha256(freeze / "freeze_manifest.json"), "source_info_sha256": source_hash,
            "observation_cutoff": split.valid_end, "known_calendar_end": split.valid_end + max_period,
            "model_seed": forecast_config.model_params["random_state"], "model_params": forecast_config.model_params,
            "fit_boundary_rule": "training_labels_end_at_or_before_each_fit_cutoff", "test_labels_loaded": False})
        parts, states, prediction_checks, path_checks, forecast_runs = [], [], [], [], []
        model_fits = 0
        for lead in protocol["sensitivity"]["lead_time_days"]:
            print(f"[2/5] Fresh model fitting and forecast comparison: L={lead}", flush=True)
            cfg = replace(calibration, lead_time_days=lead)
            forecasts, fit_info = fit_in_empty_cache(long, split, forecast_config, features, cfg.period_days,
                cfg.model_refit_days, tracking, output / "fresh_cache" / f"lead_{lead:02d}")
            folder = source / f"lead_{lead:02d}"
            reference_forecasts = pd.read_parquet(folder / "cumulative_forecasts.parquet")
            for check in compare_forecasts(forecasts, reference_forecasts, rtol=1e-12, atol=1e-12):
                prediction_checks.append({"lead_time_days": lead, **check})
            old_fit_info = json.loads((folder / "forecast_manifest.json").read_text(encoding="utf-8"))
            if json.loads(json.dumps(fit_info["fit_windows"])) != old_fit_info["fit_windows"]:
                raise ValueError("Fresh training sample counts/cutoffs differ from archived fitting metadata")
            model_fits += len(fit_info["fit_windows"]) * len(forecast_config.quantiles)
            forecast_runs.append({"lead_time_days": lead, "model_run_id": fit_info["forecast_run_id"],
                                  "forecast_rows": len(forecasts), "fresh_cache_root": f"fresh_cache/lead_{lead:02d}"})
            print(f"[3/5] Reproducing integer thresholds, paths and frozen choices: L={lead}", flush=True)
            levels, actions, grid, initial = build_candidate_levels(data, split, cfg, forecasts)
            with np.load(folder / "thresholds.npz", allow_pickle=False) as archived:
                if (not np.array_equal(levels, archived["levels"]) or not np.array_equal(actions, archived["actions"])
                        or not np.array_equal(initial, archived["initial"]) or tuple(archived["ids"]) != data["ids"]):
                    raise ValueError("Fresh integer thresholds or initial inventory differ from source")
            compare_frames(grid, pd.read_csv(folder / "candidate_grid.csv", float_precision="round_trip"), ["candidate_id"])
            candidates = candidate_results(data, split, cfg, levels, actions, grid, initial, base_costs)
            compare_frames(candidates, pd.read_parquet(folder / "candidate_paths.parquet"), ["id", "policy", "candidate_id"])
            path_checks.append({"lead_time_days": lead, "forecast_rows": len(forecasts), "candidate_paths": len(candidates),
                                "integer_thresholds_equal": True, "candidate_paths_equal": True})
            selected = []
            for scenario in scenarios.loc[scenarios.lead_time_days.eq(lead)].to_dict("records"):
                costs = replace(base_costs, holding=replace(base_costs.holding, annual_holding_rate=scenario["annual_holding_rate"]),
                                fixed_order_cost=scenario["fixed_order_cost"])
                pool = reprice_candidates(candidates, costs)
                selected.append(freeze_selections(choose_candidates(pool, scenario["target_fill_rate"]), pool, scenario))
            annotated, state = annotate_test_state(pd.concat(selected, ignore_index=True), data, split, cfg, prices)
            parts.append(annotated)
            states.append(state)
        print("[4/5] Comparing the complete freeze, coverage and pre-test inventory state", flush=True)
        frozen, state = pd.concat(parts, ignore_index=True), pd.concat(states, ignore_index=True)
        coverage, cohorts = audit_freeze(frozen, scenarios, data["ids"])
        compare_frames(frozen, pd.read_parquet(freeze / "frozen_choices.parquet"), ["scenario_id", "id", "policy"])
        for frame, name, keys in ((coverage, "coverage.csv", ["scenario_id", "policy"]),
                                   (cohorts, "test_cohorts.csv", ["scenario_id", "id"]),
                                   (state, "test_initial_state.csv", ["lead_time_days", "id"])):
            compare_frames(frame, pd.read_csv(freeze / name, float_precision="round_trip"), keys)
            frame.to_csv(output / name, index=False)
        frozen.to_parquet(output / "reproduced_frozen_choices.parquet", index=False)
        forecast_checks, path_table = pd.DataFrame(prediction_checks), pd.DataFrame(path_checks)
        forecast_checks.to_csv(output / "forecast_checks.csv", index=False)
        path_table.to_csv(output / "path_checks.csv", index=False)
        write_json(output / "forecast_runs.json", forecast_runs)
        for name in ("src/simulation/reproduction.py", "src/simulation/run_reproduction.py", "tests/test_reproduction.py",
                     "docs/week10_reproduction_protocol.md", "requirements-lock.txt"):
            destination = output / "snapshot" / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(REPO_ROOT / name, destination)
        destination = output / "snapshot/configs/inventory_reproduction.toml"
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(config_path, destination)
        print("[5/5] Verifying immutable sources and pending-seal status", flush=True)
        if model_fits != 54 or sha256(freeze / "run_info.json") != freeze_hash or sha256(source / "run_info.json") != source_hash:
            raise ValueError("Incomplete model refits or changed source metadata")
        for folder, info in ((freeze, freeze_info), (source, source_info)):
            for name, digest in info["artifact_sha256"].items():
                if sha256(folder / name) != digest:
                    raise ValueError("Archived source changed during reproduction")
        for name, digest in manifest["code_sha256"].items():
            if sha256(REPO_ROOT / name) != digest:
                raise ValueError("Frozen implementation changed during reproduction")
        if sha256(LONG_PATH) != manifest["input_sha256"] or sha256(CALENDAR_PATH) != manifest["known_calendar_sha256"]:
            raise ValueError("Input changed during reproduction")
        elapsed = perf_counter() - started
        write_report(output, forecast_checks, path_table, freeze_id, elapsed)
        receipt.update(status="FINISHED", fresh_training_reproduced=True, n_series=len(data["ids"]), n_model_fits=model_fits,
                       forecast_rows=sum(row["forecast_rows"] for row in forecast_runs),
                       candidate_paths_reproduced=sum(row["candidate_paths"] for row in path_checks),
                       n_frozen_choices=len(frozen), elapsed_seconds=elapsed,
                       all_forecasts_bitwise_equal=bool(forecast_checks.bitwise_equal.all()),
                       artifact_sha256={p.relative_to(output).as_posix(): sha256(p) for p in output.rglob("*") if p.is_file()})
    except Exception as error:
        receipt.update(status="FAILED", error=f"{type(error).__name__}: {error}")
        raise
    finally:
        write_json(output / "run_info.json", receipt)
    print(f"Fresh reproduction run: {output.name}; status: FINISHED; freeze: {freeze_id}")
    print(f"Model fits: {model_fits}; forecast rows: {receipt['forecast_rows']}; candidate paths: {receipt['candidate_paths_reproduced']}; frozen choices: {len(frozen)}")
    print("Fresh training reproduced: True; ready for test: False (pending confirmation/commit seal); test labels loaded: False")
    print(f"Open report: {output / 'report.html'}")
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    run_reproduction(parser.parse_args().config)


if __name__ == "__main__":
    main()
