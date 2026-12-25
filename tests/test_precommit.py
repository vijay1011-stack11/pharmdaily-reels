"""Pre-commit: the config stays in step with CI, and the repo already passes its whitespace hooks.

The hooks themselves need network access to install, so the fast tests don't run them. Instead they
check the config, and apply the same end-of-file / trailing-whitespace rules to every tracked text
file, so a file that would fail `pre-commit run --all-files` fails here too.
"""
import re
import subprocess

import pytest
import yaml

from conftest import ROOT

CONFIG = ROOT / ".pre-commit-config.yaml"


def hooks() -> dict[str, dict]:
    config = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    found = {}
    for repo in config["repos"]:
        assert re.fullmatch(r"v\d+\.\d+\.\d+", repo["rev"]), f"{repo['repo']} rev should be a pinned tag"
        for hook in repo["hooks"]:
            found[hook["id"]] = {**hook, "repo": repo["repo"]}
    return found


def tracked_text_files() -> list[str]:
    try:
        out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("not a git checkout")
    files = []
    for name in out.splitlines():
        data = (ROOT / name).read_bytes()
        if data and b"\0" not in data[:8192]:
            files.append(name)
    return files


def test_config_has_the_backlog_hooks():
    found = hooks()
    for hook_id in ("end-of-file-fixer", "trailing-whitespace", "ruff-check"):
        assert hook_id in found, f"missing hook {hook_id}"
    assert found["ruff-check"]["repo"] == "https://github.com/astral-sh/ruff-pre-commit"


def test_ruff_hook_uses_pyproject_settings():
    # args would override [tool.ruff] in pyproject.toml, which CI uses: keep them identical
    assert "args" not in hooks()["ruff-check"]


def test_markdown_hard_line_breaks_are_kept():
    assert "--markdown-linebreak-ext=md" in hooks()["trailing-whitespace"].get("args", [])


def test_pre_commit_is_a_dev_requirement():
    reqs = (ROOT / "requirements-dev.txt").read_text(encoding="utf-8").split()
    assert "pre-commit" in reqs


def test_readme_explains_how_to_install_the_hooks():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "pre-commit install" in readme


def test_tracked_files_end_with_one_newline():
    bad = []
    for name in tracked_text_files():
        data = (ROOT / name).read_bytes()
        if not data.endswith(b"\n") or data.endswith(b"\n\n"):
            bad.append(name)
    assert not bad, f"end-of-file-fixer would change: {bad}"


def test_tracked_files_have_no_trailing_whitespace():
    bad = []
    for name in tracked_text_files():
        for number, line in enumerate((ROOT / name).read_bytes().splitlines(), 1):
            if line != line.rstrip(b" \t") and not (name.endswith(".md") and line.endswith(b"  ")):
                bad.append(f"{name}:{number}")
    assert not bad, f"trailing-whitespace would change: {bad[:10]}"
