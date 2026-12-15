"""AgentWeather dashboard (Week 5). Demo data now, Hopsworks later (see data.py)."""
import json
import math
from pathlib import Path

import pandas as pd
import streamlit as st

import charts
import data
import eda_text
import rules
import ui

st.set_page_config(page_title="AgentWeather - Peshawar", layout="wide")
ui.inject_css()


@st.cache_data(ttl=600)
def story(df: pd.DataFrame):
    """Levels per hour, the one-sentence verdict, and the best 3-hour window."""
    levels = {label: [fn(v) for v in df[col]] for label, col, fn in rules.ROWS}
    sunrise, sunset = rules.sun_times(df["time"].iloc[0].date())
    daylight = [sunrise <= t.hour + 0.5 < sunset for t in df["time"]]
    # headline: the hazard with the highest level, then the longest
    best_key, best = None, (-1, -1)
    for label, lv in levels.items():
        score = (max(lv), sum(1 for x in lv if x == max(lv)))
        if score > best:
            best_key, best = label, score
    top, hours = best
    aqi_lo, aqi_hi = df["us_aqi"].min(), df["us_aqi"].max()
    if top == 0:
        verdict = "A good day to be outside."
    elif best_key == "Air quality":
        words = {1: "Air is unhealthy for sensitive groups", 2: "Air quality reaches caution level",
                 3: "Dangerous air quality is expected"}[top]
        verdict = words + (" all day." if hours >= 20 else f" for {hours} hours.")
    else:
        verdict = f"{best_key} reaches {rules.LEVEL_NAMES[top].lower()} level for {hours} hours."
    # best window: lowest weighted score over 3 daylight hours
    w = {"Air quality": 3, "Temperature": 1, "UV": 1, "Wind": 1, "Rain": 1}
    score = [sum(w[k] * levels[k][i] for k in levels) + df["us_aqi"].iloc[i] / 100 for i in range(len(df))]
    best_i, best_s = None, 1e9
    for i in range(len(df) - 2):
        if all(daylight[i:i + 3]):
            s = sum(score[i:i + 3]) / 3
            if s < best_s:
                best_i, best_s = i, s
    return levels, daylight, verdict, best_i


def clock(t):
    h12 = t.hour % 12 or 12
    return f"{h12} {'AM' if t.hour < 12 else 'PM'}"


if not data.have_data():
    st.markdown(ui.masthead("Peshawar", "No data yet"), unsafe_allow_html=True)
    st.error("The data files are missing. Run  python src\\export_snapshot.py  and reload this page.")
    st.stop()

df = data.load_forecast()
_now = pd.Timestamp.now(tz=data.PKT).tz_localize(None).floor("h")
_ahead = df[df["time"] >= _now].reset_index(drop=True)
too_old = len(_ahead) < 6
if not too_old:
    df = _ahead
now = data.load_now()
levels, daylight, verdict, best_i = story(df)

st.markdown(ui.masthead("Peshawar", data.forecast_age_text()), unsafe_allow_html=True)

tab_today, tab_agents, tab_story, tab_why, tab_health = st.tabs(
    ["Today", "Agents", "Data story", "Why the model says this", "System health"])

