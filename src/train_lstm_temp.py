"""Week 3, Step 9: LSTM for temperature (it predicts the 24-hour CHANGE)."""

import copy

import matplotlib
matplotlib.use("Agg")          # save the picture to a file, no window needed
import matplotlib.pyplot as plt
import numpy as np
import torch
from torch import nn

from data_loader import get_training_rows, load_all, time_split
from metrics import get_metrics
from sequences import build_sequences

torch.manual_seed(42)
np.random.seed(42)

df = get_training_rows(load_all())
train, val, test = time_split(df)
data, scaler = build_sequences(df, train, val, test)
tr, va = data["train"], data["val"]

# Target = change in 24 hours. We scale it with TRAINING numbers only.
change_tr = tr["y"] - tr["now"]
change_va = va["y"] - va["now"]
mu, sd = float(change_tr.mean()), float(change_tr.std())


def tensor(array):
    """numpy -> float32 torch tensor."""
    return torch.tensor(np.asarray(array), dtype=torch.float32)


X_tr, y_tr = tensor(tr["X"]), tensor((change_tr - mu) / sd)
X_va, y_va = tensor(va["X"]), tensor((change_va - mu) / sd)


class LSTMNet(nn.Module):
    """Reads 24 hours of 16 features, outputs one number (the scaled change)."""

    def __init__(self, n_features, hidden=32):
        super().__init__()
        self.lstm = nn.LSTM(n_features, hidden, batch_first=True)
        self.head = nn.Linear(hidden, 1)

    def forward(self, x):
        out, _ = self.lstm(x)               # (examples, 24, hidden)
        return self.head(out[:, -1, :]).squeeze(1)   # use the last hour's memory


model = LSTMNet(X_tr.shape[2])
loss_fn = nn.MSELoss()
optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)

MAX_EPOCHS, PATIENCE, BATCH = 60, 6, 64
best_val, best_state, wait, best_epoch = float("inf"), None, 0, 0
train_curve, val_curve = [], []

print(f"{'epoch':>5s} {'train RMSE':>11s} {'valid RMSE':>11s}   (error of the 24-hour change, in degrees C)")
for epoch in range(1, MAX_EPOCHS + 1):
    model.train()
    order = torch.randperm(len(X_tr))        # shuffle the training windows
    for i in range(0, len(order), BATCH):
        idx = order[i:i + BATCH]
        optimizer.zero_grad()
        loss = loss_fn(model(X_tr[idx]), y_tr[idx])
        loss.backward()
        optimizer.step()

    model.eval()
    with torch.no_grad():
        train_loss = loss_fn(model(X_tr), y_tr).item()
        val_loss = loss_fn(model(X_va), y_va).item()
    train_curve.append(train_loss ** 0.5 * sd)
    val_curve.append(val_loss ** 0.5 * sd)
    print(f"{epoch:5d} {train_curve[-1]:11.3f} {val_curve[-1]:11.3f}")

    if val_loss < best_val - 1e-4:
        best_val, best_epoch, wait = val_loss, epoch, 0
        best_state = copy.deepcopy(model.state_dict())
    else:
        wait += 1
        if wait >= PATIENCE:
            print(f"Early stopping: no improvement for {PATIENCE} epochs.")
            break

model.load_state_dict(best_state)            # go back to the best epoch
model.eval()
print(f"Best epoch: {best_epoch}")


def predict(part, X):
    """Predict the temperature: today's value + the predicted change."""
    with torch.no_grad():
        change = model(X).numpy() * sd + mu
    return part["now"] + change


results = {
    "baseline  valid": (va["y"], va["now"]),
    "LSTM      train": (tr["y"], predict(tr, X_tr)),
    "LSTM      valid": (va["y"], predict(va, X_va)),
}
print(f"\n{'':16s} {'RMSE':>7s} {'MAE':>7s} {'R2':>7s} {'bias':>7s}")
for name, (y_true, y_pred) in results.items():
    m = get_metrics(y_true, y_pred)
    print(f"{name:16s} {m['RMSE']:7.3f} {m['MAE']:7.3f} {m['R2']:7.3f} {float((y_pred - y_true).mean()):7.3f}")

# The loss curve picture
baseline_rmse = get_metrics(va["y"], va["now"])["RMSE"]
plt.figure(figsize=(8, 4.5))
plt.plot(range(1, len(train_curve) + 1), train_curve, label="train")
plt.plot(range(1, len(val_curve) + 1), val_curve, label="validation")
plt.axvline(best_epoch, color="gray", linestyle=":", label=f"best epoch ({best_epoch})")
plt.axhline(baseline_rmse, color="red", linestyle="--", label="baseline (validation)")
plt.xlabel("epoch")
plt.ylabel("RMSE of the 24 h change (degrees C)")
plt.title("LSTM for temperature: training vs validation error")
plt.legend()
plt.tight_layout()
plt.savefig("docs/lstm_loss_temperature.png", dpi=150)
print("Saved docs/lstm_loss_temperature.png")