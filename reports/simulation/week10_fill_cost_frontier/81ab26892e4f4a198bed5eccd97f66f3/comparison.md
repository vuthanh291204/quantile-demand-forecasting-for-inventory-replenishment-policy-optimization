# Validation comparison: shared Quantile q vs Historical k

- Calibration run: `81ab26892e4f4a198bed5eccd97f66f3`
- Forecast run: `3d097947000240b6aa087915e8fea419`
- Scope: 297 SKUs, 168 validation days (`d_1606`–`d_1773`)
- Test labels read: no
- Primary rule: cheapest directly simulated global setting with pooled unit fill at least 95%
- Secondary metric: macro unit fill

## Selected observed candidates

| Policy | Parameter | Pooled fill | Macro fill | Total holding cost |
|---|---:|---:|---:|---:|
| Quantile | q=0.42 | 95.0029% | 91.5068% | $972.15 |
| Historical | k=0.45 | 95.3227% | 93.3329% | $995.50 |

Quantile costs $23.36 less (2.35%) and meets the overall pooled-fill floor,
but its fill is 0.3198 percentage points below Historical. Its macro fill is
1.8261 points lower. Thus the observed-candidate gate passes under the stated
`pooled fill >= 95%` rule; it is not an exact-fill comparison.

As a sensitivity check, linear interpolation on the observed non-dominated
frontiers estimates cost at exactly 95% pooled fill as $972.03 for Quantile
and $986.99 for Historical (Quantile lower by $14.96, or 1.52%). The direct
candidate comparison is primary because it does not require interpolation.

## Breakdown by training-only sales-volume group

| Group | Historical pooled fill | Historical macro fill | Historical cost | Quantile pooled fill | Quantile macro fill | Quantile cost |
|---|---:|---:|---:|---:|---:|---:|
| Low | 94.1973% | 92.9998% | $163.11 | 89.7111% | 89.5365% | $131.28 |
| Middle | 94.7635% | 93.9459% | $237.27 | 91.9288% | 91.6549% | $207.77 |
| High | 95.5472% | 93.0341% | $595.13 | 96.1559% | 93.3643% | $633.09 |

The pooled aggregate is influenced more by high-volume products. Quantile is
cheaper but serves the low and middle groups less in this run; it costs more
in the high group. The result therefore supports reporting both pooled and
macro fill and not describing the policy as uniformly better across SKUs.

## Interpretation and limits

This is evidence about inventory-policy outcomes on validation, not evidence
that LightGBM forecast accuracy improved. It evaluates one shared q against
one shared k, which gives both methods one global tuning parameter. The
validation-selected result has not been evaluated on test. Earlier test
results concern different, previously selected policies; their bootstrap
interval does not quantify uncertainty for this q/k pair. A later run on the
same historical test period will be retrospective because that period has
already been examined for older policies.

Machine-readable sources are `gate.json`, `global_sweep_points.csv`,
`pareto_frontiers.csv`, and `cost_at_target_summary.csv` in this directory.
