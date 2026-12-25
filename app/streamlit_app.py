"""Run with python -m streamlit run app/streamlit_app.py."""
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
import streamlit as st

from app.charts import forecast_chart, replay_chart
from app.planner import LABELS, PRIMARY
from app.service import (
    evaluate_request,
    load_sources,
    pending_from_editor,
    plan_payload,
    source_fingerprint,
    summary_table,
)

st.set_page_config(page_title="Bổ sung hàng · M5", page_icon=":material/inventory_2:", layout="wide")


@st.cache_resource(show_spinner="Đang kiểm tra dữ liệu và dự báo…", max_entries=1)
def cached_sources(fingerprint):
    return load_sources()


def number(value, precision=2):
    return f"{value:.{precision}f}".replace(".", ",")


def day_label(sources, day):
    return f"{sources.calendar_date(day):%d/%m/%Y} · d_{day}"


def controls(sources):
    metadata = sources.metadata
    defaults = sources.defaults
    st.subheader("Phạm vi lập kế hoạch")
    stores = sorted(metadata.store_id.unique())
    store = st.selectbox("Cửa hàng", stores, key="store")
    choices = metadata.loc[metadata.store_id.eq(store)].sort_values("item_id")
    ids = choices.id.tolist()
    labels = choices.set_index("id").item_id.to_dict()
    default = defaults["series_id"]
    series = st.selectbox("Sản phẩm", ids, index=ids.index(default) if default in ids else 0,
                          format_func=labels.get, key=f"series_{store}")
    origin = st.selectbox("Quyết định cuối ngày", sources.origins,
                          format_func=lambda d: day_label(sources, d), key="origin")
    st.divider()
    st.subheader("Trạng thái kho")
    stock = st.number_input("Tồn cuối ngày (đơn vị)", min_value=0, step=1, value=defaults["on_hand"],
                            key="stock", help="Số lượng còn lại sau khi bán trong ngày chốt.")
    st.markdown("**Hàng đang về**")
    pending = st.data_editor(
        pd.DataFrame({"arrival_date": [sources.calendar_date(origin + 2)],
                      "quantity": [float(defaults["pending_units"])]}),
        num_rows="dynamic", hide_index=True, key=f"pending_{series}_{origin}",
        alt="Ngày nhận và số lượng của từng đơn đang về",
        column_config={"arrival_date": st.column_config.DateColumn("Ngày nhận", format="DD/MM/YYYY"),
                       "quantity": st.column_config.NumberColumn("Số lượng", min_value=0, step=1)})
    st.caption("Thêm hoặc xóa dòng để sửa đơn. Nhập 0 nếu chưa có hàng đang về.")
    days = st.slider("Số ngày mô phỏng", 1, 28, 28, key="simulation_days")
    st.caption("Tồn kho và đơn đang về là giả định cho lần mô phỏng này.")
    return series, store, labels[series], origin, stock, pending, days


