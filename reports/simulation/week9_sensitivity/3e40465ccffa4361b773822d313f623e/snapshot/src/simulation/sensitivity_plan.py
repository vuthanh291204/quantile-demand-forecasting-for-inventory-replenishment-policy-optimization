"""Validate the week 9 grid without training, simulation or demand-label reads.

Run: python -m src.simulation.sensitivity_plan
The batch experiment belongs to week 9 item 2, after this plan is confirmed.
"""

from __future__ import annotations

import argparse
import csv
import math
import tomllib
from dataclasses import dataclass, replace
from pathlib import Path

from src.data.split import REPO_ROOT, load_config
from src.forecast.quantile_model import load_quantile_config
from src.simulation.calibration import load_calibration_config
from src.simulation.holding_cost import _nonnegative_finite
from src.simulation.inventory import _integer
from src.simulation.metrics import load_inventory_cost_config, load_service_config
from src.simulation.quantile_policy import DEFAULT_CONFIG as FORECAST_CONFIG

DEFAULT_CONFIG = REPO_ROOT / "configs" / "inventory_sensitivity.toml"
SUBSET_PATH = REPO_ROOT / "configs" / "subset_ids.csv"


@dataclass(frozen=True)
class SensitivityConfig:
    annual_holding_rates: tuple[float, ...]
    lead_time_days: tuple[int, ...]
    target_fill_rates: tuple[float, ...]
    fixed_order_costs: tuple[float, ...]
    tolerances: tuple[float, ...]
    calibration_run: str
    matching_run: str
    split: str = "valid"

    def __post_init__(self):
        if self.split != "valid":
            raise ValueError("Week 9 sensitivity supports validation only")
        for name in ("annual_holding_rates", "lead_time_days", "target_fill_rates",
                     "fixed_order_costs", "tolerances"):
            values = tuple(getattr(self, name))
            for value in values:
                if name == "lead_time_days":
                    _integer(value, name, minimum=1)
                else:
                    _nonnegative_finite(value, name)
                    if name in ("annual_holding_rates", "target_fill_rates") and value == 0:
                        raise ValueError(f"{name} must be positive")
                    if name in ("target_fill_rates", "tolerances") and value > 1:
                        raise ValueError(f"{name} must not exceed 1")
            if not values or values != tuple(sorted(set(values))):
                raise ValueError(f"{name} must be nonempty, unique and increasing")
            object.__setattr__(self, name, values)
        if self.tolerances[0] != 0:
            raise ValueError("Exact service matching must remain the primary comparison")
        for name in ("calibration_run", "matching_run"):
            value = getattr(self, name)
            if not isinstance(value, str) or len(value) != 32 or any(c not in "0123456789abcdef" for c in value):
                raise ValueError(f"{name} must be an explicit MLflow run id")

    @property
    def scenario_count(self):
        return math.prod(len(getattr(self, name)) for name in (
            "annual_holding_rates", "lead_time_days", "target_fill_rates", "fixed_order_costs",
        ))


def load_sensitivity_config(path=DEFAULT_CONFIG):
    with Path(path).open("rb") as stream:
        raw = tomllib.load(stream)
    return SensitivityConfig(**raw["experiment"], **raw["grid"],
                             **raw["matching"], **raw["reference"])


def build_sensitivity_plan(config, *, calibration, split, costs, service, forecast, n_series):
    """Check cross-config compatibility and count work, never evaluate outcomes."""
    _integer(n_series, "n_series", minimum=1)
    base_values = {
        "annual_holding_rates": costs.holding.annual_holding_rate,
        "lead_time_days": calibration.lead_time_days,
        "target_fill_rates": service.primary_target,
        "fixed_order_costs": costs.fixed_order_cost,
    }
    if any(value not in getattr(config, name) for name, value in base_values.items()):
        raise ValueError("Sensitivity grid must include the existing base scenario")
    if config.target_fill_rates != service.sensitivity_targets:
        raise ValueError("Sensitivity targets must match the declared service configuration")
    if not set(calibration.quantiles).issubset(forecast.quantiles):
        raise ValueError("Policy quantiles must be fitted by the cumulative forecast model")
    if max((*calibration.history_days, calibration.initial_history_days)) > split.train_end - split.first_day + 1:
        raise ValueError("Training history is too short for the policy/initialization windows")
    by_lead = {lead: replace(calibration, lead_time_days=lead) for lead in config.lead_time_days}
    if max(max(cfg.period_days) for cfg in by_lead.values()) > split.horizon:
        raise ValueError("Declared week 9 cumulative periods must fit within the forecast horizon")
    if split.valid_end + max(max(cfg.period_days) for cfg in by_lead.values()) > split.last_day:
        raise ValueError("Need known calendar dates for every cumulative forecast end day")
    counts = {
        "fixed": len(calibration.history_days) * len(calibration.safety_multipliers) * len(calibration.order_cover_days),
        "historical": len(calibration.history_days) * len(calibration.safety_multipliers) * len(calibration.order_cover_days),
        "quantile": len(calibration.quantiles) * len(calibration.order_cover_days) * len(calibration.forecast_scales),
    }
    return {
        "scenario_count": config.scenario_count,
        "matching_comparisons": config.scenario_count * len(config.tolerances),
        "periods_by_lead": {lead: cfg.period_days for lead, cfg in by_lead.items()},
        "candidates_per_policy": counts,
        "candidate_series_paths": len(by_lead) * n_series * sum(counts.values()),
        "validation_days": split.valid_end - split.train_end,
        "n_series": n_series,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    args = parser.parse_args()
    config = load_sensitivity_config(args.config)
    # Read identity only. No EDA volume groups or sales labels enter this check.
    with SUBSET_PATH.open(encoding="utf-8", newline="") as stream:
        ids = [row["id"] for row in csv.DictReader(stream)]
    if not ids or any(not value.strip() for value in ids) or len(ids) != len(set(ids)):
        raise ValueError("Subset must contain nonempty, unique series ids")
    split = load_config()
    plan = build_sensitivity_plan(
        config, calibration=load_calibration_config(), split=split,
        costs=load_inventory_cost_config(), service=load_service_config(),
        forecast=load_quantile_config(FORECAST_CONFIG), n_series=len(ids),
    )
    print("Week 9 item 1: sensitivity plan; all operating values are assumptions.")
    print(f"Validation: {plan['n_series']} series x {plan['validation_days']} days "
          f"(d_{split.train_end + 1}..d_{split.valid_end})")
    print(f"Annual holding rates: {config.annual_holding_rates}")
    print(f"Lead times (calendar days): {config.lead_time_days}")
    print(f"Target unit fill rates: {config.target_fill_rates}")
    print(f"Fixed order costs (USD per SKU-location placement): {config.fixed_order_costs}")
    print(f"Scenarios: {plan['scenario_count']}; comparisons including tolerances: {plan['matching_comparisons']}")
    for lead, periods in plan["periods_by_lead"].items():
        print(f"L={lead}: required cumulative periods={periods}")
    print(f"Candidates per policy: {plan['candidates_per_policy']}")
    print(f"Candidate-series inventory paths across lead times: {plan['candidate_series_paths']}")
    print("Costs/targets reuse paths within a lead time; parameter selection is repeated per scenario.")
    print("With zero order fee, changing a common positive holding rate only rescales costs.")
    print("Preflight only: model_trained=false; inventory_simulated=false; test_evaluated=false")


if __name__ == "__main__":
    main()
