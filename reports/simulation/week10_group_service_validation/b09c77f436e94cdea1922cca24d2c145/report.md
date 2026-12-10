# Validation: global and sales-group q/k selection

- Calibration run: `b09c77f436e94cdea1922cca24d2c145`
- Forecast run: `a62e9073067a4f78b0f6ea9000d3e9ab`
- Scope: frozen 297-SKU subset, validation only; test labels not read.
- Predeclared pooled fill floor: 95.5% overall for global settings; independently in each group for group settings.
- Primary metric: pooled fill. Secondary: macro fill and pooled/macro fill by group.
- Quantile q and Historical k each have 13 shared candidate values; group policies select one value per train-only sales group.

## Selected parameters

| Scope | Policy | Group | Parameter | Status |
|---|---|---|---:|---|
| Global | historical | all | 0.75 | selected |
| Global | quantile | all | 0.5 | selected |
| By group | historical | low | 0.75 | selected |
| By group | historical | middle | 0.75 | selected |
| By group | historical | high | 0.5 | selected |
| By group | quantile | low | 0.7 | selected |
| By group | quantile | middle | 0.6 | selected |
| By group | quantile | high | 0.4 | selected |

## Overall policy outcomes

| Scope | Policy | Pooled fill | Macro fill | Cost (USD) | Orders | Status |
|---|---|---:|---:|---:|---:|---|
| global | historical | 96.7001% | 94.6670% | 1071.45 | 5056 | selected |
| group | historical | 95.7504% | 94.3195% | 1035.10 | 5027 | selected |
| global | quantile | 96.0375% | 93.4946% | 1059.50 | 4687 | selected |
| group | quantile | 95.7088% | 94.7508% | 1057.58 | 4554 | selected |

## Sales-group outcomes

| Scope | Policy | Group | Parameter | Pooled fill | Macro fill | Cost (USD) | Orders | Status |
|---|---|---|---:|---:|---:|---:|---:|---|
| global | historical | high | 0.75 | 96.9439% | 94.3485% | 637.79 | 1801 | selected |
| global | historical | low | 0.75 | 95.5521% | 94.3507% | 176.10 | 1481 | selected |
| global | historical | middle | 0.75 | 96.0621% | 95.2826% | 257.56 | 1774 | selected |
| group | historical | low | 0.75 | 95.5521% | 94.3507% | 176.10 | 1481 | selected |
| group | historical | middle | 0.75 | 96.0621% | 95.2826% | 257.56 | 1774 | selected |
| group | historical | high | 0.5 | 95.7000% | 93.2842% | 601.44 | 1772 | selected |
| global | quantile | high | 0.5 | 96.8039% | 94.8694% | 679.92 | 1618 | selected |
| global | quantile | low | 0.5 | 91.9606% | 91.4325% | 143.78 | 1430 | selected |
| global | quantile | middle | 0.5 | 94.2251% | 94.1959% | 235.80 | 1639 | selected |
| group | quantile | low | 0.7 | 95.9995% | 95.5898% | 188.42 | 1269 | selected |
| group | quantile | middle | 0.6 | 95.5870% | 95.5914% | 261.29 | 1567 | selected |
| group | quantile | high | 0.4 | 95.7092% | 93.0180% | 607.88 | 1718 | selected |

## Interpretation limits

The q/k values are selected on validation, so these outcomes are development results and can be optimistic.
The 95.5% floor is a predeclared safety margin for the later 95% service goal, not a guarantee of test fill.
A group-specific policy has three tuning values while a global policy has one; report it as an added-flexibility experiment.
No test result or forecast-accuracy improvement is implied. Costs use the project's assumed holding-cost proxy.
