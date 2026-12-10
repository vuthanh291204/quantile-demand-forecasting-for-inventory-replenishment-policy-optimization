# Week 10 — Matched global-parameter refinement near 95% fill

## Why this is a new validation experiment

The previous q25–q50 run passed the original interpolated frontier gate by a
small amount. That result remains recorded as run
`26d9cf34a5ca43b3aa2b3f37eda7c770`. This follow-up checks the decision using
directly simulated settings near the target, so a wide interpolation interval
does not decide the result. It does not overwrite or relabel the previous run.

## Predeclared comparison

- Primary service metric: pooled unit fill,
  `sum(fulfilled units) / sum(demand)`, over the same 297 SKUs and 168
  validation days. Operational comparison: for each policy family, take the
  directly simulated setting with the lowest total cost among settings whose
  pooled fill is at least 95%.
- Report macro fill as a secondary metric. It is the equal-SKU mean fill among
  SKUs with positive demand. Also report each selected candidate's fill and
  cost, since the two selected points may exceed 95% by different amounts.
  Break out pooled and macro fill for the existing train-only low/middle/high
  sales groups as descriptive results; do not tune separate group parameters
  in this shared-parameter comparison.
- Use one shared scalar per policy across all SKUs: Historical varies `k`,
  Quantile varies `q`. This keeps both families at one-dimensional global
  tuning freedom. Do not compare a group-specific q policy with a global k
  policy as if they had equal flexibility.
- Refined grid: Historical `k=0.30, 0.35, 0.40, 0.45, 0.50`, plus `k=0.0`
  as the below-target anchor; Quantile `q=0.41, 0.42, ..., 0.47`, plus
  `q=0.40` as the below-target anchor. The anchors are included in the run so
  the candidate curves are observed under one forecast configuration.
- Keep the frozen 297-SKU subset, validation `d_1606`–`d_1773`, lead time 3,
  56-day initial history, 7 cover days, scale 1.0, 20% annual holding rate,
  zero order fee, LightGBM 500 trees, seed 29, and 28-day refit interval.
  Fit the same q set jointly in each forecast block so finite-grid quantile
  rearrangement is consistent across the candidate q values.
- The original interpolation result remains a secondary diagnostic. The
  primary PASS/FAIL for this refinement uses the lowest observed costs among
  candidates meeting pooled fill >=95%; if either policy has no observed
  feasible point, report `NOT_EVALUABLE`.
- No test labels are read while choosing settings. A later test comparison
  must freeze one validation-selected candidate per family first. The test
  period has already been evaluated for older policies, so any new test run
  is a retrospective re-evaluation, not a previously untouched holdout.

## Interpreting pooled and macro fill

Pooled fill weights each unit of demand equally, so high-volume SKUs account
for more of the total. Macro fill gives each SKU with demand equal weight. A
policy may therefore have higher pooled fill while serving some low-volume
SKUs less reliably; report both, but use pooled fill for the predeclared
primary comparison.

## Run

```powershell
python -m src.simulation.run_calibration --config configs/inventory_quantile_equal_frontier_refinement.toml --forecast-config configs/inventory_quantile_equal_frontier_refinement_forecast.toml
```

After calibration finishes, analyze direct points and retain the old
interpolated diagnostic:

```powershell
python -m src.simulation.analyze_fill_cost_frontier --calibration-run-id <RUN_ID> --comparison-method observed
```

All outputs are validation-only and are written as a new run.

## Result — validation run `81ab26892e4f4a198bed5eccd97f66f3`

The cheapest directly simulated candidates with pooled fill at least 95% are
Quantile `q=0.42` and Historical `k=0.45`:

| Policy | Pooled fill | Macro fill | Total simulated holding cost |
|---|---:|---:|---:|
| Quantile, q=0.42 | 95.0029% | 91.5068% | $972.15 |
| Historical, k=0.45 | 95.3227% | 93.3329% | $995.50 |

Under the predeclared observed-candidate rule, Quantile costs $23.36 (2.35%)
less, while its pooled fill is 0.3198 percentage points lower and still just
above the 95% threshold. The same run's interpolated frontier estimates are
$972.03 for Quantile and $986.99 for Historical, a $14.96 (1.52%) estimated
difference. The observed-candidate rule is primary; interpolation remains a
sensitivity check.

Macro fill is 1.8261 percentage points lower for Quantile at the selected
observed candidates (91.51% versus 93.33%). Descriptive fill/cost by train-only
sales-volume group is:

| Sales group | Historical pooled / macro fill | Historical cost | Quantile pooled / macro fill | Quantile cost |
|---|---:|---:|---:|---:|
| Low | 94.20% / 93.00% | $163.11 | 89.71% / 89.54% | $131.28 |
| Middle | 94.76% / 93.95% | $237.27 | 91.93% / 91.65% | $207.77 |
| High | 95.55% / 93.03% | $595.13 | 96.16% / 93.36% | $633.09 |

The aggregate Quantile cost advantage comes with lower fill in the low and
middle groups and higher cost in the high group. This supports the concern
that pooled and macro results reflect different SKU weighting. It is a
policy-level result; it does not show that LightGBM forecast accuracy
improved. The validation threshold is met overall, but the group results show
that the policy does not meet 95% pooled fill in each group.

This comparison has no confidence interval yet. The earlier bootstrap used a
different, previously evaluated test policy and cannot establish uncertainty
for this validation-selected q/k pair. The test period has already been used
for earlier policies, so a future run of this pair would be a retrospective
test evaluation rather than a first untouched holdout. No test labels were
read in this validation run.
