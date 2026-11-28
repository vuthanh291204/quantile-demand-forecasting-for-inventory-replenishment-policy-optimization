"""Real prepared-source integration and UI regressions for the week 8 demo."""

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
    load_comparison,
    load_sources,
    pending_from_editor,
    plan_payload,
    review_replay,
    source_fingerprint,
    summary_table,
)
from src.data.split import REPO_ROOT

DAY_ONE = "2011-01-29"
DEFAULT_ID = "FOODS_2_148_WI_1_evaluation"


@pytest.fixture(scope="module")
def sources():
    return load_sources()


def request(sources, **changes):
    values = {"series_id": DEFAULT_ID, "origin_day": 1633, "on_hand": 5, "pending_orders": {1635: 4},
              "order_cover_days": 7, "quantile": .95, "simulation_days": 28}
    return evaluate_request(sources, **(values | changes))


def make_app():
    return AppTest.from_file(REPO_ROOT / "app" / "streamlit_app.py", default_timeout=30).run()


def submit(a):
    a.button[0].click().run()
    assert not a.exception
    return a


def test_prepared_request_reproduces_confirmed_planning(sources):
    result = request(sources)
    assert [d["order_quantity"] for d in result["initial"]] == [0, 0, 15]
    assert result["initial"][2]["arrival_day"] == 1636
    assert [s["total_demand"] for s in result["replay"].summaries] == [21] * 3
    assert [s["decision_and_future_total_cost"] for s in result["replay"].summaries] == pytest.approx(
        [.31866301369863015, .2848876712328767, .599145205479452])
    assert len(result["replay"].daily) == 84


def test_future_labels_never_change_initial_order(sources):
    altered = sources.history.copy()
    altered.loc[altered.d.str.slice(2).astype(int).gt(1633), "sales"] = 0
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
                                    {"order_cover_days": 2}, {"quantile": .8},
                                    {"on_hand": -1}, {"on_hand": 1.5},
                                    {"origin_day": 1745, "simulation_days": 29}])
def test_backend_rejects_out_of_scope_requests(sources, changes):
    with pytest.raises(ValueError):
        request(sources, **changes)


def test_editor_aggregates_and_preserves_orders_beyond_replay(sources):
    origin_date = sources.calendar_date(1633)
    frame = pd.DataFrame({"arrival_date": [sources.calendar_date(1635), sources.calendar_date(1635),
                                          sources.calendar_date(1700), None],
                          "quantity": [2., 3., 7., np.nan]})
    pending = pending_from_editor(frame, origin_day=1633, day_one=DAY_ONE)
    assert pending == {1635: 5, 1700: 7}
    assert origin_date < frame.arrival_date[0]
    result = request(sources, pending_orders=pending)
    assert all(p[1700] == 7 for p in result["replay"].pending_orders.values())


@pytest.mark.parametrize("arrival,quantity", [(date(2015, 7, 20), -1), (date(2015, 7, 20), 1.5),
                                             (None, 2), (date(2015, 7, 20), None),
                                             ("2015-07-20", 2), (date(2011, 1, 29), 2),
                                             (date(2015, 7, 20), True)])
def test_editor_rejects_invalid_or_partial_rows(arrival, quantity):
    frame = pd.DataFrame({"arrival_date": [arrival], "quantity": [quantity]})
    with pytest.raises(ValueError):
        pending_from_editor(frame, origin_day=1633, day_one=DAY_ONE)


def test_forecast_crossing_is_visible_and_values_are_preserved():
    daily = pd.DataFrame({"day": [1, 2], "date": pd.date_range("2015-01-01", periods=2),
                          "q05": [5., 1.], "q50": [3., 2.], "q90": [2., 4.], "q95": [1., 5.]})
    before = daily.copy(deep=True)
    chart, crossing = forecast_chart(daily)
    assert crossing == 1
    assert np.isnan(chart.data[0].y[0])
    assert list(chart.data[2].y) == [5., 1.]
    pd.testing.assert_frame_equal(before, daily)


def test_saved_comparison_retains_confirmed_cohort():
    _, costs, _ = load_comparison()
    exact = costs.loc[costs.population.eq("exact")]
    assert exact.n_series.tolist() == [264] * 3
    assert exact.macro_unit_fill_rate.tolist() == pytest.approx([.9778336315442793] * 3)


def test_fingerprint_covers_prepared_sources():
    fingerprint = source_fingerprint()
    assert any(path.endswith("cumulative.parquet") for path, _, _ in fingerprint)
    assert any(path.endswith("subset_long.parquet") for path, _, _ in fingerprint)


