# AgentWeather

An automated system that forecasts 6 weather and air-quality metrics for
Peshawar, Pakistan, for the next 24 hours:

- Air Quality Index (AQI)
- Temperature (°C)
- Precipitation (mm and rain probability)
- Humidity (%)
- UV index
- Wind (speed and direction)

Built for the 10Pearls SHINE Internship, Cohort 10. The system has
a feature pipeline, model training, four LangGraph agents (forecast, alert,
weather report, drift), GitHub Actions automation and a Streamlit dashboard.

**Live dashboard:** https://agentweather-sfq5jlz8uw9qdognpmub4x.streamlit.app/

## City
Peshawar (latitude 34.01, longitude 71.58). All timestamps use UTC.

## Data sources
| Source | Used for |
|---|---|
| OpenWeather | Current weather and air pollution |
| Open-Meteo | 90 days of hourly history, live weather, live air quality (AQI, PM2.5, PM10) |
| AQICN | Optional extra. The Peshawar station is not available through the API, so it fails safely |

## Setup
1. Clone the repo and open the folder.
2. Create and activate a virtual environment:
   ```
   python -m venv venv
   venv\Scripts\activate
   ```
3. Install the libraries:
   ```
   pip install -r requirements.txt
   ```
4. Copy `.env.example` to `.env` and add your own keys:
   ```
   OPENWEATHER_API_KEY=your_key_here
   AQICN_TOKEN=your_token_here
   ```

## How to run
- Fetch live data (saves raw JSON files in `data/raw/`):
  ```
  python src/fetch_live.py
  ```
- Download 90 days of hourly history (saves `data/raw/history_90d.csv`):
  ```
  python src/fetch_history.py
  ```
- First look at the data: open `notebooks/01_first_look.ipynb`

## Project structure
```
src/         Python scripts
notebooks/   Exploration notebooks
data/raw/    Raw downloads
docs/        Notes and answers
app/         Streamlit dashboard and its data snapshot
.github/workflows/  Hourly and training automation
```

## Status
- Week 1: done (setup, live fetch, 90-day history, first look at the data)
- Week 2: done (feature pipeline, backfill, EDA)
- Week 3: done (model training, evaluation, Model Registry)
- Week 4: done (agents, logging, drift, GitHub Actions)
- Week 5: done (dashboard live, SHAP and LIME, agent metrics notebook, final report)

**Final report (PDF):** [docs/AgentWeather_Report.pdf](docs/AgentWeather_Report.pdf)

**Note:** the hourly pipeline is paused on purpose since 12 Dec 2026, because the free Hopsworks budget for the month was used up. The dashboard and all results use the data saved up to that date.

## Week 2: Feature pipeline

`src/feature_pipeline.py` downloads weather and air quality from Open-Meteo,
builds features and 24-hour-ahead targets, and stores them in Hopsworks
(feature groups `weather_observations` and `weather_features`, version 2).

### Setup

1. Create a Hopsworks API key and save it in a `.env` file:
   `HOPSWORKS_API_KEY=your_key_here` (the `.env` file is never committed).
2. `pip install -r requirements.txt`

### Backfill (history for training)

```
python src/feature_pipeline.py --mode backfill --start 2025-11-01 --end 2026-11-22
```

The weather archive is about 5 days behind, so the end date is cut to the latest available day.

### Live (keeps the store fresh)

```
python src/feature_pipeline.py --mode live
```

Fetches the last 3 days (use `--past-days 7` to cover a longer gap), builds
features and uploads them. Rows that already exist are updated, so older rows
get their targets once 24 hours have passed. It is safe to run many times.

Useful options: `--dry-run` (store nothing), `--wait` (wait for Hopsworks jobs).
Check the stored data with `python src/check_store.py`.

### Documents

- `docs/data_schema.md`: columns, units and sources
- `docs/imputation.md`: missing-value rules and results

## Week 3: model training, evaluation and Model Registry

Run the training pipeline (trains every model, and replaces the model in the
Hopsworks Model Registry only if the new one is at least 0.5% better on the same
latest validation window):

```
python src/training_pipeline.py                         # all models
python src/training_pipeline.py --metric temperature_c  # one metric
python src/training_pipeline.py --dry-run               # compare, save nothing
python src/training_pipeline.py --fresh                 # read newest data from Hopsworks (slow)
```

Main files (`src/`):

| File | What it does |
|---|---|
| `data_loader.py` | Loads the feature table, removes rows without a target, splits by time (70/15/15 with a 24 h gap) |
| `metrics.py` | RMSE, MAE and R2 in one function |
| `models.py` | Ridge, Random Forest, rain classifier, LSTM, Prophet, and the classes saved in the registry |
| `sequences.py` | Builds 24-hour windows for the LSTM (scaler fitted on training data only) |
| `registry.py` | Login to the Hopsworks Model Registry |
| `training_pipeline.py` | Train, compare with the current model, promote only if better |

