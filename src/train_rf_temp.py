"""Week 3, Step 5: Random Forest for temperature, plus feature importance."""

import pandas as pd
from sklearn.ensemble import RandomForestRegressor

from data_loader import get_feature_cols, get_training_rows, load_all, time_split
from metrics import get_metrics

TARGET = "target_temperature_c_24h"
NOW_COL = "temperature_c"

df = get_training_rows(load_all())
train, val, test = time_split(df)
feature_cols = get_feature_cols(df)

X_train, y_train = train[feature_cols], train[TARGET]
X_val, y_val = val[feature_cols], val[TARGET]


def make_rf():
    """A small Random Forest (fast to train, hard to overfit)."""
    return RandomForestRegressor(
        n_estimators=100, max_depth=8, min_samples_leaf=5,
        n_jobs=-1, random_state=42,
    )


# Version A: predict the value.  Version B: predict the change, then add today's value
rf_a = make_rf().fit(X_train, y_train)
rf_b = make_rf().fit(X_train, y_train - train[NOW_COL])

cases = {
    "baseline  train": (y_train, train[NOW_COL]),
    "baseline  valid": (y_val, val[NOW_COL]),
    "RF A      train": (y_train, rf_a.predict(X_train)),
    "RF A      valid": (y_val, rf_a.predict(X_val)),
    "RF B      train": (y_train, train[NOW_COL] + rf_b.predict(X_train)),
    "RF B      valid": (y_val, val[NOW_COL] + rf_b.predict(X_val)),
}

print(f"{'':17s} {'RMSE':>7s} {'MAE':>7s} {'R2':>7s} {'bias':>7s}")
for name, (y_true, y_pred) in cases.items():
    m = get_metrics(y_true, y_pred)
    bias = float((pd.Series(y_pred, index=y_true.index) - y_true).mean())
    print(f"{name:17s} {m['RMSE']:7.3f} {m['MAE']:7.3f} {m['R2']:7.3f} {bias:7.3f}")

print("\nTop 10 features of RF B (what helps to predict the change):")
importance = pd.Series(rf_b.feature_importances_, index=feature_cols)
print(importance.sort_values(ascending=False).head(10).round(3).to_string())