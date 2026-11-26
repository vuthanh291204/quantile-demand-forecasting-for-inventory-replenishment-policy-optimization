"""Guard validation-only scope and compatibility before a sensitivity batch."""

from dataclasses import replace

import pytest

from src.data.split import load_config
from src.forecast.quantile_model import load_quantile_config
from src.simulation.calibration import load_calibration_config
from src.simulation.metrics import load_inventory_cost_config, load_service_config
from src.simulation.quantile_policy import DEFAULT_CONFIG as FORECAST_CONFIG
from src.simulation.sensitivity_plan import (
    build_sensitivity_plan,
    load_sensitivity_config,
    main,
)


@pytest.fixture
def settings():
    return {
        "calibration": load_calibration_config(), "split": load_config(),
        "costs": load_inventory_cost_config(), "service": load_service_config(),
        "forecast": load_quantile_config(FORECAST_CONFIG), "n_series": 297,
    }


def test_preflight_does_not_read_demand_train_simulate_or_start_mlflow(monkeypatch, capsys):
    def forbidden(*args, **kwargs):
        raise AssertionError("Preflight must not evaluate experiments")

    monkeypatch.setattr("sys.argv", ["sensitivity_plan"])
    for name in (
        "pandas.read_parquet", "mlflow.start_run",
        "src.forecast.cumulative_quantiles.fit_cumulative_quantiles",
        "src.simulation.calibration.simulate_candidates",
        "src.simulation.inventory.simulate_inventory",
    ):
        monkeypatch.setattr(name, forbidden)
    main()
    output = capsys.readouterr().out
    assert "d_1606..d_1773" in output
    assert "model_trained=false; inventory_simulated=false; test_evaluated=false" in output


def test_test_split_is_rejected():
    with pytest.raises(ValueError, match="validation only"):
        replace(load_sensitivity_config(), split="test")


@pytest.mark.parametrize("change", [
    {"annual_holding_rates": (0.0, 0.2)},
    {"annual_holding_rates": (0.2, float("nan"))},
    {"fixed_order_costs": (-1.0, 0.0)},
    {"lead_time_days": (3, 7.5)},
    {"lead_time_days": (True, 3)},
    {"target_fill_rates": (0.9, 1.1)},
    {"target_fill_rates": (0.95, 0.90)},
    {"tolerances": (0.005,)},
    {"matching_run": "latest"},
])
def test_invalid_assumptions_are_rejected(change):
    with pytest.raises((TypeError, ValueError)):
        replace(load_sensitivity_config(), **change)


def test_missing_base_case_is_rejected(settings):
    cfg = replace(load_sensitivity_config(), fixed_order_costs=(0.1, 1.0))
    with pytest.raises(ValueError, match="base scenario"):
        build_sensitivity_plan(cfg, **settings)


def test_lead_time_must_leave_enough_history_for_sample_deviation(settings):
    cfg = replace(load_sensitivity_config(), lead_time_days=(3, 28))
    with pytest.raises(ValueError, match="History lengths must exceed lead time"):
        build_sensitivity_plan(cfg, **settings)


def test_longest_cumulative_period_must_fit_declared_horizon(settings):
    cfg = replace(load_sensitivity_config(), lead_time_days=(3, 22))
    with pytest.raises(ValueError, match="forecast horizon"):
        build_sensitivity_plan(cfg, **settings)


def test_cannot_plan_a_policy_quantile_without_a_matching_forecast(settings):
    settings["forecast"] = replace(settings["forecast"], quantiles=(0.5, 0.95))
    with pytest.raises(ValueError, match="Policy quantiles must be fitted"):
        build_sensitivity_plan(load_sensitivity_config(), **settings)


def test_service_grid_cannot_silently_diverge_from_declared_targets(settings):
    cfg = replace(load_sensitivity_config(), target_fill_rates=(0.95, 0.98))
    with pytest.raises(ValueError, match="declared service configuration"):
        build_sensitivity_plan(cfg, **settings)
