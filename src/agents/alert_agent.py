"""Alert Agent. Fixed rules decide IF there is a hazard, the LLM only writes the words,
and a template is the fallback so an alert is always produced.

Run alone:
    python src/agents/alert_agent.py --fake              # fake hazards, real LLM call
    python src/agents/alert_agent.py --fake --bad-key    # wrong key: the fallback must be used
    python src/agents/alert_agent.py --real              # the latest real forecast from Hopsworks
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import argparse
import json
import re

import numpy as np
import pandas as pd

from agents.alert_rules import alert_keys, find_hazards
from agents.llm_client import call_llm

AUDIENCES = ["general_public", "sensitive_groups", "outdoor_workers"]
LOCAL_OFFSET_HOURS = 5      # Peshawar is UTC+5

UNIT_TEXT = {"": "", "C": " C", "%": "%", "m/s": " m/s", "mm/h": " mm/h"}

# Fallback advice (written by us). Used when the LLM fails.
ADVICE = {
    "aqi_high": dict(
        general_public="Limit long outdoor activity and keep windows closed.",
        sensitive_groups="Stay indoors, avoid exercise outside and keep your medicines close.",
        outdoor_workers="Wear a dust mask and take breaks indoors."),
    "uv_high": dict(
        general_public="Use sunscreen, a hat and sunglasses, and avoid the midday sun.",
        sensitive_groups="Keep children and older people in the shade.",
        outdoor_workers="Cover your skin, drink water and rest in the shade."),
    "heat": dict(
        general_public="Drink plenty of water and avoid going out in the hottest hours.",
        sensitive_groups="Children, older people and people with heart problems should stay in a cool place.",
        outdoor_workers="Take breaks in the shade, drink water often and reduce heavy work at midday."),
    "cold": dict(
        general_public="Dress warmly in layers.",
        sensitive_groups="Keep children and older people warm indoors and check on them.",
        outdoor_workers="Wear warm clothes and gloves and take warm breaks."),
    "wind": dict(
        general_public="Secure loose objects and take care on the road.",
        sensitive_groups="People with breathing problems should avoid dusty places.",
        outdoor_workers="Take care with ladders, scaffolds and loose materials."),
    "rain_chance": dict(
        general_public="Carry an umbrella and allow extra travel time.",
        sensitive_groups="Take care on wet roads and floors.",
        outdoor_workers="Protect tools and materials and avoid work at height in wet conditions."),
    "heavy_rain": dict(
        general_public="Avoid low-lying roads and flooded streets.",
        sensitive_groups="Stay indoors and keep away from flooded areas.",
        outdoor_workers="Stop outdoor work near drains and low areas."),
    "dry_air": dict(
        general_public="Drink water and keep your skin moisturised.",
        sensitive_groups="People with asthma or dry eyes may feel worse. Keep indoor air comfortable.",
        outdoor_workers="Drink water regularly."),
    "muggy": dict(
        general_public="It will feel sticky. Drink water and rest often.",
        sensitive_groups="Children and older people should stay in cooler rooms.",
        outdoor_workers="Take more breaks and drink water."),
}


def fmt_local(timestamp) -> str:
    """UTC time -> Peshawar local time text, for example 'Sat 14:00'."""
    t = pd.Timestamp(timestamp)
    if t.tzinfo is not None:
        t = t.tz_convert("UTC").tz_localize(None)
    return (t + pd.Timedelta(hours=LOCAL_OFFSET_HOURS)).strftime("%a %H:%M")


def fact_line(h: dict) -> str:
    """One hazard as a plain sentence with the exact numbers."""
    if h["kind"] == "rain_chance":
        value = f"{round(h['value'] * 100)}%"
    elif h["kind"] == "aqi_high":
        value = f"{h['value']:.0f}"
    else:
        value = f"{round(h['value'], 1):g}{UNIT_TEXT[h['unit']]}"
    return (f"{h['level'].capitalize()}: {h['label']} up to {value} around {fmt_local(h['peak_time'])}, "
            f"in {h['hours']} of the next 24 hours (between {fmt_local(h['start'])} and {fmt_local(h['end'])})")


def numbers_in(text: str) -> set:
    return set(re.findall(r"\d+(?:\.\d+)?", text))


def make_validator(facts_text: str):
    """Check the LLM answer: valid JSON, all three messages, no invented numbers."""
    allowed = numbers_in(facts_text) | {"24"}

    def check(text: str) -> None:
        try:
            data = json.loads(text)
        except Exception:
            raise ValueError("invalid output: not JSON")
        for key in AUDIENCES:
            if not isinstance(data.get(key), str) or not data[key].strip():
                raise ValueError(f"invalid output: missing '{key}'")
        extra = numbers_in(" ".join(data[k] for k in AUDIENCES)) - allowed
        if extra:
            raise ValueError(f"invalid output: invented numbers {sorted(extra)}")

    return check


def fallback_messages(hazards: list) -> dict:
    """Template messages with the numbers filled in (no LLM)."""
    messages = {}
    for audience in AUDIENCES:
        parts = [f"{fact_line(h)}. {ADVICE[h['kind']][audience]}" for h in hazards[:3]]
        messages[audience] = " ".join(parts)
    return messages


def build_prompt(facts: str) -> str:
    return (
        "Hazards forecast for Peshawar in the next 24 hours (all times are Peshawar local time):\n"
        f"{facts}\n\n"
        "Write three short alert messages: for the general public, for sensitive groups "
        "(children, older people, people with heart or breathing problems), and for outdoor workers.\n"
        "Rules: use ONLY the numbers and times written above, add no other numbers, "
        "use simple words, 1 or 2 sentences and at most 40 words per message.\n"
        'Return ONLY JSON with exactly these keys: "general_public", "sensitive_groups", "outdoor_workers".'
    )


def alert_agent(state: dict, api_key: str | None = None) -> dict:
    """In: state with 'forecast' (and optionally 'last_alert_keys', 'alerts' from the last run).
    Out: dict of new state fields."""
    hazards = find_hazards(state["forecast"])
    keys = alert_keys(hazards)

    if not hazards:
        return dict(hazards=[], alert_keys=[], alert_is_new=False, alerts={}, alert_source="none", llm_error="")

    if keys == state.get("last_alert_keys", []):
        # Same hazards as last run: do not repeat the alert and do not call the LLM.
        return dict(hazards=hazards, alert_keys=keys, alert_is_new=False,
                    alerts=state.get("alerts", {}), alert_source="unchanged", llm_error="")

    facts = "\n".join("- " + fact_line(h) for h in hazards)
    result = call_llm(build_prompt(facts), agent="alert_agent", json_mode=True,
                      api_key=api_key, validator=make_validator(facts))
    if result["status"] == "ok":
        alerts, source = json.loads(result["text"]), "llm"
    else:
        alerts, source = fallback_messages(hazards), "fallback"
    return dict(hazards=hazards, alert_keys=keys, alert_is_new=True, alerts=alerts,
                alert_source=source, llm_error=result["error"])


def _fake_forecast() -> pd.DataFrame:
    times = pd.date_range("2026-12-05 00:00", periods=24, freq="h")
    return pd.DataFrame({
        "forecast_for": times,
        "us_aqi": np.r_[np.full(8, 120.0), np.full(2, 140.0), np.linspace(180, 230, 6), np.full(8, 140.0)],
        "uv_index": np.full(24, 3.0),
        "temperature_c": np.r_[np.full(10, 35.0), [43.0, 43.0], np.full(12, 36.0)],
        "wind_speed_ms": np.full(24, 1.0),
        "rain_probability": np.r_[np.full(22, 0.05), [0.85, 0.9]],
        "precipitation_mm": np.full(24, 0.1),
        "humidity_pct": np.full(24, 40.0),
    })


def _real_forecast() -> pd.DataFrame:
    from logging_utils import get_fs
    df = get_fs().get_feature_group("weather_forecast", version=2).read()
    df = df.sort_values("forecast_for").tail(24).reset_index(drop=True)
    df["forecast_for"] = pd.to_datetime(df["forecast_for"], utc=True).dt.tz_localize(None)
    return df


def _show(result: dict) -> None:
    print("  alert_is_new :", result["alert_is_new"])
    print("  alert_source :", result["alert_source"])
    if result["llm_error"]:
        print("  llm_error    :", result["llm_error"][:160])
    for h in result["hazards"]:
        print("  HAZARD       :", fact_line(h))
    for audience, text in result["alerts"].items():
        print(f"  [{audience}] {text}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--fake", action="store_true")
    parser.add_argument("--real", action="store_true")
    parser.add_argument("--bad-key", action="store_true", help="use a wrong API key on purpose")
    args = parser.parse_args()

    forecast = _real_forecast() if args.real else _fake_forecast()
    key = "wrong_key_on_purpose" if args.bad_key else None

    print("RUN 1")
    state = {"forecast": forecast}
    first = alert_agent(state, api_key=key)
    _show(first)

    print("\nRUN 2 (same forecast, the last alert keys are known -> must NOT repeat the alert)")
    state2 = {"forecast": forecast, "last_alert_keys": first["alert_keys"], "alerts": first["alerts"]}
    _show(alert_agent(state2, api_key=key))