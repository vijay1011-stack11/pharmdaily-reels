# Backlog

Engineering work for the pipeline, done one item per day, top to bottom.
Each item is one issue → branch → a few commits → PR; it is only merged when CI is green.

Rules for this list:
- Code, tests, tooling and docs only. **No new or changed pharmacology content**
  (scripts, captions, facts): that needs the BDS reviewer's approval first.
- Every item ships with tests (or a reason in the PR why it can't have one).
- Tick the item (`- [x]`, PR number) in the same PR.

## Next

- [x] Render: skip loudness normalisation when the voice track is silent (loudnorm turns pure silence into NaN and ffmpeg fails; found while writing the Day 17 tests) (#25)
- [x] `python -m reels doctor`: check ffmpeg, Playwright Chromium, the Kokoro model files and Blocky's node_modules, and say how to fix each one that is missing (#27)
- [x] Captions: export `cfg.json` captions to an `.srt` file (`python -m reels srt <format> <episode>`) for Instagram's caption upload and accessibility (#29)
- [x] Voice: cache generated speech per sentence (hash of text + voice + speed + overrides) so rebuilding after a small script edit only re-synthesises changed lines (#31)
- [x] `python -m reels check`: validate every episode without rendering: scene defines `render`/`renderAt`, cover `hide` ids exist in the scene, `[spoken|display]` syntax is well formed (#33)
- [x] Shared pronunciation dictionary `core/pronunciations.yaml`; episode `ph:` entries override it; remove duplicates across episodes (pronunciations only, no wording changes) (#35)
- [x] Render speed: render frames with two browser pages in parallel and stitch them in order; measure and record the speed-up in the PR
- [x] Type hints across `core/` and `reels/`, with mypy in CI (#39)
- [x] Test coverage report in CI (pytest-cov), coverage badge or summary in the job output (#41)
- [x] `CONTRIBUTING.md`: how to add an episode and how to add a new format, with a minimal example format (#43)
- [x] Pre-commit config (ruff, end-of-file, trailing whitespace) and a note in the README (#45)
- [x] GitHub issue and PR templates (#47)
- [x] Shared music + sound-effects mix: `mix:` block in script.yaml -> mix.wav, used by the renderer (#51)
- [x] Debug plot: `python -m reels timing <format> <episode>` saves a PNG of the waveform with caption boundaries and detected silences (#49)
- [ ] CLI: `--fps` and `--span` pass-through for `reels build`, with a quick `--preview` (half resolution, 15 fps)
- [ ] Render: retry a frame once if the page throws, and report the scene time that failed
- [ ] Cover: `reels cover --check` reports covers whose title falls outside the 3:4 grid crop, instead of eyeballing `cover_grid.png`
- [ ] Docs: `docs/scene-api.md` describing what a scene must provide (`window.render(t)`, `READY`, `CFG` fields per format)
- [ ] Episode template: `reels new --blank <format>` creates a minimal working episode from a template instead of copying a real one
- [ ] Release: tag `v0.1.0` with a changelog generated from merged PRs
