# EDA findings

Data: Open-Meteo model data for Peshawar, 9414 hourly rows,
2025-11-01 to 2026-11-28 (UTC). Daily-pattern times are in Pakistan time.

1. **No missing data.** All 9414 hours are present. No value was filled by
   imputation. The imputation rules stay as a safety net for live data and for
   future gaps, because model data has no holes but real stations do.

2. **Strong daily rhythm.** Temperature is lowest around 5-6 am (about 17.5 C)
   and highest in the afternoon. Humidity is the mirror image: about 79% early
   morning and about 40% mid-afternoon. UV is 0 at night and peaks at noon.

3. **Strong seasons.** Average temperature goes from about 9 C in January to
   about 33 C in June. UV peaks in June. Humidity is lowest in May and June
   (about 40%) and high again from August to October.

4. **Rain is rare and spiky.** It rains in only 5.6% of hours. The maximum is
   15.1 mm in one hour and a few days have more than 60 mm. Rain is more common
   in March-April and in July-August.

5. **Wind is calm.** The average is 1.08 m/s. 99.9% of hours are below
   5.6 m/s and the maximum is 7.74 m/s. Wind direction is a circle (359 and 1
   degrees are almost the same), so we use sine and cosine.

6. **Air quality is bad most of the year.** The average AQI is 118.75. 48.6%
   of hours are "Unhealthy for sensitive groups" and 19.3% are "Unhealthy" or
   worse. It is almost never "Good". AQI changes slowly and has little daily
   rhythm (flat at about 115, with a rise to about 135 around 6 pm; we do not
   know why).

7. **Which columns move together.** Temperature and pressure: -0.84 (mostly
   the season). Temperature and humidity: -0.52. PM2.5 and PM10: 0.89.
   AQI and PM2.5: only 0.46. AQI has almost no link with weather columns
   (about 0), so an AQI forecast must rely mostly on its own history.

8. **Yesterday predicts today well for some values.** Correlation with the
   value 24 hours earlier: temperature 0.98, UV 0.97, humidity 0.87, AQI 0.77,
   wind speed 0.33, rain 0.07.

9. **Naive baseline ("same as now") for the next 24 hours.**

   | Metric | RMSE | MAE |
   |--------|------|-----|
   | AQI | 19.78 | 14.84 |
   | Temperature (C) | 1.94 | 1.37 |
   | Humidity (%) | 10.74 | 7.60 |
   | UV index | 0.56 | 0.21 |
   | Precipitation (mm) | 0.59 | 0.12 |
   | Wind speed (m/s) | 0.92 | 0.63 |

   Wind direction: average error 60.4 degrees (random guessing is about 90).
   Rain yes/no: F1 0.23. For rain and wind speed the baseline is worse than
   always guessing the average.

10. **Rain is the hardest to predict.** Evidence: 24-hour correlation 0.07,
    baseline RMSE bigger than the spread of the data, F1 of only 0.23, and
    91.4% accuracy, which is lower than the 94.4% from always saying "no rain".
    Wind direction and wind speed are next. Temperature and UV are easy, so a
    model will only beat their baselines by a small amount.

Limits: the data is a model estimate, not a measurement from a station (the AQI
especially). We have one year, so each season is seen only once.