"""Drug of the Day builder: pacing overrides and real episodes, with a fake Kokoro (no model needed)."""
from types import SimpleNamespace

import numpy as np
import pytest

from conftest import hush, tone
from core import voice as voice_mod
from formats.dotd import build


class FakeEngine:
    """Phonemes are the lower-cased text; speech is 0.01 s of tone per phoneme character."""
    def __init__(self):
        self.tokenizer = self

    def phonemize(self, text, lang):
        return text.lower()

    def create(self, phonemes, voice, speed, lang, is_phonemes):
        return np.concatenate([hush(0.05), tone(0.01 * len(phonemes)), hush(0.05)]), voice_mod.SR


@pytest.fixture
def engine(tmp_path, monkeypatch):
    monkeypatch.setattr(voice_mod, "_engine", FakeEngine())
    monkeypatch.setenv("REELS_VOICE_CACHE", "off")


def script(**pacing):
    lines = [["One two."], ["Three four."], ["Five six."]]
    return SimpleNamespace(VOICE="af_heart", SPEED=1.0, LINES=lines, **{k.upper(): v for k, v in pacing.items()})


def gaps(cfg):
    """Time from the last caption of each scene (minus its hold) to the scene's end."""
    out = []
    for si, (_, end) in enumerate(cfg["SC"]):
        last = max(c[1] for c in cfg["CAP"] if c[3] == si) - build.TIMING["CAP_HOLD"]
        out.append(round(end - last, 3))
    return out


def test_tail_as_one_number_is_used_after_every_scene_but_the_last(engine, tmp_path):
    cfg = build.build_voice(script(tail=0.5, end_hold=2.0), tmp_path)
    assert gaps(cfg) == [0.5, 0.5, 2.0]


def test_tail_as_a_list_gives_each_scene_its_own_pause(engine, tmp_path):
    cfg = build.build_voice(script(tail=[0.35, 0.75, 9.9], end_hold=2.0), tmp_path)
    assert gaps(cfg) == [0.35, 0.75, 2.0]           # the last scene always uses end_hold


def test_tail_list_too_short_is_an_error(engine, tmp_path):
    with pytest.raises(ValueError, match="one per scene"):
        build.build_voice(script(tail=[0.3]), tmp_path)


def test_tail_helper():
    assert build.tail({"TAIL": 0.2}, 5) == 0.2
    assert build.tail({"TAIL": [0.1, 0.4]}, 1) == 0.4
