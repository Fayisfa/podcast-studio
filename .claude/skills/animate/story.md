# Character story

Warm, flat drawn people in a real place. For feelings, family and everyday situations.

**Rules**
- One or two people, waist up, large. The face carries the scene: the look comes first, then the head, then the hand.
- A place with a few true details (a window with a palm, a steel tumbler, a calendar), not a full room. Darker and plainer behind the faces.
- Light tells the feeling: dim and blue for worry, warm for relief. Change it on the turning line.
- People react to what is said. One feeling per line, held long enough to see.
- Invented people only. Never a likeness of a real person. Show faith, age, class and region with respect, never as the joke.
- Captions stay on. Keep faces and hands above y 1370.

**The cast** (put the names under `cast:` in `reel.yaml`)

`d.cast.boy(t, {...})` and `d.cast.grandmother(t, {...})` return drawings, for `el.innerHTML`:

| Option | |
|---|---|
| `x`, `y`, `s` | middle of the head, and size (1 = a head 300 wide) |
| `mood` | -1 sad to 1 happy. Ease it with `d.keys` |
| `look` | where the eyes point: `[-1..1, -1..1]` |
| `talk` | `d.loud(t)` while this person speaks, otherwise leave it out |
| `tilt` | head turn, -8 to 8 |
| `left`, `right` | where each hand is on the page, `[x, y]`. The elbow follows. Reach: about 300 × `s` from the shoulder |
| `hold` | a small drawing in the right hand, around 0,0 |
| `shirt`, `shade`, `hair`, `skin`, `dark` | the boy's colours, to make him someone else |

They breathe and blink by themselves; give each a different `seed`. They are drawn to well below the waist, so put a table or the edge of the page in front.

**A new character** goes in `assets/cast/<name>.js` (stays on this computer; the user's own cast). Copy `cast/boy.js` from this skill and change the drawing. Keep the same options, so scenes can swap people. Show the user the new face in the storyboard. Reuse a character in later reels: the same person must look the same.

**Light**: a dark sheet over the scene with a hole where the lamp is, and a warm glow on top:
```js
dark.innerHTML = `<mask id="m"><rect width="1080" height="1920" fill="#fff"/><circle cx="540" cy="1200" r="${lit * 1200}" fill="url(#hole)"/></mask>
<rect width="1080" height="1920" fill="#5263a6" style="mix-blend-mode:multiply" mask="url(#m)"/>`;
glow.innerHTML = `<circle cx="540" cy="1200" r="${lit * 600}" fill="url(#warm)" style="mix-blend-mode:screen"/>`;
```
End each scene with `<g data-kit="softTop"></g>` for soft corners and a little grain. A slow `d.zoom` towards the face suits most scenes.
