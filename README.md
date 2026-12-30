# pharmdaily-reels

[![CI](https://github.com/vijay1011-stack11/pharmdaily-reels/actions/workflows/ci.yml/badge.svg)](https://github.com/vijay1011-stack11/pharmdaily-reels/actions/workflows/ci.yml)

Code-driven pipeline that turns a short pharmacology script into a narrated, captioned 1080×1920 reel for [@pharm._daily](https://instagram.com/pharm._daily), the Instagram companion to [PharmDaily](https://pharmdaily.vercel.app), a free pharmacology notes site for BDS and MBBS students.

No video editor is involved. Each reel is a script, an animated HTML scene and a render command.

> **Status:** work in progress. All eight reel formats now run on one shared core (see [Roadmap](#roadmap)).

<table><tr>
<td><img src="docs/demo/dotd.gif" width="160" alt="Drug of the Day"></td>
<td><img src="docs/demo/qa.gif" width="160" alt="Q&A Quiz"></td>
<td><img src="docs/demo/split.gif" width="160" alt="Split"></td>
<td><img src="docs/demo/gtd.gif" width="160" alt="Guess the Drug"></td>
<td><img src="docs/demo/wiring.gif" width="160" alt="Wiring"></td>
<td><img src="docs/demo/blocky.gif" width="160" alt="Blocky 3D"></td>
</tr><tr>
<td align="center">Drug of the Day</td><td align="center">Q&amp;A Quiz</td><td align="center">Split</td>
<td align="center">Guess the Drug</td><td align="center">Wiring</td><td align="center">Blocky 3D</td>
</tr></table>

<sub>4.5-second slices of real episodes, made with <code>python tools/demo_gifs.py</code>.</sub>

## How it works

```mermaid
flowchart LR
    Y["script.yaml<br/><i>lines, voice, pacing, cover</i>"] --> L["core/script.py<br/>load + phrase syntax"]
    L --> V["core/voice.py<br/>Kokoro TTS + IPA overrides"]
    V --> C["core/captions.py<br/>phoneme estimate → snap to silences"]
    C --> J[("vo.wav<br/>cfg.json")]
    J --> S["scene.html<br/><i>HTML / SVG / Three.js</i><br/>window.render(t)"]
    S --> R["core/render.py<br/>headless Chromium, frame by frame"]
    R --> F["ffmpeg<br/>H.264 + AAC, −14 LUFS"] --> M(["reel.mp4"])
    S --> K["core/cover.py<br/>one frame + title"] --> P(["cover.png"])
    CLI{{"python -m reels"}} -.-> L
    CLI -.-> R
    CLI -.-> K
```

Each format (`formats/<name>/build.py`) only decides how its script turns into lines and
timings; voice, captions, rendering and covers are shared.

1. **Voice.** Each sentence goes through [Kokoro](https://github.com/thewh1teagle/kokoro-onnx) (offline ONNX TTS). Drug names that it mispronounces are overridden with IPA from one [shared dictionary](#pronunciations). Generated sentences are cached, so a rebuild only synthesises the lines that changed.
2. **Caption timing.** No forced aligner is used. Word and phrase boundaries are first estimated from phoneme counts, then snapped to silences detected in the generated audio.
3. **Scenes.** Animations are keyed to spoken words rather than fixed timestamps, so editing the script retimes the whole video.
4. **Render.** Chromium steps through the page frame by frame, on two pages at once: each page draws a contiguous half of the frames into its own video segment, and the halves are joined in order (about 1.3–1.6× faster on a 2-core machine; `--workers 1` turns it off). ffmpeg muxes the frames with the soundtrack (the voice, or voice + music + sound effects when the episode has a [mix](#music-and-sound-effects)) and normalises loudness to −14 LUFS (skipped when the voice track, or the rendered span of it, is silent, since loudnorm cannot measure silence).

## Reel formats

| Format | Visual style | What it's for |
|---|---|---|
| Drug of the Day | Dark cards, chips, progress bar, or a custom animated scene per drug | One drug: mechanism, uses, adverse effects |
| Q&A Quiz | Countdown ring, answer reveal | 3 exam-style questions |
| Split | Side-by-side comparison | Two drugs, two patients |
| Blocky 3D Story | Three.js blocky characters | Story-driven explainers (e.g. grapefruit + CYP3A4) |
| Case File | Blocky 3D, MCQ scenario | Clinical case with a pause to answer |
| Pharm Court | Three.js courtroom, exhibit papers, gavel strikes | Drug news: a drug on trial, exhibit by exhibit |
| Guess the Drug | 3 clues + countdown | Guess the drug before the reveal |
| Wiring | Animated SVG blueprint | Analogies (e.g. general vs local anaesthesia) |

## Make a reel

```bash
python -m reels list                                  # formats and episodes
python -m reels build dotd vancomycin                 # -> formats/dotd/episodes/vancomycin/vancomycin.mp4
python -m reels build dotd gtn --stills 5,12,26       # quick PNG check before a full render
python -m core.render formats/dotd/episodes/gtn/scene.html -o part.mp4 --span 3:7   # just seconds 3-7
python -m core.render formats/dotd/episodes/gtn/scene.html --workers 1   # one browser page instead of two
python -m reels build gtd atropine --voice-only       # just vo.wav + cfg.json
python -m reels build blocky grapefruit               # needs: cd formats/blocky && npm install
python -m reels build court metformin-on-trial        # needs: cd formats/court && npm install
python -m reels build --all --voice-only              # every episode, about 4 minutes
python -m reels new dotd amlodipine --from atorvastatin   # start a new episode
python -m reels cover dotd vancomycin                # -> cover.png + cover_grid.png
python -m reels cover --all
python -m reels srt dotd vancomycin                  # -> vancomycin.srt, captions for Instagram's upload
python -m reels timing dotd vancomycin               # -> timing.png: waveform, silences, caption boundaries
python -m reels check                                # validate every episode without rendering (or: check dotd gtn)
python -m reels doctor                               # is ffmpeg, Chromium, the Kokoro model, node_modules there?
```

Formats: `dotd`, `qa`, `split`, `gtd`, `wiring`, `blocky` (Case File is `blocky case-file-01`), `court`, plus `example`,
a minimal format that is only there to be copied (see [CONTRIBUTING.md](CONTRIBUTING.md)).
Each builder still runs on its own too, e.g. `python -m formats.dotd.build <episode folder>`.

Each episode is a folder with `script.yaml` (what is said, how captions split) and `scene.html` (how it looks).
A phrase-level sentence is one string with chunks split by ` / `; write a chunk as `[spoken|display]` to caption it differently from how it is said:

```yaml
voice: "af_heart"
speed: 1.1
lines:
  # 1 question
  - - "Which antibiotic is / [unsafe in pregnancy?|*unsafe* in pregnancy?]"
    - "COUNTDOWN"
    - "[C, tetracycline.|*C. Tetracycline*]"
```

`core/script.py` loads it (an older `script.py` still works if there is no YAML).

The cover is described in the same file and drawn by `core/cover.py` from one frame of the reel:

```yaml
cover:
  t: 4.3                            # frame to draw
  hide: [cap, prog]                 # element ids to hide
  title: "Which drug<br>causes *this?*"
  badge: DRUG OF THE DAY
  style: {top: 1385}                # presets: card, blueprint
```

`cover_grid.png` is the 3:4 crop Instagram shows on the profile grid, to check the title isn't cut off.

`reels srt` writes the same captions the scene shows as an `.srt` file (upload it with the reel for
accessible, translatable captions). Word-by-word captions are joined back into short lines.

### Debug caption timing

When a caption appears early or late, `reels timing <format> <episode>` saves `timing.png` next to the episode:
the voice track's waveform (10 seconds a row), the silences the caption timing snaps to shaded in orange, and every
caption's start line and span in alternating colours with its text underneath. A boundary that sits in the middle of
speech instead of on a silence is the one that was estimated, not snapped. It reads `vo.wav` and `cfg.json`, and
builds them first (`--voice-only`) if they are missing. `-o` writes the picture somewhere else.

### Check before building

`reels check` needs no voice model, browser or ffmpeg, and checks every episode in under a second. It reports:

- malformed `[spoken|display]` chunks or ` / ` separators, which would otherwise be spoken and captioned as typed
- a `scene.html` that doesn't define `window.render(t)` or `window.renderAt(t)`
- cover `hide` ids that don't exist in the scene

It exits with status 1 if any episode has a problem. The scene is read as text, not run, so an element id
that JavaScript builds from pieces isn't seen.

### Pronunciations

Words Kokoro gets wrong are listed once, for every episode, in `core/pronunciations.yaml` (word → IPA). Only whole
words match. An episode can override the list in its `script.yaml`:

```yaml
ph:
  gentamicin: "dʒˌɛntəmˈaɪsɪn"    # only in this episode
  paracetamol: null              # keep Kokoro's own pronunciation
```

Changing the shared file changes every episode that says the word, the next time it is built.

### Music and sound effects

An episode can add a music bed and sound effects under its voice with a `mix:` block in `script.yaml`.
Everything is synthesised by `core/mix.py` (no samples, nothing to license). The builder writes `mix.wav`
next to `vo.wav`, and the renderer uses it whenever it is at least as new as the voice track:

```yaml
mix:
  music: {bpm: 112, chords: [[57, 60, 64], [53, 57, 60]], from: SC.1.0, gain: 0.3}
  cues:
    - {sound: whoosh, at: SC.2.0-0.12, gain: 0.45}          # just before scene 2
    - {sound: pop, at: CAP.7.0, args: {freq: 600}}          # when caption 7 appears
    - {sound: tick, each: rounds, at: cd, repeat: 6, step: 0.3}   # every countdown
```

`at` is seconds, or a path into `cfg.json` with an optional offset (see `formats/dotd/episodes/metronidazole`), so cues move with the voice when the script
changes. With `each`, the path is read from every item of that list. Sounds: kick, hat, clap, pluck, chime, ding,
pop, tick, whoosh, riser, boom, splat, gavel, heartbeat. The music is lowered while the voice speaks (`duck`,
default 0.45), and music and effects fade out over the last `fade` seconds (default 1.1). `reels check` validates
the block.

### Voice cache

Each generated sentence is kept in `.cache/voice/` (not committed). Its key covers the phonemes (text with
pronunciations applied), voice, speed and model files, so after a script edit only the affected lines go
through Kokoro again. Changing pacing or captions needs no new speech at all. The model is still loaded, because
caption timing needs its phonemiser.

Delete the folder any time to free space. `REELS_VOICE_CACHE=off` disables the cache for a build, and
`REELS_VOICE_CACHE=<folder>` puts it somewhere else.

## Requirements

- Python 3.10+
- ffmpeg on `PATH`
- Kokoro model files `kokoro-v1.0.onnx` and `voices-v1.0.bin` from the [kokoro-onnx releases](https://github.com/thewh1teagle/kokoro-onnx/releases) (`model-files-v1.0`). They are not committed.

```bash
pip install -r requirements.txt
playwright install chromium
python -m reels doctor      # checks all of the above and prints a fix for anything missing
```

`doctor` exits with status 1 if something is missing. The Kokoro model is only needed for
voice, and `formats/blocky/node_modules` and `formats/court/node_modules` only for the Blocky and Court formats.

## Tests

```bash
pip install -r requirements-dev.txt
pytest -m "not browser"     # 295 tests, a few seconds: core, CLI, every episode script
pytest -m browser           # 12 end-to-end tests: stills, a real mp4, a span, a cover, silent voice, the example scene (needs Chromium + ffmpeg)
ruff check .
mypy                        # type-checks core/ and reels/ (settings in pyproject.toml)
pytest -m "not browser" --cov   # same tests with a coverage report for core/ and reels/
```

To run the same checks before each commit, install the hooks once:

```bash
pre-commit install          # then every `git commit` runs them on the staged files
pre-commit run --all-files  # or check the whole repo by hand
```

`.pre-commit-config.yaml` runs ruff (same rules as CI, from `pyproject.toml`), fixes missing or
extra newlines at the end of files and trailing whitespace (Markdown hard line breaks are kept),
and checks that YAML and TOML files parse. If a hook fixes a file, the commit stops: review the
change, `git add` it and commit again. `tests/test_precommit.py` applies the whitespace rules to
every tracked file, so CI catches them even without the hooks installed.

Coverage settings are in `pyproject.toml` (`[tool.coverage.*]`): missing lines are listed and
the run fails below 80%. That floor is for the fast tests alone; most of `core/render.py` and
`core/cover.py` is exercised by the browser tests instead. In CI the coverage table is also
written to the test job's summary page (Python 3.12).

Every function in `core/` and `reels/` has type hints; `mypy` runs with
`disallow_untyped_defs`, so a new function without them fails CI. `tests/test_typing.py`
checks the same thing without mypy, so the fast tests catch it too.

The fast tests don't need the Kokoro model or a browser: speech is replaced by synthetic
tones and a fake voice. The browser tests render a tiny scene whose colour follows `t`,
so each frame is checked by one pixel.

CI (GitHub Actions) runs lint and mypy, the fast tests with coverage on Python 3.10–3.13, and the browser tests
on every push and pull request.

## Roadmap

- [x] Repo setup
- [x] `core/voice.py`: shared TTS wrapper and pronunciation overrides
- [x] `core/captions.py`: one caption-timing algorithm for phrase and word captions
- [x] `core/render.py`: shared Chromium → ffmpeg renderer
- [x] Drug of the Day: `formats/dotd` (Atorvastatin on the card template, GTN, Vancomycin and Metronidazole with custom animated scenes; episodes can override pacing in `script.yaml`, including a different pause after each scene)
- [x] Q&A Quiz: `formats/qa` (3 questions, countdown ticks + ding)
- [x] Split: `formats/split` (Aspirin vs Paracetamol, side-by-side patients + verdict table)
- [x] Guess the Drug: `formats/gtd` (Atropine, word-highlight captions + 3-2-1 countdown)
- [x] Wiring: `formats/wiring` (general vs local anaesthesia as an animated blueprint)
- [x] Blocky 3D: `formats/blocky` (grapefruit + CYP3A4 story, Three.js via `npm install`, WebGL render)
- [x] Case File: `formats/blocky/episodes/case-file-01` (reuses the Blocky pipeline with its own pacing: silent MCQ timer, answer left for the comments)
- [x] Pharm Court: `formats/court` (Metformin on Trial: Three.js courtroom, a gavel strike before each exhibit and the verdict, the gavel sound as `mix:` cues)
- [x] Scripts as YAML instead of Python lists (`core/script.py`)
- [x] Single CLI: `python -m reels build dotd amlodipine` (`reels/cli.py`)
- [x] Shared cover generator (`core/cover.py`, `python -m reels cover`)
- [x] Unit tests for `core/` and the CLI (`tests/`, pytest)
- [x] Type hints across `core/` and `reels/`, checked by mypy in CI
- [x] GitHub Actions CI: lint, mypy, tests on Python 3.10–3.13, end-to-end render (`.github/workflows/ci.yml`)
- [x] README diagram + demo GIFs (`tools/demo_gifs.py`, slices rendered with `--span`)

What's next is in [BACKLOG.md](BACKLOG.md). How to add an episode or a new format is in [CONTRIBUTING.md](CONTRIBUTING.md).

## Content

Scripts follow KD Tripathi's *Essentials of Medical Pharmacology* and are checked by a BDS student before posting. Reels are educational and not medical advice.

## License

Code: MIT. See [LICENSE](LICENSE).
