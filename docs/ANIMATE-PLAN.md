# Plan: `/animate`, reels made only from a script

Status: **approved 25 December 2026**. Build steps: [ANIMATE-BUILD.md](ANIMATE-BUILD.md).

## What it is
You give a script. You get a finished vertical reel in which everything is drawn and moving. No raw footage is needed.

**Why:** to publish ideas that were never filmed, with the same branding and approval steps as the podcast reels.

## What was decided

| Choice | Decision |
|---|---|
| Command | `/animate`, inside this studio |
| Looks | **Character story** and **paper collage** |
| Sound | **With a voice**, or **without a voice** (animated words, sound effects and optional music) |
| Audio source | **ElevenLabs** for the voice, sound effects and music. Your own recording is the free alternative for the voice |
| Languages | English and Malayalam. Others later |
| Skills | Use existing, stable skills. Add the ones that are missing |

Every look works with either kind of sound and either language.

### References
| Look | Reference | What to borrow |
|---|---|---|
| Character story | [Every fused bulb was a cannon](https://www.youtube.com/watch?v=7GQh1pGDJF4) | Kerala places, the same people throughout, clear feelings, warm light |
| Paper collage | [YouTube Wasn't Supposed to Be This](https://www.youtube.com/watch?v=dAsZbDzkWZc) | Cut-outs, pinned paper, headlines, circled numbers |

We borrow the style only. No drawings, pictures, characters or sounds are copied from them.

## How it works for you

```
/animate            paste the script, or name a text file
  1  Script         I check the length, opening line and facts. You approve the wording
  2  Choices        look, voice or no voice, language (only what you didn't already say)
  3  Storyboard     one still picture per scene. You approve before anything moves
  4  Voice          only if wanted: ElevenLabs, or your own recording
  5  Preview        you ask for changes in plain words
  6  Final          only after you approve. Never posted anywhere
```

### Script
- 20 to 60 seconds works best. English is roughly 2.5 words a second. For Malayalam, the length is estimated from the first recorded lines, because its words are longer.
- Your wording stays as it is unless you agree to a change. Facts I can't support are flagged, not put on screen.
- The script is split into short **lines**. One line is one idea, and each scene covers one to three lines.

### With a voice
| Voice | English | Malayalam | Cost and privacy |
|---|---|---|---|
| **ElevenLabs** (main) | yes | yes, several Malayalam voices are available | Uses your credits and sends the script online. Asks first, every reel |
| **Your own recording** | yes | yes | Free. Stays on this computer |
| **Kokoro** | yes | no | Free. Runs here after a one-time download, which asks first |

### Without a voice
The line appears as large moving words, and the drawings act it out. Each line stays on screen long enough to read: about half a second plus 0.3 seconds a word, longer for Malayalam. Sound effects land on visible actions. Music is optional.

### Sound effects and music
- Both come from ElevenLabs. Only a short description is sent ("soft paper tear", "warm, gentle guitar"), not the script.
- One yes per reel covers its voice, effects and music. Before asking, `/animate` lists what it will make and the credit cost, where ElevenLabs gives one.
- **Nothing is made twice.** Every sound is saved. Good effects are kept in a small library and reused, and only changed lines are made again.
- The studio's own simple effects (pop, swoosh, tick, hit) remain for small moments, and as the fallback if credits run out.
- Music is made without singing, a little longer than the reel, and is lowered automatically under a voice. Your own track can be used instead.
- Prompts never name an artist, song or film to imitate.
- What each file is, its prompt, voice and date are recorded in `audio/credits.yaml`. **Before publishing, check that your ElevenLabs plan allows your use**, especially if the reel earns money. The rules can differ for voice, effects and music.
- Voices are chosen by you after hearing samples. No real person's voice is cloned without their permission.

## Malayalam: the main risk
I tested the speech models on this Mac with three clips from finished reels. The fast model gave nonsense on all three. The larger model was tried on one, and also failed. The clips had music or effects in them, so this is not a full test, but it is bad enough not to depend on.

So `/animate` never needs the computer to *understand* Malayalam. It already has the script:
- **AI voice:** each line is made as its own sound file, so its start and end are known exactly.
- **Your recording:** one recording per line, or one recording with a clear pause between lines. The studio finds the pauses. If the number of pieces doesn't match the number of lines, it stops and shows which part is unclear. It does not guess.
- Scenes and drawings are timed to **lines**. Inside a Malayalam line, words are lit up as a group, because exact word times would be a guess. ElevenLabs voices are the exception: they come with a time for each word (found in the look test), so words can land exactly when spoken.
- English recordings use the word timing the studio already has.

**Lettering:** joined Malayalam letters must never be split apart when words animate, so Malayalam moves word by word, never letter by letter. The studio already falls back to the Baloo Chettan 2 font on this Mac. You check the spelling on the storyboard.

Captions use the script's own language. English captions under a Malayalam voice are optional and come from a translation you approve.

## The two looks

### Character story
- Two or three simple flat characters per reel, built from separate parts (head, eyes, brows, mouth, arms, legs), so they can blink, turn, point, walk and change mood.
- A small **cast** is kept in `assets/cast/` and reused, so the same person looks the same in every scene and every reel.
- Backgrounds are drawn in layers that shift slightly as the camera moves.
- Mouths open and close with the loudness of the voice. Exact lip shapes are not in this version.
- Characters are invented. A real person is only drawn if you ask and have their permission.

### Paper collage
- Textured paper, torn edges, tape, pins, shadows and slightly jerky stop-motion movement.
- Headlines, circled numbers, underlines and arrows land on the line that mentions them.
- Pictures can be drawn here, supplied by you, or free-to-use pictures you approve one by one. Each one's source and licence is recorded.
- An invented newspaper page or quote must never look like a real one. Real headlines need a real source.

## Skills

| Skill | Have it? | Used for |
|---|---|---|
| `ghost-editor` | yes | Vector explainer: one continuous drawn world. Tactile paper: paper movement and textures |
| HyperFrames `faceless-explainer` | **add** | Turning a script into a storyboard and scenes |
| HyperFrames `hyperframes`, `-core`, `-animation`, `-creative` | **add** | Rules and proven movements the skill above depends on |
| HyperFrames `media-use` | **add** | Its sound and caption notes only |
| HyperFrames blocks: `mascot-rig`, `torn-paper-rip`, `paper-collage-reveal` | **add** | Starting points for characters and paper |
| `clipify` | yes | Not needed: it cuts existing footage |

How they are added:
- **Pinned.** The skills come from HyperFrames release `v0.8.159`, the same as our animation engine. This matters: the newest version has removed `faceless-explainer` as a separate skill. `mascot-rig` is newer than that release, so it is pinned separately (commit `a126cc7`) and tested with our engine first.
- **Kept behind `/animate`.** They go in `vendor/hyperframes/`, not `.claude/skills/`, so they don't add many extra commands or start by themselves. `/animate` reads the parts it needs.
- **Our rules win.** Those skills also try to update themselves, ask for a HeyGen sign-in, send usage notes and start several helpers. `/animate` skips all of that.
- `setup.sh` adds them, after asking. Their Apache 2.0 licence is kept with them.
- **Not used:** ghost-editor's memes, music and sounds (licences not cleared), and its steps that send frames to Google Gemini.

## Approaches considered
1. **Add to the studio, guided by existing skills (chosen).** Reuses branding, captions, sound mixing, preview and final checks. Costs some work, because every reel currently needs a video.
2. **Install `faceless-explainer` and use it directly.** Quickest start, but it has its own folders, sign-in and approval steps, and ignores the show's branding.
3. **AI video generators.** Richest pictures, but paid per clip, hard to correct, characters change between shots, and the script goes online.

## For whoever builds it

### Folders
```
reels/animated/<name>/
  reel.yaml        source of truth
  script.txt       the approved words
  scenes/*.html    one per scene
  voice/           one sound file per line
  audio/           sound effects, music and credits.yaml
  storyboard.jpg   preview.mp4   cover.jpg   captions.srt
assets/cast/       reusable characters
assets/sfx/library/  reusable ElevenLabs effects
```

```yaml
type: story                 # story | collage
language: ml                # en | ml
voice: {from: elevenlabs, id: ...}   # elevenlabs | recording | kokoro | none
captions: {show: true}
music: audio/music.mp3      # or null, or a file in assets/music/
end_card: true
lines:
- {id: l1, text: "..."}
- {id: l2, text: "...", hold: 3}      # hold: only used without a voice
scenes:
- file: yard.html
  lines: [l1, l2]
  cues:
    ball: {line: l2, shift: 0.4, sound: pop}     # a built-in effect, or a file in audio/
```

### Changes to the code
| Part | Change |
|---|---|
| `studio/animate.py` (new) | Read this kind of `reel.yaml`, work out line times, check scenes, and return the same kind of plan `make.py` uses |
| `studio/voice.py` (new) | Bring in ElevenLabs files or recordings, find pauses, match pieces to lines, even out loudness |
| `studio/make.py` | Choose the footage path or the script path. Preview, checks and final stay shared |
| `studio/compose.py` | Work without a base video, and mount HTML scenes. Captions, end card and progress bar are reused |
| `studio/sound.py` | Work without a voice, and accept effect and music files from the reel's `audio/` folder |
| `studio/reel.py` | Versions, undo and "has it changed since the preview?" must include HTML scenes, voice files, cast and pictures |
| `studio/finish.py` | `reels/animated` is not an episode. `/finish` must refuse it clearly rather than bin every animated reel. Cleaning up one animated reel comes later |
| ElevenLabs | Claude makes the sounds through the connected ElevenLabs tools and saves them in the reel's folder. `./bin/studio` never contacts ElevenLabs and no key is stored. A generation is never repeated just to retry, because that charges again |
| `studio/__main__.py` | `animate new`, `animate voice`, `animate storyboard`. `preview`, `final` and `undo` keep working by reel name |
| `.claude/skills/animate/` (new) | `SKILL.md`, `story.md`, `collage.md` |
| `.gitignore` | Ignore `assets/sfx/library/`, `assets/cast/` and `vendor/`, so ElevenLabs sounds, your characters and downloaded skills stay out of GitHub |
| `setup.sh`, `doctor`, README, CLAUDE.md, ROADMAP | Add the new skills and command |

### Rules for scenes
- Every frame depends only on the time, so it can be drawn in any order: no random numbers without a fixed seed, no timers, nothing loaded from the internet.
- Words and faces stay clear of the areas Instagram and YouTube cover. Text is at least 40 px.
- One main action at a time. Something changes every 2 to 4 seconds. The first frame already shows something worth stopping for.
- At most three rounds of fixing before showing the user.

### Tests
- Line timing with a voice, without a voice, and with the wrong number of recorded pieces.
- Malayalam: letters stay joined, the longest line fits, captions are right.
- Without a voice: sound effects land on their cues, and the loudness check still makes sense.
- Undo restores scenes and voice. The final is refused after any change, including to a voice, effect or music file, or a character.
- `/finish` leaves animated reels alone.
- All existing tests still pass, and one ordinary podcast reel still renders the same.

## Order of work

| Step | What you get | You decide |
|---|---|---|
| **1. Look test** | Two clips of about 8 seconds, one per look, with the same Malayalam line in two ElevenLabs voices, and a few effects. Throwaway quality | Do these look and sound right? |
| **2. First full reel, no voice** | `/animate` working from script to final, in the look you prefer, with ElevenLabs effects and music | Is the process easy? |
| **3. Voice** | ElevenLabs, then your own recordings, in English and Malayalam | Your regular voice for each language |
| **4. Second look** | Both looks finished, with a small reusable cast | Ready for regular use? |
| **5. Tidy up** | Instructions, setup and full checks | Final sign-off |

Step 1 comes first because characters are the hardest part. If they look stiff, we change the drawing style before building the rest.

## Not in this version
Exact lip shapes, 3D, AI-generated video, languages other than English and Malayalam, wide or square versions, reels longer than 90 seconds, automatic posting.

## What would make this a failure
- Slides with icons that could be about anything.
- Characters that change appearance between scenes.
- Broken or misspelled Malayalam.
- Drawings that say something the script does not.

## My choices, for you to check
- "Without audio" means no voice, but sound effects stay and music is optional.
- One yes per reel covers all its ElevenLabs sounds.
- The studio's own effects stay as a fallback.
- The added skills stay behind `/animate` instead of becoming separate commands.
- The no-voice reel is built before the voice.
