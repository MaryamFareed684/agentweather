"""Forecast Agent (rule-based code, no LLM).

1. Load the newest 24 feature rows (they have no target yet, so they predict the next 24 hours).
2. Load the current model for each metric from the Model Registry (cached on disk).
3. Predict and clean up: clip to valid ranges, turn wind sin/cos into degrees.
4. Save the forecast to the Feature Store and write every value to the forecast ledger.

Run alone:   python src/agents/forecast_agent.py
"""
import sys
from pathlib import Path

# Make 'src' importable when this file is run directly
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import argparse

import joblib
import numpy as np
import pandas as pd

from data_loader import load_all
from logging_utils import get_fs, insert_with_retry, log_forecasts, now_utc
from registry import get_model_registry
from training_pipeline import SPECS, get_current_model, load_forecaster, model_name

ROOT = Path(__file__).resolve().parents[2]
CACHE_DIR = ROOT / "data" / "cache" / "forecasters"

# Valid ranges: (lowest, highest). None means no upper limit.
LIMITS = {
    "us_aqi": (0, None),
    "uv_index": (0, None),
    "precipitation_mm": (0, None),
    "wind_speed_ms": (0, None),
    "humidity_pct": (0, 100),
    "rain_probability": (0, 1),
}


def load_models():
    """Load the current model of every metric. Out: (models, versions) dicts.

    Each model is cached as a local file named with its version, so it is
    downloaded from the registry only once.
    """
    mr = get_model_registry()
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    models, versions = {}, {}
    for metric in SPECS:
        name = model_name(metric)
        entry = get_current_model(mr, name)
        if entry is None:
            raise RuntimeError(f"No model in the registry for {name}")
        file = CACHE_DIR / f"{name}_v{entry.version}.joblib"
        if file.exists():
            models[metric] = joblib.load(file)
        else:
            forecaster = load_forecaster(entry)
            joblib.dump(forecaster, file)
            models[metric] = forecaster
        versions[metric] = int(entry.version)
    return models, versions


def newest_rows(df: pd.DataFrame, n: int = 24) -> pd.DataFrame:
    """The newest n hours. Each row predicts the value 24 hours after its own time."""
    return df.sort_values("time").tail(n).reset_index(drop=True)


def make_forecast(rows: pd.DataFrame, models: dict) -> pd.DataFrame:
    """Raw predictions. Out: table with 'forecast_for' and one column per model."""
    times = pd.to_datetime(rows["time"], utc=True).dt.tz_localize(None)
    out = pd.DataFrame({"forecast_for": times + pd.Timedelta(hours=24)})
    for metric, model in models.items():
        out[metric] = np.asarray(model.predict(rows), dtype=float)
    return out


def post_process(out: pd.DataFrame):
    """Clip to valid ranges and turn wind sin/cos into a direction in degrees.

    Out: (clean table, dict with the number of values that were clipped per metric).
    """
    out = out.copy()
    clipped = {}
    for metric, (low, high) in LIMITS.items():
        before = out[metric].copy()
        out[metric] = out[metric].clip(lower=low, upper=high)
        clipped[metric] = int((before != out[metric]).sum())
    degrees = np.degrees(np.arctan2(out["wind_dir_sin"], out["wind_dir_cos"])) % 360
    out["wind_direction_deg"] = degrees
    out = out.drop(columns=["wind_dir_sin", "wind_dir_cos"])
    return out, clipped


def save_forecast(out: pd.DataFrame, run_time) -> None:
    """Save the 24-hour forecast. For the same hour, the newest run wins."""
    import os
    if os.getenv("SKIP_FORECAST_TABLE", "0") == "1":
        print("  (weather_forecast table skipped: the forecast is saved in forecast_ledger)")
        return
    df = out.copy()
    df["run_time"] = pd.Timestamp(run_time)
    fg = get_fs().get_or_create_feature_group(
        name="weather_forecast",
        version=2,
        primary_key=["forecast_for"],
        event_time="forecast_for",
        description="Latest 24 hour forecast (the newest run wins for each hour)",
        online_enabled=False,
        time_travel_format="HUDI",
        hudi_precombine_key="run_time",
    )
    insert_with_retry(fg, df)


STALE_HOURS = 3      # a newest feature row older than this is "stale data"


def forecast_agent(state: dict | None = None, fresh: bool = True, log: bool = True) -> dict:
    """The agent. Out: a dict with the new state fields (this is what LangGraph wants)."""
    run_time = now_utc()
    df = load_all(use_cache=not fresh)
    rows = newest_rows(df)

    newest = pd.to_datetime(rows["time"].max(), utc=True).tz_localize(None)
    stale_hours = (pd.Timestamp(run_time) - newest).total_seconds() / 3600
    is_stale = stale_hours > STALE_HOURS
    problems = []
    if is_stale:
        problems.append(f"stale data: newest feature row is {stale_hours:.1f} hours old, forecast not saved")
        print(f"  WARNING: {problems[0]}")

    models, versions = load_models()
    raw = make_forecast(rows, models)
    forecast, clipped = post_process(raw)

    versions["wind_direction_deg"] = versions["wind_dir_sin"]
    versions = {m: v for m, v in versions.items() if m in forecast.columns}

    if log and not is_stale:
        save_forecast(forecast, run_time)
        log_forecasts(forecast, run_time, versions)

    return {
        "run_time": run_time,
        "forecast": forecast,
        "model_versions": versions,
        "clipped_counts": clipped,
        "newest_feature_time": newest,
        "features": df,
        "errors": problems,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run the Forecast Agent once")
    parser.add_argument("--cached", action="store_true", help="use the local data copy (fast, may be old)")
    parser.add_argument("--no-log", action="store_true", help="do not write anything to Hopsworks")
    args = parser.parse_args()

    result = forecast_agent(fresh=not args.cached, log=not args.no_log)
    forecast = result["forecast"]
    age = result["run_time"] - result["newest_feature_time"]

    pd.set_option("display.width", 200)
    pd.set_option("display.max_columns", 20)
    print("\nNewest feature row :", result["newest_feature_time"], f"(age {age})")
    print("Model versions     :", result["model_versions"])
    print("Clipped values     :", result["clipped_counts"])
    print("\nForecast for the next 24 hours:")
    print(forecast.round(2).to_string(index=False))