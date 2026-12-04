\# Week 3 Notes



\## Evaluation windows (important)

\- Comparison and winner choice: validation = 57 days from 2026-08-03 (Prophet scored on these days).

\- Test set (opened once, for the winners only): 2026-09-30 to 2026-11-27.

\- Model Registry (training\_pipeline.py): a new model is compared with the current one on the NEWEST 15% of the data, 2026-09-30 to 2026-11-27.

\- This means the old test period is now used to decide promotions, so those test numbers are no longer untouched. This is a normal design: the registry should judge models on the newest data. The final report will say this clearly.



\## Problems and fixes

| Problem | What happened | Fix |

|---|---|---|

| Ridge A bad on temperature and humidity | Temperature RMSE 2.09 vs baseline 1.64; bias -1.3. Humidity 58% worse than baseline | Learned winter and spring, tested in monsoon (season shift). Used version B: predict the 24h change from today |

| Cross-validation chose too simple settings | Random Forest depth 4 had train RMSE 2.04, almost the baseline (underfitting) | Early folds have only winter. Stopped tuning on validation, reported default settings honestly |

| Meaningless feature | `day` (day of month) was the 2nd most important feature | Removed it. Score did not change |

| LSTM overfitting | Train RMSE 1.87 to 1.30, validation 1.63 to 1.77 | Early stopping, best epoch 2. LSTM only ties with the baseline |

| Flat precipitation predictions | R2 near 0, rain mm hard to predict | Use rain probability model (AUC 0.795 validation, 0.862 test) and thresholds for rain alerts |

| UV below zero | Predictions slightly below 0 at night | Clip to valid ranges in the Forecast Agent (Week 4) |

| ImportError fit\_ridge\_cv | Function missing in models.py (not saved) | Saved the file, checked with Select-String |

| Identical model promoted as version 2 | "RMSE 1.478 versus 1.478" promoted | Parallel float noise. Added MIN\_GAIN = 0.5%: promote only if clearly better |



\## Limits

\- Only 13 months of data: each season seen once, so seasonal bias.

\- Temperature, UV and humidity: the baseline is very hard to beat.

\- LSTM tried with one small setting only.

