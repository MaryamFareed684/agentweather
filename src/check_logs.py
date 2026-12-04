"""Read the three log tables back and print them."""
import pandas as pd
from logging_utils import get_fs

pd.set_option("display.width", 200)
pd.set_option("display.max_columns", 20)

fs = get_fs()
for name in ["forecast_ledger", "agent_call_log", "drift_log"]:
    fg = fs.get_feature_group(name, version=1)
    df = fg.read()
    print(f"\n=== {name}: {len(df)} rows ===")
    print(df.sort_values(df.columns[1]).to_string(index=False, max_colwidth=30))