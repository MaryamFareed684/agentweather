"""Upload the rows saved by the offline mode to Hopsworks (run once, after the budget is back).

Needs HOPSWORKS_API_KEY in .env. It uses the same store() function as the feature
pipeline, so rows that already exist are updated and nothing is duplicated.

Run:  python src/sync_offline_queue.py --dry-run     (only shows what would be sent)
      python src/sync_offline_queue.py               (uploads, then moves the queue to an archive folder)
"""
import argparse
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd

from feature_pipeline import RAW_COLS, TIME_DTYPE, store

QUEUE_DIR = Path(__file__).resolve().parents[1] / "data" / "offline_queue"


def read_queue(name):
    df = pd.read_csv(QUEUE_DIR / name)
    df["time"] = pd.to_datetime(df["time"], utc=True).astype(TIME_DTYPE)
    return df.sort_values("time").reset_index(drop=True)


def main():
    parser = argparse.ArgumentParser(description="Upload the offline queue to Hopsworks")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    if not (QUEUE_DIR / "features.csv").exists():
        sys.exit("No queue found in data/offline_queue/")

    obs = read_queue("observations.csv")[RAW_COLS]
    feats = read_queue("features.csv")
    feature_cols = json.loads((QUEUE_DIR / "feature_cols.json").read_text(encoding="utf-8"))

    print(f"Observation rows: {len(obs)} ({obs['time'].min()} to {obs['time'].max()})")
    print(f"Feature rows    : {len(feats)} ({feats['time'].min()} to {feats['time'].max()})")
    if args.dry_run:
        print("Dry run: nothing was uploaded.")
        return

    sent = store(obs, feats, feature_cols, wait=True)
    print("Sent to Hopsworks (observation rows, feature rows):", sent)

    archive = QUEUE_DIR / "archive"
    archive.mkdir(exist_ok=True)
    stamp = pd.Timestamp.now(tz="UTC").strftime("%Y%m%d_%H%M")
    for name in ("observations.csv", "features.csv"):
        shutil.move(str(QUEUE_DIR / name), str(archive / f"{stamp}_{name}"))
    print("Queue moved to", archive)


if __name__ == "__main__":
    main()