def recommendation(result):
    d = result["initial"][0]
    pos, s, target = d["inventory_position_before"], d["reorder_point"], d["order_up_to"]
    with st.container(border=True):
        st.badge(f"Phương án chính · {LABELS[PRIMARY]}", icon=":material/inventory_2:", color="blue")
        left, mid, right, end = st.columns(4)
        left.metric("Đề xuất đặt ngay", f'{d["order_quantity"]} đơn vị')
        mid.metric("Vị thế kho", pos, help="Tồn cuối ngày cộng tất cả đơn đang về")
        right.metric("Ngưỡng đặt s", s)
        end.metric("Mức bổ sung S", target)
        if d["order_quantity"]:
            arrival = date.fromisoformat(d["arrival_date"])
            st.markdown(f'Vị thế **{pos}** ({d["on_hand"]} tồn + {d["on_order_before"]} đang về) '
                        f'≤ ngưỡng **{s}**. Đặt **{target} − {pos} = {target-pos}** đơn vị '
                        f'để bổ sung đến S. Dự kiến nhận **{arrival:%d/%m/%Y}**.')
        elif d["is_closed"]:
            st.info("Cửa hàng đóng cửa nên hôm nay không đặt thêm.")
        else:
            st.markdown(f'Vị thế **{pos}** ({d["on_hand"]} tồn + {d["on_order_before"]} đang về) '
                        f'cao hơn ngưỡng **{s}**. Chưa cần đặt thêm.')
        p1, history = result["initial"][1:]
        st.caption(f'{LABELS["P1"]} · '
                   f'**{p1["order_quantity"]} đơn vị**   |  {LABELS["H"]} · '
                   f'**{history["order_quantity"]} đơn vị**')
        with st.expander("Cách tính ngưỡng và lượng đặt của ba phương án"):
            st.markdown("**Dự báo điểm + phân vị** dùng tổng dự báo điểm 3 ngày chờ hàng và dự phòng k × B. "
                        "Độ bất định B là căn tổng bình phương của ba chênh lệch Q95 − Q50 theo ngày. "
                        "**Dự báo điểm + dự phòng lịch sử** dùng độ lệch chuẩn của tổng 3 ngày làm B. "
                        "**Thống kê lịch sử** tính cả nhu cầu và dự phòng từ 56 ngày gần nhất.")
            st.dataframe(pd.DataFrame([{
                "Phương án": LABELS[r["policy"]], "k": r["k"], "Nhu cầu 3 ngày": r["lead_demand"],
                "B": r["risk"], "Dự phòng k × B": r["safety_stock"], "Bù 7 ngày": r["cover_demand"],
                "s": r["reorder_point"], "S": r["order_up_to"], "Đặt ngay": r["order_quantity"],
            } for r in result["initial"]]).round(3), hide_index=True, alt="Các thành phần của s và S")
            st.caption("Làm tròn lên nhu cầu 3 ngày cộng dự phòng để có s. Cộng thêm lượng bù "
                       "7 ngày đã làm tròn lên, tối thiểu 1, để có S. Tính toán dùng số gốc.")


def show_forecast(sources, series, origin):
    daily = sources.daily(series, origin)[["date", "day", "horizon", "block_rate", "q05", "q50", "q90", "q95"]]
    st.caption("LightGBM · Đường cam là dự báo điểm. Dải xanh là khoảng dự báo Q05–Q95. "
               "Hai vạch đứt đánh dấu hết 3 ngày chờ hàng và hết 7 ngày bù tiếp theo.")
    chart, crossing = forecast_chart(daily)
    st.plotly_chart(chart, key="forecast_plot", alt="Dự báo doanh số 28 ngày và các phân vị")
    if crossing:
        st.warning(f"Có {crossing} ngày đảo thứ tự phân vị trong dự báo.")
    st.caption("Q50 là trung vị. Q95 mô tả nhu cầu của từng ngày. Mức đáp ứng 95% được đo riêng theo số đơn vị bán được.")
    with st.expander("Bảng dự báo từng ngày"):
        st.dataframe(daily.drop(columns=["day", "horizon"]).rename(columns={
            "date": "Ngày", "block_rate": "Dự báo điểm", "q05": "Q05", "q50": "Q50",
            "q90": "Q90", "q95": "Q95"}).round(3), hide_index=True, alt="Dự báo theo ngày")


