import os
import hopsworks

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

project = hopsworks.login(api_key_value=os.environ["HOPSWORKS_API_KEY"])
fs = project.get_feature_store()

TABLES = [
    ("forecast_ledger", 1),
    ("agent_state", 1),
    ("agent_call_log", 1),
    ("drift_log", 1),
]

for name, version in TABLES:
    print("\n" + "=" * 60)
    print(name)
    df = fs.get_feature_group(name, version=version).read()
    print("rows:", len(df))
    print("columns:", list(df.columns))
    print(df.tail(2).to_string())