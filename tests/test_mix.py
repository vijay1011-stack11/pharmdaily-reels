"""core/mix.py: synthesised sounds, music bed, ducking, cue times from cfg.json and mix.wav."""
import json

import numpy as np
import pytest
import soundfile as sf

from conftest import hush, tone
from core import mix
from core.voice import SR as VOICE_SR

# --- sounds ---------------------------------------------------------------------------


@pytest.mark.parametrize("name", sorted(mix.SOUNDS))
def test_every_sound_is_short_finite_and_peaks_at_one(name):
    a = mix.SOUNDS[name]()
    assert 0 < len(a) <= 2 * mix.SR
    assert np.isfinite(a).all()
    assert float(np.abs(a).max()) == pytest.approx(1.0)


@pytest.mark.parametrize("name", sorted(mix.SOUNDS))
def test_sounds_are_the_same_every_build(name):
    assert np.array_equal(mix.SOUNDS[name](), mix.SOUNDS[name]())


def test_sounds_take_options():
    assert len(mix.whoosh(seconds=1.0)) == mix.SR
    low, high = mix.pluck(freq=220), mix.pluck(freq=880)
    crossings = [int((np.diff(np.sign(x)) != 0).sum()) for x in (low, high)]
    assert crossings[1] > 3 * crossings[0]


def test_hz_of_midi_notes():
    assert mix.hz(69) == 440
    assert mix.hz(81) == pytest.approx(880)


def test_band_removes_frequencies_outside_the_band():
    t = np.arange(mix.SR) / mix.SR
    low, high = np.sin(2 * np.pi * 100 * t), np.sin(2 * np.pi * 5000 * t)
    kept = mix.band(low + high, 1000)
    assert np.abs(kept - high).max() < 0.05


# --- placing, bed, ducking, mixdown -------------------------------------------------------


def test_place_adds_with_gain_and_cuts_at_the_edges():
    buf = np.zeros(10)
    mix.place(buf, 8 / mix.SR, np.ones(5), 0.5)
    mix.place(buf, -2 / mix.SR, np.ones(4))
    assert buf.tolist() == [1, 1, 0, 0, 0, 0, 0, 0, 0.5, 0.5]


def test_bed_is_silent_outside_its_span():
    b = mix.bed(4.0, 120, [[57, 60, 64]], start=1.0, end=3.0)
    assert len(b) == 4 * mix.SR
    assert np.abs(b[:mix.SR]).max() == 0
    assert np.abs(b[mix.SR:3 * mix.SR]).max() > 0.1
    assert np.abs(b[int(3.6 * mix.SR):]).max() < 0.01        # only short decays after the end


def test_bed_without_drums_or_chords():
    assert np.abs(mix.bed(1.0, 120, [])).max() == 0
    assert np.abs(mix.bed(2.0, 120, [[60, 64, 67]], drums=False)).max() > 0


