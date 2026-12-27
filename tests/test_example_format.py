"""The example format (formats/example) that CONTRIBUTING.md points new formats to.

Speech is replaced by synthetic tones, so this runs without Kokoro; the browser test
draws the real scene.html with the cfg.json the builder wrote."""
import json
import shutil
from itertools import pairwise

import numpy as np
import pytest

from conftest import ROOT, FakeVoice, hush, tone
from core.script import load
from core.voice import SR, Clip, Voice
from formats.example import build
from reels import check, cli

HELLO = ROOT / "formats/example/episodes/hello"


class FakeTTS(FakeVoice):
    """Stands in for core.voice.Voice: 0.15 s of tone per word, short gaps at commas."""
    def __init__(self, name, speed=1.0, overrides=None, preroll=0):
        self.name, self.speed = name, speed

    def say(self, text):
        parts = [np.concatenate([tone(0.15 * len(p.split())), hush(0.12)]) for p in text.split(",")]
        return Clip(text, np.concatenate(parts)[:-int(0.12 * SR)])

    write = staticmethod(Voice.write)


@pytest.fixture
def episode(tmp_path, monkeypatch):
    monkeypatch.setattr(build, "Voice", FakeTTS)
    dst = tmp_path / "hello"
    shutil.copytree(HELLO, dst)
    return dst


def test_example_is_a_listed_format():
    assert "example" in cli.formats()
    assert cli.title("example") == "Example"
    assert cli.resolve("example", "hello") == HELLO


def test_example_episode_passes_check():
    assert check.check(HELLO) == []


def test_build_voice_writes_cfg_and_wav(episode):
    sf = pytest.importorskip("soundfile")
    cfg = build.build_voice(load(episode), episode)
    assert json.loads((episode / "cfg.json").read_text(encoding="utf-8")) == cfg
    audio, sr = sf.read(episode / "vo.wav")
    assert sr == SR and abs(len(audio) / sr - cfg["T"]) < 0.01


def test_scenes_follow_each_other_and_end_at_t(episode):
    cfg = build.build_voice(load(episode), episode)
    sc = cfg["SC"]
    assert len(sc) == len(load(episode).LINES) == 3
    assert sc[0][0] == 0
    assert all(a[1] == b[0] for a, b in pairwise(sc))
    assert sc[-1][1] == cfg["T"]


def test_one_caption_per_chunk_inside_its_scene(episode):
    cfg = build.build_voice(load(episode), episode)
    shown = [c[2] for c in cfg["CAP"]]
    assert shown == ["This is the", "*example* format.",
                     "Each chunk", "becomes *one caption.*",
                     "Scenes change", "between *lists.*",
                     "Copy this folder", "to start *your own.*"]
    for start, end, _, si in cfg["CAP"]:
        a, b = cfg["SC"][si]
        assert a <= start < end <= b
    starts = [c[0] for c in cfg["CAP"]]
    assert starts == sorted(starts)


def test_main_voice_only_skips_the_render(episode, monkeypatch):
    monkeypatch.setattr(build, "render", lambda *a, **k: pytest.fail("rendered with --voice-only"))
    build.main([str(episode), "--voice-only"])
    assert (episode / "cfg.json").exists() and (episode / "vo.wav").exists()


def test_main_passes_stills_and_output_to_render(episode, monkeypatch):
    calls = []
    monkeypatch.setattr(build, "render", lambda scene, out, **k: calls.append((scene, out, k)))
    build.main([str(episode), "--stills", "1,2.5", "-o", "x.mp4"])
    assert calls == [(episode / "scene.html", "x.mp4", {"stills": [1.0, 2.5]})]


def test_main_writes_mix_wav_before_rendering(episode, monkeypatch):
    pytest.importorskip("soundfile")
    script = episode / "script.yaml"
    script.write_text(script.read_text(encoding="utf-8") + "mix:\n  cues:\n    - {sound: pop, at: CAP.1.0}\n",
                      encoding="utf-8")
    seen = []
    monkeypatch.setattr(build, "render", lambda *a, **k: seen.append((episode / "mix.wav").exists()))
    build.main([str(episode)])
    assert seen == [True]


def test_main_skips_the_mix_for_stills_and_voice_only(episode, monkeypatch):
    script = episode / "script.yaml"
    script.write_text(script.read_text(encoding="utf-8") + "mix:\n  cues:\n    - {sound: pop, at: 0.5}\n",
                      encoding="utf-8")
    monkeypatch.setattr(build, "render", lambda *a, **k: None)
    build.main([str(episode), "--stills", "1"])
    build.main([str(episode), "--voice-only"])
    assert not (episode / "mix.wav").exists()


@pytest.mark.browser
def test_scene_draws_the_caption_for_t(episode):
    pw = pytest.importorskip("playwright.sync_api")
    cfg = build.build_voice(load(episode), episode)
    start, end, _, _ = cfg["CAP"][3]          # "becomes *one caption.*", scene 1
    with pw.sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except Exception as e:  # browser not installed
            pytest.skip(f"Chromium not available: {e}")
        page = browser.new_page(viewport={"width": 1080, "height": 1920})
        page.add_init_script(f"window.CFG={json.dumps(cfg)};window.__RENDER=true;")
        page.goto((episode / "scene.html").as_uri())
        page.evaluate(f"render({(start + end) / 2})")
        assert page.inner_html("#cap") == "becomes <em>one caption.</em>"
        assert page.text_content("#title") == "Captions"
        page.evaluate(f"render({cfg['T']})")     # after the last word: last scene, no caption
        assert page.text_content("#title") == "Your turn"
        assert page.eval_on_selector("#cap", "e => e.style.opacity") == "0"
        browser.close()
