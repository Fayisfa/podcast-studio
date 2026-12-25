# Podcast Studio

Turn podcast episodes into vertical reels by chatting with Claude Code.

## Start (Mac)
You need [Claude Code](https://claude.com/claude-code) and [Homebrew](https://brew.sh).

```bash
git clone https://github.com/Fayisfa/podcast-studio.git && cd podcast-studio
./setup.sh
claude
```

Setup downloads about 1.6 GB the first time. If your episodes are not in English but you want English captions, use `./setup.sh --translate` (3.1 GB more).

## Make it yours
In Claude, type `/brand` and give it your show's name, logo, colours, and any names or technical words that are often misheard. Until then reels use a neutral look with a "YOUR LOGO" placeholder. Your branding stays on your computer: Git ignores it, so back it up yourself.

## Make a reel
1. Put the episode in `originals/`.
2. In Claude: `/moments ep012.mp4` for suggestions, or go straight to
   `/reel ep012.mp4 12:30-13:15 animated, show "40%" when he says it`
3. Watch the preview and ask for changes in plain words.
4. Say "final". The finished video, cover picture and subtitle file appear in `reels/ep012/`.

## Finish an episode
When you are done with an episode, type `/finish ep012`. It shows what will be kept and removed, and waits for your yes. The final reels, with their covers and subtitles, go to `finished/ep012/`. Everything else from that episode, including the original video, goes to the Trash. After that its reels can't be changed unless you put the original back and make them again.

## Trailer of a whole episode
Type `/trailer ep012.mp4`. Claude suggests the strongest lines from the whole episode, you choose, and it joins them into one short trailer: a nearly square picture on black, with big words and doodles.

## Animated reel from a script
No footage needed. Type `/animate` with your script, or a file that holds it:

`/animate scripts/my-idea.md, paper collage, English, no voice`

- **Two looks:** `story` (drawn people in a place) and `collage` (torn paper).
- **With a voice or without:** ElevenLabs, your own recording, or a free English voice. Without one, the words are animated with sound effects.
- **English and Malayalam.**

Claude first shows a storyboard, one picture per scene, then a preview, then makes the final. ElevenLabs needs its own account, connected to Claude, and uses that account's credits; you see the list and the cost before anything is sent. The results are in `reels/animated/<name>/`.

## Types of reel
| Type | What you see |
|---|---|
| `animated` | Diagrams, numbers, comparisons and lists that appear as they are mentioned |
| `footage` | Real video of what is being discussed, while the voice carries on |
| `mixed` | A bit of both |
| `clean` | The speaker, captions, a title and a name tag |
| `spotlight` | One person explains one thing. Key words light up, and the speaker blurs while a picture shows in front. Your channel name stays on screen |
| `doodle` | One funny or surprising story, told fast: hand-drawn doodles, big words and quick zooms, in a nearly square picture on black |

Example: `/reel ep012.mp4 12:30-13:00 spotlight`.

Any of them can also have big styled words that appear as they are said (English, Malayalam or Hindi), hand-drawn doodles and pictures floating beside the speaker, and zooms. Just ask: `make "13-hour outage" big, and draw a sad robot next to him`.

## Style of reel
| Style | What you see |
|---|---|
| `full` | The speaker fills the screen |
| `panel` | Your logo on top, the video in the middle and a big headline below. Animated scenes can replace the video while the voice carries on |
| `square` | A nearly square picture on black, with your logo in the corner |

The type picks a style for you. Say "panel style" or another one to change it.

Example: `/reel ep012.mp4 5:10-5:40 8:02-8:35 panel style, title "Why sleep matters", explain the steps with animations, end with "New episode Friday"`

## After an update
If you `git pull` a newer version, run `./setup.sh --no-models` once. It adds any new packages and keeps your models, branding and reels.

## Folders
| Folder | What goes in it |
|---|---|
| `originals/` | Full episodes. Never changed; only `/finish` removes them |
| `references/` | Reels whose style you like |
| `reels/` | Reels you are working on, and their final versions |
| `finished/` | Final reels of episodes you have cleaned up with `/finish` |
| `assets/clips/`, `images/`, `music/` | Real footage, pictures, music |
| `brand/` | Logo, fonts, colours, caption style |
| `work/` | Temporary files. Safe to delete |

Videos, pictures and music stay on your computer; Git ignores them. Back up `originals/` yourself.

## Status
This is an early version, developed on an Apple Silicon Mac. Linux is untested. Check captions before you post, especially translated ones.

Everything runs on your computer except Claude itself, which reads the transcript and preview pictures, and ElevenLabs if you choose it for an animated reel.

## Not included yet
Full-episode editing, several separate cameras, exactly square (1:1) and wide versions, automatic posting. See `docs/ROADMAP.md`.

## Licence
The code is [MIT](LICENSE). The Bricolage Grotesque font is under the [Open Font License](brand/fonts/OFL.txt). Tools and skills that setup downloads have their own licences. You are responsible for having the rights to the videos, music and pictures you use.

## Built with
[HyperFrames](https://github.com/heygen-com/hyperframes), [GSAP](https://gsap.com), [whisper.cpp](https://github.com/ggml-org/whisper.cpp), [FFmpeg](https://ffmpeg.org), [OpenCV](https://opencv.org). The animated reels follow HyperFrames' own drawing guides. Setup also adds two public skills for Claude to learn from: [ghost-editor](https://github.com/kurbaitaev/ghost-editor) and [clipify](https://github.com/louisedesadeleer/clipify). Following the speaker by mouth movement is an idea from clipify.
