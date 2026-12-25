"""Plot saved forecasts without modifying their archived quantiles."""

import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots


def _style(figure, *, height):
    figure.update_layout(template="plotly_white", height=height, margin={"l": 10, "r": 15, "t": 15, "b": 10},
                         font={"family": "Arial", "color": "#17243b"},
                         legend={"orientation": "h", "y": 1.04, "yanchor": "bottom", "x": 0},
                         hovermode="x unified")
    figure.update_xaxes(showgrid=False, tickformat="%d/%m", hoverformat="%d/%m/%Y")
    return figure


def forecast_chart(frame):
    frame = frame.sort_values("day")
    ordered = frame.q05.le(frame.q95)
    figure = go.Figure()
    # Leave gaps instead of drawing an inverted interval at crossing points.
    for name, fill in (("q05", None), ("q95", "tonexty")):
        figure.add_trace(go.Scatter(x=frame.date, y=frame[name].where(ordered), name=name,
                                   mode="lines", line={"width": 0}, fill=fill,
                                   fillcolor="rgba(37,99,235,0.13)", connectgaps=False,
                                   showlegend=False, hoverinfo="skip"))
    for name, color, width in (("q05", "#94a3b8", 1), ("q95", "#94a3b8", 1),
                               ("q50", "#2563eb", 3), ("q90", "#0d9488", 1.5)):
        figure.add_trace(go.Scatter(x=frame.date, y=frame[name], name=name,
                                   mode="lines", line={"color": color, "width": width}))
    crossing = (np.diff(frame[["q05", "q50", "q90", "q95"]].to_numpy(), axis=1) < 0).any(axis=1)
    if "block_rate" in frame:
        figure.add_trace(go.Scatter(x=frame.date, y=frame.block_rate, name="Dự báo điểm",
                                    mode="lines+markers", line={"color": "#b45309", "width": 2.5},
                                    marker={"size": 5}))
        figure.add_vline(x=frame.date.iloc[2], line_dash="dot", line_color="#64748b")
        figure.add_vline(x=frame.date.iloc[9], line_dash="dot", line_color="#64748b")
    figure.update_traces(hovertemplate="%{fullData.name} · %{y:.2f}<extra></extra>", selector={"showlegend": None})
    figure.update_yaxes(title_text="Nhu cầu dự báo (đv/ngày)", rangemode="tozero")
    return _style(figure, height=340), int(crossing.sum())


def replay_chart(daily):
    figure = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.16)
    for name, label, color in (("closing_stock", "Tồn cuối ngày", "#2563eb"),
                                ("on_order", "Hàng đang về", "#94a3b8")):
        figure.add_trace(go.Scatter(x=daily.date, y=daily[name], name=label,
                                   line={"color": color, "width": 2}), row=1, col=1)
    for name, label, color in (("demand", "Nhu cầu", "#64748b"), ("received", "Nhận hàng", "#0d9488"),
                                ("order_placed", "Đặt cuối ngày", "#60a5fa"),
                                ("lost_sales", "Thiếu hàng", "#e05252")):
        figure.add_trace(go.Bar(x=daily.date, y=daily[name], name=label, marker_color=color), row=2, col=1)
    figure.update_layout(barmode="group")
    figure.update_yaxes(title_text="Tồn / đang về (đv)", row=1, col=1, rangemode="tozero")
    figure.update_yaxes(title_text="Phát sinh (đv/ngày)", row=2, col=1, rangemode="tozero")
    return _style(figure, height=480)
