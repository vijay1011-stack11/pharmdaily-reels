# pharmdaily-reels

[![CI](https://github.com/vijay1011-stack11/pharmdaily-reels/actions/workflows/ci.yml/badge.svg)](https://github.com/vijay1011-stack11/pharmdaily-reels/actions/workflows/ci.yml)

Code-driven pipeline that turns a short pharmacology script into a narrated, captioned 1080×1920 reel for [@pharm._daily](https://instagram.com/pharm._daily), the Instagram companion to [PharmDaily](https://pharmdaily.vercel.app), a free pharmacology notes site for BDS and MBBS students.

No video editor is involved. Each reel is a script, an animated HTML scene and a render command.

> **Status:** work in progress. All seven reel formats now run on one shared core (see [Roadmap](#roadmap)).

## How it works

```
script ──► gen-voice.py ──► vo.wav + cfg.json ──► scene.html ──► render.py ──► reel.mp4
           (Kokoro TTS,      (scene cuts,          (HTML/SVG/     (headless Chromium
            caption timing)   caption timings)      Three.js)      frames → ffmpeg)
```

1. **Voice.** Each sentence goes through [Kokoro](https://github.com/thewh1teagle/kokoro-onnx) (offline ONNX TTS). Drug names that it mispronounces are overridden with IPA.
2. **Caption timing.** No forced aligner is used. Word and phrase boundaries are first estimated from phoneme counts, then snapped to silences detected in the generated audio.
3. **Scenes.** Animations are keyed to spoken words rather than fixed timestamps, so editing the script retimes the whole video.
4. **Render.** Chromium steps through the page frame by frame. ffmpeg muxes the frames with the voice track and normalises loudness to −14 LUFS.

## Reel formats

| Format | Visual style | What it's for |
|---|---|---|
| Drug of the Day | Dark cards, chips, progress bar, or a custom animated scene per drug | One drug: mechanism, uses, adverse effects |
| Q&A Quiz | Countdown ring, answer reveal | 3 exam-style questions |
| Split | Side-by-side comparison | Two drugs, two patients |
| Blocky 3D Story | Three.js blocky characters | Story-driven explainers (e.g. grapefruit + CYP3A4) |
| Case File | Blocky 3D, MCQ scenario | Clinical case with a pause to answer |
| Guess the Drug | 3 clues + countdown | Guess the drug before the reveal |
| Wiring | Animated SVG blueprint | Analogies (e.g. general vs local anaesthesia) |

## Make a reel

```bash
python -m reels list                                  # formats and episodes
python -m reels build dotd vancomycin                 # -> formats/dotd/episodes/vancomycin/vancomycin.mp4
python -m reels build dotd gtn --stills 5,12,26       # quick PNG check before a full render
python -m reels build gtd atropine --voice-only       # just vo.wav + cfg.json
python -m reels build blocky grapefruit               # needs: cd formats/blocky && npm install
python -m reels build --all --voice-only              # every episode, about 4 minutes
python -m reels new dotd amlodipine --from atorvastatin   # start a new episode
python -m reels cover dotd vancomycin                # -> cover.png + cover_grid.png
python -m reels cover --all
```

Formats: `dotd`, `qa`, `split`, `gtd`, `wiring`, `blocky` (Case File is `blocky case-file-01`).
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

## Requirements

- Python 3.10+
- ffmpeg on `PATH`
- Kokoro model files `kokoro-v1.0.onnx` and `voices-v1.0.bin` from the [kokoro-onnx releases](https://github.com/thewh1teagle/kokoro-onnx/releases) (`model-files-v1.0`). They are not committed.

```bash
pip install -r requirements.txt
playwright install chromium
```

## Tests

```bash
pip install -r requirements-dev.txt
pytest -m "not browser"     # 67 tests, about a second: core, CLI, every episode script
pytest -m browser           # 3 end-to-end tests: stills, a real mp4, a cover (needs Chromium + ffmpeg)
ruff check .
```

The fast tests don't need the Kokoro model or a browser: speech is replaced by synthetic
tones and a fake voice. The browser tests render a tiny scene whose colour follows `t`,
so each frame is checked by one pixel.

CI (GitHub Actions) runs lint, the fast tests on Python 3.10–3.13, and the browser tests
on every push and pull request.

## Roadmap

- [x] Repo setup
- [x] `core/voice.py`: shared TTS wrapper and pronunciation overrides
- [x] `core/captions.py`: one caption-timing algorithm for phrase and word captions
- [x] `core/render.py`: shared Chromium → ffmpeg renderer
- [x] Drug of the Day: `formats/dotd` (Atorvastatin on the card template, GTN and Vancomycin with custom animated scenes; episodes can override pacing in `script.yaml`)
- [x] Q&A Quiz: `formats/qa` (3 questions, countdown ticks + ding)
- [x] Split: `formats/split` (Aspirin vs Paracetamol, side-by-side patients + verdict table)
- [x] Guess the Drug: `formats/gtd` (Atropine, word-highlight captions + 3-2-1 countdown)
- [x] Wiring: `formats/wiring` (general vs local anaesthesia as an animated blueprint)
- [x] Blocky 3D: `formats/blocky` (grapefruit + CYP3A4 story, Three.js via `npm install`, WebGL render)
- [x] Case File: `formats/blocky/episodes/case-file-01` (reuses the Blocky pipeline with its own pacing: silent MCQ timer, answer left for the comments)
- [x] Scripts as YAML instead of Python lists (`core/script.py`)
- [x] Single CLI: `python -m reels build dotd amlodipine` (`reels/cli.py`)
- [x] Shared cover generator (`core/cover.py`, `python -m reels cover`)
- [x] Unit tests for `core/` and the CLI (`tests/`, pytest)
- [x] GitHub Actions CI: lint, tests on Python 3.10–3.13, end-to-end render (`.github/workflows/ci.yml`)
- [ ] README diagram + demo GIFs

## Content

Scripts follow KD Tripathi's *Essentials of Medical Pharmacology* and are checked by a BDS student before posting. Reels are educational and not medical advice.

## License

Code: MIT. See [LICENSE](LICENSE).
