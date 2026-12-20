import re

import pytest

from conftest import ROOT
from core import pronunciations
from core import voice as voice_mod
from core.script import load
from core.voice import Voice

EPISODES = sorted(p.parent for p in (ROOT / "formats").glob("*/episodes/*/script.yaml"))


class FakeEngine:
    """Phonemes = the text in lower case, like Kokoro's in that "ACE" is also inside "face"."""
    class tokenizer:
        @staticmethod
        def phonemize(text, lang):
            return text.lower()


@pytest.fixture
def words(monkeypatch):
    """Swap the shared dictionary for a small one, and Kokoro for a fake."""
    table = {"ACE": "A-C-E", "statin": "STAT", "paracetamol": "PARA"}
    monkeypatch.setattr(pronunciations, "shared", lambda: table)
    monkeypatch.setattr(voice_mod, "engine", FakeEngine)
    return table


# --- which words match ----------------------------------------------------------------

@pytest.mark.parametrize("text, word", [
    ("Meet Atorvastatin, a statin.", "atorvastatin"),
    ("Reye's syndrome,", "Reye's"),
    ("ACE inhibitors", "ACE"),
    ("penicillin-resistant", "penicillin"),
])
def test_says(text, word):
    assert pronunciations.says(text, word)


@pytest.mark.parametrize("text, word", [
    ("Meet Atorvastatin.", "statin"),       # only whole words
    ("statins", "statin"),
    ("an ace player", "ACE"),               # a capital makes it exact
    ("in your face", "ACE"),
])
def test_does_not_say(text, word):
    assert not pronunciations.says(text, word)


# --- in a voice -----------------------------------------------------------------------

def test_shared_words_apply_without_any_episode_overrides(words):
    assert Voice("v").phonemes("Paracetamol, or a statin?") == "PARA, or a STAT?"


def test_shared_word_leaves_the_same_sounds_inside_other_words_alone(words):
    assert Voice("v").phonemes("ACE in the face.") == "A-C-E in the face."


@pytest.mark.parametrize("key", ["paracetamol", "Paracetamol"])
def test_episode_override_wins(words, key):
    assert Voice("v", overrides={key: "MINE"}).phonemes("Paracetamol or statin") == "MINE or STAT"


def test_null_in_an_episode_keeps_kokoros_own(words):
    assert Voice("v", overrides={"paracetamol": None}).phonemes("Paracetamol or statin") == "paracetamol or STAT"


def test_weight_counts_the_shared_pronunciation(words):
    assert Voice("v").weight("paracetamol,") == len("PARA")


# --- the real dictionary --------------------------------------------------------------

def test_dictionary_loads_and_is_alphabetical():
    words = list(pronunciations.shared())
    assert words == sorted(words, key=str.lower)


def test_dictionary_has_no_repeated_words():
    """YAML silently keeps the last of two identical keys, so look at the text."""
    keys = re.findall(r"^([^#\s].*?):\s", pronunciations.PATH.read_text(encoding="utf-8"), re.M)
    assert len(keys) == len({k.lower() for k in keys}) == len(pronunciations.shared())


@pytest.mark.parametrize("text", ["statin:\n", "no: 'n'\n", "statin: ''\n", "statin: [a]\n"])
def test_bad_entries_are_refused(tmp_path, text):
    path = tmp_path / "p.yaml"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(ValueError, match="expected word"):
        pronunciations.read(path)


@pytest.mark.parametrize("folder", EPISODES, ids=lambda p: f"{p.parts[-3]}/{p.name}")
def test_episodes_do_not_repeat_the_dictionary(folder):
    shared = {w.lower(): ipa for w, ipa in pronunciations.shared().items()}
    own = getattr(load(folder), "PH", None) or {}
    assert [w for w, ipa in own.items() if shared.get(w.lower()) == ipa] == []
