"""One command for every reel format.

    python -m reels list                              formats and their episodes
    python -m reels build dotd vancomycin             -> formats/dotd/episodes/vancomycin/vancomycin.mp4
    python -m reels build dotd vancomycin --stills 3,9,20
    python -m reels build gtd atropine --voice-only
    python -m reels build --all --voice-only          every episode (quick check, no video)
    python -m reels new dotd amlodipine --from atorvastatin
    python -m reels cover dotd vancomycin             -> cover.png + cover_grid.png (spec in script.yaml)
    python -m reels cover --all
    python -m reels srt dotd vancomycin               -> vancomycin.srt (captions for Instagram upload)
    python -m reels timing dotd vancomycin            -> timing.png (waveform, silences, caption boundaries)
    python -m reels check                             validate every episode without rendering (or: check dotd gtn)
    python -m reels doctor                            check ffmpeg, Chromium, Kokoro model, Blocky node_modules

An episode can be given by name (looked up in formats/<format>/episodes/) or as a path.
Everything after the episode is passed to that format's builder unchanged.
"""
from __future__ import annotations

import argparse
import importlib
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FORMATS = ROOT / "formats"


def formats() -> list[str]:
    return sorted(p.parent.name for p in FORMATS.glob("*/build.py"))


def title(fmt: str) -> str:
    """First line of the builder's docstring, up to the colon: 'Drug of the Day'."""
    doc = (importlib.import_module(f"formats.{fmt}.build").__doc__ or fmt).strip()
    return doc.splitlines()[0].split(":")[0].strip()


def episodes(fmt: str) -> list[Path]:
    return sorted(p for p in (FORMATS / fmt / "episodes").glob("*") if p.is_dir())


def resolve(fmt: str, episode: str) -> Path:
    if fmt not in formats():
        raise SystemExit(f"unknown format '{fmt}'. Choose from: {', '.join(formats())}")
    p = Path(episode)
    if p.is_dir():
        return p.resolve()
    p = FORMATS / fmt / "episodes" / episode
    if p.is_dir():
        return p
    names = ", ".join(e.name for e in episodes(fmt)) or "none yet"
    raise SystemExit(f"no episode '{episode}' in {fmt}. Episodes: {names}")


def run(fmt: str, folder: Path, extra: list[str]) -> None:
    importlib.import_module(f"formats.{fmt}.build").main([str(folder), *extra])


def cmd_list(a: argparse.Namespace) -> None:
    for fmt in formats():
        print(f"{fmt:8} {title(fmt)}")
        for e in episodes(fmt):
            print(f"         - {e.name}")


def cmd_build(a: argparse.Namespace, extra: list[str]) -> None:
    if a.all:
        if a.format or a.episode:
            raise SystemExit("--all builds every episode; leave out format and episode")
        jobs = [(f, e) for f in formats() for e in episodes(f)]
    elif a.format and a.episode:
        jobs = [(a.format, resolve(a.format, a.episode))]
    elif a.format:
        if a.format not in formats():
            raise SystemExit(f"unknown format '{a.format}'. Choose from: {', '.join(formats())}")
        jobs = [(a.format, e) for e in episodes(a.format)]
    else:
        raise SystemExit("usage: python -m reels build <format> [<episode>] [builder options]  (or --all)")
    failed = []
    for fmt, folder in jobs:
        print(f"== {fmt}/{folder.name}", flush=True)
        t = time.time()
        try:
            run(fmt, folder, extra)
        except (Exception, SystemExit) as e:  # keep going with --all, report at the end
            if len(jobs) == 1:
                raise
            failed.append(f"{fmt}/{folder.name}: {e}")
            continue
        print(f"   done in {time.time() - t:.0f} s")
    if failed:
        raise SystemExit("failed:\n  " + "\n  ".join(failed))


def cmd_new(a: argparse.Namespace) -> None:
    src = resolve(a.format, a.source) if a.source else next(iter(episodes(a.format)), None)
    if src is None:
        raise SystemExit(f"{a.format} has no episode to copy from")
    dst = FORMATS / a.format / "episodes" / a.name
    if dst.exists():
        raise SystemExit(f"{dst.relative_to(ROOT)} already exists")
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns(
        "*.mp4", "*.wav", "*.png", "cfg.json", "__pycache__"))
    print(f"created {dst.relative_to(ROOT)} from {src.name}")
    print(f"next: edit script.yaml (and scene.html), then: python -m reels build {a.format} {a.name} --stills 2,8")


