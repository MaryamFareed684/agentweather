"""Save the data needed for notebooks/03_agent_metrics.ipynb as small CSV files (read-only, Week 5).

It only READS from Hopsworks and writes into docs/eval_data/. The notebook then runs from these
files, so it does not need Hopsworks (and it keeps working if the free budget is used up).

Run from the project folder:   python src\\export_eval_data.py
"""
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

OUT = Path("docs/eval_data")
OUT.mkdir(parents=True, exist_ok=True)
OBS_SINCE = "2026-11-01 00:00:00"  # measured weather from this day (UTC): enough for the AQI and PM2.5 check

project = hopsworks.login(api_key_value=os.environ["HOPSWORKS_API_KEY"])
fs = project.get_feature_store()


def as_json(value):
    if hasattr(value, "tolist"):
        value = value.tolist()
    return json.dumps(value, default=str)


def save(name, df):
    path = OUT / f"{name}.csv"
    df.to_csv(path, index=False)
    print(f"  {name}.csv: {len(df)} rows, {round(path.stat().st_size / 1024, 1)} KB")


def read_all(name, sort_col):
    return fs.get_feature_group(name, version=1).read().sort_values(sort_col).reset_index(drop=True)


print("Reading from Hopsworks (read only) ...")

try:  # every forecast the system ever made, one row per run, hour and metric
    led = read_all("forecast_ledger", "run_time")
    save("forecast_ledger", led)
except Exception as error:
    print("forecast_ledger FAILED:", str(error)[:200])

try:  # what the agents remembered after each run (alert keys and texts)
    st = read_all("agent_state", "updated_at")
    for col in ("last_alert_keys", "last_alerts"):
        st[col] = st[col].apply(as_json)
    save("agent_state", st)
except Exception as error:
    print("agent_state FAILED:", str(error)[:200])

try:  # every LLM call (the long prompt text is left out)
    calls = read_all("agent_call_log", "time").drop(columns=["prompt"], errors="ignore")
    save("agent_call_log", calls)
except Exception as error:
    print("agent_call_log FAILED:", str(error)[:200])

try:  # every drift check
    save("drift_log", read_all("drift_log", "time"))
except Exception as error:
    print("drift_log FAILED:", str(error)[:200])

try:  # measured weather and air quality since OBS_SINCE
    fg = fs.get_feature_group("weather_observations", version=2)
    obs = fg.filter(fg.time >= OBS_SINCE).read()
    obs["time"] = pd.to_datetime(obs["time"], utc=True)
    obs = obs.sort_values("time").drop_duplicates("time", keep="last").reset_index(drop=True)
    save("observations", obs)
    print("  newest observation:", obs["time"].max())
except Exception as error:
    print("observations FAILED:", str(error)[:300])

print("\nFiles in", OUT)
for f in sorted(OUT.iterdir()):
    print(" ", f.name, round(f.stat().st_size / 1024, 1), "KB")
