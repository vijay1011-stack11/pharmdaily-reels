# Contributing

This guide covers the two things people add most: a new **episode** of an existing format, and a new **format**.
For what the pipeline does end to end, read the [README](README.md) first.

## Ground rules

- **Pharmacology content is reviewed before it is posted.** Every script follows KD Tripathi's
  *Essentials of Medical Pharmacology*, and a BDS student checks the wording, facts and captions.
  Don't merge a new or changed script (`lines:`, captions, cover titles) without that review.
- Code changes come with tests, and are merged only when CI is green.
- One change per pull request. Engineering work is listed in [BACKLOG.md](BACKLOG.md).
- Open issues from a form (bug report, engineering task, or content change for script wording,
  which goes to the reviewer). Pull requests start from `.github/pull_request_template.md`:
  link the issue, tick the checks you ran, and say whether any pharmacology content changed.

## Setup

```bash
pip install -r requirements.txt -r requirements-dev.txt
playwright install chromium
python -m reels doctor        # ffmpeg, Chromium, the Kokoro model, Blocky's and Court's node_modules
```

The Kokoro model files are only needed to generate speech; the tests run without them.
Before you push, run what CI runs:

```bash
ruff check .
mypy
pytest -m "not browser"
pytest -m browser
```

## Add an episode

An episode is one folder in `formats/<format>/episodes/<name>/` with two files:

| File | What it holds |
|---|---|
| `script.yaml` | what is said (`lines:` or `segments:`), the voice, pacing, pronunciations (`ph:`) and the cover |
| `scene.html` | how it looks: draws the frame for time `t` from `window.CFG` |

1. **Copy an episode that looks like the one you want.**

   ```bash
   python -m reels new dotd amlodipine --from atorvastatin
   ```

   This copies `script.yaml` and `scene.html` (not the generated `vo.wav`, `cfg.json`, `.mp4` or `.png` files).

2. **Edit `script.yaml`.** Each format's `build.py` docstring says which shape `lines:` has.
   Phrase captions split a sentence with ` / `; `[spoken|display]` is said one way and captioned another,
   and `*word*` is highlighted:

   ```yaml
   lines:
     - - "Each chunk / [becomes one caption.|becomes *one caption.*]"
   ```

   A word Kokoro gets wrong goes in `core/pronunciations.yaml` (shared by every episode) or, for this
   episode only, under `ph:`.

3. **Edit `scene.html`** if the episode has its own look. Element ids used by the cover's `hide:` list must exist.

4. **Check it, then build it in small steps:**

   ```bash
   python -m reels check dotd amlodipine                    # syntax, render(t), cover ids; no model needed
   python -m reels build dotd amlodipine --voice-only       # vo.wav + cfg.json
   python -m reels build dotd amlodipine --stills 2,8,15    # a few PNGs
   python -m reels build dotd amlodipine                    # the reel
   python -m reels cover dotd amlodipine                    # cover.png + cover_grid.png
   python -m reels srt dotd amlodipine                      # captions for Instagram's upload
   ```

The episode tests pick a new folder up automatically: `pytest -m "not browser"` loads its script and
checks it like `reels check` does, so no new test is needed for an episode.

## Add a format

A format is a folder in `formats/` with a `build.py`. `python -m reels` finds it by that file; nothing else
needs registering. The smallest working one is [`formats/example`](formats/example), which is there to be copied:

```
formats/example/
├── __init__.py
├── build.py                     script.yaml -> vo.wav + cfg.json, then render scene.html
└── episodes/
    └── hello/
        ├── script.yaml          placeholder text, not a reel to post
        └── scene.html
```

```bash
python -m reels build example hello --stills 1,3,5
```

### What `build.py` must provide

- **A docstring whose first line starts with the format's name and a colon.** `reels list` shows the text
  before the colon (`"""Example: the smallest working format ..."""` is listed as *Example*).
- **`main(argv)`**, which takes the episode folder followed by the builder options, and supports at least
  `-o OUT`, `--voice-only` and `--stills T1,T2,...`. `reels build`, `reels cover` and `reels srt` call it as
  `main([folder, *options])`; `cover` and `srt` call it with `--voice-only` when `cfg.json` is missing.
- **`vo.wav` and `cfg.json` in the episode folder.** `cfg.json` must have `T` (total length in seconds).
  The rest of its layout is up to the format, but `reels srt` reads captions from `CAP`
  (`[[start, end, "text", scene], ...]`, one phrase each, or one word each when `CUTS` is there too),
  so keep that layout if the format has captions.
- Optional: **`RENDER_OPTS`**, a dict passed to `core.render.render` and `core.cover.cover`, e.g.
  `dict(webgl=True, root=FORMAT_DIR)` for a Three.js scene (see `formats/blocky/build.py`).

The example's `build_voice` shows the usual steps, all from `core/`:

```python
script = load(folder)                                 # core.script: script.yaml -> script.LINES, ...
voice = Voice(script.VOICE, speed=..., overrides=...)  # core.voice: Kokoro + pronunciations + cache
clip = voice.say("Each chunk becomes one caption.")   # one sentence
edges = time_chunks(clip, chunks, voice)              # core.captions: where each chunk starts and ends
Voice.write(folder / "vo.wav", placed, total)         # clips laid out at their start times
render(folder / "scene.html", out, stills=...)        # core.render: Chromium frames + ffmpeg
```

Pacing (gaps between sentences and scenes, how long the end holds) is the part formats differ in; keep it in
constants at the top of `build.py`.

**Music and sound effects** need nothing in `build.py` beyond one call after the voice:
`mix.apply(folder, script)` writes `mix.wav` when the episode's `script.yaml` has a `mix:` block (see the
README), and `core.render` picks it up. Cue times are paths into your `cfg.json` (`SC.2.0`, `rounds.0.cd`), so
give the moments a sound should land on a place in `cfg.json`.

### What `scene.html` must provide

- A 1080×1920 page that defines **`window.render(t)`** (or `window.renderAt(t)`) and draws the frame for time
  `t` in seconds. Draw each frame from `t` alone: frames are drawn on two pages at once, so a frame can't
  rely on the one before it.
- `core/render.py` serves the episode folder over HTTP, sets `window.CFG` (the contents of `cfg.json`) and
  `window.__RENDER = true` before the page loads, and waits for web fonts.
- If the page needs time to get ready (models, textures), set `window.READY = false` at the start and `true`
  when it is done; the renderer waits for it.
- Keep fonts and libraries in the folder (see `formats/gtd/episodes/atropine/fonts/`), not on a CDN, so a
  render doesn't depend on the network.

### Tests for a new format

The episode tests (`tests/test_script.py`, `tests/test_check.py`) cover its episodes automatically. Add a test
file for the builder itself, like [`tests/test_example_format.py`](tests/test_example_format.py): it replaces
`Voice` with a fake that returns tones, so the timing and `cfg.json` layout are checked without Kokoro, and
draws the scene in Chromium under `@pytest.mark.browser`.
