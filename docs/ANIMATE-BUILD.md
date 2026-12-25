# /animate Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Turn a script into a finished animated vertical reel, in a character story or paper collage look, with or without a voice, in English or Malayalam.

**Architecture:** `studio/animate.py` turns `reels/animated/<name>/reel.yaml` into the same plan dictionary that `reel.plan()` returns, plus `scenes`. `make.py` picks the footage path or the script path, and everything after that (captions, end card, sound mix, checks, final) is shared. Scenes are HTML files mounted in the HyperFrames page. Claude makes ElevenLabs sounds through the connected tools and saves files; Python never goes online.

**Tech Stack:** Python 3 (unittest), HyperFrames 0.8.159, GSAP 3.14.2, FFmpeg, ElevenLabs connector.

**Spec:** [ANIMATE-PLAN.md](ANIMATE-PLAN.md)

## Global Constraints
- 1080x1920, 30 fps, loudness about -14 LUFS, as `make.check` already enforces.
- Languages: `en`, `ml`. Looks: `story`, `collage`. Voices: `elevenlabs`, `recording`, `kokoro`, `none`.
- Malayalam is never split into letters. Within a Malayalam line, words light up as a group.
- Scenes depend only on time: no unseeded random numbers, timers or network.
- Text at least 40 px and outside the Instagram and YouTube button areas.
- No ElevenLabs call before the user says yes to that reel's sound list. Never repeat a call to retry.
- Vendored skills stay in `vendor/hyperframes/`, pinned to `v0.8.159` (`mascot-rig`: commit `a126cc7896f3b0c51b93257f87a1dc9071c550fe`), with their licence.
- Run `.venv/bin/python -m unittest discover tests` after every task.
- Commit only when the user asks. The working tree already holds other unfinished changes: never include them.

## Review Focus
1. A recording with too few or too many pauses: stop and name the unclear part (Task 3).
2. A voice line changed after the preview: the final must be refused (Task 5).
3. `/finish animated`: refused, nothing moved (Task 5).
4. A long Malayalam word wider than the screen: made smaller, never split or cut off (Task 4).
5. A reel with no voice and no music: the loudness check must not fail on near silence (Task 4).

---

### Task 1: Look test (throwaway)
**Files:** scratch folder only, plus `vendor/hyperframes/` and one `.gitignore` line.

- [x] Add the pinned skills to `vendor/hyperframes/` and ignore `vendor/`.
- [x] Draw one 8-second character scene and one 8-second collage scene, both on the same Malayalam line.
- [x] Look at stills from each. At most three rounds of fixes.
- [x] Show the user the clips without sound, with the ElevenLabs list and its cost. Wait for a yes.
- [ ] Add two voices and the effects, and show the clips again.
- [ ] Record what the user liked in `story.md` and `collage.md` notes. **Stop here until they choose.**

**Learned from the test (25 December 2026):**
- `eleven_v4` returned a start and end time for each Malayalam word, in the finished run's status (`media[].words`). The times matched the pauses measured in both voices. Save them beside each voice file and time words from them; keep line timing for recordings.
- On the free plan, only 3 of 8 generations sent together were accepted. Start them a few at a time, and stop when it says it is busy.
- The free plan asks for credit to elevenlabs.io on sound effects. Read the full terms before a real reel.

### Task 2: Read the script and time the lines
**Files:** Create `studio/animate.py`, `tests/test_animate.py`. Modify `studio/__main__.py`.

**Interfaces, produces:**
- `new(script: Path, name: str, look: str, language: str, voice: str) -> Path`
- `load(d: Path) -> dict`: the checked recipe
- `reading_time(text: str, language: str) -> float`
- `timeline(spec: dict, spoken: dict[str, float]) -> list[dict]`: each line with `id`, `text`, `a`, `b`

- [x] Write failing tests:
```python
def test_reading_time(self):
    self.assertAlmostEqual(animate.reading_time("one two three four", "en"), 1.7)
    self.assertGreater(animate.reading_time("ഒന്ന് രണ്ട് മൂന്ന് നാല്", "ml"), 1.7)

def test_silent_lines_follow_each_other(self):
    t = animate.timeline(self.spec(voice="none", lines=[("l1", "one two three four"), ("l2", "five", 3)]), {})
    self.assertAlmostEqual(t[1]["a"], t[0]["b"])
    self.assertAlmostEqual(t[1]["b"] - t[1]["a"], 3)

def test_spoken_length_wins(self):
    t = animate.timeline(self.spec(voice="recording", lines=[("l1", "hello")]), {"l1": 2.4})
    self.assertGreaterEqual(t[0]["b"] - t[0]["a"], 2.4)

def test_mistakes(self):   # unknown look, unknown language, repeated line id, scene naming a missing line
    for bad in self.bad_specs():
        with self.assertRaises(StudioError): animate.load(bad)
```
- [x] Run them: they fail because `animate` does not exist.
- [x] Implement. Reading time is `0.5 + 0.3 * words`, times 1.4 for Malayalam. Times round to whole frames. `kokoro` with `ml` fails with a plain message.
- [x] Add `studio animate new <script> --name --look --language --voice`. Refuse a name that exists.
- [x] Run all tests: pass.

