"""Type hints in core/ and reels/: every function is annotated, and mypy passes.

The annotation check reads the source with ast, so it runs everywhere. The mypy run is
skipped when mypy isn't installed (CI's lint job installs it and runs it directly too).
"""
import ast
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import ROOT

PACKAGES = ("core", "reels")


def sources() -> list[Path]:
    return sorted(p for pkg in PACKAGES for p in (ROOT / pkg).rglob("*.py"))


def unannotated(path: Path, root: Path = ROOT) -> list[str]:
    """Functions in `path` missing a return annotation or a parameter annotation."""
    out = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if not isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            continue
        a = node.args
        params = [*a.posonlyargs, *a.args, *a.kwonlyargs, *filter(None, (a.vararg, a.kwarg))]
        missing = [p.arg for p in params if p.annotation is None and p.arg not in ("self", "cls")]
        if node.returns is None and node.name != "__init__":
            missing.append("return")
        if missing:
            out.append(f"{path.relative_to(root)}:{node.lineno} {node.name}(): {', '.join(missing)}")
    return out


def test_sources_found():
    names = {p.name for p in sources()}
    assert {"render.py", "voice.py", "cli.py", "check.py"} <= names


def test_every_function_is_annotated():
    problems = [p for path in sources() for p in unannotated(path)]
    assert not problems, "missing type hints:\n" + "\n".join(problems)


def test_unannotated_finds_gaps(tmp_path):
    f = tmp_path / "probe.py"
    f.write_text("def a(x, y: int): ...\nasync def b() -> None: ...\n"
                 "class C:\n    def __init__(self, n: int): ...\n    def m(self, *a): ...\n")
    assert unannotated(f, tmp_path) == ["probe.py:1 a(): x, return", "probe.py:5 m(): a, return"]


def test_mypy_config_covers_core_and_reels():
    tomllib = pytest.importorskip("tomllib")   # Python 3.11+
    cfg = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["mypy"]
    assert set(cfg["files"]) == set(PACKAGES)
    assert cfg["disallow_untyped_defs"] is True


def test_ci_runs_mypy():
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "mypy" in ci


@pytest.mark.skipif(not all(importlib.util.find_spec(m) for m in ("mypy", "playwright")),
                    reason="needs mypy, and playwright for its types")
def test_mypy_passes():
    r = subprocess.run([sys.executable, "-m", "mypy"], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
