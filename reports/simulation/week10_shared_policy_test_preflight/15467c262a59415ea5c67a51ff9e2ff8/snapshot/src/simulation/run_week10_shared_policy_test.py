"""Preflight six validation-frozen inventory policies; execute only after commit/seal.

Default mode reads observations only through d_1773. The --execute mode is
retrospective and evaluates the six fixed rules on d_1774..d_1941 once.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import numpy as np
import pandas as pd

from src.data.features import load_feature_config
from src.data.split import REPO_ROOT, load_config
from src.forecast.demo_artifacts import sha256
from src.forecast.quantile_model import load_quantile_config
from src.simulation.calibration import load_calibration_config, prepare_calibration_data
from src.simulation.frozen_test import build_frozen_levels, simulate_frozen_paths
from src.simulation.metrics import load_inventory_cost_config
from src.simulation.policy_selection import initial_from_past
from src.simulation.reproduction import load_validation_with_calendar
from src.simulation.run_frozen_test import fit_test_forecasts
from src.simulation.run_policy_selection import write_json
from src.tracking import load_tracking_config

CONFIG = REPO_ROOT / "configs/week10_shared_policy_test.toml"
PROTOCOL = "docs/week10_shared_policy_test.md"
PREFLIGHT_ROOT = REPO_ROOT / "reports/simulation/week10_shared_policy_test_preflight"
TEST_ROOT = REPO_ROOT / "reports/simulation/week10_shared_policy_test"
GROUP_NAMES = {0: "low", 1: "middle", 2: "high"}
QUANTILES = (0.40, 0.42, 0.50, 0.60, 0.70)
STRATEGIES = (
    ("quantile_reference", "quantile", "reference"),
    ("historical_reference", "historical", "reference"),
    ("quantile_global", "quantile", "global"),
    ("historical_global", "historical", "global"),
    ("quantile_group", "quantile", "group"),
    ("historical_group", "historical", "group"),
)


def read_config(path=CONFIG):
    import tomllib

    with Path(path).open("rb") as stream:
        return tomllib.load(stream)


def run_git(root, *args):
    return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, text=True).stdout.strip()


def execution_file_hashes(root, settings, group_dir, frontier_dir):
    root = Path(root)
    names = {"requirements-lock.txt", PROTOCOL, "configs/week10_shared_policy_test.toml"}
    for directory in ("src", "app", "tests"):
        names.update(path.relative_to(root).as_posix() for path in (root / directory).rglob("*.py")
                     if "__pycache__" not in path.parts)
    names.update(path.relative_to(root).as_posix() for path in (root / "configs").rglob("*")
                 if path.is_file() and path.suffix in (".toml", ".csv"))
    names.update(settings["sources"][name] for name in
                 ("group_validation_config", "forecast_config", "feature_config", "split_config", "cost_config"))
    names.update(("data/processed/subset_long.parquet", "data/raw/calendar.csv"))
    names.update((group_dir / name).relative_to(root).as_posix() for name in
                 ("protocol.json", "selected_global_parameters.csv", "selected_group_parameters.csv"))
    names.add((frontier_dir / "global_sweep_points.csv").relative_to(root).as_posix())
    return {name: sha256(root / name) for name in sorted(names)}


def execution_git_state(root, hashes):
    tracked = set(run_git(root, "ls-files").splitlines())
    required = {name for name in hashes if not name.startswith("data/")}
    missing = sorted(required - tracked)
    changed = run_git(root, "diff", "HEAD", "--name-only", "--", *sorted(hashes)).splitlines()
    return {"commit": run_git(root, "rev-parse", "HEAD"), "untracked_execution_files": missing,
            "changed_execution_files": changed, "execution_code_committed": not missing and not changed}


def verify_execution_files(root, hashes):
    for name, digest in hashes.items():
        if sha256(Path(root) / name) != digest:
            raise ValueError(f"Execution/source file changed: {name}")


def ensure_execution_committed(state):
    if not state["execution_code_committed"]:
        raise ValueError("Execution requires the reviewed code/config to be tracked and committed with a clean worktree")


def load_observations(context):
    split, root = context["split"], context["root"]
    known_calendar_end = context["settings"]["test"]["known_calendar_end"]
    boundary = SimpleNamespace(first_day=split.first_day, valid_end=split.last_day)
    long = load_validation_with_calendar(root / "data/processed/subset_long.parquet",
        root / "data/raw/calendar.csv", boundary,
        known_calendar_end - split.last_day)
    scoring = SimpleNamespace(first_day=split.first_day, train_end=split.valid_end, valid_end=split.last_day,
        closed_month=split.closed_month, closed_day=split.closed_day)
    return long, prepare_calibration_data(long, scoring)


def verify_validation_sources(root, config):
    sources = config["sources"]
    group_dir = root / "reports/simulation/week10_group_service_validation" / sources["group_validation_run"]
    frontier_dir = root / "reports/simulation/week10_fill_cost_frontier" / sources["frontier_validation_run"]
    group_protocol = json.loads((group_dir / "protocol.json").read_text(encoding="utf-8"))
    if (group_protocol.get("source_calibration_run_id") != sources["group_validation_run"]
            or group_protocol.get("selection_split") != "validation_only"
            or group_protocol.get("test_evaluated") is not False
            or group_protocol.get("service_floor") != 0.955):
        raise ValueError("The selected group policy source is not the declared validation-only run")

    global_rows = pd.read_csv(group_dir / "selected_global_parameters.csv")
    expected_global = {("historical", "safety_multiplier"): config["global"]["historical_safety_multiplier"],
                       ("quantile", "quantile"): config["global"]["quantile"]}
    for (policy, column), expected in expected_global.items():
        rows = global_rows.loc[global_rows.policy.eq(policy) & global_rows.status.eq("selected")]
        if len(rows) != 1 or not np.isclose(float(rows.iloc[0][column]), expected, atol=1e-12, rtol=0):
            raise ValueError(f"Frozen global {policy} parameter does not match validation selection")

    group_rows = pd.read_csv(group_dir / "selected_group_parameters.csv")
    group_values = dict(zip(config["group"]["groups"], config["group"]["quantiles"]))
    history_values = dict(zip(config["group"]["groups"], config["group"]["historical_safety_multipliers"]))
    for policy, column, expected in (("quantile", "quantile", group_values),
                                    ("historical", "safety_multiplier", history_values)):
        for group, value in expected.items():
            rows = group_rows.loc[group_rows.policy.eq(policy) & group_rows.group.eq(group)
                                  & group_rows.status.eq("selected")]
            if len(rows) != 1 or not np.isclose(float(rows.iloc[0][column]), value, atol=1e-12, rtol=0):
                raise ValueError(f"Frozen group {policy}/{group} parameter does not match validation selection")

    points = pd.read_csv(frontier_dir / "global_sweep_points.csv")
    refs = config["reference"]
    qrow = points.loc[points.policy.eq("quantile") & np.isclose(points["quantile"], refs["quantile"])]
    krow = points.loc[points.policy.eq("historical") & np.isclose(
        points.safety_multiplier, refs["historical_safety_multiplier"])]
    if len(qrow) != 1 or len(krow) != 1:
        raise ValueError("Reference q/k points must each be observed once in the refined validation frontier")
    return group_dir, frontier_dir, qrow.iloc[0].to_dict(), krow.iloc[0].to_dict()


def prepare_past_state(context, settings):
    """Load/derive only the common state known by d_1773; no test sales."""
    root, split = context["root"], context["split"]
    calibration = load_calibration_config(root / settings["sources"]["group_validation_config"])
    max_period = calibration.lead_time_days + calibration.order_cover_days[-1]
    prefix = load_validation_with_calendar(root / "data/processed/subset_long.parquet",
        root / "data/raw/calendar.csv", split, max_period)
    data = prepare_calibration_data(prefix, split)
    cutoff = split.valid_end - split.first_day
    initial = initial_from_past(data["demand"], cutoff, calibration.lead_time_days,
        calibration.initial_history_days, calibration.initial_cover_days, calibration.initial_safety_multiplier)
    prices = prefix.loc[prefix.d.eq(f"d_{split.valid_end}"), ["id", "sell_price"]].set_index("id").sell_price
    prices = prices.reindex(data["ids"]).to_numpy(float)
    if not np.isfinite(prices).all() or (prices <= 0).any():
        raise ValueError("Need positive valuation prices known at the test origin")
    groups = pd.read_csv(root / "configs/subset_ids.csv", usecols=["id", "volume_group"])
    if groups.id.duplicated().any() or set(groups.volume_group.unique()) != set(GROUP_NAMES):
        raise ValueError("Need the frozen 297-SKU train-only groups")
    if not groups.groupby("volume_group").size().eq(99).all():
        raise ValueError("Each frozen volume group must contain 99 SKUs")
    group_by_id = groups.assign(group=groups.volume_group.map(GROUP_NAMES)).set_index("id").group
    group_by_id = group_by_id.reindex(data["ids"])
    if group_by_id.isna().any() or len(data["ids"]) != 297:
        raise ValueError("Past-only state and frozen group assignments must cover the same 297 SKUs")
    state = pd.DataFrame({"id": data["ids"], "group": group_by_id.to_numpy(),
                          "test_initial_stock": initial, "test_unit_value": prices,
                          "test_initial_on_order": 0, "test_valuation_day": split.valid_end})
    return state, calibration


def make_candidate_paths(state, settings):
    rows = []
    params = settings
    group_q = dict(zip(params["group"]["groups"], params["group"]["quantiles"]))
    group_k = dict(zip(params["group"]["groups"], params["group"]["historical_safety_multipliers"]))
    for strategy, policy, scope in STRATEGIES:
        for row in state.itertuples(index=False):
            if scope == "reference":
                q = params["reference"]["quantile"] if policy == "quantile" else np.nan
                k = params["reference"]["historical_safety_multiplier"] if policy == "historical" else np.nan
            elif scope == "global":
                q = params["global"]["quantile"] if policy == "quantile" else np.nan
                k = params["global"]["historical_safety_multiplier"] if policy == "historical" else np.nan
            else:
                q = group_q[row.group] if policy == "quantile" else np.nan
                k = group_k[row.group] if policy == "historical" else np.nan
            rows.append({"strategy": strategy, "scope": scope, "group": row.group, "id": row.id,
                "lead_time_days": params["test"]["lead_time_days"], "policy": policy,
                "candidate_id": strategy, "history_days": params["test"]["history_days"],
                "safety_multiplier": k, "order_cover_days": params["test"]["order_cover_days"],
                "quantile": q, "forecast_scale": params["test"]["forecast_scale"],
                "validated_recommendation": True, "test_initial_stock": row.test_initial_stock,
                "test_unit_value": row.test_unit_value, "test_initial_on_order": row.test_initial_on_order,
                "test_valuation_day": row.test_valuation_day, "test_fixed_reorder_point": np.nan,
                "test_fixed_order_quantity": np.nan})
    result = pd.DataFrame(rows).sort_values(["strategy", "id"]).reset_index(drop=True)
    if len(result) != 6 * 297 or result.duplicated(["strategy", "id"]).any():
        raise ValueError("Expected six frozen strategies for every SKU")
    return result


def schedule(split, settings):
    first, last, step = split.valid_end + 1, split.last_day, settings["test"]["refit_days"]
    windows = []
    for index, start in enumerate(range(first, last + 1, step), 1):
        windows.append({"block": index, "fit_end_day": start - 1, "decision_first_day": start,
                        "decision_last_day": min(start + step - 1, last),
                        "quantiles": ",".join(f"{q:.2f}" for q in QUANTILES),
                        "model_fits": len(QUANTILES)})
    return pd.DataFrame(windows)


def report_preflight(output, settings, state, paths, windows, source_q, source_k, git_state):
    counts = state.groupby("group", as_index=False).agg(n_skus=("id", "size"),
        initial_stock_mean=("test_initial_stock", "mean"), unit_value_mean=("test_unit_value", "mean"))
    rules = paths[["strategy", "policy", "scope", "quantile", "safety_multiplier"]].drop_duplicates()
    rule_table = "```text\n" + rules.to_string(index=False, float_format=lambda value: f"{value:.2f}") + "\n```"
    group_table = "```text\n" + counts.to_string(index=False, float_format=lambda value: f"{value:.2f}") + "\n```"
    fit_table = "```text\n" + windows.to_string(index=False) + "\n```"
    text = f"""# Preflight: test hồi cứu chính sách tồn kho tuần 10