def cmd_cover(a: argparse.Namespace) -> None:
    from core.cover import cover
    from core.script import load

    if a.all:
        jobs = [(f, e) for f in formats() for e in episodes(f)]
    elif a.format and a.episode:
        jobs = [(a.format, resolve(a.format, a.episode))]
    else:
        raise SystemExit("usage: python -m reels cover <format> <episode>  (or --all)")
    for fmt, folder in jobs:
        spec = getattr(load(folder), "COVER", None)
        if not spec:
            print(f"-- {fmt}/{folder.name}: no cover: block in script.yaml, skipped")
            continue
        if not (folder / "cfg.json").exists():   # the frame needs voice timings
            run(fmt, folder, ["--voice-only"])
        opts = getattr(importlib.import_module(f"formats.{fmt}.build"), "RENDER_OPTS", {})
        cover(folder, spec, a.out if len(jobs) == 1 else None, **opts)


def cmd_srt(a: argparse.Namespace) -> None:
    from core.srt import export

    folder = resolve(a.format, a.episode)
    if not (folder / "cfg.json").exists():   # captions need voice timings
        run(a.format, folder, ["--voice-only"])
    export(folder, a.out)


def cmd_timing(a: argparse.Namespace) -> None:
    from core.timing import export

    folder = resolve(a.format, a.episode)
    if not ((folder / "cfg.json").exists() and (folder / "vo.wav").exists()):   # needs the voice track
        run(a.format, folder, ["--voice-only"])
    export(folder, a.out)


def cmd_check(a: argparse.Namespace) -> int:
    from reels import check

    if a.format and a.episode:
        jobs = [(a.format, resolve(a.format, a.episode))]
    elif a.format and a.format not in formats():
        raise SystemExit(f"unknown format '{a.format}'. Choose from: {', '.join(formats())}")
    else:
        jobs = [(f, e) for f in ([a.format] if a.format else formats()) for e in episodes(f)]
    return check.main(jobs)


def main(argv: list[str] | None = None) -> int | None:
    ap = argparse.ArgumentParser(prog="python -m reels", description="Build PharmDaily reels.",
                                 epilog="Builder options for build: -o OUT, --voice-only, --stills T1,T2,...")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="show formats and episodes")
    b = sub.add_parser("build", help="build one episode, a whole format, or --all")
    b.add_argument("format", nargs="?")
    b.add_argument("episode", nargs="?")
    b.add_argument("--all", action="store_true", help="every episode of every format")
    n = sub.add_parser("new", help="start a new episode by copying an existing one")
    n.add_argument("format")
    n.add_argument("name")
    n.add_argument("--from", dest="source", help="episode to copy (default: the first one)")

    c = sub.add_parser("cover", help="draw the cover image for an episode, or --all")
    c.add_argument("format", nargs="?")
    c.add_argument("episode", nargs="?")
    c.add_argument("--all", action="store_true")
    c.add_argument("-o", "--out", help="output png (default: <episode>/cover.png)")
    s = sub.add_parser("srt", help="export an episode's captions as an .srt subtitle file")
    s.add_argument("format")
    s.add_argument("episode")
    s.add_argument("-o", "--out", help="output .srt (default: <episode>/<episode>.srt)")
    m = sub.add_parser("timing", help="plot the voice waveform with detected silences and caption boundaries")
    m.add_argument("format")
    m.add_argument("episode")
    m.add_argument("-o", "--out", help="output png (default: <episode>/timing.png)")
    k = sub.add_parser("check", help="validate episodes without rendering (default: all of them)")
    k.add_argument("format", nargs="?")
    k.add_argument("episode", nargs="?")
    sub.add_parser("doctor", help="check ffmpeg, Chromium, the Kokoro model and Blocky's node_modules")

    a, extra = ap.parse_known_args(argv)
    if a.cmd == "build":
        cmd_build(a, extra)
    elif extra:
        ap.error(f"unrecognized arguments: {' '.join(extra)}")
    elif a.cmd == "list":
        cmd_list(a)
    elif a.cmd == "cover":
        cmd_cover(a)
    elif a.cmd == "srt":
        cmd_srt(a)
    elif a.cmd == "timing":
        cmd_timing(a)
    elif a.cmd == "check":
        return cmd_check(a)
    elif a.cmd == "doctor":
        from reels import doctor
        return doctor.main()
    else:
        cmd_new(a)
    return None


if __name__ == "__main__":
    sys.exit(main())
