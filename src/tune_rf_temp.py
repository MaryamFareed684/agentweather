"""Week 3, Step 6: drop 'day', tune the Random Forest with TimeSeriesSplit."""

import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import GridSearchCV, TimeSeriesSplit

from data_loader import get_feature_cols, get_training_rows, load_all, time_split
from metrics import get_metrics

TARGET = "target_temperature_c_24h"
NOW_COL = "temperature_c"

df = get_training_rows(load_all())
train, val, test = time_split(df)
feature_cols = get_feature_cols(df)
cols_no_day = [c for c in feature_cols if c != "day"]   # 'day of month' means nothing physically

y_train, y_val = train[TARGET], val[TARGET]
y_train_change = y_train - train[NOW_COL]


def make_rf(**changes):
    """Random Forest with our small default settings (change any of them)."""
    params = dict(n_estimators=100, max_depth=8, min_samples_leaf=5,
                  n_jobs=-1, random_state=42)
    params.update(changes)
    return RandomForestRegressor(**params)


def show(name, y_true, y_pred):
    """Print one result line: RMSE, MAE, R2 and bias."""
    m = get_metrics(y_true, y_pred)
    bias = float((pd.Series(y_pred, index=y_true.index) - y_true).mean())
    print(f"{name:22s} {m['RMSE']:7.3f} {m['MAE']:7.3f} {m['R2']:7.3f} {bias:7.3f}")


header = f"{'':22s} {'RMSE':>7s} {'MAE':>7s} {'R2':>7s} {'bias':>7s}"

print("PART 1: validation, with and without 'day' (fixed settings)")
print(header)
show("baseline", y_val, val[NOW_COL])
for label, cols in (("with day", feature_cols), ("no day", cols_no_day)):
    a = make_rf().fit(train[cols], y_train)
    b = make_rf().fit(train[cols], y_train_change)
    show(f"RF A {label}", y_val, a.predict(val[cols]))
    show(f"RF B {label}", y_val, val[NOW_COL] + b.predict(val[cols]))

print("\nPART 2: tuning (without 'day'), grid checked with TimeSeriesSplit")
GRID = {"max_depth": [4, 8, 12], "min_samples_leaf": [5, 20, 50]}
cv = TimeSeriesSplit(n_splits=5, gap=24)


def tune(y):
    """Try every setting combination inside the training period."""
    search = GridSearchCV(make_rf(), GRID, cv=cv,
                          scoring="neg_root_mean_squared_error", n_jobs=1)
    search.fit(train[cols_no_day], y)
    return search


search_a = tune(y_train)
search_b = tune(y_train_change)
print("Best settings A:", search_a.best_params_, f" CV RMSE {-search_a.best_score_:.3f}")
print("Best settings B:", search_b.best_params_, f" CV RMSE {-search_b.best_score_:.3f}")

print()
print(header)
show("baseline valid", y_val, val[NOW_COL])
show("tuned A train", y_train, search_a.predict(train[cols_no_day]))
show("tuned A valid", y_val, search_a.predict(val[cols_no_day]))
show("tuned B train", y_train, train[NOW_COL] + search_b.predict(train[cols_no_day]))
show("tuned B valid", y_val, val[NOW_COL] + search_b.predict(val[cols_no_day]))