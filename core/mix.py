"""Music bed + sound effects, mixed under the voice -> mix.wav.

Several reels had their own mix.py: synthesised drums and chords, whooshes on scene cuts,
pops when a chip appears, a ding on a reveal, all placed by hand at times read from
cfg.json. This module is the shared version. An episode describes its sound in
script.yaml and the builder turns it into mix.wav next to vo.wav:

    mix:
      music: {bpm: 112, chords: [[57, 60, 64], [53, 57, 60]], from: SC.1.0, gain: 0.3}
      cues:
        - {sound: whoosh, at: SC.2.0-0.12, gain: 0.45}
        - {sound: pop, at: CAP.7.0}
        - {sound: tick, each: rounds, at: cd, repeat: 6, step: 0.3}

`at` is seconds, or a path into cfg.json (`SC.2.0` = cfg["SC"][2][0]) with an optional
+/- offset. With `each`, the path is read from every item of that list first (one cue
per round, say). Everything is synthesised with numpy, so there are no samples to
license and no extra dependency.

The renderer uses mix.wav instead of vo.wav when it is at least as new as vo.wav
(core.render.pick_audio).
"""
from __future__ import annotations

from collections.abc import Callable

import numpy as np

SR = 48000          # mix sample rate (Instagram / AAC 48 kHz)
PEAK = 0.95         # final peak level

Sound = Callable[..., np.ndarray]   # keyword options, e.g. pluck(freq=880)


# --- building blocks ---------------------------------------------------------------------

def _t(seconds: float) -> np.ndarray:
    return np.arange(int(seconds * SR)) / SR


def _rng(seed: int) -> np.random.Generator:
    return np.random.default_rng(seed)


def hz(midi: float) -> float:
    """MIDI note number -> frequency (69 = A4 = 440 Hz)."""
    return float(440 * 2 ** ((midi - 69) / 12))


def band(x: np.ndarray, lo: float = 0.0, hi: float | None = None) -> np.ndarray:
    """Keep frequencies between lo and hi Hz (FFT mask, so no scipy is needed)."""
    spec = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    keep = (f >= lo) & (f <= (hi if hi is not None else SR / 2))
    return np.asarray(np.fft.irfft(spec * keep, len(x)))


def decay(n: int, rate: float, attack: float = 0.002) -> np.ndarray:
    """Envelope: linear attack over `attack` seconds, then exp(-rate * t)."""
    t = np.arange(n) / SR
    return np.asarray(np.minimum(1, t / attack) * np.exp(-rate * t))


def _norm(x: np.ndarray) -> np.ndarray:
    peak = float(np.abs(x).max()) if len(x) else 0.0
    return x / peak if peak > 0 else x


def kick() -> np.ndarray:
    t = _t(0.3)
    return _norm(np.sin(2 * np.pi * (48 * t + 9 * (1 - np.exp(-t * 28)))) * np.exp(-t * 13))


def hat() -> np.ndarray:
    n = int(0.06 * SR)
    return _norm(band(_rng(1).standard_normal(n), 7000) * decay(n, 75, 0.0005))


def clap() -> np.ndarray:
    n = int(0.18 * SR)
    return _norm(band(_rng(2).standard_normal(n), 900, 4500) * decay(n, 24, 0.001))


def pluck(freq: float = 440.0, seconds: float = 0.5) -> np.ndarray:
    t = _t(seconds)
    return _norm(sum(np.sin(2 * np.pi * freq * k * t) / k ** 1.6 for k in (1, 2, 3)) * decay(len(t), 8, 0.003))


def chime(freq: float = 988.0) -> np.ndarray:
    t = _t(1.0)
    partials = sum(a * np.sin(2 * np.pi * freq * k * t) for k, a in ((1, 1), (2.01, 0.4), (3.02, 0.2)))
    return _norm(partials * decay(len(t), 5, 0.002))


def ding() -> np.ndarray:
    t = _t(1.6)
    s = sum(a * np.sin(2 * np.pi * f * t) * np.exp(-t / d)
            for f, a, d in ((1046.5, 1, 0.9), (1568, 0.6, 0.6), (2093, 0.45, 0.45), (3136, 0.2, 0.25)))
    return _norm(s * np.minimum(1, t / 0.003))


def pop(freq: float = 520.0) -> np.ndarray:
    t = _t(0.13)
    return _norm(np.sin(2 * np.pi * (freq * t + freq * 4.8 * t * t)) * np.exp(-t * 30))


def tick(high: bool = True) -> np.ndarray:
    t = _t(0.06)
    f = 2600 if high else 1900
    return _norm((np.sin(2 * np.pi * f * t) + 0.4 * np.sin(2 * np.pi * 5200 * t)) * decay(len(t), 80, 0.0005))


def whoosh(seconds: float = 0.5) -> np.ndarray:
    n = int(seconds * SR)
    shape = np.sin(np.pi * np.arange(n) / max(n - 1, 1)) ** 2.5
    return _norm(band(_rng(3).standard_normal(n), 500, 5000) * shape)


def riser(seconds: float = 1.8) -> np.ndarray:
    t = _t(seconds)
    f = 200 + 1400 * (t / seconds) ** 2
    tone = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.6
    air = band(_rng(4).standard_normal(len(t)), 2000) * 0.4
    return _norm((tone + air) * (t / seconds) ** 2)


def boom() -> np.ndarray:
    t = _t(1.1)
    body = np.sin(2 * np.pi * (40 * t + 7 * (1 - np.exp(-t * 14)))) * np.exp(-t * 4)
    rumble = 0.25 * band(_rng(5).standard_normal(len(t)), 0, 900) * np.exp(-t * 7)
    return _norm(body + rumble)


def splat() -> np.ndarray:
    t = _t(0.2)
    noise = band(_rng(6).standard_normal(len(t)), 250, 1800) * np.exp(-t * 24)
    return _norm(noise + 0.5 * np.sin(2 * np.pi * (320 * t - 600 * t * t)) * np.exp(-t * 25))


def gavel() -> np.ndarray:
    t = _t(0.45)
    s = (np.sin(2 * np.pi * 95 * t) * np.exp(-t * 14) + 0.7 * np.sin(2 * np.pi * 230 * t) * np.exp(-t * 22)
         + 0.45 * np.sin(2 * np.pi * 610 * t) * np.exp(-t * 40) + 0.25 * np.sin(2 * np.pi * 1450 * t) * np.exp(-t * 70))
    s += _rng(7).standard_normal(len(t)) * np.exp(-t * 160) * 0.6
    return _norm(s)


def heartbeat() -> np.ndarray:
    beat = np.sin(2 * np.pi * 62 * _t(0.18)) * decay(int(0.18 * SR), 20, 0.006)
    out = np.zeros(int(0.5 * SR))
    out[:len(beat)] += beat
    out[int(0.2 * SR):int(0.2 * SR) + len(beat)] += 0.65 * beat
    return _norm(out)


SOUNDS: dict[str, Sound] = {
    "kick": kick, "hat": hat, "clap": clap, "pluck": pluck, "chime": chime, "ding": ding,
    "pop": pop, "tick": tick, "whoosh": whoosh, "riser": riser, "boom": boom, "splat": splat,
    "gavel": gavel, "heartbeat": heartbeat,
}
