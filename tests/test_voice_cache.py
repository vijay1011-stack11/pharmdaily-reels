import numpy as np
import pytest

from conftest import hush, tone
from core import voice as voice_mod
from core import voice_cache
from core.voice import Voice


class FakeEngine:
    """Phonemes are the lower-cased text; every create() call is recorded."""
    def __init__(self):
        self.tokenizer = self
        self.calls = []

    def phonemize(self, text, lang):
        return text.lower()

    def create(self, phonemes, voice, speed, lang, is_phonemes):
        self.calls.append(phonemes)
        return np.concatenate([hush(0.2), tone(0.01 * len(phonemes)), hush(0.2)]), voice_mod.SR


@pytest.fixture
def engine(tmp_path, monkeypatch):
    fake = FakeEngine()
    monkeypatch.setattr(voice_mod, "_engine", fake)
    monkeypatch.setenv("REELS_VOICE_CACHE", str(tmp_path / "cache"))
    return fake


def test_second_build_reuses_identical_audio(engine):
    first = Voice("af_heart", 1.1).say("Hello there.")
    again = Voice("af_heart", 1.1).say("Hello there.")     # new Voice = new process
    assert len(engine.calls) == 1
    assert again.text == "Hello there."
    assert again.audio.dtype == first.audio.dtype
    np.testing.assert_array_equal(again.audio, first.audio)


def test_only_the_edited_line_is_synthesised_again(engine):
    for line in ("One.", "Two.", "Three."):
        Voice("af_heart").say(line)
    engine.calls.clear()
    for line in ("One.", "Two, edited.", "Three."):
        Voice("af_heart").say(line)
    assert engine.calls == ["two, edited."]


@pytest.mark.parametrize("other", [Voice("am_michael", 1.1), Voice("af_heart", 1.2)], ids=["voice", "speed"])
def test_voice_and_speed_are_part_of_the_key(engine, other):
    Voice("af_heart", 1.1).say("Hello.")
    other.say("Hello.")
    assert len(engine.calls) == 2


def test_integer_and_float_speed_share_a_clip(engine):
    Voice("af_heart", 1).say("Hello.")
    Voice("af_heart", 1.0).say("Hello.")
    assert len(engine.calls) == 1


def test_changed_override_only_affects_lines_with_that_word(engine):
    lines = ("Alpha is first.", "Beta is second.")
    for line in lines:
        Voice("af_heart", overrides={"alpha": "A1"}).say(line)
    engine.calls.clear()
    for line in lines:
        Voice("af_heart", overrides={"alpha": "A2"}).say(line)
    assert engine.calls == ["A2 is first."]


def test_preroll_is_applied_after_the_cache(engine):
    short = Voice("af_heart").say("Hello.")
    longer = Voice("af_heart", preroll=120).say("Hello.")
    assert len(engine.calls) == 1
    assert len(longer.audio) - len(short.audio) == 120


def test_new_model_file_is_a_miss(engine, tmp_path, monkeypatch):
    model = tmp_path / "model.onnx"
    model.write_bytes(b"old")
    monkeypatch.setattr(voice_mod, "MODEL", str(model))
    Voice("af_heart").say("Hello.")
    model.write_bytes(b"newer")
    Voice("af_heart").say("Hello.")
    assert len(engine.calls) == 2


@pytest.mark.parametrize("junk", [b"", b"not a numpy file", None], ids=["empty", "junk", "truncated"])
def test_damaged_file_is_generated_again(engine, junk):
    good = Voice("af_heart").say("Hello.")
    (f,) = voice_cache.folder().glob("*")
    f.write_bytes(f.read_bytes()[:500] if junk is None else junk)
    again = Voice("af_heart").say("Hello.")
    assert len(engine.calls) == 2
    np.testing.assert_array_equal(again.audio, good.audio)
    Voice("af_heart").say("Hello.")                        # and the repaired file is used
    assert len(engine.calls) == 2


def test_unwritable_cache_does_not_fail_the_build(engine, tmp_path, monkeypatch, capsys):
    (tmp_path / "file").write_text("x")
    monkeypatch.setenv("REELS_VOICE_CACHE", str(tmp_path / "file"))
    assert Voice("af_heart").say("Hello.").duration > 0
    assert "not saved" in capsys.readouterr().out


def test_failed_write_leaves_nothing_behind(engine, monkeypatch):
    def full_disk(*a, **k):
        raise OSError("disk full")
    monkeypatch.setattr(voice_cache.np, "save", full_disk)
    assert Voice("af_heart").say("Hello.").duration > 0
    assert list(voice_cache.folder().iterdir()) == []


@pytest.mark.parametrize("value", ["off", "OFF", "0"])
def test_cache_can_be_switched_off(engine, monkeypatch, value):
    monkeypatch.setenv("REELS_VOICE_CACHE", value)
    Voice("af_heart").say("Hello.")
    Voice("af_heart").say("Hello.")
    assert voice_cache.folder() is None
    assert len(engine.calls) == 2


def test_default_folder_is_in_the_repo(monkeypatch):
    monkeypatch.delenv("REELS_VOICE_CACHE", raising=False)
    assert voice_cache.folder() == voice_cache.DEFAULT_DIR


def test_rebuilding_a_real_episode_synthesises_nothing(engine, tmp_path):
    from conftest import ROOT
    from core.script import load
    from formats.dotd.build import build_voice
    src = ROOT / "formats/dotd/episodes/vancomycin"
    cfg = build_voice(load(src), tmp_path)
    first = (tmp_path / "vo.wav").read_bytes()
    assert engine.calls
    engine.calls.clear()
    assert build_voice(load(src), tmp_path) == cfg
    assert engine.calls == []
    assert (tmp_path / "vo.wav").read_bytes() == first
