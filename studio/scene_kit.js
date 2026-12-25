// Helpers for the drawn scenes of /animate. Everything depends only on the time passed in, so any frame can be drawn on its own.
function makeDraw(o, talk) {
  const cl = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), lerp = (a, b, k) => a + (b - a) * k, f = n => (+n).toFixed(1);
  const P = (t, a, d = .4) => cl((t - a) / d);                                   // 0 to 1, starting at a, lasting d seconds
  const out = k => 1 - Math.pow(1 - k, 3), io = k => k < .5 ? 4 * k * k * k : 1 - Math.pow(-2 * k + 2, 3) / 2;
  const back = k => k <= 0 ? 0 : k >= 1 ? 1 : 1 + 2.2 * Math.pow(k - 1, 3) + 1.2 * Math.pow(k - 1, 2);
  const keys = (t, ks, d = .35) => { let v = ks[0][1]; for (const [a, x] of ks.slice(1)) v = lerp(v, x, io(P(t, a, d))); return v; };   // [[time, value], ...]
  const rng = s => () => { s |= 0; s = s + 0x6D2B79F5 | 0; let t = Math.imul(s ^ s >>> 15, 1 | s); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
  const FONT = 'Bold,Other';
  const defs = `<filter id="sh" x="-30%" y="-30%" width="160%" height="160%"><feDropShadow dx="9" dy="15" stdDeviation="9" flood-color="#000" flood-opacity=".45"/></filter>
<filter id="paper" x="0" y="0" width="100%" height="100%"><feTurbulence type="fractalNoise" baseFrequency=".035 .05" numOctaves="5" seed="8" result="n"/><feDiffuseLighting in="n" lighting-color="#fff" surfaceScale="2.6"><feDistantLight azimuth="50" elevation="58"/></feDiffuseLighting></filter>
<filter id="grain" x="0" y="0" width="100%" height="100%"><feTurbulence type="fractalNoise" baseFrequency=".85" numOctaves="2" seed="3"/><feColorMatrix values="0 0 0 0 .5 0 0 0 0 .5 0 0 0 0 .5 0 0 0 1.2 -.4"/></filter>
<filter id="blur"><feGaussianBlur stdDeviation="14"/></filter>
<pattern id="dots" width="15" height="15" patternUnits="userSpaceOnUse" patternTransform="rotate(28)"><circle cx="7" cy="7" r="4.1" fill="#000"/></pattern>
<pattern id="dotsS" width="11" height="11" patternUnits="userSpaceOnUse" patternTransform="rotate(28)"><circle cx="5" cy="5" r="2.3" fill="#000"/></pattern>
<radialGradient id="warm"><stop offset="0" stop-color="#ffd27a" stop-opacity=".75"/><stop offset=".3" stop-color="#ff9d3c" stop-opacity=".34"/><stop offset="1" stop-color="#ff7a1a" stop-opacity="0"/></radialGradient>
<radialGradient id="hole"><stop offset="0" stop-color="#000"/><stop offset=".35" stop-color="#000" stop-opacity=".95"/><stop offset="1" stop-color="#000" stop-opacity="0"/></radialGradient>
<radialGradient id="vig" cx=".5" cy=".5" r=".75"><stop offset=".55" stop-opacity="0"/><stop offset="1" stop-opacity=".5"/></radialGradient>`;
  const paperTop = '<rect width="1080" height="1920" filter="url(#paper)" opacity=".5" style="mix-blend-mode:multiply"/><rect width="1080" height="1920" filter="url(#grain)" opacity=".3" style="mix-blend-mode:overlay"/>';
  const softTop = '<rect width="1080" height="1920" fill="url(#vig)"/><rect width="1080" height="1920" filter="url(#grain)" opacity=".16" style="mix-blend-mode:overlay"/>';

  // ---- moving things that are already on the page ----
  const at = (x, y, r = 0, s = 1) => `translate(${f(x)} ${f(y)}) rotate(${f(r)}) scale(${(s || .001).toFixed(3)})`;
  const set = (e, x, y, r = 0, s = 1, alpha = 1) => { e.setAttribute('transform', at(x, y, r, s)); e.style.opacity = s <= 0 ? 0 : alpha; };
  const zoom = (e, z, x = 540, y = 960) => e.setAttribute('transform', `translate(${f(x * (1 - z))} ${f(y * (1 - z))}) scale(${z.toFixed(4)})`);
  // made by hand: 12 pictures a second, never quite still
  const step = (t, fps = 12) => Math.floor(t * fps + .001) / fps;
  const jit = (t, seed, amount) => (rng(seed * 991 + Math.floor(t * 6 + .001))() - .5) * amount;
  // a piece of paper slapped down at time a; it stays at x, y, r. from: where it comes from
  const slap = (e, t, a, x, y, r = 0, from = [0, 0], s = 1) => { const k = out(P(t, a, .25)), n = a * 7 + x; set(e, lerp(x + from[0], x, k) + jit(t, n, 3), lerp(y + from[1], y, k) + jit(t, n + 1, 3), lerp(r + 9, r, k) + jit(t, n + 2, .9), t < a ? 0 : s * lerp(1.45, 1, k), t < a ? 0 : 1); };

  // ---- paper ----
  const torn = (w, h, seed, rough = 7, gap = 22) => { const R = rng(seed), p = [], side = (x1, y1, x2, y2) => { const n = Math.max(2, Math.round(Math.hypot(x2 - x1, y2 - y1) / gap)); for (let i = 0; i < n; i++) { const k = i / n; p.push([lerp(x1, x2, k) + (R() - .5) * rough * 2, lerp(y1, y2, k) + (R() - .5) * rough * 2]); } };
    side(-w / 2, -h / 2, w / 2, -h / 2); side(w / 2, -h / 2, w / 2, h / 2); side(w / 2, h / 2, -w / 2, h / 2); side(-w / 2, h / 2, -w / 2, -h / 2); return 'M' + p.map(q => f(q[0]) + ' ' + f(q[1])).join('L') + 'Z'; };
  const scrap = (w, h, seed, fill, inner = '', rim = '#fbf7ec') => `<g filter="url(#sh)"><path d="${torn(w + 16, h + 16, seed + 50, 8, 17)}" fill="${rim}"/></g><path d="${torn(w, h, seed)}" fill="${fill}"/>${inner}`;
  const tape = (x, y, r = 0, w = 130, c = '#efe2b4') => `<g transform="translate(${x} ${y}) rotate(${r})"><path d="M${-w / 2} -20l7 7 -7 7 7 7 -7 7 7 7 -7 5H${w / 2}l-7 -5 7 -7 -7 -7 7 -7 -7 -7 7 -7Z" fill="${c}" opacity=".78"/></g>`;
  const pin = (x, y, c = '#e2401f') => `<g transform="translate(${x} ${y})"><ellipse cx="7" cy="12" rx="17" ry="13" opacity=".35"/><circle r="18" fill="${c}"/><circle cx="-6" cy="-6" r="6" fill="#fff" opacity=".6"/></g>`;
  const print = (w, h, seed, ink = '#55504a') => { const R = rng(seed); let s = ''; const cols = Math.max(1, Math.round(w / 190)), cw = (w - 50) / cols; for (let c = 0; c < cols; c++) for (let y = -h / 2 + 34; y < h / 2 - 24; y += 17) if (R() > .07) s += `<rect x="${f(-w / 2 + 28 + c * cw)}" y="${f(y)}" width="${f((cw - 18) * (R() > .85 ? .55 : .94 + R() * .06))}" height="6" fill="${ink}" opacity="${f(.45 + R() * .25)}"/>`; return s; };   // only lines, never a pretend article
  // words are never split into letters; anything wider than max is made smaller, never cut
  const word = (s, size, fill, max = 860, y = null) => `<text x="0" y="${y === null ? f(size * .34) : y}" text-anchor="middle" font-family="${FONT}" font-size="${size}" data-max="${max}" fill="${fill}">${String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;')}</text>`;
  const label = (s, w, h, seed, fill, ink, size = h * .56, extra = '') => scrap(w, h, seed, fill, word(s, size, ink, w - 60) + extra);
  const hand = sleeve => { const b = 'M-128 -58C-90 -78 -40 -80 0 -66L150 -58C178 -56 178 -20 150 -19L42 -16C60 -10 62 12 44 18C58 26 54 48 36 51C46 62 36 80 16 79C-20 84 -90 84 -128 68Z'; return `<path d="M-330 -62H-120V70H-330Z" fill="${sleeve}"/><path d="M-330 -62H-120V70H-330Z" fill="url(#dots)" opacity=".18"/><path d="${b}" fill="#d9d3c7"/><path d="${b}" fill="url(#dotsS)" opacity=".34"/><path d="M42 -16H0M44 18H4M36 51H2" stroke="#3a352f" stroke-width="5" stroke-linecap="round"/>`; };   // points right; the fingertip is at 170, -38
  const rays = (a, b, n = 16) => [...Array(n)].map((_, i) => { const w = i % 2 ? .075 : .12; return `<path d="M0 0L${f(Math.sin(-w) * 1600)} ${f(-Math.cos(w) * 1600)}L${f(Math.sin(w) * 1600)} ${f(-Math.cos(w) * 1600)}Z" transform="rotate(${i * 360 / n})" fill="${i % 2 ? a : b}"/>`; }).join('');
  // hand-drawn marks. k: how much is drawn, 0 to 1
  const stroke = (d, k, c, w = 15) => k <= 0 ? '' : `<path d="${d}" fill="none" stroke="${c}" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round" pathLength="1" stroke-dasharray="1" stroke-dashoffset="${(1 - cl(k)).toFixed(3)}"/>`;
  const ring = (x, y, w, h, k, c, lw = 15) => stroke(`M${f(x + w * .42)} ${f(y - h * .36)}C${f(x + w * .2)} ${f(y - h * .66)} ${f(x - w * .56)} ${f(y - h * .6)} ${f(x - w * .54)} ${f(y + h * .02)}C${f(x - w * .52)} ${f(y + h * .62)} ${f(x + w * .5)} ${f(y + h * .66)} ${f(x + w * .55)} ${f(y + h * .04)}C${f(x + w * .57)} ${f(y - h * .4)} ${f(x + w * .1)} ${f(y - h * .62)} ${f(x - w * .22)} ${f(y - h * .52)}`, k, c, lw);
  const under = (x, y, w, k, c, lw = 15) => stroke(`M${f(x - w / 2)} ${f(y)}C${f(x - w * .2)} ${f(y - 16)} ${f(x + w * .2)} ${f(y - 10)} ${f(x + w / 2)} ${f(y - 4)}C${f(x + w * .1)} ${f(y + 6)} ${f(x - w * .1)} ${f(y + 8)} ${f(x - w * .3)} ${f(y + 20)}`, k, c, lw);
  const arrow = (x1, y1, x2, y2, k, c, w = 15) => { const a = Math.atan2(y2 - y1, x2 - x1), h = (r) => `${f(x2 - Math.cos(a + r) * w * 3)} ${f(y2 - Math.sin(a + r) * w * 3)}`; return stroke(`M${f(x1)} ${f(y1)}L${f(x2)} ${f(y2)}`, k / .7, c, w) + stroke(`M${h(.6)}L${f(x2)} ${f(y2)}L${h(-.6)}`, (k - .7) / .3, c, w); };
  // a ripped edge down the page, and the two halves of a sheet either side of it. See rip in collage.md
  const edge = (x1, x2, seed = 21) => { const R = rng(seed), p = []; for (let i = 0; i <= 70; i++) { const k = i / 70; p.push([lerp(x1, x2, k) + Math.sin(k * 9 + seed) * 46 + (R() - .5) * 30, lerp(-140, 2060, k)]); } const e = p.map(q => f(q[0]) + ' ' + f(q[1])).join('L'); return { line: 'M' + e, left: `M-300 -140L${e}L-300 2060Z`, right: `M1400 -140L${e}L1400 2060Z` }; };
  const ripAt = (t, a, d = .62) => { const k = P(t, a, d), q = k < .25 ? k * .16 : .04 + Math.pow((k - .25) / .75, 2) * .96; return { k, left: `translate(${f(-q * 1050)} ${f(q * 130)}) rotate(${f(-q * 17)} 200 1900)`, right: `translate(${f(q * 1050)} ${f(q * 170)}) rotate(${f(q * 19)} 900 1900)` }; };   // the paper resists, then gives

  // ---- people: parts that a character is built from ----
  const INK = '#2a160d';
  const limb = (sx, sy, hx, hy, l1, l2, bend, w, sleeve, skin) => { let dx = hx - sx, dy = hy - sy, D = Math.max(1, Math.min(l1 + l2 - 2, Math.hypot(dx, dy))), a = Math.atan2(dy, dx), b = Math.acos(cl((l1 * l1 + D * D - l2 * l2) / (2 * l1 * D), -1, 1)) * bend, ex = sx + Math.cos(a + b) * l1, ey = sy + Math.sin(a + b) * l1, mx = lerp(sx, ex, .72), my = lerp(sy, ey, .72);
    return `<g fill="none" stroke-linecap="round" stroke-linejoin="round"><path d="M${f(sx)} ${f(sy)}L${f(ex)} ${f(ey)}L${f(hx)} ${f(hy)}" stroke="${skin}" stroke-width="${w}"/><path d="M${f(sx)} ${f(sy)}L${f(mx)} ${f(my)}" stroke="${sleeve}" stroke-width="${w + 26}"/></g><circle cx="${f(hx)}" cy="${f(hy)}" r="${f(w * .62)}" fill="${skin}"/>`; };
  let eyes = 0;
  const eye = (x, y, lx, ly, open, r) => { const id = 'eye' + (eyes = (eyes + 1) % 1000), h = f(Math.max(1.5, r * 1.12 * open)); return `<g><clipPath id="${id}"><ellipse cx="${f(x)}" cy="${f(y)}" rx="${r}" ry="${h}"/></clipPath><ellipse cx="${f(x)}" cy="${f(y)}" rx="${r}" ry="${h}" fill="#fffaf0"/><g clip-path="url(#${id})"><circle cx="${f(x + lx * r * .42)}" cy="${f(y + ly * r * .42)}" r="${f(r * .62)}" fill="#2a140a"/><circle cx="${f(x + lx * r * .42 + r * .2)}" cy="${f(y + ly * r * .42 - r * .24)}" r="${f(r * .2)}" fill="#fff"/></g><path d="M${f(x - r - 3)} ${f(y - r * .5 * open)}Q${f(x)} ${f(y - r * 1.65 * open)} ${f(x + r + 3)} ${f(y - r * .5 * open)}" fill="none" stroke="${INK}" stroke-width="7" stroke-linecap="round"/></g>`; };
  const blink = (t, seed = 1) => { const R = rng(seed); let o = 1, a = 1 + R() * 2; for (let i = 0; i < 40 && a < t + 1; i++) { o = Math.min(o, Math.abs(t - a) / .09); a += 2.2 + R() * 2.6; } return cl(o, .04, 1); };
  const mouth = (x, y, w, c, open) => open > .05 ? `<path d="M${f(x - w)} ${f(y - c * 10)}Q${f(x)} ${f(y + c * 26)} ${f(x + w)} ${f(y - c * 10)}Q${f(x)} ${f(y + c * 26 + open * 52)} ${f(x - w)} ${f(y - c * 10)}Z" fill="#5a1b18" stroke="${INK}" stroke-width="5" stroke-linejoin="round"/>${c > .4 ? `<path d="M${f(x - w * .7)} ${f(y + c * 4)}Q${f(x)} ${f(y + c * 28)} ${f(x + w * .7)} ${f(y + c * 4)}L${f(x + w * .6)} ${f(y + c * 4 + 9)}Q${f(x)} ${f(y + c * 28 + 10)} ${f(x - w * .6)} ${f(y + c * 4 + 9)}Z" fill="#fff"/>` : ''}` : `<path d="M${f(x - w)} ${f(y - c * 12)}Q${f(x)} ${f(y + c * 22)} ${f(x + w)} ${f(y - c * 12)}" fill="none" stroke="${INK}" stroke-width="7" stroke-linecap="round"/>`;
  const loud = t => talk[Math.max(0, Math.floor((t + o.a) * 30 + .001))] || 0;     // how open a speaking mouth is, 0 to 1

  return { W: 1080, H: 1920, dur: o.dur, words: o.words, logo: o.logo, language: o.language, ...o.colors, third: o.colors.third || o.colors.light, FONT, INK, defs, paperTop, softTop,
    cl, lerp, f, P, out, io, back, keys, rng, at, set, zoom, step, jit, slap, torn, scrap, tape, pin, print, word, label, hand, rays, stroke, ring, under, arrow, edge, ripAt, limb, eye, blink, mouth, loud };
}

