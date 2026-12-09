\# Dashboard design (Week 5)



Viewers: (1) a person who wants to know the weather and air quality for the next 24 hours in Peshawar, (2) a mentor who wants to check that the system really works.

All times on the dashboard are shown in Pakistan time (UTC+5). The stored data is in UTC.

The dashboard only reads data. It never writes.



\## Pages and data contract



| Page | What it shows | Table (feature group) and columns |

|---|---|---|

| Weather | Current conditions (small cards) | `weather\_observations` v2: newest row |

| Weather | 24 hour forecast chart for each metric: AQI, temperature, rain (mm and probability), humidity, UV, wind (speed and direction) | `forecast\_ledger`: rows with the newest `run\_time`; columns `forecast\_for`, `metric`, `forecast\_value` |

| Weather | Hazard colours | thresholds from `docs/thresholds.md` (same rules as the Alert Agent) |

| Weather | Latest news-style report, its time, and whether it came from the LLM or the fallback | `report\_log` (new): `time`, `source`, `headline`, `summary`, `what\_to\_expect`, `advice` |

| Agent Activity | Current alerts for public, sensitive groups, outdoor workers | `agent\_state`: newest row, `last\_alerts`, `last\_alert\_keys` |

| Agent Activity | Timeline of recent alerts | `agent\_state` history: rows where `last\_alert\_keys` changed |

| Agent Activity | Summary of runs: last run time, LLM calls today | `forecast\_ledger.run\_time` (newest), `agent\_call\_log` (count for today) |

| EDA | Distributions, daily patterns, correlations, key findings | pictures from Week 2 in `app/assets/eda/` and `docs/eda\_findings.md` |

| Explainability | Global SHAP importance per metric, one local explanation, LIME example, short explanation under each plot | pictures from `src/explain.py` in `app/assets/explain/` |

| Monitoring | Drift log table with filters | `drift\_log`: `time`, `metric`, `drift\_type`, `score`, `threshold`, `action\_taken` |

| Monitoring | Chart of drift scores against thresholds | `drift\_log` |

| Monitoring | Model RMSE against the naive baseline per metric | `app/assets/model\_scores.csv`, made from the Model Registry |

| Monitoring | Failed agent calls | `agent\_call\_log` where `status` is failed: `time`, `agent`, `error\_message`, and whether the fallback was used |



\## Test events (must be labelled as tests)



\- Agent calls from `llm\_test` and `test\_agent`, and the wrong-key calls of 5 Dec 04:39 and 04:42 UTC.

\- The fake-forecast alert of 5 Dec 04:38 UTC.

\- Drift rows with the action "fake test row" and the injected-drift run of 5 Dec around 16:44 UTC.

\- The dashboard shows these with a "TEST" badge.



\## Speed and memory



\- Every loader uses `st.cache\_data` with a time limit of 10 to 15 minutes.

\- Only the columns and the newest rows that a page needs are loaded.

\- If a table is empty or Hopsworks is slow, the page shows a friendly message and not an error.



\## Known limits to show on the dashboard



\- GitHub starts the hourly run on a best-effort schedule, so the forecast can be several hours old. The page shows the age of the latest forecast.

\- The forecast table `weather\_forecast` is not used on GitHub. The forecast is read from `forecast\_ledger`.

