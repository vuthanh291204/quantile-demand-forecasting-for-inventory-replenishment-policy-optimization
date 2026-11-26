"""Trial 2: fixed budget of past-selection service buffers, no test tuning.

Run: python -m src.simulation.run_service_buffer
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import tomllib
from dataclasses import replace
from pathlib import Path
from uuid import uuid4

import numpy as np
import pandas as pd

from src.data.split import LONG_PATH, REPO_ROOT, SplitConfig
from src.forecast.demo_artifacts import sha256
from src.simulation.calibration import load_calibration_config, prepare_calibration_data
from src.simulation.holding_cost import HoldingCostConfig
from src.simulation.metrics import InventoryCostConfig
from src.simulation.policy_selection import (
    adoption_gate,
    attach_evaluation,
    initial_from_past,
    select_from_past,
    summarize_evaluation,
)
from src.simulation.run_calibration import candidate_results
from src.simulation.run_policy_selection import replay_choices, write_json
from src.simulation.run_sensitivity import verify_saved_sensitivity_run
from src.simulation.service_buffer import fixed_reference_gate

DEFAULT_CONFIG = REPO_ROOT / "configs/inventory_service_buffer.toml"
SIMULATION_ROOT = REPO_ROOT / "reports/simulation"
OUTPUT_ROOT = SIMULATION_ROOT / "week10_service_buffer"


def verify_selection_source(directory, batch_id):
    directory = Path(directory)
    info = json.loads((directory / "run_info.json").read_text(encoding="utf-8"))
    if (info.get("status") != "FINISHED" or info.get("run_id") != directory.name
            or info.get("source_run") != batch_id or info.get("test_evaluated") is not False
            or info.get("selection_uses_evaluation_labels") is not False or not info.get("artifact_sha256")):
        raise ValueError("Need a FINISHED past-only selection source from the same batch")
    for name, digest in info["artifact_sha256"].items():
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts or sha256(directory / relative) != digest:
            raise ValueError("Selection source checksum/path mismatch")
    return info


def compare_reference(actual, saved, keys):
    pd.testing.assert_frame_equal(actual[list(saved)].sort_values(keys).reset_index(drop=True),
                                  saved.sort_values(keys).reset_index(drop=True), check_dtype=False, check_exact=True)


def write_report(output, gates, summaries, reference_summaries, sources):
    def table(frame):
        return '<div class="scroll">' + frame.to_html(index=False, border=0, na_rep="Không xác định",
                                                       float_format=lambda v: f"{v:.6g}") + '</div>'
    gate_rows = pd.DataFrame([{**{k: v for k, v in gate.items() if k not in ("checks", "scope")}, **gate["checks"]}
                              for gate in gates])
    html = f'''<!doctype html><html lang="vi"><meta charset="utf-8"><title>Tuần 10 — Biên đáp ứng khi chọn</title>
<style>body{{font:16px/1.6 system-ui;max-width:1250px;margin:32px auto;padding:0 20px;color:#26343c}}
.scroll{{overflow:auto}}table{{border-collapse:collapse;font-size:13px}}th,td{{padding:7px;border:1px solid #ddd;text-align:right}}</style>
<h1>Thử cải tiến 2 — Ngưỡng chọn 95%, 98%, 100%</h1>
<p>Chỉ thay ngưỡng đáp ứng của giai đoạn chọn. Chấm tương lai vẫn 95%.
Mức 100% là đáp ứng đủ nhu cầu đã quan sát trong quá khứ, không bảo đảm tương lai.</p>
<p>Chọn d_1606–d_1689, chấm d_1690–d_1773. Toàn bộ là validation phát triển đã xem, chưa là test độc lập.
Giữ hai snapshot tồn đầu riêng, chung giữa các phương pháp, pipeline đầu rỗng; L=3, lưu kho 20%/năm, phí đặt 0.
Các tham số vận hành và giá bán đại diện giá trị hàng là giả định. Không học mô hình, mở lưới hoặc sửa trial 1.</p>
<h2>Cổng trên cùng nhóm baseline từ trước</h2>
<p>Baseline luôn là lịch sử được chọn bằng ngưỡng 95% của trial 1, giữ toàn bộ 275 SKU.
Profile thiếu khuyến nghị trên bất kỳ SKU baseline nào không đạt cổng; chênh tổng tiền để null.
Cổng đạt chỉ là tín hiệu phát triển, chưa chứng minh cùng service từng SKU hoặc hiệu quả độc lập.</p>
{table(gate_rows)}
<h2>Giữ đủ nhóm baseline, kể cả chưa có khuyến nghị hoặc không đạt sau đó</h2>{table(reference_summaries)}
<p>macro_fill = trung bình đều tỷ lệ của SKU có nhu cầu; pooled_fill = tổng đáp ứng/tổng nhu cầu.
Các tỷ lệ ở thang 0–1, ví dụ 0,95 = 95%. Nếu coverage thiếu, tổng tiền/mức đáp ứng của nhóm được khuyến nghị
chỉ là mô tả nhóm con; không so như thể đã phục vụ đủ nhóm baseline. Không nhu cầu thì tỷ lệ null nhưng vẫn có tiền tồn.</p>
<h2>Đủ 297 SKU mỗi phương pháp và ngưỡng chọn</h2>{table(summaries)}
<p>Mỗi phương pháp có thể có nhóm khuyến nghị riêng; không dùng tổng tiền nhóm riêng để xếp hạng.
No-demand hoặc không ứng viên đạt trong quá khứ giữ không khuyến nghị; không đổi sang cấu hình chưa đạt.</p>
<h2>Phạm vi kết luận</h2><p>Đã tái tạo profile 95% và đối chiếu simulator/metric gốc cho mọi đường được chọn không lặp.
Chỉ thử ba profile đã khai báo, báo đủ mọi kết quả; không gọi rẻ hơn khi service thấp hơn là giảm chi phí cùng service.
Không đổi ngưỡng đánh giá, baseline hoặc bỏ SKU khó để tạo cải thiện. Chưa tự chọn profile để thay demo/đóng băng.</p>
<h2>Truy vết</h2><ul><li><a href="frozen_choices.csv">Lựa chọn khóa trước chấm</a> ·
<a href="evaluation.csv">Kết quả đủ trạng thái</a> · <a href="profile_gates.json">Mọi điều kiện cổng</a></li>
<li><a href="summary.csv">Nhóm riêng</a> · <a href="reference_summary.csv">Nhóm baseline cố định</a> ·
<a href="selected_daily.parquet">Replay simulator gốc</a></li>
<li><a href="protocol.json">Giao thức</a> · <a href="run_info.json">Kiểm tra/checksum</a></li></ul>
<p>Batch {sources['sensitivity_run']}; trial 1 sinh viên {sources['selection_run']}.
PyTorch vẫn là ứng viên; backend tổng ở trial này là LightGBM. Giữ kết quả cũ, chưa mở test tồn kho chính.</p></html>'''
    (output / "report.html").write_text(html, encoding="utf-8")


def run_trial(config_path=DEFAULT_CONFIG, output_root=OUTPUT_ROOT):
    with Path(config_path).open("rb") as stream:
        settings = tomllib.load(stream)
    sources = settings["sources"]
    expected_gate = {"preserve_entire_reference_calibration_cohort": True, "require_no_fewer_target_met": True,
                     "require_no_lower_macro_fill": True, "require_no_lower_pooled_fill": True,
                     "require_strictly_lower_total_cost": True}
    if (any(not isinstance(v, str) or not re.fullmatch(r"[0-9a-f]{32}", v) for v in sources.values())
            or settings["experiment"] != {"split": "valid", "calibration_thresholds": [.95, .98, 1.],
                "evaluation_target": .95, "max_profiles": 3, "baseline_method": "historical",
                "baseline_calibration_threshold": .95} or settings["gate"] != expected_gate):
        raise ValueError("Trial 2 requires its complete declared three-profile protocol")
    print("[1/5] Verifying confirmed trial 1, thresholds and validation-only inputs", flush=True)
    batch = SIMULATION_ROOT / "week9_sensitivity" / sources["sensitivity_run"]
    selection = SIMULATION_ROOT / "week10_policy_selection" / sources["selection_run"]
    info = verify_saved_sensitivity_run(batch)
    selection_info = verify_selection_source(selection, batch.name)
    source_hashes = {p.name: sha256(p / "run_info.json") for p in (batch, selection)}
    protocol = json.loads((batch / "protocol.json").read_text(encoding="utf-8"))
    prior = json.loads((selection / "protocol.json").read_text(encoding="utf-8"))
    if (prior["source_protocol"] != protocol or prior["selection_last_day"] != 1689
            or prior["evaluation_first_day"] != 1690 or prior["evaluation_last_day"] != 1773
            or protocol.get("test_evaluated") is not False or sha256(LONG_PATH) != protocol["input_sha256"]):
        raise ValueError("Trial 2 must reuse the unchanged trial 1 source, episodes and labels")
    split = SplitConfig(**protocol["split"])
    days = [f"d_{day}" for day in range(1, split.valid_end + 1)]
    long = pd.read_parquet(LONG_PATH, columns=["id", "d", "date", "sales", "sell_price"], filters=[("d", "in", days)])
    data = prepare_calibration_data(long, split)
    folder = batch / "lead_03"
    with np.load(folder / "thresholds.npz", allow_pickle=False) as cached:
        levels, actions = cached["levels"], cached["actions"]
        if tuple(cached["ids"]) != data["ids"]:
            raise ValueError("Threshold array order differs from frozen series")
    grid = pd.read_csv(folder / "candidate_grid.csv", float_precision="round_trip")
    if levels.shape != (108, len(data["ids"]), 168) or actions.shape != levels.shape or len(grid) != 108:
        raise ValueError("Need the unexpanded archived candidate arrays")
    calibration = load_calibration_config(batch / "snapshot/configs/inventory_calibration.toml")
    costs = InventoryCostConfig(HoldingCostConfig(.2, protocol["costs"]["holding"]["days_per_year"]), 0.)
    initial = initial_from_past(data["demand"], 1688, 3)
    initial_saved = pd.read_csv(selection / "initial_stock.csv").set_index("id").reindex(data["ids"])
    if not np.array_equal(initial, initial_saved.evaluation_initial_stock):
        raise ValueError("Evaluation stock must be identical to trial 1")
    candidates = pd.read_parquet(selection / "calibration_candidates.parquet")
    if len(candidates) != selection_info["n_calibration_candidates"]:
        raise ValueError("Incomplete saved calibration candidate pool")
    choices = pd.concat([select_from_past(candidates, threshold).assign(
        selection_last_day=1689, calibration_threshold=threshold) for threshold in [.95, .98, 1.]], ignore_index=True)
    reference_choices = pd.read_csv(selection / "frozen_choices.csv", float_precision="round_trip")
    compare_reference(choices.loc[choices.calibration_threshold.eq(.95)], reference_choices, ["id", "method"])
    output = Path(output_root) / uuid4().hex
    output.mkdir(parents=True, exist_ok=False)
    receipt = {"schema_version": 1, "run_id": output.name, "status": "RUNNING", "sources": sources,
               "model_trained": False, "inventory_simulated": True, "test_evaluated": False,
               "selection_uses_evaluation_labels": False, "independent_test": False}
    try:
        write_json(output / "protocol.json", {"settings": settings, "trial1_protocol": prior,
                                               "source_info_sha256": source_hashes})
        choices.to_csv(output / "frozen_choices.csv", index=False)
        frozen_hash = sha256(output / "frozen_choices.csv")
        print("[2/5] Evaluating all frozen profiles on unchanged later-episode conditions", flush=True)
        evaluation_candidates = candidate_results(data, replace(split, train_end=1689), calibration,
            levels[:, :, 84:], actions[:, :, 84:], grid, initial, costs)
        evaluated = attach_evaluation(choices, evaluation_candidates, .95)
        reference = pd.read_csv(selection / "evaluation.csv", float_precision="round_trip")
        base = evaluated.loc[evaluated.calibration_threshold.eq(.95)]
        compare_reference(base, reference, ["id", "method"])
        old_gate, _ = adoption_gate(base)
        if old_gate != json.loads((selection / "gate.json").read_text(encoding="utf-8")):
            raise ValueError("The unchanged 95% profile must reproduce the original gate")
        compare_reference(summarize_evaluation(base), pd.read_csv(selection / "summary.csv", float_precision="round_trip"), ["method"])
        print("[3/5] Reproduced 95% reference; checking fixed-baseline coverage and all gates", flush=True)
        summaries, reference_summaries, gates = [], [], []
        for threshold, block in evaluated.groupby("calibration_threshold", sort=True):
            summaries.append(summarize_evaluation(block).assign(calibration_threshold=threshold))
            gate, summary = fixed_reference_gate(block, reference)
            gates.append({"calibration_threshold": threshold, **gate})
            reference_summaries.append(summary.assign(calibration_threshold=threshold))
        summary = pd.concat(summaries, ignore_index=True)
        reference_summary = pd.concat(reference_summaries, ignore_index=True)
        evaluated.to_csv(output / "evaluation.csv", index=False)
        summary.to_csv(output / "summary.csv", index=False)
        reference_summary.to_csv(output / "reference_summary.csv", index=False)
        write_json(output / "profile_gates.json", gates)
        print("[4/5] Replaying the union of frozen choices with canonical simulator/metrics", flush=True)
        ledgers, count = replay_choices(choices, evaluation_candidates, data, 1690, 1773, 3, grid,
                                        levels, actions, initial, costs, .95, 1606)
        ledgers.to_parquet(output / "selected_daily.parquet", index=False)
        write_report(output, gates, summary, reference_summary, sources)
        for name in ("src/simulation/service_buffer.py", "src/simulation/run_service_buffer.py",
                     "src/simulation/policy_selection.py", "src/simulation/run_policy_selection.py",
                     "tests/test_service_buffer.py", "docs/week10_service_buffer.md", "requirements-lock.txt"):
            destination = output / "snapshot" / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(REPO_ROOT / name, destination)
        destination = output / "snapshot/configs/inventory_service_buffer.toml"
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(config_path, destination)
        print("[5/5] Checking source immutability, frozen choices and complete profile coverage", flush=True)
        if (sha256(output / "frozen_choices.csv") != frozen_hash or len(evaluated) != len(data["ids"]) * 4 * 3
                or evaluated.duplicated(["calibration_threshold", "id", "method"]).any()):
            raise ValueError("Frozen choices changed or complete profile coverage was lost")
        for path, manifest in ((batch, info), (selection, selection_info)):
            if sha256(path / "run_info.json") != source_hashes[path.name]:
                raise ValueError("Source metadata changed during trial")
            for name, digest in manifest["artifact_sha256"].items():
                if sha256(path / name) != digest:
                    raise ValueError("Archived source changed during trial")
        if sha256(LONG_PATH) != protocol["input_sha256"]:
            raise ValueError("Input changed during trial")
        receipt.update(status="FINISHED", n_series=len(data["ids"]), n_profiles=3, n_choices=len(choices),
                       n_canonical_paths=count, reference_reproduced=True,
                       passed_thresholds=[g["calibration_threshold"] for g in gates if g["passed"]],
                       frozen_choices_sha256=frozen_hash,
                       artifact_sha256={p.relative_to(output).as_posix(): sha256(p) for p in output.rglob("*") if p.is_file()})
    except Exception as error:
        receipt.update(status="FAILED", error=f"{type(error).__name__}: {error}")
        raise
    finally:
        write_json(output / "run_info.json", receipt)
    print(f"Service buffer run: {output.name}; status: FINISHED; source: {selection.name}")
    print(f"Series: {len(data['ids'])}; profiles: 3; choices: {len(choices)}; canonical paths: {count}; reference reproduced: True")
    print(f"Passed development thresholds: {receipt['passed_thresholds']}; no test evaluation/model training")
    print(f"Open report: {output / 'report.html'}")
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    run_trial(parser.parse_args().config)


if __name__ == "__main__":
    main()
