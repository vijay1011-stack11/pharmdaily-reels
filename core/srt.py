"""Export an episode's captions (cfg.json) as an .srt subtitle file.

Instagram accepts an .srt upload for a reel's captions, and it is what screen readers
and the auto-translate feature use. The timings are the ones the scene already shows,
so the subtitles match the burned-in captions.

cfg.json comes in three layouts (see each format's build.py):
- phrases:  CAP [[start, end, "text *teal*", scene], ...]          dotd / qa / split
- words:    CAP [[start, end, word, scene], ...] + CUTS            wiring / blocky
- gtd:      words [[start, end, word, segment, sentence], ...]

Phrase captions become one cue each. Word captions are grouped back into short lines:
a cue ends at a scene (or gtd sentence) change, at a pause, or when it gets too long.
`*teal*` markup and HTML tags are removed.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

MAX_CHARS = 32     # one subtitle line; Instagram and most guidelines use 32-42
MAX_PAUSE = 0.35   # a silence longer than this between words starts a new cue

Cue = tuple[float, float, str]


def clean(text: str) -> str:
    """'*unsafe* in<br>pregnancy?' -> 'unsafe in pregnancy?'"""
    text = re.sub(r"<[^>]+>", " ", text).replace("*", "")
    return " ".join(text.split())


def _group(words: list[tuple[float, float, str, object]], max_chars: int, max_pause: float) -> list[Cue]:
    """Join consecutive words that share a group key into cues."""
    cues: list[Cue] = []
    cur: list[str] = []
    start = end = 0.0
    key = None
    for s, e, w, k in words:
        w = clean(w)
        if not w:
            continue
        if cur and (k != key or s - end > max_pause or len(" ".join(cur)) + 1 + len(w) > max_chars):
            cues.append((start, end, " ".join(cur)))
            cur = []
        if not cur:
            start, key = s, k
        cur.append(w)
        end = e
    if cur:
        cues.append((start, end, " ".join(cur)))
    return cues


def cues(cfg: dict[str, Any], *, max_chars: int = MAX_CHARS, max_pause: float = MAX_PAUSE) -> list[Cue]:
    """Subtitle cues (start, end, text) from a cfg.json dict of any format."""
    if "words" in cfg:                                   # gtd
        out = _group([(s, e, w, (seg, sent)) for s, e, w, seg, sent in cfg["words"]], max_chars, max_pause)
    elif "CUTS" in cfg:                                  # word captions
        out = _group([(s, e, w, scene) for s, e, w, scene in cfg["CAP"]], max_chars, max_pause)
    elif "CAP" in cfg:                                   # phrase captions
        out = [(s, e, clean(text)) for s, e, text, *_ in cfg["CAP"]]
        out = [c for c in out if c[2]]
    else:
        raise ValueError("cfg.json has no captions (expected CAP or words)")
    out.sort(key=lambda c: c[0])
    # players show overlapping cues together; trim each cue to end where the next starts
    fixed = []
    for i, (s, e, text) in enumerate(out):
        if i + 1 < len(out):
            e = min(e, out[i + 1][0])
        if e > s:
            fixed.append((s, e, text))
    return fixed


def stamp(t: float) -> str:
    """Seconds -> SRT timestamp: 75.5 -> '00:01:15,500'."""
    ms = max(0, round(t * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def to_srt(cue_list: list[Cue]) -> str:
    blocks = [f"{i}\n{stamp(s)} --> {stamp(e)}\n{text}\n" for i, (s, e, text) in enumerate(cue_list, 1)]
    return "\n".join(blocks)


def export(folder: str | Path, out: str | Path | None = None) -> Path:
    """Write <folder>/<folder name>.srt (or `out`) from <folder>/cfg.json."""
    folder = Path(folder)
    cfg_path = folder / "cfg.json"
    if not cfg_path.exists():
        raise FileNotFoundError(f"{cfg_path} missing: build the voice first (--voice-only)")
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    out = Path(out) if out else folder / f"{folder.name}.srt"
    cue_list = cues(cfg)
    out.write_text(to_srt(cue_list), encoding="utf-8")
    print(f"srt: {len(cue_list)} captions -> {out}")
    return out
