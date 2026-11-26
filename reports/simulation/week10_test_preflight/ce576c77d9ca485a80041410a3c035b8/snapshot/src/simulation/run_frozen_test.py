"""Prepare test execution by default; --execute requires committed, sealed code.

Run preparation: python -m src.simulation.run_frozen_test
Only after student confirmation and commit: python -m src.simulation.run_frozen_test --execute
"""

from __future__ import annotations

import argparse
import shutil
from dataclasses import asdict, replace
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import mlflow
import numpy as np
import pandas as pd

from src.data.features import FeatureConfig, prepare_forecast_frame
from src.data.split import REPO_ROOT
from src.forecast.cumulative_quantiles import (
    fit_cumulative_quantiles,
    predict_cumulative_batch,
)
from src.forecast.demo_artifacts import sha256
from src.forecast.inventory_validation import validate_validation_forecasts
from src.forecast.quantile_model import QuantileConfig
from src.simulation.calibration import prepare_calibration_data
from src.simulation.frozen_test import (
    attach_frozen_results,
    build_frozen_levels,
    forecast_window,
    simulate_frozen_paths,
    summarize_frozen_test,
)
from src.simulation.frozen_test_sources import (
    PROTOCOL,
    audit_past_test_state,
    ensure_execution_committed,
    execution_git_state,
    execution_hashes,
    load_test_context,
    load_test_settings,
    verify_context_unchanged,
)
from src.simulation.holding_cost import HoldingCostConfig
from src.simulation.metrics import InventoryCostConfig
from src.simulation.reproduction import load_validation_with_calendar
from src.simulation.run_policy_selection import write_json
from src.tracking import configure_tracking, load_tracking_config

DEFAULT_CONFIG = REPO_ROOT / "configs/inventory_test.toml"
PREFLIGHT_ROOT = REPO_ROOT / "reports/simulation/week10_test_preflight"
TEST_ROOT = REPO_ROOT / "reports/simulation/week10_test"