Trạng thái: **chưa đọc nhãn test, chưa fit mô hình, chưa mô phỏng/chấm test**.
Đây là đánh giá hồi cứu vì giai đoạn d_1774–d_1941 từng được xem trong các phân tích trước.

## Sáu ứng viên đã đối chiếu với validation

{rule_table}

Điểm q=.42 validation: pooled fill {source_q['pooled_fill_rate']:.4%}, chi phí ${source_q['total_cost_usd']:.2f}.
Điểm k=.45 validation: pooled fill {source_k['pooled_fill_rate']:.4%}, chi phí ${source_k['total_cost_usd']:.2f}.
Lựa chọn toàn cục/theo nhóm được khóa từ validation run `{settings['sources']['group_validation_run']}` với sàn 95,5%; không chọn theo test.

## Cohort và trạng thái chung

| Nhóm | SKU | Tồn đầu bình quân | Giá trị đơn vị bình quân |
|---|---:|---:|---:|
{group_table}

Tồn đầu tính bằng dữ liệu đến d_1773, dùng lịch sử 56 ngày, lead 3 ngày,
cover 7 ngày và hệ số an toàn 2. Cả sáu chính sách dùng cùng tồn đầu/giá trị
đơn vị theo SKU; đường ống đầu kỳ rỗng. Giá trị hàng đóng băng ở giá bán d_1773.

