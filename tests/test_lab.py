import unittest

import numpy as np

from signal_lab.experiment import benchmark, run
from signal_lab.transport import Packet, PacketError, Receiver, sign
from signal_lab.wave import HEIGHT, STEPS, WIDTH, features, simulate


class SimulationTests(unittest.TestCase):
    def test_fixed_edges_and_finite_field(self):
        waves = simulate([(8, 11), (WIDTH - 1 - 8, 19)], keep_frames=True)
        self.assertEqual(waves.frames.shape, (2, STEPS + 1, HEIGHT, WIDTH))
        self.assertTrue(np.isfinite(waves.frames).all())
        self.assertTrue(np.all(waves.frames[:, :, (0, -1), :] == 0))
        self.assertTrue(np.all(waves.frames[:, :, :, (0, -1)] == 0))

    def test_left_and_right_symmetry(self):
        waves = simulate([(8, 11), (WIDTH - 1 - 8, 11)])
        np.testing.assert_allclose(waves.readings[0], waves.readings[1, :, ::-1], atol=2e-6)

    def test_features_do_not_use_future_measurements(self):
        readings = simulate([(8, 11)]).readings
        np.testing.assert_array_equal(features(readings[:, :24]), features(readings)[:, :24])


class TransportTests(unittest.TestCase):
    key = b"a unit test key only"

    def test_content_change_and_repeated_sequence(self):
        samples = np.array([[0.25, -0.5], [0.0, 1.0]], dtype=np.float32)
        packet = sign(samples, 4, self.key)
        broken = Packet(packet.body[:-1] + bytes([packet.body[-1] ^ 1]), packet.tag)
        receiver = Receiver(self.key)
        with self.assertRaisesRegex(PacketError, "integrity"):
            receiver.receive(broken)
        np.testing.assert_array_equal(receiver.receive(packet), samples)
        with self.assertRaisesRegex(PacketError, "replay"):
            receiver.receive(packet)
        with self.assertRaisesRegex(PacketError, "replay"):
            receiver.receive(sign(samples, 3, self.key))
        np.testing.assert_array_equal(receiver.receive(sign(samples, 5, self.key)), samples)

    def test_other_key_and_nonfinite_samples(self):
        with self.assertRaisesRegex(PacketError, "integrity"):
            Receiver(b"other key").receive(sign([[.1, .2]], 0, self.key))
        with self.assertRaises(ValueError):
            sign([[.1, float("nan")]], 0, self.key)


class PipelineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = benchmark()

    def test_learning_and_threshold_counts(self):
        self.assertLess(self.report["loss"][-1], self.report["loss"][0])
        self.assertEqual(len(self.report["cohorts"]), 3)
        for cohort in self.report["cohorts"].values():
            points = cohort["points"]
            self.assertEqual(points[0]["accepted"], cohort["size"])
            self.assertEqual(points[0]["errors"], cohort["size"] - cohort["mlp_correct"])
            self.assertTrue(all(a["accepted"] >= b["accepted"] for a, b in zip(points, points[1:])))

    def test_authentication_gate(self):
        for scenario, expected in {"clean": "accepted", "noisy": "accepted", "tampered": "integrity", "replay": "replay"}.items():
            with self.subTest(scenario=scenario):
                session = run("left", scenario, include_frames=False)
                self.assertEqual(session["status"], expected)
                if expected == "accepted":
                    self.assertEqual(len(session["scores"]), STEPS + 1)
                else:
                    self.assertIsNone(session["scores"])


if __name__ == "__main__":
    unittest.main()
