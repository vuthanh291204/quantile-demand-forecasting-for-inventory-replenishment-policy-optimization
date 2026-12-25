"""Compare daily (s,S) policies with one global safety multiplier per policy."""
import numpy as np
import pandas as pd

from src.simulation.calibration import historical_statistics, simulate_candidates
from src.simulation.daily_policy_inputs import COVER, HISTORY, LEAD
from src.simulation.policy_selection import initial_from_past

METHODS = ("H", "P1", "P2", "P3a", "P3b")
GRID = np.arange(201) / 100


def policy_parts(inputs, data, split):
    """Keep the E5 spread separate so P3a/P1 and P3b/P2 differ only by buffer."""
    keys = pd.MultiIndex.from_product([data["ids"], range(split.train_end + 1, split.valid_end + 1)],
                                      names=["id", "origin_day"])
    if not pd.MultiIndex.from_frame(inputs[["id", "origin_day"]]).equals(keys):
        raise ValueError("Expected a complete sorted day-by-day panel")
    if inputs.model_cutoff.gt(inputs.origin_day).any():
        raise ValueError("Cannot use a model before its fit date")
    days = np.arange(split.train_end + 1, split.valid_end + 1) - split.first_day
    stats = historical_statistics(data["demand"], days, HISTORY, LEAD)

    def matrix(name):
        values = inputs[name].to_numpy(dtype=float)
        if not np.isfinite(values).all() or (values < 0).any():
            raise ValueError(f"Invalid component {name}")
        return values.reshape(len(data["ids"]), len(days))

    mu, cover, factor = matrix("point_lead"), matrix("point_cover"), matrix("factor")
    spread, std = matrix("e5_spread"), stats["std_lead"]
    return {
        "H": (stats["mean_lead"], stats["mean_daily"] * COVER, std),
        "P1": (mu, cover, std),
        "P2": (mu * factor, cover * factor, std),
        "P3a": (mu, cover, spread),
        "P3b": (mu * factor, cover * factor, spread),
    }


def thresholds(parts, multipliers):
    mu, cover, risk = parts
    k = np.asarray(multipliers, dtype=float)
    if not np.isfinite(k).all() or (k < 0).any():
        raise ValueError("Invalid safety multiplier")
    s = np.ceil(mu + k[:, None, None] * risk).astype(np.int64)
    return s, s + np.maximum(1, np.ceil(cover)).astype(np.int64)


def sweep(data, split, parts, costs, start, end, candidates):
    """One episode with continuous inventory and pipeline, initialized from past only."""
    if not split.train_end < start <= end <= split.valid_end:
        raise ValueError("Inventory episode must be inside validation")
    cutoff = start - 1 - split.first_day
    initial = initial_from_past(data["demand"], cutoff, LEAD, HISTORY, COVER, 2.)
    day_slice = slice(cutoff + 1, end - split.first_day + 1)
    forecast_slice = slice(start - split.train_end - 1, end - split.train_end)
    demand = data["demand"][:, day_slice]
    closed = data["closed"][day_slice]
    totals = demand.sum(axis=1)
    price = data["prices"] * costs.holding.annual_holding_rate / costs.holding.days_per_year
    results = []
    for method in METHODS:
        fields = [arr[:, forecast_slice] for arr in parts[method]]
        grid = np.asarray(candidates[method], dtype=float)
        for pos in range(0, len(grid), 20):
            multipliers = grid[pos:pos + 20]
            levels, targets = thresholds(fields, multipliers)
            raw = simulate_candidates(demand, initial, LEAD, levels, targets,
                                      np.zeros(len(multipliers), dtype=bool), closed)
            if not np.array_equal(raw["total_fulfilled"] + raw["total_lost_sales"],
                                  np.broadcast_to(totals, raw["total_fulfilled"].shape)):
                raise ValueError("Lost-sales accounting mismatch")
            if not np.array_equal(initial + raw["total_received"] - raw["total_fulfilled"],
                                  raw["ending_stock"]):
                raise ValueError("Stock accounting mismatch")
            daily_cost = raw["closing_stock_unit_days"] * price
            order_cost = raw["n_orders"] * costs.fixed_order_cost
            n = len(totals)
            results.append(pd.DataFrame({
                "method": method, "k": np.repeat(multipliers, n),
                "id": np.tile(data["ids"], len(multipliers)),
                "total_demand": np.tile(totals, len(multipliers)),
                "cost_usd": (daily_cost + order_cost).ravel(),
                "initial_stock": np.tile(initial, len(multipliers)),
                **{name: values.ravel() for name, values in raw.items()},
            }))
    return pd.concat(results, ignore_index=True)


def summarize(paths, days, target, extra=()):
    keys = [*extra, "method", "k"]
    table = paths.assign(
        fill=paths.total_fulfilled / paths.total_demand.replace(0, np.nan),
        met=(paths.total_demand > 0) & paths.total_fulfilled.ge(target * paths.total_demand),
    )
    summary = table.groupby(keys, observed=True).agg(
        n_skus=("id", "size"), demand=("total_demand", "sum"), fulfilled=("total_fulfilled", "sum"),
        lost_units=("total_lost_sales", "sum"), orders=("n_orders", "sum"),
        stockout_days=("stockout_days", "sum"), unit_days=("closing_stock_unit_days", "sum"),
        cost_usd=("cost_usd", "sum"), macro_fill=("fill", "mean"),
        defined_skus=("fill", "count"), skus_at_target=("met", "sum"),
    ).reset_index()
    summary["pooled_fill"] = summary.fulfilled / summary.demand.replace(0, np.nan)
    summary["avg_inventory"] = summary.unit_days / (days * summary.n_skus)
    return summary


def choose(summary, target):
    """Use actual simulated grid points only. Never claim a below-target policy qualifies."""
    feasible = summary.loc[summary.pooled_fill.ge(target)]
    chosen = (feasible.sort_values(["cost_usd", "pooled_fill", "k"], ascending=[True, False, True])
              .drop_duplicates("method").set_index("method").reindex(METHODS).reset_index())
    chosen["target"] = target
    chosen["feasible"] = chosen.k.notna()
    return chosen


def deltas(table):
    result = table.copy()
    h = result.set_index("method").loc["H"]
    result["cost_change_pct_vs_H"] = (result.cost_usd / h.cost_usd - 1) * 100
    result["fill_change_pp_vs_H"] = (result.pooled_fill - h.pooled_fill) * 100
    return result


def check_historical(summary, archived):
    """Reproduce the earlier simulated historical baseline at every archived k."""
    old = archived.loc[archived.policy.eq("historical")].set_index("safety_multiplier").sort_index()
    if not len(old) or not old.history_days.eq(HISTORY).all() or not old.order_cover_days.eq(COVER).all():
        raise ValueError("Incorrect historical benchmark")
    current = summary.loc[summary.method.eq("H")].set_index("k").loc[old.index]
    for name, archive_name in [("demand", "total_demand"), ("fulfilled", "total_fulfilled"),
                               ("pooled_fill", "pooled_fill_rate"), ("cost_usd", "total_cost_usd")]:
        np.testing.assert_allclose(current[name], old[archive_name], rtol=0, atol=1e-8)
    return len(old)
