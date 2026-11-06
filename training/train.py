"""Train a small MLP on recorded landmark windows.

Input: (window, 128) vectors from collect.py. Output: one gesture label per window. The model is
deliberately small (two hidden layers) because the dataset is hundreds of samples, not millions.
"""

import argparse
import json
import os
from collections import Counter

import numpy as np
import torch
from torch import nn
from torch.utils.data import DataLoader, TensorDataset

HERE = os.path.dirname(os.path.abspath(__file__))


class GestureMLP(nn.Module):
    def __init__(self, input_dim, classes):
        super().__init__()
        self.net = nn.Sequential(
            nn.Flatten(),
            nn.Linear(input_dim, 512),
            nn.ReLU(),
            nn.Dropout(0.3),
            nn.Linear(512, 256),
            nn.ReLU(),
            nn.Dropout(0.15),
            nn.Linear(256, classes),
        )

    def forward(self, x):
        return self.net(x)


def stratified_split(y, val_frac, rng):
    train_idx, val_idx = [], []
    for label in np.unique(y):
        idx = np.where(y == label)[0]
        rng.shuffle(idx)
        n_val = max(1, int(round(len(idx) * val_frac))) if len(idx) >= 2 else 0
        val_idx.extend(idx[:n_val].tolist())
        train_idx.extend(idx[n_val:].tolist())
    return np.array(sorted(train_idx)), np.array(sorted(val_idx))


def evaluate(model, loader, criterion):
    model.eval()
    correct = 0
    total = 0
    loss_sum = 0.0
    predictions = []
    with torch.no_grad():
        for xb, yb in loader:
            logits = model(xb)
            loss_sum += float(criterion(logits, yb)) * len(xb)
            predicted = logits.argmax(dim=1)
            predictions.extend(predicted.tolist())
            correct += int((predicted == yb).sum())
            total += len(xb)
    return correct / max(1, total), loss_sum / max(1, total), predictions


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", default=os.path.join(HERE, "data", "gesture_data.npz"))
    parser.add_argument("--out", default=os.path.join(HERE, "models", "gesture_mlp.pt"))
    parser.add_argument("--epochs", type=int, default=80)
    parser.add_argument("--batch", type=int, default=32)
    parser.add_argument("--lr", type=float, default=1e-3)
    parser.add_argument("--val-frac", type=float, default=0.2)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--min-samples", type=int, default=5, help="drop labels with fewer windows")
    args = parser.parse_args()

    if not os.path.exists(args.data):
        raise SystemExit(f"no dataset at {args.data}; run collect.py first")
    data = np.load(args.data, allow_pickle=False)
    X = data["X"].astype(np.float32)
    y = data["y"].astype(str)
    if len(X) == 0:
        raise SystemExit("dataset is empty")
    if X.ndim != 3:
        raise SystemExit(f"expected (N, window, {128}), got {X.shape}")

    counts = Counter(y.tolist())
    labels = sorted(label for label, count in counts.items() if count >= args.min_samples)
    mask = np.isin(y, labels)
    X, y = X[mask], y[mask]
    if len(labels) < 2:
        raise SystemExit(f"need at least two labels with >= {args.min_samples} samples; have {dict(counts)}")
    label_to_index = {label: index for index, label in enumerate(labels)}
    y_index = np.array([label_to_index[label] for label in y], dtype=np.int64)

    rng = np.random.default_rng(args.seed)
    train_idx, val_idx = stratified_split(y_index, args.val_frac, rng)
    if len(train_idx) == 0 or len(val_idx) == 0:
        raise SystemExit("not enough samples for a train/validation split")

    window = X.shape[1]
    frame_dim = X.shape[2]
    input_dim = int(window * frame_dim)
    mean = X[train_idx].mean(axis=(0, 1), keepdims=False)
    std = X[train_idx].std(axis=(0, 1), keepdims=False) + 1e-6
    Xn = (X - mean) / std

    train_ds = TensorDataset(torch.from_numpy(Xn[train_idx]), torch.from_numpy(y_index[train_idx]))
    val_ds = TensorDataset(torch.from_numpy(Xn[val_idx]), torch.from_numpy(y_index[val_idx]))
    train_loader = DataLoader(train_ds, batch_size=min(args.batch, len(train_ds)), shuffle=True)
    val_loader = DataLoader(val_ds, batch_size=min(args.batch, len(val_ds)))

    torch.manual_seed(args.seed)
    model = GestureMLP(input_dim, len(labels))
    criterion = nn.CrossEntropyLoss()
    optimiser = torch.optim.Adam(model.parameters(), lr=args.lr, weight_decay=1e-4)

    best_acc = 0.0
    best_state = None
    for epoch in range(1, args.epochs + 1):
        model.train()
        running = 0.0
        for xb, yb in train_loader:
            optimiser.zero_grad()
            loss = criterion(model(xb), yb)
            loss.backward()
            optimiser.step()
            running += float(loss.detach()) * len(xb)
        val_acc, val_loss, _ = evaluate(model, val_loader, criterion)
        if val_acc >= best_acc:
            best_acc = val_acc
            best_state = {key: value.detach().clone() for key, value in model.state_dict().items()}
        if epoch % 10 == 0 or epoch == 1:
            print(f"epoch {epoch:3d}  train_loss {running / len(train_ds):.3f}  val_acc {val_acc:.3f}")

    model.load_state_dict(best_state)
    val_acc, val_loss, predictions = evaluate(model, val_loader, criterion)
    confusion = np.zeros((len(labels), len(labels)), dtype=int)
    for truth, predicted in zip(y_index[val_idx], predictions):
        confusion[truth, predicted] += 1

    per_class = {}
    print("\nlabels:", labels)
    print("confusion (rows = truth):")
    for label_index, label in enumerate(labels):
        row = confusion[label_index]
        recall = row[label_index] / max(1, row.sum())
        per_class[label] = round(float(recall), 3)
        print(f"  {label:<12} {row.tolist()}  recall {recall:.2f}")

    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    checkpoint = {
        "state_dict": model.state_dict(),
        "labels": labels,
        "window": window,
        "input_dim": input_dim,
        "frame_dim": frame_dim,
        "mean": mean.tolist(),
        "std": std.tolist(),
        "val_acc": float(val_acc),
        "val_loss": float(val_loss),
        "per_class_recall": per_class,
        "samples": len(X),
        "counts": dict(sorted(counts.items())),
    }
    torch.save(checkpoint, args.out)
    with open(os.path.splitext(args.out)[0] + ".json", "w", encoding="utf-8") as handle:
        json.dump({key: value for key, value in checkpoint.items() if key != "state_dict"}, handle,
                  ensure_ascii=False, indent=2)
    print(f"\nval_acc {val_acc:.3f}  saved {args.out}")


if __name__ == "__main__":
    main()

