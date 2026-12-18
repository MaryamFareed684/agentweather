"""Loaders for the dashboard. They read the small files in app/snapshot/ made by src/export_snapshot.py.
Every time shown to people is converted to Pakistan time."""
import json
import os
from pathlib import Path

import pandas as pd

PKT = "Asia/Karachi"
SNAP = Path(os.getenv("SNAPSHOT_DIR", Path(__file__).parent / "snapshot"))
TEST_AGENTS = {"llm_test", "test_agent"}
TEST_ERROR_DAYS = ("2026-12-05 04:39", "2026-12-05 04:42")  # wrong-key tests, UTC
ALERT_NAMES = {"aqi_high": "Air quality", "aqi": "Air quality", "uv_high": "UV", "uv": "UV", "heat": "Heat",
               "cold": "Cold", "wind": "Wind", "wind_high": "Wind", "rain": "Rain", "rain_high": "Rain"}


def have_data() -> bool:
    return (SNAP / "forecast_latest.csv").exists() and (SNAP / "observations_recent.csv").exists()


def _read(name: str, **kw) -> pd.DataFrame:
    path = SNAP / name
    return pd.read_csv(path, **kw) if path.exists() else pd.DataFrame()


def _pkt(series: pd.Series) -> pd.Series:
    return pd.to_datetime(series, utc=True, format="mixed").dt.tz_convert(PKT)


def _fmt(ts) -> str:
    ts = pd.Timestamp(ts)
    return f"{ts.day} {ts:%b}, {ts:%H:%M}"


def load_forecast() -> pd.DataFrame:
    df = _read("forecast_latest.csv")
    df["time"] = _pkt(df["forecast_for"]).dt.tz_localize(None)
    return df.drop(columns=["forecast_for"]).sort_values("time").reset_index(drop=True)


def forecast_age_text() -> str:
    df = _read("forecast_latest.csv")
    made = _pkt(df["run_time"]).iloc[0]
    text = f"Forecast made at {made:%H:%M} on {made.day} {made:%b}"
    if pd.Timestamp.now(tz=PKT) - made > pd.Timedelta(hours=3):
        text += " (older than 3 hours)"
    return text


def load_now() -> dict:
    row = _read("observations_recent.csv").sort_values("time").iloc[-1]
    t = _pkt(pd.Series([row["time"]])).iloc[0]
    return dict(time=f"{t:%H:%M}", temperature_c=float(row["temperature_c"]), humidity_pct=int(round(row["humidity_pct"])),
                wind_speed_ms=round(float(row["wind_speed_ms"]), 1), wind_direction_deg=float(row["wind_direction_deg"]),
                cloud_cover_pct=int(round(row["cloud_cover_pct"])), us_aqi=int(round(row["us_aqi"])),
                pm2_5=float(row["pm2_5"]))


def _keys(text) -> list:
    try:
        value = json.loads(text)
    except Exception:
        return []
    return [str(k) for k in value] if isinstance(value, (list, dict)) else []


def _alert_label(key: str) -> str:
    name, _, level = key.partition(":")
    label = ALERT_NAMES.get(name, name.replace("_", " ").capitalize())
    return f"{label}, {level} level" if level else label


def _state() -> pd.DataFrame:
    st = _read("agent_state.csv")
    if st.empty:
        return st
    st["when"] = _pkt(st["updated_at"])
    st["keys"] = st["last_alert_keys"].apply(_keys)
    return st.sort_values("when").reset_index(drop=True)


def _calls() -> pd.DataFrame:
    c = _read("agent_calls.csv")
    if not c.empty:
        c["when"] = _pkt(c["time"])
    return c


def load_alerts() -> dict:
    """Text for the three groups, or {} when no alert is active."""
    st = _state()
    if st.empty or not st.iloc[-1]["keys"]:
        return {}
    calls = _calls()
    calls = calls[(calls["agent"] == "alert_agent") & (calls["status"] == "ok")]
    if not calls.empty:
        try:
            data = json.loads(calls.iloc[-1]["response"])
            out = {k: data[k] for k in ("general_public", "sensitive_groups", "outdoor_workers") if k in data}
            if out:
                return out
        except Exception:
            pass
    return {"general_public": "Active: " + ", ".join(_alert_label(k) for k in st.iloc[-1]["keys"]) + "."}


def load_alert_history(limit: int = 6) -> list:
    st = _state()
    items, prev = [], set()
    for _, row in st.iterrows():
        now = set(row["keys"])
        if now - prev:
            items.append((_fmt(row["when"]), "New alert", "; ".join(_alert_label(k) for k in sorted(now - prev))))
        elif prev and not now:
            items.append((_fmt(row["when"]), "Cleared", "No hazard in the forecast"))
        prev = now
    return items[::-1][:limit]


def _offline_report():
    """Report made by src/offline_forecast.py (when Hopsworks is not available), or None."""
    path = SNAP / "offline_report.json"
    if not path.exists():
        return None
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
        when = pd.Timestamp(d["time_utc"]).tz_convert(PKT)
        return dict(time=_fmt(when), source="llm" if d.get("source") == "llm" else "template",
                    headline=d.get("headline", ""), summary=d.get("summary", ""),
                    expect=d.get("what_to_expect", ""), advice=d.get("advice", ""), when=when)
    except Exception:
        return None


def load_report():
    """Newest report: the offline report or the newest LLM report from the agent logs, whichever is newer."""
    logged = _logged_report()
    offline = _offline_report()
    if offline is not None and (logged is None or offline["when"] > logged["when"]):
        return offline
    return logged


