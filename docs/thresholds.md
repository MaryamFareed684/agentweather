# Hazard thresholds

These levels are used by the Week 4 alert rules. The AQI and UV ranges are
standard scales. The temperature, wind, rain and humidity levels are
**working values chosen by us for Peshawar**. They are not official rules and
can be tuned in Week 4.

## AQI (US EPA scale)

Source: AirNow, "AQI Basics" (https://www.airnow.gov/aqi/aqi-basics/)

| AQI | Category |
|-----|----------|
| 0-50 | Good |
| 51-100 | Moderate |
| 101-150 | Unhealthy for sensitive groups |
| 151-200 | Unhealthy |
| 201-300 | Very unhealthy |
| 301+ | Hazardous |

Alert rule idea: warn at 151 or more (Unhealthy for everyone).
Note: our AQI comes from the Open-Meteo model, so it can differ from a real station.

## UV index (WHO scale)

| UV index | Category |
|----------|----------|
| 0-2 | Low |
| 3-5 | Moderate |
| 6-7 | High |
| 8-10 | Very high |
| 11+ | Extreme |

Alert rule idea: warn at 8 or more.
Source: WHO UV index; EPA UV index scale (https://www.epa.gov/sunsafety/uv-index-scale-1)

## Working levels for Peshawar (our own choices)

| Weather | Caution | Danger | Why |
|---------|---------|--------|-----|
| Temperature (hot) | 38 C or more | 42 C or more | A Dawn report on a PMD heatwave warning expected 41-46 C maximums in Peshawar (https://www.dawn.com/news/2005663). No official fixed rule was found. |
| Temperature (cold) | 5 C or less | 0 C or less | Cold nights in winter. In our data the lowest hour is 0.9 C. |
| Wind speed (10 m, hourly) | 4 m/s or more | 5.5 m/s or more | Data-based: the top 1% and top 0.1% of hours in our data (99th percentile 3.74 m/s, 99.9th 5.55 m/s). Strong winds of 8 m/s or more never happened in this model data. Gusts are not included. |
| Rain (per hour) | more than 4 mm/h | more than 8 mm/h | Common heavy / violent rain-rate bands. Rain probability above 0.1 mm is our "rain" label. |
| Humidity | 90% or more (muggy) | 20% or less (very dry) | Comfort levels. Most useful together with temperature. |

## Notes

- Wind direction has no hazard level. Only wind speed does.
- Our model data is hourly. Short heavy bursts and gusts can be missed.

## How often each level happened in our data

Period: 2025-11-01 to 2026-11-28 (9414 hours, Open-Meteo model data).

| Level | Hours | Share |
|-------|-------|-------|
| AQI 101-150 | - | 48.6% |
| AQI 151+ (Unhealthy or worse) | - | 19.3% |
| UV 8+ (Very high or Extreme) | - | 3.8% |
| Temperature >= 38 C | 281 | 3.0% |
| Temperature >= 42 C | 38 | 0.4% |
| Temperature <= 5 C | 126 | 1.3% |
| Wind >= 8 m/s | 0 | 0% |
| Rain > 4 mm/h | 23 | 0.2% |
| Rain > 8 mm/h | 3 | 0.03% |
| Humidity >= 90% | 932 | 9.9% |
| Humidity <= 20% | 197 | 2.1% |

What this means for the Week 4 alerts:
- AQI 151+ happens about 1 hour in 5, so an hourly alert would be too noisy.
  Alert once per day or when the forecast crosses the level.
- The wind level of 8 m/s never happened (0 hours). The hourly model wind is
  smooth and has no gusts. We lowered the wind levels to 4 and 5.5 m/s, which
  are the top 1% and top 0.1% of hours.
- Rain above 8 mm/h is extremely rare (3 hours). A rain alert should use the
  rain probability as well.