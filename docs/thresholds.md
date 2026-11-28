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
| Wind speed (10 m, hourly) | 8 m/s or more | 14 m/s or more | Based on the Beaufort scale (fresh breeze / near gale). Gusts are stronger than this hourly average. |
| Rain (per hour) | more than 4 mm/h | more than 8 mm/h | Common heavy / violent rain-rate bands. Rain probability above 0.1 mm is our "rain" label. |
| Humidity | 90% or more (muggy) | 20% or less (very dry) | Comfort levels. Most useful together with temperature. |

## Notes

- Wind direction has no hazard level. Only wind speed does.
- Our model data is hourly. Short heavy bursts and gusts can be missed.