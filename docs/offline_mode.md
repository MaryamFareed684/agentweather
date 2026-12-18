# Offline mode (works without Hopsworks)

**Why:** the free Hopsworks budget was used up on 12 Dec 2026 and writes are refused. Offline mode keeps the dashboard forecast fresh with zero Hopsworks cost, and keeps the new data so it can be uploaded later.

## How it works

| Part | File | What it does |
|---|---|---|
| Local models | `models/*.joblib`, `models/versions.json` | Copy of the 9 current models. Made once by `src/export_models.py` (reads only) |
| Offline forecast | `src/offline_forecast.py` | Fetches the last days from Open-Meteo, builds the same features, forecasts the next 24 hours with the same Forecast Agent code, updates `app/snapshot/forecast_latest.csv` and `observations_recent.csv` |
| Queue | `data/offline_queue/` | Observation and feature rows saved locally. A row with the same hour is replaced by the newer one, so older rows get their 24-hour targets later |
| Upload later | `src/sync_offline_queue.py` | Sends the queue to Hopsworks with the same `store()` function as the feature pipeline (no duplicates) |
| Automation | `.github/workflows/offline.yml` | Runs every 3 hours on GitHub; uses only the secret `GROQ_API_KEY` (for the report) |

No Hopsworks login or key is used. The only secret is `GROQ_API_KEY`, for the weather report: every 12 hours the offline run writes a new report with the Report Agent code (LLM, with a template as fallback) into `app/snapshot/offline_report.json`. The dashboard shows whichever report is newer, this one or the last one from the agent logs.

## What stays frozen

The Agents tab (alert history, LLM calls), the System health tab (drift) and the SHAP/LIME pictures come from the Hopsworks logs up to 12 Dec. They need the Alert and Drift agents, which write to Hopsworks. The Today tab (forecast, hazard grid, best time outside, current weather and the weather report) is live again.

## Set up (once)

```
python src/export_models.py          # reads the registry, saves models/
python src/offline_forecast.py --dry-run
python src/offline_forecast.py
git add models src .github app/snapshot data/offline_queue docs README.md
git commit -m "Add offline mode"
git pull --rebase --autostash
git push
```

The first run also fetches the gap since 12 Dec (up to 92 past days is the Open-Meteo limit).

## When the Hopsworks budget is available again

1. In the Hopsworks dashboard, check that "This Month" is near $0.
2. Upload the saved rows: `python src/sync_offline_queue.py --dry-run`, then `python src/sync_offline_queue.py`. The queue moves to `data/offline_queue/archive/`.
3. Disable the "Offline forecast" workflow in GitHub Actions (and point the cron-job.org job back, or turn it off).
4. Enable "Hourly pipeline" and "Training pipeline". The hourly workflow now runs every 6 hours and sends only the last 2 days, to save budget.
5. Watch "This Month" for the first two days. If the spend is more than about $1.5 a day, slow it down more.
6. If new model versions appear in the registry, run `python src/export_models.py` again and commit `models/`.