## Lịch fit nếu được xác nhận

{fit_table}

Tổng số lần fit kế hoạch: **{int(windows.model_fits.sum())}**. Mỗi cutoff chỉ dùng nhãn
đến cutoff; chọn mô hình/tham số không dùng điểm test. Mục tiêu chấm test là pooled
fill 95%, cùng với macro/group fill, chi phí, số đơn và tồn bình quân. Bootstrap
ghép cặp theo SKU: 10.000 lần, seed 29.

## Cổng trước khi nạp test

- Mã thực thi đã commit tại HEAD: **{git_state['execution_code_committed']}**.
- Cần sinh viên xem báo cáo này và xác nhận trước khi commit runner.
- Sau commit, chạy `--execute --preflight-run-id {output.name}` một lần.
- Chế độ execute kiểm tra lại seal/hash và ghi seal trước khi nạp nhãn.

Số ứng viên: 6; đường mô phỏng dự kiến: {len(paths)}; test_evaluated=false.
"""
    (output / "report.md").write_text(text, encoding="utf-8")


def snapshot(output, root, names):
    for name in names:
        dest = output / "snapshot" / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / name, dest)


def run_preflight(context, settings, hashes, git_state, output_root):
    group_dir, frontier_dir, source_q, source_k = verify_validation_sources(context["root"], settings)
    state, _ = prepare_past_state(context, settings)
    paths = make_candidate_paths(state, settings)
    windows = schedule(context["split"], settings)
    output = Path(output_root) / uuid4().hex
    output.mkdir(parents=True, exist_ok=False)
    receipt = {"run_id": output.name, "status": "RUNNING", "stage": "frozen_policy_preflight_no_test_labels",
        "test_labels_loaded": False, "test_evaluated": False, "model_trained": False,
        "ready_for_test": False, "execution_code_committed": git_state["execution_code_committed"],
        "git_commit": git_state["commit"], "validation_sources": settings["sources"],
        "execution_file_sha256": hashes, "group_validation_artifact_sha256": {
            name: sha256(group_dir / name) for name in ("protocol.json", "selected_global_parameters.csv", "selected_group_parameters.csv")},
        "frontier_csv_sha256": sha256(frontier_dir / "global_sweep_points.csv")}
    try:
        paths.to_csv(output / "frozen_policy_paths.csv", index=False)
        state.to_csv(output / "common_test_initial_state.csv", index=False)
        windows.to_csv(output / "training_schedule.csv", index=False)
        write_json(output / "execution_files.json", hashes)
        write_json(output / "git_state.json", git_state)
        snapshot(output, context["root"], [PROTOCOL, "configs/week10_shared_policy_test.toml",
            settings["sources"]["group_validation_config"], settings["sources"]["forecast_config"],
            settings["sources"]["feature_config"], settings["sources"]["split_config"],
            settings["sources"]["cost_config"], "configs/subset_ids.csv",
            "src/simulation/run_week10_shared_policy_test.py", "src/simulation/frozen_test.py",
            "src/simulation/run_frozen_test.py"])
        verify_execution_files(context["root"], hashes)
        report_preflight(output, settings, state, paths, windows, source_q, source_k, git_state)
        receipt.update(status="FINISHED", n_series=len(state), n_groups=int(state.group.nunique()),
            n_strategies=len(STRATEGIES), n_frozen_paths=len(paths), planned_model_fits=int(windows.model_fits.sum()),
            test_window=[settings["test"]["first_day"], settings["test"]["last_day"]],
            artifact_sha256={p.relative_to(output).as_posix(): sha256(p) for p in output.rglob("*") if p.is_file()})
    except Exception as error:
        receipt.update(status="FAILED", error=f"{type(error).__name__}: {error}")
        raise
    finally:
        write_json(output / "run_info.json", receipt)
    print(f"Preflight run: {output.name}; status=FINISHED")
    print(f"Strategies: 6; frozen paths: {len(paths)}; planned model fits: {receipt['planned_model_fits']}")
    print(f"Test labels loaded: false; test evaluated: false; code committed: {git_state['execution_code_committed']}")
    print(f"Review: {output / 'report.md'}")
    return output


def verify_preflight(context, settings, hashes, preflight_id):
    if not re.fullmatch(r"[0-9a-f]{32}", preflight_id):
        raise ValueError("Preflight run ID must be a 32-character UUID")
    directory = PREFLIGHT_ROOT / preflight_id
    info = json.loads((directory / "run_info.json").read_text(encoding="utf-8"))
    if (info.get("run_id") != preflight_id or info.get("status") != "FINISHED"
            or info.get("test_labels_loaded") is not False or info.get("test_evaluated") is not False
            or info.get("ready_for_test") is not False or info.get("execution_file_sha256") != hashes):
        raise ValueError("Preflight must be complete, test-label-free, and match committed code hashes")
    if info.get("test_window") != [settings["test"]["first_day"], settings["test"]["last_day"]]:
        raise ValueError("Preflight test boundaries do not match the committed protocol")
    for name, digest in info.get("artifact_sha256", {}).items():
        if sha256(directory / name) != digest:
            raise ValueError(f"Preflight artifact checksum mismatch: {name}")
    group_dir, frontier_dir, _, _ = verify_validation_sources(context["root"], settings)
    if ({name: sha256(group_dir / name) for name in ("protocol.json", "selected_global_parameters.csv", "selected_group_parameters.csv")}
            != info["group_validation_artifact_sha256"]
            or sha256(frontier_dir / "global_sweep_points.csv") != info["frontier_csv_sha256"]):
        raise ValueError("Validation selection source changed after preflight")
    current_state, calibration = prepare_past_state(context, settings)
    # The execution data will be reconstructed after the seal; preflight rows remain the frozen choices.
    paths = pd.read_csv(directory / "frozen_policy_paths.csv")
    state = pd.read_csv(directory / "common_test_initial_state.csv")
    if len(paths) != 6 * 297 or len(state) != 297 or paths.test_initial_stock.isna().any():
        raise ValueError("Preflight does not contain the complete frozen cohort/state")
    pd.testing.assert_frame_equal(state.sort_values("id").reset_index(drop=True),
                                  current_state.sort_values("id").reset_index(drop=True),
                                  check_dtype=False, check_exact=True)
    expected_paths = make_candidate_paths(current_state, settings)
    pd.testing.assert_frame_equal(paths, expected_paths, check_dtype=False, check_exact=True)
    return directory, paths, state, calibration


def compute_summaries(outcomes, paths, settings, days_per_year):
    mapping = paths[["strategy", "scope", "policy", "group", "id", "candidate_id"]].drop_duplicates()
    rows = outcomes.merge(mapping, on=["id", "policy", "candidate_id"], validate="one_to_one")
    rows["unit_fill_rate"] = rows.total_fulfilled / rows.total_demand.replace(0, np.nan)
    rows["holding_cost"] = (rows.closing_stock_unit_days * rows.unit_value
                            * settings["test"]["annual_holding_rate"] / days_per_year)
    rows["ordering_cost"] = rows.n_orders * settings["test"]["fixed_order_cost_usd"]
    rows["total_cost"] = rows.holding_cost + rows.ordering_cost
    rows["target_met"] = rows.unit_fill_rate.ge(settings["test"]["target_fill_rate"]).astype("boolean")
    rows.loc[rows.total_demand.eq(0), "target_met"] = pd.NA
    duration = settings["test"]["last_day"] - settings["test"]["first_day"] + 1

    def aggregate(frame, group_cols):
        result = frame.groupby(group_cols, dropna=False).agg(
            n_skus=("id", "nunique"), total_demand=("total_demand", "sum"),
            total_fulfilled=("total_fulfilled", "sum"), total_cost_usd=("total_cost", "sum"),
            holding_cost_usd=("holding_cost", "sum"), ordering_cost_usd=("ordering_cost", "sum"),
            n_orders=("n_orders", "sum"), closing_stock_unit_days=("closing_stock_unit_days", "sum"),
            target_met_skus=("target_met", "sum"), macro_fill=("unit_fill_rate", "mean"),
            no_demand_skus=("total_demand", lambda values: int(values.eq(0).sum())),
        ).reset_index()
        result["pooled_fill"] = result.total_fulfilled / result.total_demand.replace(0, np.nan)
        result["mean_inventory_units_per_sku"] = result.closing_stock_unit_days / (result.n_skus * duration)
        return result

    summary = aggregate(rows, ["strategy", "scope", "policy"])
    by_group = aggregate(rows, ["strategy", "scope", "policy", "group"])
    return rows, summary, by_group


def paired_bootstrap(rows, settings):
    n_boot = int(settings["test"]["bootstrap_replicates"])
    seed = int(settings["test"]["bootstrap_seed"])
    rng = np.random.default_rng(seed)
    ids = sorted(rows.id.unique())
    samples = rng.integers(0, len(ids), size=(n_boot, len(ids)))
    paired = []
    pairs = (("reference", "quantile_reference", "historical_reference"),
             ("global", "quantile_global", "historical_global"),
             ("group", "quantile_group", "historical_group"))
    for scope, q_name, h_name in pairs:
        q = rows.loc[rows.strategy.eq(q_name)].set_index("id").reindex(ids)
        h = rows.loc[rows.strategy.eq(h_name)].set_index("id").reindex(ids)
        if q.total_demand.isna().any() or h.total_demand.isna().any() or not np.array_equal(q.total_demand, h.total_demand):
            raise ValueError("Bootstrap policies must share all 297 SKU test-demand paths")
        q_cost, h_cost = q.total_cost.to_numpy(float), h.total_cost.to_numpy(float)
        q_ful, h_ful = q.total_fulfilled.to_numpy(float), h.total_fulfilled.to_numpy(float)
        demand = q.total_demand.to_numpy(float)
        q_rate, h_rate = q.unit_fill_rate.to_numpy(float), h.unit_fill_rate.to_numpy(float)
        cost_delta = (q_cost[samples] - h_cost[samples]).sum(axis=1)
        pooled_delta = ((q_ful[samples] - h_ful[samples]).sum(axis=1)
                        / demand[samples].sum(axis=1))
        macro_delta = np.nanmean(q_rate[samples], axis=1) - np.nanmean(h_rate[samples], axis=1)
        paired.append({"scope": scope, "quantile_strategy": q_name, "historical_strategy": h_name,
            "n_skus": len(ids), "bootstrap_replicates": n_boot, "seed": seed,
            "cost_difference_usd": float(q_cost.sum() - h_cost.sum()),
            "cost_difference_ci95_low": float(np.percentile(cost_delta, 2.5)),
            "cost_difference_ci95_high": float(np.percentile(cost_delta, 97.5)),
            "pooled_fill_difference_pp": float((q_ful.sum() / demand.sum() - h_ful.sum() / demand.sum()) * 100),
            "pooled_fill_difference_ci95_low_pp": float(np.percentile(pooled_delta, 2.5) * 100),
            "pooled_fill_difference_ci95_high_pp": float(np.percentile(pooled_delta, 97.5) * 100),
            "macro_fill_difference_pp": float((np.nanmean(q_rate) - np.nanmean(h_rate)) * 100),
            "macro_fill_difference_ci95_low_pp": float(np.percentile(macro_delta, 2.5) * 100),
            "macro_fill_difference_ci95_high_pp": float(np.percentile(macro_delta, 97.5) * 100)})
    return pd.DataFrame(paired)


def write_test_report(output, summary, by_group, bootstrap, fits, receipt):
    summary_text = "```text\n" + summary.to_string(index=False, float_format=lambda value: f"{value:.4f}") + "\n```"
    group_text = "```text\n" + by_group.to_string(index=False, float_format=lambda value: f"{value:.4f}") + "\n```"
    boot_text = "```text\n" + bootstrap.to_string(index=False, float_format=lambda value: f"{value:.4f}") + "\n```"
    (output / "report.md").write_text(f"""# Kết quả test hồi cứu — sáu chính sách tồn kho tuần 10

