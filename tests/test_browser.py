"""End-to-end checks of the Chromium side: stills, a real mp4, and a cover.

They use a tiny scene whose background colour follows t, so a frame can be checked
by one pixel. Skipped when Playwright's Chromium (or ffmpeg, for the video) is missing;
CI installs both and runs them with `pytest -m browser`.
"""
import json
import shutil
import subprocess

import numpy as np
import pytest

from conftest import tone

pytestmark = pytest.mark.browser

SCENE = """<!DOCTYPE html><html><head><style>
html,body{margin:0;width:1080px;height:1920px}
#stage{position:absolute;inset:0}#cap{position:absolute;top:100px;font:60px sans-serif}
</style></head><body><div id="stage"><div id="cap">caption</div></div><script>
// red for the first half second, then blue
window.render = t => { document.body.style.background = t < window.CFG.T / 2 ? '#ff0000' : '#0000ff'; };
render(0);
</script></body></html>"""


@pytest.fixture(scope="module")
def chromium():
    pw = pytest.importorskip("playwright.sync_api")
    try:
        with pw.sync_playwright() as p:
            p.chromium.launch().close()
    except Exception as e:  # browser not installed
        pytest.skip(f"Chromium not available: {e}")


@pytest.fixture
def episode(tmp_path, chromium):
    (tmp_path / "scene.html").write_text(SCENE)
    (tmp_path / "cfg.json").write_text(json.dumps({"T": 1.0}))
    sf = pytest.importorskip("soundfile")
    sf.write(tmp_path / "vo.wav", tone(1.0, amp=0.2), 24000)   # loudnorm needs some sound
    return tmp_path


def pixel(png, x=540, y=960):
    from PIL import Image
    return Image.open(png).convert("RGB").getpixel((x, y))


def test_stills_draw_the_requested_times(episode):
    pytest.importorskip("PIL")
    from core.render import render
    render(episode / "scene.html", episode / "out.mp4", stills=[0.1, 0.9])
    assert pixel(episode / "still_0.1.png") == (255, 0, 0)
    assert pixel(episode / "still_0.9.png") == (0, 0, 255)


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")
def test_video_has_right_length_size_and_audio(episode):
    from core.render import render
    out = episode / "out.mp4"
    render(episode / "scene.html", out)
    probe = json.loads(subprocess.run(
        ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(out)],
        capture_output=True, text=True, check=True).stdout)
    v = next(s for s in probe["streams"] if s["codec_type"] == "video")
    a = next(s for s in probe["streams"] if s["codec_type"] == "audio")
    assert (v["width"], v["height"], v["codec_name"]) == (1080, 1920, "h264")
    assert a["sample_rate"] == "48000"
    assert float(probe["format"]["duration"]) == pytest.approx(1.0, abs=0.1)


def test_cover_hides_ids_and_adds_title(episode):
    pytest.importorskip("PIL")
    from core.cover import cover
    out = cover(episode, {"t": 0.9, "hide": ["cap"], "title": "Hello *there*", "badge": "TEST"})
    assert pixel(out, 540, 300) == (0, 0, 255)          # background drawn at t=0.9
    assert (episode / "cover_grid.png").exists()
    from PIL import Image
    assert Image.open(out).size == (1080, 1920)
    assert Image.open(episode / "cover_grid.png").size == (1080, 1440)
    # the title block sits at top:1350 and is not plain background
    region = np.asarray(Image.open(out).convert("RGB").crop((300, 1360, 780, 1440)))
    assert (region != (0, 0, 255)).any()


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")
def test_span_renders_only_that_slice(episode):
    pytest.importorskip("PIL")
    from core.render import render
    out = episode / "part.mp4"
    render(episode / "scene.html", out, span=(0.6, 0.9))
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                "-of", "csv=p=0", str(out)], capture_output=True, text=True).stdout)
    assert dur == pytest.approx(0.3, abs=0.06)
    frame = episode / "f.png"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(out), "-frames:v", "1", str(frame)], check=True)
    r, g, b = pixel(frame)
    assert b > 200 and r < 60          # starts in the blue half, not at t=0 (red)


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")
@pytest.mark.parametrize("span", [None, (0.2, 0.8)])
def test_silent_voice_track_still_renders(episode, span):
    # loudnorm on pure silence gives NaN and ffmpeg fails; the renderer must skip it
    sf = pytest.importorskip("soundfile")
    sf.write(episode / "vo.wav", np.zeros(24000, np.float32), 24000)
    from core.render import render
    out = episode / "silent.mp4"
    render(episode / "scene.html", out, span=span)
    probe = json.loads(subprocess.run(
        ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(out)],
        capture_output=True, text=True, check=True).stdout)
    assert {s["codec_type"] for s in probe["streams"]} == {"video", "audio"}
    want = 1.0 if span is None else span[1] - span[0]
    assert float(probe["format"]["duration"]) == pytest.approx(want, abs=0.1)
