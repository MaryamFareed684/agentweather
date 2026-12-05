"""Drift Agent (rule-based code, no LLM).

Part 1: DATA drift. The last 7 days of live features are compared with the 28 days before
(the 'recent weeks' reference), using the KS distance. Thresholds come from a calibration
on 53 normal weeks (src/drift_calibration.py): 95th percentile + 0.05, rounded, minimum 0.20.
PSI is calculated for information only: with hourly data it is above 0.2 in most normal weeks.

Run alone:  python src/agents/drift_agent.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import pandas as pd
from scipy.stats import ks_2samp
import json

from data_loader import load_all
from logging_utils import get_fs, log_drift, now_utc
from registry import get_model_registry
from training_pipeline import get_current_model, model_name

# One main feature per metric: the metric's own current value. Threshold = KS distance.
KS_THRESHOLDS = {
    "us_aqi": 0.75,
    "temperature_c": 0.55,
    "humidity_pct": 0.55,
    "uv_index": 0.20,
    "precipitation_mm": 0.25,
    "wind_speed_ms": 0.30,
}
DRIFT_FEATURES = list(KS_THRESHOLDS)

LIVE_DAYS = 7
REFERENCE_DAYS = 28


def psi(reference: np.ndarray, live: np.ndarray, bins: int = 10) -> float:
    """Population Stability Index. Bins come from the reference deciles."""
    edges = np.unique(np.quantile(reference, np.linspace(0, 1, bins + 1)))
    if len(edges) < 3:
        return 0.0
    edges[0], edges[-1] = -np.inf, np.inf
    r = np.histogram(reference, edges)[0] / len(reference)
    l = np.histogram(live, edges)[0] / len(live)
    r, l = np.clip(r, 1e-4, None), np.clip(l, 1e-4, None)
    return float(np.sum((l - r) * np.log(l / r)))


def data_drift_scores(df: pd.DataFrame, shift: dict | None = None) -> list:
    """Scores for the last 7 days against the 28 days before them.

    shift: optional {column: amount} added to the live rows (injected drift test).
    """
    df = df.copy()
    df["time"] = pd.to_datetime(df["time"], utc=True)
    end = df["time"].max()
    live = df[df["time"] > end - pd.Timedelta(days=LIVE_DAYS)].copy()
    ref = df[(df["time"] > end - pd.Timedelta(days=LIVE_DAYS + REFERENCE_DAYS))
             & (df["time"] <= end - pd.Timedelta(days=LIVE_DAYS))]
    for column, amount in (shift or {}).items():
        live[column] = live[column] + amount

    scores = []
    for feature in DRIFT_FEATURES:
        r, l = ref[feature].dropna().to_numpy(), live[feature].dropna().to_numpy()
        ks = float(ks_2samp(l, r).statistic)
        scores.append({
            "metric": feature, "drift_type": "data", "score": ks,
            "threshold": KS_THRESHOLDS[feature], "drifted": ks >= KS_THRESHOLDS[feature],
            "psi": psi(r, l), "live_mean": float(l.mean()), "ref_mean": float(r.mean()),
        })
    return scores


def show(title: str, scores: list) -> None:
    print(f"\n{title}")
    print(f"  {'feature':18} {'KS':>6} {'limit':>6} {'PSI':>6} {'live mean':>10} {'ref mean':>9}  result")
    for s in scores:
        print(f"  {s['metric']:18} {s['score']:6.2f} {s['threshold']:6.2f} {s['psi']:6.2f} "
              f"{s['live_mean']:10.2f} {s['ref_mean']:9.2f}  {'DRIFT' if s['drifted'] else 'ok'}")


# ---------------- MODEL drift ----------------
MODEL_RATIO = 1.5            # recent RMSE / validation RMSE
MODEL_DAYS = 7               # recent window
MODEL_MIN_ROWS = 24          # at least one day of graded forecasts
# the recent RMSE must also be at least this much higher (protects small numbers like rain)
MIN_ABS_INCREASE = {"us_aqi": 5.0, "temperature_c": 0.5, "humidity_pct": 2.0,
                    "uv_index": 0.1, "precipitation_mm": 0.1, "wind_speed_ms": 0.2}
MODEL_METRICS = list(MIN_ABS_INCREASE)


def load_ledger() -> pd.DataFrame:
    ledger = get_fs().get_feature_group("forecast_ledger", version=1).read()
    ledger["forecast_for"] = pd.to_datetime(ledger["forecast_for"], utc=True)
    ledger["run_time"] = pd.to_datetime(ledger["run_time"], utc=True)
    return ledger


def validation_scores() -> dict:
    """The usual error of each current model: {metric: (validation RMSE, version)}."""
    mr = get_model_registry()
    out = {}
    for metric in MODEL_METRICS:
        entry = get_current_model(mr, model_name(metric))
        out[metric] = (float(entry.training_metrics["rmse"]), int(entry.version))
    return out


def model_drift_scores(df: pd.DataFrame, ledger: pd.DataFrame, validation: dict,
                       shift: dict | None = None) -> list:
    """Grade the forecasts of the last 7 days against the real values.

    shift: optional {metric: amount} added to the forecasts (injected model drift test).
    """
    actual = df.copy()
    actual["time"] = pd.to_datetime(actual["time"], utc=True)
    end = actual["time"].max()
    ledger = ledger[(ledger["forecast_for"].dt.minute == 0)             # no fake test rows
                    & (ledger["forecast_for"] <= end)                    # the real value exists
                    & (ledger["forecast_for"] > end - pd.Timedelta(days=MODEL_DAYS))]

    results = []
    for metric in MODEL_METRICS:
        val_rmse, version = validation[metric]
        rows = ledger[(ledger["metric"] == metric) & (ledger["model_version"] == version)]
        rows = rows.sort_values("run_time").drop_duplicates("forecast_for", keep="last")
        graded = rows.merge(
            actual[["time", metric]].rename(columns={"time": "forecast_for", metric: "actual"}),
            on="forecast_for")
        n = len(graded)
        result = {"metric": metric, "drift_type": "model", "threshold": MODEL_RATIO,
                  "val_rmse": val_rmse, "n": n, "recent_rmse": float("nan"),
                  "score": float("nan"), "drifted": False}
        if n >= MODEL_MIN_ROWS:
            error = graded["forecast_value"] + (shift or {}).get(metric, 0.0) - graded["actual"]
            recent = float(np.sqrt((error ** 2).mean()))
            result.update(recent_rmse=recent, score=recent / val_rmse,
                          drifted=bool(recent / val_rmse >= MODEL_RATIO
                                       and recent - val_rmse >= MIN_ABS_INCREASE[metric]))
        results.append(result)
    return results


def show_model(title: str, results: list) -> None:
    print(f"\n{title}")
    print(f"  {'metric':18} {'graded':>6} {'recent RMSE':>12} {'usual RMSE':>11} {'ratio':>6} {'limit':>6}  result")
    for r in results:
        if r["n"] < MODEL_MIN_ROWS:
            print(f"  {r['metric']:18} {r['n']:6d} {'-':>12} {r['val_rmse']:11.3f} {'-':>6} {r['threshold']:6.1f}  "
                  f"not enough graded forecasts yet")
        else:
            print(f"  {r['metric']:18} {r['n']:6d} {r['recent_rmse']:12.3f} {r['val_rmse']:11.3f} "
                  f"{r['score']:6.2f} {r['threshold']:6.1f}  {'DRIFT' if r['drifted'] else 'ok'}")

# ---------------- THE AGENT ----------------
ROOT = Path(__file__).resolve().parents[2]
COOLDOWN_HOURS = 24


def _clean(e: dict) -> dict:
    return {"metric": e["metric"], "drift_type": e["drift_type"],
            "score": round(float(e["score"]), 3), "threshold": e["threshold"]}


def drift_agent(state: dict, data_shift: dict | None = None, model_shift: dict | None = None,
                log: bool = True) -> dict:
    """Check data drift and model drift, write the drift log, and decide the actions."""
    df = state.get("features")
    if df is None:
        df = load_all(use_cache=False)
    run_time = pd.Timestamp(state.get("run_time") or now_utc())

    scores = data_drift_scores(df, shift=data_shift)
    try:
        scores += model_drift_scores(df, load_ledger(), validation_scores(), shift=model_shift)
    except Exception as e:     # data drift still works if the model check fails
        print(f"  WARNING: model drift could not be checked: {type(e).__name__}: {str(e)[:150]}")
    scores = [s for s in scores if np.isfinite(s["score"])]
    events = [s for s in scores if s["drifted"]]

    last = state.get("last_train_request_time")
    in_cooldown = bool(last) and (run_time - pd.Timestamp(last)) < pd.Timedelta(hours=COOLDOWN_HOURS)
    request = bool(events) and not in_cooldown
    if not events:
        action = "none"
    elif request:
        action = "team alert + training requested"
    else:
        action = f"logged only (cooldown, last request {last})"

    if log:
        log_drift([{"metric": s["metric"], "drift_type": s["drift_type"], "score": s["score"],
                    "threshold": s["threshold"], "action_taken": action if s["drifted"] else "none"}
                   for s in scores])

    # files that the GitHub workflow reads (Day 6)
    out_dir = ROOT / "data"
    out_dir.mkdir(exist_ok=True)
    (out_dir / "drift_result.json").write_text(
        json.dumps({"request_training": request, "events": [_clean(e) for e in events]}, indent=2))
    alert_file = out_dir / "drift_alert.md"
    if request:
        lines = ["# AgentWeather drift alert", "", f"Time (UTC): {run_time}", "",
                 "| Type | Metric | Score | Limit |", "|---|---|---|---|"]
        lines += [f"| {e['drift_type']} | {e['metric']} | {e['score']:.2f} | {e['threshold']} |" for e in events]
        lines += ["", f"Action: training requested (cooldown {COOLDOWN_HOURS} hours)."]
        alert_file.write_text("\n".join(lines))
    elif alert_file.exists():
        alert_file.unlink()

    return dict(drift_results=[_clean(e) for e in events], request_training=request,
                last_train_request_time=str(run_time) if request else last)

# ---------------- THE AGENT ----------------
ROOT = Path(__file__).resolve().parents[2]
COOLDOWN_HOURS = 24


def _clean(e: dict) -> dict:
    return {"metric": e["metric"], "drift_type": e["drift_type"],
            "score": round(float(e["score"]), 3), "threshold": e["threshold"]}


def drift_agent(state: dict, data_shift: dict | None = None, model_shift: dict | None = None,
                log: bool = True) -> dict:
    """Check data drift and model drift, write the drift log, and decide the actions."""
    df = state.get("features")
    if df is None:
        df = load_all(use_cache=False)
    run_time = pd.Timestamp(state.get("run_time") or now_utc())

    scores = data_drift_scores(df, shift=data_shift)
    try:
        scores += model_drift_scores(df, load_ledger(), validation_scores(), shift=model_shift)
    except Exception as e:     # data drift still works if the model check fails
        print(f"  WARNING: model drift could not be checked: {type(e).__name__}: {str(e)[:150]}")
    scores = [s for s in scores if np.isfinite(s["score"])]
    events = [s for s in scores if s["drifted"]]

    last = state.get("last_train_request_time")
    in_cooldown = bool(last) and (run_time - pd.Timestamp(last)) < pd.Timedelta(hours=COOLDOWN_HOURS)
    request = bool(events) and not in_cooldown
    if not events:
        action = "none"
    elif request:
        action = "team alert + training requested"
    else:
        action = f"logged only (cooldown, last request {last})"

    if log:
        log_drift([{"metric": s["metric"], "drift_type": s["drift_type"], "score": s["score"],
                    "threshold": s["threshold"], "action_taken": action if s["drifted"] else "none"}
                   for s in scores])

    # files that the GitHub workflow reads (Day 6)
    out_dir = ROOT / "data"
    out_dir.mkdir(exist_ok=True)
    (out_dir / "drift_result.json").write_text(
        json.dumps({"request_training": request, "events": [_clean(e) for e in events]}, indent=2))
    alert_file = out_dir / "drift_alert.md"
    if request:
        lines = ["# AgentWeather drift alert", "", f"Time (UTC): {run_time}", "",
                 "| Type | Metric | Score | Limit |", "|---|---|---|---|"]
        lines += [f"| {e['drift_type']} | {e['metric']} | {e['score']:.2f} | {e['threshold']} |" for e in events]
        lines += ["", f"Action: training requested (cooldown {COOLDOWN_HOURS} hours)."]
        alert_file.write_text("\n".join(lines))
    elif alert_file.exists():
        alert_file.unlink()

    return dict(drift_results=[_clean(e) for e in events], request_training=request,
                last_train_request_time=str(run_time) if request else last)
            
if __name__ == "__main__":
    data = load_all(use_cache=False)
    show("DATA DRIFT, real data: last 7 days against the 28 days before", data_drift_scores(data))
    show("DATA DRIFT, injected: temperature +10 C", data_drift_scores(data, shift={"temperature_c": 10}))

    ledger = load_ledger()
    validation = validation_scores()
    print(f"\nLedger rows: {len(ledger)}")
    show_model("MODEL DRIFT, real forecasts", model_drift_scores(data, ledger, validation))
    show_model("MODEL DRIFT, injected: temperature forecasts +5 C too high, AQI +60 too high",
               model_drift_scores(data, ledger, validation, shift={"temperature_c": 5, "us_aqi": 60}))