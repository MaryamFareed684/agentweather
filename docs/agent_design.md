# Agent Design (Week 4)

## 1. Graph

```
 START
   |
   v
[Forecast Agent]  (code, no LLM)
   |  loads 24 newest rows + models, predicts, clips, saves forecasts
   v
[Alert Agent]  (rules decide, LLM writes text, fallback template)
   |
   v
 new alert, or no report in last 24h ?
   |-- yes --> [Report Agent] (LLM writes, fallback template)
   |-- no  --------------------------+
                                     v
                             [Drift Agent]  (code, no LLM)
                                     |  data drift + model drift
                                     v
                                    END
```

## 2. Shared state
| Field | Type | Written by | Meaning |
|---|---|---|---|
| run_time | datetime (UTC) | start | time of this run |
| forecast | table (24 rows x metrics) | Forecast Agent | next 24 hours, clipped |
| model_versions | dict | Forecast Agent | version used for each metric |
| hazards | list of (metric, level, value, time) | Alert Agent | found by fixed rules |
| alerts | dict (public, sensitive, workers) | Alert Agent | messages (LLM or fallback) |
| alert_is_new | bool | Alert Agent | different hazard or level than last run |
| report | text | Report Agent | news-style report |
| last_report_time | datetime | Report Agent | for the 24h rule |
| last_alert_keys | list | Alert Agent | to avoid repeating the same alert |
| drift_results | list | Drift Agent | score per metric and drift type |
| request_training | bool | Drift Agent | read by the workflow (cooldown 24h) |
| errors | list | any | problems during the run |

The last saved state (last_report_time, last_alert_keys, last training request time) is loaded at the start of each run and saved at the end.

## 3. Log schemas (Hopsworks Feature Groups)
**forecast_ledger**: log_id (UUID, primary key), run_time (event time), forecast_for, metric, forecast_value, model_version
**agent_call_log**: log_id (UUID, primary key), time (event time), agent, prompt, response, latency_s, status (ok or failed), error_message
**drift_log**: log_id (UUID, primary key), time (event time), metric, drift_type (data or model), score, threshold, action_taken

The failure log is the agent_call_log filtered by status = failed.

## 4. Design rules
- Rules decide hazards, the LLM only writes text from the given numbers.
- Every LLM call is logged. If it fails, a fallback template is used.
- Rain alerts use the rain probability model and thresholds, not the rain mm forecast.
- Drift retraining has a cooldown of 24 hours.