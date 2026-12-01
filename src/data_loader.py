"""AgentWeather data loader (Week 3).

Every training script loads data through this file, so all models see
exactly the same table.
"""

from pathlib import Path

import pandas as pd

from feature_pipeline import FG_FEATURES_NAME, TARGET_COLS, read_back

# A local copy of the feature table, so we do not wait for Hopsworks every time
CACHE_PATH = Path(__file__).resolve().parent.parent / "data" / "cache" / "weather_features.parquet"

# Columns that must NEVER be given to a model as input:
#  - time, ingested_at: not weather information
#  - wind_direction_deg: a circle, we use wind_dir_sin / wind_dir_cos instead
#  - the 9 targets: they are the answers
NOT_FEATURES = ["time", "ingested_at", "wind_direction_deg"] + TARGET_COLS


def load_all(use_cache=True):
    """Load the whole feature table, sorted by time.

    In: use_cache (True = use the local copy if it exists).
    Out: DataFrame with all rows of weather_features, oldest row first.
    """
    if use_cache and CACHE_PATH.exists():
        df = pd.read_parquet(CACHE_PATH)
    else:
        df = read_back(FG_FEATURES_NAME)
        CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
        df.to_parquet(CACHE_PATH, index=False)

    return df.sort_values("time").reset_index(drop=True)


def get_feature_cols(df):
    """List the columns the models may use as input.

    In: the table from load_all().
    Out: list of column names (no time, no targets, no raw wind degrees).
    """
    return [c for c in df.columns if c not in NOT_FEATURES]


def get_training_rows(df):
    """Keep only rows that have all 24-hour-ahead targets.

    The newest 24 rows have no target. They are for forecasting only,
    so they are not used for training or scoring.

    In: the table from load_all().
    Out: DataFrame without those rows.
    """
    return df.dropna(subset=TARGET_COLS).reset_index(drop=True)

def time_split(df, train_frac=0.70, val_frac=0.15, gap_hours=24):
    """Split by time: past = train, then validation, then test.

    A gap of 'gap_hours' rows is left between the parts. A training row's
    target looks 24 hours ahead, so without the gap the last training rows
    would 'see' into the validation period.

    In: training rows sorted by time (from get_training_rows).
    Out: (train, validation, test) DataFrames. No shuffling, ever.
    """
    n = len(df)
    train_end = int(n * train_frac)
    val_start = train_end + gap_hours
    val_end = int(n * (train_frac + val_frac))
    test_start = val_end + gap_hours

    train = df.iloc[:train_end].copy()
    val = df.iloc[val_start:val_end].copy()
    test = df.iloc[test_start:].copy()
    return train, val, test

if __name__ == "__main__":
    df = load_all(use_cache=False)   # first run: really read from Hopsworks
    feature_cols = get_feature_cols(df)
    train_df = get_training_rows(df)

    steps = df["time"].diff().dropna()
    gaps = int((steps != pd.Timedelta(hours=1)).sum())

    print("All rows:", len(df))
    print("First time:", df["time"].min())
    print("Last time: ", df["time"].max())
    print("Input feature columns:", len(feature_cols))
    print("Target columns:", len(TARGET_COLS))
    print("Rows with all targets (for training):", len(train_df))
    print("Rows without a target (forecast only):", len(df) - len(train_df))
    print("Gaps in the hourly time (should be 0):", gaps)
    print("Missing values in input features (training rows):",
          int(train_df[feature_cols].isna().sum().sum()))
    print("Any target name inside the input features?",
          any(c in feature_cols for c in TARGET_COLS))