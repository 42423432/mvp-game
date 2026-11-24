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


# ---------------- augmentation (training split only) ----------------

def _shift_time(x, rng, max_shift=3):
    shift = int(rng.integers(-max_shift, max_shift + 1))
    if shift == 0:
        return x
    out = np.empty_like(x)
    if shift > 0:
        out[:shift] = x[0]
        out[shift:] = x[:-shift]
    else:
        out[shift:] = x[-1]
        out[:shift] = x[-shift:]
    return out


def _jitter(x, rng, sigma=0.01):
    noise = rng.normal(0, sigma, x.shape).astype(np.float32)
    noise[:, -2:] = 0.0
    return (x + noise).astype(np.float32)


def _scale(x, rng, amount=0.08):
    out = x.copy()
    out[:, :-2] *= 1.0 + rng.uniform(-amount, amount)
    return out


def _mirror(x):
    hand = 21 * 3
    out = x.copy()
    left = out[:, 0:hand].copy()
    right = out[:, hand:2 * hand].copy()
    for block in (left, right):
        block[:, 0::3] *= -1.0
    out[:, 0:hand] = right
    out[:, hand:2 * hand] = left
    flag_a = out[:, -2].copy()
    flag_b = out[:, -1].copy()
    out[:, -2] = flag_b
    out[:, -1] = flag_a
    return out


def _time_warp(x, rng, low=0.8, high=1.25):
    frames = x.shape[0]
    target = max(8, int(round(frames * rng.uniform(low, high))))
    source = np.arange(frames)
    stretched = np.empty((target, x.shape[1]), dtype=np.float32)
    for feature in range(x.shape[1]):
        stretched[:, feature] = np.interp(np.linspace(0, frames - 1, target), source, x[:, feature])
    out = np.empty_like(x)
    for feature in range(x.shape[1]):
        out[:, feature] = np.interp(np.linspace(0, target - 1, frames), np.arange(target), stretched[:, feature])
    return out


def augment_split(X, y, copies, rng):
    if copies <= 0:
        return X, y
    Xs, ys = [X], [y]
    for _ in range(copies):
        augmented = X.copy()
        for index in range(len(augmented)):
            if rng.random() < 0.5:
                augmented[index] = _shift_time(augmented[index], rng)
            if rng.random() < 0.5:
                augmented[index] = _jitter(augmented[index], rng)
            if rng.random() < 0.5:
                augmented[index] = _scale(augmented[index], rng)
            if rng.random() < 0.5:
                augmented[index] = _mirror(augmented[index])
            if rng.random() < 0.5:
                augmented[index] = _time_warp(augmented[index], rng)
        Xs.append(augmented)
        ys.append(y)
    return np.concatenate(Xs, axis=0), np.concatenate(ys, axis=0)


def class_weights(y_index, classes, mode):
    if mode == "none":
        return None
    counts = np.bincount(y_index, minlength=classes).astype(np.float64)
    counts[counts == 0] = 1.0
    if mode == "inverse":
        weights = len(y_index) / (classes * counts)
    else:  # sqrt: gentler than inverse when a class has 2 samples
        weights = np.sqrt(len(y_index) / (classes * counts))
    return torch.tensor(weights, dtype=torch.float32)


