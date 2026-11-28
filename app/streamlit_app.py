"""Run from the repository root: python -m streamlit run app/streamlit_app.py."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from time import perf_counter

# Streamlit executes this file as a script; make repository imports independent
# of whether the entry point was `streamlit` or `python -m streamlit`.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
import streamlit as st

from app.charts import forecast_chart, replay_chart
from app.service import (
    LABELS,
    evaluate_request,
    load_comparison,
    load_sources,
    pending_from_editor,
    plan_payload,
    source_fingerprint,
    summary_table,
)

st.set_page_config(page_title="Bổ sung hàng · M5", page_icon="📦", layout="wide")


@st.cache_resource(show_spinner="Đang kiểm tra và nạp gói dự báo…", max_entries=1)
def cached_sources(fingerprint):
    return load_sources()


def show_result(result, sources):
    request, replay = result["request"], result["replay"]
    day = request["origin_day"]
    st.subheader("3 · Ba phương án tại cuối ngày quyết định")
    st.caption(f"Kết quả lần chạy đã gửi: {request['series_id']} · d_{day} · "
               f"tồn {request['on_hand']} · đang về {sum(request['pending_orders'].values())} đv · "
               f"cover {request['order_cover_days']} ngày · q={request['quantile']:.2f}. "
               "Sau khi sửa đầu vào, bấm chạy để cập nhật.")
    st.info("Cần xem xét thủ công: ứng dụng tính ba phương án minh họa, chưa tự chọn chính sách. "
            "Quy tắc tự chọn hoặc dự phòng chưa được kiểm chứng đạt tiêu chí; "
            "kết quả mô phỏng phía dưới không được dùng để chọn ngược lại phương án cho ngày quyết định.")
    for column, decision in zip(st.columns(3), result["initial"], strict=True):
        with column, st.container(border=True):
            st.markdown(f"**{LABELS[decision['policy']]}**")
            st.metric("Lượng đặt theo quy tắc (đv)", decision["order_quantity"])
            st.caption(f"Dự kiến về {decision['arrival_date']} · d_{decision['arrival_day']}"
                       if decision["arrival_day"] else "Không có đơn đặt mới tại ngày này")
            st.write(decision["reason"])
    st.caption("Vị thế kho = tồn sẵn có + hàng đang về. Ngưỡng cố định đặt một lô Q; "
               "hai cách (s,S) đặt bù tới S khi vị thế ≤ s. "
               f"Các phương án chưa bảo đảm đáp ứng {sources.target:.0%} trong kỳ sau.")
    decision = result["initial"][2]
    with st.expander("Giải thích ngưỡng và giả định đang dùng"):
        st.write(f"Phân vị tổng nhu cầu {sources.policy.lead_time_days} ngày: "
                 f"{decision['short_sum_quantile']:.6f}; tổng "
                 f"{sources.policy.lead_time_days + request['order_cover_days']} ngày: "
                 f"{decision['long_sum_quantile']:.6f}. "
                 f"Làm tròn theo quy tắc đã chốt thành s={decision['reorder_point']}, "
                 f"S={decision['order_up_to']}.")
        st.write(f"Cờ sắp lại phân vị tổng: {decision['quantile_rearranged']}; "
                 f"sửa thứ tự giữa hai chân trời: {decision['horizon_crossing']}; "
                 f"áp dụng khoảng cách S−s tối thiểu: {decision['minimum_gap_applied']}.")
        st.write(f"Giá trị hàng đại diện: {result['unit_value']:.6f} USD/đv, lấy giá bán M5 "
                 f"tại d_{sources.bundle.manifest['split']['train_end']}; đây là giả định, không phải giá vốn.")
        st.json({"request": request, "decisions": result["initial"]}, expanded=False)
    st.subheader("4 · Kiểm tra bằng mô phỏng sau quyết định")
    st.write(f"Từ {sources.calendar_date(day + 1)} đến "
             f"{sources.calendar_date(day + request['simulation_days'])} · "
             f"{request['simulation_days']} ngày validation · mục tiêu đáp ứng {sources.target:.0%}.")
    st.dataframe(summary_table(result), hide_index=True, width="stretch",
                 alt="Chi phí, lượng đáp ứng và lượng thiếu của ba cách trong lần mô phỏng đã gửi",
                 column_config={"Chi phí (USD)": st.column_config.NumberColumn(format="%.6f"),
                                "Đáp ứng (%)": st.column_config.NumberColumn(format="%.6f")})
    if any(row["status"] == "below_target" for row in replay.summaries):
        st.warning("Có cấu hình chưa đạt mục tiêu trong lần mô phỏng này. Không coi cấu hình đó "
                   "là khuyến nghị đã đạt ràng buộc; demo chưa tự tìm phương án thay thế.")
    if any(row["status"] == "no_demand" for row in replay.summaries):
        st.info("Không có nhu cầu: mức đáp ứng không xác định (ô trống), không ghi thành 100% hoặc đạt mục tiêu.")
    comparison = result["review"]["service_comparison"]
    if comparison == "different_fulfilled_units":
        st.warning("Mức đáp ứng thực tế khác nhau giữa ba cách. Chi phí thấp hơn trong bảng "
                   "chưa có nghĩa tiết kiệm ở cùng mức đáp ứng, kể cả khi cả ba đều vượt mục tiêu.")
    elif comparison == "same_fulfilled_units":
        st.info("Ba cách có đúng cùng lượng đáp ứng trên cùng nhu cầu trong lần mô phỏng này. "
                "Có thể đối chiếu chi phí trong riêng kịch bản này; chưa suy rộng sang sản phẩm "
                "hoặc kỳ khác và chưa tạo ra khuyến nghị tự động.")
    st.caption("Ba cách dùng cùng nhu cầu, tồn đầu, hàng đang về, thời gian chờ và chi phí. "
               "Cùng vượt mục tiêu chưa có nghĩa mức đáp ứng thực tế bằng nhau. "
               "Chi phí gồm lưu kho và phí đặt, kể cả đơn tại ngày quyết định; "
               "chưa tính mua hàng, lợi nhuận hay phạt thiếu hàng. Không tự xếp hạng chính sách.")
    policy = st.radio("Xem diễn biến của", list(LABELS), format_func=LABELS.get,
                      horizontal=True, key="result_policy")
    daily = replay.daily.loc[replay.daily.policy.eq(policy)].copy()
    st.plotly_chart(replay_chart(daily), width="stretch", key="replay_plot")
    st.caption("Đơn tại ngày quyết định nằm trong thẻ đề xuất phía trên và pipeline ban đầu; "
               "biểu đồ bắt đầu từ ngày kế tiếp. Các đơn về sau cuối kỳ vẫn ở hàng đang về.")
    with st.expander("Nhật ký theo ngày và tải kết quả"):
        st.dataframe(daily[["date", "day", "opening_stock", "demand", "fulfilled", "lost_sales", "received",
                            "order_placed", "closing_stock", "on_order"]], hide_index=True, width="stretch")
        st.download_button("Tải nhật ký ba cách (CSV)", replay.daily.to_csv(index=False).encode("utf-8-sig"),
                           "inventory_daily.csv", "text/csv", on_click="ignore")
        st.download_button("Tải đầu vào và kết quả (JSON)",
                           json.dumps(plan_payload(result, sources), ensure_ascii=False, indent=2, allow_nan=False),
                           "inventory_plan.json", "application/json", on_click="ignore")
    st.caption(f"Thời gian tính đề xuất và mô phỏng lần này: {result['elapsed_seconds']:.3f} giây "
               "(không gồm nạp nguồn và vẽ giao diện).")


def main():
    st.title("Lập kế hoạch bổ sung hàng")
    st.write("Từ dự báo nhu cầu đến lượng đặt và diễn biến tồn kho.")
    st.caption("DEMO M5 · VALIDATION · Cấu hình minh họa, chưa tối ưu cho kho thực tế")
    with st.expander("Cách dùng và cách hiểu kết quả"):
        st.markdown("1. Chọn cửa hàng, sản phẩm và ngày quyết định ở thanh bên.\n"
                    "2. Xem dự báo; nhập tồn cuối ngày và các đơn đang về, rồi bấm chạy.\n"
                    "3. Đọc lượng đặt và lý do của từng phương án.\n"
                    "4. Xem mô phỏng, lượng thiếu và chi phí trên cùng đầu vào.")
        st.markdown("**Dữ liệu bán hàng là M5; tồn kho, đơn đang về và tham số vận hành là giả định.** "
                    "Đạt mục tiêu trong mô phỏng chỉ mô tả giai đoạn đã chạy, không bảo đảm kỳ sau. "
                    "Nếu chưa đủ bằng chứng để tự chọn, cần người dùng xem xét; ứng dụng không tự "
                    "thay bằng cách rẻ nhất sau khi đã thấy nhu cầu.")
    try:
        fingerprint = source_fingerprint()
        sources = cached_sources(fingerprint)
    except (OSError, ValueError, KeyError, TypeError) as error:
        st.error("Không nạp được dữ liệu hoặc gói dự báo đã chuẩn bị. Kiểm tra file nguồn "
                 "theo docs/week8_streamlit.md; demo không tự huấn luyện lại.")
        st.code(str(error))
        st.stop()
    with st.sidebar:
        st.subheader("Phạm vi lập kế hoạch")
        metadata = sources.metadata
        stores = sorted(metadata.store_id.unique())
        default_store = metadata.set_index("id").loc[sources.defaults["series_id"], "store_id"]
        store = st.selectbox("Cửa hàng", stores, index=stores.index(default_store), key="store")
        rows = metadata.loc[metadata.store_id.eq(store)].sort_values("item_id")
        ids = rows.id.tolist()
        default = sources.defaults["series_id"]
        labels = rows.set_index("id").item_id.to_dict()
        series = st.selectbox("Sản phẩm", ids, index=ids.index(default) if default in ids else 0,
                              format_func=labels.get, key=f"series_{store}")
        origins = sources.bundle.manifest["supported_origins"]
        origin = st.selectbox("Quyết định tại cuối ngày", origins,
                              format_func=lambda d: f"{sources.calendar_date(d)} · d_{d}", key="origin")
        st.info(f"Thời gian chờ hàng: {sources.policy.lead_time_days} ngày (giả định). "
                "Chỉ các ngày có đủ dự báo đã lưu được mở.")
        st.caption("LightGBM là backend đặt hàng. GRU chỉ dùng đối chiếu dự báo ngày. "
                   "Không học mô hình hoặc chọn cấu hình bằng kết quả test.")
    context = (series, origin, fingerprint)
    if st.session_state.get("result_context") != context:
        st.session_state.pop("demo_result", None)
    plan_tab, saved_tab = st.tabs(["Lập kế hoạch", "Đối chiếu validation đã xác nhận"])
    with plan_tab:
        st.caption(f"Đang lập kế hoạch: {labels[series]} · {store} · "
                   f"cuối ngày {sources.calendar_date(origin)} (d_{origin}).")
        st.subheader("1 · Dự báo được phát hành tại ngày đã chọn")
        model = st.radio("Mô hình hiển thị", ["lightgbm_quantile", "gru_quantile"],
                         format_func=lambda m: "LightGBM" if m == "lightgbm_quantile" else "GRU (chỉ đối chiếu)",
                         horizontal=True, key="display_model")
        selection = sources.bundle.select(series, origin, model=model)
        chart, crossing = forecast_chart(selection["daily"])
        st.plotly_chart(chart, width="stretch", key="forecast_plot")
        st.caption("q50 là phân vị giữa; dải q05–q95 thể hiện khoảng giữa các phân vị dự báo, "
                   "không bảo đảm bao phủ thực tế 90%. Không cộng phân vị từng ngày để đặt hàng; "
                   "đề xuất luôn dùng mô hình tổng nhu cầu LightGBM riêng.")
        if crossing:
            st.warning(f"Có {crossing}/28 ngày bị đảo thứ tự phân vị. Giữ nguyên dự báo đã lưu; "
                       "bỏ tô dải tại điểm q05 > q95. Đây là giới hạn chất lượng dự báo.")
        st.subheader("2 · Trạng thái kho và kịch bản")
        st.caption("Tồn cuối ngày đã trừ nhu cầu của ngày quyết định. Số lượng bên dưới là đầu vào "
                   "giả định; M5 không có tồn kho hoặc đơn đang về thực tế.")
        with st.form(key=f"plan_{series}_{origin}"):
            left, middle, right = st.columns(3)
            stock = left.number_input("Tồn cuối ngày (đv)", min_value=0, value=5, step=1, key="stock")
            cover = middle.selectbox("Số ngày dự trữ thêm", [1, 3, 7], index=2, key="cover")
            quantile = right.selectbox("Phân vị tổng để đặt hàng", [0.5, 0.9, 0.95], index=2,
                                       format_func=lambda q: f"q={q:.2f}", key="quantile")
            st.markdown("**Hàng đang về** — thêm hoặc xóa dòng trong bảng; có thể để bảng trống.")
            pending = st.data_editor(
                pd.DataFrame({"arrival_date": [sources.calendar_date(origin + 2)], "quantity": [4.0]}),
                num_rows="dynamic", hide_index=True, width="stretch", key=f"pending_{series}_{origin}",
                column_config={"arrival_date": st.column_config.DateColumn("Ngày nhận", format="YYYY-MM-DD"),
                               "quantity": st.column_config.NumberColumn("Số lượng (đv)", min_value=0, step=1)})
            st.caption("Các đơn cùng ngày được cộng lại. Ngày nhận phải sau ngày quyết định; "
                       "lượng phải là số nguyên không âm. Ngày nhận có thể vượt cuối kỳ mô phỏng.")
            days = st.slider("Số ngày mô phỏng sau quyết định", 1, 28, 28, key="simulation_days")
            st.caption(f"Mục tiêu đáp ứng theo lượng: {sources.target:.0%} (đáp ứng / tổng nhu cầu). "
                       f"Thống kê lịch sử: {sources.policy.history_days} ngày, "
                       f"hệ số dự phòng {sources.policy.safety_multiplier:g}. "
                       f"Lưu kho {sources.cost.holding.annual_holding_rate:.0%}/năm, "
                       f"{sources.cost.holding.days_per_year} ngày/năm; "
                       f"phí đặt {sources.cost.fixed_order_cost:g} USD/đơn — đều là giả định.")
            submitted = st.form_submit_button("Đề xuất và mô phỏng", type="primary", width="stretch")
        if submitted:
            st.session_state.pop("demo_result", None)
            try:
                pipeline = pending_from_editor(pending, origin_day=origin,
                                               day_one=sources.bundle.manifest["day_one"])
                start = perf_counter()
                with st.spinner("Đang tính ba cách đặt hàng trên cùng điều kiện…"):
                    result = evaluate_request(sources, series_id=series, origin_day=origin, on_hand=stock,
                                              pending_orders=pipeline, order_cover_days=cover, quantile=quantile,
                                              simulation_days=days)
                result["elapsed_seconds"] = perf_counter() - start
                st.session_state.demo_result = result
                st.session_state.result_context = context
            except (ValueError, TypeError, KeyError) as error:
                st.error(f"Chưa chạy được kế hoạch: {error}")
        if "demo_result" in st.session_state:
            show_result(st.session_state.demo_result, sources)
        else:
            st.info("Nhập trạng thái kho rồi bấm “Đề xuất và mô phỏng” để xem kết quả.")
    with saved_tab:
        st.subheader("So sánh ở cùng mức đáp ứng thực tế")
        st.write("Kết quả 168 ngày validation đã xác nhận ở mục 5. Các cấu hình được ghép hậu kiểm "
                 "trong lưới; không dùng chúng để tự chọn cách đặt hàng cho đầu vào vừa nhập.")
        if st.checkbox("Nạp bảng đối chiếu đã lưu", key="load_comparison"):
            try:
                directory, costs, coverage = load_comparison()
                exact = costs.loc[costs.population.eq("exact")]
                st.caption(f"Ghép đúng mức đáp ứng: {int(exact.n_series.iloc[0])}/"
                           f"{int(exact.n_series_total.iloc[0])} chuỗi chung; 168 ngày, L=3. "
                           "Chi phí theo giả định cơ sở, chỉ gồm lưu kho.")
                st.dataframe(exact[["policy_label", "n_series", "mean_total_cost", "macro_unit_fill_rate",
                                    "pooled_unit_fill_rate"]], hide_index=True, width="stretch",
                             column_config={"policy_label": "Cách đặt hàng", "n_series": "Số chuỗi",
                                            "mean_total_cost": st.column_config.NumberColumn("USD/chuỗi", format="%.6f"),
                                            "macro_unit_fill_rate": st.column_config.NumberColumn("Đáp ứng TB (tỷ lệ)", format="%.6f"),
                                            "pooled_unit_fill_rate": st.column_config.NumberColumn("Đáp ứng gộp (tỷ lệ)", format="%.6f")})
                st.caption("Giá trị đáp ứng ở bảng này là tỷ lệ 0–1. Chưa chứng minh phân vị rẻ hơn "
                           "lịch sử ở cùng mức đáp ứng; chưa là kết quả test độc lập.")
                with st.expander("Độ bao phủ và nguồn đầy đủ"):
                    st.dataframe(coverage, hide_index=True, width="stretch")
                    st.code(str(directory.relative_to(Path(__file__).resolve().parents[1])))
                    st.download_button("Tải bảng so sánh đầy đủ", costs.to_csv(index=False).encode("utf-8-sig"),
                                       "validation_comparison.csv", "text/csv", on_click="ignore")
            except (OSError, ValueError, KeyError) as error:
                st.error(f"Không nạp được đối chiếu đã lưu: {error}")
    st.divider()
    st.caption("M5 bán lẻ · coi doanh số là nhu cầu · thiếu hàng mất bán · giả định quan sát đủ nhu cầu "
               "sau thiếu hàng · đóng cửa 25/12, vẫn nhận hàng. Đây là công cụ minh họa trong mô phỏng.")


main()
