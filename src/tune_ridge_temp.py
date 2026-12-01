"""Week 3, Step 4: tune Ridge with TimeSeriesSplit, and try 'predict the change'."""

from sklearn.linear_model import Ridge
from sklearn.model_selection import GridSearchCV, TimeSeriesSplit
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from data_loader import get_feature_cols, get_training_rows, load_all, time_split
from metrics import get_metrics

TARGET = "target_temperature_c_24h"
NOW_COL = "temperature_c"
ALPHAS = [0.1, 1, 10, 100, 1000, 10000]

df = get_training_rows(load_all())
train, val, test = time_split(df)
feature_cols = get_feature_cols(df)

X_train, y_train = train[feature_cols], train[TARGET]
X_val, y_val = val[feature_cols], val[TARGET]

# Past -> future splits INSIDE the training period (never random)
cv = TimeSeriesSplit(n_splits=5, gap=24)


def fit_ridge(X, y):
    """Try every alpha with TimeSeriesSplit and return the fitted search.

    The scaler sits inside the pipeline, so in every fold it is fitted on
    that fold's training part only.
    """
    pipe = make_pipeline(StandardScaler(), Ridge())
    search = GridSearchCV(pipe, {"ridge__alpha": ALPHAS}, cv=cv,
                          scoring="neg_root_mean_squared_error")
    search.fit(X, y)
    return search


# Version A: predict the temperature itself
search_a = fit_ridge(X_train, y_train)
pred_a = search_a.predict(X_val)

# Version B: predict the CHANGE in 24 hours, then add today's value back
y_train_change = y_train - train[NOW_COL]
search_b = fit_ridge(X_train, y_train_change)
pred_b = val[NOW_COL] + search_b.predict(X_val)

rows = {
    "baseline": val[NOW_COL],
    "ridge A (value)": pred_a,
    "ridge B (change)": pred_b,
}

print(f"Best alpha  A: {search_a.best_params_['ridge__alpha']}   "
      f"B: {search_b.best_params_['ridge__alpha']}")
print(f"CV RMSE     A: {-search_a.best_score_:.3f}   B: {-search_b.best_score_:.3f}  "
      "(inside the training period)\n")

print(f"{'VALIDATION':18s} {'RMSE':>7s} {'MAE':>7s} {'R2':>7s} {'bias':>7s}")
for name, pred in rows.items():
    m = get_metrics(y_val, pred)
    bias = float((pred - y_val).mean())
    print(f"{name:18s} {m['RMSE']:7.3f} {m['MAE']:7.3f} {m['R2']:7.3f} {bias:7.3f}")