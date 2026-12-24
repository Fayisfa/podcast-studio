# reel.yaml

```yaml
video: /path/to/originals/ep012.mp4
type: animated              # animated | footage | mixed | clean
style: full                 # full | panel (logo on top, video in the middle, headline below)
headline: [Why, sleep, matters]   # panel style: 1 to 4 short lines
segments:                   # one or more parts, joined in this order
- {from: 750.2, to: 795.6}  # seconds, or 12:30
layout: auto                # auto and follow: crop to whoever is speaking
                            # split: two people stacked | fit: whole picture on a blurred background (slides)
video_logo: null            # leave this line out to use the brand setting; null if this episode has no logo in its picture
trim_pauses: 0.7            # shorten silences longer than this; 0 keeps them
remove_fillers: true        # um, uh
captions:
  show: true
  fixes: {anthropic's: Anthropic's}
  lines:                    # optional: corrected wording for a whole line. Times are in the episode, not the reel
  - {from: 12:31.5, to: 12:35, text: The words to show instead.}
music: null                 # a file in assets/music/
progress_bar: true
end_card: true              # or an announcement, last line smaller:
                            # end_card: {lines: [New episode, Friday 9 PM, on our YouTube channel], hold: 5}
end_card_text: Episode 12 is out now   # optional
sound_effects: true
animations: []
```

## Animations
Each needs `kind` plus `on: words spoken` (add `nth: 2` for the second time they are said) or `at: 4.5` (seconds into the reel). `hold: 3` sets how long it stays.

| kind | fields |
|---|---|
| title | text (starts at 0 if no time is given) |
| name | text, role |
| number | value ("40%", "$2,000"), label |
| keyword | text (one or two words) |
| quote | text, by |
| list | items (up to 5 short ones), title |
| flow | items (2-4 steps) |
| compare | left, right: `{title: Access, text: It can}` |
| definition | term, text |
| image | file (in assets/images/), caption |
| scene | file (in this reel's scenes/ folder), cues. See scenes.md |
| clip | file (in assets/clips/), show: `full` or `window`, start (seconds into the clip) |

`until: words spoken` can replace `hold` on any of them. In the panel style, everything except title, name and keyword takes over the video area.

Quote values with symbols in them: `value: "40%"`.