// Make text smaller until it fits, instead of cutting it off or splitting it
function fitText(root) { for (const e of root.querySelectorAll('[data-max]')) { const s = +(e.dataset.size || (e.dataset.size = e.getAttribute('font-size'))); e.setAttribute('font-size', s); const w = e.getComputedTextLength(), m = +e.dataset.max; if (w > m) e.setAttribute('font-size', (s * m / w).toFixed(1)); } }
function fitBox(e) { let s = +e.dataset.size; e.style.fontSize = s + 'px'; const wide = () => Math.max(...[...e.children].map(x => x.offsetWidth)) > e.clientWidth || e.offsetHeight > s * 2.6; while (s > 40 && wide()) e.style.fontSize = (s -= 3) + 'px'; }

function playScenes(tl, scenes, cast, talk, total) {
  for (const s of scenes) {
    const host = document.querySelector(s.el), root = host.attachShadow({ mode: 'open' });      // its own little page, so names never clash
    root.innerHTML = '<style>:host{position:absolute;inset:0}svg{position:absolute;inset:0;width:1080px;height:1920px}*{box-sizing:border-box}</style>' + s.html;
    const d = makeDraw(s.o, talk); d.cast = {}; for (const n in cast) d.cast[n] = cast[n](d);
    for (const e of root.querySelectorAll('[data-kit]')) e.innerHTML = d[e.dataset.kit];
    s.host = host; s.root = root; s.d = d; s.draw = s.make(root, q => root.querySelector(q), q => [...root.querySelectorAll(q)], d);
  }
  const last = scenes[scenes.length - 1]; let fitted = false;
  const frame = () => { const t = tl.time() + .001; for (const s of scenes) { const on = t >= s.o.a && (t < s.o.b || s === last); s.host.style.visibility = on ? 'visible' : 'hidden'; if (on) { s.draw(Math.min(s.o.dur, Math.max(0, t - .001 - s.o.a)), s.o.cues, s.d); fitText(s.root); } } if (!fitted) { document.querySelectorAll('.cap.two').forEach(fitBox); fitted = document.fonts.check('40px Bold') && document.fonts.check('40px Other', 'അ'); } };
  const o = { x: 0 }; tl.to(o, { x: 1, duration: total, ease: 'none', onUpdate: frame }, 0);
  frame(); document.fonts.ready.then(frame);
}
if (typeof module !== 'undefined') module.exports = { makeDraw };
