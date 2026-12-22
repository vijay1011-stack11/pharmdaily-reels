"""Disk cache for generated speech, one file per sentence.

Kokoro is the slow part of a rebuild, and most script edits touch one or two lines.
`Voice.say` looks here first, so only sentences that changed are synthesised again.

The key is everything that decides how a sentence sounds: its phonemes (the text after
pronunciation overrides are applied), voice, speed, language and the engine + model files.
Using the phonemes rather than the raw `ph:` table means that changing one override only
affects the sentences that contain the word.

Files live in .cache/voice/ in the repo; deleting the folder is always safe.
REELS_VOICE_CACHE=<folder> moves it and REELS_VOICE_CACHE=off disables it.
"""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path
from typing import Any

import numpy as np

DEFAULT_DIR = Path(__file__).resolve().parent.parent / ".cache" / "voice"
OFF = {"off", "0", "no", "false"}


def folder() -> Path | None:
    """Cache folder, or None when caching is switched off."""
    value = os.environ.get("REELS_VOICE_CACHE", "").strip()
    if value.lower() in OFF:
        return None
    return Path(value).expanduser() if value else DEFAULT_DIR


def key(phonemes: str, voice: str, speed: float, lang: str, engine_id: list[Any]) -> str:
    parts = [phonemes, voice, float(speed), lang, engine_id]
    return hashlib.sha256(json.dumps(parts, ensure_ascii=False).encode("utf-8")).hexdigest()


def load(k: str) -> np.ndarray | None:
    """Cached audio, or None if it is missing or unreadable (it is then generated again)."""
    d = folder()
    if d is None:
        return None
    try:
        audio: np.ndarray = np.load(d / f"{k}.npy", allow_pickle=False)
        return audio
    except (OSError, ValueError, EOFError):
        return None


def save(k: str, audio: np.ndarray) -> None:
    """Write through a temp file, so an interrupted build never leaves half a clip behind.
    A cache that can't be written (full or read-only disk) must not fail the build."""
    d = folder()
    if d is None:
        return
    tmp = None
    try:
        d.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=d, suffix=".tmp", delete=False) as f:
            tmp = f.name
            np.save(f, audio, allow_pickle=False)
        os.replace(tmp, d / f"{k}.npy")
    except OSError as e:
        print(f"voice cache: not saved ({e})")
        if tmp:
            Path(tmp).unlink(missing_ok=True)
