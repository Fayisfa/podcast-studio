# reel.yaml

```yaml
video: /path/to/originals/ep012.mp4
type: animated              # animated | footage | mixed | clean | spotlight | doodle (trailer: made by /trailer)
style: full                 # full | panel (logo on top, video in the middle, headline below) | square (nearly square on black, logo in the corner)
headline: [Why, sleep, matters]   # panel style: 1 to 4 short lines
segments:                   # one or more parts, joined in this order
- {from: 750.2, to: 795.6}  # seconds, or 12:30
layout: auto                # auto and follow: crop to whoever is speaking
                            # split: two people stacked | fit: whole picture on a blurred background (slides)
video_logo: null            # leave this line out to use the brand setting; null if this episode has no logo in its picture
speed: 1                    # 1.1 to 1.2 makes slow talk livelier and still sounds natural
trim_pauses: 0.7            # shorten silences longer than this; 0 keeps them
remove_fillers: true        # um, uh
captions:
  show: true
  width: 58                 # panel style: letters per caption. 30 gives short, quick ones
  fixes: {anthropic's: Anthropic's}
  lines:                    # optional: corrected wording for a whole line. Times are in the episode, not the reel
  - {from: 12:31.5, to: 12:35, text: The words to show instead.}
music: null                 # a file in assets/music/
progress_bar: true
channel_name: false         # full style: the show's name (or handle: in brand.yaml) near the bottom, all the time
end_card: true              # or an announcement, last line smaller:
                            # end_card: {lines: [New episode, Friday 9 PM, on our YouTube channel], hold: 5}
                            # tagline: [First line., "Second with *underlined* words"] adds the show's motto under the logo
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
| words | lines. Big styled words in place of captions. See below |
| float | file (in assets/images/): a picture that floats beside the speaker |
| doodle | draw: a hand-drawn sketch beside the speaker |
| zoom | to (1.25 = a quarter closer), speed: `quick` (in, hold, back) or `slow` (creeps in) |

`until: words spoken` can replace `hold` on any of them. Without either, a graphic also leaves when its moment ends and the next part begins. In the panel and square styles, everything except title, name, keyword, words, float, doodle and zoom takes over the video area.

`sound:` on any of them picks another sound: pop, tick, swoosh, hit, error, success, none.

## Words, pictures and doodles around the speaker

```yaml
- kind: words
  on: I will not be               # when the first word is said
  lines:
  - I will not be able to
  - "*PAY* for *IDLI*"            # *starred* words are larger and coloured. Quote lines that start with a star
  color: accent                   # starred words: accent, second, third or light
  look: glow                      # glow or flat
- kind: words                     # another language: nothing to match, so give later lines their own moment
  on: genetically
  lines: ["എന്റെ ഹെയർ", {text: "*GENETICALLY* നല്ലതല്ല", on: not that good}]
- {kind: doodle, draw: idli, on: idli, place: left, size: small}
- {kind: float, file: capsule.png, on: biotin, glow: true}
- {kind: zoom, on: the lowest point, hold: 3, to: 1.3, speed: slow}
```

- `words`: each word appears as it is said. Captions step aside and come back afterwards. Without `hold` they leave just after the last word. Best with 2 or 3 short lines; four or more get small in the full style.
- `place` (words, float, doodle): `auto`, `left`, `right`, `top` or `low`. `auto` keeps off faces and other graphics.
- `float` and `doodle`: `size: small | medium | large`, `move: float | still | spin`, `tilt: 10` (degrees). They can be on screen together with words. Up to four at once.
- `float`: a PNG with a see-through background. `glow: true` adds a glow in `color`.
- `doodle` names: `sad-person`, `happy-person`, `pill`, `bowl`, `idli`, `coin`, `money`, `card`, `bulb`, `heart`, `star`, `sparkles`, `question`, `exclaim`, `speech`, `angry-speech`, `lips`, `clock`, `phone`, `laptop`, `robot`, `chart`, `arrow`, `tick`, `cross`, `fire`, `sleep`, `house`, `rocket`.
- For any other doodle, `draw:` takes a list of SVG paths in a 200 x 200 box, like `["M20 100H180", "*M100 20V180"]`. A path that starts with `*` is drawn in the accent colour. Simple outlines work best.
- `blur: true` (words, float, doodle and the cards): the speaker goes out of focus behind it, and pictures get larger and may sit in front of them.
- `zoom`: the face stays where it is. Keep `to` under 1.3 for 720p video.

Quote values with symbols in them: `value: "40%"`.

## A spotlight reel
One person explains one thing, and the key words and pictures light up around them.
- 20 to 40 seconds, one idea. Start on the most surprising sentence.
- 2 to 4 `words`: the strongest lines, in the language spoken if the user wants it. Keep `look: glow`. One `color` for good news and another for bad (`second`) reads well.
- 1 to 3 `float` pictures of the thing being talked about, with `blur: true` and `glow: true`, each 2-3 seconds. Ask the user for the pictures, or use a `doodle` with `blur: true` when there are none.
- One `name` in the first 8 seconds, and a slow `zoom` on the line that matters most.
- Leave at least 3 calm seconds between effects.

```yaml
- {kind: name, on: my patients, text: Dr Name, role: Hair specialist}
- {kind: float, file: zinc.png, on: zinc, blur: true, glow: true, size: large}
- {kind: words, on: it is not genetic, lines: [it is not, "*GENETIC*"]}
- {kind: zoom, on: the real reason, speed: slow, to: 1.15, hold: 4}
```

## A doodle reel
One funny or surprising story, told fast, with little drawings that act it out. It stays with one part of the episode; for moments from all over it, use the `trailer` skill.
- 15 to 40 seconds, one story, in the order it was told. Cut slow lines by listing several `segments`, as long as the meaning stays the same.
- Open on the line that makes people ask "what happened next?", and end on the punchline.
- 3 to 6 `doodle`s, each on the word that names the thing. They are white lines, so if one lands on light clothes, move it with `place: top`. Mix sizes and places, and use `move: spin` or `tilt` on one or two. Draw your own with SVG paths when no name fits.
- 2 to 4 `words` on the strongest lines, with the one word that matters *starred*, and one quick `zoom` on the reaction or punchline.
- Leave one or two lines with plain captions only, so the jokes have room.
- Cards such as number, flow and list hide the speaker, so avoid them here.

```yaml
- {kind: words, on: it got access, lines: [it got access, "to the *BANK*"]}
- {kind: doodle, draw: card, on: the bank, size: medium, tilt: -8}
- {kind: doodle, draw: robot, on: it subscribed, place: right, size: small}
- {kind: zoom, on: so dangerous, to: 1.2, speed: quick}
```
