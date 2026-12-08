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
from types import SimpleNamespace

import yaml

from core.captions import Chunk

SEP = " / "
_CHUNK = re.compile(r"^\[([^|\]]+)\|([^\]]+)\]$")


def load(folder: Path) -> SimpleNamespace:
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


def phrase_lines(lines: list, keep: tuple[str, ...] = ()) -> list:
    """Scenes of sentence strings -> scenes of chunk lists. Markers in `keep` pass through,
    and sentences that are already chunk lists (from script.py) are left alone."""
    return [[s if not isinstance(s, str) or s in keep else sentence(s) for s in scene]
            for scene in lines]
