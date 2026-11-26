"""Step 4A: reproduce archived validation paths and freeze pre-test choices.

Run: python -m src.simulation.run_experiment_freeze
Fresh model reproduction and test execution are separate later stages.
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
from uuid import uuid4

import numpy as np
import pandas as pd

from src.data.split import LONG_PATH, REPO_ROOT, SplitConfig
from src.forecast.demo_artifacts import sha256
from src.simulation.calibration import (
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
from src.simulation.run_calibration import candidate_results
from src.simulation.run_policy_selection import write_json
from src.simulation.run_sensitivity import compare_frames, verify_saved_sensitivity_run
from src.simulation.sensitivity import reprice_candidates
from src.tracking import _git_tags

DEFAULT_CONFIG = REPO_ROOT / "configs/inventory_freeze.toml"
SOURCE_ROOT = REPO_ROOT / "reports/simulation"
OUTPUT_ROOT = SOURCE_ROOT / "week10_freeze"
CALENDAR_PATH = REPO_ROOT / "data/raw/calendar.csv"
FROZEN_SOURCE_FILES = (
    "src/simulation/calibration.py", "src/simulation/run_calibration.py", "src/simulation/inventory.py",
    "src/simulation/metrics.py", "src/simulation/policies.py", "src/simulation/sensitivity.py",
    "src/forecast/inventory_validation.py", "src/forecast/cumulative_quantiles.py", "src/forecast/quantile_model.py",
    "src/data/features.py", "src/data/direct_features.py", "src/data/split.py", "configs/inventory_calibration.toml",
    "configs/inventory_quantile.toml", "configs/split.toml", "configs/subset_ids.csv", "requirements-lock.txt",
)


def load_past_inputs(path, split):
    days = [f"d_{day}" for day in range(split.first_day, split.valid_end + 1)]
    return pd.read_parquet(path, columns=["id", "d", "date", "sales", "sell_price"], filters=[("d", "in", days)])


def write_report(output, coverage, cohorts, state, base_id, source_id):
    base = coverage.loc[coverage.scenario_id.eq(base_id)]
    common = int(cohorts.loc[cohorts.scenario_id.eq(base_id), "common_validation_recommendation"].sum())
    html = f'''<!doctype html><html lang="vi"><meta charset="utf-8"><title>Tuần 10 — Hồ sơ khóa trước test</title>
<style>body{{font:16px/1.6 system-ui;max-width:1200px;margin:32px auto;padding:0 20px;color:#26343c}}
.scroll{{overflow:auto}}table{{border-collapse:collapse;font-size:13px}}th,td{{padding:7px;border:1px solid #ddd;text-align:right}}</style>
<h1>Bước 4A — Hồ sơ khóa lựa chọn validation</h1>
<p><b>Chưa sẵn sàng chạy test.</b> Đã kiểm tra replay bằng ngưỡng lưu; chưa tái huấn luyện toàn bộ.
Hồ sơ cần sinh viên xác nhận, commit và biên bản tái tạo fresh training ở bước 4B.</p>
<p>Nguồn {source_id}; đủ 81 kịch bản và 297 SKU/họ. Chỉ dùng nhãn tới d_1773, không đọc nhãn test.
Giữ ba họ fixed/historical/quantile; các trial combined/biên chưa đạt không được đưa vào bộ chính sách tốt hơn.</p>
<h2>Cơ sở: trạng thái lựa chọn độc lập từng họ</h2>
{base.to_html(index=False,border=0)}
<p>Nhóm có lựa chọn ở cả ba họ từ validation: {common} SKU. Đây là nhóm xác định trước test,
chưa bảo đảm cùng service thực tế trên test. Không dùng cấu hình ghép bằng matcher test.</p>
<h2>Trạng thái kho trước ngày test đầu: ví dụ theo id, không chọn theo kết quả</h2>
<div class="scroll">{state.sort_values(['lead_time_days','id']).head(9).to_html(index=False,border=0)}</div>
<p>Giá bán tại d_1773 đại diện giá trị hàng; tồn đầu tính từ 56 ngày quá khứ và L, pipeline rỗng.
Đây là giả định, chung giữa chính sách trong từng SKU/L; không phải tồn kho thật của M5.</p>
<h2>Phạm vi khóa và phần còn lại</h2><ul>
<li>Chọn min chi phí đạt mục tiêu trên toàn validation cho từng họ/kịch bản. Giữ trạng thái không nhu cầu/
không ứng viên đạt, candidate_id và tham số null khi không có khuyến nghị.</li>
<li>r/Q test cố định được tính từ quá khứ tới d_1773 bằng tham số đã chọn. s/S lịch sử và ngưỡng phân vị
sẽ cập nhật đúng mốc, giữ hyperparameter; chưa có nhãn tương lai trong hồ sơ này.</li>
<li>Test dự kiến d_1774–d_1941, lịch biết trước tới d_1962 cho tổng cuối kỳ. Ngày 25/12 giữ quy ước cũ.
Đọc hash toàn file để truy vết không phải đọc nhãn test.</li>
<li>Replay 96.228 đường ứng viên từ ngưỡng đã lưu không chứng minh tái huấn luyện mô hình.
Bước 4B phải chạy fresh training/cache riêng và kiểm tra trước khi mở test.</li></ul>
<p><a href="frozen_choices.parquet">Tham số và trạng thái khóa</a> · <a href="coverage.csv">Đủ coverage</a> ·
<a href="test_cohorts.csv">Nhóm xác định trước test</a> · <a href="test_initial_state.csv">Tồn/giá đầu test</a> ·
<a href="freeze_manifest.json">Manifest</a> · <a href="replay_checks.csv">Kiểm tra replay</a> ·
<a href="run_info.json">Metadata/checksum</a></p></html>'''
    (output / "report.html").write_text(html, encoding="utf-8")


def run_freeze(config_path=DEFAULT_CONFIG, output_root=OUTPUT_ROOT):
    with Path(config_path).open("rb") as stream:
        settings = tomllib.load(stream)
    sources = settings["sources"]
    expected = {"stage": "candidate_before_fresh_training_reproduction", "selection_split": "valid",
                "selection_rule": "minimum_cost_feasible_per_policy", "policies": ["fixed", "historical", "quantile"],
                "no_demand_action": "no_recommendation", "no_feasible_action": "no_recommendation",
                "test_start": 1774, "test_end": 1941, "test_calendar_end": 1962, "test_valuation_origin": 1773,
                "test_initial_pipeline": "empty", "model_seed": 29, "fresh_training_required": True}
    if (settings["freeze"] != expected or any(not re.fullmatch(r"[0-9a-f]{32}", value) for value in sources.values())):
        raise ValueError("Need the complete preregistered candidate freeze protocol")
    print("[1/5] Verifying confirmed sources, unchanged model code and environment", flush=True)
    source = SOURCE_ROOT / "week9_sensitivity" / sources["sensitivity_run"]
    info = verify_saved_sensitivity_run(source)
    info_hash = sha256(source / "run_info.json")
    protocol = json.loads((source / "protocol.json").read_text(encoding="utf-8"))
    if (protocol.get("test_evaluated") is not False or protocol["sensitivity"]["split"] != "valid"
            or protocol["sources"]["calibration_run"] != sources["calibration_run"]
            or protocol["forecast"]["model_params"]["random_state"] != 29):
        raise ValueError("Source scope, calibration reference or seed disagrees with freeze")
    code_hashes = {}
    for name in FROZEN_SOURCE_FILES:
        digest = sha256(REPO_ROOT / name)
        if digest != sha256(source / "snapshot" / name):
            raise ValueError(f"Source code/config changed before replay: {name}")
        code_hashes[name] = digest
    for directory in ("src", "app", "configs"):
        for path in sorted((REPO_ROOT / directory).rglob("*")):
            if path.is_file() and path.suffix in (".py", ".toml", ".csv"):
                code_hashes[path.relative_to(REPO_ROOT).as_posix()] = sha256(path)
    libraries = {name: version(name) for name in protocol["libraries"]}
    if libraries != protocol["libraries"] or sha256(LONG_PATH) != protocol["input_sha256"]:
        raise ValueError("Need the same input bytes and numerical environment as the confirmed source")
    split = SplitConfig(**protocol["split"])
    if split.valid_end != 1773 or split.last_day != 1941 or split.first_day != 1:
        raise ValueError("Frozen test boundary disagrees with the declared split")
    long = load_past_inputs(LONG_PATH, split)
    data = prepare_calibration_data(long, split)
    prices = long.loc[long.d.eq("d_1773")].set_index("id").sell_price.reindex(data["ids"]).to_numpy(float)
    calendar_hash = sha256(CALENDAR_PATH)
    calendar = pd.read_csv(CALENDAR_PATH, usecols=["d", "date"])
    calendar["day"] = calendar.d.str.slice(2).astype(int)
    needed = calendar.loc[calendar.day.between(1, 1962)].sort_values("day")
    if (needed.day.tolist() != list(range(1, 1963))
            or not np.equal(np.diff(pd.to_datetime(needed.date).to_numpy(dtype="datetime64[D]")), np.timedelta64(1, "D")).all()):
        raise ValueError("Need the complete known M5 calendar through the last cumulative test horizon")
    scenarios = pd.read_csv(source / "scenarios.csv", float_precision="round_trip")
    calibration = load_calibration_config(source / "snapshot/configs/inventory_calibration.toml")
    base_costs = InventoryCostConfig(HoldingCostConfig(.2, protocol["costs"]["holding"]["days_per_year"]), 0.)
    reference = SOURCE_ROOT / "week6_calibration" / sources["calibration_run"]
    for name, digest in protocol["sources"]["calibration_sha256"].items():
        if sha256(reference / name) != digest:
            raise ValueError("Original calibration reference checksum mismatch")
    original_selection = pd.read_csv(reference / "selected_valid.csv", float_precision="round_trip")
    output = Path(output_root) / uuid4().hex
    output.mkdir(parents=True, exist_ok=False)
    receipt = {"schema_version": 1, "run_id": output.name, "status": "RUNNING", "sources": sources,
               "stage": expected["stage"], "model_retrained": False, "fresh_training_reproduced": False,
               "ready_for_test": False, "test_evaluated": False, "test_labels_loaded": False, **_git_tags()}
    try:
        manifest = {"settings": settings, "source_protocol": protocol, "source_info_sha256": info_hash,
                    "input_sha256": protocol["input_sha256"], "known_calendar_sha256": calendar_hash,
                    "libraries": libraries, "code_sha256": code_hashes, "selection_last_day": 1773,
                    "test_start": 1774, "test_end": 1941, "ready_for_test": False,
                    "fresh_training_reproduction_required": True, "trial_combined_adopted": False}
        write_json(output / "freeze_manifest.json", manifest)
        parts, states, checks = [], [], []
        for lead in protocol["sensitivity"]["lead_time_days"]:
            print(f"[2/5] Replaying all archived validation candidates: L={lead}", flush=True)
            folder = source / f"lead_{lead:02d}"
            cfg = replace(calibration, lead_time_days=lead)
            grid = pd.read_csv(folder / "candidate_grid.csv", float_precision="round_trip")
            with np.load(folder / "thresholds.npz", allow_pickle=False) as cached:
                levels, actions, initial = cached["levels"], cached["actions"], cached["initial"]
                if tuple(cached["ids"]) != data["ids"]:
                    raise ValueError("Stored threshold order differs from frozen cohort")
            replayed = candidate_results(data, split, cfg, levels, actions, grid, initial, base_costs)
            archived = pd.read_parquet(folder / "candidate_paths.parquet")
            compare_frames(replayed, archived, ["id", "policy", "candidate_id"])
            checks.append({"lead_time_days": lead, "candidate_paths": len(replayed), "exact_replay": True})
            selected = []
            for scenario in scenarios.loc[scenarios.lead_time_days.eq(lead)].to_dict("records"):
                costs = replace(base_costs, holding=replace(base_costs.holding, annual_holding_rate=scenario["annual_holding_rate"]),
                                fixed_order_cost=scenario["fixed_order_cost"])
                pool = reprice_candidates(replayed, costs)
                choice = choose_candidates(pool, scenario["target_fill_rate"])
                if scenario["scenario_id"] == protocol["base_scenario_id"]:
                    compare_frames(choice, original_selection, ["id", "policy"])
                selected.append(freeze_selections(choice, pool, scenario))
            annotated, state = annotate_test_state(pd.concat(selected, ignore_index=True), data, split, cfg, prices)
            parts.append(annotated)
            states.append(state)
        print("[3/5] Auditing all 81 scenario choices, refusal states and past-only test snapshots", flush=True)
        frozen, state = pd.concat(parts, ignore_index=True), pd.concat(states, ignore_index=True)
        coverage, cohorts = audit_freeze(frozen, scenarios, data["ids"])
        frozen.to_parquet(output / "frozen_choices.parquet", index=False)
        coverage.to_csv(output / "coverage.csv", index=False)
        cohorts.to_csv(output / "test_cohorts.csv", index=False)
        state.to_csv(output / "test_initial_state.csv", index=False)
        pd.DataFrame(checks).to_csv(output / "replay_checks.csv", index=False)
        manifest.update(frozen_choices_sha256=sha256(output / "frozen_choices.parquet"),
                        test_initial_state_sha256=sha256(output / "test_initial_state.csv"))
        write_json(output / "freeze_manifest.json", manifest)
        print("[4/5] Writing candidate freeze report and source snapshots", flush=True)
        write_report(output, coverage, cohorts, state, protocol["base_scenario_id"], source.name)
        for name in (*code_hashes, "tests/test_experiment_freeze.py", "docs/week10_freeze_plan.md"):
            destination = output / "snapshot" / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(REPO_ROOT / name, destination)
        destination = output / "snapshot/configs/inventory_freeze.toml"
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(config_path, destination)
        print("[5/5] Verifying immutable sources and explicit not-ready-for-test status", flush=True)
        if sha256(source / "run_info.json") != info_hash or sha256(LONG_PATH) != protocol["input_sha256"] or sha256(CALENDAR_PATH) != calendar_hash:
            raise ValueError("Source metadata or inputs changed during freeze preparation")
        for name, digest in info["artifact_sha256"].items():
            if sha256(source / name) != digest:
                raise ValueError("Archived source changed during freeze preparation")
        for name, digest in code_hashes.items():
            if sha256(REPO_ROOT / name) != digest:
                raise ValueError("Current code/config changed during freeze preparation")
        receipt.update(status="FINISHED", n_series=len(data["ids"]), n_scenarios=len(scenarios), n_choices=len(frozen),
                       validation_candidate_paths_reproduced=sum(c["candidate_paths"] for c in checks),
                       base_selection_reproduced=True, n_validated_recommendations=int(frozen.validated_recommendation.sum()),
                       artifact_sha256={p.relative_to(output).as_posix(): sha256(p) for p in output.rglob("*") if p.is_file()})
    except Exception as error:
        receipt.update(status="FAILED", error=f"{type(error).__name__}: {error}")
        raise
    finally:
        write_json(output / "run_info.json", receipt)
    print(f"Freeze candidate run: {output.name}; status: FINISHED; source: {source.name}")
    print(f"Series: {len(data['ids'])}; scenarios: {len(scenarios)}; frozen choices: {len(frozen)}; replayed paths: {receipt['validation_candidate_paths_reproduced']}")
    print("Base selection reproduced: True; fresh training reproduced: False; ready for test: False; test labels loaded: False")
    print(f"Open report: {output / 'report.html'}")
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    run_freeze(parser.parse_args().config)


if __name__ == "__main__":
    main()
