"""Plot validation cost against pooled fill for a global q/k sweep.

Run after ``src.simulation.run_calibration`` with the predeclared Week 10
frontier configuration:

    python -m src.simulation.analyze_fill_cost_frontier --calibration-run-id RUN_ID

The analysis reads validation candidate outcomes only. It does not read test
labels or refit models.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.data.split import REPO_ROOT
from src.simulation.metrics import load_service_config

CALIBRATION_ROOT = REPO_ROOT / "reports" / "simulation" / "week6_calibration"
OUTPUT_ROOT = REPO_ROOT / "reports" / "simulation" / "week10_fill_cost_frontier"
FAMILIES = ("historical", "quantile")


def aggregate_global_candidates(candidates: pd.DataFrame) -> pd.DataFrame:
    """Aggregate each fixed-parameter candidate over the identical SKU cohort."""
    required = {
        "candidate_id", "policy", "id", "history_days", "safety_multiplier",
        "order_cover_days", "quantile", "forecast_scale", "total_demand",
        "total_fulfilled", "unit_fill_rate", "total_cost",
    }
    missing = required.difference(candidates.columns)
    if missing:
        raise ValueError(f"Candidate file is missing columns: {sorted(missing)}")
    selected = candidates.loc[candidates["policy"].isin(FAMILIES)].copy()
    if selected.empty:
        raise ValueError("No historical or quantile candidates were found")

    keys = [
        "policy", "candidate_id", "history_days", "safety_multiplier",
        "order_cover_days", "quantile", "forecast_scale",
    ]
    summary = selected.groupby(keys, dropna=False, as_index=False).agg(
        n_skus=("id", "nunique"),
        total_demand=("total_demand", "sum"),
        total_fulfilled=("total_fulfilled", "sum"),
        macro_fill_rate=("unit_fill_rate", "mean"),
        total_cost_usd=("total_cost", "sum"),
        mean_cost_usd=("total_cost", "mean"),
    )
    if summary["n_skus"].nunique() != 1 or summary["n_skus"].isna().any():
        raise ValueError("Every setting must contain the same complete SKU cohort")
    if (summary["total_demand"] <= 0).any():
        raise ValueError("Every setting must have positive total validation demand")
    summary["pooled_fill_rate"] = summary["total_fulfilled"] / summary["total_demand"]
    return summary.sort_values(["policy", "pooled_fill_rate", "total_cost_usd"]).reset_index(drop=True)


def pareto_frontier(points: pd.DataFrame) -> pd.DataFrame:
    """Return settings not dominated on pooled fill and total cost."""
    ordered = points.sort_values(
        ["pooled_fill_rate", "total_cost_usd", "candidate_id"],
        ascending=[False, True, True],
    ).drop_duplicates("pooled_fill_rate", keep="first")
    keep: list[int] = []
    best_cost = float("inf")
    for index, row in ordered.iterrows():
        cost = float(row["total_cost_usd"])
        if cost < best_cost:
            keep.append(index)
            best_cost = cost
    return ordered.loc[keep].sort_values("pooled_fill_rate").reset_index(drop=True)


def cost_at_target(points: pd.DataFrame, target: float) -> dict[str, object]:
    """Interpolate cost on the non-dominated frontier at a shared service rate."""
    frontier = pareto_frontier(points)
    exact = frontier.loc[np.isclose(frontier["pooled_fill_rate"], target, atol=1e-12)]
    if not exact.empty:
        row = exact.sort_values("total_cost_usd").iloc[0]
        return {
            "status": "exact_observed",
            "target_pooled_fill_rate": target,
            "cost_at_target_usd": float(row["total_cost_usd"]),
            "macro_fill_at_target": float(row["macro_fill_rate"]),
            "lower_candidate_id": row["candidate_id"],
            "upper_candidate_id": row["candidate_id"],
            "lower_fill_rate": float(row["pooled_fill_rate"]),
            "upper_fill_rate": float(row["pooled_fill_rate"]),
            "lower_cost_usd": float(row["total_cost_usd"]),
            "upper_cost_usd": float(row["total_cost_usd"]),
            "interpolation_weight": 0.0,
            "frontier": frontier,
        }

    lower = frontier.loc[frontier["pooled_fill_rate"] < target].tail(1)
    upper = frontier.loc[frontier["pooled_fill_rate"] > target].head(1)
    if lower.empty or upper.empty:
        return {
            "status": "not_bracketed",
            "target_pooled_fill_rate": target,
            "cost_at_target_usd": None,
            "macro_fill_at_target": None,
            "lower_candidate_id": None if lower.empty else str(lower.iloc[0]["candidate_id"]),
            "upper_candidate_id": None if upper.empty else str(upper.iloc[0]["candidate_id"]),
            "lower_fill_rate": None if lower.empty else float(lower.iloc[0]["pooled_fill_rate"]),
            "upper_fill_rate": None if upper.empty else float(upper.iloc[0]["pooled_fill_rate"]),
            "lower_cost_usd": None if lower.empty else float(lower.iloc[0]["total_cost_usd"]),
            "upper_cost_usd": None if upper.empty else float(upper.iloc[0]["total_cost_usd"]),
            "interpolation_weight": None,
            "frontier": frontier,
        }

    lo, hi = lower.iloc[0], upper.iloc[0]
    weight = (target - float(lo["pooled_fill_rate"])) / (
        float(hi["pooled_fill_rate"]) - float(lo["pooled_fill_rate"])
    )
    return {
        "status": "interpolated",
        "target_pooled_fill_rate": target,
        "cost_at_target_usd": float(
            lo["total_cost_usd"] + weight * (hi["total_cost_usd"] - lo["total_cost_usd"])
        ),
        "macro_fill_at_target": float(
            lo["macro_fill_rate"] + weight * (hi["macro_fill_rate"] - lo["macro_fill_rate"])
        ),
        "lower_candidate_id": str(lo["candidate_id"]),
        "upper_candidate_id": str(hi["candidate_id"]),
        "lower_fill_rate": float(lo["pooled_fill_rate"]),
        "upper_fill_rate": float(hi["pooled_fill_rate"]),
        "lower_cost_usd": float(lo["total_cost_usd"]),
        "upper_cost_usd": float(hi["total_cost_usd"]),
        "interpolation_weight": float(weight),
        "frontier": frontier,
    }


def minimum_observed_cost_at_target(points: pd.DataFrame, target: float) -> dict[str, object] | None:
    """Return the cheapest directly simulated setting meeting the fill target."""
    feasible = points.loc[points["pooled_fill_rate"].ge(target)]
    if feasible.empty:
        return None
    row = feasible.sort_values(
        ["total_cost_usd", "pooled_fill_rate", "candidate_id"],
        ascending=[True, True, True],
    ).iloc[0]
    return {
        "candidate_id": str(row["candidate_id"]),
        "pooled_fill_rate": float(row["pooled_fill_rate"]),
        "macro_fill_rate": float(row["macro_fill_rate"]),
        "total_cost_usd": float(row["total_cost_usd"]),
        "mean_cost_usd": float(row["mean_cost_usd"]),
        "quantile": None if pd.isna(row["quantile"]) else float(row["quantile"]),
        "safety_multiplier": (
            None if pd.isna(row["safety_multiplier"]) else float(row["safety_multiplier"])
        ),
    }


def plot_frontier(points: pd.DataFrame, target: float, estimates: dict[str, dict], output: Path) -> None:
    """Save a labeled cost-versus-pooled-fill plot with both observed sweeps."""
    fig, ax = plt.subplots(figsize=(10, 6.5), constrained_layout=True)
    quantile = points.loc[points["policy"].eq("quantile")]
    historical = points.loc[points["policy"].eq("historical")]
    q_scatter = ax.scatter(
        quantile["pooled_fill_rate"] * 100,
        quantile["total_cost_usd"],
        c=quantile["quantile"], cmap="Blues",
        marker="o", s=58, alpha=0.85, label="Quantile settings",
    )
    h_scatter = ax.scatter(
        historical["pooled_fill_rate"] * 100,
        historical["total_cost_usd"],
        c=historical["safety_multiplier"], cmap="Oranges", vmin=0.0, vmax=8.0,
        marker="s", s=58, alpha=0.85, label="Historical settings",
    )
    for family, color, label in (
        ("quantile", "tab:blue", "Quantile Pareto frontier"),
        ("historical", "tab:orange", "Historical Pareto frontier"),
    ):
        frontier = estimates[family]["frontier"]
        ax.plot(
            frontier["pooled_fill_rate"] * 100,
            frontier["total_cost_usd"],
            color=color, linewidth=1.8, label=label,
        )
        estimate = estimates[family]
        if estimate["cost_at_target_usd"] is not None:
            ax.scatter(
                [target * 100], [estimate["cost_at_target_usd"]],
                marker="*", s=190, edgecolor="black", linewidth=0.6, color=color,
                zorder=5,
            )
    ax.axvline(target * 100, color="0.35", linestyle="--", linewidth=1.2,
               label=f"Target pooled fill = {target:.0%}")
    ax.set_title("Validation cost versus pooled fill: shared q and safety sweeps")
    ax.set_xlabel("Pooled unit fill rate on validation (%)")
    ax.set_ylabel("Total validation inventory cost (USD; 297-SKU cohort)")
    ax.grid(True, alpha=0.25)
    ax.legend(loc="best", frameon=False)
    fig.colorbar(q_scatter, ax=ax, label="Shared quantile q")
    fig.colorbar(h_scatter, ax=ax, label="Historical safety multiplier k")
    fig.savefig(output / "cost_vs_pooled_fill.png", dpi=180)
    fig.savefig(output / "cost_vs_pooled_fill.svg")
    plt.close(fig)


def analyze_fill_cost_frontier(
    calibration_run_id: str,
    comparison_method: str = "interpolated",
) -> Path:
    """Create a validation frontier report using interpolated or observed costs."""
    if comparison_method not in {"interpolated", "observed"}:
        raise ValueError("comparison_method must be 'interpolated' or 'observed'")
    source = CALIBRATION_ROOT / calibration_run_id
    candidate_path = source / "candidates_valid.csv"
    protocol_path = source / "protocol.json"
    info_path = source / "run_info.json"
    if not all(path.exists() for path in (candidate_path, protocol_path, info_path)):
        raise FileNotFoundError("Run ID must identify a completed local calibration run")
    run_info = json.loads(info_path.read_text(encoding="utf-8"))
    protocol = json.loads(protocol_path.read_text(encoding="utf-8"))
    if run_info.get("status") != "complete" or run_info.get("test_evaluated") is not False:
        raise ValueError("Expected a complete validation-only calibration run")
    grid = protocol.get("calibration", {})
    configured_quantiles = grid.get("quantiles")
    if not isinstance(configured_quantiles, list) or not configured_quantiles:
        raise ValueError("Calibration run must declare a nonempty shared quantile grid")
    expected_quantiles = [float(q) for q in configured_quantiles]
    if (expected_quantiles != sorted(set(expected_quantiles))
            or any(not 0 < q < 1 for q in expected_quantiles)):
        raise ValueError("Quantile grid must be strictly increasing with values between 0 and 1")
    configured_safety = grid.get("safety_multipliers")
    if not isinstance(configured_safety, list) or not configured_safety:
        raise ValueError("Calibration run must declare a nonempty historical k grid")
    expected_safety = [float(k) for k in configured_safety]
    if (expected_safety != sorted(set(expected_safety))
            or any(k < 0 for k in expected_safety)):
        raise ValueError("Historical k grid must be nonnegative, unique and increasing")
    if grid.get("history_days") != [56] or grid.get("order_cover_days") != [7]:
        raise ValueError("Lookback and cover days differ from the predeclared frontier protocol")

    points = aggregate_global_candidates(pd.read_csv(candidate_path))
    if len(points.loc[points["policy"].eq("quantile")]) != len(expected_quantiles):
        raise ValueError("Quantile sweep is incomplete")
    if len(points.loc[points["policy"].eq("historical")]) != len(expected_safety):
        raise ValueError("Historical safety sweep is incomplete")
    target = float(load_service_config().primary_target)
    estimates = {
        family: cost_at_target(points.loc[points["policy"].eq(family)], target)
        for family in FAMILIES
    }
    for family in FAMILIES:
        estimates[family]["observed_min_cost_at_or_above_target"] = minimum_observed_cost_at_target(
            points.loc[points["policy"].eq(family)], target,
        )

    if any(estimates[family]["status"] == "not_bracketed" for family in FAMILIES):
        interpolated_gate_status = "NOT_EVALUABLE"
    else:
        interpolated_gate_status = (
            "PASS" if estimates["quantile"]["cost_at_target_usd"]
            <= estimates["historical"]["cost_at_target_usd"] else "FAIL"
        )
    observed = {
        family: estimates[family]["observed_min_cost_at_or_above_target"]
        for family in FAMILIES
    }
    if any(observed[family] is None for family in FAMILIES):
        observed_gate_status = "NOT_EVALUABLE"
    else:
        observed_gate_status = (
            "PASS" if observed["quantile"]["total_cost_usd"]
            <= observed["historical"]["total_cost_usd"] else "FAIL"
        )
    gate_status = (observed_gate_status if comparison_method == "observed"
                   else interpolated_gate_status)
    gate_definition = (
        "quantile_min_observed_cost_at_or_above_target <= historical_min_observed_cost_at_or_above_target"
        if comparison_method == "observed"
        else "quantile_cost_at_target <= historical_cost_at_target"
    )
    gate = {
        "gate": gate_definition,
        "comparison_method": comparison_method,
        "status": gate_status,
        "interpolated_gate_status": interpolated_gate_status,
        "observed_min_cost_gate_status": observed_gate_status,
        "target_metric": "pooled_unit_fill_rate",
        "target_fill_rate": target,
        "cost_at_target_method": "linear interpolation on each observed non-dominated cost/fill frontier",
        "quantile_cost_at_target_usd": estimates["quantile"]["cost_at_target_usd"],
        "historical_cost_at_target_usd": estimates["historical"]["cost_at_target_usd"],
        "quantile_macro_fill_at_target": estimates["quantile"]["macro_fill_at_target"],
        "historical_macro_fill_at_target": estimates["historical"]["macro_fill_at_target"],
        "quantile_bracket": {key: estimates["quantile"][key] for key in (
            "lower_candidate_id", "upper_candidate_id", "lower_fill_rate", "upper_fill_rate",
            "lower_cost_usd", "upper_cost_usd", "interpolation_weight",
        )},
        "historical_bracket": {key: estimates["historical"][key] for key in (
            "lower_candidate_id", "upper_candidate_id", "lower_fill_rate", "upper_fill_rate",
            "lower_cost_usd", "upper_cost_usd", "interpolation_weight",
        )},
        "observed_min_cost_at_or_above_target": {
            family: estimates[family]["observed_min_cost_at_or_above_target"]
            for family in FAMILIES
        },
        "n_skus": int(points["n_skus"].iloc[0]),
        "source_calibration_run_id": calibration_run_id,
        "test_evaluated": False,
        "config_selection_split": "validation",
    }

    output = OUTPUT_ROOT / calibration_run_id
    output.mkdir(parents=True, exist_ok=False)
    points.to_csv(output / "global_sweep_points.csv", index=False)
    frontier_rows = []
    for family in FAMILIES:
        frontier = estimates[family]["frontier"].copy()
        frontier["policy"] = family
        frontier_rows.append(frontier)
    pd.concat(frontier_rows, ignore_index=True).to_csv(output / "pareto_frontiers.csv", index=False)
    compact = []
    for family in FAMILIES:
        estimate = estimates[family]
        compact.append({key: value for key, value in estimate.items() if key != "frontier"})
    pd.DataFrame(compact).to_csv(output / "cost_at_target_summary.csv", index=False)
    (output / "gate.json").write_text(json.dumps(gate, indent=2, allow_nan=False), encoding="utf-8")
    plot_frontier(points, target, estimates, output)
    print(f"Target pooled fill: {target:.2%}")
    print(f"Quantile interpolated cost: {gate['quantile_cost_at_target_usd']}")
    print(f"Historical interpolated cost: {gate['historical_cost_at_target_usd']}")
    for family in FAMILIES:
        candidate = observed[family]
        if candidate is None:
            print(f"{family} observed cost at/above target: no feasible candidate")
        else:
            print(
                f"{family} cheapest observed candidate at/above target: "
                f"{candidate['candidate_id']}; fill={candidate['pooled_fill_rate']:.4%}; "
                f"cost={candidate['total_cost_usd']:.6f} USD"
            )
    print(f"Gate: {gate_status}; test evaluated: false")
    print(f"Output directory: {output}")
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--calibration-run-id", required=True)
    parser.add_argument(
        "--comparison-method", choices=("interpolated", "observed"),
        default="interpolated",
        help="Use the interpolated frontier (legacy) or cheapest directly simulated candidate meeting target",
    )
    args = parser.parse_args()
    analyze_fill_cost_frontier(args.calibration_run_id, args.comparison_method)


if __name__ == "__main__":
    main()
