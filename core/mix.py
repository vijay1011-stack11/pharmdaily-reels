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

import re
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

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


# --- music bed, ducking, mixdown ---------------------------------------------------------

def place(buf: np.ndarray, at: float, sound: np.ndarray, gain: float = 1.0) -> None:
    """Add `sound` into `buf` starting at `at` seconds; whatever falls outside is cut."""
    i = int(round(at * SR))
    if i < 0:
        sound, i = sound[-i:], 0
    n = min(len(sound), len(buf) - i)
    if n > 0:
        buf[i:i + n] += sound[:n] * gain


def bed(total: float, bpm: float, chords: Sequence[Sequence[float]], *,
        start: float = 0.0, end: float | None = None, drums: bool = True) -> np.ndarray:
    """A looping music bed: kick and clap on the beat, hats on the off-beats, a plucked
    arpeggio and a soft pad over `chords` (MIDI notes, one chord per bar). Silent outside
    start..end. Level is about 1 at the peaks; the mix scales it."""
    out = np.zeros(int(total * SR))
    if not chords:
        return out
    end = total if end is None else min(end, total)
    half = 60 / bpm / 2
    i = 0
    while start + i * half < end:
        at = start + i * half
        chord = chords[(i // 8) % len(chords)]
        if drums:
            if i % 2 == 0:
                place(out, at, kick(), 0.55)
            if i % 4 == 2:
                place(out, at, clap(), 0.22)
            place(out, at, hat(), 0.16 if i % 2 else 0.08)
        place(out, at, pluck(hz(chord[[0, 2, 1, 2][i % 4] % len(chord)] + 12)), 0.13)
        if i % 8 == 0:                                   # pad + bass, one bar long
            bar = min(half * 8, end - at)
            t = _t(bar)
            if len(t):
                swell = np.minimum(1, t * 3) * np.minimum(1, (bar - t) * 4)
                pad = sum(np.sin(2 * np.pi * hz(n) * t + 0.3 * np.sin(2 * np.pi * 5 * t)) for n in chord)
                place(out, at, pad * swell, 0.06)
                place(out, at, np.sin(2 * np.pi * hz(chord[0] - 24) * t) * swell, 0.16)
        i += 1
    return out


def envelope(x: np.ndarray, seconds: float = 0.12) -> np.ndarray:
    """Moving average of |x| over `seconds` (centred)."""
    w = max(1, int(seconds * SR))
    c = np.concatenate([[0.0], np.cumsum(np.abs(x))])
    lo = np.clip(np.arange(len(x)) - w // 2, 0, len(x))
    hi = np.clip(np.arange(len(x)) + (w - w // 2), 0, len(x))
    return np.asarray((c[hi] - c[lo]) / w)


def duck(voice: np.ndarray, depth: float = 0.45, ref: float = 0.05) -> np.ndarray:
    """Gain curve for the music: 1 in silence, down to 1 - depth while the voice speaks."""
    return np.asarray(1 - depth * np.clip(envelope(voice) / ref, 0, 1))


def resample(x: np.ndarray, sr: int) -> np.ndarray:
    """Linear resampling to the mix rate (speech at 24 kHz -> 48 kHz)."""
    if sr == SR or not len(x):
        return np.asarray(x, dtype=float)
    n = int(round(len(x) * SR / sr))
    return np.asarray(np.interp(np.arange(n) * sr / SR, np.arange(len(x)), x))


def mixdown(voice: np.ndarray, music: np.ndarray | None = None, fx: np.ndarray | None = None, *,
            music_gain: float = 0.3, fx_gain: float = 0.42, duck_depth: float = 0.45,
            fade: float = 1.1) -> np.ndarray:
    """Voice at full level, music ducked under it, effects on top, a fade-out over the last
    `fade` seconds for music and effects, peak-normalised. All inputs at SR, same length."""
    n = len(voice)
    bg = np.zeros(n)
    if music is not None:
        bg += music[:n] * music_gain * duck(voice, duck_depth)
    if fx is not None:
        bg += fx[:n] * fx_gain
    if fade > 0:
        bg *= np.minimum(1, (n - np.arange(n)) / (fade * SR))
    vpeak = float(np.abs(voice).max()) if n else 0.0
    out = (voice / vpeak * 0.85 if vpeak > 0 else voice) + bg
    peak = float(np.abs(out).max()) if n else 0.0
    return np.asarray(out / peak * PEAK if peak > 0 else out)


def write(path: str | Path, mono: np.ndarray) -> Path:
    """Write a 48 kHz stereo wav (both channels the same)."""
    import soundfile as sf

    path = Path(path)
    sf.write(str(path), np.stack([mono, mono], axis=1).astype(np.float32), SR)
    return path


# --- script.yaml `mix:` block -------------------------------------------------------------

_AT = re.compile(r"^\s*([A-Za-z_]\w*(?:\.\w+)*)\s*(?:([+-])\s*(\d+(?:\.\d*)?|\.\d+))?\s*$")
CUE_KEYS = {"sound", "at", "gain", "args", "each", "repeat", "step"}
MUSIC_KEYS = {"bpm", "chords", "from", "to", "drums", "gain"}
MIX_KEYS = {"music", "cues", "fx_gain", "duck", "fade"}


def _lookup(root: Any, path: str) -> Any:
    cur = root
    for part in path.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        elif isinstance(cur, list) and part.isdigit() and int(part) < len(cur):
            cur = cur[int(part)]
        else:
            raise KeyError(part)
    return cur


def resolve(at: Any, cfg: dict[str, Any], item: Any = None) -> float:
    """A cue time: seconds, or 'path[+/-offset]' read from `item` (with `each`) or cfg.json.
    'SC.2.0-0.12' -> cfg['SC'][2][0] - 0.12."""
    if isinstance(at, bool):
        raise ValueError(f"bad cue time {at!r}: use seconds or a cfg.json path like SC.2.0+0.1")
    if isinstance(at, int | float):
        return float(at)
    m = _AT.match(str(at))
    if not m:
        raise ValueError(f"bad cue time {at!r}: use seconds or a cfg.json path like SC.2.0+0.1")
    path, sign, off = m[1], m[2], m[3]
    for root in ([item] if item is not None else []) + [cfg]:
        try:
            value = _lookup(root, path)
        except KeyError:
            continue
        if isinstance(value, int | float) and not isinstance(value, bool):
            return float(value) + (float(off) if sign == "+" else -float(off) if sign else 0.0)
        raise ValueError(f"cue time {at!r}: {path} is not a number in cfg.json")
    raise ValueError(f"cue time {at!r}: {path} is not in cfg.json")


def cue_times(cue: dict[str, Any], cfg: dict[str, Any]) -> list[float]:
    """Every start time of one cue (several with `each` and/or `repeat`)."""
    items = _lookup(cfg, cue["each"]) if "each" in cue else [None]
    if not isinstance(items, list):
        raise ValueError(f"each: {cue['each']} is not a list in cfg.json")
    repeat, step = int(cue.get("repeat", 1)), float(cue.get("step", 0))
    return [resolve(cue["at"], cfg, item) + k * step for item in items for k in range(repeat)]


def problems(spec: Any) -> list[str]:
    """What is wrong with a `mix:` block without building it (unknown sounds or keys, bad
    times). Paths into cfg.json are only checked for syntax: cfg.json may not exist yet."""
    if not isinstance(spec, dict):
        return ["mix: must be a mapping"]
    out = [f"mix: unknown key {k!r}" for k in spec if k not in MIX_KEYS]
    music = spec.get("music")
    if music is not None:
        if not isinstance(music, dict):
            out.append("mix.music must be a mapping")
        else:
            out += [f"mix.music: unknown key {k!r}" for k in music if k not in MUSIC_KEYS]
            if not isinstance(music.get("bpm"), int | float) or music["bpm"] <= 0:
                out.append("mix.music.bpm must be a positive number")
            chords = music.get("chords")
            if not (isinstance(chords, list) and chords and all(isinstance(c, list) and c for c in chords)):
                out.append("mix.music.chords must be a list of MIDI-note lists")
    cues = spec.get("cues", [])
    if not isinstance(cues, list):
        return [*out, "mix.cues must be a list"]
    for i, cue in enumerate(cues):
        where = f"mix.cues[{i}]"
        if not isinstance(cue, dict):
            out.append(f"{where} must be a mapping")
            continue
        out += [f"{where}: unknown key {k!r}" for k in cue if k not in CUE_KEYS]
        if cue.get("sound") not in SOUNDS:
            out.append(f"{where}: unknown sound {cue.get('sound')!r} (choose from {', '.join(SOUNDS)})")
        if "at" not in cue:
            out.append(f"{where}: missing at")
        elif isinstance(cue["at"], bool) or not (isinstance(cue["at"], int | float) or _AT.match(str(cue["at"]))):
            out.append(f"{where}: bad time {cue['at']!r}")
    return out


def build(folder: str | Path, spec: dict[str, Any]) -> Path:
    """Write <folder>/mix.wav from vo.wav, cfg.json and a `mix:` block."""
    import json

    import soundfile as sf

    folder = Path(folder)
    bad = problems(spec)
    if bad:
        raise ValueError("; ".join(bad))
    cfg = json.loads((folder / "cfg.json").read_text(encoding="utf-8"))
    audio, sr = sf.read(str(folder / "vo.wav"), dtype="float32")
    audio = np.asarray(audio)
    voice = resample(audio.mean(axis=1) if audio.ndim == 2 else audio, int(sr))
    n = max(len(voice), int(float(cfg.get("T", 0)) * SR))
    voice = np.pad(voice, (0, n - len(voice)))

    music = None
    m = spec.get("music")
    if m:
        start = resolve(m.get("from", 0), cfg)
        end = resolve(m["to"], cfg) if "to" in m else None
        music = bed(n / SR, m["bpm"], m["chords"], start=start, end=end, drums=m.get("drums", True))
    fx = np.zeros(n)
    count = 0
    for cue in spec.get("cues", []):
        sound = SOUNDS[cue["sound"]](**cue.get("args", {}))
        for at in cue_times(cue, cfg):
            place(fx, at, sound, float(cue.get("gain", 1.0)))
            count += 1
    out = mixdown(voice, music, fx, music_gain=float(m.get("gain", 0.3)) if m else 0.0,
                  fx_gain=float(spec.get("fx_gain", 0.42)), duck_depth=float(spec.get("duck", 0.45)),
                  fade=float(spec.get("fade", 1.1)))
    path = write(folder / "mix.wav", out)
    print(f"mix: {'music + ' if music is not None else ''}{count} sound cues -> {path}")
    return path


def apply(folder: str | Path, script: Any) -> Path | None:
    """For builders: write mix.wav if the episode's script has a `mix:` block."""
    spec = getattr(script, "MIX", None)
    return build(folder, spec) if spec else None
