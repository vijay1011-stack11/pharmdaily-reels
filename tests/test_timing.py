"""`reels timing`: waveform + silences + caption boundaries as a PNG. Synthetic audio, no Kokoro."""
import json

import numpy as np
import pytest
import soundfile as sf
from PIL import Image

from conftest import hush, tone
from core import timing
from core.captions import silence_spans, silences
from core.voice import SR
from reels import cli

# --- silence spans --------------------------------------------------------------------


def test_silence_spans_cover_the_inner_gaps(clip_with_gaps):
    spans = silence_spans(clip_with_gaps.audio)
    assert len(spans) == 2
    (s1, e1), (s2, e2) = spans
    assert s1 == pytest.approx(1.0, abs=0.02) and e1 == pytest.approx(1.3, abs=0.02)
    assert s2 == pytest.approx(2.3, abs=0.02) and e2 == pytest.approx(2.6, abs=0.02)


def test_silences_are_the_span_midpoints(clip_with_gaps):
    spans = silence_spans(clip_with_gaps.audio)
    assert silences(clip_with_gaps.audio) == pytest.approx([(s + e) / 2 for s, e in spans])


def test_silence_spans_use_the_given_sample_rate():
    sr = 8000
    t = np.arange(sr) / sr
    beep = (0.5 * np.sin(2 * np.pi * 220 * t)).astype(np.float32)
    audio = np.concatenate([beep, np.zeros(sr // 2, np.float32), beep])
    (s, e), = silence_spans(audio, sr=sr)
    assert s == pytest.approx(1.0, abs=0.02) and e == pytest.approx(1.5, abs=0.02)


# --- caption spans --------------------------------------------------------------------


def test_caption_spans_from_phrase_captions_are_cleaned_and_sorted():
    cfg = {"CAP": [[1.0, 2.0, "*unsafe*<br>here", 0], [0.0, 1.0, "Which drug is", 0]], "T": 2}
    assert timing.caption_spans(cfg) == [(0.0, 1.0, "Which drug is"), (1.0, 2.0, "unsafe here")]


def test_caption_spans_keep_word_captions_one_per_word():
    cfg = {"CAP": [[0.0, 0.3, "Easy", 0], [0.3, 0.6, "trick", 0]], "CUTS": [0, 1], "T": 1}
    assert [c[2] for c in timing.caption_spans(cfg)] == ["Easy", "trick"]


def test_caption_spans_read_gtd_words_and_drop_empty_ones():
    cfg = {"words": [[0.1, 0.4, "Dry", 0, 0], [0.4, 0.5, "**", 0, 0]], "T": 1}
    assert timing.caption_spans(cfg) == [(0.1, 0.4, "Dry")]


def test_caption_spans_need_captions():
    with pytest.raises(ValueError, match="no captions"):
        timing.caption_spans({"T": 1})


# --- envelope -------------------------------------------------------------------------


def test_envelope_is_peak_per_column():
    audio = np.concatenate([np.full(SR // 2, 0.25, np.float32), np.full(SR // 2, -0.5, np.float32)])
    env = timing.envelope(audio, SR, px_per_second=4)
    assert env.tolist() == pytest.approx([0.25, 0.25, 0.5, 0.5])


def test_envelope_pads_a_partial_last_column():
    env = timing.envelope(np.ones(SR + 10, np.float32), SR, px_per_second=10)
    assert len(env) == 11 and env[-1] == 1.0


def test_envelope_of_nothing_is_empty():
    assert len(timing.envelope(np.zeros(0, np.float32), SR)) == 0


def test_mono_averages_channels():
    assert timing.mono(np.array([[1.0, 0.0], [0.5, 0.5]])).tolist() == [0.5, 0.5]


# --- plot -----------------------------------------------------------------------------

PPS = 50   # small pictures for the tests


def _px(t: float, row: int = 0) -> int:
    return round(timing.MARGIN + (t - row * timing.ROW_SECONDS) * PPS)


def _wave_y(row: int = 0) -> int:
    """A y just below the top of the waveform band (above the waveform itself at quiet spots)."""
    return timing.HEADER + row * timing.ROW_H + timing.TICKS + 3


def test_plot_size_has_one_row_per_ten_seconds(tmp_path):
    audio = tone(12.0)
    out = timing.plot(audio, SR, [], [], tmp_path / "t.png", px_per_second=PPS)
    w, h = Image.open(out).size
    assert w == 2 * timing.MARGIN + timing.ROW_SECONDS * PPS
    assert h == timing.HEADER + 2 * timing.ROW_H


def test_plot_shades_silences_and_marks_caption_starts(tmp_path):
    audio = np.concatenate([tone(1.0), hush(0.5), tone(1.0)])
    gaps = silence_spans(audio)
    caps = [(0.0, 1.0, "first"), (1.25, 2.5, "second")]
    img = Image.open(timing.plot(audio, SR, caps, gaps, tmp_path / "t.png", px_per_second=PPS)).convert("RGB")
    assert img.getpixel((_px(1.1), _wave_y())) == timing.SILENCE
    assert img.getpixel((_px(1.25), _wave_y())) == timing.CAPTION_ALT    # 2nd caption's start line
    assert img.getpixel((_px(0.5), _wave_y())) == timing.BG               # above the waveform
    bar_y = timing.HEADER + timing.TICKS + timing.WAVE_H + 2
    assert img.getpixel((_px(0.5), bar_y)) == timing.CAPTION              # 1st caption's span bar
    assert img.getpixel((_px(2.0), bar_y)) == timing.CAPTION_ALT


def test_plot_continues_captions_and_silences_onto_the_next_row(tmp_path):
    audio = np.concatenate([tone(9.8), hush(0.5), tone(1.0)])
    gaps = silence_spans(audio)
    caps = [(0.0, 9.5, "a"), (9.5, 11.3, "long caption that crosses the row edge")]
    img = Image.open(timing.plot(audio, SR, caps, gaps, tmp_path / "t.png", px_per_second=PPS)).convert("RGB")
    assert img.getpixel((_px(10.1, row=1), _wave_y(1))) == timing.SILENCE
    bar_y = timing.HEADER + timing.ROW_H + timing.TICKS + timing.WAVE_H + 2
    assert img.getpixel((_px(10.5, row=1), bar_y)) == timing.CAPTION_ALT


def test_plot_handles_silent_audio_and_no_captions(tmp_path):
    out = timing.plot(hush(1.0), SR, [], [], tmp_path / "t.png", px_per_second=PPS)
    assert Image.open(out).size[1] == timing.HEADER + timing.ROW_H


def test_fit_shortens_with_an_ellipsis(tmp_path):
    from PIL import ImageDraw
    d = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    font = timing._font(14)
    assert timing._fit(d, "short", 1000, font) == "short"
    cut = timing._fit(d, "a rather long caption", d.textlength("a rather", font=font), font)
    assert cut.endswith("…") and len(cut) < len("a rather long caption")
    assert timing._fit(d, "word", 1, font) == ""


# --- export and CLI -------------------------------------------------------------------


def _episode(root, cfg=None, audio=None):
    ep = root / "formats/dotd/episodes/demo"
    ep.mkdir(parents=True)
    (root / "formats/dotd/build.py").write_text("")
    if cfg is not None:
        (ep / "cfg.json").write_text(json.dumps(cfg))
    if audio is not None:
        sf.write(ep / "vo.wav", audio, SR)
    return ep


DEMO_CFG = {"CAP": [[0.0, 1.0, "*Hello*", 0], [1.3, 2.3, "there", 0]], "T": 2.3}
DEMO_AUDIO = np.concatenate([tone(1.0), hush(0.3), tone(1.0)])


def test_export_writes_timing_png(tmp_path, capsys):
    ep = _episode(tmp_path, DEMO_CFG, DEMO_AUDIO)
    out = timing.export(ep)
    assert out == ep / "timing.png" and Image.open(out).format == "PNG"
    assert "2 captions, 1 silences" in capsys.readouterr().out


def test_export_reads_stereo_wav(tmp_path):
    ep = _episode(tmp_path, DEMO_CFG, np.stack([DEMO_AUDIO, DEMO_AUDIO], axis=1))
    assert timing.export(ep).exists()


@pytest.mark.parametrize("missing", ["vo.wav", "cfg.json"])
def test_export_needs_voice_and_cfg(tmp_path, missing):
    ep = _episode(tmp_path, None if missing == "cfg.json" else DEMO_CFG,
                  None if missing == "vo.wav" else DEMO_AUDIO)
    with pytest.raises(FileNotFoundError, match=missing):
        timing.export(ep)


def test_cli_timing_custom_output(tmp_path, monkeypatch):
    ep = _episode(tmp_path, DEMO_CFG, DEMO_AUDIO)
    monkeypatch.setattr(cli, "FORMATS", tmp_path / "formats")
    out = tmp_path / "plot.png"
    cli.main(["timing", "dotd", "demo", "-o", str(out)])
    assert out.exists() and not (ep / "timing.png").exists()


def test_cli_timing_builds_voice_when_missing(tmp_path, monkeypatch):
    ep = _episode(tmp_path, DEMO_CFG)          # cfg.json but no vo.wav
    monkeypatch.setattr(cli, "FORMATS", tmp_path / "formats")
    calls = []

    def fake_run(fmt, folder, extra):
        calls.append((fmt, folder.name, extra))
        sf.write(folder / "vo.wav", DEMO_AUDIO, SR)

    monkeypatch.setattr(cli, "run", fake_run)
    cli.main(["timing", "dotd", "demo"])
    assert calls == [("dotd", "demo", ["--voice-only"])]
    assert (ep / "timing.png").exists()


def test_cli_timing_rejects_unknown_episode(tmp_path, monkeypatch):
    _episode(tmp_path, DEMO_CFG, DEMO_AUDIO)
    monkeypatch.setattr(cli, "FORMATS", tmp_path / "formats")
    with pytest.raises(SystemExit, match="no episode"):
        cli.main(["timing", "dotd", "nope"])
