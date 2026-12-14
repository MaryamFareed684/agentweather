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


# ---------------------------------------------------------------------------
# Data story (Week 2 exploratory analysis). Inputs are the small tables in app/assets/eda/.
# ---------------------------------------------------------------------------
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
HOUR_TICKS = [0, 6, 12, 18, 23]
HOUR_NAMES = ["12 am", "6 am", "noon", "6 pm", "11 pm"]
BAND_COLORS = ["#D3E4D9", "#EFD88C", "#E48A3A", "#B5312A", "#5E1A17"]  # same ladder as the hazard rows
NICE = {"temperature_c": "Temperature", "humidity_pct": "Humidity", "pressure_hpa": "Pressure", "uv_index": "UV index",
        "wind_speed_ms": "Wind speed", "us_aqi": "Air quality (AQI)", "pm2_5": "PM2.5", "pm10": "PM10",
        "precipitation_mm": "Rain"}


def _hour_label(h):
    return f"{(h % 12) or 12} {'am' if h < 12 else 'pm'}"


def _titled(fig, title, height=290):
    """Small chart with its title at the top left."""
    _base(fig, height)
    fig.update_layout(title=dict(text=title, x=0, xanchor="left", font=dict(family=FONT, size=14, color=INK)),
                      margin=dict(l=8, r=8, t=44, b=8))
    return fig


def _line_fig(x, y, title, unit, fmt, ticks, names, mark_min=True):
    """One line chart; dots with numbers mark the highest (and lowest) point."""
    fig = go.Figure(go.Scatter(x=x, y=y, mode="lines", line=dict(color=RIDGE, width=2.4, shape="spline", smoothing=0.6),
                               customdata=names, hovertemplate=f"%{{customdata}}<br><b>%{{y:{fmt}}}</b> {unit}<extra></extra>"))
    lo, hi = int(np.argmin(y)), int(np.argmax(y))
    span = (max(y) - min(y)) or 1.0
    marks = ([(lo, "bottom center")] if mark_min else []) + [(hi, "top center")]
    for i, pos in marks:
        fig.add_trace(go.Scatter(x=[x[i]], y=[y[i]], mode="markers+text", marker=dict(color=INK, size=8,
                                 line=dict(color="#E9EEF1", width=2)), text=[f"{y[i]:{fmt}}"], textposition=pos,
                                 textfont=dict(size=12, color=INK), hoverinfo="skip"))
    fig.update_xaxes(tickmode="array", tickvals=ticks[0], ticktext=ticks[1], showgrid=False, zeroline=False,
                     linecolor=LINE, tickfont=dict(size=11, color=SLATE), tickangle=0)
    fig.update_yaxes(showgrid=True, gridcolor="#DDE5EA", zeroline=False, showline=False,
                     range=[min(y) - (0.14 if mark_min else 0.04) * span, max(y) + 0.2 * span],
                     tickfont=dict(size=11, color=SLATE))
    return _titled(fig, title)


def hour_profile(df):
    """Three figures: average temperature, humidity and UV for each hour of the day (Pakistan time)."""
    specs = [("temperature_c", "Temperature (°C)", "°C", ".1f"), ("humidity_pct", "Humidity (%)", "%", ".0f"),
             ("uv_index", "UV index", "", ".1f")]
    hours = df["hour"].tolist()
    names = [_hour_label(h) for h in hours]
    return [_line_fig(hours, df[c].tolist(), title, unit, fmt, (HOUR_TICKS, ["12a", "6a", "noon", "6p", "11p"]), names,
                      mark_min=(c != "uv_index"))
            for c, title, unit, fmt in specs if c in df]


def season_profile(df):
    """Two figures: average temperature per month, and the share of rainy hours per month."""
    months = df["month"].tolist()
    names = [MONTHS[m - 1] for m in months]
    out = [_line_fig(months, df["temperature_c"].tolist(), "Temperature (°C)", "°C", ".0f",
                     (months, [n[0] for n in names]), names)]
    if "rain_hours_pct" in df:
        r = df["rain_hours_pct"].tolist()
        top = set(np.argsort(r)[-2:])
        fig = go.Figure(go.Bar(x=months, y=r, marker=dict(color=[RIDGE if i in top else "#9DB9CF" for i in range(len(r))]),
                               customdata=names, hovertemplate="%{customdata}<br><b>%{y:.1f} %</b> of hours<extra></extra>",
                               text=[f"{v:.1f}" if i in top else "" for i, v in enumerate(r)], textposition="outside",
                               textfont=dict(size=12, color=INK), cliponaxis=False))
        fig.update_xaxes(tickmode="array", tickvals=months, ticktext=[n[0] for n in names], showgrid=False,
                         linecolor=LINE, tickfont=dict(size=11, color=SLATE))
        fig.update_yaxes(showgrid=True, gridcolor="#DDE5EA", rangemode="tozero", range=[0, max(r) * 1.2],
                         tickfont=dict(size=11, color=SLATE))
        fig.update_layout(bargap=0.35)
        out.append(_titled(fig, "Hours with rain (%)"))
    return out