def show_replay(result, sources):
    replay = result["replay"]
    st.caption("Cùng tồn đầu, hàng đang về và nhu cầu quan sát. Mỗi cách cập nhật ngưỡng và đặt hàng mỗi ngày.")
    st.dataframe(summary_table(result), hide_index=True, alt="Mức đáp ứng và chi phí của ba phương án",
                 column_config={"Đáp ứng (%)": st.column_config.NumberColumn(format="%.2f"),
                                "Chi phí (USD)": st.column_config.NumberColumn(format="%.4f")})
    if not replay.summaries[0]["total_demand"]:
        st.info("Không có nhu cầu trong kỳ. Tỷ lệ đáp ứng không xác định.")
    elif replay.summaries[0]["status"] == "below_target":
        st.warning("Phương án dự báo điểm kết hợp phân vị chưa đạt mục tiêu 95% trong kịch bản này.")
    if len({r["total_fulfilled"] for r in replay.summaries}) > 1:
        st.caption("Số lượng đáp ứng khác nhau. Hãy đối chiếu cả lượng thiếu khi so chi phí.")
    policy = st.segmented_control("Xem diễn biến", list(LABELS), format_func=LABELS.get,
                                  default=PRIMARY, required=True, key="result_policy")
    daily = replay.daily.loc[replay.daily.policy.eq(policy)]
    st.plotly_chart(replay_chart(daily), key="replay_plot", alt="Diễn biến tồn kho, đơn hàng và lượng thiếu")
    st.caption("Nhật ký bắt đầu từ ngày sau quyết định. Giá trị hàng cố định theo giá tại d_1605. "
               "Chi phí lưu kho 20%/năm, phí đặt đơn 0 USD. Chưa tính giá mua hay thiệt hại do thiếu hàng.")
    with st.expander("Nhật ký từng ngày"):
        mapping = {"date": "Ngày", "opening_stock": "Tồn đầu", "received": "Nhận", "demand": "Nhu cầu",
                   "fulfilled": "Đáp ứng", "lost_sales": "Thiếu", "order_placed": "Đặt thêm",
                   "closing_stock": "Tồn cuối", "on_order": "Đang về"}
        st.dataframe(daily[list(mapping)].rename(columns=mapping), hide_index=True, alt="Nhật ký kho")
    ledger = replay.daily.assign(policy=replay.daily.policy.map(LABELS))
    with st.container(horizontal=True):
        st.download_button("Nhật ký ba phương án · CSV", ledger.to_csv(index=False).encode("utf-8-sig"),
                           "inventory_daily.csv", "text/csv", on_click="ignore", icon=":material/download:")
        st.download_button("Đầu vào và kết quả · JSON",
                           json.dumps(plan_payload(result, sources), ensure_ascii=False, allow_nan=False, indent=2),
                           "plan.json", "application/json", on_click="ignore", icon=":material/download:")


def show_validation(sources):
    table = sources.comparison.set_index("method")
    main, baseline = table.loc[PRIMARY], table.loc["H"]
    st.subheader("Kết quả trên 297 chuỗi trong 84 ngày cuối validation")
    st.caption("Từ d_1690 đến d_1773 · Kết quả toàn tập độc lập với kịch bản của từng sản phẩm.")
    comparison = pd.DataFrame([{
        "Phương án": LABELS[key], "k": row.k, "Nhu cầu (đv)": int(row.demand),
        "Đáp ứng (đv)": int(row.fulfilled), "Thiếu (đv)": int(row.lost_units),
        "Đáp ứng (%)": round(row.pooled_fill * 100, 2), "Chi phí (USD)": round(row.cost_usd, 2),
        "Đạt 95%": "Đạt" if row.meets_95 else "Chưa đạt",
    } for key, row in table.iterrows()])
    st.dataframe(comparison, hide_index=True, alt="Đối chiếu giai đoạn sau khi khóa k",
                 column_config={"Đáp ứng (%)": st.column_config.NumberColumn(format="%.2f")})
    st.markdown(f"**{LABELS[PRIMARY]}** giảm **{number(baseline.cost_usd-main.cost_usd)} USD** "
                f"({number(-main.cost_change_pct_vs_H)}%) so với thống kê lịch sử. "
                "Cả hai đạt mục tiêu đáp ứng 95% trên toàn tập.")
    st.markdown(f"Lượng thiếu là số đơn vị khách cần nhưng kho không đủ hàng để bán. "
                f"Phương án chính thiếu thêm **{int(main.lost_units):,} − {int(baseline.lost_units):,} "
                f"= {int(main.lost_units-baseline.lost_units)} đơn vị** trong cả kỳ.".replace(",", "."))
    st.caption("Chi phí trong bảng chưa tính thiệt hại do mất bán. "
               "Phương án dự báo điểm với dự phòng lịch sử có mức đáp ứng dưới 95%.")
    st.markdown("**Vì sao dùng k = 0,11?** Trong 84 ngày đầu (d_1606–d_1689), mỗi phương án thử "
                "201 giá trị k từ 0 đến 2, bước 0,01. Chọn chi phí thấp nhất trong các cấu hình đáp ứng "
                "ít nhất 95,5% tổng nhu cầu. Sau đó giữ nguyên k trong 84 ngày tiếp theo.")
    st.caption("Biên 0,5 điểm phần trăm được cộng vào mục tiêu 95% lúc hiệu chỉnh. "
               "Mục tiêu đánh giá vẫn là 95%. Đây là mô phỏng trên validation, chưa bảo đảm hiệu quả ngoài mẫu.")
    st.download_button("Tải đối chiếu · CSV", comparison.to_csv(index=False).encode("utf-8-sig"),
                       "validation.csv", "text/csv", on_click="ignore", icon=":material/download:")


