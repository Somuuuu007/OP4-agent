"""The logistic function the combiner uses at inference and the fit command uses in training."""
import math


def sigmoid(z):
    return 1 / (1 + math.exp(-z)) if z >= 0 else math.exp(z) / (1 + math.exp(z))


def predict(model, features):
    """Probability of pass: sigmoid(bias + sum of weight * feature)."""
    z = model["bias"] + sum(w * features.get(name, 0.0) for name, w in model["weights"].items())
    return sigmoid(z)
