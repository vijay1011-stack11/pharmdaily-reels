"""Shared test helpers. The core tests run without Kokoro or a browser, so they are fast
and work in CI: speech is replaced by synthetic audio and a fake voice."""
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.voice import SR, Clip  # noqa: E402


def tone(seconds: float, amp: float = 0.5) -> np.ndarray:
    t = np.arange(int(seconds * SR)) / SR
    return (amp * np.sin(2 * np.pi * 220 * t)).astype(np.float32)


def hush(seconds: float) -> np.ndarray:
    return np.zeros(int(seconds * SR), dtype=np.float32)


class FakeVoice:
    """Weight = letters in the chunk, like the real phoneme count but without Kokoro."""
    def weight(self, chunk: str, pause_bonus: int = 0) -> int:
        n = max(sum(c.isalpha() for c in chunk), 1)
        if pause_bonus and chunk.rstrip()[-1:] in ",.:?!":
            n += pause_bonus
        return n


@pytest.fixture
def voice():
    return FakeVoice()


@pytest.fixture
def clip_with_gaps():
    """1.0 s sound, 0.3 s gap, 1.0 s sound, 0.3 s gap, 1.0 s sound -> gaps centred at 1.15 and 2.45."""
    audio = np.concatenate([tone(1.0), hush(0.3), tone(1.0), hush(0.3), tone(1.0)])
    return Clip("a, b, c.", audio)


class FakeKokoro:
    """Stands in for the Kokoro engine (core.voice._engine): phonemes are the lower-cased
    text, speech is 0.01 s of tone per phoneme character between short silences."""
    def __init__(self):
        self.tokenizer = self

    def phonemize(self, text, lang):
        return text.lower()

    def create(self, phonemes, voice, speed, lang, is_phonemes):
        from core.voice import SR as _SR
        return np.concatenate([hush(0.05), tone(0.01 * len(phonemes)), hush(0.05)]), _SR


@pytest.fixture
def fake_kokoro(monkeypatch):
    """Build real episodes without the voice model (and without touching the voice cache)."""
    from core import voice as voice_mod
    monkeypatch.setattr(voice_mod, "_engine", FakeKokoro())
    monkeypatch.setenv("REELS_VOICE_CACHE", "off")
