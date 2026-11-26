"""Bounded validation trial: calibrate 84 days, freeze choices, evaluate 84 days.

Run: python -m src.simulation.run_policy_selection
Uses archived causal thresholds; no model training or test labels.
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
from src.simulation.inventory import simulate_inventory
from src.simulation.metrics import InventoryCostConfig, evaluate_inventory
from src.simulation.policies import FixedReorderPolicy, SSPolicy
from src.simulation.policy_selection import (
    METHODS,
    adoption_gate,
    attach_evaluation,
    initial_from_past,
    select_from_past,
    summarize_evaluation,
)
from src.simulation.run_calibration import candidate_results
from src.simulation.run_sensitivity import verify_saved_sensitivity_run

DEFAULT_CONFIG = REPO_ROOT / "configs/inventory_policy_selection.toml"
SOURCE_ROOT = REPO_ROOT / "reports/simulation/week9_sensitivity"
OUTPUT_ROOT = REPO_ROOT / "reports/simulation/week10_policy_selection"


def write_json(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")


def calibrate_past_episode(data, split, calibration, levels, actions, grid, initial, costs, cutoff):
    length = cutoff - split.train_end
    past_data = {**data, **{name: data[name][:, :cutoff] for name in ("demand", "observed")},
                 "closed": data["closed"][:cutoff], "dates": data["dates"][:cutoff]}
    return candidate_results(past_data, replace(split, valid_end=cutoff), calibration,
                             levels[:, :, :length], actions[:, :, :length], grid, initial, costs)


def replay_choices(choices, candidates, data, first, last, lead, grid, levels, actions, initial, costs, target, source_first):
    """Replay each frozen choice once with canonical simulator and metrics."""
    selected = choices.loc[choices.calibration_status.eq("selected"), ["id", "candidate_id"]].drop_duplicates()
    ids = {name: i for i, name in enumerate(data["ids"])}
    indices = dict(zip(grid.candidate_id, range(len(grid))))
    begin, end = first - source_first, last - source_first + 1
    offset, stop = first - 1, last  # M5 starts at absolute day 1.
    closed = data["closed"][offset:stop]
    expected = candidates.set_index(["id", "candidate_id"])
    ledgers = []
    for row in selected.itertuples(index=False):
        ci, si = indices[row.candidate_id], ids[row.id]
        family = grid.iloc[ci].policy

        def policy(state, c=ci, n=si, fixed=family == "fixed"):
            t = state.day - source_first
            if data["closed"][state.day - 1]:
                return 0
            rule = FixedReorderPolicy(int(levels[c, n, t]), int(actions[c, n, t])) if fixed else SSPolicy(
                int(levels[c, n, t]), int(actions[c, n, t]))
            return rule(state)

        simulation = simulate_inventory(data["demand"][si, offset:stop], initial_stock=int(initial[si]),
                                        lead_time_days=lead, start_day=first, policy=policy)
        ledger = simulation.daily.assign(id=row.id, candidate_id=row.candidate_id, policy=family,
                                         date=data["dates"][offset:stop], is_closed=closed,
                                         reorder_point=levels[ci, si, begin:end], action_level=actions[ci, si, begin:end])
        evaluation = evaluate_inventory(ledger, unit_value=float(data["prices"][si]), cost_config=costs,
                                        target_fill_rate=target)
        saved = expected.loc[(row.id, row.candidate_id)]
        for metric in ("total_demand", "total_fulfilled", "total_lost_sales", "closing_stock_unit_days", "n_orders",
                       "total_ordered", "stockout_days", "ending_stock", "ending_on_order"):
            if evaluation.summary[metric] != saved[metric]:
                raise ValueError(f"Canonical evaluation differs from batch: {metric}")
        if not np.isclose(evaluation.summary["total_cost"], saved.total_cost, rtol=1e-12, atol=1e-12):
            raise ValueError("Canonical evaluation cost differs from batch")
        ledgers.append(ledger)
    return pd.concat(ledgers, ignore_index=True) if ledgers else pd.DataFrame(), len(selected)


def write_report(output, summary, common_summary, gate, choices, settings):
    def table(frame):
        return '<div class="scroll">' + frame.to_html(index=False, border=0, na_rep="Không xác định",
                                                       float_format=lambda v: f"{v:.6g}") + '</div>'
    counts = pd.crosstab(choices.method, choices.source_policy).reset_index()
    checks = pd.DataFrame([{"Điều kiện": key, "Đạt": value} for key, value in gate["checks"].items()])
    state = "Đạt toàn bộ cổng phát triển" if gate["passed"] else "Chưa đạt toàn bộ cổng phát triển"
    html = f'''<!doctype html><html lang="vi"><meta charset="utf-8"><title>Tuần 10 — Thử quy tắc chọn trước kỳ</title>
<style>body{{font:16px/1.6 system-ui;max-width:1200px;margin:32px auto;padding:0 20px;color:#26343c}}
.scroll{{overflow:auto}}table{{border-collapse:collapse;font-size:13px}}th,td{{padding:7px;border:1px solid #ddd;text-align:right}}</style>
<h1>Thử cải tiến 1 — Chọn bằng quá khứ, chấm giai đoạn sau</h1>
<p><b>{state}</b>. Cổng này không phải chứng minh cùng service từng SKU hoặc hiệu quả trên test độc lập.</p>
<p>Chọn trên d_1606–d_1689, giữ cấu hình để chấm d_1690–d_1773; mỗi giai đoạn 84 ngày.
Toàn bộ là validation phát triển đã từng được xem. Không mở test, huấn luyện mô hình hoặc mở rộng lưới.</p>
<h2>Giả định và quy tắc</h2><p>L=3, lưu kho 20%/năm, phí đặt 0, mục tiêu 95% theo lượng là giả định.
Mỗi episode có cùng tồn đầu giữa các phương pháp, tính từ 56 ngày quá khứ trước nó; pipeline đầu rỗng.
Đây là hai snapshot kho giả định độc lập, không phải đường kho liên tục 168 ngày. Giá trị hàng vẫn là giá bán tại d_1605.</p>
<p>Mỗi SKU chọn ứng viên rẻ nhất đạt mục tiêu trong quá khứ, phá hòa theo service thấp hơn vẫn đạt,
ít đơn rồi mã. Combined chọn trong cả 108 ứng viên, ba cách còn lại mỗi cách 36.
Không có nhu cầu/ứng viên đạt trong giai đoạn chọn thì <b>không khuyến nghị</b>, không gán cấu hình chưa đạt là hợp lệ.</p>
<h2>Đủ trạng thái cho 297 SKU mỗi phương pháp</h2>{table(summary)}
<p>Mỗi phương pháp có nhóm được khuyến nghị riêng; không lấy tổng tiền các nhóm riêng để kết luận giảm chi phí.
No-demand giai đoạn chấm vẫn có tiền khi đã có khuyến nghị, nhưng fill rate/đạt mục tiêu không xác định.</p>
<h2>So combined và lịch sử trên giao nhóm chọn từ trước</h2>
<p>{gate['n_common_calibration_selected']} SKU được chọn ở cả hai phương pháp trước ngày bắt đầu chấm;
không lọc lại chỉ giữ SKU đạt trong giai đoạn sau. Báo service cùng tiền vì chưa bảo đảm service bằng nhau.</p>
{table(common_summary)}{table(checks)}
<h2>Các họ chính sách đã chọn</h2>{table(counts)}
<p>Chọn thấp tiền trong quá khứ chưa bảo đảm đạt 95% trong tương lai. Các tổng vẫn chịu ảnh hưởng
quy mô/giá trị SKU; chưa có kiểm định độ chắc chắn hoặc đối chứng test độc lập.</p>
<h2>Truy vết</h2><ul><li><a href="calibration_candidates.parquet">Ứng viên giai đoạn chọn</a> ·
<a href="frozen_choices.csv">Lựa chọn được khóa trước chấm</a> · <a href="evaluation.csv">Đủ trạng thái và kết quả</a></li>
<li><a href="summary.csv">Tổng hợp riêng</a> · <a href="common_summary.csv">Giao nhóm trước kỳ</a> ·
<a href="gate.json">Cổng phát triển</a> · <a href="selected_daily.parquet">Replay simulator gốc</a></li>
<li><a href="initial_stock.csv">Tồn đầu hai episode</a> · <a href="protocol.json">Giao thức</a> ·
<a href="run_info.json">Kiểm tra/checksum</a></li></ul>
<p>Nguồn {settings['source']['sensitivity_run']}. Giữ nguyên kết quả cũ.
Trial này chưa thay planner/Streamlit, chưa khóa toàn bộ thí nghiệm hoặc tự coi Mốc 3 đã hoàn thành.</p></html>'''
    (output / "report.html").write_text(html, encoding="utf-8")


def run_trial(config_path=DEFAULT_CONFIG, output_root=OUTPUT_ROOT):
    with Path(config_path).open("rb") as stream:
        settings = tomllib.load(stream)
    config, init = settings["experiment"], settings["initialization"]
    run_id = settings["source"]["sensitivity_run"]
    if (not re.fullmatch(r"[0-9a-f]{32}", run_id) or config != {
            "split": "valid", "lead_time_days": 3, "calibration_days": 84, "evaluation_days": 84,
            "target_fill_rate": .95, "annual_holding_rate": .2, "fixed_order_cost": 0., "methods": list(METHODS)}
            or init != {"history_days": 56, "cover_days": 7, "safety_multiplier": 2., "initial_pipeline": "empty"}
            or settings["selection"]["no_feasible_action"] != "no_recommendation"
            or settings["selection"]["no_demand_action"] != "no_recommendation"
            or settings["selection"]["rule"] != "minimum_cost_meeting_target_then_lower_fill_fewer_orders_candidate_id"
            or settings["adoption_gate"] != {"baseline": "historical", "require_nonempty_common_calibration_cohort": True,
                "require_no_fewer_target_met": True, "require_no_lower_macro_fill": True,
                "require_no_lower_pooled_fill": True, "require_strictly_lower_total_cost": True}):
        raise ValueError("Trial 1 requires the complete predeclared protocol; do not silently change its meaning")
    print("[1/5] Verifying archived thresholds and validation-only inputs", flush=True)
    source = SOURCE_ROOT / run_id
    info = verify_saved_sensitivity_run(source)
    info_hash = sha256(source / "run_info.json")
    protocol = json.loads((source / "protocol.json").read_text(encoding="utf-8"))
    if protocol.get("test_evaluated") is not False or protocol["sensitivity"]["split"] != "valid":
        raise ValueError("Need a declared validation-only source")
    if sha256(LONG_PATH) != protocol["input_sha256"]:
        raise ValueError("Input differs from archived data")
    split = SplitConfig(**protocol["split"])
    if split.first_day != 1 or split.valid_end - split.train_end != 168:
        raise ValueError("Trial requires the declared complete 168-day M5 validation period")
    cutoff = split.train_end + config["calibration_days"]
    days = [f"d_{day}" for day in range(1, split.valid_end + 1)]
    long = pd.read_parquet(LONG_PATH, columns=["id", "d", "date", "sales", "sell_price"], filters=[("d", "in", days)])
    data = prepare_calibration_data(long, split)
    folder = source / "lead_03"
    grid = pd.read_csv(folder / "candidate_grid.csv", float_precision="round_trip")
    with np.load(folder / "thresholds.npz", allow_pickle=False) as cached:
        levels, actions, initial = cached["levels"], cached["actions"], cached["initial"]
        if tuple(cached["ids"]) != data["ids"]:
            raise ValueError("Threshold array series order differs from labels")
    if levels.shape != (len(grid), len(data["ids"]), 168) or actions.shape != levels.shape or len(grid) != 108:
        raise ValueError("Need the unexpanded archived 108-candidate grid")
    calibration = load_calibration_config(source / "snapshot/configs/inventory_calibration.toml")
    if not np.array_equal(initial, initial_from_past(data["demand"], split.train_end - 1, 3)):
        raise ValueError("Archived initial state differs from the declared past-only initialization")
    eval_initial = initial_from_past(data["demand"], cutoff - 1, 3)
    costs = InventoryCostConfig(HoldingCostConfig(.2, protocol["costs"]["holding"]["days_per_year"]), 0.)
    output = Path(output_root) / uuid4().hex
    output.mkdir(parents=True, exist_ok=False)
    receipt = {"schema_version": 1, "run_id": output.name, "status": "RUNNING", "source_run": run_id,
               "model_trained": False, "inventory_simulated": True, "test_evaluated": False,
               "selection_uses_evaluation_labels": False, "independent_test": False}
    try:
        write_json(output / "protocol.json", {"settings": settings, "source_protocol": protocol,
                    "source_info_sha256": info_hash, "selection_last_day": cutoff,
                    "evaluation_first_day": cutoff + 1, "evaluation_last_day": split.valid_end,
                    "episode_state_rule": "separate_common_past_only_stock_snapshots_with_empty_pipeline"})
        print("[2/5] Calibrating existing candidates on the first 84 validation days", flush=True)
        candidates = calibrate_past_episode(data, split, calibration, levels, actions, grid, initial, costs, cutoff)
        candidates.to_parquet(output / "calibration_candidates.parquet", index=False)
        choices = select_from_past(candidates, .95)
        choices["selection_last_day"] = cutoff
        choices.to_csv(output / "frozen_choices.csv", index=False)
        frozen_hash = sha256(output / "frozen_choices.csv")
        print("[3/5] Evaluating frozen choices on the later 84 days from common past-only stock", flush=True)
        evaluation_candidates = candidate_results(data, replace(split, train_end=cutoff), calibration,
            levels[:, :, 84:], actions[:, :, 84:], grid, eval_initial, costs)
        evaluated = attach_evaluation(choices, evaluation_candidates, .95)
        evaluated.to_csv(output / "evaluation.csv", index=False)
        summary = summarize_evaluation(evaluated)
        gate, common_summary = adoption_gate(evaluated)
        summary.to_csv(output / "summary.csv", index=False)
        common_summary.to_csv(output / "common_summary.csv", index=False)
        write_json(output / "gate.json", gate)
        print("[4/5] Replaying every unique frozen choice with canonical simulator/metrics", flush=True)
        ledgers, count = replay_choices(choices, evaluation_candidates, data, cutoff + 1, split.valid_end, 3,
            grid, levels, actions, eval_initial, costs, .95, split.train_end + 1)
        ledgers.to_parquet(output / "selected_daily.parquet", index=False)
        pd.DataFrame({"id": data["ids"], "calibration_initial_stock": initial,
                      "evaluation_initial_stock": eval_initial}).to_csv(output / "initial_stock.csv", index=False)
        write_report(output, summary, common_summary, gate, choices, settings)
        for name in ("src/simulation/policy_selection.py", "src/simulation/run_policy_selection.py",
                     "src/simulation/calibration.py", "src/simulation/run_calibration.py",
                     "src/simulation/inventory.py", "src/simulation/metrics.py", "tests/test_policy_selection.py",
                     "docs/week10_policy_selection.md", "requirements-lock.txt"):
            destination = output / "snapshot" / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(REPO_ROOT / name, destination)
        destination = output / "snapshot/configs/inventory_policy_selection.toml"
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(config_path, destination)
        print("[5/5] Checking frozen choices, source hashes and complete result coverage", flush=True)
        if sha256(output / "frozen_choices.csv") != frozen_hash or len(evaluated) != 4 * len(data["ids"]):
            raise ValueError("Frozen choice file changed or a series/method was lost")
        if sha256(source / "run_info.json") != info_hash or sha256(LONG_PATH) != protocol["input_sha256"]:
            raise ValueError("Source metadata/input changed during trial")
        for name, digest in info["artifact_sha256"].items():
            if sha256(source / name) != digest:
                raise ValueError("Archived source changed during trial")
        receipt.update(status="FINISHED", n_series=len(data["ids"]), n_calibration_candidates=len(candidates),
                       n_choices=len(choices), n_canonical_paths=count, adoption_gate_passed=gate["passed"],
                       frozen_choices_sha256=frozen_hash,
                       artifact_sha256={p.relative_to(output).as_posix(): sha256(p) for p in output.rglob("*") if p.is_file()})
    except Exception as error:
        receipt.update(status="FAILED", error=f"{type(error).__name__}: {error}")
        raise
    finally:
        write_json(output / "run_info.json", receipt)
    print(f"Policy selection run: {output.name}; status: FINISHED; source: {run_id}")
    print(f"Series: {len(data['ids'])}; calibration candidate paths: {len(candidates)}; choices: {len(choices)}; canonical paths: {count}")
    print(f"Development adoption gate passed: {gate['passed']}; test evaluated: false; no model training")
    print(f"Open report: {output / 'report.html'}")
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    run_trial(parser.parse_args().config)


if __name__ == "__main__":
    main()
