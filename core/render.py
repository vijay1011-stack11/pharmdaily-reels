"""Shared renderer: animated HTML scene + cfg.json + vo.wav -> 1080x1920 mp4.

Every reel format draws itself in a browser page that exposes one function,
`render(t)` (or `renderAt(t)`), which paints the frame for time t in seconds.
This module steps Chromium through those frames and pipes the screenshots
into ffmpeg together with the soundtrack (vo.wav, or mix.wav when the episode
has music and sound effects: see core/mix.py).

What it unifies (each format used to carry its own copy):
- serves the scene folder over a local HTTP server, so ES modules / Three.js
  work without running `python -m http.server` by hand
- injects cfg.json as `window.CFG` before the page loads
- waits for fonts, and for `window.READY === true` if the page sets it
- optional WebGL via SwiftShader for the Three.js formats (works without a GPU)
- draws frames on two pages at once (`workers`): each page renders a contiguous
  slice into its own video segment, and the segments are joined in order
- one ffmpeg setting for every format: H.264, AAC 48 kHz, loudness -14 LUFS
  (skipped when the voice track, or the rendered slice of it, is silent: loudnorm
  turns pure silence into NaN and the AAC encoder refuses it)

CLI:
    python -m core.render scene.html                  # -> out.mp4
    python -m core.render scene.html -o reel.mp4 --webgl
    python -m core.render scene.html --stills 1,5.5,12  # PNGs for a quick check
    python -m core.render scene.html --workers 1      # one page, no segments
"""
from __future__ import annotations

import argparse
import asyncio
import contextlib
import functools
import http.server
import json
import os
import subprocess
import tempfile
import threading
import time
from collections.abc import AsyncIterator, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from playwright.async_api import Page

W, H, FPS = 1080, 1920, 30
WORKERS = 2          # browser pages drawing frames in parallel
LOUDNORM = "loudnorm=I=-14:TP=-1.5:LRA=11"
SILENCE_DB = -60.0   # peak below this (dBFS) counts as silent