def _logged_report():
    """Newest report written by the LLM in the agent logs. Template reports are not stored there."""
    calls = _calls()
    calls = calls[(calls["agent"] == "report_agent") & (calls["status"] == "ok")]
    if calls.empty:
        return None
    last = calls.iloc[-1]
    try:
        d = json.loads(last["response"])
    except Exception:
        return None
    return dict(time=_fmt(last["when"]), source="llm", headline=d.get("headline", ""), summary=d.get("summary", ""),
                expect=d.get("what_to_expect", ""), advice=d.get("advice", ""), when=last["when"])


def report_is_stale(report) -> bool:
    """True when a newer report exists in agent_state, so the newest one was a template."""
    st = _state()
    if report is None or st.empty or "last_report_time" not in st or pd.isna(st.iloc[-1]["last_report_time"]):
        return False
    newest = pd.Timestamp(st.iloc[-1]["last_report_time"]).tz_localize("UTC").tz_convert(PKT)
    return newest - report["when"] > pd.Timedelta(minutes=10)


def load_last_runs() -> dict:
    st, drift, calls = _state(), _read("drift.csv"), _calls()
    out = {"forecast": "", "alert": "No alert yet", "report": "", "drift": ""}
    f = _read("forecast_latest.csv")
    if not f.empty:
        out["forecast"] = "Last run: " + _fmt(_pkt(f["run_time"]).iloc[0])
    hist = load_alert_history(50)
    news = [h for h in hist if h[1] == "New alert"]
    if news:
        out["alert"] = "Last alert: " + news[0][0]
    if not st.empty and pd.notna(st.iloc[-1].get("last_report_time")):
        out["report"] = "Last report: " + _fmt(pd.Timestamp(st.iloc[-1]["last_report_time"]).tz_localize("UTC").tz_convert(PKT))
    if not drift.empty:
        out["drift"] = "Last check: " + _fmt(_pkt(drift["time"]).max())
    return out


def load_failed_calls() -> list:
    c = _calls()
    c = c[c["status"] != "ok"].sort_values("when", ascending=False)
    rows = []
    for _, r in c.iterrows():
        is_test = r["agent"] in TEST_AGENTS or str(r["time"])[:16] in TEST_ERROR_DAYS
        err = str(r["error_message"]) if pd.notna(r["error_message"]) else "Unknown error"
        err = err[:90] + ("..." if len(err) > 90 else "")
        badge = ' <span class="badge test">test</span>' if is_test else ""
        rows.append([_fmt(r["when"]), str(r["agent"]).replace("_", " "), err + badge, "Template text was used"])
    return rows


def load_call_summary() -> dict:
    c = _calls()
    real = c[~c["agent"].isin(TEST_AGENTS)]
    return dict(total=len(real), ok=int((real["status"] == "ok").sum()),
                latency=float(real.loc[real["status"] == "ok", "latency_s"].mean()) if len(real) else 0.0)


def load_drift(runs: int = 12):
    """(row labels, score/limit table, column labels) for the last `runs` checks."""
    d = _read("drift.csv")
    if d.empty:
        return [], [], []
    d = d[d["drift_type"].isin(["data", "model"])].copy()
    d["when"] = _pkt(d["time"]).dt.floor("min")
    d["ratio"] = d["score"] / d["threshold"].replace(0, float("nan"))
    names = {"us_aqi": "Air quality", "temperature_c": "Temperature", "uv_index": "UV", "humidity_pct": "Humidity",
             "wind_speed_ms": "Wind", "precipitation_mm": "Rain", "rain_probability": "Rain chance",
             "wind_direction_deg": "Wind direction"}
    d["row"] = d["metric"].map(lambda m: names.get(m, m)) + ", " + d["drift_type"]
    utc = pd.to_datetime(d["time"], utc=True, format="mixed")
    injected = utc.between(pd.Timestamp("2026-12-05 16:30", tz="UTC"), pd.Timestamp("2026-12-05 17:10", tz="UTC"))
    fake = d["action_taken"].astype(str).str.contains("fake", case=False)
    test_runs = set(d.loc[injected | fake, "when"])
    keep = sorted(d["when"].unique())[-runs:]
    d = d[d["when"].isin(keep)]
    table = d.pivot_table(index="row", columns="when", values="ratio", aggfunc="max").sort_index()
    cols = [f"{c.day} {c:%b} {c:%H:%M}" + (" (test)" if c in test_runs else "") for c in table.columns]
    return list(table.index), table.fillna(0).values.tolist(), cols


# ---------------------------------------------------------------------------
# Data story: small tables made offline by src/export_eda.py (app/assets/eda/)
# ---------------------------------------------------------------------------
EDA_DIR = Path(os.getenv("EDA_DIR", Path(__file__).parent / "assets" / "eda"))
BASELINE_NAMES = {"us_aqi": "Air quality (AQI)", "temperature_c": "Temperature (°C)", "humidity_pct": "Humidity (%)",
                  "uv_index": "UV index", "precipitation_mm": "Rain (mm per hour)", "wind_speed_ms": "Wind speed (m/s)"}
_EDA_NEEDED = ["hour_profile.csv", "month_profile.csv", "aqi_bands.csv", "correlation.csv", "lag24.csv", "eda_facts.json"]


def load_eda():
    """Return the exploratory-analysis tables as a dict, or None when src/export_eda.py has not been run."""
    if not all((EDA_DIR / n).exists() for n in _EDA_NEEDED):
        return None
    out = {n.split(".")[0]: pd.read_csv(EDA_DIR / n) for n in ("hour_profile.csv", "month_profile.csv", "aqi_bands.csv", "lag24.csv")}
    out["correlation"] = pd.read_csv(EDA_DIR / "correlation.csv", index_col=0)
    out["facts"] = json.loads((EDA_DIR / "eda_facts.json").read_text(encoding="utf-8"))
    base = EDA_DIR / "baseline.csv"
    out["baseline"] = pd.read_csv(base) if base.exists() else None
    return out
