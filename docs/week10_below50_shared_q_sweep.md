# Week 10 — Extend the shared-q validation frontier below q50

## Purpose

The prior shared-q grid ended at q50, whose pooled validation fill was
95.96%. The Week 10 gate requires both policy frontiers to bracket 95% pooled
fill before comparing their costs there. This follow-up adds lower shared q
levels so Quantile can produce an observed point below 95%, while retaining
q50 as the overlap/reference point. It is a new validation experiment; prior
runs and the already-opened test results remain unchanged.

## Predeclared protocol

- Use the same frozen 297-SKU cohort and validation days `d_1606`–`d_1773`
  (168 days). Do not read test labels or choose settings from test results.
- Use one shared q for every SKU and the same q for the 3-day reorder point
  and 10-day order-up-to forecast.
- Shared q grid: `0.25, 0.30, 0.35, 0.40, 0.45, 0.48, 0.50`. The denser
  points near q50 help locate the 95% fill crossing; q25–q40 provide lower
  settings if q45–q48 still exceed the target.
- Keep lead time 3 days, 56-day initial history, 7 cover days, forecast scale
  1.0, 20% annual holding rate, zero fixed order fee, LightGBM 500 trees,
  seed 29, and refit every 28 days.
- Re-run the same Historical frontier in the calibration run: `W=56`,
  `c=7`, and `k=0, 0.5, ..., 8.0`. This keeps both families on one cohort,
  one split, and one simulator run.
- Compare total holding cost on the pooled unit fill axis. Build the
  non-dominated frontier and linearly interpolate each family at exactly 95%.
  Apply the existing gate: Quantile cost at 95% must be no greater than
  Historical cost at 95%. If either family does not bracket 95%, report
  `NOT_EVALUABLE` and do not treat the nearest point as a matched-fill pass.

## Run

With the project virtual environment active:

```powershell
python -m src.simulation.run_calibration --config configs/inventory_quantile_below50_frontier.toml --forecast-config configs/inventory_quantile_below50_forecast.toml
```

Then use the calibration run ID with:

```powershell
python -m src.simulation.analyze_fill_cost_frontier --calibration-run-id <RUN_ID>
```

The calibration and frontier outputs are validation-only. Keep them as a new
run under `reports/`; do not overwrite previous results or use test labels to
adjust the grid.
