"""The AgentWeather graph (LangGraph): Forecast -> Alert -> (Report?) -> Drift.

Run once:
    python src/graph.py                 # normal run, saves the state at the end
    python src/graph.py --wait-state    # wait until the state is really stored (for testing)
    python src/graph.py --cached --no-log --no-save   # quick dry test
"""
import sys
from pathlib import Path
from agents.drift_agent import drift_agent

sys.path.insert(0, str(Path(__file__).resolve().parent))

import argparse
import json
from typing import Any, TypedDict

import pandas as pd
from langgraph.graph import END, START, StateGraph

from agents.alert_agent import alert_agent
from agents.forecast_agent import forecast_agent
from agents.report_agent import report_agent
from logging_utils import get_fs, insert_with_retry, now_utc

REPORT_EVERY_HOURS = 24


class AgentState(TypedDict, total=False):
    # from the Forecast Agent
    run_time: Any
    forecast: Any
    model_versions: dict
    clipped_counts: dict
    newest_feature_time: Any
    # from the Alert Agent
    hazards: list
    alert_keys: list
    alert_is_new: bool
    alerts: dict
    alert_source: str
    # from the Report Agent
    report: dict
    report_source: str
    report_time: Any
    # from the Drift Agent (Day 5)
    drift_results: list
    features: Any
    request_training: bool
    # remembered between runs
    last_alert_keys: list
    last_report_time: str
    last_train_request_time: str
    # problems during this run
    errors: list


# ---------- saved state between runs (Feature Group 'agent_state') ----------

def _text(value, default=""):
    return default if value is None or pd.isna(value) else value


def load_state() -> dict:
    """Load what the last run saved. Empty dict on the very first run."""
    try:
        fg = get_fs().get_feature_group("agent_state", version=1)
        df = fg.read().sort_values("updated_at")
        row = df.iloc[-1]
        return {
            "last_alert_keys": json.loads(_text(row["last_alert_keys"], "[]")),
            "alerts": json.loads(_text(row["last_alerts"], "{}")),
            "last_report_time": _text(row["last_report_time"]) or None,
            "last_train_request_time": _text(row["last_train_request_time"]) or None,
        }
    except Exception as e:
        print(f"No saved state found (normal on the first run): {str(e)[:100]}")
        return {}


def save_state(final: dict, wait: bool = False) -> None:
    """Save what the next run needs to remember."""
    report_time = final.get("report_time")
    last_report = str(report_time) if report_time is not None else (final.get("last_report_time") or "")
    row = pd.DataFrame([{
        "state_key": "latest",
        "updated_at": pd.Timestamp(now_utc()),
        "last_alert_keys": json.dumps(final.get("alert_keys", [])),
        "last_alerts": json.dumps(final.get("alerts", {})),
        "last_report_time": last_report,
        "last_train_request_time": final.get("last_train_request_time") or "",
    }])
    fg = get_fs().get_or_create_feature_group(
        name="agent_state", version=1, primary_key=["state_key"], event_time="updated_at",
        description="What the agents remember between runs (last alerts, last report time)",
        online_enabled=False, time_travel_format="HUDI", hudi_precombine_key="updated_at",
    )
    insert_with_retry(fg, row, wait=wait)


# ---------- nodes ----------

def safe(name, function):
    """Wrap a node so an error is recorded and the graph continues."""
    def node(state: AgentState) -> dict:
        try:
            return function(state)
        except Exception as e:
            print(f"  ERROR in {name}: {type(e).__name__}: {str(e)[:200]}")
            return {"errors": list(state.get("errors", [])) + [f"{name}: {type(e).__name__}: {str(e)[:200]}"]}
    return node


def decide_report(state: AgentState) -> str:
    """Conditional edge: write a report only if the alert is new or the last report is old."""
    if state.get("alert_is_new"):
        return "report"
    last = state.get("last_report_time")
    if not last:
        return "report"
    run_time = state.get("run_time") or now_utc()
    age = pd.Timestamp(run_time) - pd.Timestamp(last)
    return "report" if age >= pd.Timedelta(hours=REPORT_EVERY_HOURS) else "skip"

def decide_after_forecast(state: AgentState) -> str:
    """Stop the run if there is no forecast, or if it was made from stale data."""
    if "forecast" not in state or any(str(e).startswith("stale data") for e in state.get("errors", [])):
        return "stop"
    return "alert"



def build_graph(fresh=True, log=True, api_key=None, data_shift=None, model_shift=None):
    graph = StateGraph(AgentState)
    graph.add_node("forecast", safe("forecast", lambda s: forecast_agent(s, fresh=fresh, log=log)))
    graph.add_node("alert", safe("alert", lambda s: alert_agent(s, api_key=api_key)))
    graph.add_node("report", safe("report", lambda s: report_agent(s, api_key=api_key)))
    graph.add_node("drift", safe("drift", lambda s: drift_agent(
        s, data_shift=data_shift, model_shift=model_shift, log=log)))

    graph.add_edge(START, "forecast")
    graph.add_conditional_edges("forecast", decide_after_forecast, {"alert": "alert", "stop": END})
    graph.add_conditional_edges("alert", decide_report, {"report": "report", "skip": "drift"})
    graph.add_edge("report", "drift")
    graph.add_edge("drift", END)
    return graph.compile()


def run_once(fresh=True, log=True, save=True, wait_state=False, api_key=None,
             data_shift=None, model_shift=None) -> dict:
    app = build_graph(fresh=fresh, log=log, api_key=api_key, data_shift=data_shift, model_shift=model_shift)
    start_state = load_state()
    print("Loaded state:", {k: (v if k != "alerts" else f"{len(v)} messages") for k, v in start_state.items()})
    final = app.invoke(start_state)
    if save:
        save_state(final, wait=wait_state)
    return final


def print_summary(final: dict) -> None:
    print("\n=========== RUN SUMMARY ===========")
    print("Newest feature row :", final.get("newest_feature_time"))
    print("Hazard keys        :", final.get("alert_keys"))
    print("Alert is new       :", final.get("alert_is_new"), "| source:", final.get("alert_source"))
    print("Report             :", final.get("report_source", "skipped (not needed)"))
    if final.get("report"):
        print("  headline         :", final["report"].get("headline"))
    print("Drift events       :", len(final.get("drift_results", [])))
    for e in final.get("drift_results", []):
        print(f"  {e['drift_type']} drift in {e['metric']}: score {e['score']} (limit {e['threshold']})")
    print("Request training  :", final.get("request_training"),
          "| last request:", final.get("last_train_request_time"))
    print("Errors             :", final.get("errors", []))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run the AgentWeather graph once")
    parser.add_argument("--cached", action="store_true", help="use the local data copy (may be old)")
    parser.add_argument("--no-log", action="store_true", help="agents write no logs")
    parser.add_argument("--no-save", action="store_true", help="do not save the state")
    parser.add_argument("--wait-state", action="store_true", help="wait until the state is stored (testing)")
    parser.add_argument("--bad-key", action="store_true", help="wrong LLM key on purpose")
    parser.add_argument("--inject-drift", action="store_true",
                        help="test: temperature +10 C in the data, forecasts +5 C too warm")
    args = parser.parse_args()

    result = run_once(fresh=not args.cached, log=not args.no_log, save=not args.no_save,
                      wait_state=args.wait_state,
                      api_key="wrong_key_on_purpose" if args.bad_key else None,
                      data_shift={"temperature_c": 10} if args.inject_drift else None,
                      model_shift={"temperature_c": 5} if args.inject_drift else None)
    print_summary(result)