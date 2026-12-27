"""Debug plot of an episode's caption timing: `python -m reels timing <format> <episode>`.

Captions are timed without a forced aligner (see core/captions.py): boundaries are estimated
from phoneme counts and snapped to silences in the audio. When a caption looks early or late
in the reel, this picture shows why: the voice track's waveform, the silences that were
detected in it, and where every caption starts and ends.

    timing.png
    ┌──────────────────────────────────────────────────┐
    │ 0s    1s    2s    3s ...            (10 s a row)  │
    │ ▁▃█▇▃▁   ░░░   ▂▆█▅▂   ░░  ▃▇█▆▂    waveform,     │
    │ |          |              |          ░ silence,   │
    │ ━━━━━━━━━━ ━━━━━━━━━━━━━━ ━━━━━━━   | caption    │
    │ Which drug  causes this?   ...          start     │
    └──────────────────────────────────────────────────┘

Captions come from cfg.json in any of its layouts (CAP phrases or words, gtd `words`),
silences from the same detector the caption timing uses, run on the whole vo.wav.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from core.captions import silence_spans
from core.srt import clean

Span = tuple[float, float]
Caption = tuple[float, float, str]

ROW_SECONDS = 10      # seconds of audio per row of the picture
PX_PER_SECOND = 160

# colours (RGB)
BG = (255, 255, 255)
GRID = (225, 225, 225)
AXIS_TEXT = (110, 110, 110)
WAVE = (70, 90, 120)
SILENCE = (255, 222, 173)
CAPTION = (0, 150, 136)
CAPTION_ALT = (233, 30, 99)   # every other caption, so neighbours can be told apart

MARGIN = 16
HEADER = 34
TICKS = 18      # second labels above each row
WAVE_H = 110
BAR_H = 6
LABEL_H = 40    # two lanes of caption text
ROW_GAP = 18
ROW_H = TICKS + WAVE_H + BAR_H + LABEL_H + ROW_GAP


def caption_spans(cfg: dict[str, Any]) -> list[Caption]:
    """(start, end, text) of every caption as the scene shows it, sorted by start.
    Unlike core.srt.cues, word captions are kept one per word and overlaps are not trimmed."""
    if "words" in cfg:                       # gtd: [start, end, word, segment, sentence]
        rows = [(s, e, w) for s, e, w, *_ in cfg["words"]]
    elif "CAP" in cfg:                       # phrases or words: [start, end, text, scene]
        rows = [(s, e, text) for s, e, text, *_ in cfg["CAP"]]
    else:
        raise ValueError("cfg.json has no captions (expected CAP or words)")
    out = [(float(s), float(e), clean(str(t))) for s, e, t in rows]
    return sorted((c for c in out if c[2]), key=lambda c: c[0])


def mono(audio: np.ndarray) -> np.ndarray:
    return audio.mean(axis=1) if audio.ndim == 2 else audio


def envelope(audio: np.ndarray, sr: int, px_per_second: int = PX_PER_SECOND) -> np.ndarray:
    """Peak absolute amplitude per pixel column (one column = sr / px_per_second samples)."""
    per = max(1, round(sr / px_per_second))
    cols = -(-len(audio) // per)
    padded = np.zeros(cols * per, dtype=np.float32)
    padded[:len(audio)] = np.abs(audio)
    return padded.reshape(cols, per).max(axis=1) if cols else padded


def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    try:
        return ImageFont.load_default(size=size)
    except (TypeError, OSError):   # Pillow without FreeType: fixed-size bitmap font
        return ImageFont.load_default()


def _fit(draw: ImageDraw.ImageDraw, text: str, width: float, font: Any) -> str:
    """`text`, shortened with '…' to fit in `width` pixels ('' if not even that fits)."""
    if draw.textlength(text, font=font) <= width:
        return text
    while text and draw.textlength(text + "…", font=font) > width:
        text = text[:-1]
    return text + "…" if text else ""


def plot(audio: np.ndarray, sr: int, captions: list[Caption], gaps: list[Span], out: str | Path, *,
         title: str = "", row_seconds: int = ROW_SECONDS, px_per_second: int = PX_PER_SECOND) -> Path:
    """Draw the waveform with silences shaded and caption spans marked, `row_seconds` per row."""
    audio = mono(audio)
    duration = max(len(audio) / sr, max((c[1] for c in captions), default=0.0))
    rows = max(1, int(np.ceil(duration / row_seconds - 1e-9)))
    row_w = row_seconds * px_per_second
    img = Image.new("RGB", (2 * MARGIN + row_w, HEADER + rows * ROW_H), BG)
    d = ImageDraw.Draw(img)
    small, label = _font(12), _font(14)
    d.text((MARGIN, 8), title or "timing", fill=(0, 0, 0), font=_font(16))

    def x(t: float, row: int) -> float:
        return MARGIN + (t - row * row_seconds) * px_per_second

    def top(row: int) -> int:
        return HEADER + row * ROW_H

    env = envelope(audio, sr, px_per_second)
    peak = float(env.max()) if len(env) and env.max() > 0 else 1.0
    for row in range(rows):
        y0 = top(row) + TICKS
        mid = y0 + WAVE_H / 2
        t0, t1 = row * row_seconds, (row + 1) * row_seconds
        for s, e in gaps:                                   # silences, behind everything
            if e > t0 and s < t1:
                d.rectangle([x(max(s, t0), row), y0, x(min(e, t1), row), y0 + WAVE_H], fill=SILENCE)
        for sec in range(t0, t1 + 1):                       # one grid line per second
            gx = x(sec, row)
            d.line([gx, y0, gx, y0 + WAVE_H], fill=GRID)
            if sec < t1 and sec <= duration:                # t1 is labelled on the next row
                d.text((gx + 2, top(row) + 2), f"{sec}s", fill=AXIS_TEXT, font=small)
        first = row * row_w
        for i, v in enumerate(env[first:first + row_w]):    # waveform
            h = max(0.5, float(v) / peak * (WAVE_H / 2 - 4))
            d.line([MARGIN + i, mid - h, MARGIN + i, mid + h], fill=WAVE)

    for i, (s, e, text) in enumerate(captions):
        colour = CAPTION_ALT if i % 2 else CAPTION
        lane = i % 2
        nxt = captions[i + 2][0] if i + 2 < len(captions) else None   # next caption in the same lane
        full = False
        for row in range(int(s // row_seconds), min(rows, int(e // row_seconds) + 1)):
            t0, t1 = row * row_seconds, (row + 1) * row_seconds
            if e < t0 or s >= t1:
                continue
            y0 = top(row) + TICKS
            if s >= t0:                                     # start line through the waveform
                d.line([x(s, row), y0, x(s, row), y0 + WAVE_H + BAR_H], fill=colour, width=2)
            bar_y = y0 + WAVE_H + 1
            d.rectangle([x(max(s, t0), row), bar_y, x(min(e, t1), row), bar_y + BAR_H - 2], fill=colour)
            shown = text if s >= t0 else ("" if full else text)   # carry a cut-off label to the next row
            if shown:
                end_x = x(min(nxt, t1), row) if nxt is not None else MARGIN + row_w
                fitted = _fit(d, shown, end_x - x(max(s, t0), row) - 4, label)
                full = fitted == shown
                if fitted:
                    ly = y0 + WAVE_H + BAR_H + 2 + lane * (LABEL_H // 2)
                    d.text((x(max(s, t0), row) + 2, ly), fitted, fill=colour, font=label)

    out = Path(out)
    img.save(out)
    return out


def export(folder: str | Path, out: str | Path | None = None) -> Path:
    """Write <folder>/timing.png (or `out`) from <folder>/vo.wav and <folder>/cfg.json."""
    import soundfile as sf

    folder = Path(folder)
    for name in ("vo.wav", "cfg.json"):
        if not (folder / name).exists():
            raise FileNotFoundError(f"{folder / name} missing: build the voice first (--voice-only)")
    cfg = json.loads((folder / "cfg.json").read_text(encoding="utf-8"))
    audio, sr = sf.read(str(folder / "vo.wav"), dtype="float32")
    audio = mono(np.asarray(audio))
    captions = caption_spans(cfg)
    gaps = silence_spans(audio, sr=int(sr))
    out = Path(out) if out else folder / "timing.png"
    title = f"{folder.name}  ·  {len(audio) / sr:.1f} s  ·  {len(captions)} captions  ·  {len(gaps)} silences"
    plot(audio, int(sr), captions, gaps, out, title=title)
    print(f"timing: {len(captions)} captions, {len(gaps)} silences -> {out}")
    return out
