"""Reusable models for AgentWeather (Week 3). Every function works for any metric.

Naming: 'now' = the column with today's value (e.g. temperature_c),
        'target' = the column with the value 24 hours later.
'change=True' means: predict (target - now), then add 'now' back.
"""

import copy
from sklearn.model_selection import GridSearchCV, TimeSeriesSplit
import logging
from sklearn.ensemble import RandomForestClassifier

import pandas as pd
import numpy as np
try:
    import torch
    from torch import nn
except ImportError:      # the hourly workflow does not train LSTMs, so it does not install torch
    torch = None

    class nn:            # tiny stand-in so the class definition below still works
        Module = object
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


from feature_pipeline import TARGETS

# today's column -> its 24-hour-ahead target column
METRICS = {source: target for target, source in TARGETS.items()}


def _fit_tabular(model, train, cols, now, target, change):
    """Fit a scikit-learn model and return a predict(part) function."""
    y = train[target] - train[now] if change else train[target]
    model.fit(train[cols], y)

    def predict(part):
        out = model.predict(part[cols])
        return part[now].to_numpy() + out if change else out

    return predict


def fit_ridge(train, cols, now, target, alpha=10000.0, change=True):
    """Ridge with a scaler fitted on the training rows only.

    In: training rows, input column names, 'now' and 'target' column names,
        alpha (penalty strength), change (predict the 24 h change).
    Out: predict(part) -> numpy array of predictions for any DataFrame part.
    """
    model = make_pipeline(StandardScaler(), Ridge(alpha=alpha))
    return _fit_tabular(model, train, cols, now, target, change)


RIDGE_ALPHAS = [0.1, 1, 10, 100, 1000, 10000]


def fit_ridge_cv(train, cols, now, target, change=True):
    """Ridge whose alpha is chosen with TimeSeriesSplit inside the training period.

    The scaler sits inside the pipeline, so in every fold it is fitted on that
    fold's training part only. A 24-hour gap separates the parts of each fold.

    In: training rows, input columns, 'now' and 'target' names, change flag.
    Out: (predict, best_alpha). predict(part) gives numpy predictions.
    """
    y = train[target] - train[now] if change else train[target]
    search = GridSearchCV(
        make_pipeline(StandardScaler(), Ridge()),
        {"ridge__alpha": RIDGE_ALPHAS},
        cv=TimeSeriesSplit(n_splits=5, gap=24),
        scoring="neg_root_mean_squared_error",
    )
    search.fit(train[cols], y)

    def predict(part):
        out = search.predict(part[cols])
        return part[now].to_numpy() + out if change else out

    return predict, search.best_params_["ridge__alpha"]




def fit_rf(train, cols, now, target, change=False, **params):
    """Small Random Forest (default: 100 trees, depth 8, leaf size 5).

    In: as fit_ridge, plus optional RandomForestRegressor settings.
    Out: predict(part) -> numpy array.
    """
    settings = dict(n_estimators=100, max_depth=8, min_samples_leaf=5,
                    n_jobs=-1, random_state=42)
    settings.update(params)
    return _fit_tabular(RandomForestRegressor(**settings), train, cols, now, target, change)


class _LSTMNet(nn.Module):
    """Reads a window of hourly rows, outputs one number."""

    def __init__(self, n_features, hidden):
        super().__init__()
        self.lstm = nn.LSTM(n_features, hidden, batch_first=True)
        self.head = nn.Linear(hidden, 1)

    def forward(self, x):
        out, _ = self.lstm(x)
        return self.head(out[:, -1, :]).squeeze(1)


def _tensor(array):
    return torch.tensor(np.asarray(array), dtype=torch.float32)


def fit_lstm(data, change=True, hidden=32, max_epochs=60, patience=6, batch=64, seed=42):
    """Train a small LSTM with early stopping on the validation loss.

    In: data from build_sequences(), change (predict the 24 h change).
    Out: (predict, info). predict('train' | 'val' | 'test') gives predictions
         for that part. info has best_epoch, train_curve and val_curve
         (errors in the metric's own unit).
    """
    torch.manual_seed(seed)
    np.random.seed(seed)
    tr, va = data["train"], data["val"]

    def base(d):
        return d["now"] if change else np.zeros_like(d["y"])

    raw_tr, raw_va = tr["y"] - base(tr), va["y"] - base(va)
    mu, sd = float(raw_tr.mean()), float(raw_tr.std())      # training numbers only
    X_tr, y_tr = _tensor(tr["X"]), _tensor((raw_tr - mu) / sd)
    X_va, y_va = _tensor(va["X"]), _tensor((raw_va - mu) / sd)

    model = _LSTMNet(X_tr.shape[2], hidden)
    loss_fn = nn.MSELoss()
    optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)

    best_val, best_state, best_epoch, wait = float("inf"), None, 0, 0
    train_curve, val_curve = [], []
    for epoch in range(1, max_epochs + 1):
        model.train()
        order = torch.randperm(len(X_tr))
        for i in range(0, len(order), batch):
            idx = order[i:i + batch]
            optimizer.zero_grad()
            loss_fn(model(X_tr[idx]), y_tr[idx]).backward()
            optimizer.step()

        model.eval()
        with torch.no_grad():
            train_loss = loss_fn(model(X_tr), y_tr).item()
            val_loss = loss_fn(model(X_va), y_va).item()
        train_curve.append(train_loss ** 0.5 * sd)
        val_curve.append(val_loss ** 0.5 * sd)

        if val_loss < best_val - 1e-4:
            best_val, best_epoch, wait = val_loss, epoch, 0
            best_state = copy.deepcopy(model.state_dict())
        else:
            wait += 1
            if wait >= patience:
                break

    model.load_state_dict(best_state)
    model.eval()

    def predict(name):
        d = data[name]
        with torch.no_grad():
            out = model(_tensor(d["X"])).numpy() * sd + mu
        return base(d) + out

    return predict, {"best_epoch": best_epoch, "train_curve": train_curve, "val_curve": val_curve}

