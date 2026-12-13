"""48 kHz stereo. Each 3.33 ms packet also carries a copy from 10 ms ago."""
import struct
import numpy as np

HEADER = struct.Struct("!4sQ")
SIZE = 160 * 4
DEPTH = 27


def encode(raw, seq, history):
    for offset in range(0, len(raw), SIZE):
        chunk = raw[offset:offset+SIZE]
        previous = history[seq % 3]
        history[seq % 3] = chunk
        yield HEADER.pack(b"PCM2", seq) + chunk + previous
        seq += 1


class Buffer:
    def __init__(self):
        self.pending = {}
        self.cursor = None
        self.tail = np.zeros(2, np.float32)
        self.fade = np.linspace(0, 1, 160, dtype=np.float32)[:, None]
        self.missing = False
        self.latest = -1

    def add(self, packet):
        if len(packet) != HEADER.size + SIZE*2 or packet[:4] != b"PCM2":
            return
        _, seq = HEADER.unpack_from(packet)
        if seq > self.latest + 90 and self.latest >= 0:
            self.__init__()
        self.latest = max(seq, self.latest)
        for n, start in ((seq, HEADER.size), (seq-3, HEADER.size+SIZE)):
            if n >= max(0, self.latest-60, self.cursor or 0):
                self.pending[n] = packet[start:start+SIZE]
        if len(self.pending) > 60:
            self.pending = {n:v for n,v in self.pending.items() if n > self.latest-DEPTH}
            self.cursor = None
        if self.cursor is None and len(self.pending) >= DEPTH:
            self.cursor = min(self.pending)

    def read(self):
        chunks = []
        for _ in range(3):
            raw = self.pending.pop(self.cursor, None)
            self.cursor += 1
            if raw is None:
                data = self.tail * (1-self.fade)
            else:
                data = np.frombuffer(raw, "<i2").reshape(-1, 2).astype(np.float32)/32768
                if self.missing:
                    data *= self.fade
            self.missing = raw is None
            self.tail = data[-1]
            chunks.append(data)
        return np.concatenate(chunks)
