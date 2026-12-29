"""Drug of the Day: script -> vo.wav + cfg.json -> reel.mp4

Each episode is a folder with two files:
    script.yaml what is said and how captions are split (see episodes/*/script.yaml)
    scene.html  how it looks. Most episodes use the card template; an episode
                can also have its own fully animated scene (see episodes/gtn).

    python -m reels build dotd atorvastatin
    python -m reels build dotd gtn --stills 2,9,20
    python -m reels build dotd gtn --voice-only

Pacing defaults live in TIMING below; an episode's script.yaml can override any of them
(see episodes/vancomycin). `tail:` can also be a list, one pause per scene (see episodes/metronidazole);
the last scene always uses `end_hold:`.

cfg.json layout (read by the scene as window.CFG):
    SC  [[start, end], ...]                 one entry per scene
    CAP [[start, end, "text *teal*", scene], ...]
    T   total length in seconds
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from core import mix
from core.captions import time_chunks
from core.render import render
from core.script import load, phrase_lines
from core.voice import Voice

# Default pacing, matched to the reference reel the DOTD look was copied from.
# An episode can override any of these by defining the same key (lower case) in its script.yaml
# (e.g. a faster custom-scene episode with tighter gaps).
TIMING = dict(
    FIRST_LEAD=0.14,   # silence before the first word
    LEAD=0.12,         # scene cut -> first word of that scene
    SENT_GAP=0.17,     # pause between sentences
    TAIL=0.20,         # last word of a scene -> next scene cut (or a list: one value per scene)
    END_HOLD=1.3,      # end card stays up after the last word
    CAP_HOLD=0.3,      # last caption of a sentence lingers a little
)


def timing(script) -> dict:
    """Default pacing with any per-episode overrides from the script applied."""
    return {k: getattr(script, k, v) for k, v in TIMING.items()}


def tail(p: dict, scene: int) -> float:
    """Pause after `scene`: TAIL is one number for every scene, or a list with one per scene."""
    t = p["TAIL"]
    if isinstance(t, (list, tuple)):
        if scene >= len(t):
            raise ValueError(f"tail: has {len(t)} values but the script has more scenes; add one per scene")
        return float(t[scene])
    return float(t)


def build_voice(script, folder: Path) -> dict:
    script.LINES = phrase_lines(script.LINES)
    p = timing(script)
    voice = Voice(script.VOICE, speed=script.SPEED, overrides=getattr(script, "PH", {}))
    placed, caps, scenes = [], [], []
    t = 0.0
    for si, scene in enumerate(script.LINES):
        start = t
        cur = start + (p["FIRST_LEAD"] if si == 0 else p["LEAD"])
        for sent in scene:
            clip = voice.say(" ".join(c[0] for c in sent))
            placed.append((cur, clip))
            edges = time_chunks(clip, sent, voice, snap=0.25, snap_punct=0.45, min_gap=0.3)
            for j, (_, display) in enumerate(sent):
                hold = p["CAP_HOLD"] if j == len(sent) - 1 else 0
                caps.append([round(cur + edges[j], 3), round(cur + edges[j + 1] + hold, 3), display, si])
            cur += clip.duration + p["SENT_GAP"]
        cur -= p["SENT_GAP"]
        t = cur + (p["END_HOLD"] if si == len(script.LINES) - 1 else tail(p, si))
        scenes.append([round(start, 3), round(t, 3)])

    cfg = {"SC": scenes, "CAP": caps, "T": round(t, 3)}
    Voice.write(str(folder / "vo.wav"), placed, t)
    (folder / "cfg.json").write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")
    print(f"voice: {t:.1f}s, {len(scenes)} scenes, {len(caps)} captions")
    return cfg


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description="Build a Drug of the Day reel.")
    ap.add_argument("episode", help="episode folder containing script.yaml (or script.py) and scene.html")
    ap.add_argument("-o", "--out", help="output mp4 (default: <episode>/<name>.mp4)")
    ap.add_argument("--voice-only", action="store_true", help="only write vo.wav + cfg.json")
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