def test_envelope_is_a_moving_average():
    x = np.concatenate([np.zeros(mix.SR), np.ones(mix.SR)])
    env = mix.envelope(x, 0.1)
    assert env[mix.SR // 2] == 0 and env[-mix.SR // 2] == pytest.approx(1)


def test_duck_lowers_music_only_while_the_voice_speaks():
    voice = np.concatenate([np.zeros(mix.SR), np.full(mix.SR, 0.5)])
    g = mix.duck(voice, depth=0.4)
    assert g[mix.SR // 2] == pytest.approx(1)
    assert g[-mix.SR // 2] == pytest.approx(0.6)


def test_resample_speech_to_48k():
    x = np.sin(np.arange(VOICE_SR) * 0.01)
    y = mix.resample(x, VOICE_SR)
    assert len(y) == mix.SR
    assert y[::2][:1000] == pytest.approx(x[:1000], abs=1e-9)
    assert len(mix.resample(x, mix.SR)) == len(x)                 # already at the mix rate


def test_mixdown_peaks_at_the_target_and_fades_the_background():
    n = 3 * mix.SR
    voice = np.zeros(n)
    voice[:mix.SR] = 0.3 * np.sin(np.arange(mix.SR) * 0.05)
    music = np.full(n, 0.5)
    out = mix.mixdown(voice, music, None, music_gain=1.0, fade=1.0)
    assert float(np.abs(out).max()) == pytest.approx(mix.PEAK)
    assert abs(out[-1]) < 1e-3                              # faded out
    assert abs(out[int(1.5 * mix.SR)]) > abs(out[int(2.9 * mix.SR)])


def test_mixdown_of_silence_stays_silent():
    assert np.abs(mix.mixdown(np.zeros(100))).max() == 0


def test_write_is_48k_stereo(tmp_path):
    path = mix.write(tmp_path / "m.wav", np.zeros(mix.SR))
    data, sr = sf.read(path)
    assert sr == 48000 and data.shape == (mix.SR, 2)


# --- cue times and the mix: block ---------------------------------------------------------

CFG = {"SC": [[0, 2.5], [2.5, 6]], "CAP": [[0.2, 1.0, "a", 0], [1.0, 2.2, "b", 0]],
       "rounds": [{"cd": 1.0, "rv": 2.8}, {"cd": 4.0, "rv": 5.8}], "T": 6.0}


@pytest.mark.parametrize("at, expected", [
    (1.5, 1.5), (2, 2.0), ("SC.1.0", 2.5), ("SC.1.0-0.12", 2.38), ("CAP.1.0 + .26", 1.26), ("T", 6.0),
])
def test_resolve_seconds_and_cfg_paths(at, expected):
    assert mix.resolve(at, CFG) == pytest.approx(expected)


def test_resolve_reads_the_item_first():
    assert mix.resolve("cd+0.1", CFG, CFG["rounds"][1]) == pytest.approx(4.1)
    assert mix.resolve("SC.1.0", CFG, CFG["rounds"][1]) == 2.5   # falls back to cfg.json


@pytest.mark.parametrize("at, message", [
    ("SC.9.0", "not in cfg.json"), ("SC.1", "not a number"), ("SC 1", "bad cue time"), (True, "bad cue time"),
])
def test_resolve_errors(at, message):
    with pytest.raises(ValueError, match=message):
        mix.resolve(at, CFG)


def test_cue_times_with_each_and_repeat():
    cue = {"sound": "tick", "each": "rounds", "at": "cd", "repeat": 3, "step": 0.3}
    assert mix.cue_times(cue, CFG) == pytest.approx([1.0, 1.3, 1.6, 4.0, 4.3, 4.6])
    assert mix.cue_times({"sound": "pop", "at": "CAP.0.0"}, CFG) == [0.2]


def test_cue_each_must_be_a_list():
    with pytest.raises(ValueError, match="not a list"):
        mix.cue_times({"sound": "pop", "each": "T", "at": 0}, CFG)


def test_problems_of_a_good_block_is_empty():
    spec = {"music": {"bpm": 112, "chords": [[57, 60, 64]], "from": "SC.1.0", "gain": 0.3},
            "cues": [{"sound": "whoosh", "at": "SC.1.0-0.12", "gain": 0.5, "args": {"seconds": 0.4}}],
            "fx_gain": 0.4, "duck": 0.5, "fade": 1.0}
    assert mix.problems(spec) == []


@pytest.mark.parametrize("spec, message", [
    ([], "must be a mapping"),
    ({"bogus": 1}, "unknown key 'bogus'"),
    ({"music": {"bpm": 0, "chords": [[60]]}}, "bpm must be a positive number"),
    ({"music": {"bpm": 100, "chords": [60, 64]}}, "chords must be a list of MIDI-note lists"),
    ({"music": {"bpm": 100, "chords": [[60]], "tempo": 1}}, "mix.music: unknown key 'tempo'"),
    ({"cues": {"sound": "pop"}}, "cues must be a list"),
    ({"cues": [{"sound": "kazoo", "at": 1}]}, "unknown sound 'kazoo'"),
    ({"cues": [{"sound": "pop"}]}, "missing at"),
    ({"cues": [{"sound": "pop", "at": "a b"}]}, "bad time 'a b'"),
    ({"cues": [{"sound": "pop", "at": 1, "when": 2}]}, "unknown key 'when'"),
    ({"cues": ["pop"]}, "must be a mapping"),
    ({"cues": [{"sound": "pop", "at": True}]}, "bad time True"),
])
def test_problems(spec, message):
    assert any(message in p for p in mix.problems(spec)), mix.problems(spec)


# --- building mix.wav ---------------------------------------------------------------------


@pytest.fixture
def episode(tmp_path):
    voice = np.concatenate([tone(1.0), hush(1.5), tone(2.0)])
    sf.write(tmp_path / "vo.wav", voice, VOICE_SR)
    (tmp_path / "cfg.json").write_text(json.dumps(CFG))
    return tmp_path


def test_build_writes_mix_wav_as_long_as_the_reel(episode, capsys):
    spec = {"music": {"bpm": 112, "chords": [[57, 60, 64]], "from": "SC.1.0"},
            "cues": [{"sound": "whoosh", "at": "SC.1.0-0.12"}, {"sound": "tick", "each": "rounds", "at": "cd"}]}
    path = mix.build(episode, spec)
    data, sr = sf.read(path)
    assert path == episode / "mix.wav" and sr == mix.SR and data.shape[1] == 2
    assert len(data) == int(CFG["T"] * mix.SR)
    assert "music + 3 sound cues" in capsys.readouterr().out


def test_build_places_a_cue_where_cfg_says(episode):
    spec = {"cues": [{"sound": "ding", "at": "SC.1.0-1.0", "gain": 1.0}], "fade": 0}
    data, _ = sf.read(mix.build(episode, spec))
    left = data[:, 0]
    gap = left[int(1.05 * mix.SR):int(2.45 * mix.SR)]       # voice is silent here, so only the cue
    onset = int(np.argmax(np.abs(gap) > 0.01)) / mix.SR + 1.05
    assert onset == pytest.approx(1.5, abs=0.01)


def test_build_refuses_a_bad_block(episode):
    with pytest.raises(ValueError, match="unknown sound"):
        mix.build(episode, {"cues": [{"sound": "kazoo", "at": 1}]})


def test_apply_only_builds_when_the_script_has_a_mix_block(episode):
    class Script:
        pass
    assert mix.apply(episode, Script()) is None and not (episode / "mix.wav").exists()
    s = Script()
    s.MIX = {"cues": [{"sound": "pop", "at": 0.5}]}
    assert mix.apply(episode, s) == episode / "mix.wav"
