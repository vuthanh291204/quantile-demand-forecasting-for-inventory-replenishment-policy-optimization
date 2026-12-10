# Week 10 — Validation sweep: cost at a common fill target

## Purpose

Test whether a single shared cumulative-demand quantile level can produce a
lower inventory cost than the historical policy at the same 95% pooled unit
fill target. This is a new validation experiment; it does not alter earlier
calibration or frozen test results.

## Predeclared sweep

- Data: the frozen 297-SKU subset; train through `d_1605`, validation
  `d_1606`–`d_1773` (168 days). Test labels are not used.
- Shared simulation assumptions: lead time 3 days, 56-day historical window,
  7 cover days, 20% annual holding rate, zero fixed order fee, and one common
  train-only initial stock state per SKU.
- Quantile policy: one common `q` across all SKUs, `q=0.80, 0.81, …, 0.99`;
  forecast scale fixed at 1.0. The same q is used for the 3-day reorder point
  and 10-day order-up-to level. The cumulative LightGBM models refit every
  28 days with 500 trees, as in the current validation protocol.
- Historical policy: fixed 56-day lookback and 7 cover days; shared safety
  multiplier `k=0.0, 0.5, …, 8.0`.
- The fixed policy rows emitted by the shared calibration engine are not part
  of this comparison.

## Comparison and gate

Pooled unit fill is the primary service axis:
`sum(fulfilled units) / sum(demanded units)` across the same 297 SKUs.
Macro fill (mean SKU fill among SKUs with positive validation demand) is
reported as a companion metric. Total validation holding cost is summed over
the same cohort; costs use the project’s M5 sell-price proxy and are not
procurement or lost-sales costs.

For each policy family, plot every shared-parameter setting as one point on
the cost-versus-pooled-fill chart. Build the non-dominated frontier and
linearly interpolate its cost at exactly 95% pooled fill. Report the two
bracketing observed settings alongside the interpolated value. Also report
the lowest-cost observed setting that attains at least 95% pooled fill, so
the interpolation is not mistaken for a directly simulated configuration.

**Gate:** `quantile_cost_at_95%_pooled_fill <= historical_cost_at_95%_pooled_fill`.
The gate is `NOT_EVALUABLE` if either family does not bracket 95% pooled fill.
This gate applies to validation only; it does not by itself authorize using a
policy in the demo or claim effectiveness on the test period.

## Commands

From the repository root with `.venv` active:

```powershell
python -m src.simulation.run_calibration --config configs/inventory_fill_cost_frontier.toml --forecast-config configs/inventory_quantile_fill_cost_frontier.toml
python -m src.simulation.analyze_fill_cost_frontier --calibration-run-id <RUN_ID>
```

The first command prints the calibration run ID. The second writes the point
table, frontier summary, gate result, and PNG/SVG chart under
`reports/simulation/week10_fill_cost_frontier/<RUN_ID>/`.
