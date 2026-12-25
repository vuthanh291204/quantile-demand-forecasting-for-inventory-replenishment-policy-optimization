"""Real prepared-source integration and UI regressions for the P3a demo."""

import json
from dataclasses import replace
from datetime import date

import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from app.charts import forecast_chart
from app.service import (
    evaluate_request,
    load_sources,
    pending_from_editor,
    plan_payload,
    source_fingerprint,
    summary_table,
)
from src.data.split import REPO_ROOT

DAY_ONE = "2011-01-29"
DEFAULT_ID = "FOODS_1_190_CA_3_evaluation"


@pytest.fixture(scope="module")
def sources():
    return load_sources()


def request(sources, **changes):
    values = {"series_id": DEFAULT_ID, "origin_day": 1689, "on_hand": 9, "pending_orders": {1691: 4},
              "simulation_days": 28}
    return evaluate_request(sources, **(values | changes))


def make_app():
    return AppTest.from_file(REPO_ROOT / "app" / "streamlit_app.py", default_timeout=60).run()


def submit(a):
    a.button(key="submit_plan").click().run()
    assert not a.exception


def open_tab(a, index):
    a.session_state["view"] = a.tabs[index].label
    a.run()
    assert not a.exception


def test_prepared_request_reproduces_orders_and_replay(sources):
    result = request(sources)
    decisions = result["initial"]
    assert [d["policy"] for d in decisions] == ["P3a", "P1", "H"]
    assert [d["k"] for d in decisions] == [.11, .17, .46]
    assert [d["reorder_point"] for d in decisions] == [13, 12, 16]
    assert [d["order_quantity"] for d in decisions] == [26, 0, 32]
    assert decisions[0]["arrival_day"] == 1692
    assert decisions[0]["safety_stock"] == pytest.approx(1.12585263)
    assert decisions[1]["risk"] == decisions[2]["risk"]
    assert decisions[0]["lead_demand"] == decisions[1]["lead_demand"]
    assert [s["total_demand"] for s in result["replay"].summaries] == [107] * 3
    assert [s["total_fulfilled"] for s in result["replay"].summaries] == [105, 105, 107]
    assert [s["decision_and_future_total_cost"] for s in result["replay"].summaries] == pytest.approx(
        [.235200, .223923, .300175], abs=1.e-6)
    assert len(result["replay"].daily) == 84


def test_e5_only_affects_primary_decision(sources):
    inputs = sources.inputs.copy()
    inputs.loc[(DEFAULT_ID, 1689), "e5_spread"] = 0.
    decisions = request(replace(sources, inputs=inputs))["initial"]
    assert decisions[0]["order_quantity"] == 0
    assert decisions[1:] == request(sources)["initial"][1:]


def test_future_labels_never_change_initial_order(sources):
    altered = sources.history.copy()
    altered.loc[altered.d.str.slice(2).astype(int).gt(1689), "sales"] = 0
    result = request(replace(sources, history=altered))
    assert result["initial"] == request(sources)["initial"]
    assert all(s["status"] == "no_demand" for s in result["replay"].summaries)
    table = summary_table(result)
    assert table["Đáp ứng (%)"].isna().all()
    assert set(table["Trạng thái"]) == {"Không có nhu cầu"}


def test_no_test_labels_or_eda_groups_enter_sources(sources):
    assert sources.history.d.str.slice(2).astype(int).max() == 1773
    assert set(sources.metadata) == {"id", "item_id", "store_id"}


@pytest.mark.parametrize("changes", [{"origin_day": 1634}, {"origin_day": 1774},
                                    {"series_id": "absent"}, {"pending_orders": {1688: 4}},
                                    {"on_hand": -1}, {"on_hand": 1.5},
                                    {"origin_day": 1745, "simulation_days": 29}])
def test_backend_rejects_out_of_scope_requests(sources, changes):
    with pytest.raises(ValueError):
        request(sources, **changes)


def test_editor_aggregates_and_preserves_orders_beyond_replay(sources):
    origin_date = sources.calendar_date(1689)
    frame = pd.DataFrame({"arrival_date": [sources.calendar_date(1691), sources.calendar_date(1691),
                                          sources.calendar_date(1750), None],
                          "quantity": [2., 3., 7., np.nan]})
    pending = pending_from_editor(frame, origin_day=1689, day_one=DAY_ONE)
    assert pending == {1691: 5, 1750: 7}
    assert origin_date < frame.arrival_date[0]
    result = request(sources, pending_orders=pending)
    assert all(p[1750] == 7 for p in result["replay"].pending_orders.values())


@pytest.mark.parametrize("arrival,quantity", [(date(2015, 9, 20), -1), (date(2015, 9, 20), 1.5),
                                             (None, 2), (date(2015, 9, 20), None),
                                             ("2015-07-20", 2), (date(2011, 1, 29), 2),
                                             (date(2015, 9, 20), True)])
def test_editor_rejects_invalid_or_partial_rows(arrival, quantity):
    frame = pd.DataFrame({"arrival_date": [arrival], "quantity": [quantity]})
    with pytest.raises(ValueError):
        pending_from_editor(frame, origin_day=1689, day_one=DAY_ONE)


def test_forecast_crossing_is_visible_and_values_are_preserved():
    daily = pd.DataFrame({"day": [1, 2], "date": pd.date_range("2015-01-01", periods=2),
                          "q05": [5., 1.], "q50": [3., 2.], "q90": [2., 4.], "q95": [1., 5.]})
    before = daily.copy(deep=True)
    chart, crossing = forecast_chart(daily)
    assert crossing == 1
    assert np.isnan(chart.data[0].y[0])
    assert list(chart.data[2].y) == [5., 1.]
    pd.testing.assert_frame_equal(before, daily)