st.title("Kế hoạch bổ sung hàng")
try:
    source = cached_sources(source_fingerprint())
except (OSError, ValueError, KeyError, TypeError) as error:
    st.error("Không nạp được dữ liệu hoặc dự báo đã chuẩn bị. Kiểm tra các tệp trong configs/demo.toml.")
    st.code(str(error))
    st.stop()

with st.sidebar:
    sku, location, item, cutoff, inventory, orders, length = controls(source)
    submitted = st.button("Dự báo và đề xuất", key="submit_plan", type="primary", width="stretch")

if submitted:
    st.session_state.pop("submitted_plan", None)
    try:
        pipeline = pending_from_editor(orders, origin_day=cutoff, day_one=source.day_one.isoformat())
        result = evaluate_request(source, series_id=sku, origin_day=cutoff, on_hand=inventory,
                                  pending_orders=pipeline, simulation_days=length)
        st.session_state.submitted_plan = (result, location, item, orders.copy())
    except (ValueError, KeyError, TypeError) as error:
        st.error(str(error))
        st.stop()

if "submitted_plan" not in st.session_state:
    st.info("Chọn cửa hàng, sản phẩm và ngày quyết định ở thanh bên. "
            "Nhập tồn kho và hàng đang về, sau đó nhấn **Dự báo và đề xuất**.")
    st.subheader("Cách tính lượng đặt")
    st.markdown("Ứng dụng dùng dự báo điểm và phân vị LightGBM để tính lượng cần đặt cho "
                "**3 ngày chờ hàng** và **7 ngày bổ sung tiếp theo**. "
                "Bạn có thể xem dự báo 28 ngày, so sánh ba phương án và tải nhật ký mô phỏng.")
    st.stop()

plan, selected_store, selected_item, selected_orders = st.session_state.submitted_plan
request = plan["request"]
if ((sku, cutoff, inventory, length) != (request["series_id"], request["origin_day"],
                                       request["on_hand"], request["simulation_days"])
        or not orders.equals(selected_orders)):
    st.warning("Bạn đã sửa đầu vào. Kết quả và tệp tải xuống vẫn thuộc lần chạy trước. "
               "Nhấn **Dự báo và đề xuất** để cập nhật.")
st.caption(f'{selected_store} / {selected_item} · {day_label(source, request["origin_day"])} · '
           f'Chờ hàng 3 ngày · Bù 7 ngày · Mô phỏng {request["simulation_days"]} ngày')
recommendation(plan)
forecast_tab, replay_tab, validation_tab = st.tabs(
    ["Dự báo 28 ngày", "Mô phỏng kho", "Đánh giá toàn tập"], on_change="rerun", key="view")
if forecast_tab.open:
    show_forecast(source, request["series_id"], request["origin_day"])
if replay_tab.open:
    show_replay(plan, source)
if validation_tab.open:
    show_validation(source)
