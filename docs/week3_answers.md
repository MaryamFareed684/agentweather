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

