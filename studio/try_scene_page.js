// Runs a drawn scene against a pretend page, to catch mistakes before a long render. The scene arrives on stdin.
const { makeDraw } = require('./scene_kit.js');
const blank = () => { const f = function () {}; const p = new Proxy(f, {
  get: (s, k) => k === Symbol.toPrimitive ? () => 1 : k === Symbol.iterator ? function* () { yield p; } : k === 'length' ? 1 : k === 'forEach' || k === 'map' ? g => [g(p, 0)] : p,
  set: () => true, apply: () => p, construct: () => p, has: () => true }); return p; };
let src = ''; process.stdin.on('data', x => src += x).on('end', () => {
  try {
    const m = { exports: {} }; new Function('module', src)(m);
    const { make, cast, o } = m.exports, el = blank(), d = makeDraw(o, []);
    d.cast = {}; for (const n in cast) d.cast[n] = cast[n](d);
    const c = new Proxy(o.cues, { get: (s, k) => { if (typeof k === 'string' && !(k in s)) throw Error(`cue "${k}" is used but not listed under cues:`); return s[k]; } });
    const draw = make(el, () => el, () => [el], d);
    for (let t = 0; t <= o.dur; t += .1) draw(t, c, d);
  } catch (e) { console.error(e.message); process.exit(1); }
});
