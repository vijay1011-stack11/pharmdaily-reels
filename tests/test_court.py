"""Pharm Court builder and the Metformin on Trial episode, with a fake Kokoro (no model needed)."""
import json
import shutil
from types import SimpleNamespace

import pytest

from conftest import ROOT
from core import mix, srt
from core.script import load
from formats.court import build
from reels import check, cli

EPISODE = ROOT / "formats/court/episodes/metformin-on-trial"


def script(**extra):
    lines = [[0, "Hook line."], [1, "Exhibit one."], [1, "More here."], [2, "Plain scene."], [3, "Verdict."]]
    fields = {"VOICE": "am_fenrir", "SPEED": 1.0, "LINES": lines, "SLAM_SCENES": [1, 3]}
    return SimpleNamespace(**{**fields, **{k.upper(): v for k, v in extra.items()}})


def first_word(cfg, scene):
    return min(c[0] for c in cfg["CAP"] if c[3] == scene)


def test_court_is_a_listed_format():
    assert "court" in cli.formats()
    assert cli.title("court") == "Pharm Court"
    assert cli.resolve("court", "metformin-on-trial") == EPISODE


def test_one_gavel_strike_per_slam_scene_just_before_its_first_word(fake_kokoro, tmp_path):
    cfg = build.build_voice(script(), tmp_path)
    assert len(cfg["SLAMS"]) == 2
    for slam, scene in zip(cfg["SLAMS"], [1, 3], strict=True):
        assert first_word(cfg, scene) - slam == pytest.approx(build.DEFAULTS["SLAM_LEAD"], abs=0.01)


def test_slam_scenes_cut_earlier_so_the_arm_is_seen_rising(fake_kokoro, tmp_path):
    cfg = build.build_voice(script(), tmp_path)
    cuts = cfg["CUTS"]
    assert len(cuts) == 4 + 1 and cuts[0] == 0 and cuts[-1] == cfg["T"]
    assert first_word(cfg, 1) - cuts[1] == pytest.approx(build.DEFAULTS["SLAM_CUT_LEAD"], abs=0.01)
    assert first_word(cfg, 2) - cuts[2] == pytest.approx(build.DEFAULTS["CUT_LEAD"], abs=0.01)


def test_slam_scenes_get_extra_room(fake_kokoro, tmp_path):
    with_slam = build.build_voice(script(), tmp_path)
    without = build.build_voice(script(slam_scenes=[]), tmp_path)
    assert with_slam["T"] - without["T"] == pytest.approx(2 * build.DEFAULTS["SLAM_GAP"], abs=0.01)
    assert without["SLAMS"] == []


def test_captions_are_one_word_each_with_custom_display(fake_kokoro, tmp_path):
    s = script()
    s.LINES = [[0, "Put [S G L T two|SGLT2] first."]]
    cfg = build.build_voice(s, tmp_path)
    assert [c[2] for c in cfg["CAP"]] == ["Put", "SGLT2", "first"]


def test_main_needs_the_format_node_modules(monkeypatch, tmp_path):
    monkeypatch.setattr(build, "FORMAT_DIR", tmp_path)
    with pytest.raises(SystemExit, match="npm install"):
        build.main([str(EPISODE), "--voice-only"])


# --- the real episode -------------------------------------------------------------------

def test_episode_passes_check():
    assert check.check(EPISODE) == []


def test_episode_builds_seven_scenes_and_five_strikes(fake_kokoro, tmp_path):
    cfg = build.build_voice(load(EPISODE), tmp_path)
    assert len(cfg["CUTS"]) == 7 + 1                   # the scene unpacks exactly eight cut times
    assert len(cfg["SLAMS"]) == 5                       # four exhibits and the verdict
    words = {c[2].lower() for c in cfg["CAP"]}
    assert {"exhibit", "first", "drops", "guilty", "not", "just", "comment", "follow", "trial"} <= words


def test_episode_gavel_cues_land_on_the_strikes(fake_kokoro, tmp_path):
    s = load(EPISODE)
    cfg = build.build_voice(s, tmp_path)
    times = sorted(t for cue in s.MIX["cues"] for t in mix.cue_times(cue, cfg))
    assert times[:5] == cfg["SLAMS"] and times[5] == pytest.approx(cfg["SLAMS"][4] + 0.3)


def test_episode_exports_subtitles(fake_kokoro, tmp_path):
    cfg = build.build_voice(load(EPISODE), tmp_path)
    cues = srt.cues(json.loads((tmp_path / "cfg.json").read_text(encoding="utf-8")))
    assert cues and cues[0][2].startswith("Metformin") and cues[-1][1] <= cfg["T"]


@pytest.mark.browser
def test_episode_scene_and_cover_draw(fake_kokoro, tmp_path):
    pytest.importorskip("playwright")
    if not (build.FORMAT_DIR / "node_modules" / "three").exists():
        pytest.skip("formats/court/node_modules not installed (cd formats/court && npm install)")
    from PIL import Image

    from core.cover import cover
    from core.render import render
    ep = build.FORMAT_DIR / "episodes" / "_test"      # inside the format, so ../../node_modules resolves
    shutil.copytree(EPISODE, ep)
    try:
        cfg = build.build_voice(load(ep), ep)
        times = [round(a + 1.0, 2) for a in cfg["CUTS"][:-1]]
        render(ep / "scene.html", ep / "x.mp4", stills=times, **build.RENDER_OPTS)
        for t in times:
            img = Image.open(ep / f"still_{t}.png").convert("L")
            assert max(img.getextrema()) - min(img.getextrema()) > 100
        cover(ep, load(ep).COVER, **build.RENDER_OPTS)
        assert Image.open(ep / "cover.png").size == (1080, 1920)
    finally:
        shutil.rmtree(ep)
