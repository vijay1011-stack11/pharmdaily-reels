"""Blocky 3D: story explainers with blocky characters, rendered in Three.js -> reel.mp4

Captions are one word at a time (big yellow Lilita One). Scenes key their
animations to spoken words with word('...'), so the 3D action follows the voice.
Case File episodes use this same pipeline with their own pacing.

    cd formats/blocky && npm install        # once: three + Lilita One font
    python -m formats.blocky.build formats/blocky/episodes/grapefruit
    python -m formats.blocky.build formats/blocky/episodes/grapefruit --stills 2,6,12

Rendering uses WebGL through SwiftShader (no GPU needed), about 0.65 s per frame
on 2 CPU cores, so a 33 s reel takes roughly 11 minutes. Use --stills to check first.

script.py:
    LINES = [(scene, "sentence"), ...]   [spoken|shown] for custom captions
    Optional pacing: START, SENT_GAP, SCENE_GAP, SCENE_GAPS {scene: seconds after it},
    CUT_LEAD, END_HOLD

cfg.json layout (window.CFG, or fetched by the scene):
    CAP   [[start, end, word, scene], ...]
    CUTS  [0, scene 1 start, ..., total]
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

FORMAT_DIR = Path(__file__).parent.resolve()   # served root, so scenes can load ../../node_modules

DEFAULTS = dict(START=0.25, SENT_GAP=0.12, SCENE_GAP=0.35, SCENE_GAPS={}, CUT_LEAD=0.08, END_HOLD=0.6)


def load_script(folder: Path):
    spec = importlib.util.spec_from_file_location("script", folder / "script.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def build_voice(script, folder: Path) -> dict:
    p = {k: getattr(script, k, v) for k, v in DEFAULTS.items()}
    voice = Voice(script.VOICE, speed=script.SPEED, overrides=getattr(script, "PH", {}), preroll=120)
    placed, caps, first = [], [], {}
    t = p["START"]
    for i, (scene, line) in enumerate(script.LINES):
        words = parse_words(line)
        clip = voice.say(" ".join(w[0] for w in words))
        placed.append((t, clip))
        first.setdefault(scene, t)
        edges = time_chunks(clip, words, voice, snap=0, snap_punct=0.6, min_gap=0.12, pause_bonus=0)
        for j, (_, shown) in enumerate(words):
            caps.append([round(t + edges[j], 3), round(t + edges[j + 1], 3), shown, scene])
        nxt = script.LINES[i + 1][0] if i + 1 < len(script.LINES) else None
        if nxt is not None and nxt != scene:
            gap = p["SCENE_GAPS"].get(scene, p["SCENE_GAP"])
        else:
            gap = p["SENT_GAP"]
        t += clip.duration + gap
    total = t + p["END_HOLD"]
    cuts = [0] + [round(first[s] - p["CUT_LEAD"], 3) for s in sorted(first)[1:]] + [round(total, 3)]

    cfg = {"CAP": caps, "CUTS": cuts, "T": round(total, 3)}
    Voice.write(str(folder / "vo.wav"), placed, total)
    (folder / "cfg.json").write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")
    print(f"voice: {total:.1f}s, {len(cuts) - 1} scenes, {len(caps)} words")
    return cfg


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description="Build a Blocky 3D (or Case File) reel.")
    ap.add_argument("episode", help="episode folder containing script.py and scene.html")
    ap.add_argument("-o", "--out", help="output mp4 (default: <episode>/<name>.mp4)")
    ap.add_argument("--voice-only", action="store_true")
    ap.add_argument("--stills", help="comma-separated times; save PNGs instead of a video")
    a = ap.parse_args(argv)

    folder = Path(a.episode).resolve()
    if not (FORMAT_DIR / "node_modules" / "three").exists():
        raise SystemExit(f"Three.js not installed. Run: cd {FORMAT_DIR} && npm install")
    build_voice(load_script(folder), folder)
    if a.voice_only:
        return
    render(folder / "scene.html", a.out or folder / f"{folder.name}.mp4", webgl=True, root=FORMAT_DIR,
           stills=[float(x) for x in a.stills.split(",")] if a.stills else None)


if __name__ == "__main__":
    main()
