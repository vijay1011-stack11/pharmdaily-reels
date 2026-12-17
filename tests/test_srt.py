import json

import pytest

from core import srt
from reels import cli


def test_stamp_formats_hours_minutes_seconds_millis():
    assert srt.stamp(0) == "00:00:00,000"
    assert srt.stamp(75.5) == "00:01:15,500"
    assert srt.stamp(3723.0456) == "01:02:03,046"


def test_stamp_never_negative():
    assert srt.stamp(-0.01) == "00:00:00,000"


def test_clean_removes_markup_and_tags():
    assert srt.clean("Which antibiotic is *unsafe*<br>in pregnancy?") == "Which antibiotic is unsafe in pregnancy?"


def test_phrase_captions_become_one_cue_each():
    cfg = {"SC": [[0, 3]], "CAP": [[0.2, 1.1, "Which drug is", 0], [1.1, 2.4, "*unsafe* here?", 0]], "T": 3}
    assert srt.cues(cfg) == [(0.2, 1.1, "Which drug is"), (1.1, 2.4, "unsafe here?")]


def test_overlapping_cues_are_trimmed_to_the_next_start():
    cfg = {"CAP": [[0.0, 1.5, "one", 0], [1.0, 2.0, "two", 0]], "T": 2}
    assert srt.cues(cfg) == [(0.0, 1.0, "one"), (1.0, 2.0, "two")]


def test_empty_captions_are_dropped():
    cfg = {"CAP": [[0.0, 1.0, "**", 0], [1.0, 2.0, "two", 0]], "T": 2}
    assert srt.cues(cfg) == [(1.0, 2.0, "two")]


def test_word_captions_are_grouped_and_split_at_scene_change():
    cfg = {"CAP": [[0.0, 0.3, "Easy", 0], [0.3, 0.6, "trick", 0],
                   [1.0, 1.3, "amides", 1], [1.3, 1.6, "have", 1]],
           "CUTS": [0, 0.9, 2], "T": 2}
    assert srt.cues(cfg) == [(0.0, 0.6, "Easy trick"), (1.0, 1.6, "amides have")]


def test_word_captions_split_at_a_pause():
    cfg = {"CAP": [[0.0, 0.3, "one", 0], [0.3, 0.6, "two", 0], [1.5, 1.8, "three", 0]],
           "CUTS": [0, 2], "T": 2}
    assert [c[2] for c in srt.cues(cfg)] == ["one two", "three"]


def test_word_captions_split_when_too_long():
    words = [[i * 0.2, i * 0.2 + 0.2, "word", 0] for i in range(12)]
    cues = srt.cues({"CAP": words, "CUTS": [0, 3], "T": 3}, max_chars=20)
    assert all(len(text) <= 20 for _, _, text in cues)
    assert " ".join(c[2] for c in cues) == " ".join(["word"] * 12)


def test_gtd_words_group_by_sentence():
    cfg = {"T": 3, "segs": [], "cd": [],
           "words": [[0.1, 0.4, "Dry", 0, 0], [0.4, 0.7, "mouth.", 0, 0],
                     [0.8, 1.1, "Fast", 0, 1], [1.1, 1.4, "heart.", 0, 1]]}
    assert srt.cues(cfg) == [(0.1, 0.7, "Dry mouth."), (0.8, 1.4, "Fast heart.")]


def test_cfg_without_captions_is_an_error():
    with pytest.raises(ValueError, match="no captions"):
        srt.cues({"T": 1})


def test_to_srt_numbers_blocks_from_one():
    text = srt.to_srt([(0.0, 1.0, "a"), (1.0, 2.25, "b")])
    assert text == "1\n00:00:00,000 --> 00:00:01,000\na\n\n2\n00:00:01,000 --> 00:00:02,250\nb\n"


def test_export_needs_cfg(tmp_path):
    with pytest.raises(FileNotFoundError, match="voice-only"):
        srt.export(tmp_path)


def test_cli_srt_writes_file_next_to_episode(tmp_path, monkeypatch):
    ep = tmp_path / "formats/dotd/episodes/demo"
    ep.mkdir(parents=True)
    (tmp_path / "formats/dotd/build.py").write_text("")
    (ep / "cfg.json").write_text(json.dumps({"CAP": [[0.5, 1.5, "*Hello*", 0]], "T": 2}))
    monkeypatch.setattr(cli, "FORMATS", tmp_path / "formats")
    cli.main(["srt", "dotd", "demo"])
    assert (ep / "demo.srt").read_text() == "1\n00:00:00,500 --> 00:00:01,500\nHello\n"


def test_cli_srt_custom_output(tmp_path, monkeypatch):
    ep = tmp_path / "formats/dotd/episodes/demo"
    ep.mkdir(parents=True)
    (tmp_path / "formats/dotd/build.py").write_text("")
    (ep / "cfg.json").write_text(json.dumps({"CAP": [[0, 1, "x", 0]], "T": 1}))
    monkeypatch.setattr(cli, "FORMATS", tmp_path / "formats")
    out = tmp_path / "out.srt"
    cli.main(["srt", "dotd", "demo", "-o", str(out)])
    assert out.exists() and not (ep / "demo.srt").exists()


def test_cli_srt_builds_voice_when_cfg_missing(tmp_path, monkeypatch):
    ep = tmp_path / "formats/dotd/episodes/demo"
    ep.mkdir(parents=True)
    (tmp_path / "formats/dotd/build.py").write_text("")
    monkeypatch.setattr(cli, "FORMATS", tmp_path / "formats")
    calls = []

    def fake_run(fmt, folder, extra):
        calls.append((fmt, folder.name, extra))
        (folder / "cfg.json").write_text(json.dumps({"CAP": [[0, 1, "x", 0]], "T": 1}))

    monkeypatch.setattr(cli, "run", fake_run)
    cli.main(["srt", "dotd", "demo"])
    assert calls == [("dotd", "demo", ["--voice-only"])]
    assert (ep / "demo.srt").exists()
