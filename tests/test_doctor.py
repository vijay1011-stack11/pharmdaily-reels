import os
import subprocess
import sys

import pytest

import core.voice
from conftest import ROOT
from reels import cli, doctor


def test_ffmpeg_found(monkeypatch):
    monkeypatch.setattr(doctor.shutil, "which", lambda name: f"/usr/bin/{name}")
    r = doctor.check_ffmpeg()
    assert r.ok and r.detail == "/usr/bin/ffmpeg"


def test_ffmpeg_missing_says_how_to_install(monkeypatch):
    monkeypatch.setattr(doctor.shutil, "which", lambda name: None)
    r = doctor.check_ffmpeg()
    assert not r.ok and "apt install ffmpeg" in r.fix and "brew install ffmpeg" in r.fix


def test_chromium_without_playwright_package(monkeypatch):
    monkeypatch.setattr(doctor, "has_module", lambda name: name != "playwright")
    r = doctor.check_chromium()
    assert not r.ok and "pip install playwright" in r.fix


def test_chromium_not_downloaded(monkeypatch, tmp_path):
    monkeypatch.setattr(doctor, "has_module", lambda name: True)
    monkeypatch.setattr(doctor, "chromium_path", lambda: str(tmp_path / "chrome"))
    r = doctor.check_chromium()
    assert not r.ok and r.fix == "python -m playwright install chromium"
    assert str(tmp_path / "chrome") in r.detail


def test_chromium_present(monkeypatch, tmp_path):
    (tmp_path / "chrome").write_text("")
    monkeypatch.setattr(doctor, "has_module", lambda name: True)
    monkeypatch.setattr(doctor, "chromium_path", lambda: str(tmp_path / "chrome"))
    assert doctor.check_chromium().ok


def test_chromium_driver_error_is_reported_not_raised(monkeypatch):
    def boom():
        raise RuntimeError("driver crashed")
    monkeypatch.setattr(doctor, "has_module", lambda name: True)
    monkeypatch.setattr(doctor, "chromium_path", boom)
    r = doctor.check_chromium()
    assert not r.ok and "driver crashed" in r.detail


def kokoro_files(monkeypatch, tmp_path, *present):
    for name in present:
        (tmp_path / name).write_text("")
    monkeypatch.setattr(core.voice, "MODEL", str(tmp_path / "kokoro-v1.0.onnx"))
    monkeypatch.setattr(core.voice, "VOICES", str(tmp_path / "voices-v1.0.bin"))


def test_kokoro_missing_names_only_the_missing_file(monkeypatch, tmp_path):
    kokoro_files(monkeypatch, tmp_path, "kokoro-v1.0.onnx")
    r = doctor.check_kokoro()
    assert not r.ok
    assert "voices-v1.0.bin" in r.detail and "kokoro-v1.0.onnx" not in r.detail
    assert "KOKORO_MODEL" in r.fix and "kokoro-onnx/releases" in r.fix


def test_kokoro_files_without_package(monkeypatch, tmp_path):
    kokoro_files(monkeypatch, tmp_path, "kokoro-v1.0.onnx", "voices-v1.0.bin")
    monkeypatch.setattr(doctor, "has_module", lambda name: name != "kokoro_onnx")
    r = doctor.check_kokoro()
    assert not r.ok and r.fix == "pip install kokoro-onnx"


def test_kokoro_ready(monkeypatch, tmp_path):
    kokoro_files(monkeypatch, tmp_path, "kokoro-v1.0.onnx", "voices-v1.0.bin")
    monkeypatch.setattr(doctor, "has_module", lambda name: True)
    assert doctor.check_kokoro().ok


def test_blocky_packages_match_package_json():
    import json
    deps = json.loads((ROOT / "formats/blocky/package.json").read_text())["dependencies"]
    assert set(doctor.BLOCKY_PACKAGES) == set(deps)


def test_blocky_missing_one_package(monkeypatch, tmp_path):
    (tmp_path / "node_modules/three").mkdir(parents=True)
    monkeypatch.setattr(doctor, "BLOCKY", tmp_path)
    monkeypatch.setattr(doctor.shutil, "which", lambda name: "/usr/bin/npm")
    r = doctor.check_blocky()
    assert not r.ok and r.detail == "missing @fontsource/lilita-one"
    assert r.fix == f"cd {tmp_path} && npm install"


def test_blocky_without_npm_says_to_install_node(monkeypatch, tmp_path):
    monkeypatch.setattr(doctor, "BLOCKY", tmp_path)
    monkeypatch.setattr(doctor.shutil, "which", lambda name: None)
    assert doctor.check_blocky().fix.startswith("install Node.js")


def test_blocky_installed(monkeypatch, tmp_path):
    for p in doctor.BLOCKY_PACKAGES:
        (tmp_path / "node_modules" / p).mkdir(parents=True)
    monkeypatch.setattr(doctor, "BLOCKY", tmp_path)
    assert doctor.check_blocky().ok


def ok():
    return doctor.Check("thing", True, "/here")


def missing():
    return doctor.Check("other thing", False, "not here", "install it", "video")


def test_report_and_exit_code_when_all_good(capsys):
    assert doctor.main([ok, ok]) == 0
    assert capsys.readouterr().out.rstrip().endswith("all good")


def test_report_shows_fix_and_exit_code_when_missing(capsys):
    assert doctor.main([ok, missing]) == 1
    out = capsys.readouterr().out
    assert "MISS  other thing  not here" in out
    assert "needed for video" in out and "fix: install it" in out
    assert "1 of 2 missing" in out


def test_cli_doctor_returns_exit_code(monkeypatch):
    monkeypatch.setattr(doctor, "CHECKS", [missing])
    assert cli.main(["doctor"]) == 1
    monkeypatch.setattr(doctor, "CHECKS", [ok])
    assert cli.main(["doctor"]) == 0


def test_cli_doctor_rejects_extra_arguments():
    with pytest.raises(SystemExit):
        cli.main(["doctor", "--nope"])


def test_python_m_reels_passes_exit_code_through(tmp_path):
    """The real command, end to end: the Kokoro model is never in CI, so doctor must exit 1."""
    env = {**os.environ, "KOKORO_MODEL": str(tmp_path / "none.onnx")}
    p = subprocess.run([sys.executable, "-m", "reels", "doctor"], cwd=ROOT, env=env,
                       capture_output=True, text=True, timeout=120)
    assert p.returncode == 1, p.stderr
    assert "MISS  Kokoro model" in p.stdout


def test_court_packages_match_package_json():
    import json
    deps = json.loads((ROOT / "formats/court/package.json").read_text())["dependencies"]
    assert set(doctor.COURT_PACKAGES) == set(deps)


def test_court_missing_packages(monkeypatch, tmp_path):
    monkeypatch.setattr(doctor, "COURT", tmp_path)
    monkeypatch.setattr(doctor.shutil, "which", lambda name: "/usr/bin/npm")
    r = doctor.check_court()
    assert not r.ok and r.name == "Court node_modules" and r.needed_for == "the court format"
    assert r.fix == f"cd {tmp_path} && npm install"


def test_court_is_one_of_the_checks():
    assert doctor.check_court in doctor.CHECKS
