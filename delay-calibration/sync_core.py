"""Portable profile validation, click generation and bounded PCM buffering."""
import json
import math
import struct
from dataclasses import dataclass, asdict
from threading import Lock

LIMIT = 500
FRAME = 4  # interleaved stereo signed 16-bit PCM

@dataclass(frozen=True)
class Profile:
    source: str
    cable_playback: str
    a: str
    b: str
    offset_ms: int
    version: int = 1

    def validate(self):
        if type(self.version) is not int or self.version != 1:
            raise ValueError('Unsupported profile version.')
        if any(not isinstance(x, str) or not x.strip() for x in (self.source, self.cable_playback, self.a, self.b)):
            raise ValueError('Select a source and both outputs.')
        if self.a == self.b:
            raise ValueError('Select two different outputs.')
        if self.cable_playback in (self.a, self.b):
            raise ValueError('Do not route an output back into the cable playback device.')
        delays(self.offset_ms)
        return self

    @classmethod
    def load(cls, path):
        return cls(**json.loads(path.read_text(encoding='utf-8'))).validate()

    def save(self, path):
        self.validate()
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_suffix('.tmp')
        temp.write_text(json.dumps(asdict(self), indent=2) + chr(10), encoding='utf-8')
        temp.replace(path)


def delays(offset):
    if type(offset) is not int or not -LIMIT <= offset <= LIMIT:
        raise ValueError(f'Delay must be a whole number from {-LIMIT} to {LIMIT} ms.')
    return max(offset, 0), max(-offset, 0)


def find_unique(devices, name, direction):
    matches = [i for i, d in devices if d['name'] == name and d[direction] >= 2]
    if len(matches) != 1:
        why = 'unavailable' if not matches else 'ambiguous; rename one device in Windows'
        raise ValueError(f'{name}: {why}.')
    return matches[0]


class Click:
    def __init__(self, rate):
        self.period = rate * FRAME
        n = max(2, round(rate * .014))
        burst = bytearray()
        for i in range(n):
            sample = round(1800 * math.sin(2 * math.pi * 1200 * i / rate)
                           * math.sin(math.pi * i / (n-1)) ** 2)
            burst.extend(struct.pack('<hh', sample, sample))
        self.audio = bytes(burst).ljust(self.period, bytes(1))
        self.position = self.period // 2 // FRAME * FRAME

    def read(self, frames):
        size = frames * FRAME
        first = min(size, self.period - self.position)
        data = self.audio[self.position:self.position + first]
        left = size - first
        whole, tail = divmod(left, self.period)
        self.position = (self.position + size) % self.period
        return data + self.audio * whole + self.audio[:tail]


class Fifo:
    def __init__(self, rate, delay_ms, base_ms=150):
        self.base = round(rate * (base_ms + delay_ms) / 1000) * FRAME
        self.capacity = self.base + rate * FRAME
        self.buf = bytearray(self.capacity)
        self.head = self.size = self.under = self.over = 0
        self.ready = False
        self.lock = Lock()

    def put(self, payload):
        n = len(payload)
        if not n or n % FRAME:
            return
        with self.lock:
            if self.size + n > self.capacity:
                self.size = self.head = 0
                self.ready = False
                self.over += 1
            if n > self.capacity:
                return
            pos = (self.head + self.size) % self.capacity
            first = min(n, self.capacity - pos)
            self.buf[pos:pos+first] = payload[:first]
            if n > first:
                self.buf[:n-first] = payload[first:]
            self.size += n

    def get(self, size):
        with self.lock:
            prefix = 0
            if not self.ready:
                usable = min(size, self.size - self.base)
                if usable <= 0:
                    return bytes(size)
                prefix = size - usable
                size = usable
                self.ready = True
            if self.size < size:
                self.size = self.head = 0
                self.ready = False
                self.under += 1
                return bytes(size)
            first = min(size, self.capacity - self.head)
            data = bytes(self.buf[self.head:self.head+first])
            if size > first:
                data += bytes(self.buf[:size-first])
            self.head = (self.head + size) % self.capacity
            self.size -= size
            return bytes(prefix) + data
