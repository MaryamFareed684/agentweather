"""AgentWeather explainability (Week 5): SHAP and LIME for the models in the Model Registry.

Run:   python src/explain.py
Makes: app/assets/explain/*.png and app/assets/explain/explain_summary.json
The dashboard only shows these files, so it never needs shap or lime installed.
"""
import json
import re
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

OUT_DIR = Path("app/assets/explain")
PKT = "Asia/Karachi"
INK, BLUE, WARM, BG, GRID, SLATE = "#12202C", "#1D5C8F", "#C0662A", "#E9EEF1", "#CBD5DB", "#566774"

# metric -> (label, kind, unit, short name for sentences)
METRICS = {
    "us_aqi": ("Air quality (AQI)", "regression", "AQI points", "air quality"),
    "temperature_c": ("Temperature", "regression", "°C", "temperature"),
    "rain_probability": ("Chance of rain", "classification", "percentage points", "chance of rain"),
}
BASE_NAMES = {"temperature_c": "temperature", "humidity_pct": "humidity", "precipitation_mm": "rain",
              "wind_speed_ms": "wind speed", "uv_index": "UV", "us_aqi": "air quality", "pm2_5": "PM2.5",
              "pressure_hpa": "pressure", "wind_dir_sin": "wind direction (sin)",
              "wind_dir_cos": "wind direction (cos)", "cloud_cover_pct": "cloud cover", "pm10": "PM10"}


def pretty(name: str) -> str:
    """'temperature_c_lag3h' -> 'temperature 3 h ago' (plain words for people)."""
    def base(b):
        return BASE_NAMES.get(b, b.replace("_", " "))
    for pattern, text in ((r"(.+)_lag(\d+)h", "{b} {n} h ago"), (r"(.+)_mean(\d+)h", "{b}, average of last {n} h"),
                          (r"(.+)_diff(\d+)h", "{b}, change in last {n} h")):
        m = re.fullmatch(pattern, name)
        if m:
            return text.format(b=base(m.group(1)), n=m.group(2))
    m = re.fullmatch(r"(.+)_imputed", name)
    if m:
        return f"{base(m.group(1))} was filled in"
    if name in BASE_NAMES:
        return f"{BASE_NAMES[name]} now"
    fixed = {"precip_sum_24h": "rain in the last 24 h", "hour_sin": "hour of day (sin)", "hour_cos": "hour of day (cos)",
             "month_sin": "month (sin)", "month_cos": "month (cos)", "hour": "hour of day", "month": "month",
             "day_of_week": "day of week"}
    return fixed.get(name, name.replace("_", " "))


def _style(ax):
    ax.set_facecolor(BG)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(colors=SLATE, labelsize=10, length=0)
    ax.xaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def _fig(height):
    fig, ax = plt.subplots(figsize=(8.6, height + 0.25), dpi=170)
    fig.patch.set_facecolor(BG)
    _style(ax)
    return fig, ax


def _inner(model):
    """Return (estimator, how to turn raw rows into what the estimator sees)."""
    est = model.estimator
    if hasattr(est, "steps"):                      # Pipeline: scaler(s) + the real model
        pre, final = est[:-1], est[-1]
        return final, lambda X: pd.DataFrame(pre.transform(X), columns=X.columns, index=X.index)
    return est, lambda X: X


def shap_values(model, kind, background, rows):
    """SHAP values of the real estimator. Out: (values [n, features], base value)."""
    import shap
    cols = list(model.cols)
    final, prep = _inner(model)
    if hasattr(final, "estimators_"):              # Random Forest
        explainer = shap.TreeExplainer(final)
        values = explainer.shap_values(prep(rows[cols]), check_additivity=False)
    else:                                          # Ridge (linear)
        explainer = shap.LinearExplainer(final, prep(background[cols]))
        values = explainer.shap_values(prep(rows[cols]))
    if isinstance(values, list):                   # older shap: one array per class
        values = values[-1]
    values = np.asarray(values)
    if values.ndim == 3:                           # newer shap: [n, features, classes]
        values = values[:, :, -1]
    base = float(np.ravel(explainer.expected_value)[-1])
    return values, base


def direction(x, s):
    """Does a higher feature value raise or lower the forecast?"""
    x, s = np.asarray(x, float), np.asarray(s, float)
    if np.std(x) < 1e-12 or np.std(s) < 1e-12:
        return "mixed"
    r = np.corrcoef(x, s)[0, 1]
    return "raises" if r > 0.2 else "lowers" if r < -0.2 else "mixed"


