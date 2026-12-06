"""Failure test: hours are missing in the source data. What does the pipeline do?
Reads real live data from Open-Meteo, removes hours on purpose, saves nothing."""
from feature_pipeline import build_features, check_hourly_index, fetch_live, fuse

weather_df, air_df = fetch_live(3)


def run(name, weather):
    fused = fuse(weather, air_df)
    ok = check_hourly_index(fused)
    features, cols = build_features(fused)
    complete = features.dropna(subset=cols)
    print(f">>> {name}: grid ok = {ok}, rows = {len(fused)}, complete feature rows = {len(complete)}, "
          f"newest = {complete['time'].max()}\n")


run("A: nothing missing", weather_df)
run("B: 2 hours missing in the middle", weather_df.drop(index=weather_df.index[40:42]))
run("C: 6 hours missing in the middle", weather_df.drop(index=weather_df.index[40:46]))
run("D: the newest 5 hours missing", weather_df.drop(index=weather_df.index[-5:]))