def aqi_bar(bands):
    """One bar of 100 % of the hours, split into the air quality bands."""
    bands = bands.copy()
    top = bands.iloc[4:]
    bands = bands.iloc[:4].copy()
    bands.loc[len(bands)] = ["Very unhealthy or worse", int(top["hours"].sum()), float(top["share_pct"].sum())]
    fig = go.Figure()
    for (_, r), color in zip(bands.iterrows(), BAND_COLORS):
        big = r["share_pct"] >= 4
        dark = color in ("#B5312A", "#5E1A17")
        fig.add_trace(go.Bar(y=[""], x=[r["share_pct"]], orientation="h", name=r["band"], marker=dict(color=color, line=dict(color="#E9EEF1", width=2)),
                             text=[f"{r['share_pct']:.0f} %" if big else ""], textposition="inside", insidetextanchor="middle",
                             textfont=dict(size=14, color="#FFFFFF" if dark else INK),
                             hovertemplate=f"{r['band']}<br><b>{r['share_pct']:.1f} %</b> of hours ({int(r['hours']):,})<extra></extra>"))
    fig.update_layout(barmode="stack")
    fig.update_xaxes(range=[0, 100], visible=False)
    fig.update_yaxes(visible=False)
    _base(fig, 96)
    fig.update_layout(margin=dict(l=0, r=0, t=4, b=4))
    return fig, bands


def corr_heat(corr):
    """Correlations below the diagonal, with the number written in each square (white on dark squares)."""
    names = [NICE.get(c, c) for c in corr.columns]
    z = corr.values.astype(float)
    n = len(names)
    shown = np.where(np.tril(np.ones_like(z, dtype=bool), k=-1), z, np.nan)
    fig = go.Figure(go.Heatmap(z=shown, x=names, y=names, zmin=-1, zmax=1, xgap=3, ygap=3, showscale=False,
                               colorscale=[[0, "#B4540F"], [0.35, "#F0C9A4"], [0.5, "#EEF2F4"], [0.65, "#9DB9CF"], [1, "#1D5C8F"]],
                               hovertemplate="%{y} and %{x}<br>correlation <b>%{z:.2f}</b><extra></extra>"))
    for i in range(n):
        for j in range(i):
            v = z[i, j]
            label = "0.00" if abs(v) < 0.005 else f"{v:.2f}".replace("-", "\u2212")
            fig.add_annotation(x=names[j], y=names[i], text=label, showarrow=False,
                               font=dict(size=11, color="#FFFFFF" if abs(v) >= 0.6 else INK))
    fig.update_xaxes(showgrid=False, tickfont=dict(size=11, color=SLATE), side="bottom", tickangle=-35, range=[-0.5, n - 1.5])
    fig.update_yaxes(showgrid=False, tickfont=dict(size=12, color=INK), range=[n - 0.5, 0.5])
    _base(fig, 440)
    fig.update_layout(margin=dict(l=8, r=8, t=8, b=8))
    return fig


def lag_bars(lag):
    """How much today looks like the same hour yesterday (correlation with 24 hours earlier)."""
    d = lag.sort_values("corr_24h")
    names = [NICE.get(m, m) for m in d["metric"]]
    vals = d["corr_24h"].tolist()
    fig = go.Figure(go.Bar(y=names, x=vals, orientation="h", marker=dict(color=[RIDGE if v >= 0.7 else "#9DB9CF" for v in vals]),
                           text=[f"{v:.2f}" for v in vals], textposition="outside", cliponaxis=False,
                           textfont=dict(size=13, color=INK), hovertemplate="%{y}<br><b>%{x:.2f}</b><extra></extra>"))
    fig.update_xaxes(range=[0, 1.12], showgrid=False, showticklabels=False, zeroline=False)
    fig.update_yaxes(tickfont=dict(size=13, color=INK), linecolor=LINE)
    _base(fig, 300)
    fig.update_layout(margin=dict(l=8, r=40, t=10, b=8), bargap=0.4)
    return fig
