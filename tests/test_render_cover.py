import argparse
import urllib.request
from pathlib import Path

import numpy as np
import pytest

import core.render
from conftest import tone
from core.cover import STYLES, _accent, overlay_js
from core.render import H, W, ffmpeg_cmd, is_silent, mux_cmd, parse_span, segment_cmd, serve, split_frames
from core.voice import SR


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


def test_ffmpeg_cmd_can_skip_loudnorm():
    cmd = ffmpeg_cmd(Path("vo.wav"), Path("o.mp4"), normalize=False)
    assert "-af" not in cmd and not any("loudnorm" in c for c in cmd)
    assert "aac" in cmd and cmd[-1] == "o.mp4"


# --- is_silent -----------------------------------------------------------------------

@pytest.fixture
def wav(tmp_path):
    sf = pytest.importorskip("soundfile")

    def write(audio, name="vo.wav"):
        path = tmp_path / name
        sf.write(path, audio, SR)
        return path
    return write


def test_is_silent_for_all_zero_track(wav):
    assert is_silent(wav(np.zeros(SR, np.float32)))


def test_is_silent_false_for_speech_like_track(wav):
    assert not is_silent(wav(tone(1.0, amp=0.2)))


def test_is_silent_ignores_tiny_noise_floor(wav):
    assert is_silent(wav(np.full(SR, 1e-4, np.float32)))          # -80 dBFS


def test_is_silent_checks_only_the_slice(wav):
    path = wav(np.concatenate([tone(1.0, amp=0.2), np.zeros(SR, np.float32)]))
    assert not is_silent(path)
    assert not is_silent(path, start=0.5, dur=1.0)
    assert is_silent(path, start=1.2, dur=0.5)
    assert is_silent(path, start=1.5)                              # to the end


def test_is_silent_slice_past_the_end_is_silent(wav):
    assert is_silent(wav(tone(1.0)), start=5.0)


def test_unreadable_audio_keeps_normalisation_on(tmp_path):
    bad = tmp_path / "vo.wav"
    bad.write_bytes(b"not a wav")
    assert not is_silent(bad)
    assert not is_silent(tmp_path / "missing.wav")


# --- parallel render: frame split and the segment / join commands ---

@pytest.mark.parametrize("n,workers", [(30, 2), (31, 2), (100, 3), (7, 4), (1, 2), (5, 1)])
def test_split_frames_covers_every_frame_once_in_order(n, workers):
    chunks = split_frames(n, workers)
    assert [i for ch in chunks for i in ch] == list(range(n))
    assert all(len(ch) for ch in chunks) and len(chunks) == min(n, workers)
    sizes = [len(ch) for ch in chunks]
    assert max(sizes) - min(sizes) <= 1


def test_split_frames_needs_a_worker():
    with pytest.raises(ValueError):
        split_frames(10, 0)


def test_split_frames_of_nothing_is_empty():
    assert split_frames(0, 2) == []


def test_segment_cmd_is_video_only_with_the_same_encoder_settings():
    seg = segment_cmd(Path("seg00.mp4"), fps=30)
    full = ffmpeg_cmd(Path("vo.wav"), Path("o.mp4"), fps=30)
    for flag in ("-framerate", "-c:v", "-preset", "-crf", "-pix_fmt"):
        assert seg[seg.index(flag) + 1] == full[full.index(flag) + 1]
    assert "-an" in seg and seg[-1] == "seg00.mp4"


def test_mux_cmd_joins_segments_copies_video_and_cuts_audio():
    cmd = mux_cmd(Path("list.txt"), Path("vo.wav"), Path("o.mp4"), start=3.0, dur=4.0)
    s = " ".join(cmd)
    assert "-f concat -safe 0 -i list.txt" in s and "-c:v copy" in s
    i = cmd.index("vo.wav")
    assert cmd[i - 5:i] == ["-ss", "3.000", "-t", "4.000", "-i"]
    assert "loudnorm=I=-14" in s and "-ar 48000" in s and cmd[-1] == "o.mp4"


def test_mux_cmd_can_skip_loudnorm():
    cmd = mux_cmd(Path("list.txt"), Path("vo.wav"), Path("o.mp4"), normalize=False)
    assert not any("loudnorm" in c for c in cmd) and "-ss" not in cmd


def test_parse_span():
    assert parse_span("3:7.5") == (3.0, 7.5)
    assert parse_span("0:12") == (0.0, 12.0)


@pytest.mark.parametrize("bad", ["3", "3:x", "a:b", "1:2:3"])
def test_parse_span_rejects_bad_input(bad):
    with pytest.raises(argparse.ArgumentTypeError):
        parse_span(bad)


def test_render_cli_passes_span_as_a_pair(monkeypatch):
    seen = {}
    monkeypatch.setattr(core.render, "render", lambda *a, **kw: seen.update(kw))
    core.render.main(["scene.html", "--span", "2:4.5"])
    assert seen["span"] == (2.0, 4.5)


def test_render_cli_rejects_bad_span(capsys):
    with pytest.raises(SystemExit):
        core.render.main(["scene.html", "--span", "2-4"])
    assert "START:END" in capsys.readouterr().err


# --- soundtrack: mix.wav or vo.wav -----------------------------------------------------

def test_pick_audio_is_the_voice_without_a_mix(tmp_path):
    (tmp_path / "vo.wav").write_bytes(b"")
    assert core.render.pick_audio(tmp_path) == tmp_path / "vo.wav"


def test_pick_audio_prefers_an_up_to_date_mix(tmp_path):
    import os
    (tmp_path / "vo.wav").write_bytes(b"")
    (tmp_path / "mix.wav").write_bytes(b"")
    os.utime(tmp_path / "vo.wav", (1000, 1000))
    os.utime(tmp_path / "mix.wav", (2000, 2000))
    assert core.render.pick_audio(tmp_path) == tmp_path / "mix.wav"


def test_pick_audio_skips_a_mix_older_than_the_voice(tmp_path, capsys):
    import os
    (tmp_path / "vo.wav").write_bytes(b"")
    (tmp_path / "mix.wav").write_bytes(b"")
    os.utime(tmp_path / "mix.wav", (1000, 1000))
    os.utime(tmp_path / "vo.wav", (2000, 2000))
    assert core.render.pick_audio(tmp_path) == tmp_path / "vo.wav"
    assert "older than vo.wav" in capsys.readouterr().out
