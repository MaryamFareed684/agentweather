import json
import os
from pathlib import Path

import hopsworks
import pandas as pd

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

OUT = Path("app/snapshot")
OUT.mkdir(parents=True, exist_ok=True)

project = hopsworks.login(api_key_value=os.environ["HOPSWORKS_API_KEY"])
fs = project.get_feature_store()


def read(name, version=1):
    return fs.get_feature_group(name, version=version).read()


def as_json(value):
    if hasattr(value, "tolist"):
        value = value.tolist()
    return json.dumps(value, default=str)


# 1. newest forecast, one row per hour
try:
    led = read("forecast_ledger")
    led["run_time"] = pd.to_datetime(led["run_time"], utc=True)
    newest = led["run_time"].max()
    latest = led[led["run_time"] == newest]
    wide = latest.pivot_table(index="forecast_for", columns="metric",
                              values="forecast_value").reset_index()
    wide = wide.sort_values("forecast_for")
    wide.insert(0, "run_time", newest)
    wide.to_csv(OUT / "forecast_latest.csv", index=False)
    print("forecast: rows", len(wide), "| metrics:", [c for c in wide.columns if c not in ("run_time", "forecast_for")])
except Exception as error:
    print("forecast FAILED:", str(error)[:200])

# 2. latest measured weather (last 4 days only)
try:
    fg_obs = fs.get_feature_group("weather_observations", version=2)
    since = (pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=4)).strftime("%Y-%m-%d %H:%M:%S")
    obs = fg_obs.filter(fg_obs.time >= since).read()
    obs["time"] = pd.to_datetime(obs["time"], utc=True)
    obs = obs.sort_values("time").drop_duplicates("time", keep="last").tail(72)
    obs.to_csv(OUT / "observations_recent.csv", index=False)
    print("observations: rows", len(obs), "| newest:", obs["time"].max())
except Exception as error:
    print("observations FAILED:", str(error)[:300])

# 3. agent state history (for the alert timeline)
try:
    st = read("agent_state").sort_values("updated_at")
    for col in ("last_alert_keys", "last_alerts"):
        st[col] = st[col].apply(as_json)
    st.to_csv(OUT / "agent_state.csv", index=False)
    print("agent_state: rows", len(st))
except Exception as error:
    print("agent_state FAILED:", str(error)[:200])

# 4. LLM calls (prompt text left out, it is long)
try:
    calls = read("agent_call_log").sort_values("time").drop(columns=["prompt"])
    calls.to_csv(OUT / "agent_calls.csv", index=False)
    print("agent_calls: rows", len(calls))
except Exception as error:
    print("agent_calls FAILED:", str(error)[:200])

# 5. drift checks
try:
    drift = read("drift_log").sort_values("time")
    drift.to_csv(OUT / "drift.csv", index=False)
    print("drift: rows", len(drift))
except Exception as error:
    print("drift FAILED:", str(error)[:200])

print("\nFiles in", OUT)
for f in sorted(OUT.iterdir()):
    print(" ", f.name, round(f.stat().st_size / 1024, 1), "KB")