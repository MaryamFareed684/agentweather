"""Calibrate the data drift threshold.

For every 7-day window in our data, compare it with the 28 days before it
(the 'recent weeks' reference). This shows how big the scores are in NORMAL weeks.
Then the same test is run on the newest week, with an injected shift.
"""
import numpy as np
import pandas as pd
from scipy.stats import ks_2samp

from agents.drift_agent import DRIFT_FEATURES, psi
from data_loader import load_all

DAY = pd.Timedelta(days=1)

df = load_all(use_cache=False)
df["time"] = pd.to_datetime(df["time"], utc=True)
first, last = df["time"].min(), df["time"].max()


def scores_at(end, shift=None):
    live = df[(df["time"] > end - 7 * DAY) & (df["time"] <= end)].copy()
    ref = df[(df["time"] > end - 35 * DAY) & (df["time"] <= end - 7 * DAY)]
    for column, amount in (shift or {}).items():
        live[column] = live[column] + amount
    out = {}
    for f in DRIFT_FEATURES:
        r, l = ref[f].dropna().to_numpy(), live[f].dropna().to_numpy()
        out[f] = (float(ks_2samp(l, r).statistic), psi(r, l))
    return out


# every week in the data
history = []
end = last
while end - 35 * DAY >= first:
    history.append(scores_at(end))
    end -= 7 * DAY
print(f"Windows tested: {len(history)} (one per week)\n")

print("NORMAL WEEKS: how big are the scores? (KS / PSI)")
print(f"  {'feature':18} {'median':>13} {'90th pct':>13} {'95th pct':>13} {'max':>13}")
for f in DRIFT_FEATURES:
    ks = np.array([h[f][0] for h in history])
    ps = np.array([h[f][1] for h in history])
    cells = [f"{np.median(ks):.2f}/{np.median(ps):.2f}", f"{np.quantile(ks, .9):.2f}/{np.quantile(ps, .9):.2f}",
             f"{np.quantile(ks, .95):.2f}/{np.quantile(ps, .95):.2f}", f"{ks.max():.2f}/{ps.max():.2f}"]
    print(f"  {f:18} " + " ".join(f"{c:>13}" for c in cells))

now = scores_at(last)
injected = scores_at(last, {"temperature_c": 10, "us_aqi": 80})
print("\nNEWEST WEEK (KS / PSI)           real        injected (+10 C, AQI +80)")
for f in DRIFT_FEATURES:
    print(f"  {f:18} {now[f][0]:6.2f}/{now[f][1]:5.2f}      {injected[f][0]:6.2f}/{injected[f][1]:5.2f}")