Experiment scripts (kept as history): `baseline_check.py`, `train_ridge_temp.py`,
`tune_ridge_temp.py`, `train_rf_temp.py`, `tune_rf_temp.py`, `prophet_temp.py`,
`train_lstm_temp.py`, `compare_models.py`, `prophet_all.py`, `compare_special.py`,
`pick_winners.py`, `test_set.py`, `registry_test.py`.

Results (`docs/`): `model_comparison.md` / `.csv` (all models, validation),
`winners.csv`, `test_results.csv`, `test_rain.csv`, `test_wind_direction.csv`,
`rain_comparison.csv`, `wind_direction_comparison.csv`, `pred_vs_actual_week.png`,
`error_by_hour.png`, `lstm_loss_temperature.png`, `week3_notes.md`, `week3_answers

## Week 3: goal, results and registry
**Goal:** Train models that predict each weather metric 24 hours ahead, compare them fairly with a naive baseline, and keep the best ones in the Hopsworks Model Registry.

### How the models are tested
- The data is split by time: 70% train, 15% validation, 15% test, with a 24-hour gap between the parts. It is never split randomly.
- The scaler is fitted on the training data only.
- The naive baseline is "tomorrow = right now". Every model must beat it.
- The test set was opened only once, at the end, for the winning models.
- Scores: RMSE, MAE and R2. Rain probability uses the Brier score and ROC-AUC. Wind direction uses the angle error in degrees.

### Models compared
Ridge, Random Forest, Prophet and LSTM (PyTorch). Each was tried in two versions: predict the value (A) or predict the 24-hour change (B).

### Main results
- Models clearly beat the baseline for AQI (+5.5%), precipitation (+33%), wind speed (+23%), rain probability (AUC 0.795 validation, 0.862 test) and wind direction (49.9 vs 58.0 degrees).
- For temperature, UV index and humidity, the baseline is very hard to beat, and the results flip between validation and test. This is reported honestly.
- Limits: only 13 months of data (each season is seen once), so there is a seasonal bias. The rain amount is almost unpredictable (R2 near 0).

### Model Registry
`src/training_pipeline.py` trains 9 models (six metrics, wind direction as sin and cos, rain probability) and saves them as `weather_<metric>` with their scores. A new model replaces the current one only if it is at least 0.5% better on the same latest validation window.

```
python src/training_pipeline.py                         # train all, promote only if better
python src/training_pipeline.py --metric temperature_c  # one metric
python src/training_pipeline.py --dry-run               # compare, save nothing
python src/training_pipeline.py --fresh                 # read newest data from Hopsworks
```

### Files
- `src/`: data_loader, metrics, models, sequences, registry, training_pipeline, comparison scripts
- `docs/`: model_comparison, winners, test results, plots, week3_notes, week3_answers



## Week 4: Agents, logging, drift and automation

### Architecture

Every hour, GitHub Actions runs `hourly.yml`:

1. The feature pipeline fetches the newest data from Open-Meteo and saves it in Hopsworks.
2. `src/graph.py` runs a LangGraph with four agents:
   - **Forecast Agent** (code only): loads the current models, makes the next 24 hours forecast, and saves it in `weather_forecast` and `forecast_ledger`. It stops the run if the newest data is older than 3 hours.
   - **Alert Agent**: fixed rules from `docs/thresholds.md` decide the hazards. The LLM only writes the message (public, sensitive groups, outdoor workers). Numbers are checked by a validator, and a template message is used if the LLM fails.
   - **Report Agent**: facts are computed in Python, the LLM writes a short report, a validator checks the numbers, and a template report is the fallback. It runs only for a new alert or when the last report is 24 hours old.
   - **Drift Agent** (code only): data drift (KS distance, last 7 days against the previous 28 days) and model drift (recent RMSE against the validation RMSE). A drift event writes `data/drift_alert.md` and requests training, with a 24 hour cooldown.
3. If drift is found, the workflow opens a GitHub issue and starts `training.yml`.

`training.yml` also runs daily at 01:30 UTC and can be started by hand.

Agent state is saved in the Hopsworks feature group `agent_state`. Logs are in three feature groups: `agent_call_log`, `forecast_ledger`, `drift_log`.

### How to run each part (from the project folder, with the venv on)

- Feature pipeline: `python src\feature_pipeline.py --help` (the exact live command is in `.github/workflows/hourly.yml`)
- Whole graph: `python src\graph.py` (options: `--cached`, `--no-log`, `--no-save`, `--wait-state`, `--bad-key`, `--inject-drift`)
- Forecast Agent: `python src\agents\forecast_agent.py` (options: `--cached`, `--no-log`)
- Alert Agent: `python src\agents\alert_agent.py --fake` or `--real` or `--bad-key`
- Report Agent: `python src\agents\report_agent.py`
- Drift Agent: `python src\agents\drift_agent.py`
- Drift threshold calibration: `python src\drift_calibration.py`
- Read the logs: `python src\check_logs.py`, `python src\log_stats.py`, `python src\show_alerts.py`
- Failure tests: `python src\test_missing_hour.py`, `python src\test_gap_chain.py`
- Training: `python src\training_pipeline.py --fresh`

### Secrets

Set these in GitHub (Settings, Secrets and variables, Actions) and in a local `.env` file. Never commit the values.

`HOPSWORKS_API_KEY`, `GROQ_API_KEY`, `OPENWEATHER_API_KEY`, `AQICN_TOKEN`

### Documents

- `docs/agent_design.md`: what each agent does and why
- `docs/drift_design.md`: drift methods, thresholds and cooldown
- `docs/agent_performance.md`: numbers from the logs and the failure tests
- `docs/thresholds.md`: alert rules

### Known limits

- GitHub cron is best effort, so some hourly runs are skipped.
- Hopsworks jobs sometimes fail on the first try, so the code retries.
- The precipitation (mm) forecast is flat, so rain alerts use rain probability.
- Model drift needs 24 graded hours, so it is still early.

## Week 5: Dashboard, explainability and deployment

**Live dashboard:** https://agentweather-sfq5jlz8uw9qdognpmub4x.streamlit.app/

The dashboard has five tabs:

| Tab | What it shows |
|---|---|
| Today | One sentence about the day, the best time outside, a 24-hour hazard grid, charts with the alert limits, and the weather report |
| Agents | What each of the four agents does, when it last ran, current alerts and the recent alert history |
| Data story | The exploratory analysis in six short chapters (daily rhythm, seasons, rain, air quality, what moves together, the simple baseline) |
| Why the model says this | SHAP and LIME explanations for the AQI, temperature and rain models |
| System health | How much better the models are than "same as 24 hours ago", the drift grid, LLM calls and failed calls |

Test events (wrong-key calls, injected drift) are marked "test" so they are not mistaken for real problems.

### How the dashboard gets its data

The dashboard does not talk to Hopsworks. At the end of every hourly run, `src/export_snapshot.py` reads the logs and the newest forecast and writes small CSV files into `app/snapshot/`. The workflow commits them (message "Update dashboard snapshot [skip ci]"). The dashboard only reads these files.

Why: the Hopsworks client is heavy for Streamlit Community Cloud, and this way no secret key is needed there.

### Explainability

`python src/explain.py` loads the current AQI (Ridge), temperature (Random Forest) and rain probability (Random Forest classifier) models from the Model Registry and makes, for each one:

- a SHAP chart of the inputs that matter most on average,
- a SHAP chart for one real forecast (the newest reading),
- a LIME chart for the same forecast, and a plain sentence under each chart.

The results are saved in `app/assets/explain/`. They are made offline because SHAP is slow and needs the models; the dashboard only shows the pictures.

### Run the dashboard on your computer

```
pip install -r app/requirements.txt
streamlit run app/streamlit_app.py
```

To refresh the data first: `python src/export_snapshot.py` (needs `HOPSWORKS_API_KEY` in `.env`).

### Deployment

Streamlit Community Cloud, branch `main`, main file `app/streamlit_app.py`, packages from `app/requirements.txt`. No secrets are needed on Streamlit Cloud.

### Agent metrics (notebook 03)

`notebooks/03_agent_metrics.ipynb` checks the agents against what really happened (4 to 12 Dec 2026): LLM calls, alert quality (precision and recall), forecast accuracy against the "same as 24 hours before" baseline, drift flags, and the AQI finding. It reads the CSV files in `docs/eval_data/` (made by `src/export_eval_data.py`), so it runs without Hopsworks. Charts are saved in `docs/figures/`.

| Result | Number |
|---|---|
| Real LLM calls that worked | 17 of 17, 2.3 s on average |
| AQI alert precision / recall | 80% / 33% |
| Metrics where the forecast beat the baseline (RMSE, live) | 5 of 6 (not temperature) |
| Real drift flags | humidity and UV index |

The AQI follows the 24-hour average of PM2.5 and PM10 (average difference 1.3 AQI points when calculated this way).

### Pipeline paused

Hopsworks free plan: 10 dollars a month. The hourly jobs used it up on 12 Dec 2026 and compute was frozen. Reads still work, writes are rejected. The pipeline is paused on purpose (timer off, workflows disabled). To run it again after the budget resets, enable the workflows in GitHub Actions and run it at most every 6 hours.

### Known limits (Week 5)

- The hourly pipeline is paused, so the dashboard shows the forecast saved on 12 Dec.

- GitHub cron is best effort, so the dashboard sometimes says the forecast is older than 3 hours.
- The `weather_forecast` table fails to save from GitHub for an unknown reason, so it is skipped there (`SKIP_FORECAST_TABLE=1`) and the dashboard reads the newest forecast from `forecast_ledger`.
- Reports written by the template (when the LLM fails) are not stored yet, so the dashboard shows the newest LLM report.
- For the temperature model, LIME and SHAP agree on only 1 of their top 5 inputs. LIME is less reliable for Random Forests.
- The AQI inputs are very similar to each other (air quality now, 1 hour ago, 3 hours ago), so SHAP splits the credit between them.
