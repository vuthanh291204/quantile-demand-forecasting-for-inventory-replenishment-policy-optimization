"""H vs P1/P2 and E5-enhanced P3, with archived validation and later-window checks."""
from dataclasses import asdict

import mlflow
import numpy as np
import pandas as pd

from src.data.split import REPO_ROOT, day_columns
from src.evaluation.calibrate_daily import RATES
from src.evaluation.compare_quantile_baseline import sha256, write_json
from src.evaluation.quantile_scaling_report import volume_groups
from src.evaluation.run_quantile_scaling import check_hashes
from src.simulation.daily_policy_comparison import (
    GRID,
    METHODS,
    check_historical,
    choose,
    deltas,
    policy_parts,
    summarize,
    sweep,
)
from src.simulation.daily_policy_inputs import COVER, E5, HISTORY, LEAD, replay, sources
from src.simulation.metrics import load_inventory_cost_config, load_service_config
from src.tracking import TrackingConfig, configure_tracking

ARCHIVE = (REPO_ROOT / "reports/simulation/week10_fill_cost_frontier"
           / "81ab26892e4f4a198bed5eccd97f66f3/global_sweep_points.csv")


def paired_intervals(rows, repeats=5000):
    """Resample the same SKU indices for H and each alternative, holding k fixed."""
    base = rows.loc[rows.method.eq("H")].set_index("id").sort_index()
    rng = np.random.default_rng(29)
    indices = rng.integers(len(base), size=(repeats, len(base)))
    def total(values):
        return values.to_numpy()[indices].sum(axis=1)

    demand, cost = total(base.total_demand), total(base.cost_usd)
    records = []
    for method in METHODS[1:]:
        other = rows.loc[rows.method.eq(method)].set_index("id").sort_index()
        if not base.total_demand.equals(other.total_demand):
            raise ValueError("Mismatched paired SKU demand")
        diff = 100 * total(other.total_fulfilled - base.total_fulfilled) / demand
        pct = 100 * total(other.cost_usd - base.cost_usd) / cost
        low, high = np.quantile(diff, [.025, .975])
        lo, hi = np.quantile(pct, [.025, .975])
        records.append({"method": method, "fill_delta_pp_low": low, "fill_delta_pp_high": high,
                        "cost_delta_pct_low": lo, "cost_delta_pct_high": hi})
    return pd.DataFrame(records)


def groups_from_train(data, split):
    length = split.train_end - split.first_day + 1
    wide = pd.DataFrame(data["observed"][:, :length], index=pd.Index(data["ids"], name="id"),
                        columns=day_columns(split.first_day, split.train_end))
    closed = pd.Series(data["closed"][:length], index=range(split.first_day, split.train_end + 1))
    return volume_groups(wide, closed, split.first_day, split.train_end)


def group_summary(paths, groups, days, target):
    by_group = summarize(paths.merge(groups, on="id", validate="many_to_one"),
                         days, target, extra=["volume_group"])
    return pd.concat([deltas(g) for _, g in by_group.groupby("volume_group", observed=True)])


