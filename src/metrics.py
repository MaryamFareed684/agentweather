"""Scores for AgentWeather models (Week 3)."""

import numpy as np
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score


def get_metrics(y_true, y_pred):
    """Score a forecast with RMSE, MAE and R2.

    In: the real values and the predicted values (same length).
    Out: dict with 'RMSE', 'MAE' and 'R2'.
        RMSE and MAE are in the metric's own unit (lower is better).
        R2: 1 is perfect, 0 is no better than guessing the average.
    """
    return {
        "RMSE": float(np.sqrt(mean_squared_error(y_true, y_pred))),
        "MAE": float(mean_absolute_error(y_true, y_pred)),
        "R2": float(r2_score(y_true, y_pred)),
    }