"""Select global and sales-group q/k settings under a common validation floor.

Run after calibration:

    python -m src.simulation.analyze_group_service_validation --calibration-run-id RUN_ID

This analyzer reads validation candidate outcomes only; it never reads test labels.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from src.data.split import REPO_ROOT

CALIBRATION_ROOT = REPO_ROOT / "reports" / "simulation" / "week6_calibration"
OUTPUT_ROOT = REPO_ROOT / "reports" / "simulation" / "week10_group_service_validation"
SERVICE_FLOOR = 0.955
GROUP_NAMES = {0: "low", 1: "middle", 2: "high"}
EXPECTED_Q = [0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90, 0.95, 0.99]
EXPECTED_K = [0.0, 0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 1.75, 2.0, 2.25, 2.5, 2.75, 3.0]


def _assert_protocol(run_dir: Path) -> dict:
    info = json.loads((run_dir / "run_info.json").read_text(encoding="utf-8"))
    protocol = json.loads((run_dir / "protocol.json").read_text(encoding="utf-8"))
    if info.get("status") != "complete" or info.get("test_evaluated") is not False:
        raise ValueError("Expected a completed validation-only calibration run")
    cfg = protocol["calibration"]
    forecast = protocol["forecast"]
    split = protocol["split"]
    if cfg["quantiles"] != EXPECTED_Q or forecast["quantiles"] != EXPECTED_Q:
        raise ValueError("Run does not use the predeclared 13-level shared-q grid")
    if cfg["safety_multipliers"] != EXPECTED_K:
        raise ValueError("Run does not use the predeclared 13-level shared-k grid")
    if cfg["history_days"] != [56] or cfg["order_cover_days"] != [7]:
        raise ValueError("Historical lookback/cover configuration differs from protocol")
    if cfg["lead_time_days"] != 3 or cfg["model_refit_days"] != 28:
        raise ValueError("Lead time/refit schedule differs from protocol")
    if forecast["model_params"].get("n_estimators") != 500:
        raise ValueError("Expected the predeclared 500-tree LightGBM models")
    if (split["train_end"], split["valid_end"]) != (1605, 1773):
        raise ValueError("Validation boundaries differ from the frozen split")
    if protocol["service"]["primary_target"] != 0.95:
        raise ValueError("Underlying calibration target differs from the project protocol")
    return {"run_info": info, "protocol": protocol}


def _read_candidates(run_dir: Path) -> pd.DataFrame:
    candidates = pd.read_csv(run_dir / "candidates_valid.csv")
    required = {
        "candidate_id", "policy", "id", "quantile", "safety_multiplier",
        "total_demand", "total_fulfilled", "total_cost", "unit_fill_rate", "n_orders",
    }
    missing = required.difference(candidates.columns)
    if missing:
        raise ValueError(f"Candidate file is missing fields: {sorted(missing)}")
    candidates = candidates.loc[candidates["policy"].isin(["historical", "quantile"])].copy()
    if candidates.empty:
        raise ValueError("No historical/quantile candidate outcomes found")
    return candidates


def _attach_groups(candidates: pd.DataFrame) -> pd.DataFrame:
    groups = pd.read_csv(REPO_ROOT / "configs" / "subset_ids.csv", usecols=["id", "volume_group"])
    if groups["id"].duplicated().any() or set(groups["volume_group"].unique()) != set(GROUP_NAMES):
        raise ValueError("Frozen train-only sales groups do not match the predeclared 3-group protocol")
    if not groups.groupby("volume_group").size().eq(99).all():
        raise ValueError("Expected 99 frozen SKUs in each sales-volume group")
    merged = candidates.merge(groups, on="id", how="left", validate="many_to_one")
    if merged["volume_group"].isna().any():
        raise ValueError("Candidate SKU is missing its frozen sales-volume group")
    merged["volume_group"] = merged["volume_group"].astype(int)
    merged["group"] = merged["volume_group"].map(GROUP_NAMES)
    return merged


def aggregate_candidates(candidates: pd.DataFrame, grouped: bool) -> pd.DataFrame:
    keys = ["policy", "candidate_id", "quantile", "safety_multiplier"]
    if grouped:
        keys.append("group")
    summary = candidates.groupby(keys, dropna=False, as_index=False).agg(
        n_skus=("id", "nunique"), total_demand=("total_demand", "sum"),
        total_fulfilled=("total_fulfilled", "sum"), macro_fill=("unit_fill_rate", "mean"),
        total_cost_usd=("total_cost", "sum"), n_orders=("n_orders", "sum"),
    )
    summary["pooled_fill"] = summary["total_fulfilled"] / summary["total_demand"]
    return summary


def _rank_candidates(candidates: pd.DataFrame) -> pd.DataFrame:
    feasible = candidates.loc[candidates["pooled_fill"].ge(SERVICE_FLOOR)].copy()
    if feasible.empty:
        return feasible
    parameter = feasible["quantile"].where(feasible["policy"].eq("quantile"), feasible["safety_multiplier"])
    feasible["_parameter"] = parameter
    return feasible.sort_values(
        ["total_cost_usd", "pooled_fill", "_parameter", "candidate_id"],
        ascending=[True, True, True, True], kind="mergesort",
    ).drop(columns="_parameter")


def select_candidates(global_metrics: pd.DataFrame, group_metrics: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    selected_global: list[dict] = []
    for policy in ("historical", "quantile"):
        family = global_metrics.loc[global_metrics["policy"].eq(policy)]
        ranked = _rank_candidates(family)
        if ranked.empty:
            selected_global.append({"scope": "global", "policy": policy, "status": "no_candidate_at_95_5"})
        else:
            row = ranked.iloc[0].to_dict()
            selected_global.append({"scope": "global", "policy": policy, "status": "selected", **row})

    selected_groups: list[dict] = []
    for policy in ("historical", "quantile"):
        for group in ("low", "middle", "high"):
            subset = group_metrics.loc[
                group_metrics["policy"].eq(policy) & group_metrics["group"].eq(group)
            ]
            ranked = _rank_candidates(subset)
            if ranked.empty:
                best = subset.sort_values(
                    ["pooled_fill", "total_cost_usd", "candidate_id"],
                    ascending=[False, True, True], kind="mergesort",
                ).iloc[0]
                selected_groups.append({"scope": "group", "policy": policy, "group": group,
                    "status": "no_candidate_at_95_5", **best.to_dict()})
            else:
                row = ranked.iloc[0].to_dict()
                selected_groups.append({"scope": "group", "policy": policy, "group": group,
                    "status": "selected", **row})
    return pd.DataFrame(selected_global), pd.DataFrame(selected_groups), group_metrics


def summarize_selected(candidates: pd.DataFrame, global_choices: pd.DataFrame,
                       group_choices: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    summaries: list[dict] = []
    group_rows: list[dict] = []
    for policy in ("historical", "quantile"):
        global_choice = global_choices.loc[
            global_choices["policy"].eq(policy) & global_choices["status"].eq("selected")
        ]
        if not global_choice.empty:
            candidate_id = global_choice.iloc[0]["candidate_id"]
            chosen = candidates.loc[candidates["policy"].eq(policy)
                                    & candidates["candidate_id"].eq(candidate_id)].copy()
            summaries.append(_summarize_rows(chosen, "global", policy, SERVICE_FLOOR))
            group_rows.extend(_summarize_groups(chosen, "global", policy))
        else:
            summaries.append({"scope": "global", "policy": policy, "status": "no_candidate_at_95_5"})

        choices = group_choices.loc[group_choices["policy"].eq(policy)]
        if choices["status"].ne("selected").any():
            summaries.append({"scope": "group", "policy": policy, "status": "not_all_groups_feasible"})
            for row in choices.to_dict("records"):
                group_rows.append({"scope": "group", "policy": policy, "group": row["group"],
                    "status": row["status"], "selected_parameter": row.get("quantile")
                    if policy == "quantile" else row.get("safety_multiplier"),
                    "pooled_fill": row.get("pooled_fill"), "macro_fill": row.get("macro_fill"),
                    "total_cost_usd": row.get("total_cost_usd"), "n_orders": row.get("n_orders")})
            continue

        pieces = []
        for choice in choices.to_dict("records"):
            block = candidates.loc[candidates["policy"].eq(policy)
                                   & candidates["candidate_id"].eq(choice["candidate_id"])
                                   & candidates["group"].eq(choice["group"])].copy()
            pieces.append(block)
            group_rows.extend(_summarize_groups(block, "group", policy, choice["group"]))
        selected = pd.concat(pieces, ignore_index=True)
        summaries.append(_summarize_rows(selected, "group", policy, SERVICE_FLOOR))
    return pd.DataFrame(summaries), pd.DataFrame(group_rows)


def _summarize_rows(rows: pd.DataFrame, scope: str, policy: str, target: float) -> dict:
    demand = float(rows["total_demand"].sum())
    return {"scope": scope, "policy": policy, "status": "selected", "service_floor": target,
        "n_skus": int(rows["id"].nunique()), "total_demand": int(demand),
        "pooled_fill": float(rows["total_fulfilled"].sum() / demand),
        "macro_fill": float(rows["unit_fill_rate"].mean()),
        "total_cost_usd": float(rows["total_cost"].sum()), "n_orders": int(rows["n_orders"].sum())}


def _summarize_groups(rows: pd.DataFrame, scope: str, policy: str, group: str | None = None) -> list[dict]:
    groups = rows.groupby("group", sort=True) if group is None else [(group, rows)]
    output = []
    for name, block in groups:
        demand = float(block["total_demand"].sum())
        output.append({"scope": scope, "policy": policy, "group": name, "status": "selected",
            "selected_parameter": float(block["quantile"].iloc[0]) if policy == "quantile"
            else float(block["safety_multiplier"].iloc[0]),
            "n_skus": int(block["id"].nunique()), "total_demand": int(demand),
            "pooled_fill": float(block["total_fulfilled"].sum() / demand),
            "macro_fill": float(block["unit_fill_rate"].mean()),
            "total_cost_usd": float(block["total_cost"].sum()),
            "n_orders": int(block["n_orders"].sum())})
    return output


def _choice_payload(row: dict) -> dict:
    policy = row.get("policy")
    parameter = row.get("quantile") if policy == "quantile" else row.get("safety_multiplier")
    return {"scope": row.get("scope"), "policy": policy, "group": row.get("group"),
        "candidate_id": row.get("candidate_id"), "status": row.get("status"),
        "parameter": None if pd.isna(parameter) else float(parameter),
        "pooled_fill": None if pd.isna(row.get("pooled_fill")) else float(row["pooled_fill"]),
        "macro_fill": None if pd.isna(row.get("macro_fill")) else float(row["macro_fill"]),
        "total_cost_usd": None if pd.isna(row.get("total_cost_usd")) else float(row["total_cost_usd"]),
        "n_orders": None if pd.isna(row.get("n_orders")) else int(row["n_orders"])}


def _json_safe(value):
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_json_safe(item) for item in value]
    if pd.isna(value):
        return None
    if hasattr(value, "item"):
        return value.item()
    return value


def analyze_group_service_validation(calibration_run_id: str) -> Path:
    source = CALIBRATION_ROOT / calibration_run_id
    for name in ("run_info.json", "protocol.json", "candidates_valid.csv"):
        if not (source / name).is_file():
            raise FileNotFoundError(f"Run {calibration_run_id} is missing {name}")
    metadata = _assert_protocol(source)
    candidates = _attach_groups(_read_candidates(source))
    global_metrics = aggregate_candidates(candidates, grouped=False)
    group_metrics = aggregate_candidates(candidates, grouped=True)
    global_choices, group_choices, group_metrics = select_candidates(global_metrics, group_metrics)
    summaries, group_summaries = summarize_selected(candidates, global_choices, group_choices)

    output = OUTPUT_ROOT / calibration_run_id
    output.mkdir(parents=True, exist_ok=False)
    global_metrics.to_csv(output / "global_candidate_metrics.csv", index=False)
    group_metrics.to_csv(output / "group_candidate_metrics.csv", index=False)
    global_choices.to_csv(output / "selected_global_parameters.csv", index=False)
    group_choices.to_csv(output / "selected_group_parameters.csv", index=False)
    summaries.to_csv(output / "policy_summary.csv", index=False)
    group_summaries.to_csv(output / "selected_group_summary.csv", index=False)
    protocol = {"source_calibration_run_id": calibration_run_id,
        "source_forecast_run_id": metadata["run_info"].get("forecast_run_id"),
        "selection_split": "validation_only", "test_evaluated": False,
        "service_floor": SERVICE_FLOOR,
        "global_selection_constraint": "overall pooled fill >= 95.5%",
        "group_selection_constraint": "pooled fill >= 95.5% independently in low, middle, and high groups",
        "primary_metric": "pooled_unit_fill_rate",
        "secondary_metrics": ["macro_unit_fill_rate", "per_group_pooled_fill_rate", "per_group_macro_fill_rate"],
        "group_definition": "volume_group from frozen subset_ids.csv, assigned using train-only volume",
        "tie_break": "minimum total holding cost; then lower fill above floor; then lower parameter; then candidate_id",
        "selected_global": [_choice_payload(row) for row in global_choices.to_dict("records")],
        "selected_by_group": [_choice_payload(row) for row in group_choices.to_dict("records")],
        "policy_summaries": summaries.to_dict("records")}
    (output / "protocol.json").write_text(
        json.dumps(_json_safe(protocol), indent=2, ensure_ascii=False, allow_nan=False), encoding="utf-8",
    )
    write_report(output, protocol, summaries, group_summaries)

    for row in summaries.to_dict("records"):
        if row.get("status") != "selected":
            print(f"{row['scope']} {row['policy']}: {row['status']}")
        else:
            print(f"{row['scope']} {row['policy']}: pooled={row['pooled_fill']:.4%}; "
                  f"macro={row['macro_fill']:.4%}; cost=${row['total_cost_usd']:.2f}")
    print(f"Service floor per group: {SERVICE_FLOOR:.2%}; test evaluated: false")
    print(f"Output directory: {output}")
    return output


def write_report(output: Path, protocol: dict, summaries: pd.DataFrame, group_summaries: pd.DataFrame) -> None:
    selected_global = protocol["selected_global"]
    selected_groups = protocol["selected_by_group"]
    lines = ["# Validation: global and sales-group q/k selection", "",
        f"- Calibration run: `{protocol['source_calibration_run_id']}`",
        f"- Forecast run: `{protocol['source_forecast_run_id']}`",
        "- Scope: frozen 297-SKU subset, validation only; test labels not read.",
        f"- Predeclared pooled fill floor: {protocol['service_floor']:.1%} overall for global settings; independently in each group for group settings.",
        "- Primary metric: pooled fill. Secondary: macro fill and pooled/macro fill by group.",
        "- Quantile q and Historical k each have 13 shared candidate values; group policies select one value per train-only sales group.", "",
        "## Selected parameters", "", "| Scope | Policy | Group | Parameter | Status |", "|---|---|---|---:|---|"]
    for row in selected_global:
        param = row.get("parameter")
        lines.append(f"| Global | {row.get('policy')} | all | {param if param is not None else '—'} | {row.get('status')} |")
    for row in selected_groups:
        param = row.get("parameter")
        lines.append(f"| By group | {row.get('policy')} | {row.get('group')} | {param if param is not None else '—'} | {row.get('status')} |")
    lines += ["", "## Overall policy outcomes", "", "| Scope | Policy | Pooled fill | Macro fill | Cost (USD) | Orders | Status |", "|---|---|---:|---:|---:|---:|---|"]
    for row in summaries.to_dict("records"):
        if row.get("status") == "selected":
            lines.append(f"| {row['scope']} | {row['policy']} | {row['pooled_fill']:.4%} | {row['macro_fill']:.4%} | {row['total_cost_usd']:.2f} | {row['n_orders']} | selected |")
        else:
            lines.append(f"| {row['scope']} | {row['policy']} | — | — | — | — | {row.get('status')} |")
    lines += ["", "## Sales-group outcomes", "", "| Scope | Policy | Group | Parameter | Pooled fill | Macro fill | Cost (USD) | Orders | Status |", "|---|---|---|---:|---:|---:|---:|---:|---|"]
    for row in group_summaries.to_dict("records"):
        p = row.get("selected_parameter")
        if row.get("pooled_fill") is None:
            lines.append(f"| {row.get('scope')} | {row.get('policy')} | {row.get('group')} | "
                         f"{p if p is not None else '—'} | — | — | — | — | {row.get('status')} |")
        else:
            lines.append(f"| {row.get('scope')} | {row.get('policy')} | {row.get('group')} | "
                         f"{p if p is not None else '—'} | {row['pooled_fill']:.4%} | "
                         f"{row['macro_fill']:.4%} | {row['total_cost_usd']:.2f} | "
                         f"{row['n_orders']} | {row['status']} |")
    lines += ["", "## Interpretation limits", "",
        "The q/k values are selected on validation, so these outcomes are development results and can be optimistic.",
        "The 95.5% floor is a predeclared safety margin for the later 95% service goal, not a guarantee of test fill.",
        "A group-specific policy has three tuning values while a global policy has one; report it as an added-flexibility experiment.",
        "No test result or forecast-accuracy improvement is implied. Costs use the project's assumed holding-cost proxy.", ""]
    (output / "report.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--calibration-run-id", required=True)
    args = parser.parse_args()
    analyze_group_service_validation(args.calibration_run_id)


if __name__ == "__main__":
    main()