WEBGL_ARGS = ["--use-gl=angle", "--use-angle=swiftshader",
              "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]


class _Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        pass


def serve(folder: Path) -> tuple[http.server.ThreadingHTTPServer, int]:
    """Serve `folder` on a free localhost port in a background thread."""
    handler = functools.partial(_Quiet, directory=str(folder))
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, srv.server_address[1]


def is_silent(audio: Path, start: float = 0.0, dur: float | None = None,
              threshold_db: float = SILENCE_DB) -> bool:
    """True if the voice track (or its start/dur slice) peaks below `threshold_db` dBFS.
    A file soundfile cannot read counts as not silent, so normalisation stays on."""
    try:
        import numpy as np
        import soundfile as sf
        with sf.SoundFile(str(audio)) as f:
            f.seek(min(int(start * f.samplerate), f.frames))
            data = f.read(int(dur * f.samplerate) if dur else -1, dtype="float32",
                          always_2d=True)
    except Exception:
        return False
    if data.size == 0:
        return True
    return float(np.abs(data).max()) < 10 ** (threshold_db / 20)


def pick_audio(folder: Path) -> Path:
    """The soundtrack to use: mix.wav (voice + music + effects, see core.mix) when it is at
    least as new as vo.wav, otherwise vo.wav. A mix.wav older than the voice is stale (the
    voice was rebuilt without a new mix) and is ignored with a warning."""
    vo, mix = folder / "vo.wav", folder / "mix.wav"
    if not mix.exists():
        return vo
    if vo.exists() and mix.stat().st_mtime < vo.stat().st_mtime:
        print("mix.wav is older than vo.wav: using the voice track only")
        return vo
    return mix


def ffmpeg_cmd(audio: Path, out: Path, fps: int = FPS,
               start: float = 0.0, dur: float | None = None,
               normalize: bool = True) -> list[str]:
    """ffmpeg reading JPEG frames from stdin; start/dur cut the matching slice of the voice.
    `normalize=False` drops the loudnorm filter (use it for a silent track)."""
    cut = (["-ss", f"{start:.3f}"] if start else []) + (["-t", f"{dur:.3f}"] if dur else [])
    return ["ffmpeg", "-v", "error", "-y",
            "-f", "image2pipe", "-framerate", str(fps), "-i", "-",
            *cut, "-i", str(audio),
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
            *(["-af", LOUDNORM] if normalize else []),
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
            "-shortest", "-movflags", "+faststart", str(out)]


def segment_cmd(out: Path, fps: int = FPS) -> list[str]:
    """ffmpeg encoding JPEG frames from stdin into a video-only segment (parallel render).
    Same video settings as `ffmpeg_cmd`, so the segments can be joined without re-encoding."""
    return ["ffmpeg", "-v", "error", "-y",
            "-f", "image2pipe", "-framerate", str(fps), "-i", "-",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
            "-an", str(out)]


def mux_cmd(segments: Path, audio: Path, out: Path,
            start: float = 0.0, dur: float | None = None,
            normalize: bool = True) -> list[str]:
    """ffmpeg joining the segments listed in `segments` (concat demuxer file) in order,
    copying the video and adding the matching slice of the voice track."""
    cut = (["-ss", f"{start:.3f}"] if start else []) + (["-t", f"{dur:.3f}"] if dur else [])
    return ["ffmpeg", "-v", "error", "-y",
            "-f", "concat", "-safe", "0", "-i", str(segments),
            *cut, "-i", str(audio),
            "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy",
            *(["-af", LOUDNORM] if normalize else []),
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
            "-shortest", "-movflags", "+faststart", str(out)]


def split_frames(n: int, workers: int) -> list[range]:
    """Split frames 0..n-1 into at most `workers` contiguous, near-equal, non-empty ranges.
    Contiguous (not interleaved) so each page jumps in time only once."""
    if workers < 1:
        raise ValueError("workers must be at least 1")
    k = max(1, min(workers, n))
    bounds = [n * j // k for j in range(k + 1)]
    return [range(a, b) for a, b in zip(bounds, bounds[1:], strict=False) if b > a]


async def _prepare(page: Page, url: str, cfg: dict[str, Any], scene: Path) -> str:
    """Load the scene in `page`; return 'render' or 'renderAt'."""
    # __RENDER tells a scene it is being rendered, so it skips any live-preview loop
    await page.add_init_script(
        f"window.CFG={json.dumps(cfg, ensure_ascii=False)};window.__RENDER=true;")
    await page.goto(url)
    await page.evaluate("document.fonts.ready")
    if await page.evaluate("'READY' in window"):
        await page.wait_for_function("window.READY === true", timeout=60000)
    fn: str = await page.evaluate(
        "typeof window.render === 'function' ? 'render' : "
        "typeof window.renderAt === 'function' ? 'renderAt' : ''")
    if not fn:
        raise RuntimeError(f"{scene.name} must define window.render(t) or window.renderAt(t)")
    return fn


@contextlib.asynccontextmanager
async def open_pages(scene: Path, cfg: dict[str, Any], n: int = 1, *, webgl: bool = False,
                     root: Path | None = None) -> AsyncIterator[tuple[list[Page], str]]:
    """Open `scene` in `n` headless Chromium pages, ready to draw: yields (pages, fn) where
    fn is 'render' or 'renderAt'. Each page gets its own browser context (and so its own
    renderer process), so the pages really draw in parallel."""
    from playwright.async_api import async_playwright

    root = root or scene.parent
    srv, port = serve(root)
    args = ["--force-device-scale-factor=1"] + (WEBGL_ARGS if webgl else [])
    url = f"http://127.0.0.1:{port}/{scene.relative_to(root).as_posix()}"
    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(
                executable_path=os.environ.get("CHROME_PATH") or None, args=args)
            pages = []
            for _ in range(n):
                ctx = await browser.new_context(viewport={"width": W, "height": H})
                pages.append(await ctx.new_page())
            fns = await asyncio.gather(*(_prepare(pg, url, cfg, scene) for pg in pages))
            yield pages, fns[0]
            await browser.close()
    finally:
        srv.shutdown()


@contextlib.asynccontextmanager
async def open_scene(scene: Path, cfg: dict[str, Any], *, webgl: bool = False,
                     root: Path | None = None) -> AsyncIterator[tuple[Page, str]]:
    """Open `scene` in headless Chromium, ready to draw: yields (page, fn) where fn is
    'render' or 'renderAt'. Shared by the video renderer and core/cover.py."""
    async with open_pages(scene, cfg, 1, webgl=webgl, root=root) as (pages, fn):
        yield pages[0], fn


class _Progress:
    """Frame counter shared by the workers; prints the remaining time every ~2 s of video."""
    def __init__(self, n: int, fps: int):
        self.n, self.fps, self.done, self.t0 = n, fps, 0, time.time()

    def tick(self) -> None:
        self.done += 1
        if self.done < self.n and self.done % (self.fps * 2) == 0:
            rate = (time.time() - self.t0) / self.done
            print(f"\r{self.done}/{self.n} frames, ~{rate * (self.n - self.done):.0f}s left",
                  end="", flush=True)


async def _draw(page: Page, fn: str, frames: range, start: float, fps: int,
                ff: subprocess.Popen[bytes], progress: _Progress) -> None:
    """Draw `frames` in order on `page` and pipe them to `ff` (opened with stdin=PIPE)."""
    assert ff.stdin is not None
    for i in frames:
        await page.evaluate(f"{fn}({start + i / fps})")   # awaits a returned Promise too
        jpg = await page.screenshot(type="jpeg", quality=95)
        await asyncio.to_thread(ff.stdin.write, jpg)      # don't block the other pages
        progress.tick()
    ff.stdin.close()


async def _render(scene: Path, cfg: dict[str, Any], audio: Path, out: Path, *,
                  stills: Sequence[float] | None, webgl: bool, fps: int, root: Path,
                  span: tuple[float, float] | None = None, workers: int = 1) -> None:
    start, end = span or (0.0, cfg["T"])
    end = min(end, cfg["T"])
    if not stills and not 0 <= start < end:
        raise ValueError(f"span {start}:{end} is outside the reel (0:{cfg['T']})")
    n = int((end - start) * fps)
    if not stills and n < 1:
        raise ValueError(f"span {start}:{end} is shorter than one frame at {fps} fps")
    chunks = [range(0)] if stills else split_frames(n, workers)

    async with open_pages(scene, cfg, len(chunks), webgl=webgl, root=root) as (pages, fn):
        if stills:
            for t in stills:
                await pages[0].evaluate(f"{fn}({t})")
                await pages[0].screenshot(path=str(out.parent / f"still_{t}.png"))
            print(f"{len(stills)} stills -> {out.parent}")
            return

        dur = (end - start) if span else None
        normalize = not is_silent(audio, start, dur)
        if not normalize:
            print("voice track is silent here: skipping loudness normalisation")
        progress = _Progress(n, fps)

        if len(chunks) == 1:   # one page: pipe straight into the final encode
            ff = subprocess.Popen(ffmpeg_cmd(audio, out, fps, start, dur, normalize=normalize),
                                  stdin=subprocess.PIPE)
            await _draw(pages[0], fn, chunks[0], start, fps, ff, progress)
            if ff.wait() != 0:
                raise RuntimeError("ffmpeg failed")
        else:                  # each page encodes its own slice, then join them in order
            with tempfile.TemporaryDirectory(prefix="reel-", dir=out.parent) as tmp:
                segs = [Path(tmp) / f"seg{k:02d}.mp4" for k in range(len(chunks))]
                ffs = [subprocess.Popen(segment_cmd(s, fps), stdin=subprocess.PIPE) for s in segs]
                await asyncio.gather(*(_draw(pg, fn, ch, start, fps, ff, progress)
                                       for pg, ch, ff in zip(pages, chunks, ffs, strict=True)))
                if any([ff.wait() != 0 for ff in ffs]):   # wait for every encoder
                    raise RuntimeError("ffmpeg failed while encoding a segment")
                listing = Path(tmp) / "segments.txt"
                listing.write_text("".join(f"file '{s.as_posix()}'\n" for s in segs))
                if subprocess.run(mux_cmd(listing, audio, out, start, dur, normalize)).returncode:
                    raise RuntimeError("ffmpeg failed while joining the segments")
        print(f"\r{n}/{n} frames in {time.time() - progress.t0:.0f}s "
              f"({len(chunks)} page{'s' if len(chunks) > 1 else ''}) -> {out}")


def render(scene: str | Path, out: str | Path = "out.mp4", *,
           cfg: str | Path | None = None, audio: str | Path | None = None,
           stills: Sequence[float] | None = None, webgl: bool = False, fps: int = FPS,
           root: str | Path | None = None, span: tuple[float, float] | None = None,
           workers: int = WORKERS) -> None:
    """Render `scene` to `out` (only the seconds in `span`, if given), drawing frames on
    `workers` browser pages in parallel.
    cfg.json and the soundtrack default to the scene's folder (mix.wav if it is up to date,
    else vo.wav: see pick_audio).
    `root` is the folder served over HTTP (default: the scene's folder); set it higher
    when the scene loads shared files from a parent, e.g. ../../node_modules."""
    scene = Path(scene).resolve()
    cfg_path = Path(cfg) if cfg else scene.parent / "cfg.json"
    audio = Path(audio) if audio else pick_audio(scene.parent)
    data = json.loads(cfg_path.read_text(encoding="utf-8"))
    asyncio.run(_render(scene, data, audio, Path(out).resolve(),
                        stills=stills, webgl=webgl, fps=fps,
                        root=Path(root).resolve() if root else scene.parent, span=span,
                        workers=workers))


def parse_span(text: str) -> tuple[float, float]:
    """'3:7.5' -> (3.0, 7.5)"""
    start, sep, end = text.partition(":")
    if not sep:
        raise argparse.ArgumentTypeError(f"expected START:END seconds, got {text!r}")
    try:
        return float(start), float(end)
    except ValueError:
        raise argparse.ArgumentTypeError(f"expected START:END seconds, got {text!r}") from None


def main(argv: Sequence[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Render a reel scene to mp4.")
    ap.add_argument("scene", help="scene HTML file")
    ap.add_argument("-o", "--out", default="out.mp4")
    ap.add_argument("--cfg", help="timing file (default: cfg.json next to the scene)")
    ap.add_argument("--audio", help="soundtrack (default: mix.wav next to the scene if up to date, else vo.wav)")
    ap.add_argument("--stills", help="comma-separated times; saves PNGs instead of a video")
    ap.add_argument("--webgl", action="store_true", help="enable WebGL (Three.js scenes)")
    ap.add_argument("--fps", type=int, default=FPS)
    ap.add_argument("--root", help="folder to serve (default: the scene's folder)")
    ap.add_argument("--span", type=parse_span, help="render only START:END seconds, e.g. 3:7.5")
    ap.add_argument("--workers", type=int, default=WORKERS,
                    help=f"browser pages drawing frames in parallel (default: {WORKERS})")
    a = ap.parse_args(argv)
    render(a.scene, a.out, cfg=a.cfg, audio=a.audio, webgl=a.webgl, fps=a.fps, root=a.root,
           workers=a.workers,
           span=a.span,
           stills=[float(x) for x in a.stills.split(",")] if a.stills else None)


if __name__ == "__main__":
    main()
