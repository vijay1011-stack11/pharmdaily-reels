"""Shared text-to-speech layer for every reel format.

Wraps Kokoro (offline ONNX TTS) with the pieces each pipeline used to copy:
- IPA pronunciations for drug names Kokoro gets wrong: shared ones from core/pronunciations.yaml,
  plus per-episode overrides
- silence trimming of each generated clip
- a per-sentence disk cache, so a rebuild only synthesises changed lines (core/voice_cache.py)
- phoneme-length weights, used later to time captions
- mixing timed clips into one voice track

Usage:
    from core.voice import Voice
    v = Voice("af_heart", speed=1.1, overrides={"Amlodipine": "æmlˈoʊdɪpiːn"})
    clip = v.say("Amlodipine, a calcium channel blocker.")
    v.write("vo.wav", [(0.14, clip)], total=clip.duration + 0.5)
"""
from __future__ import annotations

import os
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from importlib import metadata
from pathlib import Path
from typing import Any

import numpy as np

from core import pronunciations, voice_cache

SR = 24000          # Kokoro output sample rate
LANG = "en-us"

MODEL = os.environ.get("KOKORO_MODEL", "kokoro-v1.0.onnx")
VOICES = os.environ.get("KOKORO_VOICES", "voices-v1.0.bin")

_engine: Any = None   # kokoro_onnx.Kokoro, loaded on first use


def engine() -> Any:
    """Load Kokoro once and reuse it (loading takes a few seconds)."""
    global _engine
    if _engine is None:
        from kokoro_onnx import Kokoro
        for f in (MODEL, VOICES):
            if not Path(f).exists():
                raise FileNotFoundError(
                    f"{f} not found. Download it from github.com/thewh1teagle/kokoro-onnx "
                    "releases (model-files-v1.0), or set KOKORO_MODEL / KOKORO_VOICES.")
        _engine = Kokoro(MODEL, VOICES)
    return _engine


def engine_id() -> list[Any]:
    """What generated the audio: package version plus name and size of the model files.
    Part of the cache key, so switching model never replays the old one's speech."""
    try:
        version = metadata.version("kokoro-onnx")
    except metadata.PackageNotFoundError:
        version = None
    files = [Path(f) for f in (MODEL, VOICES)]
    return [version, *([f.name, f.stat().st_size if f.exists() else None] for f in files)]


def db(x: float) -> float:
    """dBFS -> linear amplitude."""
    return 10 ** (x / 20)


def trim(audio: np.ndarray, threshold_db: float = -45, preroll: int = 0) -> np.ndarray:
    """Cut leading/trailing silence. `preroll` keeps a few samples before the
    first sound so soft consonants (h, f, s) aren't clipped."""
    loud = np.where(np.abs(audio) > db(threshold_db))[0]
    if len(loud) == 0:
        return audio[:0]
    return audio[max(loud[0] - preroll, 0):loud[-1] + 1]


def _literal(text: str) -> Callable[[re.Match[str]], str]:
    """A re.sub replacement that inserts `text` as it is."""
    return lambda _: text


@dataclass
class Clip:
    """One synthesised sentence."""
    text: str
    audio: np.ndarray

    @property
    def duration(self) -> float:
        return len(self.audio) / SR


class Voice:
    def __init__(self, name: str, speed: float = 1.0,
                 overrides: dict[str, str | None] | None = None, preroll: int = 0):
        """`overrides` (an episode's `ph:`) win over the shared pronunciations; a word set to
        None keeps Kokoro's own."""
        self.name = name
        self.speed = speed
        self.overrides = overrides or {}
        self.preroll = preroll

    def phonemes(self, text: str) -> str:
        """Phonemise text, then swap in the shared and the episode's IPA for listed words."""
        tok = engine().tokenizer
        ph: str = tok.phonemize(text, LANG)
        for word, ipa in pronunciations.applicable(text, pronunciations.shared(), self.overrides).items():
            # whole words only, so "ACE" leaves "face" in the same sentence alone;
            # a function replacement, so backslashes in the IPA are not read as escapes
            ph = re.sub(rf"(?<!\w){re.escape(tok.phonemize(word, LANG))}(?!\w)", _literal(ipa), ph)
        for word, own in self.overrides.items():
            if own is not None:
                ph = ph.replace(tok.phonemize(word, LANG), own)
        return ph

    def weight(self, chunk: str, pause_bonus: int = 0) -> int:
        """Phoneme count of a chunk, a proxy for how long it takes to say.
        `pause_bonus` adds weight when the chunk ends in punctuation."""
        n = max(len(self.phonemes(chunk.strip(".,:?!")).replace(" ", "")), 1)
        if pause_bonus and chunk.rstrip()[-1:] in ",.:?!":
            n += pause_bonus
        return n

    def say(self, text: str) -> Clip:
        """Synthesise one sentence (or reuse it from the cache) and trim its silence."""
        ph = self.phonemes(text)
        key = voice_cache.key(ph, self.name, self.speed, LANG, engine_id())
        audio = voice_cache.load(key)
        if audio is None:
            audio, _ = engine().create(ph, voice=self.name, speed=self.speed, lang=LANG, is_phonemes=True)
            voice_cache.save(key, audio)   # untrimmed, so changing preroll needs no new speech
        return Clip(text, trim(audio, preroll=self.preroll))

    @staticmethod
    def mix(placed: Sequence[tuple[float, Clip | np.ndarray]], total: float) -> np.ndarray:
        """Lay clips onto a silent track at their start times (seconds)."""
        n = int(total * SR)
        buf = np.zeros(n + SR, dtype=np.float32)
        for start, clip in placed:
            a = clip.audio if isinstance(clip, Clip) else clip
            i = int(start * SR)
            buf[i:i + len(a)] += a
        return buf[:n]

    @classmethod
    def write(cls, path: str | Path, placed: Sequence[tuple[float, Clip | np.ndarray]], total: float) -> None:
        import soundfile as sf
        sf.write(path, cls.mix(placed, total), SR)
