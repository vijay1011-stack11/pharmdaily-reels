"""Example: the smallest working format, to copy when adding a new one -> reel.mp4

Not a real reel. It shows what a format has to provide, with nothing else in the way;
CONTRIBUTING.md walks through it.

    python -m reels build example hello
    python -m reels build example hello --stills 1,3,5

script.yaml:
    lines: [[sentence, ...], ...]   one list of sentences per scene; a sentence's
                                    chunks are split by " / " and each chunk is one caption

cfg.json layout (window.CFG in the scene):
    SC  [[start, end], ...]                   one entry per scene
    CAP [[start, end, "text *em*", scene], ...]
    T   total length in seconds
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from core import mix
from core.captions import time_chunks
from core.render import render
from core.script import load, phrase_lines
from core.voice import Clip, Voice

LEAD = 0.2          # scene cut -> its first word
SENT_GAP = 0.2      # pause between sentences
END_HOLD = 1.0      # last frame stays up after the last word


def build_voice(script: Any, folder: Path) -> dict[str, Any]:
    """Speak every sentence, time its captions, write vo.wav and cfg.json."""
    voice = Voice(script.VOICE, speed=getattr(script, "SPEED", 1.0), overrides=getattr(script, "PH", None) or {})
    lines = phrase_lines(script.LINES)
    placed: list[tuple[float, Clip]] = []
    caps: list[list[Any]] = []
    scenes: list[list[float]] = []
    t = 0.0
    for si, scene in enumerate(lines):
        start, cur = t, t + LEAD
        for sent in scene:
            clip = voice.say(" ".join(spoken for spoken, _ in sent))
            placed.append((cur, clip))
            edges = time_chunks(clip, sent, voice)
            for j, (_, shown) in enumerate(sent):
                caps.append([round(cur + edges[j], 3), round(cur + edges[j + 1], 3), shown, si])
            cur += clip.duration + SENT_GAP
        t = cur - SENT_GAP + (END_HOLD if si == len(lines) - 1 else 0)
        scenes.append([round(start, 3), round(t, 3)])

    cfg = {"SC": scenes, "CAP": caps, "T": round(t, 3)}
    Voice.write(folder / "vo.wav", placed, t)
    (folder / "cfg.json").write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")
    print(f"voice: {t:.1f}s, {len(scenes)} scenes, {len(caps)} captions")
    return cfg


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Build an Example reel.")
    ap.add_argument("episode", help="episode folder containing script.yaml and scene.html")
    ap.add_argument("-o", "--out", help="output mp4 (default: <episode>/<name>.mp4)")
    ap.add_argument("--voice-only", action="store_true")
    ap.add_argument("--stills", help="comma-separated times; save PNGs instead of a video")
    a = ap.parse_args(argv)

    folder = Path(a.episode).resolve()
    script = load(folder)
    build_voice(script, folder)
    if a.voice_only:
        return
    if not a.stills:
        mix.apply(folder, script)   # mix.wav, if script.yaml has a mix: block
    render(folder / "scene.html", a.out or folder / f"{folder.name}.mp4",
           stills=[float(x) for x in a.stills.split(",")] if a.stills else None)


if __name__ == "__main__":
    main()