with tab_today:
    left, right = st.columns([7, 4], gap="large")
    with left:
        if best_i is not None:
            a, b = df["time"].iloc[best_i], df["time"].iloc[best_i + 2] + pd.Timedelta(hours=1)
            win = df["us_aqi"].iloc[best_i:best_i + 3]
            sub = (f"Best time outside: <b>{clock(a)} to {clock(b)}</b>. "
                   f"AQI is about {win.mean():.0f} then, against {df['us_aqi'].min():.0f} to "
                   f"{df['us_aqi'].max():.0f} over the day.")
        else:
            sub = "No daylight window looks comfortable in the next 24 hours."
        st.markdown(ui.hero(verdict, sub), unsafe_allow_html=True)
    with right:
        rows = [("Temperature", f"{now['temperature_c']:.0f} °C"),
                ("Air quality", f"AQI {now['us_aqi']}  (PM2.5 {now['pm2_5']:.0f})"),
                ("Humidity", f"{now['humidity_pct']} %"),
                ("Wind", f"{now['wind_speed_ms']} m/s from {charts.compass(now['wind_direction_deg'])}"),
                ("Cloud cover", f"{now['cloud_cover_pct']} %")]
        st.markdown(ui.now_panel(rows, f"Measured at {now['time']}"), unsafe_allow_html=True)

    if too_old:
        st.info("The hourly pipeline is paused on purpose, because the free Hopsworks budget for the month is used up. "
                "So this page shows the last forecast that was saved, from its first hour. "
                "Everything else (agent logs, drift, explanations, data story) is real and was checked on the saved data.")
    st.markdown(ui.section(f"The next {len(df)} hours, hour by hour",
                           "Each square is one hour. The rows use the same limits as the alert agent."),
                unsafe_allow_html=True)
    tips = {}
    cols = {"Air quality": ("us_aqi", "AQI {:.0f}"), "Temperature": ("temperature_c", "{:.1f} °C"),
            "UV": ("uv_index", "UV {:.1f}"), "Wind": ("wind_speed_ms", "{:.1f} m/s"),
            "Rain": ("rain_probability", "{:.0%} chance")}
    strip_rows = []
    for label, col, _ in rules.ROWS:
        fmt = cols[label][1]
        tip = [f"{label}, {t:%H:%M}: {fmt.format(v)} ({rules.LEVEL_NAMES[lv]})"
               for t, v, lv in zip(df["time"], df[col], levels[label])]
        strip_rows.append((label, levels[label], tip))
    st.markdown(ui.day_strip(list(df["time"]), strip_rows, daylight), unsafe_allow_html=True)

    st.markdown(ui.section("The details", "Dotted lines mark where the agents start an alert."), unsafe_allow_html=True)
    st.plotly_chart(charts.forecast_grid(df), width="stretch", config={"displayModeBar": False})

    st.markdown(ui.section("Today's weather report"), unsafe_allow_html=True)
    report = data.load_report()
    if report is None:
        st.markdown('<p class="sect-note">No report has been written by the LLM yet.</p>', unsafe_allow_html=True)
    else:
        st.markdown(ui.report_block(report), unsafe_allow_html=True)
        if data.report_is_stale(report):
            st.markdown('<p class="sect-note">A newer report was made from a template because the LLM was not '
                        'available. Template reports are not saved yet, so this is the newest LLM report.</p>',
                        unsafe_allow_html=True)

with tab_agents:
    st.markdown(ui.section("Four agents, one run every hour",
                           "Only two of them use a language model. The rest is plain code."), unsafe_allow_html=True)
    last = data.load_last_runs()
    st.markdown(ui.stations([
        ("Forecast", "Predicts the next 24 hours with the saved models.", "No LLM", last["forecast"]),
        ("Alert", "Fixed rules decide. The LLM only words the message.", "Uses an LLM, with a template fallback",
         last["alert"]),
        ("Report", "Writes the weather report from computed facts.", "Uses an LLM, with a template fallback",
         last["report"]),
        ("Drift", "Checks the data and the models, asks for new training.", "No LLM", last["drift"]),
    ]), unsafe_allow_html=True)
    st.markdown(ui.section("Current alerts"), unsafe_allow_html=True)
    alerts = data.load_alerts()
    if alerts:
        st.markdown(ui.alert_cols(alerts), unsafe_allow_html=True)
    else:
        st.markdown('<p class="sect-note">No alert is active. The rules found no hazard in the next 24 hours.</p>',
                    unsafe_allow_html=True)
    st.markdown(ui.section("Recent alerts"), unsafe_allow_html=True)
    history = data.load_alert_history()
    if history:
        st.markdown(ui.timeline(history), unsafe_allow_html=True)
    else:
        st.markdown('<p class="sect-note">No alert has been sent or cleared since the agents started saving '
                    'their history.</p>', unsafe_allow_html=True)