RIDGE_ALPHAS = [0.1, 1, 10, 100, 1000, 10000]


def fit_ridge_cv(train, cols, now, target, change=True):
    """Ridge whose alpha is chosen with TimeSeriesSplit inside the training period.

    The scaler sits inside the pipeline, so in every fold it is fitted on that
    fold's training part only. A 24-hour gap separates the parts of each fold.

    In: training rows, input columns, 'now' and 'target' names, change flag.
    Out: (predict, best_alpha). predict(part) gives numpy predictions.
    """
    y = train[target] - train[now] if change else train[target]
    search = GridSearchCV(
        make_pipeline(StandardScaler(), Ridge()),
        {"ridge__alpha": RIDGE_ALPHAS},
        cv=TimeSeriesSplit(n_splits=5, gap=24),
        scoring="neg_root_mean_squared_error",
    )
    search.fit(train[cols], y)

    def predict(part):
        out = search.predict(part[cols])
        return part[now].to_numpy() + out if change else out

    return predict, search.best_params_["ridge__alpha"]

def prophet_day_by_day(series, first_midnight, n_days, window_days=60):
    """Forecast day by day with Prophet (the statistical model).

    For each day D: fit Prophet on the last 'window_days' days before midnight
    of D, then forecast the 24 hours of day D+1. Row (D, hour h) therefore gets
    a forecast for the same hour on the next day, like every other model.

    In: series (hourly values, UTC time index), first_midnight (tz-aware),
        n_days (how many days to forecast), window_days (history length).
    Out: DataFrame with 'time' (the row time) and 'pred' (forecast 24 h later).
    """
    from prophet import Prophet

    logging.getLogger("cmdstanpy").disabled = True     # keep the screen quiet
    logging.getLogger("prophet").disabled = True

    row_times, preds = [], []
    for i in range(n_days):
        origin = first_midnight + pd.Timedelta(days=i)
        hist = series[(series.index >= origin - pd.Timedelta(days=window_days))
                      & (series.index < origin)]
        hist_df = pd.DataFrame({"ds": hist.index.tz_localize(None), "y": hist.to_numpy()})

        model = Prophet(daily_seasonality=True, weekly_seasonality=False,
                        yearly_seasonality=False)
        model.fit(hist_df)

        times = pd.date_range(origin, periods=24, freq="h")
        future = pd.DataFrame({"ds": (times + pd.Timedelta(hours=24)).tz_localize(None)})
        row_times.append(times)
        preds.append(model.predict(future)["yhat"].to_numpy())

    return pd.DataFrame({"time": row_times[0].append(row_times[1:]),
                         "pred": np.concatenate(preds)})

class TabularForecaster:
    """A trained Ridge or Random Forest, with everything needed to use it later.

    It is saved in the Model Registry as one file, so the Forecast Agent can
    load it and make a forecast without any other information.
    """

    def __init__(self, estimator, cols, now, target, change):
        self.estimator = estimator   # the trained scikit-learn model (with its scaler)
        self.cols = cols             # input column names, in the right order
        self.now = now               # column with today's value
        self.target = target         # column with the value 24 hours later
        self.change = change         # True: the model predicts the 24 h change

    def predict(self, part):
        """In: a DataFrame with the input columns. Out: numpy forecast (24 h ahead)."""
        out = self.estimator.predict(part[self.cols])
        return part[self.now].to_numpy() + out if self.change else out


def train_forecaster(kind, train, cols, now, target, change, **params):
    """Train a Ridge ('ridge', alpha chosen with TimeSeriesSplit) or Random Forest ('rf').

    In: kind, training rows, input columns, 'now' and 'target' names, change flag.
    Out: a TabularForecaster.
    """
    y = train[target] - train[now] if change else train[target]

    if kind == "ridge":
        search = GridSearchCV(
            make_pipeline(StandardScaler(), Ridge()),
            {"ridge__alpha": RIDGE_ALPHAS},
            cv=TimeSeriesSplit(n_splits=5, gap=24),
            scoring="neg_root_mean_squared_error",
        )
        search.fit(train[cols], y)
        estimator = search.best_estimator_
    elif kind == "rf":
        settings = dict(n_estimators=100, max_depth=8, min_samples_leaf=5,
                        n_jobs=-1, random_state=42)
        settings.update(params)
        estimator = RandomForestRegressor(**settings).fit(train[cols], y)
    else:
        raise ValueError("kind must be 'ridge' or 'rf'")

    return TabularForecaster(estimator, cols, now, target, change)

class RainForecaster:
    """Random Forest classifier: probability of rain (more than 0.1 mm) 24 hours ahead."""

    def __init__(self, estimator, cols):
        self.estimator = estimator   # trained RandomForestClassifier
        self.cols = cols             # input column names, in the right order

    def predict(self, part):
        """In: a DataFrame with the input columns. Out: numpy array of rain probabilities."""
        return self.estimator.predict_proba(part[self.cols])[:, 1]


def train_rain_forecaster(train, cols, **params):
    """Train the rain probability model on the training rows.

    In: training rows (with 'target_rain_24h'), input columns.
    Out: a RainForecaster.
    """
    settings = dict(n_estimators=200, max_depth=6, min_samples_leaf=20,
                    n_jobs=-1, random_state=42)
    settings.update(params)
    estimator = RandomForestClassifier(**settings).fit(train[cols], train["target_rain_24h"])
    return RainForecaster(estimator, cols)