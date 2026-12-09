"""Makes sure the Hopsworks saving (materialization) jobs really finished.
Checks the jobs one after another and starts a failed job again."""
import os
import sys
import time

from logging_utils import get_fs

NAMES = ["weather_forecast", "forecast_ledger", "agent_call_log", "drift_log", "agent_state"]
if os.getenv("SKIP_FORECAST_TABLE", "0") == "1":
    NAMES.remove("weather_forecast")
DONE = {"FINISHED", "FAILED", "KILLED", "FRAMEWORK_FAILURE",
        "APP_MASTER_START_FAILED", "INITIALIZATION_FAILED"}


def _newest(job):
    execs = job.get_executions() or []
    if not execs:
        return None
    return max(execs, key=lambda e: str(e.submission_time))


def _wait_done(job, max_wait_s=600):
    """Wait while the newest job is still running."""
    start = time.time()
    while time.time() - start < max_wait_s:
        e = _newest(job)
        if e is None or str(e.state).upper() in DONE:
            return e
        time.sleep(15)
    return _newest(job)


def flush_jobs(names=NAMES, tries=5):
    fs = get_fs()
    result = {}
    for name in names:
        try:
            job = fs.get_feature_group(name, version=2 if name == "weather_forecast" else 1).materialization_job
            e = _wait_done(job)
            if e is None or str(e.final_status).upper() == "SUCCEEDED":
                result[name] = "ok"
                continue
            result[name] = "FAILED"
            for attempt in range(1, tries + 1):
                print(f"  {name}: newest job is {e.state}, starting it again (try {attempt}/{tries})")
                try:
                    job.run(args=job.config.get("defaultArgs", ""), await_termination=True)
                    e = _newest(job)
                    if e is not None and str(e.final_status).upper() == "SUCCEEDED":
                        result[name] = "rerun ok"
                        break
                except Exception as err:
                    print("    error:", str(err)[:150])
                time.sleep(60)
        except Exception as err:
            result[name] = "check failed: " + str(err)[:100]
        print(f"  {name}: {result[name]}")
    print("job check:", result)
    return result


if __name__ == "__main__":
    res = flush_jobs()
    bad = [k for k, v in res.items() if v not in ("ok", "rerun ok")]
    if bad:
        print("PROBLEM: these jobs are still not saved:", bad)
        sys.exit(1)
    print("All saving jobs are fine.")