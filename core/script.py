"""Episode scripts: load script.yaml (or a legacy script.py) into one object.

Every builder reads an episode the same way:

    from core.script import load
    script = load(folder)          # script.VOICE, script.SPEED, script.PH, script.LINES, ...

script.yaml
    Top-level keys are written in lower case and read back in upper case
    (speed -> script.SPEED), so builders work with either file type.

    Phrase-level sentences (DOTD, Q&A, Split) are one string, chunks split by " / ".
    A chunk written [spoken|display] is said one way and captioned another:

        - "Which antibiotic is / [unsafe in pregnancy?|*unsafe* in pregnancy?]"

    phrase_lines() turns those strings into the chunk lists core.captions expects.

script.py
    Still supported: if there is no script.yaml, script.py is imported as before.
"""
from __future__ import annotations

import importlib.util
import re
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import yaml

from core.captions import Chunk

SEP = " / "
_CHUNK = re.compile(r"^\[([^|\]]+)\|([^\]]+)\]$")
# stricter than the parsers, which quietly treat anything they don't recognise as plain text
_CUSTOM = re.compile(r"(?<!\S)\[([^\[\]|]+)\|([^\[\]|]+)\](?!\S)")


def load(folder: str | Path) -> SimpleNamespace | ModuleType:
    """Read an episode folder's script.yaml, falling back to script.py."""
    folder = Path(folder)
    y = folder / "script.yaml"
    if y.exists():
        data = yaml.safe_load(y.read_text(encoding="utf-8")) or {}
        return SimpleNamespace(**{k.upper(): v for k, v in data.items()})
    p = folder / "script.py"
    if not p.exists():
        raise FileNotFoundError(f"{folder} has no script.yaml or script.py")
    spec = importlib.util.spec_from_file_location("script", p)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot import {p}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def sentence(text: str) -> list[Chunk]:
    """"a / [b|*c*]" -> [("a", "a"), ("b", "*c*")]"""
    out = []
    for part in text.split(SEP):
        m = _CHUNK.match(part.strip())
        out.append((m[1], m[2]) if m else (part.strip(), part.strip()))
    return out


def phrase_lines(lines: list[list[Any]], keep: tuple[str, ...] = ()) -> list[list[Any]]:
    """Scenes of sentence strings -> scenes of chunk lists. Markers in `keep` pass through,
    and sentences that are already chunk lists (from script.py) are left alone."""
    return [[s if not isinstance(s, str) or s in keep else sentence(s) for s in scene]
            for scene in lines]


def _custom_problems(text: str) -> list[str]:
    """Problems with the [spoken|display] parts of `text`: anything the parsers would not
    read as a custom caption, so the brackets would be spoken and shown."""
    out = [f"empty side in {m[0]!r}" for m in _CUSTOM.finditer(text) if not (m[1].strip() and m[2].strip())]
    if re.search(r"[\[\]|]", _CUSTOM.sub("", text)):
        out.append(f"malformed [spoken|display] in {text!r}")
    return out


def phrase_problems(text: str) -> list[str]:
    """What is wrong with a phrase-level sentence ("a / [b|*c*]"); empty if it is well formed."""
    out = []
    for part in (p.strip() for p in text.split(SEP)):
        if not part:
            out.append(f"empty chunk in {text!r}")
        elif re.search(r"(^|\s)/|/(\s|$)", part):
            out.append(f"chunks must be separated by ' / ' (a space on both sides): {part!r}")
        elif _CUSTOM.search(part) and not _CUSTOM.fullmatch(part):
            out.append(f"[spoken|display] must be a whole chunk, set off by ' / ': {part!r}")
        else:
            out += _custom_problems(part)
    return out


def word_problems(line: str) -> list[str]:
    """The same for a word-level sentence, where [spoken|display] stands between words
    ("amides have [two eyes,|two i's]", read by core.captions.parse_words)."""
    return _custom_problems(line) if line.strip() else ["empty sentence"]
