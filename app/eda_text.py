"""Plain-words sentences for the Data story tab. Every number comes from the tables, so text and charts always agree."""
import calendar

import pandas as pd


def _hour(h: int) -> str:
    return "noon" if h == 12 else f"{(h % 12) or 12} {'am' if h < 12 else 'pm'}"


def _day(iso: str) -> str:
    d = pd.Timestamp(iso)
    return f"{d.day} {d:%B %Y}"


def _n(x: float) -> str:
    """Two decimals with a proper minus sign."""
    return f"{x:.2f}".replace("-", "\u2212")


def _cv(corr: pd.DataFrame, a: str, b: str):
    return float(corr.loc[a, b]) if a in corr.index and b in corr.columns else None


def build(e: dict) -> dict:
    f, hp, mp, bands, corr, lag = e["facts"], e["hour_profile"], e["month_profile"], e["aqi_bands"], e["correlation"], e["lag24"]
    t: dict = {}
    t["intro"] = (f"This page uses {f['rows']:,} hourly readings for Peshawar, from {_day(f['first_day'])} to "
                  f"{_day(f['last_day'])}. " + ("Every hour is there, so nothing had to be filled in. "
                                                 if f["rows"] == f["hours_expected"] else "")
                  + "The values are model estimates from Open-Meteo, not readings from a weather station. "
                    "Times are Pakistan time.")

    lo, hi = hp.loc[hp["temperature_c"].idxmin()], hp.loc[hp["temperature_c"].idxmax()]
    t["rhythm"] = (f"It is coldest around {_hour(int(lo['hour']))} (about {lo['temperature_c']:.1f} °C on average) and "
                   f"warmest around {_hour(int(hi['hour']))} (about {hi['temperature_c']:.1f} °C). Humidity is the mirror image: "
                   f"{hp.loc[hp['temperature_c'].idxmin(), 'humidity_pct']:.0f} % early in the morning and "
                   f"{hp.loc[hp['temperature_c'].idxmax(), 'humidity_pct']:.0f} % at the warmest hour. "
                   f"UV is zero at night and peaks at {_hour(int(hp.loc[hp['uv_index'].idxmax(), 'hour']))}. "
                   "Dots mark the lowest and highest hour.")

    cold, hot = mp.loc[mp["temperature_c"].idxmin()], mp.loc[mp["temperature_c"].idxmax()]
    wet = ""
    if "rain_hours_pct" in mp:
        top = mp.nlargest(3, "rain_hours_pct").sort_values("month")["month"].astype(int).tolist()
        names = [calendar.month_name[m] for m in top]
        wet = (f" It rains in only {f['rain_hours_pct']:.1f} % of hours, and rain is most common in "
               f"{', '.join(names[:-1])} and {names[-1]}.")
    t["seasons"] = (f"The average temperature goes from {cold['temperature_c']:.0f} °C in {calendar.month_name[int(cold['month'])]} "
                    f"to {hot['temperature_c']:.0f} °C in {calendar.month_name[int(hot['month'])]}." + wet +
                    " Rain comes in short, heavy bursts, which makes it hard to forecast.")

    share = dict(zip(bands["band"], bands["share_pct"]))
    bad = sum(v for k, v in share.items() if k in ("Unhealthy", "Very unhealthy", "Hazardous"))
    sens = share.get("Unhealthy for sensitive groups", 0.0)
    aq_lo, aq_hi = hp.loc[hp["us_aqi"].idxmin()], hp.loc[hp["us_aqi"].idxmax()]
    t["air"] = (f"The average AQI is {f['aqi_mean']:.0f}. In {sens:.0f} % of hours it is unhealthy for sensitive groups, and in "
                f"{bad:.0f} % it is unhealthy for everyone or worse. Only {share.get('Good', 0):.1f} % of hours are good. "
                f"Through the day the average stays between {aq_lo['us_aqi']:.0f} and {aq_hi['us_aqi']:.0f}, "
                f"highest around {_hour(int(aq_hi['hour']))}. We do not know why.")

    parts = []
    c = _cv(corr, "temperature_c", "pressure_hpa")
    if c is not None:
        parts.append(f"Temperature and pressure move in opposite directions ({_n(c)}), mostly because of the seasons.")
    c = _cv(corr, "pm2_5", "pm10")
    if c is not None:
        parts.append(f"PM2.5 and PM10 rise and fall together ({c:.2f}).")
    c = _cv(corr, "us_aqi", "pm2_5")
    if c is not None:
        parts.append(f"The AQI agrees with PM2.5 only partly ({c:.2f}), because the AQI is built from several pollutants.")
    weather = [abs(_cv(corr, "us_aqi", w)) for w in ("temperature_c", "humidity_pct", "pressure_hpa", "wind_speed_ms", "uv_index")
               if _cv(corr, "us_aqi", w) is not None]
    if weather:
        parts.append(f"Its link with the weather columns is weak (at most {max(weather):.2f}), so an air quality forecast has to "
                     "lean on its own past.")
    t["together"] = " ".join(parts) + " A value near 1 or −1 is a strong link, and near 0 means no link."

    lagd = dict(zip(lag["metric"], lag["corr_24h"]))

    def g(k):
        return f"{lagd[k]:.2f}" if k in lagd else "n/a"
    t["yesterday"] = (f"Temperature ({g('temperature_c')}) and UV ({g('uv_index')}) are almost the same as 24 hours earlier, then humidity "
                      f"({g('humidity_pct')}) and air quality ({g('us_aqi')}). Wind speed ({g('wind_speed_ms')}) and rain "
                      f"({g('precipitation_mm')}) are not. So a model has little to add for temperature and UV, and the most to add for "
                      "rain and wind.")
    # Numbers from docs/eda_findings.md (finding 9 and 10): they come from the Week 2 notebook, not from these tables.
    t["baseline"] = ("The simplest forecast says “the next 24 hours will look like now”. These are its errors on the same data. "
                     "RMSE punishes big misses more than MAE does. A model is only useful if it beats these numbers.")
    return t
