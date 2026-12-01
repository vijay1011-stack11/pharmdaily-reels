"""Q&A Quiz: script -> vo.wav + cfg.json -> reel.mp4

Same phrase-caption pipeline as Drug of the Day, plus a silent countdown after
each question: three ticks, then a ding, while the scene shows a 3-2-1 ring.

    python -m formats.qa.build formats/qa/episodes/can-you-get-3
    python -m formats.qa.build formats/qa/episodes/can-you-get-3 --stills 4,9,12

In script.py, put COUNTDOWN between the question and the reveal:
    [S("Which drug ...?"), COUNTDOWN, S(("C, enalapril.", "*C. Enalapril*")), ...]

cfg.json layout (window.CFG in the scene):
    SC  [[start, end], ...]
    CAP [[start, end, "text *teal*", scene], ...]
    G   [[scene, countdown start, countdown end], ...]   times relative to the scene
    T   total length
"""
from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path

import numpy as np

from core.captions import time_chunks
from core.render import render
from core.voice import SR, Voice

COUNTDOWN = "COUNTDOWN"   # marker used in scripts

FIRST_LEAD, LEAD = 0.14, 0.12
SENT_GAP = 0.22
TAIL = 0.20
END_HOLD = 1.2
CAP_HOLD = 0.2
CD_LEN = 1.8              # countdown length: 3 ticks, 0.6 s apart
CD_PRE, CD_POST = 0.1, 0.15


def tone(freqs: list[float], dur: float, amp: float) -> np.ndarray:
    """Short decaying sine blip."""
    t = np.arange(int(dur * SR)) / SR
    return (amp * np.exp(-t * 18) * sum(np.sin(2 * np.pi * f * t) for f in freqs) / len(freqs)).astype(np.float32)


TICK = tone([1400], 0.12, 0.28)
DING = np.concatenate([tone([880, 1320], 0.14, 0.3), tone([1175, 1760], 0.35, 0.3)])


def load_script(folder: Path):
    spec = importlib.util.spec_from_file_location("script", folder / "script.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def build_voice(script, folder: Path) -> dict:
    voice = Voice(script.VOICE, speed=script.SPEED, overrides=getattr(script, "PH", {}))
    cd_len = getattr(script, "COUNTDOWN_LEN", CD_LEN)
    placed, caps, scenes, gaps = [], [], [], []
    t = 0.0
    for si, scene in enumerate(script.LINES):
        start = t
        cur = start + (FIRST_LEAD if si == 0 else LEAD)
        for item in scene:
            if item == COUNTDOWN:
                g0 = cur + CD_PRE
                for n in range(3):
                    placed.append((g0 + n * cd_len / 3, TICK))
                placed.append((g0 + cd_len, DING))
                gaps.append([si, round(g0 - start, 3), round(g0 + cd_len - start, 3)])
                cur = g0 + cd_len + CD_POST
                continue
            clip = voice.say(" ".join(c[0] for c in item))
            placed.append((cur, clip))
            edges = time_chunks(clip, item, voice, snap=0.25, snap_punct=0.45, min_gap=0.3)
            for j, (_, display) in enumerate(item):
                hold = CAP_HOLD if j == len(item) - 1 else 0
                caps.append([round(cur + edges[j], 3), round(cur + edges[j + 1] + hold, 3), display, si])
            cur += clip.duration + SENT_GAP
        cur -= SENT_GAP
        t = cur + (END_HOLD if si == len(script.LINES) - 1 else TAIL)
        scenes.append([round(start, 3), round(t, 3)])

    cfg = {"SC": scenes, "CAP": caps, "G": gaps, "T": round(t, 3)}
    Voice.write(str(folder / "vo.wav"), placed, t)
    (folder / "cfg.json").write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")
    print(f"voice: {t:.1f}s, {len(scenes)} scenes, {len(caps)} captions, {len(gaps)} countdowns")
    return cfg


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description="Build a Q&A quiz reel.")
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
