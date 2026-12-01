"""Week 3, Step 17: save a model in the Model Registry, fetch it back, compare."""

import json
import shutil
from pathlib import Path

import joblib
import numpy as np

from data_loader import get_feature_cols, get_training_rows, load_all, time_split
from metrics import get_metrics
from models import METRICS, train_forecaster
from registry import get_model_registry

NAME = "smoke_test_temperature"      # a test name, we delete it later

df = get_training_rows(load_all())
train, val, test = time_split(df)
cols = [c for c in get_feature_cols(df) if c != "day"]
now = "temperature_c"
target = METRICS[now]

forecaster = train_forecaster("rf", train, cols, now, target, change=False)
scores = get_metrics(val[target], forecaster.predict(val))
print("Validation scores:", {k: round(v, 3) for k, v in scores.items()})

# 1) Put the model and what it needs into one folder
model_dir = Path("data/cache/smoke_model").resolve()
shutil.rmtree(model_dir, ignore_errors=True)
model_dir.mkdir(parents=True)
joblib.dump(forecaster, model_dir / "model.joblib")
(model_dir / "info.json").write_text(json.dumps(
    {"feature_cols": cols, "now": now, "target": target, "change": False}, indent=2))

# 2) Save the folder in the Model Registry, with its scores
mr = get_model_registry()
entry = mr.sklearn.create_model(
    name=NAME,
    metrics={k.lower(): float(v) for k, v in scores.items()},
    description="Registry smoke test (Week 3): Random Forest for temperature.",
)
entry = entry.save(str(model_dir))
print(f"Saved '{NAME}' as version {entry.version}")

# 3) Ask the registry for the best version (lowest RMSE) and download it
best = mr.get_best_model(NAME, "rmse", "min")
print(f"Best version in the registry: {best.version}, metrics: {best.training_metrics}")
local_dir = best.download()
loaded = joblib.load(next(Path(local_dir).rglob("model.joblib")))

# 4) The downloaded model must give exactly the same forecast
same = np.allclose(loaded.predict(val), forecaster.predict(val))
print("Downloaded model gives the same predictions:", same)