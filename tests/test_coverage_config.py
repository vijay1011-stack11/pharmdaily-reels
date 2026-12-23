"""Coverage reporting: pyproject.toml, requirements-dev.txt and the CI workflow stay in step.

CI runs the fast tests with `--cov`, so these checks catch a config that would silently
measure nothing (wrong `source`), lose its floor, or drop the job-summary step.
"""
import sys

import pytest
import yaml

from conftest import ROOT

if sys.version_info >= (3, 11):
    import tomllib
else:  # Python 3.10: tomllib is 3.11+, tomli may not be installed
    tomllib = pytest.importorskip("tomli")


def pyproject() -> dict:
    return tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))


def ci_steps(job: str) -> list[dict]:
    workflow = yaml.safe_load((ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))
    return workflow["jobs"][job]["steps"]


def test_pytest_cov_is_a_dev_requirement():
    reqs = (ROOT / "requirements-dev.txt").read_text(encoding="utf-8").split()
    assert "pytest-cov" in reqs


def test_coverage_measures_core_and_reels():
    run = pyproject()["tool"]["coverage"]["run"]
    assert sorted(run["source"]) == ["core", "reels"]
    for pkg in run["source"]:
        assert (ROOT / pkg / "__init__.py").is_file(), f"coverage source {pkg!r} is not a package"


def test_coverage_report_has_a_floor_and_missing_lines():
    report = pyproject()["tool"]["coverage"]["report"]
    assert report["show_missing"] is True
    assert 0 < report["fail_under"] <= 100


def test_ci_fast_tests_run_with_coverage():
    runs = [s.get("run", "") for s in ci_steps("test")]
    assert any("pytest" in r and "not browser" in r and "--cov" in r for r in runs), runs


def test_ci_writes_coverage_to_job_summary():
    steps = ci_steps("test")
    summary = [s for s in steps if "GITHUB_STEP_SUMMARY" in s.get("run", "")]
    assert summary, "no step writes the coverage table to the job summary"
    step = summary[0]
    assert "coverage report --format=markdown" in step["run"]
    # once per run, not once per matrix entry; and also when the tests failed
    assert "matrix.python-version" in step["if"] and "!cancelled()" in step["if"]
