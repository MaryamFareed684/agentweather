"""Offline forecast: makes the forecast WITHOUT Hopsworks (no login, no secret keys).

Steps:
1. Download the last days of weather and air quality from Open-Meteo (free, no key).
2. Build the same features as the feature pipeline.
3. Load the saved models from the folder 'models/' (made by src/export_models.py).
4. Forecast the next 24 hours with the same code as the Forecast Agent.
5. Update the dashboard files in app/snapshot/ (forecast_latest.csv, observations_recent.csv).
6. Keep the new rows in data/offline_queue/, so src/sync_offline_queue.py can upload
   them to Hopsworks later, when the free budget is available again.
7. Every 12 hours, write a new weather report with the Report Agent code (LLM from Groq,
   template as fallback). It needs GROQ_API_KEY and it is saved in app/snapshot/offline_report.json.

Run:  python src/offline_forecast.py            (needs only internet; GROQ_API_KEY for the report)
      python src/offline_forecast.py --dry-run  (writes nothing)
      python src/offline_forecast.py --report   (also write a new report now)
"""
import argparse
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import joblib
import pandas as pd

from agents.forecast_agent import make_forecast, newest_rows, post_process
from feature_pipeline import (RAW_COLS, TIME_DTYPE, build_features, check_hourly_index,
                              fetch_live, fuse)

ROOT = Path(__file__).resolve().parents[1]
MODEL_DIR = ROOT / "models"
SNAPSHOT_DIR = ROOT / "app" / "snapshot"
QUEUE_DIR = ROOT / "data" / "offline_queue"

# The newest hour that Hopsworks has (frozen on 12 Dec 2026). The queue starts a little
# earlier, because the rows of the last 24 hours in Hopsworks still have no target.
HOPSWORKS_LAST_HOUR = pd.Timestamp("2026-12-12 17:00", tz="UTC")
QUEUE_FROM = HOPSWORKS_LAST_HOUR - pd.Timedelta(hours=30)

REPORT_FILE = SNAPSHOT_DIR / "offline_report.json"
REPORT_EVERY_H = 12    # write a new report when the last one is older than this

STALE_HOURS = 3        # same rule as the Forecast Agent
NORMAL_DAYS = 3        # fetch this many past days when the queue already exists


def load_local_models():
    """Load the saved models. Out: (models, versions) dicts."""
    versions = json.loads((MODEL_DIR / "versions.json").read_text(encoding="utf-8"))
    models = {metric: joblib.load(MODEL_DIR / f"{metric}.joblib") for metric in versions}
    return models, versions


def days_to_fetch(now):
    """The first run must also cover the gap since the last Hopsworks hour."""
    if (QUEUE_DIR / "features.csv").exists():
        return NORMAL_DAYS
    gap_days = (now - QUEUE_FROM) / pd.Timedelta(days=1)
    return min(92, math.ceil(gap_days) + 2)      # the Open-Meteo limit is 92 past days


def forecast_from_fused(fused, models, run_time):
    """The pure part (no files, no internet). In: fused hourly table. Out: results dict."""
    features, feature_cols = build_features(fused)
    complete = features.dropna(subset=feature_cols)
    if complete.empty:
        raise RuntimeError("No complete feature rows. Fetch more past days.")
    rows = newest_rows(complete, 24)
    newest = pd.to_datetime(rows["time"].max(), utc=True)
    stale_hours = (run_time - newest).total_seconds() / 3600
    raw = make_forecast(rows, models)
    forecast, clipped = post_process(raw)
    return {"forecast": forecast, "features": features, "feature_cols": feature_cols,
            "complete": complete, "newest": newest, "stale_hours": stale_hours,
            "clipped": clipped}


def dashboard_forecast(forecast, run_time):
    """Same columns and format as app/snapshot/forecast_latest.csv made by export_snapshot.py."""
    wide = forecast.copy()
    wide["forecast_for"] = pd.to_datetime(wide["forecast_for"]).dt.tz_localize("UTC")
    metrics = sorted(c for c in wide.columns if c != "forecast_for")
    wide.insert(0, "run_time", run_time)
    return wide[["run_time", "forecast_for"] + metrics].sort_values("forecast_for")


