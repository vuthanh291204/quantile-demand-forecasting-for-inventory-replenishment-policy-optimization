# Week 10 — Group service constraints before the test comparison

## Assessment of the current global comparison

The direct validation candidates are Quantile `q=0.42` and Historical
`k=0.45`. They cost $972.15 and $995.50 and attain pooled fill 95.0029% and
95.3227%. The 2.35% observed cost difference compares two service levels that
differ by 0.3198 percentage points. At exactly 95%, the current frontier
interpolation gives a $14.96 (1.52%) Quantile advantage. Report both numbers
and label the second one as interpolated.

The prior explanation that Historical's excess service costs about $13 uses a
steeper marginal slope than the local refined data support. The observed
Historical point is $8.51 above its interpolated cost at 95% for a 0.3227
percentage-point fill excess, or about $26.36 per fill percentage point in
that local segment. This still leaves an equal-fill estimated difference of
about $14.96.

At the selected observed candidates, Quantile pooled fill is lower by group:
low −4.49 percentage points, middle −2.83 points, high +0.61 points. Macro
fill is lower overall by 1.83 points. It is accurate to say the aggregate
cost reduction comes with substantially worse service in low/middle-volume
groups and higher cost in the high-volume group; it is not a uniform policy
improvement.

The q=0.42 result sits directly on the 95% boundary. Selecting on the same
validation period creates optimism, and a 95.5% validation target is a
reasonable predeclared buffer for a later 95% test goal. Earlier interval
coverage results are a warning about calibration drift, but they do not
quantify how likely this new inventory policy is to fall below 95% on test.

## New validation experiment

Before any new test evaluation, compare global and sales-group policies using
only validation outcomes:

- Hold the 297-SKU subset, train-only group assignments, validation window
  `d_1606`–`d_1773`, lead time 3, 56-day initialization history, 7 cover days,
  scale 1, annual holding-rate assumption 20%, zero order fee, LightGBM 500
  trees, seed 29, and 28-day refits fixed.
- Quantile uses one shared q grid:
  `0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90, 0.95, 0.99`.
- Historical uses one shared k grid:
  `0.00, 0.25, 0.50, 0.75, 1.00, 1.25, 1.50, 1.75, 2.00, 2.25, 2.50, 2.75, 3.00`.
  Each family has 13 candidates. A global policy selects one value for all
  groups; a group policy selects one value for each low/middle/high group.
- Select the cheapest candidate subject to **pooled fill >=95.5%**. For
  group policies, apply this floor independently to all three groups. Then
  sum the three selected group costs. Exact cost ties resolve by lower fill
  above the floor, then lower parameter value, then candidate ID.
- Primary metric: pooled unit fill and total assumed inventory holding cost.
  Secondary metrics: macro fill and pooled/macro fill plus cost by group.
  Do not impose a macro or per-SKU gate in this experiment; report them as
  diagnostics. The 95.5% margin is used for both global and group strategies.
- Report the existing q=.42/k=.45 pair as a 95% reference. If feasible,
  freeze the best global q/k pair at 95.5% and the best group q/k pair at
  95.5% for one later retrospective test run. The test output must include
  every frozen candidate, not only the cheapest observed result.
- No formal non-inferiority margin is declared because there is no agreed
  business tolerance in USD or fill-rate points. After the frozen test,
  report paired SKU-bootstrap intervals without claiming equivalence from a
  non-significant difference. Do not use test results to reselect parameters.

This experiment increases group-policy flexibility from one global parameter
to three group parameters, equally for q and k. It tests whether service
segmentation helps; it is not a like-for-like claim that the group policy is
intrinsically superior to the global policy. All groups come from the frozen
`volume_group` column assigned using train-only demand.

## Commands

From the project root with `.venv` active:

```powershell
python -m src.simulation.run_calibration --config configs/inventory_group_service_validation.toml --forecast-config configs/inventory_group_service_validation_forecast.toml
```

Then analyze the new calibration run:

```powershell
python -m src.simulation.analyze_group_service_validation --calibration-run-id <RUN_ID>
```

The analyzer writes group/global candidate tables and a report under
`reports/simulation/week10_group_service_validation/<RUN_ID>/`. It does not
read test labels. The separate test-execution protocol must be updated and
committed before any new test labels are opened; the older frozen-test runner
contains only the earlier per-SKU validation choices.

## Result — validation run `b09c77f436e94cdea1922cca24d2c145`

The calibration evaluated 39 configurations over 297 SKUs and 168 validation
days. The analyzer rechecked the selected candidates against the source rows;
each selection is the minimum-cost feasible setting under the declared rule.
Test labels were not read.

| Scope | Policy | Selected parameter(s) | Pooled fill | Macro fill | Cost |
|---|---|---|---:|---:|---:|
| Global | Historical | k=0.75 | 96.7001% | 94.6670% | $1,071.45 |
| Global | Quantile | q=0.50 | 96.0375% | 93.4946% | $1,059.50 |
| By group | Historical | low/middle/high k=0.75/0.75/0.50 | 95.7504% | 94.3195% | $1,035.10 |
| By group | Quantile | low/middle/high q=0.70/0.60/0.40 | 95.7088% | 94.7508% | $1,057.58 |

Global Quantile is $11.94 cheaper than global Historical, but its pooled fill
is lower and its low/middle groups reach only 91.96%/94.23%. It does not meet
the 95.5% floor in every group. For the group-constrained comparison,
Historical costs $22.49 (2.17%) less than Quantile and has 0.0415 percentage
points higher pooled fill. Quantile's macro fill is 0.4312 points higher.
Thus Historical is better on the primary cost/pooled-fill pair, while
Quantile has the better aggregate macro result; neither dominates on every
reported dimension.

| Group | Historical k; pooled/macro; cost | Quantile q; pooled/macro; cost |
|---|---|---|
| Low | 0.75; 95.5521% / 94.3507%; $176.10 | 0.70; 95.9995% / 95.5898%; $188.42 |
| Middle | 0.75; 96.0621% / 95.2826%; $257.56 | 0.60; 95.5870% / 95.5914%; $261.29 |
| High | 0.50; 95.7000% / 93.2842%; $601.44 | 0.40; 95.7092% / 93.0180%; $607.88 |

The group-constrained result does **not** support a claim that Quantile
reduces inventory cost at comparable group-level service. It does support a
validation finding that train-only group tuning can keep every group's pooled
fill above 95.5%; the selected Quantile policy pays slightly more for a
higher overall macro fill. This is a policy result, not evidence of improved
LightGBM forecast accuracy. Selection used the same validation period, so
results can be optimistic. For one later retrospective test run, retain the
existing q=.42/k=.45 pair as a 95% reference and include the newly selected
global and group-specific pairs at the 95.5% validation floor (up to six
policy rules total). Report every frozen rule, subject to the separate
test-protocol and commit/seal requirement.
