"""Failure test: one hour is missing, or one hour is twice in the hourly data."""
import pandas as pd

from feature_pipeline import check_hourly_index

times = pd.date_range("2026-12-01 00:00", periods=48, freq="h", tz="UTC")
good = pd.DataFrame({"time": times, "temperature_c": range(48)})

print("TEST A: complete data (48 hours)")
print("  result:", check_hourly_index(good))

missing = good.drop(index=20).reset_index(drop=True)       # hour 20 is gone
print("\nTEST B: one hour missing")
print("  result:", check_hourly_index(missing))

doubled = pd.concat([good, good.iloc[[5]]]).sort_values("time").reset_index(drop=True)
print("\nTEST C: one hour twice")
print("  result:", check_hourly_index(doubled))