# Presentation outline (10 to 12 minutes, 11 slides)

Tip: one idea per slide, big pictures, few words. Use the pictures in `docs/figures/` and `app/assets/explain/`. Do a short live demo of the dashboard on slide 7 (open it before you start).

| # | Slide | Time | What to say |
|---|---|---|---|
| 1 | AgentWeather: title | 0:30 | Forecasts weather and air quality for Peshawar for the next 24 hours. Four agents, one dashboard |
| 2 | Why this problem | 0:45 | Air in Peshawar is unhealthy most of the year (48.6% of hours unhealthy for sensitive groups). People need a warning, not just numbers |
| 3 | System picture | 1:30 | Show Figure 1 of the report. Open-Meteo, features, Hopsworks, four agents, GitHub Actions every hour, dashboard reads CSV files |
| 4 | Data and EDA | 1:00 | 9,414 hours, no gaps. Daily rhythm, seasons, rain is rare (5.6%), AQI has a long memory |
| 5 | Models and baseline | 1:15 | Time split, naive baseline. Test gains: wind +24%, rain +25%, AQI +11%. Temperature and UV tie. Say it honestly |
| 6 | The four agents | 1:30 | Rules decide, LLM only writes the words, validator checks numbers, fallback template. Drift agent with cooldown |
| 7 | Live dashboard demo | 1:30 | Today, Agents, Data story, Why the model says this (SHAP and LIME), System health |
| 8 | Did the agents work? | 1:30 | 17 of 17 LLM calls ok, 2.3 s. Alerts: precision 80%, recall 33%. Forecast beats baseline on 5 of 6 |
| 9 | Two things I found | 1:15 | (a) The forecast for the first hours uses 23-hour-old data. (b) The AQI follows the 24-hour average of dust (1.3 points error) |
| 10 | Problems and fixes | 1:00 | Hudi key error, GitHub cron skips, Hopsworks budget frozen on 12 Dec and why (compute billed per CPU and RAM hour). Pipeline paused on purpose |
| 11 | Next steps and thanks | 0:45 | Short-range model, 24 h dust averages, tuned alert limit, smarter drift, cheaper schedule. Links to repo and dashboard |

## Likely questions and short answers
- **Why are rules used and not the LLM for alerts?** A hazard must be right and the same every time. The LLM only writes words, and every number is checked.
- **Why did temperature not beat the baseline?** Temperature repeats every day (0.98 correlation with yesterday), so a simple guess is very strong. We report it honestly.
- **Why is recall only 33%?** The AQI forecast stays between 138 and 155, so it rarely crosses the limit 151. Lowering the limit to 145 caught 10 of 12 cases, but we need more days to be sure.
- **Why is the dashboard forecast old?** The free Hopsworks budget ($10 a month) ended on 12 Dec. The pipeline is paused on purpose. Reads still work and all results are on saved data.
- **Is the data drift real?** Humidity yes, because the error really jumped, but it came from a sudden weather change that also hurt the simple guess. UV is borderline.
- **What is SHAP?** How much each input pushed one forecast up or down. LIME does it by changing inputs a little. They agree for AQI (4 of 5) and less for forests.
- **How are secrets protected?** `.env` and GitHub Secrets only. The dashboard needs none.
- **What did you learn?** To check models against the real logs. That is how I found the stale-row design and the 24-hour AQI average.
