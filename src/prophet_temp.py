"""Week 3, Step 7: Prophet (statistical model) for temperature.

Day by day: fit on the last 60 days before midnight of day D, forecast the
24 hours of day D+1, compare with the truth, then move to the next day.
Baseline and Random Forest are scored on exactly the same rows.
"""

import logging

import numpy as np
import pandas as pd
from prophet import Prophet
from sklearn.ensemble import RandomForestRegressor

from data_loader import get_feature_cols, get_training_rows, load_all, time_split
from metrics import get_metrics

logging.getLogger("cmdstanpy").setLevel(logging.WARNING)
logging.getLogger("prophet").setLevel(logging.WARNING)

TARGET = "target_temperature_c_24h"
NOW_COL = "temperature_c"
N_DAYS = 30          # how many validation days to score (Prophet is slow)
WINDOW_DAYS = 60     # how much recent history Prophet may look at

df = get_training_rows(load_all())
train, val, test = time_split(df)
cols_no_day = [c for c in get_feature_cols(df) if c != "day"]

# The temperature as one hourly series (UTC time as index)
series = df.set_index("time")[NOW_COL]

# Random Forest A (default settings, no 'day'), trained on the training part only
rf = RandomForestRegressor(n_estimators=100, max_depth=8, min_samples_leaf=5,
                           n_jobs=-1, random_state=42)
rf.fit(train[cols_no_day], train[TARGET])
rf_val = pd.Series(rf.predict(val[cols_no_day]), index=val["time"])

first_midnight = val["time"].min().ceil("D")
origins = pd.date_range(first_midnight, periods=N_DAYS, freq="D")

actual, base, rf_pred, prophet_pred = [], [], [], []

for i, origin in enumerate(origins, start=1):
    # Prophet only sees the 60 days BEFORE this midnight
    hist = series[(series.index >= origin - pd.Timedelta(days=WINDOW_DAYS))
                  & (series.index < origin)]
    hist_df = pd.DataFrame({"ds": hist.index.tz_localize(None), "y": hist.values})

    model = Prophet(daily_seasonality=True, weekly_seasonality=False,
                    yearly_seasonality=False)
    model.fit(hist_df)

    # The 24 rows of day D (hours 0..23). Their targets are the 24 hours of day D+1.
    row_times = pd.date_range(origin, periods=24, freq="h")
    target_times = row_times + pd.Timedelta(hours=24)

    future = pd.DataFrame({"ds": target_times.tz_localize(None)})
    prophet_pred.append(model.predict(future)["yhat"].to_numpy())

    actual.append(series.loc[target_times].to_numpy())
    base.append(series.loc[row_times].to_numpy())      # baseline: today's value
    rf_pred.append(rf_val.loc[row_times].to_numpy())   # Random Forest A

    if i % 5 == 0:
        print(f"  done {i}/{N_DAYS} days")

actual = np.concatenate(actual)
results = {
    "baseline": np.concatenate(base),
    "RF A": np.concatenate(rf_pred),
    "Prophet": np.concatenate(prophet_pred),
}

print(f"\nSame {len(actual)} rows for every model "
      f"({N_DAYS} days from {first_midnight.date()})")
print(f"{'':10s} {'RMSE':>7s} {'MAE':>7s} {'R2':>7s} {'bias':>7s}")
for name, pred in results.items():
    m = get_metrics(actual, pred)
    print(f"{name:10s} {m['RMSE']:7.3f} {m['MAE']:7.3f} {m['R2']:7.3f} {float((pred - actual).mean()):7.3f}")