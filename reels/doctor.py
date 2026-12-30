"""Check what a full build needs outside pip, and say how to fix whatever is missing.

    python -m reels doctor

Exits with status 1 if anything is missing, so it can gate a script or a CI step.
"""
from __future__ import annotations

import importlib.util
import shutil
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BLOCKY = ROOT / "formats" / "blocky"
BLOCKY_PACKAGES = ("three", "@fontsource/lilita-one")   # formats/blocky/package.json
COURT = ROOT / "formats" / "court"
COURT_PACKAGES = ("three", "@fontsource/lilita-one")    # formats/court/package.json
KOKORO_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases (model-files-v1.0)"


@dataclass
class Check:
    name: str
    ok: bool
    detail: str
    fix: str = ""
    needed_for: str = ""


def has_module(name: str) -> bool:
    return importlib.util.find_spec(name) is not None


def check_ffmpeg() -> Check:
    path = shutil.which("ffmpeg")
    if path:
        return Check("ffmpeg", True, path)
    return Check("ffmpeg", False, "not found on PATH",
                 "install it: sudo apt install ffmpeg (Linux), brew install ffmpeg (macOS), "
                 "or winget install ffmpeg (Windows)", "video and covers")


def chromium_path() -> str:
    """Where Playwright expects its Chromium; starts the Playwright driver, not the browser."""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        path: str = p.chromium.executable_path
        return path


def check_chromium() -> Check:
    need = "video, stills and covers"
    if not has_module("playwright"):
        return Check("Playwright Chromium", False, "the playwright package is not installed",
                     "pip install playwright && python -m playwright install chromium", need)
    try:
        path = chromium_path()
    except Exception as e:  # driver missing or broken install
        return Check("Playwright Chromium", False, f"playwright failed to start: {e}",
                     "pip install --force-reinstall playwright && python -m playwright install chromium", need)
    if path and Path(path).exists():
        return Check("Playwright Chromium", True, path)
    return Check("Playwright Chromium", False, f"browser not downloaded (expected {path})",
                 "python -m playwright install chromium", need)


def check_kokoro() -> Check:
    from core.voice import MODEL, VOICES
    need = "voice (vo.wav, cfg.json)"
    missing = [f for f in (MODEL, VOICES) if not Path(f).exists()]
    if missing:
        where = ", ".join(str(Path(f).resolve()) for f in missing)
        return Check("Kokoro model", False, f"missing {where}",
                     f"download kokoro-v1.0.onnx and voices-v1.0.bin from {KOKORO_URL} into "
                     f"{Path.cwd()}, or point KOKORO_MODEL / KOKORO_VOICES at them", need)
    if not has_module("kokoro_onnx"):
        return Check("Kokoro model", False, "model files found, but the kokoro-onnx package is not installed",
                     "pip install kokoro-onnx", need)
    return Check("Kokoro model", True, f"{Path(MODEL).resolve()}, {Path(VOICES).resolve()}")


def check_node_modules(name: str, folder: Path, packages: Sequence[str], needed_for: str) -> Check:
    """Are a format's npm packages installed in <folder>/node_modules?"""
    modules = folder / "node_modules"
    missing = [p for p in packages if not (modules / p).is_dir()]
    if not missing:
        return Check(name, True, str(modules))
    fix = f"cd {folder} && npm install"
    if not shutil.which("npm"):
        fix = "install Node.js (it includes npm), then: " + fix
    return Check(name, False, "missing " + ", ".join(missing), fix, needed_for)


def check_blocky() -> Check:
    return check_node_modules("Blocky node_modules", BLOCKY, BLOCKY_PACKAGES, "the blocky format")


def check_court() -> Check:
    return check_node_modules("Court node_modules", COURT, COURT_PACKAGES, "the court format")


CHECKS: list[Callable[[], Check]] = [check_ffmpeg, check_chromium, check_kokoro, check_blocky, check_court]


def run(checks: Sequence[Callable[[], Check]] | None = None) -> list[Check]:
    return [c() for c in (checks or CHECKS)]


def report(results: list[Check]) -> str:
    width = max(len(r.name) for r in results)
    lines = []
    for r in results:
        lines.append(f"{'ok  ' if r.ok else 'MISS'}  {r.name:{width}}  {r.detail}")
        if not r.ok:
            pad = " " * 6
            if r.needed_for:
                lines.append(f"{pad}needed for {r.needed_for}")
            lines.append(f"{pad}fix: {r.fix}")
    bad = sum(not r.ok for r in results)
    lines.append("all good" if not bad else f"{bad} of {len(results)} missing")
    return "\n".join(lines)


def main(checks: Sequence[Callable[[], Check]] | None = None) -> int:
    results = run(checks)
    print(report(results))
    return 0 if all(r.ok for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
