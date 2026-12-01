"""Week 3, Step 16: open the test set ONCE for the winning models.

Do not tune anything after looking at these numbers.
"""

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import brier_score_loss, roc_auc_score

from data_loader import get_feature_cols, get_training_rows, load_all, time_split
from metrics import get_metrics
from models import METRICS, fit_rf, fit_ridge_cv

df = get_training_rows(load_all())
train, val, test = time_split(df)
cols = [c for c in get_feature_cols(df) if c != "day"]
print(f"TEST SET: {len(test)} rows, {test['time'].min()} to {test['time'].max()}\n")

# ---------------- six numeric metrics ----------------
winners = pd.read_csv("docs/winners.csv")
rows = []
for w in winners.itertuples():
    family, version = w.winner.split()
    change = version == "B"
    now, target = w.metric, METRICS[w.metric]

    if family == "Ridge":
        predict, _ = fit_ridge_cv(train, cols, now, target, change=change)
    elif family == "RF":
        predict = fit_rf(train, cols, now, target, change=change)
    else:
        raise SystemExit(f"{w.winner}: this script only handles Ridge and RF winners")

    y = test[target].to_numpy()
    for name, pred in (("baseline", test[now].to_numpy()), (w.winner, predict(test))):
        m = get_metrics(y, pred)
        rows.append({"metric": now, "model": name, **m, "bias": float((pred - y).mean())})

table = pd.DataFrame(rows)
base = table[table["model"] == "baseline"].set_index("metric")["RMSE"]
table["rmse_gain_pct"] = 100 * (table["metric"].map(base) - table["RMSE"]) / table["metric"].map(base)
table.to_csv("docs/test_results.csv", index=False)
print("NUMERIC METRICS (test set)")
print(table.round(3).to_string(index=False))

# ---------------- rain yes/no ----------------
RAIN = "target_rain_24h"
y_tr, y_te = train[RAIN].to_numpy(), test[RAIN].to_numpy()
forest = RandomForestClassifier(n_estimators=200, max_depth=6, min_samples_leaf=20,
                                n_jobs=-1, random_state=42).fit(train[cols], y_tr)
probs = {
    "persistence (rain now?)": (test["precipitation_mm"] > 0.1).astype(float).to_numpy(),
    "climatology (train rate)": np.full(len(test), y_tr.mean()),
    "Random Forest": forest.predict_proba(test[cols])[:, 1],
}
brier_ref = brier_score_loss(y_te, probs["climatology (train rate)"])
rain_rows = []
for name, p in probs.items():
    brier = brier_score_loss(y_te, p)
    auc = roc_auc_score(y_te, p) if len(np.unique(y_te)) == 2 else float("nan")
    rain_rows.append({"model": name, "Brier": brier, "Brier_skill": 1 - brier / brier_ref, "ROC_AUC": auc})
rain_table = pd.DataFrame(rain_rows)
rain_table.to_csv("docs/test_rain.csv", index=False)
print(f"\nRAIN YES/NO (test set, rainy share {y_te.mean():.3f})")
print(rain_table.round(3).to_string(index=False))

# ---------------- wind direction ----------------
def mean_angle_error(true_s, true_c, pred_s, pred_c):
    """Mean absolute angle error in degrees, the short way around the circle."""
    diff = np.abs(np.degrees(np.arctan2(true_s, true_c))
                  - np.degrees(np.arctan2(pred_s, pred_c))) % 360
    return float(np.minimum(diff, 360 - diff).mean())


T_SIN, T_COS = "target_wind_sin_24h", "target_wind_cos_24h"
ts, tc = test[T_SIN].to_numpy(), test[T_COS].to_numpy()
ridge_s, _ = fit_ridge_cv(train, cols, "wind_dir_sin", T_SIN, change=False)
ridge_c, _ = fit_ridge_cv(train, cols, "wind_dir_cos", T_COS, change=False)
wind = {
    "baseline (direction now)": (test["wind_dir_sin"].to_numpy(), test["wind_dir_cos"].to_numpy()),
    "climatology (train mean)": (np.full(len(test), train[T_SIN].mean()), np.full(len(test), train[T_COS].mean())),
    "Ridge A": (ridge_s(test), ridge_c(test)),
}
wind_table = pd.DataFrame([{"model": n, "angle_error_deg": mean_angle_error(ts, tc, ps, pc)}
                           for n, (ps, pc) in wind.items()])
wind_table.to_csv("docs/test_wind_direction.csv", index=False)
print("\nWIND DIRECTION (test set). Random guess is about 90 degrees.")
print(wind_table.round(2).to_string(index=False))
print("\nSaved docs/test_results.csv, docs/test_rain.csv, docs/test_wind_direction.csv")