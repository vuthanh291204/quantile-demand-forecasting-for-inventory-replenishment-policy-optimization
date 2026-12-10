"""Evaluate a causal rolling residual correction for 10-day quantile forecasts.

This validation-only experiment keeps the selected sales-group quantile and
3-day reorder point fixed. At each decision origin, it estimates a
nonnegative quantile of recent, fully observed 10-day forecast residuals and
adds that amount to the 10-day order-up-to forecast. It never reads test rows.

Run:
    python -m src.simulation.evaluate_recent_quantile_correction
"""

from __future__ import annotations

import argparse
import json
import tomllib
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import numpy as np
import pandas as pd

from src.data.split import LONG_PATH, REPO_ROOT, load_config
from src.forecast.quantile_model import quantile_name
from src.simulation.calibration import (
    build_candidate_levels,
    load_calibration_config,
    prepare_calibration_data,
    simulate_candidates,
)
from src.simulation.metrics import load_inventory_cost_config

DEFAULT_CONFIG = REPO_ROOT / "configs" / "inventory_recent_quantile_correction.toml"
CALIBRATION_ROOT = REPO_ROOT / "reports" / "simulation" / "week6_calibration"
SEGMENTATION_ROOT = REPO_ROOT / "reports" / "simulation" / "week10_segmentation"
FORECAST_ROOT = REPO_ROOT / "data" / "processed" / "inventory_validation"
OUTPUT_ROOT = REPO_ROOT / "reports" / "simulation" / "week10_recent_residual_calibration"
GROUPS = ("low", "middle", "high")


def _read_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def _resolve_project_path(value: str) -> Path:
    path = Path(value)
    return path if path.is_absolute() else REPO_ROOT / path


def load_experiment_config(path: Path) -> dict:
    with path.open("rb") as file:
        raw = tomllib.load(file)
    experiment, selection = raw["experiment"], raw["selection"]
    q_by_group = experiment["quantile_by_group"]
    if set(q_by_group) != set(GROUPS):
        raise ValueError(f"quantile_by_group must contain exactly {GROUPS}")
    for group, q in q_by_group.items():
        if isinstance(q, bool) or not isinstance(q, (int, float)) or not 0 < q < 1:
            raise ValueError(f"Invalid quantile for group {group}: {q!r}")
    windows = experiment["recent_window_days"]
    if not windows or windows != sorted(set(windows)) or min(windows) < 10:
        raise ValueError("recent_window_days must be unique, increasing, and >= 10")
    minimum = experiment["minimum_residuals"]
    if isinstance(minimum, bool) or not isinstance(minimum, int) or minimum < 1:
        raise ValueError("minimum_residuals must be a positive integer")
    for key in (
        "overall_pooled_fill_min", "overall_macro_fill_min",
        "group_pooled_fill_min", "group_macro_fill_min",
    ):
        if not 0 < selection[key] <= 1:
            raise ValueError(f"{key} must be in (0, 1]")
    return raw


