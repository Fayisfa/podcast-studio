# Roadmap

Captions are in English. The separate app is on hold: see APP-PLAN.md.

## Version 1 (this repository)
One reel at a time: `/setup`, `/moments`, `/reel`, `/trailer`, `/brand`. Six types of reel: animated, footage, mixed, clean, spotlight, doodle.

**`/animate`**: fully animated reels from a script alone, as a character story or a paper collage, with or without a voice, in English or Malayalam. See ANIMATE-PLAN.md.

## Version 2
- `/animate` in more languages and looks
- Several reels in one go, post text and cover designs
- Square (1:1) and wide (16:9) versions
- Three or more speakers, screen on top with speaker below, translated captions
- Learning a style from a video in `references/`
- A log of what was posted, so a moment isn't used twice

## Version 3
- Full episodes: sync separate cameras and microphones, switch cameras, chapters, show notes
- Noise and echo clean-up
- Try [podcli](https://github.com/nmbrthirteen/podcli) as a separate tool first. It is AGPL, so don't copy its code here

## Edge cases we are designing for

This is the target list, not a claim that every line is finished.

### Source video
| Situation | What happens |
|---|---|
| One hour or longer | Work in chunks, resume after interruption, render only the chosen section |
| Not enough disk space | Check before starting; offer to clear old previews |
| Low resolution | Warn. A full-height vertical crop of 720p is only 405 px wide, of 1080p 608 px, of 4K 1215 px. Prefer split screen or a framed layout |
| iPhone HDR, variable frame rate, rotated video | Convert to a standard working copy; the original is never changed |
| Logo already burned into the picture | Detect it and frame so it isn't sliced in half. Best fix: export a clean copy without the logo |
| Black bars at the top and bottom | Trim them before reframing |
| Already vertical, or audio only | Skip reframing; use a waveform or photo layout for audio |
| Video replaced under the same name | Detect the change and prepare it again |
| No sound, damaged file, several audio tracks | Stop with a clear message, or ask which track |

### Choosing the moment
| Situation | What happens |
|---|---|
| Time is past the end, or end is before start | Say so and show the video's length |
| `1:30`: minutes or hours? | Treat as 1 min 30 s; `1:30:00` is hours. Claude repeats the first words it will use |
| Starts or ends mid-sentence | Move to the nearest full sentence and say by how much |
| Longer than 90 seconds | Suggest a tighter cut, don't force it |
| Topic appears several times, or never | List the matches, or say it wasn't found |
| Clip needs earlier context | Add a short title or join an earlier line |
| Joining separate parts | Allowed, but **flagged when it could change what the guest meant** |

### People and framing
| Situation | What happens |
|---|---|
| Two people in one wide shot | Follow the speaker or split screen |
| Episode already switches cameras | Detect each camera change and reframe every shot separately |
| People talk over each other | Switch to split screen or wide; no rapid back-and-forth |
| Short "yeah" or "hmm" | Ignored, so the camera doesn't jump |
| Face hidden, turned away or off screen | Hold the last good framing |
| Slides or screen share | Screen on top, speaker below |

### Words and captions
| Situation | What happens |
|---|---|
| Names and technical terms misheard | Fixed once in the dictionary, correct from then on |
| Mixed languages or a non-English episode | Test a short sample first; choose the speech model and font to suit |
| Captions cover a face or sit under Instagram's buttons | Kept inside safe areas, checked automatically |
| Swearing or private details | Flagged; optional bleep |
| Laughter, music or silence | No invented captions |

### Animations and sound
| Situation | What happens |
|---|---|
| Requested word isn't in the clip | Claude says so and suggests the closest one |
| Too many effects at once | Warn and space them out |
| Number or claim on screen | Must match what was said |
| Logo or image missing | Ask for it; never make up a logo |
| Crop edges, pops, sound drifting out of sync | Checked at every cut before the preview |
| Music and memes | Only cleared items by default. `ghost-editor`'s own notes mention licensed/ripped media, so its library is **not** copied over |

### Project and privacy
| Situation | What happens |
|---|---|
| Keys and footage | Kept out of GitHub from the first commit |
| Sending footage to outside services | Off by default. `ghost-editor` can send frames to Google Gemini for checks; that stays opt-in |
| Render stops halfway | Continue from the last finished step |
| A public skill updates and breaks something | Versions are pinned |
| New computer or teammate | One setup script checks and lists anything missing |

## Recording tips that help most

1. Record in 4K, so vertical crops stay sharp.
2. Give each person their own microphone, recorded separately.
3. Leave space between speakers, so each can be cropped alone.
4. Clap once at the start, to make syncing easy.
