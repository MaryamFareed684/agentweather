"""Turn the table into sequences for the LSTM (Week 3, Step 8).

Each example = the last 24 hours (24 rows x 16 columns).
Its answer = the temperature 24 hours after the last hour of the window.
"""

import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view
from sklearn.preprocessing import StandardScaler

from data_loader import get_training_rows, load_all, time_split

SEQ_LEN = 24
TARGET = "target_temperature_c_24h"
NOW_COL = "temperature_c"

# The LSTM reads history from the sequence itself, so no lag/rolling columns here
SEQ_COLS = [
    "temperature_c", "humidity_pct", "precipitation_mm", "wind_speed_ms",
    "pressure_hpa", "cloud_cover_pct", "uv_index", "us_aqi", "pm2_5", "pm10",
    "wind_dir_sin", "wind_dir_cos",
    "hour_sin", "hour_cos", "month_sin", "month_cos",
]


def build_sequences(df, train, val, test, target=TARGET, now_col=NOW_COL, seq_len=SEQ_LEN):
    """Build scaled sequences for the train, validation and test parts.

    In: df (all training rows), and the three parts from time_split().
    Out: (data, scaler). data[name] for 'train', 'val', 'test' is a dict with
         'X' (examples, seq_len, 16), 'y' (the target), 'now' (today's
         temperature, for the 'predict the change' option) and 'time'.
         The scaler is fitted on the training rows only.
    """
    values = df[SEQ_COLS]
    scaler = StandardScaler().fit(values.loc[train.index])
    scaled = scaler.transform(values).astype("float32")

    # windows[i] = rows i .. i+seq_len-1  ->  shape (n - seq_len + 1, seq_len, 16)
    windows = sliding_window_view(scaled, seq_len, axis=0).transpose(0, 2, 1)

    # The row that ENDS each window (first seq_len-1 rows have no full window)
    meta = df.iloc[seq_len - 1:].reset_index(drop=True)

    data = {}
    for name, part in (("train", train), ("val", val), ("test", test)):
        mask = meta["time"].isin(part["time"]).to_numpy()
        data[name] = {
            "X": np.ascontiguousarray(windows[mask]),
                    "y": meta.loc[mask, target].to_numpy(dtype="float32"),
                   "now": meta.loc[mask, now_col].to_numpy(dtype="float32"),
            "time": meta.loc[mask, "time"].reset_index(drop=True),
        }
    return data, scaler


if __name__ == "__main__":
    df = get_training_rows(load_all())
    train, val, test = time_split(df)
    data, scaler = build_sequences(df, train, val, test)

    print("SHAPES  (examples, hours, features)")
    for name, d in data.items():
        print(f"  {name:5s} X {d['X'].shape}   y {d['y'].shape}   "
              f"{d['time'].min()}  to  {d['time'].max()}")

    d = data["train"]
    series = df.set_index("time")[NOW_COL]

    # Check 1: the answer really is the temperature 24 hours after the window ends
    future = series.reindex(d["time"] + pd.Timedelta(hours=24)).to_numpy()
    print("\nCheck 1, answer = temperature 24 h later:", np.allclose(future, d["y"], atol=1e-4))

    # Check 2: the last hour of each window is 'now' (un-scale it and compare)
    now_back = d["X"][:, -1, 0] * scaler.scale_[0] + scaler.mean_[0]
    print("Check 2, last row of window = now:       ", np.allclose(now_back, d["now"], atol=1e-3))

    # Check 3: scaler was fitted on train only -> train mean ~0, validation mean is not
    print("Check 3, mean of scaled inputs (should be ~0 for train, not for val):")
    print("   train:", np.abs(data["train"]["X"].mean(axis=(0, 1))).max().round(3),
          "  val:", np.abs(data["val"]["X"].mean(axis=(0, 1))).max().round(3))