def comparison(inputs, data, split, costs, target, output):
    parts = policy_parts(inputs, data, split)
    first, last = split.train_end + 1, split.valid_end
    mid = split.train_end + (last - split.train_end) // 2
    candidates = {method: GRID for method in METHODS}
    groups = groups_from_train(data, split)
    paths = sweep(data, split, parts, costs, first, last, candidates)
    full = summarize(paths, last - first + 1, target)
    matched = check_historical(full, pd.read_csv(ARCHIVE))
    full.to_csv(output / "validation_grid.csv", index=False)
    print(f"Historical checks: {matched}", flush=True)
    old = full.loc[full.method.eq("H") & full.k.eq(.45)].iloc[0]
    goals = {"target95": target, "old_H_fill": old.pooled_fill, "target955": .955, "target98": .98}
    selected, breakdown, intervals = [], [], []
    for name, threshold in goals.items():
        choice = deltas(choose(full, threshold))
        selected.append(choice.assign(scenario=name))
        if not choice.feasible.all():
            continue
        rows = paths.merge(choice[["method", "k"]], on=["method", "k"], validate="many_to_one")
        breakdown.append(group_summary(rows, groups, last - first + 1, target).assign(scenario=name))
        intervals.append(paired_intervals(rows).assign(scenario=name))
        if name == "old_H_fill":
            rows.to_csv(output / "matched_sku.csv", index=False)
    pd.concat(breakdown).to_csv(output / "validation_groups.csv", index=False)
    pd.concat(intervals).to_csv(output / "paired_intervals.csv", index=False)
    table = pd.concat(selected, ignore_index=True)
    table.to_csv(output / "validation_comparison.csv", index=False)

    # Tune the inventory multiplier only in the first three windows. Restart each
    # later episode with the same past-only stock, never a selected policy's pipeline.
    train = sweep(data, split, parts, costs, first, mid, candidates)
    grid = summarize(train, mid - first + 1, target)
    grid.to_csv(output / "early_grid.csv", index=False)
    checks, details = [], []
    for floor in (target, .955):
        frozen = choose(grid, floor)
        if not frozen.feasible.all():
            raise ValueError("No feasible early policy for a required comparison")
        fixed = {r.method: [r.k] for r in frozen.itertuples()}
        late = sweep(data, split, parts, costs, mid + 1, last, fixed)
        stats = deltas(summarize(late, last - mid, target))
        stats = stats.merge(frozen[["method", "pooled_fill"]].rename(columns={"pooled_fill": "early_fill"}),
                            on="method", validate="one_to_one")
        checks.append(stats.assign(early_floor=floor, meets_95=stats.pooled_fill.ge(target)))
        details.append(group_summary(late, groups, last - mid, target).assign(early_floor=floor))
    later = pd.concat(checks, ignore_index=True)
    later.to_csv(output / "later_comparison.csv", index=False)
    pd.concat(details).to_csv(output / "later_groups.csv", index=False)
    return table, later, matched


def run():
    split, cfg, hashes = sources()
    for path in (ARCHIVE, REPO_ROOT / "configs/inventory_costs.toml",
                 REPO_ROOT / "configs/inventory_service.toml"):
        hashes[path] = sha256(path)
    target = load_service_config().primary_target
    costs = load_inventory_cost_config()
    if target != .95:
        raise ValueError("Expected the archived service target")
    tracking = TrackingConfig("daily-forecast-inventory-validation", REPO_ROOT / "mlruns")
    _, experiment = configure_tracking(tracking)
    with mlflow.start_run(experiment_id=experiment, run_name="H-P1-P2-P3-E5",
                          tags={"test_evaluated": "false", "E5": E5.name, "point": RATES.name}) as run:
        output = REPO_ROOT / "reports/simulation/daily_policies" / run.info.run_id
        output.mkdir(parents=True, exist_ok=False)
        print("Output:", output, flush=True)
        inputs, data, factors = replay(split, cfg)
        inputs.to_parquet(output / "components.parquet", index=False)
        factors.to_csv(output / "factors.csv", index=False)
        table, later, matched = comparison(inputs, data, split, costs, target, output)
        check_hashes(hashes)
        write_json(output / "run_info.json", {
            "status": "FINISHED", "run_id": run.info.run_id, "split": asdict(split),
            "point": RATES.name, "quantiles": E5.name, "method": "E5", "test_evaluated": False,
            "lead_days": LEAD, "cover_days": COVER, "history_days": HISTORY,
            "initial_safety": 2., "costs": asdict(costs), "unit_fill_target": target,
            "origins": len(inputs), "verified_refits": 6, "archived_H_matches": matched,
            "k_grid": GRID.tolist(), "sku_bootstrap": {"seed": 29, "repeats": 5000},
            "input_sha256": {p.relative_to(REPO_ROOT).as_posix(): h for p, h in hashes.items()},
            "artifact_sha256": {p.name: sha256(p) for p in output.iterdir() if p.is_file()},
        })
        for r in table.loc[table.scenario.eq("target95")].itertuples():
            mlflow.log_metric(f"{r.method}_fill", r.pooled_fill)
            mlflow.log_metric(f"{r.method}_cost", r.cost_usd)
        mlflow.log_artifacts(str(output), artifact_path="results")
        cols = ["method", "k", "pooled_fill", "cost_usd", "cost_change_pct_vs_H", "lost_units"]
        print(table[["scenario", *cols]].to_string(index=False))
        print(later[["early_floor", *cols]].to_string(index=False))
        print("PASS", run.info.run_id)


if __name__ == "__main__":
    run()