with tab_story:
    eda = data.load_eda()
    if eda is None:
        st.markdown(ui.section("What the data says", "The exploratory analysis from Week 2."), unsafe_allow_html=True)
        st.info("The charts appear after src/export_eda.py has been run once.")
    else:
        words = eda_text.build(eda)
        chart_cfg = {"displayModeBar": False}
        st.markdown(ui.section("What a year of Peshawar data says", words["intro"]), unsafe_allow_html=True)

        st.markdown(ui.section("Every day follows the same rhythm", words["rhythm"]), unsafe_allow_html=True)
        for slot, fig in zip(st.columns(3, gap="medium"), charts.hour_profile(eda["hour_profile"])):
            slot.plotly_chart(fig, width="stretch", config=chart_cfg)

        st.markdown(ui.section("The seasons swing far, and rain is rare", words["seasons"]), unsafe_allow_html=True)
        for slot, fig in zip(st.columns(2, gap="medium"), charts.season_profile(eda["month_profile"])):
            slot.plotly_chart(fig, width="stretch", config=chart_cfg)

        st.markdown(ui.section("The air is rarely good", words["air"]), unsafe_allow_html=True)
        fig_aqi, merged = charts.aqi_bar(eda["aqi_bands"])
        st.plotly_chart(fig_aqi, width="stretch", config=chart_cfg)
        st.markdown(ui.band_legend(merged, charts.BAND_COLORS), unsafe_allow_html=True)

        st.markdown(ui.section("What moves together, and what does not", words["together"]), unsafe_allow_html=True)
        st.plotly_chart(charts.corr_heat(eda["correlation"]), width="stretch", config=chart_cfg)

        st.markdown(ui.section("Yesterday predicts today, but only for some things",
                               words["yesterday"] + " The bars show how closely each value matches the same hour 24 hours earlier "
                               "(1.00 is identical)."), unsafe_allow_html=True)
        st.plotly_chart(charts.lag_bars(eda["lag24"]), width="stretch", config=chart_cfg)

        st.markdown(ui.section("The simple guess every model must beat", words["baseline"]), unsafe_allow_html=True)
        if eda["baseline"] is not None:
            rows = [[data.BASELINE_NAMES.get(r.metric, r.metric), f"{r.RMSE:.2f}", f"{r.MAE:.2f}"]
                    for r in eda["baseline"].itertuples()]
            st.markdown(ui.log_table(["What is forecast", "RMSE", "MAE"], rows), unsafe_allow_html=True)
        st.markdown(
            '<p class="sect-note" style="margin-top:1rem">Rain is the hardest. “Same as now” gets 91.4 % of hours right for '
            'rain or no rain, but always answering “no rain” gets 94.4 %. For wind direction the simple guess is off by 60° on '
            'average, while a random guess would be off by about 90°.</p>', unsafe_allow_html=True)
        st.caption("Limits: these are model estimates, not station measurements (the air quality most of all), and we have one "
                   "year, so each season is seen only once. Findings are written up in docs/eda_findings.md.")

with tab_why:
    explain_dir = Path(__file__).parent / "assets" / "explain"
    summary_file = explain_dir / "explain_summary.json"
    if not summary_file.exists():
        st.markdown(ui.section("Why the model says this", "SHAP and LIME explanations go here."), unsafe_allow_html=True)
        st.info("Plots will be added after src/explain.py runs.")
    else:
        info = json.loads(summary_file.read_text(encoding="utf-8"))
        st.markdown(ui.section("Why the model says this",
                               "Two tools open the black box. SHAP shows how much each input pushed a forecast up or "
                               "down. LIME changes the inputs a little and watches what the answer does."),
                    unsafe_allow_html=True)
        st.caption(f"Explained reading: {info['explained_reading']}, Pakistan time. The plots are made offline by "
                   "src/explain.py from the models in the Model Registry, so this page stays fast.")
        for m in info["metrics"].values():
            st.markdown(ui.section(m["label"], m["sentences"]["model"]), unsafe_allow_html=True)
            for kind, title in (("global", "What matters most, on average"), ("local", "This forecast"),
                                ("lime", "A second opinion from LIME")):
                left, right = st.columns([3, 2], gap="large")
                left.image(str(explain_dir / m["images"][kind]), width="stretch")
                right.markdown(f"**{title}**")
                right.write(m["sentences"][kind])
        st.caption("These tools show what the model uses. They do not show what causes the weather.")

with tab_health:
    st.markdown(ui.section("Do the models beat “same as 24 hours ago”?",
                           "Test results from training. Where there is no bar, the simple guess was as good."),
                unsafe_allow_html=True)
    st.plotly_chart(charts.gain_bars(), width="stretch", config={"displayModeBar": False})
    st.markdown(ui.section("Is anything drifting?",
                           "Each square is a drift score divided by its limit. A square marked “limit” reached it."),
                unsafe_allow_html=True)
    rows, ratios, cols = data.load_drift()
    if rows:
        st.plotly_chart(charts.drift_heat(rows, ratios, cols), width="stretch",
                        config={"displayModeBar": False})
        if any("(test)" in c for c in cols):
            st.caption("Columns marked (test) are drift checks we injected on purpose to prove the agent reacts.")
    else:
        st.info("No drift checks found yet.")
    cs = data.load_call_summary()
    st.markdown(ui.section("LLM calls", f"{cs['ok']} of {cs['total']} real calls worked. "
                           f"A working call took {cs['latency']:.1f} seconds on average. Test calls are not counted."),
                unsafe_allow_html=True)
    st.markdown(ui.section("Failed agent calls", "Every failed call and what the system did about it."),
                unsafe_allow_html=True)
    failed = data.load_failed_calls()
    if failed:
        st.markdown(ui.log_table(["Time", "Agent", "What went wrong", "What happened next"], failed),
                    unsafe_allow_html=True)
    else:
        st.markdown('<p class="sect-note">No failed calls.</p>', unsafe_allow_html=True)