Test đã chấm: **{receipt['test_window'][0]}–{receipt['test_window'][1]}**, 168 ngày, 297 SKU.
Giai đoạn này đã được xem trong các phân tích test trước, nên đây là kết quả hồi cứu,
không phải holdout chưa từng mở. Sáu quy tắc vẫn cố định từ validation; không quét
lưới hoặc chọn lại theo kết quả này.

## Toàn bộ sáu quy tắc

{summary_text}

`pooled_fill` là tổng đơn vị đáp ứng chia tổng nhu cầu; `macro_fill` là trung bình
fill theo SKU. Chi phí chỉ gồm lưu kho và phí đặt hàng theo giả định mô phỏng.

## Theo nhóm doanh số

{group_text}

## Bootstrap ghép cặp theo SKU: Quantile trừ Historical

{boot_text}

Khoảng là percentile 95%, lấy mẫu lại 297 SKU có hoàn lại {bootstrap.bootstrap_replicates.iloc[0]} lần,
seed {bootstrap.seed.iloc[0]}. Đây là độ bất định giữa SKU trong chính giai đoạn đã chấm;
không phải bằng chứng tương đương nếu khoảng chứa 0 và không phản ánh mọi biến động theo thời gian.

## Mô hình và giới hạn

LightGBM đã fit {receipt['n_model_fits']} lần theo cutoff 28 ngày; quantile được fit là
{', '.join(f'{q:.2f}' for q in QUANTILES)}. Mỗi fit chỉ dùng nhãn đến cutoff tương ứng.
Không gồm tiền mua hàng, phạt mất bán hay thanh lý; không suy rộng thành tiền tiết kiệm
thực tế. Đây là đánh giá chính sách tồn kho, không phải so sánh độ chính xác dự báo.