def _load_validation_inputs(config: dict):
    split = load_config()
    experiment = config["experiment"]
    source_id = experiment["source_calibration_run_id"]
    source_dir = CALIBRATION_ROOT / source_id
    info_path, protocol_path = source_dir / "run_info.json", source_dir / "protocol.json"
    if not info_path.is_file() or not protocol_path.is_file():
        raise FileNotFoundError(f"Missing source validation run {source_id}")
    info, protocol = _read_json(info_path), _read_json(protocol_path)
    if info.get("status") != "complete" or info.get("test_evaluated") is not False:
        raise ValueError("Source run must be complete and validation-only")
    if protocol.get("split", {}).get("valid_end") != split.valid_end:
        raise ValueError("Source run validation boundary differs from the current split")
    if protocol.get("test_evaluated") is not False:
        raise ValueError("Source protocol is not marked validation-only")

    cache_key = info.get("forecast_cache_key")
    forecast_path = FORECAST_ROOT / str(cache_key) / "forecasts.parquet"
    if not forecast_path.is_file():
        raise FileNotFoundError(f"Missing cached validation forecasts: {forecast_path}")
    forecasts = pd.read_parquet(forecast_path)

    # Only request train+validation day keys; test sales are not materialized.
    allowed_days = [f"d_{day}" for day in range(split.first_day, split.valid_end + 1)]
    long = pd.read_parquet(
        LONG_PATH,
        columns=["id", "d", "date", "sales", "sell_price"],
        filters=[("d", "in", allowed_days)],
    )
    observed_days = set(long["d"].dropna().unique())
    if observed_days != set(allowed_days):
        raise ValueError("Filtered source data do not contain exactly train+validation days")
    if long["d"].str.slice(2).astype(int).max() > split.valid_end:
        raise ValueError("A row after validation_end was loaded")

    segments_path = (
        SEGMENTATION_ROOT / experiment["segments_run_id"] / "training_segments.csv"
    )
    if not segments_path.is_file():
        raise FileNotFoundError(f"Missing train-only sales groups: {segments_path}")
    segments = pd.read_csv(segments_path, usecols=["id", "train_volume_group"])
    if segments["id"].duplicated().any() or not set(segments["train_volume_group"]).issubset(GROUPS):
        raise ValueError("Train-derived group file has duplicate IDs or unexpected group labels")

    calibration_path = _resolve_project_path(protocol["calibration_config"])
    calibration_cfg = load_calibration_config(calibration_path)
    if 3 not in calibration_cfg.period_days or 10 not in calibration_cfg.period_days:
        raise ValueError("Source forecasts must include 3-day and 10-day horizons")
    q_values = set(experiment["quantile_by_group"].values())
    if not q_values.issubset(calibration_cfg.quantiles):
        raise ValueError("Selected group quantiles are not present in source forecasts")
    data = prepare_calibration_data(long, split)
    return split, info, protocol, forecasts, calibration_cfg, data, segments


def _quantile_candidate_index(records: pd.DataFrame, q: float) -> int:
    match = records.index[
        records["policy"].eq("quantile")
        & records["quantile"].eq(q)
        & records["order_cover_days"].eq(7)
        & records["forecast_scale"].eq(1.0)
    ]
    if len(match) != 1:
        raise ValueError(
            f"Expected one q={q:g}, cover=7, scale=1 candidate; found {len(match)}"
        )
    return int(match[0])


def _actual_cumulative_10(data: dict, split, origins: np.ndarray) -> np.ndarray:
    demand = data["demand"]
    prefix = np.pad(np.cumsum(demand, axis=1, dtype=np.int64), ((0, 0), (1, 0)))
    start = origins - split.first_day + 1
    end = origins + 10 - split.first_day + 1
    known = end <= demand.shape[1]
    values = np.full((len(data["ids"]), len(origins)), np.nan, dtype=float)
    values[:, known] = prefix[:, end[known]] - prefix[:, start[known]]
    return values


def _forecast_matrix(
    forecasts: pd.DataFrame, ids: tuple[str, ...], origins: np.ndarray, q: float
) -> np.ndarray:
    column = f"{quantile_name(q)}_sum"
    block = forecasts.loc[
        forecasts["period_days"].eq(10), ["id", "origin_day", column]
    ]
    if block.duplicated(["id", "origin_day"]).any():
        raise ValueError("Duplicate 10-day forecast keys")
    matrix = block.pivot(index="id", columns="origin_day", values=column).reindex(
        index=ids, columns=origins
    )
    values = matrix.to_numpy(dtype=float)
    if not np.isfinite(values).all() or (values < 0).any():
        raise ValueError(f"Invalid values in {column}")
    return values


def _rolling_offsets(
    residuals: np.ndarray,
    groups: np.ndarray,
    origins: np.ndarray,
    q_by_group: dict,
    window_days: int,
    minimum_residuals: int,
) -> dict:
    offsets = {group: np.zeros(len(origins), dtype=float) for group in GROUPS}
    counts = {group: np.zeros(len(origins), dtype=np.int64) for group in GROUPS}
    for j, current_origin in enumerate(origins):
        eligible = (
            (origins + 10 <= current_origin)
            & (origins >= current_origin - window_days + 1)
        )
        past_columns = np.flatnonzero(eligible)
        if not len(past_columns):
            continue
        for group in GROUPS:
            sku_rows = np.flatnonzero(groups == group)
            sample = residuals[np.ix_(sku_rows, past_columns)].ravel()
            sample = sample[np.isfinite(sample)]
            counts[group][j] = len(sample)
            if len(sample) < minimum_residuals:
                continue
            # "higher" chooses an observed residual and is conservative for ties.
            correction = float(np.quantile(sample, q_by_group[group], method="higher"))
            offsets[group][j] = max(0.0, correction)
    return {"offsets": offsets, "counts": counts}


