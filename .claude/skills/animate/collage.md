# Paper collage

Cut and torn paper on a table, moved by hand. For ideas, opinions and campaigns.

**Rules**
- Draw with `const n = d.step(t)` and use `n` instead of `t`: 12 pictures a second makes it look handmade. Only slow camera moves use `t`.
- Everything is paper: a scrap with a pale torn rim and a shadow. No glow, no gradients, no neat rounded boxes.
- Two or three brand colours, plus newsprint grey and off-white. One bright colour marks what matters.
- Print is only lines (`d.print`). Never a readable fake article, a real newspaper's name or a real person's face.
- Turn pieces 2 to 8 degrees and overlap them. A straight, centred layout looks like a slide.
- Words sit on paper scraps, few and large. The key word gets its own scrap, circled or underlined.
- Collage reels show the whole script on paper, so captions stay off.

**Tools**
| | |
|---|---|
| `d.scrap(w, h, seed, fill, inside)` | a torn piece, centred on 0,0. Put drawings and words in `inside` |
| `d.label(text, w, h, seed, fill, ink)` | a scrap with one line of words |
| `d.slap(el, n, when, x, y, turn, [fromX, fromY])` | slaps a piece down, then keeps it slightly alive |
| `d.print(w, h, seed)`, `d.tape(x, y, turn)`, `d.pin(x, y)` | newsprint lines, sticky tape, a pin |
| `d.hand(sleeve)` | a cut-out hand pointing right. Its fingertip is at 170, -38 |
| `d.rays(a, b)` | a paper sunburst around 0,0 |
| `d.jit(n, seed, amount)` | a small shake |
| `d.edge(x1, x2, seed)`, `d.ripAt(n, when)` | tear the whole page in two |

**The page rip**, the strongest move; use it once, at the turn:
```html
<clipPath id="cl"><path id="pl"/></clipPath><clipPath id="cr"><path id="pr"/></clipPath>
<g id="left"><g clip-path="url(#cl)">…old page…</g><path id="e1" fill="none" stroke="#fbf7ec" stroke-width="20"/></g>
<g id="right"><g clip-path="url(#cr)">…old page…</g><path id="e2" fill="none" stroke="#fbf7ec" stroke-width="20"/></g>
```
Set `#pl` to `edge.left`, `#pr` to `edge.right`, `#e1` and `#e2` to `edge.line`. In `draw`: `const r = d.ripAt(n, c.rip)`, set the two `transform`s to `r.left` and `r.right`, and hide both once `r.k >= 1`. The next picture waits underneath. Its sound: a paper rip.

Other moves that suit paper: a hand slides a piece in, a card flips (narrow it to nothing, then widen it with the other side), a scrap is peeled off, a marker crosses something out, a stack gets one more sheet.

End each reel's file with `<g data-kit="paperTop"></g>`, which gives the whole page its paper grain.