def test_default_ui_and_policy_switch_keep_submitted_input():
    a = make_app()
    assert not a.exception
    assert not a.metric
    submit(a)
    assert [m.value for m in a.metric] == ["0", "0", "15"]
    a.radio(key="result_policy").set_value("quantile").run()
    assert not a.exception
    assert a.session_state["demo_result"]["request"]["on_hand"] == 5
    a.radio(key="display_model").set_value("gru_quantile").run()
    assert [m.value for m in a.metric] == ["0", "0", "15"]
    assert a.session_state["demo_result"]["initial"][2]["forecast_model"] == "lightgbm_quantile"


def test_origin_and_store_changes_clear_previous_results():
    a = submit(make_app())
    a.selectbox(key="origin").set_value(1661).run()
    assert not a.exception and not a.metric
    submit(a)
    a.selectbox(key="store").set_value("CA_3").run()
    assert not a.exception and not a.metric


def test_invalid_editor_input_clears_old_result():
    a = submit(make_app())
    a.session_state["pending_FOODS_2_148_WI_1_evaluation_1633"] = {
        "edited_rows": {0: {"quantity": 1.5}}, "added_rows": [], "deleted_rows": []}
    submit(a)
    assert a.error and "số nguyên" in a.error[0].value
    assert not a.metric


def test_no_demand_and_unmet_target_ui_are_explicit():
    a = make_app()
    a.selectbox(key="series_WI_1").set_value("FOODS_1_105_WI_1_evaluation").run()
    submit(a)
    assert any("không xác định" in element.value for element in a.info)
    a.selectbox(key="store").set_value("CA_3").run()
    a.selectbox(key="series_CA_3").set_value("FOODS_3_090_CA_3_evaluation").run()
    a.number_input(key="stock").set_value(0)
    a.slider(key="simulation_days").set_value(1)
    submit(a)
    assert any("chưa đạt mục tiêu" in element.value for element in a.warning)


def test_missing_source_shows_error_instead_of_training(monkeypatch):
    import app.service

    def missing():
        raise FileNotFoundError("missing prepared artifact")

    monkeypatch.setattr(app.service, "source_fingerprint", missing)
    a = make_app()
    assert not a.exception
    assert "không tự huấn luyện" in a.error[0].value
    assert not a.button


@pytest.mark.parametrize("demand,fulfilled,status,comparison", [
    (10, [10, 10, 10], "target_met", "same_fulfilled_units"),
    (100, [95, 98, 99], "target_met", "different_fulfilled_units"),
    (100, [20, 30, 40], "below_target", "different_fulfilled_units"),
    (0, [0, 0, 0], "no_demand", "no_demand"),
])
def test_review_never_promotes_replay_cost_or_target_to_selection(sources, demand, fulfilled, status, comparison):
    result = request(sources)
    summaries = [{**row, "total_demand": demand, "total_fulfilled": units, "status": status,
                  "decision_and_future_total_cost": cost}
                 for row, units, cost in zip(result["replay"].summaries, fulfilled, [10., 5., 1.], strict=True)]
    replay = replace(result["replay"], summaries=summaries)
    review = review_replay(replay)
    assert review["selection_status"] == "manual_review_required"
    assert review["selected_policy"] is None
    assert review["reason"] == "automatic_selection_not_validated"
    assert review["service_comparison"] == comparison
    assert set(review["policy_status"].values()) == {status}
    # An arbitrarily cheap alternative must not become an automatic fallback.
    for row in summaries:
        row["decision_and_future_total_cost"] = 0.
    assert review_replay(replay) == review


@pytest.mark.parametrize("series_id", [DEFAULT_ID, "FOODS_1_105_WI_1_evaluation"])
def test_download_keeps_manual_review_scope_and_submitted_input(sources, series_id):
    result = request(sources, series_id=series_id)
    payload = json.loads(json.dumps(plan_payload(result, sources), allow_nan=False))
    assert payload["request"]["series_id"] == series_id
    assert payload["request"]["on_hand"] == 5
    assert payload["scope"] == "validation_demo"
    assert payload["test_evaluated"] is False
    assert payload["decision_support"]["selected_policy"] is None
    assert payload["decision_support"]["selection_status"] == "manual_review_required"
    assert payload["initial_decisions"] == result["initial"]


def test_successful_replay_ui_still_requires_manual_review():
    a = submit(make_app())
    assert any("Cần xem xét thủ công" in e.value for e in a.info)
    assert any("đúng cùng lượng đáp ứng" in e.value for e in a.info)
    table = next(e.value for e in a.dataframe if "Trạng thái" in e.value.columns)
    assert set(table["Trạng thái"]) == {"Đạt trong mô phỏng"}
    assert a.session_state["demo_result"]["review"]["selected_policy"] is None


def test_different_service_ui_does_not_present_cost_as_savings():
    a = make_app()
    a.number_input(key="stock").set_value(0)
    submit(a)
    assert any("Mức đáp ứng thực tế khác nhau" in e.value for e in a.warning)
    assert a.session_state["demo_result"]["review"]["selected_policy"] is None
