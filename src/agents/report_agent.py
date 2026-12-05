"""Weather Report Agent. Python computes the facts, the LLM writes a news-style report,
a template is the fallback.

Run alone:
    python src/agents/report_agent.py --fake
    python src/agents/report_agent.py --real
    python src/agents/report_agent.py --real --bad-key     # fallback test
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import argparse
import json

import pandas as pd

from agents.alert_agent import (ADVICE, _fake_forecast, _real_forecast, fact_line, fmt_local,
                                numbers_in)
from agents.alert_rules import find_hazards
from agents.llm_client import call_llm
from logging_utils import now_utc

REPORT_KEYS = ["headline", "summary", "what_to_expect", "advice"]


def aqi_category(v: float) -> str:
    for limit, name in [(50, "Good"), (100, "Moderate"), (150, "Unhealthy for sensitive groups"),
                        (200, "Unhealthy"), (300, "Very unhealthy")]:
        if v <= limit:
            return name
    return "Hazardous"


def uv_category(v: float) -> str:
    for limit, name in [(2, "Low"), (5, "Moderate"), (7, "High"), (10, "Very high")]:
        if v <= limit:
            return name
    return "Extreme"


def forecast_facts(fc: pd.DataFrame, hazards: list) -> dict:
    """Numbers for the report, calculated in Python (never by the LLM)."""
    def peak(col, largest=True):
        i = fc[col].idxmax() if largest else fc[col].idxmin()
        return float(fc.loc[i, col]), fmt_local(fc.loc[i, "forecast_for"])

    t_min, t_min_at = peak("temperature_c", False)
    t_max, t_max_at = peak("temperature_c")
    a_max, a_max_at = peak("us_aqi")
    uv_max, uv_max_at = peak("uv_index")
    rain_max, rain_at = peak("rain_probability")
    w_max, w_at = peak("wind_speed_ms")
    return dict(
        start=fmt_local(fc["forecast_for"].min()), end=fmt_local(fc["forecast_for"].max()),
        t_min=t_min, t_min_at=t_min_at, t_max=t_max, t_max_at=t_max_at,
        h_min=float(fc["humidity_pct"].min()), h_max=float(fc["humidity_pct"].max()),
        a_min=float(fc["us_aqi"].min()), a_max=a_max, a_max_at=a_max_at,
        uv_max=uv_max, uv_max_at=uv_max_at, rain_max=rain_max, rain_at=rain_at,
        w_mean=float(fc["wind_speed_ms"].mean()), w_max=w_max, w_at=w_at,
        alerts=[fact_line(h) for h in hazards],
    )


def facts_text(f: dict) -> str:
    lines = [
        f"- Period: {f['start']} to {f['end']} (Peshawar local time)",
        f"- Temperature: lowest {f['t_min']:.0f} C around {f['t_min_at']}, highest {f['t_max']:.0f} C around {f['t_max_at']}",
        f"- Humidity: between {f['h_min']:.0f}% and {f['h_max']:.0f}%",
        f"- Air quality (AQI): from {f['a_min']:.0f} to {f['a_max']:.0f} (highest around {f['a_max_at']}), "
        f"category at the highest: {aqi_category(f['a_max'])}",
        f"- UV index: highest {f['uv_max']:.1f} around {f['uv_max_at']} ({uv_category(f['uv_max'])})",
        f"- Wind: average {f['w_mean']:.1f} m/s, strongest {f['w_max']:.1f} m/s around {f['w_at']}",
        f"- Rain: highest chance {f['rain_max'] * 100:.0f}% around {f['rain_at']}",
    ]
    if f["alerts"]:
        lines.append("- Active alerts:")
        lines += [f"    * {a}" for a in f["alerts"]]
    else:
        lines.append("- Active alerts: none")
    return "\n".join(lines)


def build_prompt(facts: str) -> str:
    return (
        "Facts for the weather report for Peshawar (calculated by our system):\n"
        f"{facts}\n\n"
        "Write a short news-style weather report. Rules: use ONLY these facts. Copy numbers exactly "
        "as written, add no other numbers. Do not mention rain amounts in mm. Do not use the word "
        "'gust' (we only know the hourly wind speed). Simple words.\n"
        "Return ONLY JSON with exactly these keys: "
        '"headline" (at most 12 words), "summary" (2 sentences), "what_to_expect" (2 or 3 short sentences '
        'about air quality, UV, wind and rain), "advice" (1 or 2 sentences, matching the active alerts).'
    )


def make_validator(facts: str):
    allowed = numbers_in(facts) | {"24"}

    def check(text: str) -> None:
        try:
            data = json.loads(text)
        except Exception:
            raise ValueError("invalid output: not JSON")
        for key in REPORT_KEYS:
            if not isinstance(data.get(key), str) or not data[key].strip():
                raise ValueError(f"invalid output: missing '{key}'")
        extra = numbers_in(" ".join(data[k] for k in REPORT_KEYS)) - allowed
        if extra:
            raise ValueError(f"invalid output: invented numbers {sorted(extra)}")

    return check


def fallback_report(f: dict, hazards: list) -> dict:
    """Template report (no LLM)."""
    advice = (" ".join(ADVICE[h["kind"]]["general_public"] for h in hazards[:2])
              if hazards else "No special warnings. Normal outdoor activity is fine.")
    return {
        "headline": f"Peshawar next 24 hours: {f['t_min']:.0f} to {f['t_max']:.0f} C, "
                    f"air quality {aqi_category(f['a_max']).lower()}",
        "summary": f"Temperatures will range from {f['t_min']:.0f} C around {f['t_min_at']} to "
                   f"{f['t_max']:.0f} C around {f['t_max_at']}. Humidity will be between "
                   f"{f['h_min']:.0f}% and {f['h_max']:.0f}%.",
        "what_to_expect": f"Air quality will reach AQI {f['a_max']:.0f} ({aqi_category(f['a_max'])}) around "
                          f"{f['a_max_at']}. The UV index will peak at {f['uv_max']:.1f} around {f['uv_max_at']}. "
                          f"Wind will average {f['w_mean']:.1f} m/s. The highest chance of rain is "
                          f"{f['rain_max'] * 100:.0f}% around {f['rain_at']}.",
        "advice": advice,
    }


def report_agent(state: dict, api_key: str | None = None) -> dict:
    """In: state with 'forecast' and (optionally) 'hazards'. Out: dict of new state fields."""
    forecast = state["forecast"]
    hazards = state["hazards"] if "hazards" in state else find_hazards(forecast)
    f = forecast_facts(forecast, hazards)
    facts = facts_text(f)

    result = call_llm(build_prompt(facts), agent="report_agent", json_mode=True,
                      api_key=api_key, validator=make_validator(facts))
    if result["status"] == "ok":
        report, source = json.loads(result["text"]), "llm"
    else:
        report, source = fallback_report(f, hazards), "fallback"
    return dict(report=report, report_source=source, report_time=now_utc(), llm_error=result["error"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--fake", action="store_true")
    parser.add_argument("--real", action="store_true")
    parser.add_argument("--bad-key", action="store_true")
    args = parser.parse_args()

    forecast = _real_forecast() if args.real else _fake_forecast()
    key = "wrong_key_on_purpose" if args.bad_key else None
    print("FACTS GIVEN TO THE REPORT:")
    print(facts_text(forecast_facts(forecast, find_hazards(forecast))))

    out = report_agent({"forecast": forecast}, api_key=key)
    print("\nreport_source :", out["report_source"])
    if out["llm_error"]:
        print("llm_error     :", out["llm_error"][:160])
    for k in REPORT_KEYS:
        print(f"\n[{k}]\n{out['report'][k]}")