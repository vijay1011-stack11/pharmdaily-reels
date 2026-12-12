import pytest

from conftest import ROOT
from reels import cli


def test_formats_lists_all_builders():
    assert {"dotd", "qa", "split", "gtd", "wiring", "blocky"} <= set(cli.formats())


def test_titles_come_from_builder_docstrings():
    assert cli.title("dotd") == "Drug of the Day"


def test_resolve_by_name():
    assert cli.resolve("dotd", "vancomycin") == ROOT / "formats/dotd/episodes/vancomycin"


def test_resolve_unknown_format():
    with pytest.raises(SystemExit, match="unknown format"):
        cli.resolve("nope", "x")


def test_resolve_unknown_episode_lists_choices():
    with pytest.raises(SystemExit, match="atorvastatin"):
        cli.resolve("dotd", "nope")


def test_list_prints_formats_and_episodes(capsys):
    cli.main(["list"])
    out = capsys.readouterr().out
    assert "dotd" in out and "- vancomycin" in out


def test_build_needs_a_target():
    with pytest.raises(SystemExit):
        cli.main(["build"])


def test_new_copies_episode_without_generated_files(tmp_path, monkeypatch):
    src = tmp_path / "formats/dotd/episodes/base"
    src.mkdir(parents=True)
    (tmp_path / "formats/dotd/build.py").write_text("")
    for f in ("script.yaml", "scene.html", "cfg.json", "vo.wav", "base.mp4"):
        (src / f).write_text("x")
    monkeypatch.setattr(cli, "ROOT", tmp_path)
    monkeypatch.setattr(cli, "FORMATS", tmp_path / "formats")
    cli.main(["new", "dotd", "fresh", "--from", "base"])
    made = {p.name for p in (tmp_path / "formats/dotd/episodes/fresh").iterdir()}
    assert made == {"script.yaml", "scene.html"}


def test_new_refuses_to_overwrite():
    with pytest.raises(SystemExit, match="already exists"):
        cli.main(["new", "dotd", "atorvastatin", "--from", "gtn"])
