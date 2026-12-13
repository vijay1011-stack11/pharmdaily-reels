from itertools import pairwise

import numpy as np
import pytest

from conftest import hush, tone
from core.captions import parse_words, phrases, silences, time_chunks
from core.voice import Clip

# --- silences -------------------------------------------------------------------------

def test_silences_finds_inner_gaps(clip_with_gaps):
    gaps = silences(clip_with_gaps.audio)
    assert gaps == pytest.approx([1.15, 2.45], abs=0.02)


def test_silences_ignores_leading_and_trailing_silence():
    a = np.concatenate([hush(0.4), tone(1.0), hush(0.4)])
    assert silences(a) == []


def test_silences_ignores_gaps_shorter_than_min_len():
    a = np.concatenate([tone(0.5), hush(0.05), tone(0.5)])
    assert silences(a, min_len=0.08) == []


# --- time_chunks ----------------------------------------------------------------------

def test_single_chunk_spans_whole_clip(voice):
    clip = Clip("x", tone(1.2))
    assert time_chunks(clip, [("Hello.", "Hello.")], voice) == [0.0, pytest.approx(1.2)]


def test_edges_start_at_zero_end_at_duration_and_increase(voice, clip_with_gaps):
    chunks = [("one,", "one,"), ("two,", "two,"), ("three.", "three.")]
    e = time_chunks(clip_with_gaps, chunks, voice)
    assert len(e) == len(chunks) + 1
    assert e[0] == 0 and e[-1] == pytest.approx(clip_with_gaps.duration)
    assert all(b > a for a, b in pairwise(e))


def test_boundaries_after_punctuation_snap_to_pauses(voice, clip_with_gaps):
    chunks = [("one,", "one,"), ("two,", "two,"), ("three.", "three.")]
    e = time_chunks(clip_with_gaps, chunks, voice)
    assert e[1] == pytest.approx(1.15, abs=0.02)
    assert e[2] == pytest.approx(2.45, abs=0.02)


def test_snap_zero_keeps_estimates_for_words(voice, clip_with_gaps):
    # mid-sentence words with snap=0 must not jump to pauses
    chunks = [("aaaa", "aaaa"), ("bbbb", "bbbb"), ("cccc", "cccc")]
    e = time_chunks(clip_with_gaps, chunks, voice, snap=0, snap_punct=0)
    third = clip_with_gaps.duration / 3
    assert e[1] == pytest.approx(third, abs=0.01)
    assert e[2] == pytest.approx(2 * third, abs=0.01)


def test_longer_chunks_get_more_time(voice):
    clip = Clip("x", tone(3.0))
    e = time_chunks(clip, [("hi", "hi"), ("pharmacology", "pharmacology")], voice, snap=0)
    assert e[2] - e[1] > e[1] - e[0]


def test_min_gap_keeps_tiny_chunks_on_screen(voice):
    clip = Clip("x", tone(2.0))
    chunks = [("a", "a"), ("supercalifragilistic", "s"), ("b", "b")]
    e = time_chunks(clip, chunks, voice, snap=0, min_gap=0.3)
    assert e[1] - e[0] >= 0.3 - 1e-9


# --- script syntax --------------------------------------------------------------------

def test_parse_words_plain_and_custom():
    assert parse_words("Easy trick: amides have [two eyes,|two i's]") == [
        ("Easy", "Easy"), ("trick:", "trick"), ("amides", "amides"),
        ("have", "have"), ("two eyes,", "two i's")]


def test_parse_words_strips_punctuation_from_display_only():
    assert parse_words("Stop!") == [("Stop!", "Stop")]


def test_phrases_mixes_strings_and_pairs():
    assert phrases("Two patients.", ("Two painkillers.", "Two *painkillers.*")) == [
        ("Two patients.", "Two patients."), ("Two painkillers.", "Two *painkillers.*")]
