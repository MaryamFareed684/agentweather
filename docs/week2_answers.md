# Week 2 concept answers

**Q1. Why do we keep one row per hour with a continuous index, even when data is missing?**
Our targets and lags use `shift(24)`, and that only means "24 hours" if every
hour has a row. If a missing hour were dropped, `shift(24)` would jump over it
and point to the wrong time. With a continuous index a missing hour stays
visible as NaN, so I can count it, fill it with a rule, or leave it empty.

**Q2. Which fusion strategy did you pick for AQI and why? What could go wrong with it?**
I use Open-Meteo `us_aqi` as the only AQI source, for training and for live
data. Using the same source everywhere keeps the numbers consistent. I did not
mix in the OpenWeather AQI because it uses a different 1-5 scale, and the AQICN
Peshawar station does not work through the API. What could go wrong: the
Open-Meteo AQI is a model estimate and can differ from a real station, and if
Open-Meteo is down there is no second AQI source.

**Q3. Why is wind direction encoded with sine and cosine instead of raw degrees?**
Direction is a circle. 359 degrees and 1 degree are almost the same direction,
but as numbers they are far apart, and a model would think they are very
different. With sine and cosine, nearby directions get nearby values. After
prediction I convert back to degrees with `atan2(sin, cos)`.

**Q4. Explain data leakage with one example from your own features, and how you avoided it.**
Leakage means a feature uses information from the future. Example: a rolling
mean of temperature that is centered on the current hour would include hours
after it. Another example is filling a gap by interpolation, which uses the
value after the gap. I use only past values (lags and trailing rolling
windows), I fill gaps only forward, and I run a check: if I cut away future
rows, the features of the earlier rows must not change.

**Q5. What does it mean that the pipeline is idempotent, and why does the hourly job need that?**
Idempotent means running it twice on the same data gives the same result, with
no duplicate rows. The hourly job needs this because each run fetches the last
3 days, so runs overlap, and a failed run may be started again. I proved it:
after running the same date range twice, the store still had 9288 rows and
0 duplicate times, because rows with the same `time` are updated and not copied.

**Q6. From your EDA, which metric will be hardest to predict, and what evidence supports that? How does the naive 24h baseline score on it?**
Rain. Evidence: it rains in only 5.6% of hours, the correlation with the value
24 hours earlier is only 0.07, and the baseline RMSE (0.586 mm) is bigger than
the spread of the data (0.43 mm). The naive rain yes/no guess has F1 = 0.23, and
its accuracy (91.4%) is lower than always saying "no rain" (94.4%). Wind
direction (baseline error 60.4 degrees) and wind speed come next.