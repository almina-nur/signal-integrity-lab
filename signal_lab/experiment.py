from functools import lru_cache
import secrets

import numpy as np

from .model import TinyMLP
from .transport import Packet, PacketError, Receiver, sign
from .wave import HEIGHT, SENSORS, STEPS, WIDTH, features, simulate


IMPACTS = {"left": (8, 11), "right": (36, 19), "near-left": (20, 20), "near-right": (25, 9)}
SCENARIOS = {"clean": 0.0, "noisy": 0.26, "heavy-noise": 0.55, "tampered": 0.0, "replay": 0.0}


def dataset(seed, size, severity, *, near_center=False):
    rng = np.random.default_rng(seed)
    labels = np.arange(size) % 2
    distance = rng.uniform(0.4, 4.4, size) if near_center else rng.uniform(2, 16, size)
    xs = (WIDTH - 1) / 2 + distance * (2 * labels - 1)
    ys = rng.uniform(6, HEIGHT - 7, size)
    damping = rng.uniform(0.01, 0.05, size)
    wave = simulate(np.column_stack((xs, ys)), damping).readings
    noisy = wave + rng.normal(size=wave.shape) * rng.uniform(*severity, size=size)[:, None, None]
    endpoint = rng.integers(12, STEPS + 1, size)
    return features(noisy)[np.arange(size), endpoint], labels


def operating_points(scores, labels):
    correct = (scores >= 0.5) == labels
    certainty = np.maximum(scores, 1 - scores)
    rows = []
    for percentage in range(50, 100):
        accepted = certainty >= percentage / 100
        errors = int((accepted & ~correct).sum())
        selected = int(accepted.sum())
        rows.append({"threshold": percentage, "accepted": selected, "errors": errors})
    return rows


@lru_cache(maxsize=1)
def trained():
    inputs, labels = dataset(1701, 720, (0, 0.33))
    return TinyMLP.fit(inputs, labels)


@lru_cache(maxsize=1)
def benchmark():
    model, loss = trained()
    cohorts = {
        "clean": dataset(2711, 240, (0, 0)),
        "noisy": dataset(5717, 240, (0.17, 0.37)),
        "stress": dataset(9929, 240, (0.32, 0.57), near_center=True),
    }
    results = {}
    for cohort, (inputs, labels) in cohorts.items():
        probability = model.predict(inputs)
        results[cohort] = {
            "size": len(labels),
            "mlp_correct": int(((probability >= 0.5) == labels).sum()),
            "energy_correct": int(((inputs[:, 0] >= 0) == labels).sum()),
            "points": operating_points(probability, labels),
        }
    return {"training_size": 720, "loss": [round(value, 7) for value in loss], "cohorts": results}


@lru_cache(maxsize=len(IMPACTS))
def surface(impact):
    return simulate([IMPACTS[impact]], keep_frames=True)


def run(impact, scenario, *, include_frames=True):
    wave = surface(impact)
    deviation = SCENARIOS[scenario]
    rng = np.random.default_rng(803 + list(IMPACTS).index(impact))
    samples = (wave.readings[0] + rng.normal(0, deviation, wave.readings[0].shape)).astype(np.float32)
    key = secrets.token_bytes(32)
    packet = sign(samples, 1, key)
    receiver = Receiver(key)
    if scenario == "tampered":
        body = bytearray(packet.body)
        body[-2] ^= 1
        packet = Packet(bytes(body), packet.tag)
    elif scenario == "replay":
        receiver.receive(packet)

    score = None
    try:
        received = receiver.receive(packet)
    except PacketError as error:
        status = str(error)
    else:
        score = trained()[0].predict(features(received[None, ...])[0]).tolist()
        status = "accepted"

    result = {
        "impact": impact,
        "origin": "left" if IMPACTS[impact][0] < WIDTH // 2 else "right",
        "scenario": scenario,
        "status": status,
        "steps": STEPS,
        "width": WIDTH,
        "height": HEIGHT,
        "sensors": SENSORS,
        "readings": np.round(samples.astype(float), 5).tolist(),
        "scores": score,
    }
    if include_frames:
        result["frames"] = np.rint(wave.frames[0] * 1000).astype(np.int16).reshape(STEPS + 1, -1).tolist()
    return result
