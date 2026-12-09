import pandas as pd
from logging_utils import get_fs

df = get_fs().get_feature_group("agent_state", version=1).read().sort_values("updated_at")
pd.set_option("display.width", 220)
pd.set_option("display.max_colwidth", 45)
print(df[["state_key", "updated_at", "last_alert_keys", "last_report_time", "last_train_request_time"]].to_string())