### Task 3: Voice files
**Files:** Create `studio/voice.py`. Test `tests/test_animate.py`.

**Interfaces, produces:**
- `pieces(wav: Path) -> list[tuple[float, float]]`: stretches of speech between pauses
- `take(d: Path, source: Path, lines: list[dict]) -> dict[str, float]`: writes `voice/<id>.wav`, returns lengths
- `lengths(d: Path, lines: list[dict]) -> dict[str, float]`

- [x] Write failing tests with generated tones and silences: three tones and three lines give three files; two tones and three lines raise `StudioError` naming both counts and the piece times; a folder with one file per line id is accepted; a missing file is named.
- [x] Run them: fail.
- [x] Implement. Pauses are 0.45 s or longer, found relative to the recording's own loudness. Each piece is levelled to -16 LUFS with 0.08 s kept at either end.
- [x] Add `studio animate voice <name> <file or folder>`.
- [x] Run all tests: pass.

### Task 4: Draw it and mix it
**Files:** Modify `studio/make.py` (`build`, `sheet`), `studio/compose.py` (`build`), `studio/sound.py` (`mix`). Test `tests/test_animate.py`, `tests/test_studio.py`.

**Interfaces, consumes:** `animate.load`, `animate.timeline`, `voice.lengths`.
**Produces:**
- `animate.plan(d: Path) -> dict`: the keys of `reel.plan()`, with `keeps=[]` and `scenes=[{path, t, end, cues}]`
- `make.plan_of(d: Path) -> dict`: `animate.plan` for `reels/animated/*`, otherwise `reel.plan`
- `compose.build(p, spans, bdir)`: when `p["scenes"]` exists, no base video and one mounted layer per scene
- `sound.mix(p, src, out)`: `src=None` means no episode sound
- `studio animate storyboard <name>`: writes `storyboard.jpg`, one labelled still per scene

- [x] Write failing tests: cue time equals line start plus `shift`; a cue outside its scene fails; the page has no `<video id="base"`; Malayalam caption lines are one group with no per-word highlight; a too-wide Malayalam word shrinks; a scene using `Math.random`, `setTimeout`, `fetch` or `http` is refused.
- [x] Write a failing sound test: with no voice and no music, a pop at 1.0 s is present in the mix and `make.check` gives no loudness problem.
- [x] Run them: fail.
- [x] Implement. For a reel with no voice and no music, `check` keeps the peak limit and skips the loudness range.
- [x] Render a 4-second fixture reel and look at it.
- [x] Render one ordinary podcast reel fixture: its page is unchanged apart from file paths.
- [x] Run all tests: pass.

### Task 5: Undo, approval and clean-up stay safe
**Files:** Modify `studio/reel.py` (`signature`, `state`, `remember`, `restore`), `studio/finish.py` (`find_episode`). Test `tests/test_studio.py`, `tests/test_finish.py`.

**Interfaces, produces:** `reel.parts(d: Path) -> list[Path]`: every file that makes up a version (`scenes/*.js`, `scenes/*.html`, `voice/*`, `audio/*`).

- [x] Write failing tests: changing a voice, effect, music, scene or cast file changes the signature; undo brings back an earlier HTML scene and voice line; `find_episode("animated")` raises `StudioError` and leaves every file in place.
- [x] Run them: fail.
- [x] Implement. Copies of voice and audio in `versions/` are stored once per different file, so old versions don't fill the disk.
- [x] Run all tests: pass.

### Task 6: The `/animate` skill
**Files:** Create `.claude/skills/animate/SKILL.md`, `story.md`, `collage.md`. Modify `setup.sh`, `.claude/skills/setup/SKILL.md`, `studio/__main__.py` (`doctor`), `.gitignore`, `README.md`, `CLAUDE.md`, `docs/ROADMAP.md`.

- [x] Write `SKILL.md` with the six stages from the spec, each approval point, the ElevenLabs list and yes, and the parts of the vendored skills to ignore (updates, sign-in, usage notes, helpers).
- [x] Write the two look guides from the approved look tests, including the cast and the paper rules.
- [x] Add a small sparse, pinned download to `setup.sh`. Running it twice changes nothing.
- [x] `doctor` reports the vendored skills in plain words.
- [x] Ignore `vendor/`, `assets/cast/`, `assets/sfx/library/`. Check with `git check-ignore`.
- [x] Run all tests and `./bin/studio doctor`: pass.

### Task 7: Two real reels
- [ ] Without a voice: a real 30-second script, script to final, in the look the user prefers.
- [ ] With an ElevenLabs voice: a Malayalam script in the other look.
- [ ] A short English line with a recording, to prove the free path.
- [ ] The user approves each storyboard and preview. Fix what they raise, then update the look guides.

## Changed while building
- `mascot-rig` is not installed by setup. Our own characters from the look test (`cast/boy.js`, `cast/grandmother.js`) do that job and match the approved look.
- Scenes are one `draw(t, cues, tools)` function, not free-form pages. It is simpler to write and can be tested before a render.
- A cue can also land on a word, or on a second within the scene.
- ElevenLabs word times are used when they are saved beside the voice, so Malayalam captions can light up word by word. A recording without word times shows whole lines.