def plot_global(items, label, unit, path):
    top = items[:10][::-1]
    fig, ax = _fig(4.4)
    ax.barh([pretty(i["feature"]) for i in top], [i["mean_abs"] for i in top], color=BLUE, height=0.62)
    for y, i in enumerate(top):
        word = {"raises": "higher raises the forecast", "lowers": "higher lowers the forecast",
                "mixed": "no clear direction"}[i["direction"]]
        ax.text(i["mean_abs"], y, f"  {word}", va="center", fontsize=9.5, color=SLATE)
    ax.set_xlim(0, max(i["mean_abs"] for i in top) * 1.75)
    ax.set_xlabel(f"Average push on the {label} forecast ({unit})", color=SLATE, fontsize=10)
    fig.tight_layout()
    fig.savefig(path, facecolor=BG)
    plt.close(fig)


def plot_local(items, base, final_part, label, unit, path):
    top = sorted(items, key=lambda i: abs(i["shap"]))[-8:]
    fig, ax = _fig(4.2)
    ax.barh([f'{pretty(i["feature"])} = {i["value"]:.3g}' for i in top], [i["shap"] for i in top],
            color=[WARM if i["shap"] > 0 else BLUE for i in top], height=0.62)
    ax.axvline(0, color=INK, linewidth=1)
    ax.set_xlabel(f"Push on this forecast ({unit})\nThe model starts at {base:+.2f} and ends at {final_part:+.2f}\n"
                  "Orange pushes the forecast up, blue pushes it down", color=SLATE, fontsize=9.5)
    fig.tight_layout()
    fig.savefig(path, facecolor=BG)
    plt.close(fig)


def plot_lime(items, label, path):
    top = items[::-1]
    fig, ax = _fig(4.0)
    ax.barh([i["pretty"] for i in top], [i["weight"] for i in top],
            color=[WARM if i["weight"] > 0 else BLUE for i in top], height=0.62)
    ax.axvline(0, color=INK, linewidth=1)
    ax.set_xlabel(f"LIME: what pushes the {label} forecast up (orange) or down (blue)\n"
                  "Each bar is how much that input moves the answer.", color=SLATE, fontsize=9.5)
    fig.tight_layout()
    fig.savefig(path, facecolor=BG)
    plt.close(fig)


def lime_items(model, kind, train, row, n_features=8, n_samples=2500):
    from lime.lime_tabular import LimeTabularExplainer
    cols = list(model.cols)
    est = model.estimator
    names = sorted(cols, key=len, reverse=True)
    if kind == "classification":
        explainer = LimeTabularExplainer(train[cols].to_numpy(float), feature_names=cols, mode="classification",
                                         class_names=["no rain", "rain"], discretize_continuous=True, random_state=42)
        fn = lambda a: est.predict_proba(pd.DataFrame(a, columns=cols))
        exp = explainer.explain_instance(row[cols].to_numpy(float), fn, num_features=n_features,
                                         num_samples=n_samples, labels=(1,))
        pairs = exp.as_list(label=1)
    else:
        explainer = LimeTabularExplainer(train[cols].to_numpy(float), feature_names=cols, mode="regression",
                                         discretize_continuous=True, random_state=42)
        fn = lambda a: est.predict(pd.DataFrame(a, columns=cols))
        exp = explainer.explain_instance(row[cols].to_numpy(float), fn, num_features=n_features, num_samples=n_samples)
        pairs = exp.as_list()
    out = []
    for text, weight in pairs:
        raw = next((c for c in names if c in text), None)
        shown = text.replace(raw, pretty(raw)) if raw else text
        out.append(dict(feature=raw, text=text, pretty=shown, weight=float(weight) * (100.0 if kind == "classification" else 1.0)))
    return out