## Tệp truy vết

- `strategy_summary.csv`, `group_summary.csv`, `paired_bootstrap.csv`
- `sku_results.csv`, `daily_inventory.parquet`, `forecast_fit/forecasts.parquet`
- `execution_seal.json`, `forecast_manifest.json`, `run_info.json`
""", encoding="utf-8")


def run_execute(context, settings, hashes, git_state, preflight_id):
    ensure_execution_committed(git_state)
    directory, paths, _state, base_config = verify_preflight(context, settings, hashes, preflight_id)
    verify_execution_files(context["root"], hashes)
    TEST_ROOT.mkdir(parents=True, exist_ok=True)
    started_runs = []
    for prior_info in TEST_ROOT.glob("*/run_info.json"):
        prior = json.loads(prior_info.read_text(encoding="utf-8"))
        if prior.get("test_label_load_started") is True:
            started_runs.append(prior_info.parent.name)
    if started_runs:
        raise ValueError(f"The single retrospective test execution has already started: {started_runs[0]}")
    output = TEST_ROOT / preflight_id
    output.mkdir(parents=True, exist_ok=False)
    receipt = {"run_id": output.name, "status": "RUNNING", "stage": "sealed_week10_shared_policy_test",
        "preflight_run_id": preflight_id, "git_commit": git_state["commit"],
        "test_labels_loaded": False, "test_label_load_started": False, "test_evaluated": False,
        "ready_for_test": True, "selection_uses_test_results": False,
        "test_window": [settings["test"]["first_day"], settings["test"]["last_day"]],
        "n_frozen_strategies": len(STRATEGIES), "n_frozen_paths": len(paths)}
    try:
        seal = {"schema_version": 1, "git_commit": git_state["commit"], "execution_file_sha256": hashes,
            "preflight_run_id": preflight_id, "preflight_run_info_sha256": sha256(directory / "run_info.json"),
            "validation_sources": settings["sources"], "test_settings": settings["test"],
            "selected_strategies": list(STRATEGIES), "test_labels_loaded_at_seal": False,
            "input_sha256": hashes["data/processed/subset_long.parquet"],
            "known_calendar_sha256": hashes["data/raw/calendar.csv"], "ready_for_test": True}
        write_json(output / "execution_seal.json", seal)
        receipt["seal_sha256"] = sha256(output / "execution_seal.json")
        receipt["test_label_load_started"] = True
        write_json(output / "run_info.json", receipt)
        print("Seal saved before loading test labels.", flush=True)
        long, data = load_observations(context)
        receipt["test_labels_loaded"] = True
        write_json(output / "run_info.json", receipt)

        model_cfg = replace(load_quantile_config(context["root"] / settings["sources"]["forecast_config"]),
                            quantiles=QUANTILES, experiment_name="week10-shared-policy-test")
        features = load_feature_config(context["root"] / settings["sources"]["feature_config"])
        test_config = replace(base_config, quantiles=QUANTILES,
                              safety_multipliers=tuple(sorted({0.45, 0.50, 0.75})))
        tracking = replace(load_tracking_config(), experiment_name="week10-shared-policy-test")
        forecast_dir = output / "forecast_fit"
        forecasts, forecast_info = fit_test_forecasts(long, context["split"], model_cfg, features,
            test_config.period_days, settings["test"]["refit_days"], tracking, forecast_dir)
        paths, levels, actions = build_frozen_levels(paths, data, context["split"], test_config, forecasts)
        costs = load_inventory_cost_config(context["root"] / settings["sources"]["cost_config"])
        if (costs.holding.annual_holding_rate != settings["test"]["annual_holding_rate"]
                or costs.fixed_order_cost != settings["test"]["fixed_order_cost_usd"]):
            raise ValueError("Test cost assumptions must match the committed inventory cost config")
        outcomes, ledger = simulate_frozen_paths(paths, levels, actions, data, context["split"], costs)
        outcomes.to_csv(output / "path_outcomes_raw.csv", index=False)
        rows, summary, by_group = compute_summaries(outcomes, pd.read_csv(directory / "frozen_policy_paths.csv"),
            settings, costs.holding.days_per_year)
        bootstrap = paired_bootstrap(rows, settings)
        rows.to_csv(output / "sku_results.csv", index=False)
        summary.to_csv(output / "strategy_summary.csv", index=False)
        by_group.to_csv(output / "group_summary.csv", index=False)
        bootstrap.to_csv(output / "paired_bootstrap.csv", index=False)
        ledger.to_parquet(output / "daily_inventory.parquet", index=False)
        write_json(output / "forecast_manifest.json", forecast_info)
        receipt["n_model_fits"] = forecast_info["n_model_fits"]
        receipt["forecast_rows"] = forecast_info["forecast_rows"]
        verify_execution_files(context["root"], hashes)
        if (sha256(output / "execution_seal.json") != receipt["seal_sha256"]
                or execution_git_state(context["root"], hashes) != git_state):
            raise ValueError("Execution seal/code/source changed during test")
        receipt.update(status="FINISHED", test_evaluated=True, n_series=len(data["ids"]),
            n_strategy_results=len(rows), n_daily_rows=len(ledger))
        write_test_report(output, summary, by_group, bootstrap, forecast_info, receipt)
        receipt["artifact_sha256"] = {p.relative_to(output).as_posix(): sha256(p) for p in output.rglob("*")
                                      if p.is_file() and p.name != "run_info.json"}
    except Exception as error:
        receipt.update(status="FAILED", error=f"{type(error).__name__}: {error}")
        raise
    finally:
        write_json(output / "run_info.json", receipt)
    print(f"Retrospective test run: {output.name}; status=FINISHED")
    print(f"Strategies: 6; SKU paths: {len(rows)}; LightGBM fits: {receipt['n_model_fits']}; test_evaluated=true")
    print(f"Report: {output / 'report.md'}")
    return output


def run(config_path=CONFIG, *, execute=False, preflight_id=None, root=REPO_ROOT):
    root = Path(root)
    settings = read_config(config_path)
    if Path(config_path).resolve() != CONFIG.resolve():
        raise ValueError("Use the committed default Week 10 shared-policy test config")
    split = load_config(root / settings["sources"]["split_config"])
    test = settings["test"]
    if (split.valid_end + 1 != test["first_day"] or split.last_day != test["last_day"]
            or test["known_calendar_end"] < test["last_day"] + 1):
        raise ValueError("Test boundaries must match the committed train/validation split")
    if (split.horizon != 28 or test["refit_days"] != split.horizon or test["lead_time_days"] != 3
            or test["history_days"] != 56 or test["order_cover_days"] != 7):
        raise ValueError("This runner is frozen to the declared Week 10 validation setup")
    calibration = load_calibration_config(root / settings["sources"]["group_validation_config"])
    if (calibration.lead_time_days != test["lead_time_days"]
            or calibration.model_refit_days != test["refit_days"]
            or calibration.initial_history_days != test["history_days"]
            or calibration.initial_cover_days != test["order_cover_days"]):
        raise ValueError("Frozen test assumptions must match the Week 10 validation calibration config")
    costs = load_inventory_cost_config(root / settings["sources"]["cost_config"])
    if (costs.holding.annual_holding_rate != test["annual_holding_rate"]
            or costs.fixed_order_cost != test["fixed_order_cost_usd"]):
        raise ValueError("Frozen test costs must match the committed inventory cost config")
    context = {"root": root, "split": split, "settings": settings}
    group_dir, frontier_dir, _, _ = verify_validation_sources(root, settings)
    hashes = execution_file_hashes(root, settings, group_dir, frontier_dir)
    state = execution_git_state(root, hashes)
    verify_execution_files(root, hashes)
    if execute:
        if not preflight_id:
            raise ValueError("Pass the reviewed --preflight-run-id before execution")
        return run_execute(context, settings, hashes, state, preflight_id)
    return run_preflight(context, settings, hashes, state, PREFLIGHT_ROOT)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true", help="run once after reviewing preflight and committing code")
    parser.add_argument("--preflight-run-id", help="reviewed preflight UUID; required with --execute")
    args = parser.parse_args()
    run(execute=args.execute, preflight_id=args.preflight_run_id)


if __name__ == "__main__":
    main()
