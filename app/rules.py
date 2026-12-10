"""Hazard levels for the dashboard.
Caution and Danger are the same limits as the Alert Agent (docs/thresholds.md).
Watch is a softer level that only the dashboard uses: worth knowing, not an alert."""
import math

LEVEL_NAMES = ["Clear", "Watch", "Caution", "Danger"]


def level_aqi(v):
    return 3 if v >= 201 else 2 if v >= 151 else 1 if v >= 101 else 0


def level_uv(v):
    return 3 if v >= 11 else 2 if v >= 8 else 1 if v >= 6 else 0


def level_temp(t):
    if t >= 42 or t <= 0:
        return 3
    if t >= 38 or t <= 5:
        return 2
    if t >= 32 or t <= 10:
        return 1
    return 0


def level_wind(w):
    return 3 if w >= 5.5 else 2 if w >= 4 else 1 if w >= 3 else 0


def level_rain(p):
    return 3 if p >= 0.8 else 2 if p >= 0.5 else 1 if p >= 0.3 else 0


ROWS = [
    ("Air quality", "us_aqi", level_aqi),
    ("Temperature", "temperature_c", level_temp),
    ("UV", "uv_index", level_uv),
    ("Wind", "wind_speed_ms", level_wind),
    ("Rain", "rain_probability", level_rain),
]


def sun_times(date, lat=34.01, lon=71.58, tz=5):
    """Approximate sunrise and sunset as local decimal hours."""
    n = date.timetuple().tm_yday
    decl = math.radians(-23.44 * math.cos(math.radians(360 / 365 * (n + 10))))
    la = math.radians(lat)
    cosh = (math.sin(math.radians(-0.833)) - math.sin(la) * math.sin(decl)) / (math.cos(la) * math.cos(decl))
    half = math.degrees(math.acos(max(-1, min(1, cosh)))) / 15
    b = math.radians(360 / 365 * (n - 81))
    eot = 9.87 * math.sin(2 * b) - 7.53 * math.cos(b) - 1.5 * math.sin(b)
    noon = 12 - (lon - 15 * tz) / 15 - eot / 60
    return noon - half, noon + half
