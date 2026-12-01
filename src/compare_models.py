"""Week 3: score every model on the validation period, for every metric."""

import numpy as np
import pandas as pd

from data_loader import get_feature_cols, get_training_rows, load_all, time_split
from metrics import get_metrics
from models import METRICS, fit_lstm, fit_rf, fit_ridge_cv
from sequences import build_sequences

METRICS_TO_RUN = list(METRICS)       # all six metrics

df = get_training_rows(load_all())
train, val, test = time_split(df)
cols = [c for c in get_feature_cols(df) if c != "day"]

rows = []
all_preds = []          # every prediction, saved for plots and later steps
for now in METRICS_TO_RUN:
    target = METRICS[now]
    y_val = val[target].to_numpy()
    print(f"\n=== {now} ===")

    preds = {"baseline": val[now].to_numpy()}

    # A = predict the value, B = predict the change from today
    for change, tag in ((False, "A"), (True, "B")):
        predict, alpha = fit_ridge_cv(train, cols, now, target, change=change)
        preds[f"Ridge {tag}"] = predict(val)
        preds[f"RF {tag}"] = fit_rf(train, cols, now, target, change=change)(val)
        print(f"  Ridge {tag}: best alpha {alpha}")

    data, _ = build_sequences(df, train, val, test, target=target, now_col=now)
    assert (data["val"]["time"].to_numpy() == val["time"].to_numpy()).all(), "rows differ"
    for change, tag in ((False, "A"), (True, "B")):
        predict, info = fit_lstm(data, change=change)
        preds[f"LSTM {tag}"] = predict("val")
        print(f"  LSTM {tag}: best epoch {info['best_epoch']}")

    base_rmse = get_metrics(y_val, preds["baseline"])["RMSE"]
    part = []
    for model_name, pred in preds.items():
        m = get_metrics(y_val, pred)
        part.append({"metric": now, "model": model_name, **m,
                     "bias": float((pred - y_val).mean()),
                     "rmse_gain_pct": 100 * (base_rmse - m["RMSE"]) / base_rmse})
        rows += part
    for model_name, pred in preds.items():
        all_preds.append(pd.DataFrame({
            "time": val["time"].to_numpy(), "metric": now, "model": model_name,
            "actual": y_val, "pred": np.asarray(pred, dtype=float),
        }))

    print(pd.DataFrame(part).drop(columns="metric").round(3).to_string(index=False))
    pd.DataFrame(rows).to_csv("docs/model_comparison.csv", index=False)   # save as we go

print("\nSaved docs/model_comparison.csv")

pd.concat(all_preds).to_parquet("data/cache/val_predictions.parquet", index=False)
print("Saved data/cache/val_predictions.parquet")