def _coverage_metrics(
    actual: np.ndarray,
    raw: np.ndarray,
    groups: np.ndarray,
    q_by_group: dict,
    offsets: dict[str, np.ndarray],
    scenario: str,
) -> list[dict]:
    known = np.isfinite(actual)
    rows = []
    for scope in ("overall", *GROUPS):
        sku_mask = np.ones(len(groups), dtype=bool) if scope == "overall" else groups == scope
        actual_block, raw_block, valid = actual[sku_mask], raw[sku_mask], known[sku_mask]
        selected_groups = groups[sku_mask]
        offset_block = np.vstack([offsets[group] for group in selected_groups])
        adjusted = raw_block + offset_block
        raw_hit = (actual_block <= raw_block) & valid
        adjusted_hit = (actual_block <= adjusted) & valid
        per_sku_n = valid.sum(axis=1)
        raw_per_sku = np.divide(
            raw_hit.sum(axis=1), per_sku_n,
            out=np.full(len(per_sku_n), np.nan), where=per_sku_n > 0,
        )
        adjusted_per_sku = np.divide(
            adjusted_hit.sum(axis=1), per_sku_n,
            out=np.full(len(per_sku_n), np.nan), where=per_sku_n > 0,
        )
        n_rows = int(valid.sum())
        rows.append({
            "scenario": scenario,
            "scope": scope,
            "nominal_q": None if scope == "overall" else q_by_group[scope],
            "forecast_rows": n_rows,
            "raw_coverage_pooled": float(raw_hit.sum() / n_rows) if n_rows else None,
            "adjusted_coverage_pooled": float(adjusted_hit.sum() / n_rows) if n_rows else None,
            "raw_coverage_macro": float(np.nanmean(raw_per_sku)) if n_rows else None,
            "adjusted_coverage_macro": float(np.nanmean(adjusted_per_sku)) if n_rows else None,
        })
    return rows


def _inventory_metrics(
    data: dict,
    split,
    groups: np.ndarray,
    initial_stock: np.ndarray,
    reorder: np.ndarray,
    action_stack: np.ndarray,
    scenario_names: list[str],
) -> list[dict]:
    first_index = split.train_end - split.first_day + 1
    demand = data["demand"][:, first_index:]
    closed = data["closed"][first_index:]
    n_scenarios = len(scenario_names)
    levels = np.broadcast_to(reorder, (n_scenarios, *reorder.shape)).copy()
    totals = simulate_candidates(
        demand, initial_stock, 3, levels, action_stack,
        np.zeros(n_scenarios, dtype=bool), closed,
    )
    total_demand = demand.sum(axis=1)
    unit_fill = np.divide(
        totals["total_fulfilled"], total_demand[None, :],
        out=np.full((n_scenarios, len(total_demand)), np.nan, dtype=float),
        where=total_demand[None, :] > 0,
    )
    costs = load_inventory_cost_config()
    coefficient = (
        data["prices"] * costs.holding.annual_holding_rate / costs.holding.days_per_year
    )
    holding = totals["closing_stock_unit_days"] * coefficient[None, :]
    ordering = totals["n_orders"] * costs.fixed_order_cost

    rows = []
    for i, scenario in enumerate(scenario_names):
        active = total_demand > 0
        rows.append({
            "scenario": scenario,
            "scope": "overall",
            "n_skus": int(len(total_demand)),
            "positive_demand_skus": int(active.sum()),
            "pooled_fill": float(totals["total_fulfilled"][i].sum() / total_demand.sum()),
            "macro_fill": float(np.nanmean(unit_fill[i])),
            "total_cost_usd": float((holding[i] + ordering[i]).sum()),
            "holding_cost_usd": float(holding[i].sum()),
            "ordering_cost_usd": float(ordering[i].sum()),
            "lost_sales_units": int(totals["total_lost_sales"][i].sum()),
            "n_orders": int(totals["n_orders"][i].sum()),
        })
        for group in GROUPS:
            all_group = groups == group
            active_group = all_group & active
            group_demand = int(total_demand[active_group].sum())
            rows.append({
                "scenario": scenario,
                "scope": group,
                "n_skus": int(all_group.sum()),
                "positive_demand_skus": int(active_group.sum()),
                "pooled_fill": float(
                    totals["total_fulfilled"][i, active_group].sum() / group_demand
                ) if group_demand else None,
                "macro_fill": float(np.nanmean(unit_fill[i, active_group]))
                if active_group.any() else None,
                "total_cost_usd": float((holding[i, all_group] + ordering[i, all_group]).sum()),
                "holding_cost_usd": float(holding[i, all_group].sum()),
                "ordering_cost_usd": float(ordering[i, all_group].sum()),
                "lost_sales_units": int(totals["total_lost_sales"][i, all_group].sum()),
                "n_orders": int(totals["n_orders"][i, all_group].sum()),
            })
    return rows


