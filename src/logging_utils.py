"""Small functions that append rows to the three logs (Hopsworks Feature Groups).

forecast_ledger : one row per forecast value (run time, forecast-for time, metric, value, model version)
agent_call_log  : one row per LLM call (prompt, response, latency, status, error)
drift_log       : one row per drift check that crossed a threshold (or was checked)
"""
import os
import uuid
import time
from datetime import datetime, timezone

import pandas as pd
import hopsworks
from dotenv import load_dotenv

load_dotenv()

_project = None
_fs = None


def now_utc() -> datetime:
    """Current UTC time without timezone info (same style as our features)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def get_fs():
    """Log in once and reuse the feature store."""
    global _project, _fs
    if _fs is None:
        project_name = os.getenv("HOPSWORKS_PROJECT") or None
        _project = hopsworks.login(
            api_key_value=os.environ["HOPSWORKS_API_KEY"], project=project_name
        )
        _fs = _project.get_feature_store()
    return _fs


def _get_fg(name: str, event_time: str, description: str):
    return get_fs().get_or_create_feature_group(
        name=name,
        version=1,
        primary_key=["log_id"],
        event_time=event_time,
        description=description,
        online_enabled=False,
        time_travel_format="HUDI",
        hudi_precombine_key=event_time,
    )


def _new_ids(n: int) -> list:
    return [str(uuid.uuid4()) for _ in range(n)]


def insert_with_retry(fg, df: pd.DataFrame, wait: bool = False, tries: int = 4) -> bool:
    """Insert rows. Try up to 'tries' times. Never crash: return False if it still fails.
    On GitHub we set FG_WAIT_FOR_JOB=1. Then every insert waits for the Hopsworks saving job.
    A failed job raises an error, so the next try sends the rows again."""
    import os
    wait = wait or os.getenv("FG_WAIT_FOR_JOB", "0") == "1"
    for attempt in range(1, tries + 1):
        try:
            fg.insert(df, write_options={"wait_for_job": wait})
            return True
        except Exception as error:
            print(f"  WARNING: insert into '{fg.name}' failed (try {attempt}/{tries}): {str(error)[:200]}")
            if attempt < tries:
                time.sleep(45)
    return False


_insert = insert_with_retry

def log_forecasts(forecast_df: pd.DataFrame, run_time: datetime, model_versions: dict,
                  wait: bool = False) -> int:
    """forecast_df columns: 'forecast_for' plus one column per metric.
    Writes one row per (forecast_for, metric)."""
    long = forecast_df.melt(id_vars="forecast_for", var_name="metric", value_name="forecast_value")
    long["run_time"] = pd.Timestamp(run_time)
    long["forecast_for"] = pd.to_datetime(long["forecast_for"])
    long["forecast_value"] = long["forecast_value"].astype(float)
    long["model_version"] = long["metric"].map(model_versions).astype("Int64").fillna(0).astype(int)
    long["log_id"] = _new_ids(len(long))
    long = long[["log_id", "run_time", "forecast_for", "metric", "forecast_value", "model_version"]]
    _insert(_get_fg("forecast_ledger", "run_time", "Every forecast value that was made"), long, wait)
    return len(long)


def log_agent_call(agent: str, prompt: str, response: str, latency_s: float,
                   status: str, error_message: str = "", wait: bool = False) -> None:
    """status is 'ok' or 'failed'."""
    row = pd.DataFrame([{
        "log_id": str(uuid.uuid4()),
        "time": pd.Timestamp(now_utc()),
        "agent": agent,
        "prompt": prompt or "",
        "response": response or "",
        "latency_s": float(latency_s),
        "status": status,
        "error_message": error_message or "",
    }])
    _insert(_get_fg("agent_call_log", "time", "Every LLM call with status"), row, wait)


def log_drift(rows: list, wait: bool = False) -> int:
    """rows: list of dicts with metric, drift_type, score, threshold, action_taken."""
    if not rows:
        return 0
    df = pd.DataFrame(rows)
    df["log_id"] = _new_ids(len(df))
    df["time"] = pd.Timestamp(now_utc())
    df["score"] = df["score"].astype(float)
    df["threshold"] = df["threshold"].astype(float)
    df = df[["log_id", "time", "metric", "drift_type", "score", "threshold", "action_taken"]]
    _insert(_get_fg("drift_log", "time", "Drift checks and actions"), df, wait)
    return len(df)


if __name__ == "__main__":
    # Test every function with fake rows
    t = now_utc()
    fake = pd.DataFrame({
        "forecast_for": pd.date_range(t, periods=3, freq="h"),
        "temperature_c": [20.1, 19.5, 18.9],
        "us_aqi": [80.0, 82.0, 85.0],
    })
    n = log_forecasts(fake, t, {"temperature_c": 2, "us_aqi": 1})
    print("forecast_ledger rows:", n)
    log_agent_call("test_agent", "fake prompt", "fake response", 0.42, "ok")
    log_agent_call("test_agent", "fake prompt", "", 0.10, "failed", "fake error: wrong key")
    print("agent_call_log rows: 2")
    n = log_drift([{"metric": "temperature_c", "drift_type": "data", "score": 0.31,
                    "threshold": 0.2, "action_taken": "fake test row"}])
    print("drift_log rows:", n)