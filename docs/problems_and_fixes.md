# Problems and fixes (Week 2)

## 1. AQICN returned "Unknown ID" but the script said Success
- Cause: the HTTP call worked, but the answer inside was an error.
- Fix: check the inner `data` field, not only the HTTP status. The Peshawar
  station does not work through the API, so live AQI now comes from Open-Meteo.

## 2. Hopsworks: delta library is not installed
- Error: `FeatureStoreException: Cannot use time_travel_format='DELTA': delta library is not installed`
- Cause: the default format needs a library that is not available on Windows.
- Fix: `time_travel_format="HUDI"` in both feature groups.

## 3. The terminal kept waiting after the Hopsworks job had finished
- Cause: `wait_for_job` waiting can hang.
- Fix: the script does not wait by default. Use `--wait` if you want to wait.

## 4. Updating existing rows failed (Hudi)
- Error in the job log: `ClassCastException: class java.time.Instant cannot be cast to class java.lang.Long`
  (`BaseSparkCommitActionExecutor: Error upserting bucketType UPDATE`)
- Cause: when two rows have the same `time`, Hudi compares a "precombine"
  column. By default this is the first primary key, `time`, which is a
  timestamp. Hudi needs a number. The first run passed because the table was
  empty, so nothing was compared.
- Fix: a number column `ingested_at` (upload time in seconds) and
  `hudi_precombine_key="ingested_at"`. Hopsworks cannot change this on an
  existing group, so the feature groups are now version 2.
- Proof of the fix: running the same range twice kept 9288 rows and 0 duplicates.

## 5. A small re-run could erase old targets
- Cause: the last 24 hours of any range have no target (the future is not known).
  Re-running a small range would overwrite stored targets with empty values.
- Fix: fetch one extra day after the range, then cut it off.

## 6. Known, not fixed
- The `weather_observations_2_compute_stats` job fails after a few seconds.
  It only computes summary statistics and does not change the stored data.
- pandas shows a PerformanceWarning (fragmented DataFrame). It is only about speed.

## Design notes
- Live mode uploads the last 3 days again and updates existing rows, instead of
  inserting only new rows. This way older rows get their 24-hour targets once
  the hours have passed. The first live run used `--past-days 7` to cover the
  gap between the weather archive (about 5 days behind) and today.
- Training data comes from the Open-Meteo archive and live data from the
  forecast API. Small differences between the two are possible. Note this in
  the final report.
- Version 1 of the feature groups is unused (created before fix 4).