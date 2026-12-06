# Week 3 notes: model training

## Setup
- Data: 9,390 hourly rows with a 24 h target (Nov 2025 to Nov 2026), read from Hopsworks.
- Split by time, never random: train 70% (to 1 Aug 2026), validation 15% (2 Aug to 29 Sep), test 15% (30 Sep to 27 Nov). A 24-hour gap between the parts, because a row's target looks 24 hours ahead.
- Naive baseline: "tomorrow = right now". Every model is compared with it.
- Scores: RMSE, MAE, R2. Rain probability: Brier score and ROC-AUC. Wind direction: sine/cosine and angle error in degrees.
- Models: Ridge, Random Forest (classical ML), LSTM (deep learning), Prophet (statistical).
- For every model we tried version A (predict the value) and version B (predict the change from today).

## Results (validation, same 1,368 rows for every model)
| Metric | Winner | Winner RMSE | Baseline RMSE | Gain |
|---|---|---|---|---|
| AQI | Ridge B | 16.77 | 17.74 | +5.5% |
| Temperature | RF A | 1.578 | 1.649 | +4.4% |
| Humidity | Ridge B | 6.95 | 6.88 | -1.1% (baseline not beaten) |
| UV index | Ridge A | 0.519 | 0.566 | +8.4% |
| Precipitation | Ridge A | 0.560 | 0.842 | +33.4% |
| Wind speed | Ridge B | 0.753 | 0.977 | +22.9% |
| Rain probability | Random Forest | AUC 0.795, Brier 0.072 | persistence Brier 0.137 | |
| Wind direction | Ridge A | 49.9 degrees | 58.0 degrees | |

Winner rule (written before looking): best RMSE; models within 2% of the best count as a tie and the simpler model wins (Ridge, then RF, then Prophet, then LSTM).

## Test set (opened once, for the winners only)
| Metric | Test RMSE | Baseline | Gain | Same as validation? |
|---|---|---|---|---|
| AQI | 18.26 | 20.45 | +10.7% | yes |
| Temperature | 1.506 | 1.455 | -3.5% | no, lost to baseline |
| Humidity | 7.76 | 7.90 | +1.8% | tie |
| UV index | 0.293 | 0.286 | -2.3% | no (MAE 0.159 vs 0.107) |
| Precipitation | 0.203 | 0.272 | +25.5% | yes |
| Wind speed | 0.546 | 0.718 | +24.0% | yes |

Rain: AUC 0.862, Brier 0.035, skill +0.083 (persistence Brier 0.061). Wind direction: 53.1 degrees (baseline 59.1, random about 90).

## Model registry
- Models are saved as `weather_<metric>` in the Hopsworks Model Registry, each with its scores and `baseline_*` score.
- Replace-if-better: the new and the current model are scored on the same latest validation window (latest 15% of the data). A new model is promoted only if it is at least 0.5% better.
- Run 1: all models promoted as version 1. Run 2: all kept.

## What failed or surprised me
1. Ridge A (predict the value) for temperature was 27% worse than the baseline (bias -1.3 degrees). It learned from winter and spring and was tested in the hot season. Predicting the change fixed it.
2. Cross-validation (TimeSeriesSplit) chose the simplest settings (Ridge alpha 10000, forest depth 4) because early folds only contain winter and few rows. The tuned forest underfitted (train RMSE 2.04, almost the baseline). Only 13 months of data cannot show every season.
3. `day` (day of month) had high importance in the forest but has no physical meaning. I removed it and the score stayed the same.
4. The LSTM overfitted fast: best epoch was 2. From epoch 2 to 8 the train error fell (1.87 to 1.30) while the validation error rose (1.63 to 1.77). It was a tie with the baseline.
5. Prophet lost on AQI, temperature, humidity and UV because it only knows the daily wave, not today's weather. On precipitation it was almost as good as the best model (0.579 vs 0.557): the ML models mostly predict a calm average for rain.
6. RMSE and MAE can disagree. For precipitation, the baseline has the best MAE (0.159) but the worst RMSE. For UV, linear models predict small non-zero values at night, so MAE gets worse. Idea for the future: force UV to 0 at night.
7. Validation had 9% rainy hours but training only 5%. Seasons change the data, so scores differ between periods (baseline temperature RMSE 1.64 on validation, 1.46 on test).
8. Bug in my pipeline: the strict rule `new < current` promoted an identical Random Forest as version 2, because of floating-point differences between parallel runs. Fix: promote only if at least 0.5% better (`MIN_GAIN`).
9. Small mistakes: a function pasted in the wrong place or not saved (ImportError), and a function pasted twice. Lesson: check with `Select-String` after pasting.