def _select_scenario(inventory_rows: list[dict], constraints: dict) -> str | None:
    frame = pd.DataFrame(inventory_rows)
    overall = frame.loc[frame["scope"].eq("overall")].set_index("scenario")
    candidates = []
    for scenario in overall.index:
        if (
            overall.loc[scenario, "pooled_fill"] < constraints["overall_pooled_fill_min"]
            or overall.loc[scenario, "macro_fill"] < constraints["overall_macro_fill_min"]
        ):
            continue
        group_rows = frame.loc[
            frame["scenario"].eq(scenario) & frame["scope"].isin(GROUPS)
        ]
        if (
            group_rows["pooled_fill"].lt(constraints["group_pooled_fill_min"]).any()
            or group_rows["macro_fill"].lt(constraints["group_macro_fill_min"]).any()
        ):
            continue
        candidates.append((float(overall.loc[scenario, "total_cost_usd"]), scenario))
    return min(candidates)[1] if candidates else None


def _write_report(
    output: Path,
    protocol: dict,
    inventory: pd.DataFrame,
    coverage: pd.DataFrame,
    selected: str | None,
) -> None:
    overall_inv = inventory.loc[inventory["scope"].eq("overall")]
    overall_cov = coverage.loc[coverage["scope"].eq("overall")]
    lines = [
        "# Hiệu chỉnh sai số gần đây cho dự báo 10 ngày — validation",
        "",
        f"- Run ID: {protocol['run_id']}",
        f"- Nguồn forecast: {protocol['source_calibration_run_id']}",
        f"- Q theo nhóm: low={protocol['quantile_by_group']['low']:.2f}, "
        f"middle={protocol['quantile_by_group']['middle']:.2f}, "
        f"high={protocol['quantile_by_group']['high']:.2f}",
        f"- Cửa sổ residual: {', '.join(map(str, protocol['recent_window_days']))} ngày; "
        f"tối thiểu {protocol['minimum_residuals']} residual đã hoàn tất.",
        "- Phạm vi: validation; không đọc nhãn test.",
        "",
        "## Cách hiệu chỉnh",
        "",
        "Ở ngày quyết định t, với mỗi nhóm doanh số, lấy residual = nhu cầu thật 10 ngày "
        "trừ dự báo q 10 ngày của các origin trước đó mà ngày kết thúc đã đến trước hoặc "
        "đúng t. Trong N ngày gần nhất, lấy phân vị residual cùng mức q của nhóm; phần bù "
        "là giá trị lớn hơn giữa 0 và phân vị residual. Cộng phần bù vào dự báo 10 ngày "
        "rồi làm tròn lên thành S. Ngưỡng s ba ngày giữ nguyên. Các khoảng 10 ngày chồng "
        "lấn, nên đây là hiệu chỉnh thực nghiệm theo chuỗi thời gian, không phải bảo đảm "
        "coverage conformal.",
        "",
        "## Độ phủ dự báo 10 ngày",
        "",
        "| Cách chạy | Độ phủ thô pooled | Độ phủ sau hiệu chỉnh pooled | Macro sau hiệu chỉnh |",
        "|---|---:|---:|---:|",
    ]
    for row in overall_cov.to_dict("records"):
        lines.append(
            f"| {row['scenario']} | {row['raw_coverage_pooled']:.2%} | "
            f"{row['adjusted_coverage_pooled']:.2%} | "
            f"{row['adjusted_coverage_macro']:.2%} |"
        )
    lines += [
        "",
        "Độ phủ overall gộp 297 SKU với các mức q khác nhau; xem forecast_coverage.csv "
        "để đối chiếu riêng từng nhóm với q danh nghĩa.",
        "",
        "## Mô phỏng tồn kho validation",
        "",
        "| Cách chạy | Pooled fill | Macro fill | Chi phí giả định (USD) | Thiếu bán (đơn vị) |",
        "|---|---:|---:|---:|---:|",
    ]
    for row in overall_inv.to_dict("records"):
        lines.append(
            f"| {row['scenario']} | {row['pooled_fill']:.2%} | {row['macro_fill']:.2%} | "
            f"{row['total_cost_usd']:.2f} | {row['lost_sales_units']} |"
        )
    lines += [
        "",
        f"Lựa chọn theo ràng buộc đã khai báo: {selected or 'không có cấu hình đạt'}. "
        "Ràng buộc yêu cầu pooled/macro toàn bộ ít nhất 96%, pooled/macro mỗi nhóm ít "
        "nhất 95%; trong các cấu hình đạt, chọn chi phí thấp nhất.",
        "",
        "## Giới hạn",
        "",
        "Chi phí mô phỏng dùng giá bán M5 làm giá trị hàng, tỷ lệ lưu kho 20%/năm và phí "
        "đặt hàng 0 theo cấu hình hiện tại. Validation đã dùng cho phát triển, không phải "
        "holdout độc lập. Sai số gần đây chỉ phản ứng sau khi kỳ 10 ngày kết thúc, nên "
        "có độ trễ tối đa khoảng 10 ngày. Chưa có kết quả test cho chính sách hiệu chỉnh này.",
        "",
        "Chi tiết từng nhóm và cửa sổ nằm trong inventory_summary.csv, "
        "forecast_coverage.csv và correction_diagnostics.csv.",
        "",
    ]
    (output / "report.md").write_text("\n".join(lines), encoding="utf-8")


