# Drift design

## Data drift
- Live window: last 7 days of features. Reference: the 28 days before that window ("recent weeks").
- Why this reference: with only 13 months of data, "same season last year" gave KS 0.78 for AQI and
  0.52 for humidity in a normal week (one different year looks like drift). Recent weeks catch sudden
  shifts (broken source, extreme event). Slow seasonal change is covered by model drift (forecast errors).
- Score: KS distance (0 = same, 1 = completely different), per main feature (the metric's own value).
  PSI is logged for information only: in normal weeks its median is 1.63 (AQI) and 0.97 (temperature),
  so the usual limit of 0.2 would flag almost every week.
- Threshold per feature: calibrated on 53 weekly windows (src/drift_calibration.py):
  95th percentile + 0.05, rounded to 0.05, at least 0.20.

| Feature | Threshold (KS) |
|---|---|
| us_aqi | 0.75 |
| temperature_c | 0.55 |
| humidity_pct | 0.55 |
| uv_index | 0.20 |
| precipitation_mm | 0.25 |
| wind_speed_ms | 0.30 |

- Expected false alarms: about 1 normal week in 20 per feature (by design of the 95th percentile).
- Limit: AQI changes a lot between smog and clean weeks, so its threshold is high (0.75).
- Test: injected shifts (temperature +10 C, AQI +80) are detected (see agent_performance.md).