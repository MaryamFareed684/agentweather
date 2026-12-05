"""Alert rules (fixed rules, NO LLM).

Reads the 24-hour forecast and returns a list of hazards. The thresholds come from
docs/thresholds.md. The LLM is only asked later to WRITE the message from these facts.

One hazard per type and per run: for example "AQI is unhealthy for 5 hours, peak 212".
"""
import pandas as pd

# direction 'high': hazard when value >= level.   'low': hazard when value <= level.
# danger=None means this rule has only a caution level.
# requires: another column must also be at least this high (used for 'muggy').
RULES = [
    dict(kind="aqi_high", metric="us_aqi", direction="high", caution=151, danger=201,
         label="Air quality (AQI)", unit=""),
    dict(kind="uv_high", metric="uv_index", direction="high", caution=8, danger=11,
         label="UV index", unit=""),
    dict(kind="heat", metric="temperature_c", direction="high", caution=38, danger=42,
         label="Heat", unit="C"),
    dict(kind="cold", metric="temperature_c", direction="low", caution=5, danger=0,
         label="Cold", unit="C"),
    dict(kind="wind", metric="wind_speed_ms", direction="high", caution=4, danger=5.5,
         label="Wind speed", unit="m/s"),
    # Rain: the rain probability model decides. The flat mm forecast is only an extra.
    dict(kind="rain_chance", metric="rain_probability", direction="high", caution=0.5, danger=0.8,
         label="Chance of rain", unit=""),
    dict(kind="heavy_rain", metric="precipitation_mm", direction="high", caution=4, danger=8,
         label="Heavy rain", unit="mm/h"),
    dict(kind="dry_air", metric="humidity_pct", direction="low", caution=20, danger=None,
         label="Very dry air", unit="%"),
    # Humidity 90% alone happens ~10% of hours (noise). Only warn when it is also hot.
    dict(kind="muggy", metric="humidity_pct", direction="high", caution=90, danger=None,
         label="Muggy air", unit="%", requires=("temperature_c", 30)),
]


def _level(value, rule):
    """'danger', 'caution' or None for one value."""
    if pd.isna(value):
        return None
    if rule["direction"] == "high":
        if rule["danger"] is not None and value >= rule["danger"]:
            return "danger"
        return "caution" if value >= rule["caution"] else None
    if rule["danger"] is not None and value <= rule["danger"]:
        return "danger"
    return "caution" if value <= rule["caution"] else None


def find_hazards(forecast: pd.DataFrame) -> list:
    """forecast: table with 'forecast_for' and one column per metric (24 rows).

    Out: list of hazards, most serious first. Each hazard is a dict:
    kind, metric, label, level, value (the peak), unit, threshold, peak_time,
    start, end, hours.
    """
    hazards = []
    for rule in RULES:
        if rule["metric"] not in forecast.columns:
            continue
        levels = forecast[rule["metric"]].apply(lambda v: _level(v, rule))
        if "requires" in rule:
            col, minimum = rule["requires"]
            levels = levels.where(forecast[col] >= minimum)
        hit = levels.notna()
        if not hit.any():
            continue

        level = "danger" if (levels == "danger").any() else "caution"
        rows = forecast[levels == level]
        values = rows[rule["metric"]]
        peak_index = values.idxmax() if rule["direction"] == "high" else values.idxmin()
        hazards.append({
            "kind": rule["kind"],
            "metric": rule["metric"],
            "label": rule["label"],
            "level": level,
            "value": round(float(forecast.loc[peak_index, rule["metric"]]), 2),
            "unit": rule["unit"],
            "threshold": rule[level],
            "peak_time": str(forecast.loc[peak_index, "forecast_for"]),
            "start": str(forecast.loc[hit, "forecast_for"].min()),
            "end": str(forecast.loc[hit, "forecast_for"].max()),
            "hours": int(hit.sum()),
        })
    hazards.sort(key=lambda h: 0 if h["level"] == "danger" else 1)
    return hazards


def alert_keys(hazards: list) -> list:
    """Short keys such as 'aqi_high:danger'. Used to see if an alert is NEW."""
    return sorted(f"{h['kind']}:{h['level']}" for h in hazards)


if __name__ == "__main__":
    import numpy as np

    times = pd.date_range("2026-12-05 00:00", periods=24, freq="h")
    fake = pd.DataFrame({
        "forecast_for": times,
        "us_aqi": np.r_[np.full(8, 120.0), np.full(2, 140.0), np.linspace(180, 230, 6), np.full(8, 140.0)],
        "uv_index": np.full(24, 3.0),
        "temperature_c": np.r_[np.full(10, 35.0), [43.0, 43.0], np.full(12, 36.0)],
        "wind_speed_ms": np.r_[np.full(20, 1.0), np.full(4, 4.2)],
        "rain_probability": np.r_[np.full(22, 0.05), [0.85, 0.9]],
        "precipitation_mm": np.full(24, 0.1),
        "humidity_pct": np.full(24, 95.0),
    })
    print("TEST 1: fake forecast with hazards")
    for h in find_hazards(fake):
        print(f"  {h['level'].upper():7} {h['label']}: peak {h['value']}{h['unit']} at {h['peak_time']}, "
              f"{h['hours']} h ({h['start']} to {h['end']})")
    print("  keys:", alert_keys(find_hazards(fake)))

    calm = fake.copy()
    calm["us_aqi"], calm["temperature_c"] = 90.0, 25.0
    calm["wind_speed_ms"], calm["rain_probability"] = 1.0, 0.05
    print("\nTEST 2: calm forecast (humidity 95%, but cool) ->", alert_keys(find_hazards(calm)))