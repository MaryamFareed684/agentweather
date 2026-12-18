"""Save a local copy of the current models in the repo (folder 'models/').

It only READS from Hopsworks (or from the local cache), so it works even when
the free compute budget is used up. The offline forecast uses these files.

Run:  python src/export_models.py
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import joblib

from agents.forecast_agent import load_models

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "models"


def main():
    models, versions = load_models()
    OUT.mkdir(exist_ok=True)
    for metric, model in models.items():
        joblib.dump(model, OUT / f"{metric}.joblib", compress=3)
    (OUT / "versions.json").write_text(
        json.dumps({m: int(v) for m, v in versions.items()}, indent=2), encoding="utf-8")

    print("Saved in", OUT)
    total = 0
    for f in sorted(OUT.iterdir()):
        kb = f.stat().st_size / 1024
        total += kb
        print(f"  {f.name:28s} {kb:8.1f} KB")
    print(f"Total {total / 1024:.2f} MB")
    print("Versions:", versions)


if __name__ == "__main__":
    main()
