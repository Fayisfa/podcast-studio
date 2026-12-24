// Runs a scene without drawing, to catch mistakes before a long render:  node try_scene.js scene.js '{"W":..,"cues":{..}}'
const fs = require('fs'), makeKit = require('./kit.js');
const o = JSON.parse(process.argv[3]);
const g = new Proxy({}, { get: (s, p) => p in s ? s[p] : p === 'measureText' ? x => ({ width: String(x).length * 20 }) : () => {}, set: (s, p, v) => (s[p] = v, true) });
try {
  const draw = new Function(fs.readFileSync(process.argv[2], 'utf8') + '\n;return draw;')(), k = makeKit(g, o.W, o.H, o.safe, o.colors);
  const cues = new Proxy(o.cues, { get: (s, p) => { if (typeof p === 'string' && !(p in s)) throw Error(`cue "${p}" is used but not listed under cues:`); return s[p]; } });
  for (let t = 0; t <= o.dur; t += .1) draw(g, t, cues, k);
} catch (e) { console.error(e.message); process.exit(1); }
