"""Make the small summary files for the dashboard's "Data story" tab (Week 5).

It reads the local copy of the feature table (no Hopsworks needed), keeps the
same year that docs/eda_findings.md describes, and writes a few tiny CSV files
and one JSON file into app/assets/eda/. The dashboard draws its charts from them.

Run from the project folder:   python src\\export_eda.py
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "app" / "assets" / "eda"
PKT = "Asia/Karachi"

# The year used in docs/eda_findings.md (9,414 hourly rows, UTC). Later rows are live readings.
START, END = "2025-11-01 00:00", "2026-11-28 05:00"

BASE = ["temperature_c", "humidity_pct", "pressure_hpa", "uv_index", "wind_speed_ms",
        "us_aqi", "pm2_5", "pm10", "precipitation_mm"]
LAG_METRICS = ["temperature_c", "uv_index", "humidity_pct", "us_aqi", "wind_speed_ms", "precipitation_mm"]

# US air quality bands: (name, upper limit)
AQI_BANDS = [("Good", 50), ("Moderate", 100), ("Unhealthy for sensitive groups", 150),
             ("Unhealthy", 200), ("Very unhealthy", 300), ("Hazardous", 10_000)]

# Numbers written in docs/eda_findings.md, used only to warn if the data looks different.
DOC = {"rows": 9414, "aqi_mean": 118.75, "rain_share": 5.6, "wind_mean": 1.08}


def prepare(df: pd.DataFrame) -> pd.DataFrame:
    """Keep the findings year, put time in Pakistan time, sort, one row per hour."""
    df = df.copy()
    t = pd.to_datetime(df["time"], utc=True)
    df["time_utc"] = t
    df = df[(t >= pd.Timestamp(START, tz="UTC")) & (t <= pd.Timestamp(END, tz="UTC"))]
    df = df.drop_duplicates("time_utc").sort_values("time_utc").reset_index(drop=True)
    df["pkt"] = df["time_utc"].dt.tz_convert(PKT)
    return df


def pick_rain_threshold(df: pd.DataFrame) -> float:
    """The EDA says it rains in 5.6 % of hours. Use the rule that gives the closest share."""
    best, best_gap = 0.1, 1e9
    for thr in (0.1, 0.01, 0.0):
        share = 100 * (df["precipitation_mm"] > thr).mean() if thr == 0.0 else 100 * (df["precipitation_mm"] >= thr).mean()
        if abs(share - DOC["rain_share"]) < best_gap:
            best, best_gap = thr, abs(share - DOC["rain_share"])
    return best


def rainy(df: pd.DataFrame, thr: float) -> pd.Series:
    return (df["precipitation_mm"] > 0) if thr == 0.0 else (df["precipitation_mm"] >= thr)


def build(df: pd.DataFrame, out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    df = prepare(df)
    have = [c for c in BASE if c in df.columns]
    missing = [c for c in BASE if c not in df.columns]
    if missing:
        print("Columns not in the table (skipped):", ", ".join(missing))
    if len(df) == 0:
        raise SystemExit("No rows in the findings year. Check START and END in this file.")

    # 1. daily rhythm: average per hour of the day (Pakistan time)
    hour = df.groupby(df["pkt"].dt.hour)[[c for c in ("temperature_c", "humidity_pct", "uv_index", "us_aqi") if c in df]].mean()
    hour.index.name = "hour"
    hour.round(3).reset_index().to_csv(out_dir / "hour_profile.csv", index=False)

    # 2. seasons: average per calendar month, and the share of rainy hours
    thr = pick_rain_threshold(df) if "precipitation_mm" in df else 0.1
    month = df.groupby(df["pkt"].dt.month)[[c for c in ("temperature_c", "humidity_pct", "uv_index", "us_aqi") if c in df]].mean()
    if "precipitation_mm" in df:
        month["rain_hours_pct"] = 100 * rainy(df, thr).groupby(df["pkt"].dt.month).mean()
    month.index.name = "month"
    month.round(3).reset_index().to_csv(out_dir / "month_profile.csv", index=False)

    # 3. air quality bands
    facts = {}
    if "us_aqi" in df:
        low = -1
        rows = []
        for name, high in AQI_BANDS:
            hours = int(((df["us_aqi"] > low) & (df["us_aqi"] <= high)).sum())
            rows.append((name, hours, 100 * hours / len(df)))
            low = high
        pd.DataFrame(rows, columns=["band", "hours", "share_pct"]).round(2).to_csv(out_dir / "aqi_bands.csv", index=False)
        facts["aqi_mean"] = round(float(df["us_aqi"].mean()), 2)

    # 4. what moves together
    if len(have) >= 3:
        df[have].corr().round(3).to_csv(out_dir / "correlation.csv")

    # 5. does yesterday predict today? (correlation with the value 24 hours earlier)
    lag = []
    for c in LAG_METRICS:
        if c in df:
            lag.append((c, float(df[c].corr(df[c].shift(24)))))
    pd.DataFrame(lag, columns=["metric", "corr_24h"]).round(3).to_csv(out_dir / "lag24.csv", index=False)

    # 6. the simple guess to beat (made in Week 2)
    base = ROOT / "docs" / "baseline_metrics.csv"
    if base.exists():
        pd.read_csv(base).to_csv(out_dir / "baseline.csv", index=False)

    facts.update(
        rows=int(len(df)),
        first_day=str(df["pkt"].iloc[0].date()), last_day=str(df["pkt"].iloc[-1].date()),
        hours_expected=int((df["time_utc"].iloc[-1] - df["time_utc"].iloc[0]).total_seconds() // 3600 + 1),
        rain_threshold_mm=thr,
        rain_hours_pct=round(float(100 * rainy(df, thr).mean()), 2) if "precipitation_mm" in df else None,
        wind_mean=round(float(df["wind_speed_ms"].mean()), 2) if "wind_speed_ms" in df else None,
    )
    (out_dir / "eda_facts.json").write_text(json.dumps(facts, indent=2), encoding="utf-8")
    return facts


def check_against_doc(f: dict) -> None:
    """Print a comparison with docs/eda_findings.md so a mismatch is noticed."""
    pairs = [("rows", f["rows"], DOC["rows"]), ("average AQI", f.get("aqi_mean"), DOC["aqi_mean"]),
             ("rainy hours %", f.get("rain_hours_pct"), DOC["rain_share"]), ("average wind m/s", f.get("wind_mean"), DOC["wind_mean"])]
    print("\nCheck against docs/eda_findings.md:")
    for name, got, want in pairs:
        tol = 0 if name == "rows" else max(0.02 * abs(want), 0.01)
        ok = got is not None and abs(got - want) <= tol
        print(f"  {'ok ' if ok else 'DIFF'}  {name}: file = {got}, document = {want}")
    if f["rows"] != f["hours_expected"]:
        print(f"  note: {f['hours_expected'] - f['rows']} hours are missing between the first and last row")


def main():
    sys.path.insert(0, str(ROOT / "src"))
    from data_loader import load_all

    df = load_all(use_cache=True)
    facts = build(df, OUT)
    print(f"Wrote files to {OUT}  ({facts['rows']} hourly rows, {facts['first_day']} to {facts['last_day']})")
    check_against_doc(facts)


if __name__ == "__main__":
    main()
