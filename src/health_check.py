"""Week 5 health check: what data exists for the dashboard? Read only."""
import pandas as pd
from logging_utils import get_fs

fs = get_fs()
pd.set_option("display.max_colwidth", 80)
pd.set_option("display.width", 200)

TIME_COLUMNS = ["time", "run_time", "event_time", "forecast_for"]

for name in ["weather_forecast", "forecast_ledger", "agent_call_log", "drift_log", "agent_state"]:
    print(f"\n===== {name}")
    try:
        df = fs.get_feature_group(name, version=2 if name == "weather_forecast" else 1).read()
    except Exception as e:
        print("  could not read:", str(e)[:200])
        continue
    print(f"  rows: {len(df)}")
    print(f"  columns: {list(df.columns)}")
    for col in TIME_COLUMNS:
        if col in df.columns:
            t = pd.to_datetime(df[col], utc=True)
            print(f"  {col}: from {t.min()} to {t.max()}")

# What does the saved agent state hold? (do we keep alert and report history?)
state = fs.get_feature_group("agent_state", version=1).read()
print("\n===== agent_state content (shortened)")
for col in state.columns:
    print(f"  {col}: {str(state.iloc[0][col])[:150]}")