# Custom scenes

A scene is a small drawing program that takes over the picture while the voice carries on. Save it as `scenes/<name>.js` inside the reel's folder.

```yaml
- kind: scene
  file: bread.js
  on: Making bread has an order     # starts when these words are said
  until: That is why                # or hold: 12
  cues:                             # moments inside the scene
    one: mix the flour
    two: let it rest
    done: {on: the oven, sound: success}
    end: {on: every time, shift: -0.5, sound: swoosh}
```

Cues are looked for in order, after the one before. Sounds: pop (default), tick, swoosh, hit, error, success, none.

```js
function draw(g, t, c, k) {        // g: canvas, t: seconds since the scene began, c: cue times, k: helpers
  k.backdrop(t);
  k.label('BREAD', 540, 92, 84, k.second, k.light, k.pop(t, .15));
  k.tile('MIX', 200, 290, 164, 130, k.third, k.dark, k.pop(t, c.one));
  k.arrow(290, 290, 420, 290, k.out(k.P(t, c.two - .5)));
  k.tile('REST', 510, 290, 164, 130, k.third, k.dark, k.pop(t, c.two));
  k.burst(t, c.done, 800, 290);
  k.wipe(t);                       // last: a coloured wipe as the scene opens
}
```

## Rules
- Draw only from `t` and `c`. No random numbers, timers or saved state: frames are drawn in any order.
- Size is `k.W` x `k.H`: 1080x800 in the panel style, 1080x1152 in square, 1080x1920 in full. Keep everything above `k.safe`, where captions begin.
- Show only what the speaker says. Text at least 40 px, few words, 3 to 7 moments per scene.
- The scene is tried out before rendering, so mistakes are reported quickly.

## Helpers (`k.`)
- Colours: accent, second, third, dark, light
- Timing, all 0 to 1: `P(t, start, seconds)`, `pop(t, start)` springy, `out(x)`, `inout(x)`; also `lerp(a, b, x)`, `cl(x)`
- Words: `text(words, x, y, size, colour)`, `label(words, x, y, size, box, colour, scale, tilt)`, `bubble(words, x, y, box, colour, scale, side)`
- Shapes: `box(x, y, w, h, round, fill, outline)`, `tile(words, x, y, w, h, box, colour, scale)`, `line(points, x, colour, width, dash)`, `arrow(x1, y1, x2, y2, x)`, `tick(x, y, size, colour, x)`, `cross(x, y, size, colour, x)`
- Characters: `robot(x, y, t, scale, 'ok' or 'bad')`, `person(x, y, scale)`, `gear(x, y, t, scale)`, `flag(word, x, y, scale)`
- Finish: `backdrop(t)`, `burst(t, start, x, y)`, `wipe(t, colour)`
- `at(x, y, scale, function, tilt, opacity)` moves and scales anything drawn inside it
