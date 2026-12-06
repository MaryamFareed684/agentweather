\# Agent performance (Week 4)



Numbers come from the three Hopsworks logs (`agent\_call\_log`, `drift\_log`, `forecast\_ledger`), read with `src/log\_stats.py` and `src/show\_alerts.py` on 6 Dec 2026. Test rows (fake forecast, wrong key, injected drift) are counted separately.



\## 1. Summary



| What | Count | Note |

|---|---|---|

| Alert Agent LLM calls | 4 | 3 ok, 1 failed (wrong-key test, fallback message used) |

| Report Agent LLM calls | 3 | 2 ok, 1 failed (wrong-key test, fallback report used) |

| Average LLM latency | about 2.6 s | Both agents, about 2 to 3.3 s per call |

| Drift checks logged | 48 | 24 data drift, 24 model drift (6 metrics, 4 runs) |

| Drift events | 4 | 1 real (AQI data drift, 5 Dec), 3 from the injected-drift test |

| Events logged only (cooldown) | 3 | Injected test, second run inside the 24 h cooldown |

| Forecast ledger rows | about 1344 | About 7 forecast runs of 24 hours and 8 metrics (plus 6 fake test rows) |



All failed LLM calls were on purpose (wrong API key). No real LLM call failed so far.



\## 2. Alerts: useful or noisy?



\- Real alert so far: AQI caution, 155 around Saturday 10:00 to 12:00 (Peshawar time). The rule threshold is 151, so this is a small, short and borderline case. It is correct by the rules, but not very urgent.

\- Unchanged alerts do not call the LLM. During the hourly GitHub runs the alert stayed the same, so no new LLM calls were made. This keeps cost and noise low.

\- Rain alerts use the rain probability, because the precipitation (mm) forecast is flat. This avoids false rain alarms.

\- Useful: the alert states the hazard, the hours and the value, and has a separate message for the public, sensitive groups and outdoor workers.

\- Weak point: the LLM sometimes gives stronger advice than the rule level. Example: "stay indoors and keep windows closed" for a caution level of AQI 155. The numbers were always correct (checked by the validator), only the tone was too strong.



\## 3. LLM reliability



\- Validators check that every number in the message comes from the facts. A message with an invented number counts as a failed call and the template fallback is used.

\- Found and fixed from the logs: the Alert Agent first printed "AQI 155.38" (now a whole number), and the first report used the word "gust" (now forbidden in the prompt).

\- Wrong API key: 401 error was logged in `agent\_call\_log` with status failed, the fallback text was sent, and the run continued.



\## 4. Drift



\- Data drift uses the KS distance (last 7 days against the previous 28 days). Thresholds were calibrated on 53 weekly windows.

\- The real AQI drift on 5 Dec (KS 0.80, above the 95th percentile of normal weeks) was logged and a training run was requested. Later checks were inside the 24 hour cooldown.

\- Model drift needs at least 24 graded hours. Only 24 graded rows exist so far, so the model drift check is not yet well tested on real data.



\## 5. Failure tests



| Test | What the system did | Logged? |

|---|---|---|

| Wrong LLM key | Fallback alert and report, run continued, Errors list stayed clean | Yes, failed call in `agent\_call\_log` |

| Injected drift | 3 drift events, `data/drift\_alert.md` written, training requested; second run only logged because of the cooldown | Yes, `drift\_log` actions "team alert + training requested" and "logged only (cooldown ...)" |

| Source API down (fake proxy) | `fetch\_hourly` retried 3 times, then raised an error; the GitHub step turns red and the next hour tries again | In the GitHub Actions log |

| Missing hours | 2 hours: filled, no loss. 6 hours: gap too long, 27 feature rows dropped (53 to 26). Newest 5 hours missing: 3 filled, newest row 2 hours older | Printed by the test; stale guard stops the forecast if the newest row is older than 3 hours |

| Stale data | Forecast and ledger are not saved, "stale data" is added to errors, graph stops | Yes, in the run summary |



\## 6. Known limits



\- GitHub cron is best effort. Some hourly runs are skipped.

\- Hopsworks materialization jobs sometimes fail on the first try. The code retries. In GitHub there is no wait, so a failed job could pass silently (to be checked in the Hopsworks UI).

\- Only a small number of real alerts and real drift events exist so far, so the numbers above are early.