def dashboard_observations(fused, run_time):
    """The newest measured hours (same columns as observations_recent.csv)."""
    obs = fused[RAW_COLS].dropna(subset=["temperature_c", "us_aqi", "pm2_5"])
    obs = obs.sort_values("time").tail(72).copy()
    obs["ingested_at"] = int(run_time.timestamp())
    return obs


def merge_into_queue(path, new):
    """Add rows to a queue file. A row with the same time is replaced by the newer one."""
    new = new[new["time"] >= QUEUE_FROM].copy()
    new["time"] = pd.to_datetime(new["time"], utc=True)
    if path.exists():
        old = pd.read_csv(path)
        old["time"] = pd.to_datetime(old["time"], utc=True)
        new = pd.concat([old, new[old.columns.intersection(new.columns)]], ignore_index=True)
    new = new.drop_duplicates(subset="time", keep="last").sort_values("time")
    new.to_csv(path, index=False)
    return len(new)


def report_due(run_time, force=False):
    """True when there is no report yet, the last one is old, or the user asked for one."""
    if force or not REPORT_FILE.exists():
        return True
    try:
        last = pd.Timestamp(json.loads(REPORT_FILE.read_text(encoding="utf-8"))["time_utc"])
    except Exception:
        return True
    return run_time - last >= pd.Timedelta(hours=REPORT_EVERY_H)


def write_report(forecast, run_time):
    """Weather report with the Report Agent code. No Hopsworks: the call log is switched off.

    In: the forecast table (as made by post_process), run_time. Out: the source ('llm' or 'fallback').
    """
    import os
    if not os.getenv("GROQ_API_KEY"):
        print("No GROQ_API_KEY: the report was not updated.")
        return None
    from agents import llm_client
    llm_client.log_agent_call = lambda *a, **k: None      # do not write to Hopsworks
    from agents.report_agent import report_agent
    out = report_agent({"forecast": forecast})
    data = {"time_utc": run_time.isoformat(), "source": out["report_source"], **out["report"]}
    REPORT_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Report written (source: {out['report_source']}): {out['report']['headline']}")
    if out["llm_error"]:
        print("  LLM error:", out["llm_error"][:200])
    return out["report_source"]


def main():
    parser = argparse.ArgumentParser(description="Forecast without Hopsworks")
    parser.add_argument("--dry-run", action="store_true", help="write no files")
    parser.add_argument("--report", action="store_true", help="also write a new report now")
    args = parser.parse_args()

    run_time = pd.Timestamp.now(tz="UTC")
    past_days = days_to_fetch(run_time)
    print(f"Fetching the last {past_days} days from Open-Meteo ...")
    weather_df, air_df = fetch_live(past_days)
    fused = fuse(weather_df, air_df)
    check_hourly_index(fused)

    models, versions = load_local_models()
    result = forecast_from_fused(fused, models, run_time)
    print(f"Newest feature row: {result['newest']} (age {result['stale_hours']:.1f} h)")
    print("Model versions:", versions)

    if result["stale_hours"] > STALE_HOURS:
        print(f"WARNING: the newest data is {result['stale_hours']:.1f} hours old. Nothing was saved.")
        return

    forecast = dashboard_forecast(result["forecast"], run_time)
    observations = dashboard_observations(fused, run_time)
    print(f"Forecast: {len(forecast)} hours, from {forecast['forecast_for'].min()} "
          f"to {forecast['forecast_for'].max()}")

    if args.dry_run:
        print(forecast.head(3).to_string())
        print("Dry run: nothing was saved.")
        return

    SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
    QUEUE_DIR.mkdir(parents=True, exist_ok=True)
    forecast.to_csv(SNAPSHOT_DIR / "forecast_latest.csv", index=False)
    observations.to_csv(SNAPSHOT_DIR / "observations_recent.csv", index=False)

    n_obs = merge_into_queue(QUEUE_DIR / "observations.csv", fused[RAW_COLS])
    n_feat = merge_into_queue(QUEUE_DIR / "features.csv", result["features"].dropna(subset=result["feature_cols"]))
    (QUEUE_DIR / "feature_cols.json").write_text(json.dumps(result["feature_cols"]), encoding="utf-8")
    print(f"Dashboard files updated. Queue: {n_obs} observation rows, {n_feat} feature rows.")

    if report_due(run_time, args.report):
        write_report(result["forecast"], run_time)
    else:
        print("The last report is still new, no new report.")


if __name__ == "__main__":
    main()
