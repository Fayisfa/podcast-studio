# reel.yaml

```yaml
video: /path/to/originals/ep012.mp4
type: animated              # animated | footage | mixed | clean
segments:                   # one or more parts, joined in this order
- {from: 750.2, to: 795.6}  # seconds, or 12:30
layout: auto                # auto and follow: crop to whoever is speaking
                            # split: two people stacked | fit: whole picture on a blurred background (slides)
trim_pauses: 0.7            # shorten silences longer than this; 0 keeps them
remove_fillers: true        # um, uh
captions:
  show: true
  fixes: {anthropic's: Anthropic's}
music: null                 # a file in assets/music/
progress_bar: true
end_card: true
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
| clip | file (in assets/clips/), show: `full` or `window`, start (seconds into the clip) |

Quote values with symbols in them: `value: "40%"`.
