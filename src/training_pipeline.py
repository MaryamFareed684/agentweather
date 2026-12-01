"""AgentWeather training pipeline (Week 3).

For each metric: train a new model, compare it with the model currently in the
Model Registry on the SAME latest validation window, and promote it only if its
main score is lower (RMSE for numbers, Brier score for rain probability).

Examples:
    python src/training_pipeline.py
    python src/training_pipeline.py --metric temperature_c --dry-run
    python src/training_pipeline.py --fresh
"""

import argparse
import json
import shutil
from pathlib import Path

import joblib
import numpy as np
from sklearn.metrics import brier_score_loss, roc_auc_score

from data_loader import get_feature_cols, get_training_rows, load_all, time_split
from metrics import get_metrics
from models import METRICS, train_forecaster, train_rain_forecaster
from registry import get_model_registry

# A new model must beat the current one by at least this much (0.5%).
# Smaller differences are noise, and noise must not replace a model.
MIN_GAIN = 0.005

# Which model we use for each metric (the winners of Week 3).
#   kind:   'ridge', 'rf' or 'rf_classifier' (rain probability)
#   change: True = the model predicts the 24 h change, then adds today's value
#   now / target: today's column and the column with the value 24 h later
SPECS = {
    "us_aqi": dict(kind="ridge", change=True, now="us_aqi", target=METRICS["us_aqi"]),
    "temperature_c": dict(kind="rf", change=False, now="temperature_c", target=METRICS["temperature_c"]),
    "humidity_pct": dict(kind="ridge", change=True, now="humidity_pct", target=METRICS["humidity_pct"]),
    "uv_index": dict(kind="ridge", change=False, now="uv_index", target=METRICS["uv_index"]),
    "precipitation_mm": dict(kind="ridge", change=False, now="precipitation_mm", target=METRICS["precipitation_mm"]),
    "wind_speed_ms": dict(kind="ridge", change=True, now="wind_speed_ms", target=METRICS["wind_speed_ms"]),
    "wind_dir_sin": dict(kind="ridge", change=False, now="wind_dir_sin", target="target_wind_sin_24h"),
    "wind_dir_cos": dict(kind="ridge", change=False, now="wind_dir_cos", target="target_wind_cos_24h"),
    "rain_probability": dict(kind="rf_classifier", change=False, now="precipitation_mm", target="target_rain_24h"),
}


def model_name(metric):
    """Name of the model in the registry, for example 'weather_temperature_c'."""
    return f"weather_{metric}"


def train_model(spec, train, cols):
    """Train the model described by one SPECS entry. Out: a forecaster object."""
    if spec["kind"] == "rf_classifier":
        return train_rain_forecaster(train, cols)
    return train_forecaster(spec["kind"], train, cols, spec["now"], spec["target"], spec["change"])


def score_model(spec, model, train, val):
    """Score a model on the validation window.

    In: spec, a forecaster, training rows (for the climatology reference), validation rows.
    Out: (label, main_score, scores). The label is 'rmse' for numbers and 'brier'
         for rain probability. Lower is better for both. scores also has the
         baseline's main score under 'baseline_<label>'.
    """
    y = val[spec["target"]].to_numpy()
    pred = model.predict(val)

    if spec["kind"] == "rf_classifier":
        brier = brier_score_loss(y, pred)
        persistence = (val["precipitation_mm"] > 0.1).astype(float).to_numpy()
        climatology = np.full(len(val), train[spec["target"]].mean())
        both_classes = len(np.unique(y)) == 2
        scores = {
            "brier": brier,
            "roc_auc": roc_auc_score(y, pred) if both_classes else float("nan"),
            "brier_skill": 1 - brier / brier_score_loss(y, climatology),
            "baseline_brier": brier_score_loss(y, persistence),
        }
        return "brier", brier, scores

    m = get_metrics(y, pred)
    scores = {
        "rmse": m["RMSE"], "mae": m["MAE"], "r2": m["R2"],
        "baseline_rmse": get_metrics(y, val[spec["now"]].to_numpy())["RMSE"],
    }
    return "rmse", m["RMSE"], scores