def test_saved_comparison_and_validation_boundary(sources):
    assert sources.origins == [1689, 1717, 1745]
    assert sources.comparison.method.tolist() == ["P3a", "P1", "H"]
    assert sources.comparison.meets_95.tolist() == [True, False, True]
    assert sources.comparison.lost_units.tolist() == [2783, 2994, 2697]
    assert sources.comparison.early_floor.eq(.955).all()
    assert any(p.endswith("components.parquet") for p, _, _ in source_fingerprint())
    assert request(sources, origin_day=1745, pending_orders={})["replay"].daily.day.max() == 1773


def test_default_ui_and_policy_switch_preserve_primary():
    a = make_app()
    assert not a.exception and not a.metric and not a.tabs
    assert a.button(key="submit_plan").label == "Dự báo và đề xuất"
    submit(a)
    assert not a.toggle
    assert [m.value for m in a.metric] == ["26 đơn vị", "13", "13", "39"]
    open_tab(a, 1)
    assert len(a.get("download_button")) == 2
    assert a.session_state["result_policy"] == "P3a"
    a.button_group(key="result_policy").set_value("P1").run()
    assert not a.exception
    assert a.metric[0].value == "26 đơn vị"
    assert a.session_state["result_policy"] == "P1"
    open_tab(a, 2)
    table = next(e.value for e in a.dataframe if "Đạt 95%" in e.value)
    assert table["Đạt 95%"].tolist() == ["Đạt", "Chưa đạt", "Đạt"]
    assert len(a.get("download_button")) == 1
    assert table["Phương án"].tolist() == ["Dự báo điểm + phân vị", "Dự báo điểm + dự phòng lịch sử", "Thống kê lịch sử"]
    assert table["Đáp ứng (đv)"].tolist() == [53741, 53530, 53827]
    assert table["Thiếu (đv)"].tolist() == [2783, 2994, 2697]


def test_inputs_only_recompute_on_submit(monkeypatch):
    import app.service

    calls = []

    def track(sources, **params):
        calls.append(params)
        return evaluate_request(sources, **params)

    monkeypatch.setattr(app.service, "evaluate_request", track)
    a = make_app()
    assert not calls
    submit(a)
    a.number_input(key="stock").set_value(60).run()
    assert a.metric[0].value == "26 đơn vị"
    assert a.warning and "lần chạy trước" in a.warning[0].value
    open_tab(a, 1)
    assert len(calls) == 1
    submit(a)
    assert not a.warning
    assert a.metric[0].value == "0 đơn vị"
    a.selectbox(key="origin").set_value(1717).run()
    a.selectbox(key="store").set_value("TX_2").run()
    assert not a.exception and not a.error
    assert len(calls) == 2
    assert a.session_state["submitted_plan"][0]["request"]["series_id"] == DEFAULT_ID
    submit(a)
    assert len(calls) == 3 and calls[-1]["origin_day"] == 1717
    assert a.metric[1].value == "64"
    assert a.selectbox(key="series_TX_2").value.endswith("TX_2_evaluation")


def test_invalid_editor_input_clears_old_result():
    a = make_app()
    submit(a)
    a.session_state[f"pending_{DEFAULT_ID}_1689"] = {
        "edited_rows": {0: {"quantity": 1.5}}, "added_rows": [], "deleted_rows": []}
    submit(a)
    assert a.error and "số nguyên" in a.error[0].value
    assert not a.metric


def test_no_demand_and_unmet_target_ui_are_explicit():
    a = make_app()
    a.selectbox(key="store").set_value("TX_2").run()
    a.selectbox(key="series_TX_2").set_value("FOODS_2_177_TX_2_evaluation").run()
    submit(a)
    open_tab(a, 1)
    assert any("không xác định" in element.value for element in a.info)
    a.selectbox(key="store").set_value("CA_3").run()
    a.selectbox(key="series_CA_3").set_value("FOODS_1_106_CA_3_evaluation").run()
    a.number_input(key="stock").set_value(0)
    a.slider(key="simulation_days").set_value(1).run()
    submit(a)
    assert any("chưa đạt mục tiêu" in element.value for element in a.warning)


def test_missing_source_shows_error_instead_of_training(monkeypatch):
    import app.service

    def missing():
        raise FileNotFoundError("missing prepared artifact")

    monkeypatch.setattr(app.service, "source_fingerprint", missing)
    a = make_app()
    assert not a.exception
    assert "Không nạp được" in a.error[0].value
    assert not a.button


def test_download_keeps_preset_even_if_alternative_costs_less(sources):
    result = request(sources)
    payload = json.loads(json.dumps(plan_payload(result, sources), allow_nan=False))
    assert payload["request"]["series_id"] == DEFAULT_ID
    assert payload["scope"] == "validation_demo"
    assert payload["test_evaluated"] is False
    assert payload["summaries"][1]["decision_and_future_total_cost"] < (
        payload["summaries"][0]["decision_and_future_total_cost"])
    assert payload["selection_basis"] == "preset_before_replay"
    assert payload["primary_policy"] == "Dự báo điểm + phân vị"
    assert payload["comparison_policies"] == ["Dự báo điểm + dự phòng lịch sử", "Thống kê lịch sử"]
    assert [r["order_quantity"] for r in payload["initial_decisions"]] == [26, 0, 32]
    assert all(f'"{code}"' not in json.dumps(payload) for code in ["P3a", "P1", "H", "E5"])
    assert not any("gru" in path for path, _, _ in source_fingerprint())