## Known limits
- Only 13 months of data: models have seen each season once.
- Temperature, UV and humidity: the naive baseline is very hard to beat, and the sign of the difference changes between periods.
- Rain amount is basically unpredictable 24 h ahead (R2 around 0); rain probability works much better.
- Prophet was scored on 57 days only, fitting on the last 60 days before each midnight.
- LSTM was tried only with one small setting (32 units, 24-hour window).

Q1. Why must a time series be split by time instead of randomly?
A time series must be split by time because future data should never be used to predict the past. A random split can put future observations into the training set and earlier observations into the testing set. Since nearby time points often have very similar values, the model may learn patterns from data it would not actually have in real-world situations. Therefore, we train on past data and test on a later time period to get a realistic evaluation.
Q2. What does the naive baseline teach? Which metric was hardest to beat?
The naive baseline teaches us how much improvement a machine learning model actually provides compared to a simple prediction, such as using yesterday's value as today's prediction. If a model cannot outperform this baseline, it does not provide much additional value. In my results, temperature was the hardest to beat because it has a strong daily pattern, with a 24-hour autocorrelation of 0.98. Random Forest A improved validation RMSE by 4.4%, but performed 3.5% worse on the test set. In comparison, models achieved much better improvements of around 23–33% for rain and wind.
Q3. Explain RMSE, MAE, and R² in simple words. When can RMSE be good but R² be poor?
RMSE and MAE measure how far the model's predictions are from the actual values. MAE tells us the average size of the errors, while RMSE gives more importance to larger errors. Both are measured in the same units as the target variable. R² measures how well the model explains the variation in the data. An R² of 1 means perfect predictions, 0 means the model is no better than predicting the average, and a negative value means it performs worse than that average-based prediction. For example, my precipitation model achieved an RMSE of only 0.203 mm, but its R² was −0.05. This happened because rainfall is zero most of the time, so the prediction errors can be small even when the model fails to capture actual rainfall patterns.
Q4. How can you tell from your results that a model is overfitting?
Overfitting happens when a model learns the training data too well but fails to perform well on new, unseen data. I observed this in my LSTM temperature model. Between epochs 2 and 8, the training error decreased from 1.87 to 1.30, but the validation error increased from 1.63 to 1.77. This means the model was improving on training data but becoming worse on validation data. This is a clear sign of overfitting. To prevent it, I used early stopping, which selected epoch 2 as the best model.
Q5. Why must the scaler be fitted on training data only?
A scaler calculates the mean and standard deviation of the data to bring values onto a similar scale. It must be fitted only on training data because using validation or test data would introduce information from the future into the training process. This is called data leakage. In my project, after fitting the scaler on training data, the training inputs had a mean of approximately 0.006, while some validation inputs were up to 2.2 standard deviations away. This difference reflects changes in the data across different seasons. Therefore, we fit the scaler on past training data and use the same scaler to transform validation, test, and future data without fitting it again.
Q6. Why does the replace-if-better mechanism compare the old and new models on the same validation window?
The replace-if-better mechanism compares both models on the same validation window to ensure a fair comparison. Different time periods can have different levels of difficulty, so comparing scores from different periods may give misleading results. For example, my temperature baseline had an RMSE of 1.64 on validation but 1.46 on the test set. Similarly, AQI had an RMSE of 17.7 on validation and 20.5 on the test set. These differences show that the evaluation period affects model performance. Therefore, both the existing and new models must be evaluated on the same latest validation window. I also use a minimum improvement threshold of 0.5% before replacing the existing model to avoid promoting a model because of a very small or insignificant improvement.