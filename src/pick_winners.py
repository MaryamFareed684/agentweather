"""Week 3, Step 15: pick the winner per metric, then draw two pictures."""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

TOLERANCE = 0.02                      # within 2% of the best RMSE = a tie
COMPLEXITY = {"Ridge": 1, "RF": 2, "Prophet": 3, "LSTM": 4}   # simpler is better
WEEK_START = pd.Timestamp("2026-08-10", tz="UTC")             # week to draw

table = pd.read_csv("docs/model_comparison.csv")

winners = []
for metric, g in table.groupby("metric", sort=False):
    base = g[g["model"] == "baseline"].iloc[0]
    models = g[g["model"] != "baseline"].copy()
    close = models[models["RMSE"] <= models["RMSE"].min() * (1 + TOLERANCE)].copy()
    close["complexity"] = close["model"].str.split().str[0].map(COMPLEXITY)
    pick = close.sort_values(["complexity", "RMSE"]).iloc[0]
    winners.append({
        "metric": metric, "winner": pick["model"], "RMSE": pick["RMSE"],
        "baseline_RMSE": base["RMSE"],
        "gain_pct": 100 * (base["RMSE"] - pick["RMSE"]) / base["RMSE"],
        "beats_baseline": bool(pick["RMSE"] < base["RMSE"]),
        "tied_with": ", ".join(close["model"][close["model"] != pick["model"]]),
    })

winners_df = pd.DataFrame(winners)
winners_df.to_csv("docs/winners.csv", index=False)
print("WINNERS (rule: best RMSE, ties within 2% go to the simpler model)")
print(winners_df.round(3).to_string(index=False))

# ---------------- pictures ----------------
preds = pd.read_parquet("data/cache/val_predictions.parquet")

# 1) predicted vs actual for one week
fig, axes = plt.subplots(3, 2, figsize=(14, 10))
for ax, w in zip(axes.ravel(), winners_df.itertuples()):
    sub = preds[(preds["metric"] == w.metric) & preds["model"].isin(["baseline", w.winner])]
    wide = sub.pivot(index="time", columns="model", values="pred")
    actual = sub[sub["model"] == "baseline"].set_index("time")["actual"].reindex(wide.index)
    mask = (wide.index >= WEEK_START) & (wide.index < WEEK_START + pd.Timedelta(days=7))
    x = wide.index[mask] + pd.Timedelta(hours=24)       # the time being predicted
    ax.plot(x, actual[mask], color="black", label="actual")
    ax.plot(x, wide.loc[mask, "baseline"], color="gray", linestyle="--", label="baseline")
    ax.plot(x, wide.loc[mask, w.winner], color="tab:blue", label=w.winner)
    ax.set_title(f"{w.metric}  (winner: {w.winner})")
    ax.legend(fontsize=8)
fig.suptitle("Predicted vs actual, one validation week")
fig.autofmt_xdate()
fig.tight_layout()
fig.savefig("docs/pred_vs_actual_week.png", dpi=150)

# 2) error by hour of day (Pakistan time = UTC + 5) of the predicted hour
fig, axes = plt.subplots(3, 2, figsize=(14, 10))
for ax, w in zip(axes.ravel(), winners_df.itertuples()):
    sub = preds[(preds["metric"] == w.metric) & preds["model"].isin(["baseline", w.winner])].copy()
    sub["hour"] = (sub["time"] + pd.Timedelta(hours=29)).dt.hour    # +24 h +5 h
    sub["sq"] = (sub["pred"] - sub["actual"]) ** 2
    rmse = sub.groupby(["hour", "model"])["sq"].mean().pow(0.5).unstack("model")
    ax.plot(rmse.index, rmse["baseline"], color="gray", linestyle="--", label="baseline")
    ax.plot(rmse.index, rmse[w.winner], color="tab:blue", label=w.winner)
    ax.set_title(f"{w.metric}: RMSE by hour of day (Pakistan time)")
    ax.set_xlabel("hour")
    ax.legend(fontsize=8)
fig.tight_layout()
fig.savefig("docs/error_by_hour.png", dpi=150)

print("\nSaved docs/winners.csv, docs/pred_vs_actual_week.png, docs/error_by_hour.png")