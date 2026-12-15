# Week 5 answers

## 1. What does a SHAP value mean? How do I read my AQI chart?
A SHAP value tells how much one input pushed one forecast up or down, compared with the average forecast. The average is the starting point. Each input adds or subtracts some points, and the sum is the forecast. For the AQI model, the global chart shows the inputs that matter most on average: PM2.5 24 hours ago, the 24-hour average of PM2.5, and the air quality now. For one forecast (11 Dec, 12:00) the model expected a change of -12 AQI points, and the biggest push down came from "PM2.5, change in last 3 h". A SHAP value says how the model reasons. It does not say what causes the weather.

## 2. Why is SHAP made offline and not live in the dashboard?
SHAP is slow, and it needs the models and the feature table, which live in Hopsworks. If the dashboard did this on every page load, it would be slow, would need the heavy Hopsworks client and secret keys on Streamlit Cloud, and could fail when Hopsworks is down. So `src/explain.py` runs once, saves the charts and a small JSON file in `app/assets/explain/`, and the dashboard only shows pictures. The price is that the explanation is for one saved reading (11 Dec, 12:00), not for the live forecast.

## 3. How are the secret keys kept out of the repo and out of the dashboard?
The keys (`HOPSWORKS_API_KEY`, `GROQ_API_KEY`, `OPENWEATHER_API_KEY`, `AQICN_TOKEN`) live in two places only: a local `.env` file, which is in `.gitignore`, and GitHub Actions Secrets for the hourly job. The repo has `.env.example` with empty names so others know what to add. The dashboard needs no secret at all, because it reads only small CSV files that the hourly job saved in the repo. If a dashboard did need a key, it would go in Streamlit Cloud "Secrets" and be read with `st.secrets`, never written in the code. The external timer's GitHub token is stored only in the Authorization header of cron-job.org.

## 4. Which metric do I trust least, and why?
The rain probability. On the live days the model gave an average of 0.029 before rainy hours and 0.038 before dry hours, the highest probability it ever gave was 0.14, and the area under the curve was 0.32 (0.5 is random). It also has only 30 rainy hours to judge, so the number is shaky. Next least trusted: the temperature gain against the baseline (it flips between validation and test), and any single-day RMSE for UV and humidity, which jumped during the sudden weather change on 10 and 11 December.

## 5. How good are my alerts? Give one number and say what it hides.
For the AQI caution alert, precision is 80% (4 of 5 warnings were right) and recall is 33% (4 of 12 real bad-air cases were warned). The one number "80% precision" hides the misses: the alert was active in only 24 of 54 bad-air hours. It also hides that the 21 graded runs are one hour apart and overlap, and that no other hazard (heat, UV, wind, heavy rain) happened, so those rules are untested.

## 6. What would I improve with two more weeks?
1. Use the newest reading for the first forecast hours (a short-range model or a blend). Today the forecast for the next hour comes from data that is 23 hours old.
2. Give the AQI model the 24-hour averages of PM2.5 and PM10, because the AQI is built from them.
3. Tune the AQI alert limit on the forecast (145 instead of 151 caught 10 of 12 cases) once there are more days.
4. Flag drift only when the model is also worse than the simple guess.
5. Run the pipeline every 6 hours with shorter jobs, so the free Hopsworks budget lasts the whole month.
