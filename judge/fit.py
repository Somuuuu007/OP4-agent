"""Fit the combiner: a small logistic regression over the judge's signals, written as plain JSON.

Usage: python -m judge.fit --input features.jsonl --output weights.json

Each input line: {"id", "case_id", "label", "features": {name: number}}.
The regularisation strength and the decision threshold are chosen with cross-validation in which
all trajectories of a case sit in the same fold, so a case never helps predict itself.
"""
import argparse
import json
import math
import random

from judge.logistic import predict

L2_CHOICES = (0.001, 0.01, 0.1, 1.0)
N_FOLDS = 5
SEED = 2026
STEPS = 3000
LEARNING_RATE = 0.5


def train(rows, names, l2):
    """Full-batch gradient descent on log-loss with an L2 penalty on the weights (not the bias)."""
    weights = {name: 0.0 for name in names}
    bias = 0.0
    n = len(rows)
    for _ in range(STEPS):
        grad_w = {name: 0.0 for name in names}
        grad_b = 0.0
        for row in rows:
            error = predict({"weights": weights, "bias": bias}, row["features"]) - row["label"]
            grad_b += error
            for name in names:
                grad_w[name] += error * row["features"].get(name, 0.0)
        bias -= LEARNING_RATE * grad_b / n
        for name in names:
            weights[name] -= LEARNING_RATE * (grad_w[name] / n + l2 * weights[name])
    return {"weights": weights, "bias": bias}


def grouped_folds(rows):
    """Split rows into folds by case, so every trajectory of a case lands in the same fold."""
    cases = sorted({row["case_id"] for row in rows})
    random.Random(SEED).shuffle(cases)
    fold_of_case = {case: i % N_FOLDS for i, case in enumerate(cases)}
    return [[r for r in rows if fold_of_case[r["case_id"]] == k] for k in range(N_FOLDS)]


def out_of_fold_probabilities(rows, names, l2):
    """For each row, the probability from a model trained without that row's case."""
    probabilities = {}
    folds = grouped_folds(rows)
    for k, held_out in enumerate(folds):
        training = [r for j, fold in enumerate(folds) if j != k for r in fold]
        model = train(training, names, l2)
        for row in held_out:
            probabilities[row["id"]] = predict(model, row["features"])
    return probabilities


def log_loss(rows, probabilities):
    eps = 1e-9
    return -sum(
        r["label"] * math.log(probabilities[r["id"]] + eps) + (1 - r["label"]) * math.log(1 - probabilities[r["id"]] + eps)
        for r in rows
    ) / len(rows)


def balanced_accuracy(rows, probabilities, threshold):
    tp = sum(1 for r in rows if r["label"] == 1 and probabilities[r["id"]] >= threshold)
    tn = sum(1 for r in rows if r["label"] == 0 and probabilities[r["id"]] < threshold)
    pos = sum(r["label"] for r in rows)
    neg = len(rows) - pos
    return ((tp / pos if pos else 0.0) + (tn / neg if neg else 0.0)) / 2


def best_threshold(rows, probabilities):
    candidates = [t / 100 for t in range(5, 96)]
    return max(candidates, key=lambda t: (balanced_accuracy(rows, probabilities, t), -abs(t - 0.5)))


def fit(rows):
    names = sorted({name for row in rows for name in row["features"]})
    losses = {l2: log_loss(rows, out_of_fold_probabilities(rows, names, l2)) for l2 in L2_CHOICES}
    l2 = min(L2_CHOICES, key=lambda c: (losses[c], -c))
    oof = out_of_fold_probabilities(rows, names, l2)
    threshold = best_threshold(rows, oof)
    model = train(rows, names, l2)
    return {
        "weights": {name: round(w, 6) for name, w in model["weights"].items()},
        "bias": round(model["bias"], 6),
        "threshold": threshold,
        "feature_means": {name: round(sum(r["features"].get(name, 0.0) for r in rows) / len(rows), 6) for name in names},
        "l2": l2,
        "cv": {
            "folds": N_FOLDS,
            "grouped_by": "case_id",
            "log_loss_by_l2": {str(c): round(v, 6) for c, v in losses.items()},
            "oof_balanced_accuracy": round(balanced_accuracy(rows, oof, threshold), 6),
        },
        "n_rows": len(rows),
        "n_cases": len({r["case_id"] for r in rows}),
    }


def main():
    parser = argparse.ArgumentParser(description="Fit the combiner weights.")
    parser.add_argument("--input", required=True, help="features JSONL with labels")
    parser.add_argument("--output", required=True, help="where to write weights JSON")
    args = parser.parse_args()
    with open(args.input, encoding="utf-8") as f:
        rows = [json.loads(line) for line in f if line.strip()]
    result = fit(rows)
    with open(args.output, "w", encoding="utf-8", newline="\n") as f:
        json.dump(result, f, indent=2)
        f.write("\n")


if __name__ == "__main__":
    main()