def evaluate(config_path: Path = DEFAULT_CONFIG) -> Path:
    config = load_experiment_config(config_path)
    experiment, selection = config["experiment"], config["selection"]
    split, source_info, source_protocol, forecasts, calibration_cfg, data, segments = (
        _load_validation_inputs(config)
    )
    ids = data["ids"]
    origins = np.arange(split.train_end + 1, split.valid_end + 1, dtype=int)
    if set(forecasts["origin_day"]) != set(origins):
        raise ValueError("Forecast origins differ from the frozen validation period")

    segment_by_id = segments.set_index("id")["train_volume_group"].reindex(ids)
    if segment_by_id.isna().any() or len(segments) != len(ids):
        raise ValueError("Training-derived groups do not match the forecast SKU cohort")
    groups = segment_by_id.to_numpy(dtype=str)
    q_by_group = {group: float(experiment["quantile_by_group"][group]) for group in GROUPS}

    levels, actions, records, initial_stock = build_candidate_levels(
        data, split, calibration_cfg, forecasts,
    )
    reorder = np.empty((len(ids), len(origins)), dtype=np.int64)
    q10 = np.empty((len(ids), len(origins)), dtype=float)
    forecast_matrices = {
        q: _forecast_matrix(forecasts, ids, origins, q) for q in set(q_by_group.values())
    }
    for group, q in q_by_group.items():
        candidate = _quantile_candidate_index(records, q)
        sku_rows = np.flatnonzero(groups == group)
        reorder[sku_rows] = levels[candidate, sku_rows]
        q10[sku_rows] = forecast_matrices[q][sku_rows]

    actual10 = _actual_cumulative_10(data, split, origins)
    residuals = actual10 - q10
    scenario_names = ["uncorrected", *[
        f"recent_{window}d" for window in experiment["recent_window_days"]
    ]]
    offsets = {"uncorrected": {group: np.zeros(len(origins)) for group in GROUPS}}
    correction_rows = []
    for window in experiment["recent_window_days"]:
        result = _rolling_offsets(
            residuals, groups, origins, q_by_group, int(window),
            int(experiment["minimum_residuals"]),
        )
        scenario = f"recent_{window}d"
        offsets[scenario] = result["offsets"]
        for group in GROUPS:
            values, counts = result["offsets"][group], result["counts"][group]
            active = counts >= experiment["minimum_residuals"]
            correction_rows.append({
                "scenario": scenario,
                "group": group,
                "q": q_by_group[group],
                "mean_offset_units": float(values.mean()),
                "mean_offset_when_active_units": float(values[active].mean()) if active.any() else 0.0,
                "median_offset_units": float(np.median(values)),
                "max_offset_units": float(values.max()),
                "zero_offset_share": float(np.mean(values == 0)),
                "mean_residual_count": float(counts.mean()),
                "max_residual_count": int(counts.max()),
            })

    action_stack = []
    for scenario in scenario_names:
        correction = np.vstack([offsets[scenario][group] for group in groups])
        action_stack.append(np.maximum(reorder + 1, np.ceil(q10 + correction)).astype(np.int64))
    action_stack = np.stack(action_stack)

    inventory_rows = _inventory_metrics(
        data, split, groups, initial_stock, reorder, action_stack, scenario_names,
    )
    coverage_rows = []
    for scenario in scenario_names:
        coverage_rows.extend(
            _coverage_metrics(actual10, q10, groups, q_by_group, offsets[scenario], scenario)
        )
    selected = _select_scenario(inventory_rows, selection)

    run_id = uuid4().hex
    output = OUTPUT_ROOT / run_id
    output.mkdir(parents=True, exist_ok=False)
    inventory = pd.DataFrame(inventory_rows)
    coverage = pd.DataFrame(coverage_rows)
    corrections = pd.DataFrame(correction_rows)
    inventory.to_csv(output / "inventory_summary.csv", index=False)
    coverage.to_csv(output / "forecast_coverage.csv", index=False)
    corrections.to_csv(output / "correction_diagnostics.csv", index=False)

    holding_cost = load_inventory_cost_config()
    protocol = {
        "run_id": run_id,
        "status": "complete",
        "experiment": "rolling_empirical_quantile_of_matured_10_day_forecast_residuals",
        "source_calibration_run_id": experiment["source_calibration_run_id"],
        "selection_source_run_ids": experiment["selection_source_run_ids"],
        "source_run_was_validation_only": source_info.get("test_evaluated") is False,
        "source_forecast_cache_key": source_info["forecast_cache_key"],
        "segments_run_id": experiment["segments_run_id"],
        "quantile_by_group": q_by_group,
        "recent_window_days": experiment["recent_window_days"],
        "minimum_residuals": experiment["minimum_residuals"],
        "residual_rule": (
            "actual 10-day demand minus same-q forecast; empirical q quantile "
            "with method=higher; clipped below at zero"
        ),
        "causal_rule": "prior origins u with u+10 <= current origin t and u >= t-N+1",
        "forecast_period_days": 10,
        "reorder_point_period_days": 3,
        "split": {"train_end": split.train_end, "valid_end": split.valid_end},
        "validation_skus": len(ids),
        "validation_days": len(origins),
        "forecast_origins_scored_per_sku": int(np.isfinite(actual10).sum(axis=1).min()),
        "test_evaluated": False,
        "selected_on_validation": selected,
        "selection_constraints": selection,
        "input_day_filter": f"d_{split.first_day} through d_{split.valid_end} only",
        "source_protocol_selection_scope": source_protocol.get("selection_scope"),
        "cost_assumptions": {
            "annual_holding_rate": holding_cost.holding.annual_holding_rate,
            "days_per_year": holding_cost.holding.days_per_year,
            "fixed_order_cost_usd": holding_cost.fixed_order_cost,
            "unit_value_proxy": "M5 sell_price at train_end",
        },
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    (output / "protocol.json").write_text(json.dumps(protocol, indent=2), encoding="utf-8")
    _write_report(output, protocol, inventory, coverage, selected)
    print(f"Validation run: {run_id}; status=complete")
    print("Forecast coverage (10-day cumulative):")
    print(coverage.to_string(index=False))
    print("Inventory simulation:")
    print(inventory.to_string(index=False))
    print(f"Selected on validation: {selected or 'none'}")
    print("Test evaluated: false")
    print(f"Output directory: {output}")
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    args = parser.parse_args()
    evaluate(args.config)


if __name__ == "__main__":
    main()
