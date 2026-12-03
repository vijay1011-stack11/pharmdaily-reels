"""Guess the Drug: three clues, a 3-2-1 countdown, then the reveal -> reel.mp4

Captions are word by word: the whole sentence is shown and each word lights
up as it is spoken, so timing is per word (core.captions with snap=0, plus
snapping at punctuation where Kokoro leaves a pause).

    python -m formats.gtd.build formats/gtd/episodes/atropine
    python -m formats.gtd.build formats/gtd/episodes/atropine --stills 2,6,23,26

script.py:
    SEGMENTS = [(id, [sentence, ...], pause_after), ...]
    A sentence is "text" or ("spoken", "shown") with the same number of words.
    The countdown segment must have id "cd": its 2nd-4th sentences are "Three.",
    "Two.", "One." and their start times drive the on-screen 3-2-1.

cfg.json layout (window.CFG in the scene):
    T      total length
    segs   [{id, s, e, text}, ...]
    words  [[start, end, word, segment, sentence], ...]
    cd     [start of "Three", "Two", "One"]
"""
from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path

from core.captions import time_chunks
from core.render import render
from core.voice import Voice

START = 0.15          # silence before the first word
SENT_GAP = 0.22       # pause between sentences in a segment
COUNTDOWN_GAP = 0.45  # slower pace for "Three. Two. One."
SEG_LEAD = 0.10       # a segment starts this long before its first word


def load_script(folder: Path):
    spec = importlib.util.spec_from_file_location("script", folder / "script.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def build_voice(script, folder: Path) -> dict:
    voice = Voice(script.VOICE, speed=script.SPEED, overrides=getattr(script, "PH", {}))
    placed, words, segs, cd = [], [], [], []
    t = START
    for seg_id, sentences, pause_after in script.SEGMENTS:
        seg_start = max(0.0, t - SEG_LEAD)
        shown_text = []
        for si, sent in enumerate(sentences):
            spoken, shown = (sent, sent) if isinstance(sent, str) else sent
            sw, dw = spoken.split(), shown.split()
            if len(sw) != len(dw):
                raise ValueError(f"spoken and shown need the same word count: {spoken!r} / {shown!r}")
            clip = voice.say(spoken)
            placed.append((t, clip))
            if seg_id == "cd" and si > 0:
                cd.append(round(t, 3))
            edges = time_chunks(clip, list(zip(sw, dw)), voice,
                                snap=0, snap_punct=0.5, min_gap=0.08, pause_bonus=3)
            for j, w in enumerate(dw):
                words.append([round(t + edges[j], 3), round(t + edges[j + 1], 3), w, len(segs), si])
            shown_text.append(shown)
            last = si == len(sentences) - 1
            t += clip.duration + (0 if last else COUNTDOWN_GAP if seg_id == "cd" else SENT_GAP)
        t += pause_after
        segs.append({"id": seg_id, "s": round(seg_start, 3), "text": " ".join(shown_text)})
    for i, s in enumerate(segs):
        s["e"] = segs[i + 1]["s"] if i + 1 < len(segs) else round(t, 3)

    cfg = {"T": round(t, 3), "segs": segs, "words": words, "cd": cd}
    Voice.write(str(folder / "vo.wav"), placed, t)
    (folder / "cfg.json").write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")
    print(f"voice: {t:.1f}s, {len(segs)} segments, {len(words)} words, countdown at {cd}")
    return cfg


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description="Build a Guess the Drug reel.")
    ap.add_argument("episode", help="episode folder containing script.py and scene.html")
    ap.add_argument("-o", "--out", help="output mp4 (default: <episode>/<name>.mp4)")
    ap.add_argument("--voice-only", action="store_true")
    ap.add_argument("--stills", help="comma-separated times; save PNGs instead of a video")
    a = ap.parse_args(argv)

    folder = Path(a.episode).resolve()
    build_voice(load_script(folder), folder)
    if a.voice_only:
        return
    render(folder / "scene.html", a.out or folder / f"{folder.name}.mp4",
           stills=[float(x) for x in a.stills.split(",")] if a.stills else None)


if __name__ == "__main__":
    main()
