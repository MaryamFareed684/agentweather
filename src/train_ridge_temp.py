"""Week 3, Step 3: first model (Ridge) for temperature only."""

from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from data_loader import get_feature_cols, get_training_rows, load_all, time_split
from metrics import get_metrics

TARGET = "target_temperature_c_24h"
NOW_COL = "temperature_c"          # the naive baseline uses today's value

df = get_training_rows(load_all())
train, val, test = time_split(df)
feature_cols = get_feature_cols(df)

X_train, y_train = train[feature_cols], train[TARGET]
X_val, y_val = val[feature_cols], val[TARGET]

# The scaler is fitted inside fit(), on the training rows only
model = make_pipeline(StandardScaler(), Ridge(alpha=1.0))
model.fit(X_train, y_train)

results = {
    "baseline  train": get_metrics(y_train, train[NOW_COL]),
    "baseline  valid": get_metrics(y_val, val[NOW_COL]),
    "ridge     train": get_metrics(y_train, model.predict(X_train)),
    "ridge     valid": get_metrics(y_val, model.predict(X_val)),
}

print(f"Target: {TARGET}   inputs: {len(feature_cols)} columns\n")
print(f"{'':17s} {'RMSE':>7s} {'MAE':>7s} {'R2':>7s}")
for name, m in results.items():
    print(f"{name:17s} {m['RMSE']:7.3f} {m['MAE']:7.3f} {m['R2']:7.3f}")

base = results["baseline  valid"]["RMSE"]
ridge = results["ridge     valid"]["RMSE"]
print(f"\nRidge vs baseline on validation: RMSE {base:.3f} -> {ridge:.3f} "
      f"({100 * (base - ridge) / base:+.1f}% better)")