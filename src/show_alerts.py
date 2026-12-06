"""Prints the real alert and report answers from the call log. Read only."""
import pandas as pd
from logging_utils import get_fs

df = get_fs().get_feature_group("agent_call_log", version=1).read()
df = df[df["agent"].isin(["alert_agent", "report_agent"])].sort_values("time")
pd.set_option("display.max_colwidth", None)
for _, r in df.iterrows():
    print(f"\n--- {r['time']} | {r['agent']} | {r['status']} | {r['latency_s']:.1f}s")
    print(str(r["response"])[:700])
    if r["error_message"]:
        print("ERROR:", r["error_message"])