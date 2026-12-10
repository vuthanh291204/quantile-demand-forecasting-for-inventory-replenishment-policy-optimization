# Week 10 — Select a shared or sales-group quantile on validation

## Why the q80–q99 screen is not enough

The q80–q99 global sweep gives pooled validation fill 98.24% and macro fill
97.12% at its least-cost quantile, q80. This is above the 96% selection target
by 2.24 percentage points. To look for a less costly setting closer to the
target, this follow-up trains a small lower-q grid using the same 3-day and
10-day cumulative horizons as the q80–q99 screen.

The old q50 trial is not merged into this comparison: it was trained with
additional 4-day and 6-day horizons, which changed the quantile model's
training rows. The new lower-q screen uses only periods 3 and 10, matching the
q80–q99 run.

## Selection candidates and rules

- Lower-q candidates: `0.50, 0.60, 0.70, 0.75, 0.79`; combine their validation
  outcomes with q80–q99 from the existing frontier run.
- Global option: use one q across all 297 SKUs.
- Sales-group option: use one q for each training-only volume group
  (`low`, `middle`, `high`); never choose a separate q per SKU.
- Keep lead time 3 days, 56-day history for the common initial inventory,
  7 cover days, scale 1.0, LightGBM 500 trees, refit every 28 days, and the
  same 297-SKU validation window.
- Select the lowest validation cost subject to overall pooled fill and macro
  fill both being at least 96%. For the group option, additionally require
  every training-volume group to have pooled and macro fill at least 95%.
  Report group metrics even when the overall target is met.
- Resolve exact cost ties by the lower overall pooled fill, then the lower q
  (or lexicographically lower group-q tuple).

The 96% validation threshold is a selection margin intended to absorb some
drop on test; it does not guarantee 95% test fill. The existing test period
has already been evaluated for earlier policies, so a new test result on this
same period will be a repeat/retrospective comparison, not a first untouched
holdout. Preserve the old results and label the new run separately.

## Lower-q validation command

```powershell
python -m src.simulation.run_calibration --config configs/inventory_quantile_lowq_selection.toml --forecast-config configs/inventory_quantile_lowq_forecast.toml
```

After this run, combine its q50/q60/q70/q75/q79 candidate rows with q80–q99
from the prior frontier run. Do not use the per-SKU `selected_by_quantile`
rows for this comparison: the selection unit is one shared q or one q per
training-derived sales group.
