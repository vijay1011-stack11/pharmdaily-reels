"""CONTRIBUTING.md stays true: the files it names exist, its commands are real, and the
build.py contract it describes holds for every format."""
import importlib
import inspect
import re

import pytest

from conftest import ROOT
from reels import cli

DOC = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
SUBCOMMANDS = {"list", "build", "new", "cover", "srt", "check", "doctor"}


def test_linked_and_quoted_paths_exist():
    links = re.findall(r"\]\(([^)#:]+)\)", DOC)
    quoted = [p for p in re.findall(r"`([\w./-]+/[\w./-]*)`", DOC)
              if p.startswith(("core/", "formats/", "reels/", "tests/")) and "<" not in p]
    assert links and quoted
    missing = [p for p in links + quoted if not (ROOT / p).exists()]
    assert missing == []


def test_commands_are_real_subcommands():
    used = set(re.findall(r"python -m reels (\w+)", DOC))
    assert used and used <= SUBCOMMANDS
    for name in used:   # each one parses (help exits 0)
        with pytest.raises(SystemExit) as e:
            cli.main([name, "--help"])
        assert e.value.code == 0


def test_example_commands_name_real_formats_and_episodes():
    for fmt, ep in re.findall(r"python -m reels build (\w+) ([\w-]+)", DOC):
        if fmt == "dotd" and ep == "amlodipine":
            continue          # the episode the guide creates with `reels new`
        assert cli.resolve(fmt, ep).is_dir()
    src = re.search(r"python -m reels new (\w+) [\w-]+ --from ([\w-]+)", DOC)
    assert src and cli.resolve(src[1], src[2]).is_dir()


@pytest.mark.parametrize("fmt", cli.formats())
def test_every_format_follows_the_build_contract(fmt):
    mod = importlib.import_module(f"formats.{fmt}.build")
    first = (mod.__doc__ or "").strip().splitlines()[0]
    assert ":" in first, "docstring must start with '<Name>: ...'"
    assert list(inspect.signature(mod.main).parameters) == ["argv"]
    assert isinstance(getattr(mod, "RENDER_OPTS", {}), dict)
