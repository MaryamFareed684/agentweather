"""Plotly figures in the dashboard style: one ink-blue line, quiet grid, direct labels."""
import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots

INK, SLATE, LINE, RIDGE = "#12202C", "#566774", "#C9D4DB", "#1D5C8F"
FONT = "Schibsted Grotesk, Segoe UI, system-ui, sans-serif"


def compass(deg):
    return ["N", "NE", "E", "SE", "S", "SW", "W", "NW"][int((deg + 22.5) // 45) % 8]


def _base(fig, height):
    fig.update_layout(height=height, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      font=dict(family=FONT, color=INK, size=12), showlegend=False,
                      margin=dict(l=8, r=8, t=44, b=8),
                      hoverlabel=dict(bgcolor="#F6F8F9", bordercolor=LINE, font=dict(family=FONT, color=INK)))


def forecast_grid(df):
    t = df["time"]
    specs = [
        ("Air quality (AQI)", df["us_aqi"], [(151, "caution at 151")], 0, ".0f", False),
        ("Temperature (°C)", df["temperature_c"], [(5, "cold caution at 5")], None, ".1f", False),
        ("UV index", df["uv_index"], [(8, "caution at 8")], 0, ".1f", True),
        ("Humidity (%)", df["humidity_pct"], [], None, ".0f", False),
        ("Chance of rain (%)", df["rain_probability"] * 100, [(50, "caution at 50 %")], 0, ".0f", True),
        ("Wind speed (m/s)", df["wind_speed_ms"], [(4, "caution at 4")], 0, ".1f", True),
    ]
    fig = make_subplots(rows=2, cols=3, vertical_spacing=0.2, horizontal_spacing=0.07)
    ticks = [x for x in t if x.hour % 6 == 0]
    for i, (name, y, thr, floor, fmt, only_if_near) in enumerate(specs):
        r, c = divmod(i, 3)
        lo, hi = float(y.min()), float(y.max())
        shown = []
        for v, label in thr:
            near = (hi >= 0.55 * v) if v > 0 and name != "Temperature (°C)" else (lo <= 12)
            if near or not only_if_near and name == "Air quality (AQI)":
                shown.append((v, label))
        ylo = min([lo] + [v for v, _ in shown if v < lo]) if floor is None else floor
        yhi = max([hi] + [v for v, _ in shown if v > hi])
        pad = (yhi - ylo) * 0.12 or 1
        fig.add_trace(go.Scatter(x=t, y=y, mode="lines", line=dict(color=RIDGE, width=2.4, shape="spline", smoothing=0.5),
                                 hovertemplate="%{x|%H:%M}: <b>%{y:" + fmt + "}</b><extra></extra>"), row=r + 1, col=c + 1)
        for v, label in shown:
            fig.add_hline(y=v, line=dict(color="#B5312A", width=1.2, dash="dot"), row=r + 1, col=c + 1,
                          annotation_text=label, annotation_position="top left",
                          annotation_font=dict(size=10.5, color="#8E2219"))
        for idx, lab in ((int(np.argmax(y.values)), "max"), (int(np.argmin(y.values)), "min")):
            if lab == "min" and hi - lo < 1e-9:
                continue
            val = y.iloc[idx]
            fig.add_trace(go.Scatter(x=[t.iloc[idx]], y=[val], mode="markers+text", text=[format(val, fmt)],
                                     textposition="top center" if lab == "max" else "bottom center",
                                     marker=dict(color=RIDGE, size=7, line=dict(color="#E9EEF1", width=2)),
                                     textfont=dict(size=11, color=INK), hoverinfo="skip"), row=r + 1, col=c + 1)
        fig.update_xaxes(tickmode="array", tickvals=ticks, tickformat="%H:%M", showgrid=False, zeroline=False,
                         linecolor=LINE, tickfont=dict(size=10.5, color=SLATE), row=r + 1, col=c + 1)
        fig.update_yaxes(range=[ylo - pad * (0.6 if floor is None else 0), yhi + pad], gridcolor="#DCE4E9", zeroline=False,
                         tickfont=dict(size=10.5, color=SLATE), row=r + 1, col=c + 1)
        title = f"<b>{name}</b>"
        fig.add_annotation(text=title, xref="x domain", yref="y domain", x=0, y=1.2, showarrow=False, xanchor="left",
                           font=dict(size=13.5, color=INK), row=r + 1, col=c + 1)
    # wind direction letters under the wind chart
    idx = [k for k in range(len(df)) if k % 4 == 0]
    fig.add_trace(go.Scatter(x=t.iloc[idx], y=[0.02] * len(idx), mode="text",
                             text=[compass(d) for d in df["wind_direction_deg"].iloc[idx]],
                             textfont=dict(size=10.5, color=SLATE), hoverinfo="skip"), row=2, col=3)
    _base(fig, 560)
    return fig


def gain_bars():
    """How much better than 'same as 24 hours ago' (Week 3 test results)."""
    names = ["Precipitation", "Wind speed", "Air quality (AQI)", "Temperature", "Humidity", "UV index"]
    gain = [33, 23, 5.5, 0, 0, 0]
    label = ["33 % better", "23 % better", "5.5 % better", "no reliable gain", "no reliable gain", "no reliable gain"]
    fig = go.Figure(go.Bar(y=names[::-1], x=gain[::-1], orientation="h",
                           marker=dict(color=[RIDGE if g else "#C9D4DB" for g in gain[::-1]]),
                           text=label[::-1], textposition="outside", cliponaxis=False,
                           textfont=dict(size=12, color=INK), hoverinfo="skip"))
    fig.update_xaxes(range=[0, 48], showgrid=False, showticklabels=False, zeroline=False)
    fig.update_yaxes(tickfont=dict(size=13, color=INK), linecolor=LINE)
    _base(fig, 300)
    fig.update_layout(margin=dict(l=8, r=60, t=10, b=8), bargap=0.4)
    return fig


def drift_heat(metrics, ratios, run_labels):
    """score divided by its limit: 1.0 means the limit."""
    z = np.array(ratios)
    text = [["limit" if v >= 1 else "" for v in row] for row in z]
    fig = go.Figure(go.Heatmap(z=np.clip(z, 0, 1.2), x=run_labels, y=metrics, xgap=3, ygap=3,
                               colorscale=[[0, "#EEF2F4"], [0.8, "#7FA6C6"], [0.84, "#1D5C8F"], [1, "#12202C"]],
                               zmin=0, zmax=1.2, showscale=False, text=text, texttemplate="%{text}",
                               textfont=dict(size=11, color="#FFFFFF"),
                               customdata=z, hovertemplate="%{y}<br>%{x}<br>score / limit = <b>%{customdata:.2f}</b><extra></extra>"))
    fig.update_xaxes(showgrid=False, tickfont=dict(size=11, color=SLATE), side="top")
    fig.update_yaxes(showgrid=False, autorange="reversed", tickfont=dict(size=12, color=INK))
    _base(fig, 380)
    fig.update_layout(margin=dict(l=8, r=8, t=30, b=8))
    return fig
