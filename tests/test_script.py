from pathlib import Path

import pytest

from conftest import ROOT
from core.script import load, phrase_lines, sentence

EPISODES = sorted(p.parent for p in (ROOT / "formats").glob("*/episodes/*/script.yaml"))


def test_sentence_plain_chunks():
    assert sentence("Two patients. / Two painkillers.") == [
        ("Two patients.", "Two patients."), ("Two painkillers.", "Two painkillers.")]


def test_sentence_custom_caption_chunk():
    assert sentence("Which antibiotic is / [unsafe in pregnancy?|*unsafe* in pregnancy?]") == [
        ("Which antibiotic is", "Which antibiotic is"),
        ("unsafe in pregnancy?", "*unsafe* in pregnancy?")]


def test_sentence_single_chunk():
    assert sentence("Hello.") == [("Hello.", "Hello.")]


def test_phrase_lines_keeps_markers_and_existing_chunk_lists():
    ready = [("a", "a")]
    out = phrase_lines([["x / y", "COUNTDOWN", ready]], keep=("COUNTDOWN",))
    assert out == [[[("x", "x"), ("y", "y")], "COUNTDOWN", ready]]


def test_load_yaml_upper_cases_keys(tmp_path):
    (tmp_path / "script.yaml").write_text('voice: af_heart\nspeed: 1.1\nph: {statin: "stˈætɪn"}\n')
    s = load(tmp_path)
    assert (s.VOICE, s.SPEED, s.PH) == ("af_heart", 1.1, {"statin": "stˈætɪn"})


def test_load_falls_back_to_script_py(tmp_path):
    (tmp_path / "script.py").write_text('VOICE = "am_michael"\nLINES = [[("a", "a")]]\n')
    s = load(tmp_path)
    assert s.VOICE == "am_michael" and s.LINES == [[("a", "a")]]


def test_load_prefers_yaml_over_py(tmp_path):
    (tmp_path / "script.yaml").write_text("voice: yaml\n")
    (tmp_path / "script.py").write_text('VOICE = "py"\n')
    assert load(tmp_path).VOICE == "yaml"


def test_load_missing_script_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        load(tmp_path)


# --- every real episode ---------------------------------------------------------------

def test_there_are_episodes():
    assert len(EPISODES) >= 9


@pytest.mark.parametrize("folder", EPISODES, ids=lambda p: f"{p.parts[-3]}/{p.name}")
def test_episode_script_is_valid(folder: Path):
    s = load(folder)
    assert isinstance(s.VOICE, str) and s.VOICE
    lines = getattr(s, "LINES", None) or getattr(s, "SEGMENTS", None)
    assert lines, "script has no lines or segments"
    if folder.parts[-3] in ("dotd", "qa", "split"):
        for scene in phrase_lines(s.LINES, keep=("COUNTDOWN",)):
            for sent in scene:
                assert sent == "COUNTDOWN" or all(a and b for a, b in sent)
    assert (folder / "scene.html").exists()


@pytest.mark.parametrize("folder", EPISODES, ids=lambda p: f"{p.parts[-3]}/{p.name}")
def test_episode_has_cover_spec(folder: Path):
    c = load(folder).COVER
    assert "call" in c or "t" in c
