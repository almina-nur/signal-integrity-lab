from dataclasses import dataclass
import hmac
import struct

import numpy as np


HEADER = struct.Struct("!4sIH")
MAGIC = b"SIL1"
MAX_SAMPLES = 2048


class PacketError(ValueError):
    """The receiver rejected an invalid packet."""


@dataclass(frozen=True)
class Packet:
    body: bytes
    tag: bytes


def sign(readings, sequence, key):
    payload = np.asarray(readings, dtype=">f4")
    if payload.ndim != 2 or payload.shape[1] != 2 or not 1 <= len(payload) <= MAX_SAMPLES:
        raise ValueError("Expected one to 2048 pairs of sensor samples.")
    if not np.isfinite(payload).all():
        raise ValueError("Sensor samples must be finite.")
    body = HEADER.pack(MAGIC, sequence, len(payload)) + payload.tobytes()
    return Packet(body, hmac.digest(key, body, "sha256"))


class Receiver:
    """Authenticate packets for one stream, accepting increasing sequence numbers."""

    def __init__(self, key):
        self.key = key
        self.last_sequence = -1

    def receive(self, packet):
        if not hmac.compare_digest(packet.tag, hmac.digest(self.key, packet.body, "sha256")):
            raise PacketError("integrity")
        if len(packet.body) < HEADER.size:
            raise PacketError("format")
        magic, sequence, count = HEADER.unpack_from(packet.body)
        if magic != MAGIC or not 1 <= count <= MAX_SAMPLES or len(packet.body) != HEADER.size + count * 8:
            raise PacketError("format")
        if sequence <= self.last_sequence:
            raise PacketError("replay")
        readings = np.frombuffer(packet.body, dtype=">f4", offset=HEADER.size).reshape(count, 2).astype(np.float32)
        if not np.isfinite(readings).all():
            raise PacketError("format")
        self.last_sequence = sequence
        return readings
