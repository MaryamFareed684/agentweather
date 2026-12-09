"""Shows the last runs of each saving (materialization) job. Read only."""
from logging_utils import get_fs

fs = get_fs()
for name in ["agent_state", "drift_log", "weather_forecast", "agent_call_log", "forecast_ledger"]:
    fg = fs.get_feature_group(name, version=2 if name == "weather_forecast" else 1)
    job = fg.materialization_job
    print(f"\n== {name} | job name: {job.name}")
    execs = job.get_executions() or []
    print("   executions:", len(execs))
    for e in execs[:4]:
        print("   ", {k: str(getattr(e, k, None)) for k in ["id", "state", "final_status", "submission_time", "success"]})