# How a scene works

## reel.yaml
```yaml
type: collage                 # or story
language: en                  # or ml
voice: {from: none}           # none, elevenlabs, recording, kokoro
captions: {show: false}       # collage: false, its words are on paper. story: true
music: null
cast: []                      # characters used, for example [boy, grandmother]
end_card: true                # brand logo at the end. false, or {lines: [Give your time, a direction.]}
lines:
- {id: l1, text: Everything has}
- {id: l2, text: an undo button., hold: 1.2}     # hold: seconds on screen. Without a voice only; otherwise the voice decides
scenes:
- file: scene-1.html
  lines: [l1, l2]             # every line once, in order
  still: 1.5                  # optional: the second shown in the storyboard
  cues:
    press: {line: l2, shift: 0.4, sound: pop}    # 0.4 s after line l2 starts
    circle: {line: l2, word: undo, sound: tick}  # on a word (nth: 2 for its second time)
    crack: {at: 2.0, sound: rip.mp3, level: 0.8} # seconds from the start of the scene
```
- Every line id is already a cue, so `c.l1` always works.
- If the script's own last scene is an ending with a logo, set `end_card: false`.
- With captions off, every word of the script must be in the scenes. The studio warns about missing ones.
- Reading time without a voice: 0.5 s plus 0.3 s a word (Malayalam 40% more). Use `hold` for a beat of silence or a faster run.

## The scene file
```html
<svg viewBox="0 0 1080 1920"><defs data-kit="defs"></defs>
  <g id="cam"><rect width="1080" height="1920" id="bg"/><g id="card"></g></g>
  <g data-kit="paperTop"></g></svg>
<script>
$('#bg').setAttribute('fill', d.second);                       // once: things that never change
$('#card').innerHTML = d.label('undo button.', 760, 190, 5, d.accent, '#fff');
const draw = (t, c, d) => {                                    // every frame. t = seconds since this scene began
  d.slap($('#card'), d.step(t), c.l2, 540, 800, -3, [0, 400]);
};
</script>
```
- **A frame depends only on `t`.** No timers, clocks, `Math.random`, CSS transitions or animations, and nothing from the internet. The studio refuses these. For variety use `d.rng(seed)()`.
- `$` finds one element and `$$` a list, inside this scene only. Names may repeat between scenes.
- Draw still things once, outside `draw`. In `draw`, move them, or rebuild only the parts that change shape.
- Colours: `d.accent`, `d.second`, `d.dark`, `d.light`, `d.third` from the brand. The font is `d.FONT`, already set by `d.word`.
- The brand logo: `<image href="logo.png" ...>`, using the name in `d.logo`. Never redraw a logo.
- Photos go in the reel's `pictures/`, shown with `<image href="pictures/name.png">`, with source and licence in `pictures/credits.yaml`. Only pictures the user may publish.

## Space
Apps cover the edges. Keep words within x 120 to 960 and y 290 to 1250 (above the captions if they are on, to 1370). Pictures may fill the page. Text is at least 40 high, important words 90 or more.

## Tools (`d.`)
| | |
|---|---|
| `P(t, a, len)` | 0 to 1, starting at `a`. Wrap it: `out(k)` arrives softly, `io(k)` moves from place to place, `back(k)` overshoots a little |
| `keys(t, [[0, v], [2, w]], len)` | a value that eases to `w` at second 2 |
| `lerp(a, b, k)`, `cl(x, min, max)`, `f(n)` | between, limit, tidy number |
| `set(el, x, y, turn, size, alpha)`, `zoom(el, z, x, y)` | place a thing; slow push-in towards a point |
| `word(text, size, colour, max, y)` | one line of centred text. Shrinks if wider than `max`; never cut or split |
| `stroke(path, k, colour, w)`, `ring(x, y, w, h, k, c)`, `under(x, y, w, k, c)`, `arrow(x1, y1, x2, y2, k, c)` | marker lines that draw themselves as `k` goes 0 to 1 |
| `loud(t)` | how loud the voice is now, 0 to 1. Use it for a mouth |
| `words.l1` | when each word of line l1 is said, in scene seconds |
| `defs` | shadows `#sh`, paper `#paper`, `#grain`, `#blur`, dots `#dots` `#dotsS`, light `#warm`, `#hole` |

Paper tools are in [collage.md](collage.md), people in [story.md](story.md).

## Movement that feels right
- Every reveal belongs to a line or a word. Never show everything at the start of a scene and then wait.
- One thing moves at a time; the eye follows it. Things arrive fast (0.25 to 0.5 s) and then hold still to be read.
- Leave the finished picture alone for at least 0.6 s before the scene changes.
- Smooth arrivals over bouncy ones. Save the biggest movement for the turning point.
- 5 to 12 effects in 30 seconds, each on something you can see. Quiet before the important line is an effect too.
- Malayalam: move whole words or lines. Never split a word into letters.
- Scene changes come from the story: the page rips, the lamp goes out, the hand sweeps the table. No stock wipes.
