"""Wiring: an analogy explainer drawn as an animated blueprint -> reel.mp4

One big word on screen at a time (word-level captions). The scene keys its
animations to spoken words, e.g. WT('flips', 2) = when "flips" is said in
scene 2, so editing the script retimes the drawing.

    python -m formats.wiring.build formats/wiring/episodes/general-vs-local
    python -m formats.wiring.build formats/wiring/episodes/general-vs-local --stills 1.5,8,14,24

script.py:
    LINES = [(scene, "sentence"), ...]   use [spoken|shown] for a custom caption,
                                          e.g. "amides have [two eyes,|two i's]"

cfg.json layout (the scene fetches it, or reads window.CFG):
    CAP   [[start, end, word, scene], ...]
    CUTS  [0, scene 1 start, ..., total]   scene boundaries
    T     total length
"""
from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path

from core.captions import parse_words, time_chunks
from core.render import render
from core.voice import Voice

START = 0.25          # silence before the first word
SENT_GAP = 0.12       # between sentences in the same scene
SCENE_GAP = 0.40      # between scenes
CUT_LEAD = 0.10       # cut to a new scene this long before its first word
END_HOLD = 1.3


def load_script(folder: Path):
    spec = importlib.util.spec_from_file_location("script", folder / "script.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def build_voice(script, folder: Path) -> dict:
    voice = Voice(script.VOICE, speed=script.SPEED, overrides=getattr(script, "PH", {}), preroll=120)
    placed, caps, first = [], [], {}
    t = START
    for i, (scene, line) in enumerate(script.LINES):
        words = parse_words(line)
        clip = voice.say(" ".join(w[0] for w in words))
        placed.append((t, clip))
        first.setdefault(scene, t)
        edges = time_chunks(clip, words, voice, snap=0, snap_punct=0.6, min_gap=0.12, pause_bonus=0)
        for j, (_, shown) in enumerate(words):
            caps.append([round(t + edges[j], 3), round(t + edges[j + 1], 3), shown, scene])
        nxt = script.LINES[i + 1][0] if i + 1 < len(script.LINES) else None
        t += clip.duration + (SCENE_GAP if nxt is not None and nxt != scene else SENT_GAP)
    total = t + END_HOLD
    cuts = [0] + [round(first[s] - CUT_LEAD, 3) for s in sorted(first)[1:]] + [round(total, 3)]

    cfg = {"CAP": caps, "CUTS": cuts, "T": round(total, 3)}
    Voice.write(str(folder / "vo.wav"), placed, total)
    (folder / "cfg.json").write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")
    print(f"voice: {total:.1f}s, {len(cuts) - 1} scenes, {len(caps)} words")
    return cfg


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description="Build a Wiring (analogy blueprint) reel.")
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
