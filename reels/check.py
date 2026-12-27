"""Validate episodes without rendering: no voice model, browser or ffmpeg needed.

    python -m reels check                     every episode
    python -m reels check dotd                one format
    python -m reels check dotd vancomycin     one episode

For each episode it checks that
- script.yaml loads and its [spoken|display] syntax is well formed. The parsers are
  forgiving, so a typo there would otherwise be spoken and captioned as it is written;
- scene.html defines render(t) or renderAt(t), which core/render.py needs;
- every id in the cover's `hide` list exists in the scene (core/cover.py ignores unknown ids,
  so a typo leaves the captions on the cover);
- the optional `mix:` block names known sounds and well-formed cue times (core/mix.py).

The scene is read as text, not run: an id built from pieces in JavaScript isn't seen.
Exits with status 1 if any episode has a problem.
"""
from __future__ import annotations

import re
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from core import mix
from core.script import load, phrase_problems, word_problems

_ASSIGNED = re.compile(r"\bwindow\.(?:render|renderAt)\s*=(?![=>])")
# a top-level function is a global too, but not inside <script type="module">
_DECLARED = re.compile(r"^(?:async\s+)?function\s+(?:render|renderAt)\s*\(", re.M)
_JS_IDS = (
    re.compile(r"\.id\s*=\s*(['\"`])([\w-]+)\1"),                           # el.id = 'cd'
    re.compile(r"setAttribute\(\s*['\"]id['\"]\s*,\s*(['\"`])([\w-]+)\1"),   # setAttribute('id', 'cd')
    re.compile(r"\bid\s*=\s*\\?(['\"])([\w-]+)\\?\1"),                       # innerHTML = '<div id="cd">'
)


class Scene(HTMLParser):
    """The ids a scene.html contains, and whether it defines a render function."""

    def __init__(self, html: str):
        super().__init__()
        self.ids: set[str] = set()
        self.has_render = False
        self._script: str | None = None    # type of the <script> being read
        self._js = ""
        self.feed(html)
        self.close()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = dict(attrs)
        if el_id := a.get("id"):
            self.ids.add(el_id)
        if tag == "script":
            self._script, self._js = a.get("type") or "classic", ""

    def handle_data(self, data: str) -> None:
        if self._script is not None:
            self._js += data       # one script can arrive in several pieces

    def handle_endtag(self, tag: str) -> None:
        if tag != "script" or self._script is None:
            return
        js = re.sub(r"^\s*//.*$", "", self._js, flags=re.M)    # commented-out lines don't count
        for pattern in _JS_IDS:
            self.ids.update(m[2] for m in pattern.finditer(js))
        if _ASSIGNED.search(js) or (self._script != "module" and _DECLARED.search(js)):
            self.has_render = True
        self._script = None


def _is_chunk_list(sent: object) -> bool:
    """A sentence already split into (spoken, display) pairs, as a script.py can hold."""
    return (isinstance(sent, (list, tuple)) and bool(sent)
            and all(isinstance(c, (list, tuple)) and len(c) == 2 for c in sent))


def line_problems(lines: object) -> list[str]:
    """`lines:` as [scene number, "sentence"] pairs (word captions) or scenes of sentences (phrase captions)."""
    if not isinstance(lines, list):
        return ["lines: must be a list"]
    out = []
    for i, item in enumerate(lines):
        if not isinstance(item, (list, tuple)) or not item:
            out.append(f"lines, item {i}: expected a list, got {item!r}")
        elif isinstance(item[0], int):
            if len(item) == 2 and isinstance(item[1], str):
                out += [f"lines, item {i}: {p}" for p in word_problems(item[1])]
            else:
                out.append(f'lines, item {i}: expected [scene, "sentence"], got {item!r}')
        else:
            for j, sent in enumerate(item):
                where = f"scene {i}, sentence {j}"
                if isinstance(sent, str):
                    out += [f"{where}: {p}" for p in phrase_problems(sent)]
                elif not _is_chunk_list(sent):
                    out.append(f"{where}: expected text, got {sent!r} (missing quotes?)")
    return out


def segment_problems(segments: object) -> list[str]:
    """`segments:` of Guess the Drug: [id, [sentence, ...], pause]. A custom caption is a
    ["spoken", "shown"] pair with equal word counts; the [spoken|display] syntax isn't read here."""
    if not isinstance(segments, list):
        return ["segments: must be a list"]
    out = []
    for i, seg in enumerate(segments):
        if not (isinstance(seg, (list, tuple)) and len(seg) == 3 and isinstance(seg[1], (list, tuple))):
            out.append(f"segments, item {i}: expected [id, [sentences], pause], got {seg!r}")
            continue
        for j, sent in enumerate(seg[1]):
            where = f"segment {seg[0]}, sentence {j}"
            pair = [sent, sent] if isinstance(sent, str) else sent
            if not (isinstance(pair, (list, tuple)) and len(pair) == 2 and all(isinstance(x, str) for x in pair)):
                out.append(f'{where}: expected text or ["spoken", "shown"], got {sent!r}')
            elif not all(x.strip() for x in pair):
                out.append(f"{where}: empty sentence")
            elif any(c in x for x in pair for c in "[]|"):
                out.append(f'{where}: [spoken|display] does not work in segments, use ["spoken", "shown"]: {sent!r}')
            elif len(pair[0].split()) != len(pair[1].split()):
                out.append(f"{where}: spoken and shown need the same word count: {sent!r}")
    return out


def script_problems(script: Any) -> list[str]:
    if getattr(script, "LINES", None):
        return line_problems(script.LINES)
    if getattr(script, "SEGMENTS", None):
        return segment_problems(script.SEGMENTS)
    return ["script has no lines or segments"]


def cover_problems(spec: object, scene: Scene) -> list[str]:
    if not spec:
        return []      # a cover is optional
    if not isinstance(spec, dict):
        return [f"cover: expected settings like t: and title:, got {spec!r}"]
    hide = spec.get("hide") or []
    if not isinstance(hide, list):
        return [f"cover hide: must be a list, e.g. [{hide}]"]
    return [f"cover hide: no element with id '{i}' in scene.html" for i in hide if i not in scene.ids]


def check(folder: str | Path) -> list[str]:
    """Everything wrong with one episode folder; empty if it is fine."""
    folder = Path(folder)
    out = []
    script = None
    try:
        script = load(folder)
    except Exception as e:     # bad YAML, no script, or a script.py that raises
        out.append(f"script does not load: {e}")
    if script is not None:
        out += script_problems(script)
        if getattr(script, "MIX", None) is not None:
            out += mix.problems(script.MIX)

    path = folder / "scene.html"
    if not path.exists():
        return [*out, "scene.html is missing"]
    scene = Scene(path.read_text(encoding="utf-8"))
    if not scene.has_render:
        out.append("scene.html must define window.render(t) or window.renderAt(t)")
    if script is not None:
        out += cover_problems(getattr(script, "COVER", None), scene)
    return out


def main(jobs: list[tuple[str, Path]]) -> int:
    """Check (format, episode folder) pairs, print a report, return the exit status."""
    bad = 0
    for fmt, folder in jobs:
        problems = check(folder)
        bad += bool(problems)
        print(f"{'FAIL' if problems else 'ok  '}  {fmt}/{folder.name}")
        for p in problems:
            print(f"      - {p}")
    print(f"{bad} of {len(jobs)} episodes have problems" if bad else f"{len(jobs)} checked, all good")
    return 1 if bad else 0
