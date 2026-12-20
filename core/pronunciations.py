"""Shared pronunciations: which IPA overrides from pronunciations.yaml apply to a text.

The matching rules are described at the top of pronunciations.yaml. A word is looked up in
the *text*, not in its phonemes: "ACE" sounds like the end of "face", so swapping sounds
alone would damage unrelated words once every episode shares one list.
"""
from __future__ import annotations

import re
from functools import cache
from pathlib import Path

import yaml

PATH = Path(__file__).with_name("pronunciations.yaml")


def read(path: Path) -> dict[str, str]:
    """Load a word -> IPA file, refusing entries that could not work."""
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    for word, ipa in data.items():
        # YAML reads an unquoted `no:` or `12:` as something other than text
        if not (isinstance(word, str) and isinstance(ipa, str) and word.strip() and ipa.strip()):
            raise ValueError(f'{path}: expected word: "IPA", got {word!r}: {ipa!r}')
    return data


@cache
def shared() -> dict[str, str]:
    """The pronunciations every episode starts from."""
    return read(PATH)


def says(text: str, word: str) -> bool:
    """Is `word` in `text` as a whole word? Case only matters if `word` has a capital."""
    flags = re.I if word == word.lower() else 0
    return re.search(rf"(?<!\w){re.escape(word)}(?!\w)", text, flags) is not None


def applicable(text: str, words: dict[str, str], episode: dict[str, str | None]) -> dict[str, str]:
    """The entries of `words` to use for `text`, minus those the episode sets itself."""
    own = {w.lower() for w in episode}
    return {w: ipa for w, ipa in words.items() if w.lower() not in own and says(text, w)}
