from dataclasses import dataclass

import numpy as np


def sigmoid(value):
    return 1 / (1 + np.exp(-np.clip(value, -50, 50)))


@dataclass
class TinyMLP:
    mean: np.ndarray
    scale: np.ndarray
    hidden_weights: np.ndarray
    hidden_bias: np.ndarray
    output_weights: np.ndarray
    output_bias: float

    def predict(self, features):
        inputs = (features - self.mean) / self.scale
        hidden = np.tanh(inputs @ self.hidden_weights + self.hidden_bias)
        return sigmoid(hidden @ self.output_weights + self.output_bias)

    @classmethod
    def fit(cls, features, labels, *, seed=7, epochs=180):
        """Train one tanh layer with minibatch gradient descent and binary log loss."""
        rng = np.random.default_rng(seed)
        mean = features.mean(axis=0)
        scale = np.maximum(features.std(axis=0), 1e-6)
        xs = (features - mean) / scale
        ys = np.asarray(labels, dtype=float)
        hidden_weights = rng.normal(0, 0.25, (xs.shape[1], 8))
        hidden_bias = np.zeros(8)
        output_weights = rng.normal(0, 0.25, 8)
        output_bias = 0.0
        loss = []

        for _ in range(epochs):
            for batch in np.array_split(rng.permutation(len(xs)), max(1, len(xs) // 64)):
                inputs = xs[batch]
                hidden = np.tanh(inputs @ hidden_weights + hidden_bias)
                prediction = sigmoid(hidden @ output_weights + output_bias)
                output_error = (prediction - ys[batch]) / len(batch)
                hidden_error = (output_error[:, None] * output_weights) * (1 - hidden ** 2)
                output_weights -= 0.075 * (hidden.T @ output_error)
                output_bias -= 0.075 * output_error.sum()
                hidden_weights -= 0.075 * (inputs.T @ hidden_error)
                hidden_bias -= 0.075 * hidden_error.sum(axis=0)
            logits = np.tanh(xs @ hidden_weights + hidden_bias) @ output_weights + output_bias
            loss.append(float(np.mean(np.logaddexp(0, logits) - ys * logits)))

        return cls(mean, scale, hidden_weights, hidden_bias, output_weights, float(output_bias)), loss
