"""Check the naive baseline and the time split (Week 3, Step 2)."""

import pandas as pd

from data_loader import get_training_rows, load_all, time_split
from feature_pipeline import TARGETS
from metrics import get_metrics

df = get_training_rows(load_all())
train, val, test = time_split(df)

print("TIME SPLIT")
for name, part in (("train", train), ("validation", val), ("test", test)):
    print(f"  {name:10s} {len(part):5d} rows  {part['time'].min()}  to  {part['time'].max()}")

# Naive baseline: "tomorrow = right now".
# The prediction for the target (value 24 h later) is simply today's value.
week2 = pd.read_csv("docs/baseline_metrics.csv").set_index("metric")

print("\nCHECK 1: all rows, must match your Week 2 baseline_metrics.csv")
for target, source in TARGETS.items():
    m = get_metrics(df[target], df[source])
    same = (round(m["RMSE"], 3) == week2.loc[source, "RMSE"]
            and round(m["MAE"], 3) == week2.loc[source, "MAE"])
    print(f"  {source:18s} RMSE {m['RMSE']:.3f}  MAE {m['MAE']:.3f}  matches Week 2: {same}")

print("\nCHECK 2: baseline on the VALIDATION part only (the score to beat)")
for target, source in TARGETS.items():
    m = get_metrics(val[target], val[source])
    print(f"  {source:18s} RMSE {m['RMSE']:.3f}  MAE {m['MAE']:.3f}  R2 {m['R2']:.3f}")