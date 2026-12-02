"""Split: two patients, two drugs, side by side -> reel.mp4

Same phrase-caption pipeline as Drug of the Day, with the Split reel's pacing:
a slightly longer pause between sentences and a longer hold on the verdict.

    python -m formats.split.build formats/split/episodes/aspirin-vs-paracetamol
    python -m formats.split.build formats/split/episodes/aspirin-vs-paracetamol --stills 3,9,24

cfg.json layout (window.CFG in the scene):
    SC  [[start, end], ...]
    CAP [[start, end, "text *teal*", scene], ...]
    T   total length
"""
from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path

from core.captions import time_chunks
from core.render import render
from core.voice import Voice

FIRST_LEAD, LEAD = 0.14, 0.12
SENT_GAP = 0.22
TAIL = 0.25
END_HOLD = 1.6       # verdict table stays up after the last word
CAP_HOLD = 0.3


def load_script(folder: Path):
    spec = importlib.util.spec_from_file_location("script", folder / "script.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def build_voice(script, folder: Path) -> dict:
    voice = Voice(script.VOICE, speed=script.SPEED, overrides=getattr(script, "PH", {}))
    placed, caps, scenes = [], [], []
    t = 0.0
    for si, scene in enumerate(script.LINES):
        start = t
        cur = start + (FIRST_LEAD if si == 0 else LEAD)
        for sent in scene:
            clip = voice.say(" ".join(c[0] for c in sent))
            placed.append((cur, clip))
            edges = time_chunks(clip, sent, voice, snap=0.25, snap_punct=0.45, min_gap=0.3)
            for j, (_, display) in enumerate(sent):
                hold = CAP_HOLD if j == len(sent) - 1 else 0
                caps.append([round(cur + edges[j], 3), round(cur + edges[j + 1] + hold, 3), display, si])
            cur += clip.duration + SENT_GAP
        cur -= SENT_GAP
        t = cur + (END_HOLD if si == len(script.LINES) - 1 else TAIL)
        scenes.append([round(start, 3), round(t, 3)])

    cfg = {"SC": scenes, "CAP": caps, "T": round(t, 3)}
    Voice.write(str(folder / "vo.wav"), placed, t)
    (folder / "cfg.json").write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")
    print(f"voice: {t:.1f}s, {len(scenes)} scenes, {len(caps)} captions")
    return cfg


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description="Build a Split (A vs B) reel.")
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
