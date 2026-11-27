# Signal Integrity Lab

[Türkçe README](README.md)

Signal Integrity Lab follows a synthetic impact from a vibrating membrane to an authenticated sensor packet and a machine learning decision. Change the impact position, add sensor noise, replay a packet, and adjust the threshold. The 3D simulation, sensor traces, and benchmark curves share the same data pipeline.

![The 3D wave, sensor traces and threshold dashboard](reports/demo.png)

## Run locally

Use Python 3.10 or later. Run these commands from the project directory.

```sh
python -m pip install -r requirements.txt
python -m signal_lab serve
```

Open [127.0.0.1:8765](http://127.0.0.1:8765). The server listens on the local machine. To build an offline demo that opens directly in a browser, run `python -m signal_lab export`. That version replays precomputed Python experiments and supports the same controls.

## Pipeline

| Stage | Implementation |
| --- | --- |
| Simulate | Explicit finite differences solve a damped wave equation on a 45 × 31 grid. The boundary is fixed, the initial displacement is Gaussian, and the initial velocity is zero. Two virtual sensors sample the surface at fixed positions. |
| Verify | The packet sequence number, sample count and big-endian samples are authenticated together with HMAC-SHA256. The receiver compares authentication tags and rejects duplicate or older sequence numbers. Each demo run uses a new shared key. |
| Classify | A 4–8–1 neural network is trained in NumPy using mini-batch gradient descent and manually derived backpropagation. Each displayed decision uses only the prefix of the accepted recording up to the selected simulation step. |
| Evaluate | Compare the MLP with an energy difference rule. Sweep the decision threshold and report both the fraction of cases selected and the error rate among selected cases. |

## Reproduce the benchmark

```sh
python -m unittest discover -s tests -v
python -m signal_lab benchmark
```

The training set contains 720 seeded synthetic recordings. Three separately seeded test groups contain 240 cases each. The stress group combines impacts near the center, where the two sensors see similar patterns, with higher sensor noise. Evaluation uses randomized observation lengths. The table reports forced decisions at the 50% threshold.

| Test group | NumPy MLP | Energy rule |
| --- | ---: | ---: |
| Clean | 240 / 240 | 240 / 240 |
| Noisy | 157 / 240 | 151 / 240 |
| Near center, high noise | 122 / 240 | 116 / 240 |

At an 80% threshold, the noisy group has 101 accepted cases and 26 errors among them. The stress group has 85 accepted cases and 41 errors. This difference illustrates why a threshold selected under one noise distribution needs re-evaluation under a different distribution. The score is uncalibrated. These results characterize the simulator and its data distributions.

![Training loss and risk–coverage curves](reports/benchmark.png)

### Demo sequence

1. Choose a left or right impact and play the wave. Scrub the timeline to see what information the model has at an early step.
2. Switch to sensor noise. The receiver can authenticate a noisy recording because the noise was already present when the packet was signed.
3. Select content modification or replay. The receiver rejects the packet before the classification step.
4. Switch to the stress cohort and move the threshold. Compare errors and coverage together.

The demo scopes sequence tracking to a single in-process receiver. A deployment would require persisted stream identity and sequence state, managed keys, and evaluation on recordings from the intended physical equipment.