def get_current_model(mr, name):
    """Latest version of a model in the registry, or None if there is none yet.

    Every saved version was promoted, so the latest version is the current best.
    """
    try:
        versions = mr.get_models(name)
    except Exception as error:     # a missing model may raise an error
        print(f"  (no existing model found: {error})")
        return None
    if not versions:
        return None
    return max(versions, key=lambda m: m.version)


def load_forecaster(entry):
    """Download a model from the registry and load it. Out: the forecaster object."""
    local_dir = entry.download()
    return joblib.load(next(Path(local_dir).rglob("model.joblib")))


def save_new_model(mr, name, forecaster, scores, info, description):
    """Save a model and its scores as a new version in the Model Registry.

    In: registry, model name, forecaster, scores dict, info dict (saved next to
        the model), description text.
    Out: the new registry entry (it has .version).
    """
    folder = (Path("data/cache/models") / name).resolve()
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    joblib.dump(forecaster, folder / "model.joblib")
    (folder / "info.json").write_text(json.dumps(info, indent=2))

    entry = mr.sklearn.create_model(
        name=name,
        metrics={k: float(v) for k, v in scores.items()},
        description=description,
    )
    return entry.save(str(folder))


def run(metrics, dry_run=False, fresh=False):
    """Train, compare and (maybe) promote a model for each metric in 'metrics'."""
    df = get_training_rows(load_all(use_cache=not fresh))
    # Newest 15% = the latest validation window. Same window for old and new model.
    train, val, _ = time_split(df, train_frac=0.85, val_frac=0.15)
    cols = [c for c in get_feature_cols(df) if c != "day"]

    print(f"Data: {len(df)} rows")
    print(f"Train:      {train['time'].min()}  to  {train['time'].max()}  ({len(train)} rows)")
    print(f"Validation: {val['time'].min()}  to  {val['time'].max()}  ({len(val)} rows)")
    if dry_run:
        print("DRY RUN: nothing will be saved in the registry.")

    mr = get_model_registry()
    print()

    for metric in metrics:
        spec = SPECS[metric]
        name = model_name(metric)

        new = train_model(spec, train, cols)
        label, new_value, scores = score_model(spec, new, train, val)
        baseline_value = scores[f"baseline_{label}"]

        current_entry = get_current_model(mr, name)
        if current_entry is None:
            promote = True
            message = (f"{metric}: promoted first version, {label.upper()} {new_value:.3f} "
                       f"(baseline {baseline_value:.3f})")
        else:
            current = load_forecaster(current_entry)
            _, current_value, _ = score_model(spec, current, train, val)
            if new_value < current_value * (1 - MIN_GAIN):
                promote = True
                message = (f"{metric}: promoted new version, {label.upper()} "
                           f"{new_value:.3f} versus {current_value:.3f}")
            else:
                promote = False
                message = (f"{metric}: kept current model (version {current_entry.version}), "
                           f"{label.upper()} {current_value:.3f} versus {new_value:.3f} for the new one")

        if promote and not dry_run:
            info = {
                "feature_cols": cols, "now": spec["now"], "target": spec["target"],
                "change": spec["change"], "kind": spec["kind"],
                "train_end": str(train["time"].max()),
                "validation_start": str(val["time"].min()),
                "validation_end": str(val["time"].max()),
            }
            description = (f"{spec['kind']} for {metric}, 24 h ahead"
                           f"{' (predicts the change)' if spec['change'] else ''}. "
                           f"Validated on {val['time'].min().date()} to {val['time'].max().date()}.")
            entry = save_new_model(mr, name, new, scores, info, description)
            message += f"  -> saved as version {entry.version}"
        elif promote and dry_run:
            message += "  (dry run, not saved)"

        print(message)


def parse_args():
    """Read the command line options."""
    parser = argparse.ArgumentParser(description="AgentWeather training pipeline")
    parser.add_argument("--metric", choices=list(SPECS), help="train only this metric (default: all)")
    parser.add_argument("--dry-run", action="store_true",
                        help="compare models but do not save anything in the registry")
    parser.add_argument("--fresh", action="store_true",
                        help="read the newest data from Hopsworks (slow) instead of the local copy")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    run([args.metric] if args.metric else list(SPECS), dry_run=args.dry_run, fresh=args.fresh)