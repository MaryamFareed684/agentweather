"""Week 3, Step 14: the two special targets - rain yes/no and wind direction."""

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from data_loader import get_feature_cols, get_training_rows, load_all, time_split
from metrics import get_metrics
from models import fit_rf, fit_ridge_cv

df = get_training_rows(load_all())
train, val, test = time_split(df)
cols = [c for c in get_feature_cols(df) if c != "day"]

# ------------------------------------------------------------------
# Part 1: rain yes/no, scored as a probability
# ------------------------------------------------------------------
RAIN = "target_rain_24h"
y_tr, y_va = train[RAIN].to_numpy(), val[RAIN].to_numpy()
print(f"Share of rainy hours: train {y_tr.mean():.3f}   validation {y_va.mean():.3f}\n")

logit = make_pipeline(StandardScaler(), LogisticRegression(C=0.1, max_iter=2000))
logit.fit(train[cols], y_tr)

forest = RandomForestClassifier(n_estimators=200, max_depth=6, min_samples_leaf=20,
                                n_jobs=-1, random_state=42)
forest.fit(train[cols], y_tr)

probs = {
    "persistence (rain now?)": (val["precipitation_mm"] > 0.1).astype(float).to_numpy(),
    "climatology (train rate)": np.full(len(val), y_tr.mean()),
    "Logistic regression": logit.predict_proba(val[cols])[:, 1],
    "Random Forest": forest.predict_proba(val[cols])[:, 1],
}
brier_ref = brier_score_loss(y_va, probs["climatology (train rate)"])

rain_rows = []
for name, p in probs.items():
    brier = brier_score_loss(y_va, p)
    rain_rows.append({"model": name, "Brier": brier,
                      "Brier_skill": 1 - brier / brier_ref,
                      "ROC_AUC": roc_auc_score(y_va, p)})
rain_table = pd.DataFrame(rain_rows)
print("RAIN YES/NO (validation). Brier: lower is better. Skill > 0 beats climatology. AUC 0.5 = coin flip.")
print(rain_table.round(3).to_string(index=False))
rain_table.to_csv("docs/rain_comparison.csv", index=False)


# ------------------------------------------------------------------
# Part 2: wind direction through sine and cosine
# ------------------------------------------------------------------
def mean_angle_error(true_s, true_c, pred_s, pred_c):
    """Mean absolute angle error in degrees, the short way around the circle."""
    diff = np.abs(np.degrees(np.arctan2(true_s, true_c))
                  - np.degrees(np.arctan2(pred_s, pred_c))) % 360
    return float(np.minimum(diff, 360 - diff).mean())


T_SIN, T_COS = "target_wind_sin_24h", "target_wind_cos_24h"
true_s, true_c = val[T_SIN].to_numpy(), val[T_COS].to_numpy()

candidates = {
    "baseline (direction now)": (val["wind_dir_sin"].to_numpy(), val["wind_dir_cos"].to_numpy()),
    "climatology (train mean)": (np.full(len(val), train[T_SIN].mean()),
                                 np.full(len(val), train[T_COS].mean())),
}
for change, tag in ((False, "A"), (True, "B")):
    ridge_s, _ = fit_ridge_cv(train, cols, "wind_dir_sin", T_SIN, change=change)
    ridge_c, _ = fit_ridge_cv(train, cols, "wind_dir_cos", T_COS, change=change)
    candidates[f"Ridge {tag}"] = (ridge_s(val), ridge_c(val))
    candidates[f"RF {tag}"] = (
        fit_rf(train, cols, "wind_dir_sin", T_SIN, change=change)(val),
        fit_rf(train, cols, "wind_dir_cos", T_COS, change=change)(val),
    )

wind_rows = []
for name, (ps, pc) in candidates.items():
    wind_rows.append({
        "model": name,
        "RMSE_sin": get_metrics(true_s, ps)["RMSE"],
        "RMSE_cos": get_metrics(true_c, pc)["RMSE"],
        "angle_error_deg": mean_angle_error(true_s, true_c, ps, pc),
    })
wind_table = pd.DataFrame(wind_rows)
print("\nWIND DIRECTION (validation). Random guess is about 90 degrees.")
print(wind_table.round(3).to_string(index=False))
wind_table.to_csv("docs/wind_direction_comparison.csv", index=False)
print("\nSaved docs/rain_comparison.csv and docs/wind_direction_comparison.csv")