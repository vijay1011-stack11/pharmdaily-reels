"""Drug of the Day builder: pacing overrides and real episodes, with a fake Kokoro (no model needed)."""
from types import SimpleNamespace

import numpy as np
import pytest

from conftest import ROOT, hush, tone
from core import mix
from core import voice as voice_mod
from core.script import load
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


# --- real episodes ----------------------------------------------------------------------

EPISODES = sorted(p for p in (ROOT / "formats/dotd/episodes").iterdir() if p.is_dir())
METRO = ROOT / "formats/dotd/episodes/metronidazole"


def test_metronidazole_scenes_and_captions(engine, tmp_path):
    cfg = build.build_voice(load(METRO), tmp_path)
    per_scene = [sum(1 for c in cfg["CAP"] if c[3] == si) for si in range(len(cfg["SC"]))]
    assert per_scene == [7, 2, 5, 9, 10, 8]      # scene.html reads captions by index within each scene


def test_metronidazole_pauses_follow_its_tail_list(engine, tmp_path):
    s = load(METRO)
    cfg = build.build_voice(s, tmp_path)
    ends = [max(c[1] for c in cfg["CAP"] if c[3] == si) - s.CAP_HOLD for si in range(len(cfg["SC"]))]
    pauses = [round(end - last, 3) for (_, end), last in zip(cfg["SC"], ends, strict=True)]
    assert pauses == [*s.TAIL, s.END_HOLD]


@pytest.mark.parametrize("folder", [e for e in EPISODES if getattr(load(e), "MIX", None)], ids=lambda p: p.name)
def test_every_mix_cue_lands_inside_the_reel(engine, tmp_path, folder):
    s = load(folder)
    cfg = build.build_voice(s, tmp_path)
    times = [t for cue in s.MIX["cues"] for t in mix.cue_times(cue, cfg)]
    assert times and all(0 <= t < cfg["T"] for t in times)
    if "music" in s.MIX:
        assert 0 <= mix.resolve(s.MIX["music"].get("from", 0), cfg) < cfg["T"]


@pytest.mark.browser
def test_metronidazole_scene_and_cover_draw(engine, tmp_path):
    pytest.importorskip("playwright")
    import shutil

    from PIL import Image

    from core.cover import cover
    from core.render import render
    ep = tmp_path / "metronidazole"
    shutil.copytree(METRO, ep)
    cfg = build.build_voice(load(ep), ep)
    times = [round((a + b) / 2, 2) for a, b in cfg["SC"]]
    render(ep / "scene.html", ep / "x.mp4", stills=times)
    for t in times:                                  # every scene paints something, not a blank page
        img = Image.open(ep / f"still_{t}.png").convert("L")
        assert img.size == (1080, 1920) and max(img.getextrema()) - min(img.getextrema()) > 100
    cover(ep, load(ep).COVER)
    assert Image.open(ep / "cover_grid.png").size == (1080, 1440)
