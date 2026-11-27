from dataclasses import dataclass

import numpy as np


WIDTH = 45
HEIGHT = 31
STEPS = 80
SENSORS = ((10, 15), (34, 15))
COURANT_SQUARED = 0.19


@dataclass(frozen=True)
class Waves:
    readings: np.ndarray
    frames: np.ndarray | None


def simulate(positions, damping=0.025, keep_frames=False):
    """Evolve Gaussian displacements with zero initial velocity and fixed edges."""
    positions = np.asarray(positions, dtype=float)
    if positions.ndim != 2 or positions.shape[1] != 2 or not len(positions):
        raise ValueError("Positions must be a nonempty sequence of (x, y) pairs.")
    decay = np.broadcast_to(damping, len(positions))
    stable = (decay >= 0) & (2 * decay + 8 * COURANT_SQUARED <= 4)
    if not np.all(stable & np.isfinite(decay)):
        raise ValueError("Damping exceeds the explicit scheme's stability range.")
    y, x = np.ogrid[:HEIGHT, :WIDTH]
    px, py = positions.T[:, :, None, None]
    current = np.exp(-((x - px) ** 2 + (y - py) ** 2) / 8).astype(np.float32)
    current[:, (0, -1), :] = 0
    current[:, :, (0, -1)] = 0
    laplacian = np.zeros_like(current)
    laplacian[:, 1:-1, 1:-1] = (
        current[:, 1:-1, :-2]
        + current[:, 1:-1, 2:]
        + current[:, :-2, 1:-1]
        + current[:, 2:, 1:-1]
        - 4 * current[:, 1:-1, 1:-1]
    )
    previous = current + 0.5 * COURANT_SQUARED * laplacian
    delta = (1 - decay).astype(np.float32)[:, None, None]
    next_frame = np.zeros_like(current)
    readings = np.empty((len(positions), STEPS + 1, len(SENSORS)), dtype=np.float32)
    frames = np.empty((len(positions), STEPS + 1, HEIGHT, WIDTH), dtype=np.float32) if keep_frames else None

    for t in range(STEPS + 1):
        if frames is not None:
            frames[:, t] = current
        for index, (sx, sy) in enumerate(SENSORS):
            readings[:, t, index] = current[:, sy, sx]
        inner = current[:, 1:-1, 1:-1]
        laplace = current[:, 1:-1, :-2] + current[:, 1:-1, 2:] + current[:, :-2, 1:-1] + current[:, 2:, 1:-1] - 4 * inner
        next_frame[:, 1:-1, 1:-1] = inner + delta * (inner - previous[:, 1:-1, 1:-1]) + COURANT_SQUARED * laplace
        previous, current, next_frame = current, next_frame, previous

    return Waves(readings, frames)


def features(readings):
    """Return causal features for every prefix of each two-sensor recording."""
    readings = np.asarray(readings, dtype=np.float64)
    energy = np.cumsum(readings ** 2, axis=1)
    signed = np.cumsum(readings, axis=1)
    positive = np.maximum.accumulate(readings, axis=1)
    negative = np.maximum.accumulate(-readings, axis=1)

    def difference(values, scale):
        return (values[..., 1] - values[..., 0]) / (np.abs(values).sum(axis=-1) + scale)

    return np.stack((difference(energy, 0.05), difference(positive, 0.08), difference(negative, 0.08), difference(signed, 0.15)), axis=-1)