def fit_test_forecasts(long, split, model_cfg, features, periods, refit_days, tracking, directory):
    """New weights at past-only cutoffs; no model/parameter selection on test."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    _, experiment = configure_tracking(tracking)
    numbers = long.d.str.slice(2).astype(int)
    parts, windows = [], []
    with mlflow.start_run(experiment_id=experiment, run_name="frozen-inventory-test-forecasts",
                         tags={"stage": "frozen_inventory_test_forecasts", "parameter_selection": "validation_only"}) as run:
        starts = list(range(split.valid_end + 1, split.last_day + 1, refit_days))
        for number, first in enumerate(starts, 1):
            cutoff, last = first - 1, min(first + refit_days - 1, split.last_day)
            print(f"Test forecast block {number}/{len(starts)}: fit through d_{cutoff}; decisions d_{first}..d_{last}", flush=True)

            def save_model(name, model, end=cutoff):
                mlflow.log_text(model.booster_.model_to_string(), f"models/d_{end}/{name}.txt")

            bundle, info = fit_cumulative_quantiles(long.loc[numbers.le(cutoff)].copy(), cutoff, periods, model_cfg, features, save_model)
            if info["fit_end_day"] != cutoff or info["max_training_target_day"] > cutoff:
                raise ValueError("Test fitting used labels after the cutoff")
            # Every earlier origin in this batch still receives causal origin features.
            redacted = prepare_forecast_frame(long, last, max(periods))
            parts.append(predict_cumulative_batch(bundle, redacted, list(range(first, last + 1))))
            windows.append(info)
            mlflow.log_dict(bundle.category_levels, f"models/d_{cutoff}/category_levels.json")
        forecasts = pd.concat(parts, ignore_index=True).sort_values(["id", "origin_day", "period_days"]).reset_index(drop=True)
        validate_validation_forecasts(forecasts, long.id.unique(), forecast_window(split), periods, model_cfg.quantiles, refit_days)
        numeric = [name for name in forecasts if name.startswith("q") and "_sum" in name]
        if not np.isfinite(forecasts[numeric].to_numpy(float)).all():
            raise ValueError("Nonfinite raw or repaired test forecast")
        forecasts.to_parquet(directory / "forecasts.parquet", index=False)
        info = {"forecast_run_id": run.info.run_id, "fit_windows": windows, "forecast_rows": len(forecasts),
            "n_model_fits": len(windows) * len(model_cfg.quantiles), "hyperparameter_selection": "validation_only",
            "forecast_config": asdict(model_cfg), "features": asdict(features), "split": asdict(split),
            "forecasts_sha256": sha256(directory / "forecasts.parquet")}
        write_json(directory / "forecast_manifest.json", info)
        mlflow.log_dict(info, "forecast_manifest.json")
        mlflow.log_artifact(str(directory / "forecasts.parquet"))
    return forecasts, info


def training_schedule(context):
    split, cfg = context["split"], context["calibration"]
    return pd.DataFrame([{"lead_time_days": int(lead), "fit_end_day": first - 1,
        "decision_first_day": first, "decision_last_day": min(first + cfg.model_refit_days - 1, split.last_day),
        "period_days": ",".join(map(str, replace(cfg, lead_time_days=int(lead)).period_days)), "model_fits": 3}
        for lead in sorted(context["frozen"].lead_time_days.unique())
        for first in range(split.valid_end + 1, split.last_day + 1, cfg.model_refit_days)])


def snapshot(output, root, names):
    for name in names:
        destination = output / "snapshot" / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / name, destination)


def table(frame):
    return '<div class="scroll">' + frame.to_html(index=False, border=0, na_rep="Không xác định",
        float_format=lambda value: f"{value:.6g}") + '</div>'


def write_preflight_report(output, context, schedule, coverage, paths, state):
    counts = paths.groupby("lead_time_days", as_index=False).size().rename(columns={"size": "unique_frozen_paths"})
    html = f'''<!doctype html><html lang="vi"><meta charset="utf-8"><title>Tuần 10 — Chuẩn bị test tồn kho</title>
<style>body{{font:16px/1.6 system-ui;max-width:1200px;margin:32px auto;padding:0 20px;color:#26343c}}
.scroll{{overflow:auto}}table{{border-collapse:collapse;font-size:13px}}th,td{{padding:7px;border:1px solid #ddd;text-align:right}}</style>
<h1>4C — Kiểm tra trước khi mở test</h1>
<p><b>Chưa đọc nhãn test, chưa huấn luyện hoặc chấm test.</b> Đã kiểm tra nguồn 4A/4B, đủ 81 kịch bản,
297 SKU và trạng thái đầu kỳ được dựng lại chỉ từ số bán/giá tới d_1773. Calendar tới d_1962 biết trước là giả định.</p>
<p>4B đã commit <code>{context['settings']['sources']['reproduction_commit']}</code>.
Mã thực thi hiện đã commit: <b>{state['execution_code_committed']}</b>.
Ở lượt chuẩn bị mã mới, False là đúng: cần sinh viên xác nhận rồi commit trước chế độ --execute.</p>
<h2>Khối lượng đã khóa, chưa chạy test</h2>{table(counts)}
<p>Chỉ chạy đường của các lựa chọn validation đã khóa. Không chạy toàn lưới ứng viên trên test.
Không khuyến nghị vẫn giữ dòng/null; trường hợp test không đạt mục tiêu vẫn được giữ khi chấm sau này.</p>
<h2>Coverage cơ sở từ validation</h2>{table(coverage.loc[coverage.scenario_id.eq('scenario_010')])}
<h2>Lịch huấn luyện cố định, chưa thực hiện</h2>{table(schedule)}
<p>54 lần fit LightGBM tổng theo lịch trên, không dùng điểm test để chọn cây/tham số.
R/Q cố định từ 4A; lịch sử/phân vị cập nhật theo thông tin tới cuối ngày đặt.
Giá bán đại diện giá trị hàng, tồn đầu, L và chi phí vẫn là giả định mô phỏng.</p>
<h2>Điểm dừng</h2><p><b>ready_for_test=False.</b> Đây là kiểm tra chuẩn bị, chưa có seal cho phép chấm.
Sau sinh viên xác nhận/commit mã, chế độ --execute kiểm tra mã khớp HEAD rồi ghi seal trước khi nạp nhãn.
Không sửa nguồn 4A/4B, chưa tạo tag cuối hoặc thay demo.</p>
<p><a href="coverage.csv">Coverage</a> · <a href="test_cohorts.csv">Nhóm biết từ validation</a> ·
<a href="unique_frozen_paths.csv">Đường đã khóa</a> · <a href="training_schedule.csv">Lịch fit</a> ·
<a href="execution_files.json">Hash mã thực thi</a> · <a href="git_state.json">Trạng thái Git</a> ·
<a href="run_info.json">Metadata/checksum</a> · <a href="snapshot/docs/week10_test_protocol.md">Giao thức</a></p></html>'''
    (output / "report.html").write_text(html, encoding="utf-8")


def run_preflight(context, hashes, state, output_root):
    print("[2/4] Reconstructing all initial states from validation history and known calendar", flush=True)
    coverage, cohorts, paths = audit_past_test_state(context)
    output = Path(output_root) / uuid4().hex
    output.mkdir(parents=True, exist_ok=False)
    receipt = {"run_id": output.name, "status": "RUNNING", "stage": "test_preparation_before_execution_seal",
        "source_freeze": context["freeze"].name, "source_reproduction": context["reproduction"].name,
        "test_labels_loaded": False, "test_evaluated": False, "model_trained": False, "ready_for_test": False,
        "execution_code_committed": state["execution_code_committed"], "git_commit": state["commit"]}
    try:
        schedule = training_schedule(context)
        coverage.to_csv(output / "coverage.csv", index=False)
        cohorts.to_csv(output / "test_cohorts.csv", index=False)
        paths.to_csv(output / "unique_frozen_paths.csv", index=False)
        schedule.to_csv(output / "training_schedule.csv", index=False)
        write_json(output / "execution_files.json", hashes)
        write_json(output / "git_state.json", state)
        print("[3/4] Snapshotting the protocol and test executor; no test execution", flush=True)
        snapshot(output, context["root"], [PROTOCOL, "configs/inventory_test.toml", "src/simulation/frozen_test.py",
            "src/simulation/frozen_test_sources.py", "src/simulation/run_frozen_test.py", "tests/test_frozen_test.py"])
        print("[4/4] Verifying immutable sources and pre-test boundaries", flush=True)
        verify_context_unchanged(context, hashes)
        write_preflight_report(output, context, schedule, coverage, paths, state)
        receipt.update(status="FINISHED", n_series=context["frozen"].id.nunique(), n_scenarios=len(context["scenarios"]),
            n_frozen_choices=len(context["frozen"]), n_unique_frozen_paths=len(paths), planned_model_fits=int(schedule.model_fits.sum()),
            artifact_sha256={p.relative_to(output).as_posix(): sha256(p) for p in output.rglob("*") if p.is_file()})
    except Exception as error:
        receipt.update(status="FAILED", error=f"{type(error).__name__}: {error}")
        raise
    finally:
        write_json(output / "run_info.json", receipt)
    print(f"Test preparation run: {output.name}; status: FINISHED")
    print(f"Series: {receipt['n_series']}; scenarios: {receipt['n_scenarios']}; frozen choices: {receipt['n_frozen_choices']}; unique frozen paths: {len(paths)}")
    print(f"Planned model fits: {receipt['planned_model_fits']}; execution code committed: {state['execution_code_committed']}; ready for test: False")
    print("No test labels loaded/model training/test evaluation; student confirmation and code commit required")
    print(f"Open report: {output / 'report.html'}")
    return output


def load_execution_observations(context):
    split, root = context["split"], context["root"]
    # This loader is reachable only after the committed-code gate and persisted seal.
    boundary = SimpleNamespace(first_day=split.first_day, valid_end=split.last_day)
    long = load_validation_with_calendar(root / "data/processed/subset_long.parquet", root / "data/raw/calendar.csv", boundary,
        context["settings"]["test"]["known_calendar_end"] - split.last_day)
    scoring = SimpleNamespace(first_day=split.first_day, train_end=split.valid_end, valid_end=split.last_day,
        closed_month=split.closed_month, closed_day=split.closed_day)
    return long, prepare_calibration_data(long, scoring)


def write_test_report(output, evaluated, summaries, pairs):
    base = summaries.loc[summaries.scenario_id.eq("scenario_010")]
    common = pairs.loc[pairs.baseline.eq("historical")]
    html = f'''<!doctype html><html lang="vi"><meta charset="utf-8"><title>Test tồn kho từ lựa chọn validation đã khóa</title>
<style>body{{font:16px/1.6 system-ui;max-width:1400px;margin:32px auto;padding:0 20px;color:#26343c}}
.scroll{{overflow:auto}}table{{border-collapse:collapse;font-size:13px}}th,td{{padding:7px;border:1px solid #ddd;text-align:right}}</style>
<h1>4C — Test tồn kho với lựa chọn đã khóa</h1>
<p>168 ngày d_1774–d_1941, 297 SKU, đủ 81 kịch bản; {len(evaluated)} dòng SKU/kịch bản/họ.
Mã và nguồn được seal trước khi nạp nhãn. Chỉ chạy cấu hình đã chọn bằng validation; không matcher/chọn lại theo test.</p>
<p>Chi phí lưu kho/đặt hàng, L, tồn đầu và dùng giá bán làm giá trị hàng là giả định mô phỏng.
Không gồm tiền mua hàng/phạt mất bán/thanh lý; đây chưa là tiền tiết kiệm tại kho doanh nghiệp.</p>
<h2>Kịch bản cơ sở</h2>{table(base)}
<p>Nhóm riêng từng họ có thể khác nhau, không so tổng tiền các nhóm riêng để nói tiết kiệm.
Giao nhóm validation giữ cả ca test không đạt. Cùng mục tiêu hiệu chỉnh không bảo đảm cùng fill test.</p>
<h2>Phân vị so lịch sử, đủ lưới đã khóa</h2>{table(common)}
<p>passive_equal_fulfilled_positive_demand chỉ lọc thụ động đường khóa có nhu cầu dương và cùng lượng đáp ứng cả ba họ.
Không yêu cầu test đạt mục tiêu, không chọn ứng viên khác; đây là nhóm hậu kiểm, cần đọc số mẫu và giới hạn.
Nhóm rỗng ghi null; không nội suy. Số ô thắng không phải xác suất hay mẫu độc lập.</p>
<p>No recommendation giữ null kết quả test. Khi đã có lựa chọn nhưng test không nhu cầu, vẫn ghi tiền;
fill/đạt mục tiêu không xác định. Tồn/hàng đang về cuối kỳ giữ trong nhật ký.</p>
<p><a href="evaluation.parquet">Đủ kết quả/trạng thái</a> · <a href="summary.csv">Tổng hợp</a> ·
<a href="paired_summary.csv">So sánh trên cùng nhóm</a> · <a href="frozen_path_outcomes.parquet">Chỉ các đường khóa</a> ·
<a href="execution_seal.json">Seal trước test</a> · <a href="run_info.json">Metadata/checksum</a></p>
<p>Chờ sinh viên xác nhận kết quả trước commit/kết luận cuối/tag. Lệnh này không thay demo hoặc nhận trial chưa đạt là cải tiến.</p></html>'''
    (output / "report.html").write_text(html, encoding="utf-8")


def run_execution(context, hashes, state, output_root):
    ensure_execution_committed(state)  # Must precede any label loader or run output.
    _, cohorts, paths = audit_past_test_state(context)
    verify_context_unchanged(context, hashes)
    output = Path(output_root) / uuid4().hex
    output.mkdir(parents=True, exist_ok=False)
    receipt = {"run_id": output.name, "status": "RUNNING", "stage": "sealed_main_inventory_test",
        "source_freeze": context["freeze"].name, "source_reproduction": context["reproduction"].name,
        "git_commit": state["commit"], "test_labels_loaded": False, "test_label_load_started": False,
        "test_evaluated": False, "ready_for_test": True, "selection_uses_test_results": False}
    try:
        seal = {"schema_version": 1, "git_commit": state["commit"], "execution_code_sha256": hashes,
            "settings": context["settings"], "libraries": context["manifest"]["libraries"],
            "input_sha256": context["manifest"]["input_sha256"], "known_calendar_sha256": context["manifest"]["known_calendar_sha256"],
            "freeze_info_sha256": sha256(context["freeze"] / "run_info.json"),
            "reproduction_info_sha256": sha256(context["reproduction"] / "run_info.json"),
            "frozen_choices_sha256": sha256(context["freeze"] / "frozen_choices.parquet"),
            "test_labels_loaded_at_seal": False, "ready_for_test": True}
        snapshot(output, context["root"], hashes)
        write_json(output / "execution_seal.json", seal)
        receipt["seal_sha256"] = sha256(output / "execution_seal.json")
        receipt["test_label_load_started"] = True
        write_json(output / "run_info.json", receipt)
        print("[2/5] Seal persisted; loading observations for the causal offline test", flush=True)
        long, data = load_execution_observations(context)
        receipt["test_labels_loaded"] = True
        write_json(output / "run_info.json", receipt)
        protocol = context["manifest"]["source_protocol"]
        model_cfg = QuantileConfig(**{**protocol["forecast"], "quantiles": tuple(protocol["forecast"]["quantiles"])})
        features = FeatureConfig(**protocol["features"])
        tracking = replace(load_tracking_config(), experiment_name="week10-frozen-inventory-test")
        costs = InventoryCostConfig(HoldingCostConfig(.2, protocol["costs"]["holding"]["days_per_year"]), 0.)
        outcomes, fits = [], []
        for lead in sorted(context["frozen"].lead_time_days.unique()):
            print(f"[3/5] Fixed-schedule test forecasts and frozen-path simulation: L={lead}", flush=True)
            cfg = replace(context["calibration"], lead_time_days=int(lead))
            directory = output / f"lead_{lead:02d}"
            forecasts, fit_info = fit_test_forecasts(long, context["split"], model_cfg, features, cfg.period_days,
                cfg.model_refit_days, tracking, directory)
            selected, levels, actions = build_frozen_levels(context["frozen"].loc[context["frozen"].lead_time_days.eq(lead)],
                data, context["split"], cfg, forecasts)
            results, ledger = simulate_frozen_paths(selected, levels, actions, data, context["split"], costs)
            selected.to_csv(directory / "frozen_path_index.csv", index=False)
            np.savez_compressed(directory / "thresholds.npz", levels=levels, actions=actions)
            ledger.to_parquet(directory / "daily_inventory.parquet", index=False)
            outcomes.append(results)
            fits.append(fit_info)
        print("[4/5] Attaching results to all frozen rows; comparing predetermined and passive cohorts", flush=True)
        outcomes = pd.concat(outcomes, ignore_index=True)
        evaluated = attach_frozen_results(context["frozen"], outcomes, cohorts, costs.holding.days_per_year)
        summaries, pairs = summarize_frozen_test(evaluated)
        if len(outcomes) != len(paths) or sum(row["n_model_fits"] for row in fits) != 54:
            raise ValueError("Incomplete frozen paths or fixed model refits")
        evaluated.to_parquet(output / "evaluation.parquet", index=False)
        outcomes.to_parquet(output / "frozen_path_outcomes.parquet", index=False)
        summaries.to_csv(output / "summary.csv", index=False)
        pairs.to_csv(output / "paired_summary.csv", index=False)
        print("[5/5] Verifying seal, unchanged choices, sources and execution code", flush=True)
        verify_context_unchanged(context, hashes)
        if sha256(output / "execution_seal.json") != receipt["seal_sha256"] or execution_git_state(context["root"], hashes) != state:
            raise ValueError("Seal or committed execution version changed")
        write_test_report(output, evaluated, summaries, pairs)
        receipt.update(status="FINISHED", test_evaluated=True, n_series=len(data["ids"]), n_scenarios=len(context["scenarios"]),
            n_frozen_choices=len(evaluated), n_unique_frozen_paths=len(outcomes), n_model_fits=54,
            forecast_rows=sum(row["forecast_rows"] for row in fits),
            artifact_sha256={p.relative_to(output).as_posix(): sha256(p) for p in output.rglob("*") if p.is_file() and p.name != "run_info.json"})
    except Exception as error:
        receipt.update(status="FAILED", error=f"{type(error).__name__}: {error}")
        raise
    finally:
        write_json(output / "run_info.json", receipt)
    print(f"Frozen inventory test run: {output.name}; status: FINISHED; paths: {len(outcomes)}; choices: {len(evaluated)}")
    print("All 81 scenarios evaluated; no test-based parameter selection; no final tag/demo change")
    print(f"Open report: {output / 'report.html'}")
    return output


def run_frozen_test(config_path=DEFAULT_CONFIG, *, execute=False, root=REPO_ROOT, output_root=None):
    root = Path(root)
    settings = load_test_settings(config_path)
    if execute and Path(config_path).resolve() != (root / "configs/inventory_test.toml").resolve():
        raise ValueError("Execution must use the committed default test configuration")
    print("[1/4] Auditing confirmed validation freeze/reproduction and execution code" if not execute else
          "[1/5] Auditing confirmed sources and committed code before seal", flush=True)
    context = load_test_context(root, settings)
    hashes = execution_hashes(context)
    state = execution_git_state(root, hashes)
    if execute:
        return run_execution(context, hashes, state, output_root or TEST_ROOT)
    return run_preflight(context, hashes, state, output_root or PREFLIGHT_ROOT)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--execute", action="store_true", help="only after preparation confirmation and code commit")
    args = parser.parse_args()
    run_frozen_test(args.config, execute=args.execute)


if __name__ == "__main__":
    main()
