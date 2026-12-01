"""Week 3, Step 13: Prophet for every metric, then one fair table on the same rows."""

from pathlib import Path

import pandas as pd

from data_loader import get_training_rows, load_all, time_split
from metrics import get_metrics
from models import METRICS, prophet_day_by_day

# Physical limits for the forecast (None = no limit)
LIMITS = {
    "us_aqi": (0, None), "temperature_c": (None, None), "humidity_pct": (0, 100),
    "uv_index": (0, None), "precipitation_mm": (0, None), "wind_speed_ms": (0, None),
}

df = get_training_rows(load_all())
train, val, test = time_split(df)

first_midnight = val["time"].min().ceil("D")
last_hour = val["time"].max() + pd.Timedelta(hours=1)
n_days = int((last_hour.floor("D") - first_midnight).days)
print(f"Prophet: {n_days} days from {first_midnight.date()}, {len(METRICS)} metrics")

preds = pd.read_parquet("data/cache/val_predictions.parquet")
preds = preds[preds["model"] != "Prophet"]          # so this script can be re-run

prophet_parts = []
for now in METRICS:
    series = df.set_index("time")[now]
    p = prophet_day_by_day(series, first_midnight, n_days)

    low, high = LIMITS[now]
    p["pred"] = p["pred"].clip(lower=low, upper=high)
    p["metric"], p["model"] = now, "Prophet"

    truth = preds[(preds["metric"] == now) & (preds["model"] == "baseline")][["time", "actual"]]
    p = p.merge(truth, on="time", how="inner")
    assert len(p) == n_days * 24, f"{now}: expected {n_days * 24} rows, got {len(p)}"
    prophet_parts.append(p)
    print(f"  {now}: done")

all_preds = pd.concat([preds] + prophet_parts, ignore_index=True)
all_preds.to_parquet("data/cache/val_predictions.parquet", index=False)

# Score every model on exactly the rows Prophet covers
common_times = prophet_parts[0]["time"]
rows = []
for now in METRICS:
    sub = all_preds[(all_preds["metric"] == now) & all_preds["time"].isin(common_times)]
    for model, g in sub.groupby("model", sort=False):
        m = get_metrics(g["actual"], g["pred"])
        rows.append({"metric": now, "model": model, **m,
                     "bias": float((g["pred"] - g["actual"]).mean())})

table = pd.DataFrame(rows)
base = table[table["model"] == "baseline"].set_index("metric")["RMSE"]
table["rmse_gain_pct"] = 100 * (table["metric"].map(base) - table["RMSE"]) / table["metric"].map(base)
table.to_csv("docs/model_comparison.csv", index=False)

lines = [
    "# Model comparison (validation period, same rows for every model)",
    "",
    f"Rows per model: {n_days * 24} ({n_days} days from {first_midnight.date()}). "
    "Lower RMSE and MAE are better. Gain is the RMSE improvement over the naive baseline.",
    "",
]
for now in METRICS:
    lines += [f"## {now}", "",
              "| model | RMSE | MAE | R2 | bias | gain vs baseline |",
              "|---|---|---|---|---|---|"]
    for r in table[table["metric"] == now].itertuples():
        lines.append(f"| {r.model} | {r.RMSE:.3f} | {r.MAE:.3f} | {r.R2:.3f} "
                     f"| {r.bias:.3f} | {r.rmse_gain_pct:+.1f}% |")
    lines.append("")
Path("docs/model_comparison.md").write_text("\n".join(lines), encoding="utf-8")

for now in METRICS:
    print(f"\n=== {now} ===")
    print(table[table["metric"] == now].drop(columns="metric").round(3).to_string(index=False))
print("\nSaved docs/model_comparison.csv and docs/model_comparison.md")