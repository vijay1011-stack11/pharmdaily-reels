import re

import numpy as np
import pytest

from conftest import hush, tone
from core.voice import SR, Clip, Voice, _literal, db, trim


def test_db_converts_dbfs_to_amplitude():
    assert db(0) == pytest.approx(1.0)
    assert db(-20) == pytest.approx(0.1)
    assert db(-6) == pytest.approx(0.501, abs=1e-3)


def test_trim_cuts_leading_and_trailing_silence():
    a = np.concatenate([hush(0.5), tone(1.0), hush(0.5)])
    assert len(trim(a)) == pytest.approx(SR, abs=2)


def test_trim_preroll_keeps_samples_before_first_sound():
    a = np.concatenate([hush(0.5), tone(1.0)])
    assert len(trim(a, preroll=100)) - len(trim(a)) == 100


def test_trim_preroll_never_goes_before_start():
    a = np.full(1000, 0.5, np.float32)          # loud from the very first sample
    assert len(trim(a, preroll=10_000)) == 1000


def test_trim_all_silence_returns_empty():
    assert len(trim(hush(1.0))) == 0


def test_clip_duration():
    assert Clip("x", tone(1.5)).duration == pytest.approx(1.5)


def test_mix_places_clips_at_their_start_times():
    out = Voice.mix([(0.5, Clip("a", tone(0.25))), (1.0, tone(0.25))], total=2.0)
    assert len(out) == 2 * SR
    loud = np.where(np.abs(out) > 0.01)[0] / SR
    assert loud[0] == pytest.approx(0.5, abs=0.01)
    assert loud[-1] == pytest.approx(1.25, abs=0.01)
    assert not np.any(np.abs(out[int(0.8 * SR):int(0.95 * SR)]) > 0.01)


def test_mix_overlapping_clips_add_up():
    out = Voice.mix([(0, np.full(100, 0.25, np.float32)), (0, np.full(100, 0.25, np.float32))], 1.0)
    assert out[50] == pytest.approx(0.5)


def test_mix_clip_past_the_end_is_cut_not_an_error():
    out = Voice.mix([(0.9, tone(0.5))], total=1.0)
    assert len(out) == SR


def test_write_creates_wav(tmp_path):
    sf = pytest.importorskip("soundfile")
    p = tmp_path / "vo.wav"
    Voice.write(str(p), [(0, tone(0.5))], 1.0)
    data, sr = sf.read(p)
    assert sr == SR and len(data) == SR


def test_literal_replacement_keeps_backslashes():
    # a plain string replacement would read "\\1" as a group reference
    assert re.sub("x", _literal(r"a\1b"), "x y x") == r"a\1b y a\1b"
