"""Counts what the agents did, from the Hopsworks logs. Read only."""
import pandas as pd
from logging_utils import get_fs

fs = get_fs()


def load(name):
    df = fs.get_feature_group(name, version=1).read()
    print(f"\n===== {name}: {len(df)} rows, columns: {list(df.columns)}")
    return df


calls = load("agent_call_log")
print(calls.groupby(["agent", "status"]).size())
if "latency_s" in calls:
    print("average latency (s):", calls.groupby("agent")["latency_s"].mean().round(2).to_dict())

drift = load("drift_log")
print(drift.groupby(["metric", "drift_type"]).size())
print(drift["action_taken"].value_counts())

ledger = load("forecast_ledger")
print("ledger rows:", len(ledger))