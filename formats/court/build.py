"""Pharm Court: a drug on trial in a Three.js courtroom, exhibit by exhibit -> reel.mp4

A judge, a defendant pill and the prosecution. Each exhibit (and the verdict) opens
with a gavel strike: the scene cut comes early so the judge's arm is seen rising,
the gavel lands just before the line, and the scene flashes on the hit. Captions are
one word at a time, like Blocky, and the scene keys its animation to spoken words.

    cd formats/court && npm install        # once: three + Lilita One font
    python -m reels build court metformin-on-trial
    python -m reels build court metformin-on-trial --stills 2,6,30

script.yaml:
    lines: [[scene, "sentence"], ...]   [spoken|shown] for custom captions
    slam_scenes: [1, 2, ...]            scenes that open with a gavel strike
    Optional pacing: start, sent_gap, scene_gap, slam_gap, slam_lead, cut_lead, slam_cut_lead, end_hold
    The gavel sound itself is a mix: cue on SLAMS.n (see the episode's script.yaml).

cfg.json layout (window.CFG):
    CAP    [[start, end, word, scene], ...]
    CUTS   [0, scene 1 start, ..., total]
    SLAMS  [time the gavel lands, ...]   one per slam scene, in order
    T      total length
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from core import mix
from core.captions import parse_words, time_chunks
from core.render import render
from core.script import load
from core.voice import Voice

FORMAT_DIR = Path(__file__).parent.resolve()   # served root, so scenes can load ../../node_modules
RENDER_OPTS = dict(webgl=True, root=FORMAT_DIR)   # also used by `python -m reels cover`

DEFAULTS = dict(
    START=0.35,          # silence before the first word
    SENT_GAP=0.22,       # between sentences of a scene
    SCENE_GAP=0.5,       # last word of a scene -> first word of the next
    SLAM_GAP=0.55,       # extra room before a slam scene's first line, for the gavel
    SLAM_LEAD=0.42,      # the gavel lands this long before that line
    CUT_LEAD=0.08,       # scene cut -> first word, for scenes without a slam
    SLAM_CUT_LEAD=0.8,   # scene cut -> first word, for slam scenes (the arm rises first)
    END_HOLD=1.8,        # end card stays up after the last word
    SLAM_SCENES=[],
)


def build_voice(script, folder: Path) -> dict:
    p = {k: getattr(script, k, v) for k, v in DEFAULTS.items()}
    slam_scenes = set(p["SLAM_SCENES"])
    voice = Voice(script.VOICE, speed=script.SPEED, overrides=getattr(script, "PH", {}), preroll=120)
    placed, caps, slams, first = [], [], [], {}
    t = p["START"]
    prev = None
    for i, (scene, line) in enumerate(script.LINES):
        if scene != prev and scene in slam_scenes:
            t += p["SLAM_GAP"]
            slams.append(round(t - p["SLAM_LEAD"], 3))
        prev = scene
        words = parse_words(line)
        clip = voice.say(" ".join(w[0] for w in words))
        placed.append((t, clip))
        first.setdefault(scene, t)
        edges = time_chunks(clip, words, voice, snap=0, snap_punct=0.6, min_gap=0.12, pause_bonus=0)
        for j, (_, shown) in enumerate(words):
            caps.append([round(t + edges[j], 3), round(t + edges[j + 1], 3), shown, scene])
        nxt = script.LINES[i + 1][0] if i + 1 < len(script.LINES) else None
        t += clip.duration + (p["SCENE_GAP"] if nxt is not None and nxt != scene else p["SENT_GAP"])
    total = t + p["END_HOLD"]
    cuts = [0] + [round(first[s] - (p["SLAM_CUT_LEAD"] if s in slam_scenes else p["CUT_LEAD"]), 3)
                  for s in sorted(first)[1:]] + [round(total, 3)]

    cfg = {"CAP": caps, "CUTS": cuts, "SLAMS": slams, "T": round(total, 3)}
    Voice.write(str(folder / "vo.wav"), placed, total)
    (folder / "cfg.json").write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")
    print(f"voice: {total:.1f}s, {len(cuts) - 1} scenes, {len(caps)} words, {len(slams)} gavel strikes")
    return cfg


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description="Build a Pharm Court reel.")
    ap.add_argument("episode", help="episode folder containing script.yaml and scene.html")
    ap.add_argument("-o", "--out", help="output mp4 (default: <episode>/<name>.mp4)")
    ap.add_argument("--voice-only", action="store_true")
    ap.add_argument("--stills", help="comma-separated times; save PNGs instead of a video")
    a = ap.parse_args(argv)

    folder = Path(a.episode).resolve()
    if not (FORMAT_DIR / "node_modules" / "three").exists():
        raise SystemExit(f"Three.js not installed. Run: cd {FORMAT_DIR} && npm install")
    script = load(folder)
    build_voice(script, folder)
    if a.voice_only:
        return
    if not a.stills:
        mix.apply(folder, script)   # mix.wav: the gavel strikes
    render(folder / "scene.html", a.out or folder / f"{folder.name}.mp4", **RENDER_OPTS,
           stills=[float(x) for x in a.stills.split(",")] if a.stills else None)


if __name__ == "__main__":
    main()