def score_predictions(truths, predictions, classes):
    confusion = np.zeros((classes, classes), dtype=int)
    for truth, predicted in zip(truths, predictions):
        confusion[truth, predicted] += 1
    recalls, precisions, f1s = [], [], []
    for index in range(classes):
        true_positive = confusion[index, index]
        recalls.append(true_positive / max(1, confusion[index].sum()))
        precisions.append(true_positive / max(1, confusion[:, index].sum()))
        precision, recall = precisions[-1], recalls[-1]
        f1s.append(2 * precision * recall / max(1e-9, precision + recall))
    return confusion, float(np.mean(recalls)), float(np.mean(f1s)), recalls, precisions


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
    parser.add_argument("--balance", choices=("none", "sqrt", "inverse"), default="sqrt",
                        help="class weights for the cross-entropy loss")
    parser.add_argument("--augment", type=int, default=2,
                        help="extra augmented copies of the training split (0 disables)")
    parser.add_argument("--features", choices=("flat", "geom"), default="geom",
                        help="flat = raw landmark windows; geom = 3D joint angles/distances summary")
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
    X_train_raw, y_train_aug = augment_split(X[train_idx], y_index[train_idx], args.augment, rng)
    if args.features == "geom":
        from features import geometry_features_batch

        F_train = geometry_features_batch(X_train_raw)
        F_val = geometry_features_batch(X[val_idx])
        feature_mode = "geom"
    else:
        F_train = X_train_raw.reshape(len(X_train_raw), -1)
        F_val = X[val_idx].reshape(len(val_idx), -1)
        feature_mode = "flat"
    mean = F_train.mean(axis=0)
    std = F_train.std(axis=0) + 1e-6
    F_train = (F_train - mean) / std
    F_val = (F_val - mean) / std
    input_dim = int(F_train.shape[1])

    train_ds = TensorDataset(torch.from_numpy(F_train.astype(np.float32)), torch.from_numpy(y_train_aug))
    val_ds = TensorDataset(torch.from_numpy(F_val.astype(np.float32)), torch.from_numpy(y_index[val_idx]))
    train_loader = DataLoader(train_ds, batch_size=min(args.batch, len(train_ds)), shuffle=True)
    val_loader = DataLoader(val_ds, batch_size=min(args.batch, len(val_ds)))

    torch.manual_seed(args.seed)
    model = GestureMLP(input_dim, len(labels))
    weights = class_weights(y_index[train_idx], len(labels), args.balance)
    criterion = nn.CrossEntropyLoss(weight=weights)
    optimiser = torch.optim.Adam(model.parameters(), lr=args.lr, weight_decay=1e-4)
    print(f"train windows {len(train_idx)} -> augmented {len(train_ds)} (x{args.augment + 1}); "
          f"features {feature_mode} dim {input_dim}; "
          f"class weights {None if weights is None else [round(float(w), 2) for w in weights]}")

    best_score = -1.0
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
        val_acc, val_loss, val_predictions = evaluate(model, val_loader, criterion)
        _, val_balanced, val_f1, _, _ = score_predictions(y_index[val_idx], val_predictions, len(labels))
        if val_balanced >= best_score:
            best_score = val_balanced
            best_state = {key: value.detach().clone() for key, value in model.state_dict().items()}
        if epoch % 10 == 0 or epoch == 1:
            print(f"epoch {epoch:3d}  train_loss {running / len(train_ds):.3f}  "
                  f"val_acc {val_acc:.3f}  val_bal {val_balanced:.3f}  macroF1 {val_f1:.3f}")

    model.load_state_dict(best_state)
    val_acc, val_loss, predictions = evaluate(model, val_loader, criterion)
    confusion, val_balanced, val_f1, recalls, precisions = score_predictions(
        y_index[val_idx], predictions, len(labels)
    )

    per_class = {}
    per_class_precision = {}
    print("\nlabels:", labels)
    print("confusion (rows = truth):")
    for label_index, label in enumerate(labels):
        per_class[label] = round(float(recalls[label_index]), 3)
        per_class_precision[label] = round(float(precisions[label_index]), 3)
        print(f"  {label:<12} {confusion[label_index].tolist()}  "
              f"recall {recalls[label_index]:.2f}  precision {precisions[label_index]:.2f}")

    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    checkpoint = {
        "state_dict": model.state_dict(),
        "labels": labels,
        "window": window,
        "input_dim": input_dim,
        "frame_dim": frame_dim,
        "feature_mode": feature_mode,
        "mean": mean.tolist(),
        "std": std.tolist(),
        "val_acc": float(val_acc),
        "val_balanced": float(val_balanced),
        "val_f1": float(val_f1),
        "val_loss": float(val_loss),
        "per_class_recall": per_class,
        "per_class_precision": per_class_precision,
        "samples": len(X),
        "counts": dict(sorted(counts.items())),
    }
    torch.save(checkpoint, args.out)
    with open(os.path.splitext(args.out)[0] + ".json", "w", encoding="utf-8") as handle:
        json.dump({key: value for key, value in checkpoint.items() if key != "state_dict"}, handle,
                  ensure_ascii=False, indent=2)
    print(f"\nval_acc {val_acc:.3f}  val_bal {val_balanced:.3f}  macroF1 {val_f1:.3f}  saved {args.out}")


if __name__ == "__main__":
    main()