def explain_metric(metric, model, train, val, row, out_dir, version=None, n_rows=400):
    """Everything for one metric: SHAP (global + one forecast), LIME, plain sentences, three PNGs."""
    label, kind, unit, short = METRICS[metric]
    cols = list(model.cols)
    scale = 100.0 if kind == "classification" else 1.0
    change = bool(getattr(model, "change", False))
    sample = val.sample(min(n_rows, len(val)), random_state=0)
    background = train[cols].sample(min(100, len(train)), random_state=0)
    values, base = shap_values(model, kind, background, sample)
    values, base = values * scale, base * scale
    mean_abs = np.abs(values).mean(axis=0)
    order = np.argsort(mean_abs)[::-1]
    glob = [dict(feature=cols[j], pretty=pretty(cols[j]), mean_abs=float(mean_abs[j]),
                 direction=direction(sample[cols[j]], values[:, j])) for j in order[:10]]

    one = pd.DataFrame([row[cols]])
    lv, lb = shap_values(model, kind, background, one)
    lv, lb = lv[0] * scale, lb * scale
    local_all = [dict(feature=cols[j], pretty=pretty(cols[j]), value=float(one.iloc[0][cols[j]]), shap=float(lv[j]))
                 for j in np.argsort(-np.abs(lv))[:8]]
    final_part = float(lb + lv.sum())
    forecast = float(model.predict(one)[0]) * scale

    lime = lime_items(model, kind, train, row)
    shap_top = [g["feature"] for g in glob[:5]]
    overlap = sum(1 for it in lime[:5] if it["feature"] in shap_top)

    up = [i for i in local_all if i["shap"] > 0]
    down = [i for i in local_all if i["shap"] < 0]
    if kind == "classification":
        start = (f"On average the model gives a {base:.0f} % chance of rain. For this reading it gives "
                 f"{final_part:.0f} %.")
    elif change:
        start = (f"On average the model expects a change of {base:+.1f} {unit} in 24 hours. For this reading it "
                 f"expects {final_part:+.1f}.")
    else:
        start = f"On average the model predicts {base:.1f} {unit}. For this reading it predicts {final_part:.1f}."
    first = glob[0]
    effect = ("When it is higher, the forecast goes up." if first["direction"] == "raises"
              else "When it is higher, the forecast goes down." if first["direction"] == "lowers"
              else "Its effect has no single direction.")
    sentences = {
        "global": (f"The biggest influence on the {short} forecast is {first['pretty']}. "
                   f"Next come {glob[1]['pretty']} and {glob[2]['pretty']}. {effect}"),
        "local": (start + (f" The biggest push up came from {up[0]['pretty']}." if up else "")
                  + (f" The biggest push down came from {down[0]['pretty']}." if down else "")),
        "lime": ("LIME checks the same forecast another way: it changes the inputs a little and watches the answer. "
                 f"{overlap} of its top 5 inputs are also in the SHAP top 5."),
        "model": ("The model predicts the change over the next 24 hours, and the forecast is today's value plus "
                  "this change." if change else "The model predicts the value 24 hours from now."),
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    plot_global(glob, short, unit, out_dir / f"{metric}_global.png")
    plot_local(local_all, base, final_part, label, unit, out_dir / f"{metric}_local.png")
    plot_lime(lime, short, out_dir / f"{metric}_lime.png")
    return dict(label=label, unit=unit, kind=kind, predicts_change=change, model_version=version,
                rows_used=int(len(sample)), forecast_value=forecast, global_top=glob, local_top=local_all,
                lime=lime, lime_overlap_top5=overlap, sentences=sentences,
                images={"global": f"{metric}_global.png", "local": f"{metric}_local.png", "lime": f"{metric}_lime.png"})


def main():
    from data_loader import get_feature_cols, get_training_rows, load_all, time_split
    from registry import get_model_registry
    from training_pipeline import get_current_model, load_forecaster, model_name

    df = load_all(use_cache=True)
    rows = get_training_rows(df)
    train, val, _ = time_split(rows, train_frac=0.85, val_frac=0.15)
    cols = [c for c in get_feature_cols(df) if c != "day"]
    row = df.dropna(subset=cols).iloc[-1]
    when = pd.Timestamp(row["time"])
    when = (when.tz_localize("UTC") if when.tzinfo is None else when).tz_convert(PKT)
    print("Explaining the forecast made from the reading of", when)

    mr = get_model_registry()
    result = dict(explained_reading=f"{when.day} {when:%b}, {when:%H:%M}", metrics={})
    for metric in METRICS:
        entry = get_current_model(mr, model_name(metric))
        model = load_forecaster(entry)
        print(f"{metric}: model version {entry.version}, working ...")
        result["metrics"][metric] = explain_metric(metric, model, train, val, row, OUT_DIR, entry.version)
    (OUT_DIR / "explain_summary.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print("Done. Files are in", OUT_DIR)


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).parent))
    main()
