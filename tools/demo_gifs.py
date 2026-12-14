"""Render the README demo GIFs: a short slice of one episode per format.

    python tools/demo_gifs.py            # all -> docs/demo/<format>.gif
    python tools/demo_gifs.py dotd gtd   # just these

Each slice is rendered with core.render (span), then turned into a small looping GIF
with ffmpeg's two-pass palette (240 px wide, 12 fps). Needs the episodes' cfg.json:
build their voice first with `python -m reels build --all --voice-only`.
"""
from __future__ import annotations

import importlib
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.render import render  # noqa: E402

OUT = ROOT / "docs" / "demo"
WIDTH, FPS = 240, 12

# format: (episode, start, end) — chosen to show each format's signature moment
DEMOS = {
    "dotd":   ("vancomycin", 0.3, 4.8),                  # red man syndrome hook
    "qa":     ("can-you-get-3", 2.0, 6.5),               # question + countdown
    "split":  ("aspirin-vs-paracetamol", 8.2, 12.7),     # side-by-side patients
    "gtd":    ("atropine", 15.5, 20.0),                  # 3-2-1 before the reveal
    "wiring": ("general-vs-local", 12.3, 16.8),          # blueprint wiring
    "blocky": ("grapefruit", 6.9, 11.4),                 # CYP3A4 gut tunnel (Three.js)
}


def gif(mp4: Path, out: Path) -> None:
    f = f"fps={FPS},scale={WIDTH}:-1:flags=lanczos"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(mp4), "-filter_complex",
                    f"[0:v]{f},split[a][b];[a]palettegen=max_colors=128:stats_mode=diff[p];"
                    f"[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle",
                    "-loop", "0", str(out)], check=True)


def make(fmt: str) -> Path:
    episode, start, end = DEMOS[fmt]
    folder = ROOT / "formats" / fmt / "episodes" / episode
    opts = getattr(importlib.import_module(f"formats.{fmt}.build"), "RENDER_OPTS", {})
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        mp4 = Path(tmp) / "clip.mp4"
        render(folder / "scene.html", mp4, span=(start, end), **opts)
        out = OUT / f"{fmt}.gif"
        gif(mp4, out)
    print(f"{out.relative_to(ROOT)}  {out.stat().st_size / 1e6:.1f} MB")
    return out


if __name__ == "__main__":
    for fmt in sys.argv[1:] or DEMOS:
        make(fmt)
