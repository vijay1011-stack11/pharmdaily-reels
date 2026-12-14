import urllib.request
from pathlib import Path

import pytest

from core.cover import STYLES, _accent, overlay_js
from core.render import H, W, ffmpeg_cmd, serve


def test_frame_size_is_vertical_1080p():
    assert (W, H) == (1080, 1920)


def test_ffmpeg_cmd_settings():
    cmd = ffmpeg_cmd(Path("vo.wav"), Path("out.mp4"), fps=30)
    s = " ".join(cmd)
    assert "-framerate 30" in s and "libx264" in s and "yuv420p" in s
    assert "loudnorm=I=-14" in s and "-ar 48000" in s
    assert cmd[-1] == "out.mp4"


def test_serve_serves_folder_on_free_port(tmp_path):
    (tmp_path / "a.txt").write_text("hi")
    srv, port = serve(tmp_path)
    try:
        assert urllib.request.urlopen(f"http://127.0.0.1:{port}/a.txt").read() == b"hi"
    finally:
        srv.shutdown()


def test_accent_wraps_starred_words():
    assert _accent("Which drug causes *this?*", "#2cd2bf") == \
        'Which drug causes <span style="color:#2cd2bf">this?</span>'


def test_overlay_hides_ids_and_adds_title_and_badge():
    js = overlay_js({"hide": ["cap", "prog"], "title": "Hi *there*", "badge": "DOTD"})
    assert '["cap", "prog"]' in js
    assert "Hi <span" in js and "DOTD" in js
    assert f"top:{STYLES['card']['top']}px" in js


def test_overlay_preset_and_overrides():
    js = overlay_js({"title": "X", "style": {"preset": "blueprint", "top": 1300}})
    assert "Anton" in js and "top:1300px" in js


def test_overlay_without_text_only_hides():
    js = overlay_js({"hide": ["cap"]})
    assert 'const html = "";' in js


def test_overlay_chips():
    js = overlay_js({"chips": [["GA", "#f00", "#fff"]]})
    assert "background:#f00" in js and ">GA<" in js


def test_unknown_preset_is_an_error():
    with pytest.raises(KeyError):
        overlay_js({"style": "nope"})


def test_ffmpeg_cmd_cuts_audio_for_a_span():
    cmd = ffmpeg_cmd(Path("vo.wav"), Path("o.mp4"), 30, start=3.0, dur=4.0)
    i = cmd.index("vo.wav")
    assert cmd[i - 5:i] == ["-ss", "3.000", "-t", "4.000", "-i"]


def test_ffmpeg_cmd_no_cut_by_default():
    assert "-ss" not in ffmpeg_cmd(Path("vo.wav"), Path("o.mp4"))
