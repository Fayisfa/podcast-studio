// Drawing helpers for scenes. Everything depends only on the time passed in, so any frame can be drawn on its own.
function makeKit(g, W, H, safe, col) {
  const cl = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), lerp = (a, b, k) => a + (b - a) * k;
  const P = (t, a, d = .4) => cl((t - a) / d);                                   // 0 to 1, starting at a, lasting d seconds
  const out = k => 1 - Math.pow(1 - k, 3), inout = k => k < .5 ? 4 * k * k * k : 1 - Math.pow(-2 * k + 2, 3) / 2;
  const back = k => k <= 0 ? 0 : k >= 1 ? 1 : 1 + 2.4 * Math.pow(k - 1, 3) + 1.4 * Math.pow(k - 1, 2);
  const pop = (t, a, d = .38) => back(P(t, a, d));                               // springy 0 to 1
  const { accent, second, dark, light } = col, third = col.third || light;
  const box = (x, y, w, h, r, fill, stroke, lw = 4) => { g.beginPath(); g.roundRect(x, y, w, h, r); if (fill) { g.fillStyle = fill; g.fill(); } if (stroke) { g.strokeStyle = stroke; g.lineWidth = lw; g.stroke(); } };
  const text = (s, x, y, size, c = light, align = 'center', font = 'Bold') => { g.font = `${size}px ${font}`; g.fillStyle = c; g.textAlign = align; g.textBaseline = 'alphabetic'; g.fillText(s, x, y); };
  const at = (x, y, s, fn, rot = 0, alpha = 1) => { if (s <= 0 || alpha <= 0) return; g.save(); g.globalAlpha *= alpha; g.translate(x, y); g.rotate(rot); g.scale(s, s); fn(); g.restore(); };
  const label = (s, x, y, size, bg, fg, k = 1, rot = 0) => at(x, y, k, () => { g.font = `${size}px Bold`; let w = g.measureText(s).width + size * .55; const fit = Math.min(1, (W - 60) / w); g.scale(fit, fit); g.fillStyle = bg; g.fillRect(-w / 2, -size * .56, w, size * 1.12); text(s, 0, size * .35, size, fg); }, rot);
  const line = (pts, k, c, w = 8, dash) => {                                     // draws the first k of a path
    let L = 0; for (let i = 1; i < pts.length; i++) L += Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]);
    if (k <= 0) return; let r = L * k; g.save(); g.strokeStyle = c; g.lineWidth = w; g.lineCap = g.lineJoin = 'round'; if (dash) g.setLineDash(dash);
    g.beginPath(); g.moveTo(...pts[0]);
    for (let i = 1; i < pts.length && r > 0; i++) { const d = Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]), q = Math.min(1, r / d); g.lineTo(lerp(pts[i - 1][0], pts[i][0], q), lerp(pts[i - 1][1], pts[i][1], q)); r -= d; }
    g.stroke(); g.restore(); };
  const arrow = (x1, y1, x2, y2, k, c = light, w = 8) => { const a = Math.atan2(y2 - y1, x2 - x1); line([[x1, y1], [x2 - Math.cos(a) * 16, y2 - Math.sin(a) * 16]], k, c, w); if (k > .95) at(x2, y2, 1, () => { g.fillStyle = c; g.beginPath(); g.moveTo(0, 0); g.lineTo(-27, -15); g.lineTo(-27, 15); g.fill(); }, a); };
  const tick = (x, y, size, c, k = 1) => at(x, y, 1, () => line([[-.5 * size, .02 * size], [-.12 * size, .4 * size], [.55 * size, -.4 * size]], k, c, size * .24));
  const cross = (x, y, size, c, k = 1) => at(x, y, 1, () => { line([[-size, -size], [size, size]], cl(k * 2), c, size * .4); line([[size, -size], [-size, size]], cl(k * 2 - 1), c, size * .4); });
  const tile = (s, x, y, w, h, bg, fg, k = 1, size = 44) => at(x, y, k, () => { box(-w / 2, -h / 2, w, h, 22, bg, bg === dark ? '#6a6a6a' : null); g.font = `${size}px Bold`; const f = Math.min(1, (w - 24) / g.measureText(s).width); text(s, 0, size * f * .35, size * f, fg); });
  const bubble = (s, x, y, bg, fg, k = 1, side = 1, size = 44) => at(x, y, k, () => { g.font = `${size}px Bold`; const w = Math.max(160, g.measureText(s).width + 80); box(-w / 2, -55, w, 110, 26, bg); g.fillStyle = bg; g.beginPath(); g.moveTo(side * (w / 2 - 70), 45); g.lineTo(side * (w / 2 - 20), 88); g.lineTo(side * (w / 2 - 26), 40); g.fill(); text(s, 0, size * .35, size, fg); });
  const robot = (x, y, t, s = 1, mood = 'ok') => at(x, y + Math.sin(t * 5) * 3, s, () => { const m = mood === 'bad' ? second : accent;
    line([[0, -52], [0, -74]], 1, light, 7); g.fillStyle = third; g.beginPath(); g.arc(0, -80, 10, 0, 7); g.fill();
    box(-76, -18, 16, 36, 6, light); box(60, -18, 16, 36, 6, light); box(-62, -54, 124, 104, 26, m); box(-46, -34, 92, 58, 16, dark);
    const bl = (t % 2.6) < .12 ? .15 : 1; g.fillStyle = light; for (const e of [-20, 20]) { g.save(); g.translate(e, -6); g.scale(1, bl); g.beginPath(); g.arc(0, 0, 9, 0, 7); g.fill(); g.restore(); }
    g.strokeStyle = light; g.lineWidth = 5; g.beginPath(); mood === 'bad' ? g.arc(0, 20, 9, Math.PI * 1.15, Math.PI * 1.85) : g.arc(0, 8, 9, .2, Math.PI - .2); g.stroke(); });
  const person = (x, y, s = 1, c = light) => at(x, y, s, () => { g.fillStyle = c; g.beginPath(); g.arc(0, -42, 34, 0, 7); g.fill(); g.beginPath(); g.moveTo(-62, 62); g.bezierCurveTo(-62, -14, 62, -14, 62, 62); g.closePath(); g.fill(); });
  const gear = (x, y, t, s = 1, c = third) => at(x, y, s, () => { g.rotate(t * 1.6); for (let i = 0; i < 8; i++) { g.rotate(Math.PI / 4); box(-13, -72, 26, 34, 5, c); } g.fillStyle = c; g.beginPath(); g.arc(0, 0, 52, 0, 7); g.fill(); g.fillStyle = dark; g.beginPath(); g.arc(0, 0, 22, 0, 7); g.fill(); });
  const flag = (s, x, y, k = 1, c = second) => at(x, y, k, () => { line([[0, 0], [0, -190]], 1, light, 8); g.fillStyle = c; g.beginPath(); g.moveTo(-4, -190); g.lineTo(-150, -165); g.lineTo(-150, -100); g.lineTo(-4, -112); g.fill(); text(s, -76, -128, 36, light); });
  const burst = (t, a, x, y) => { const k = P(t, a, .8); if (k <= 0 || k >= 1) return; const cs = [accent, second, third, light]; for (let i = 0; i < 22; i++) { const n = i * 2.399, r = out(k) * (90 + (i * 37 % 80)); at(x + Math.cos(n) * r, y + Math.sin(n) * r + k * k * 50, 1, () => { g.fillStyle = cs[i % 4]; g.fillRect(-7, -7, 14, 14); }, n + k * 5, 1 - k * k); } };
  const backdrop = t => { g.fillStyle = dark; g.fillRect(0, 0, W, H); g.fillStyle = 'rgba(255,255,255,.08)'; for (let x = 30; x < W; x += 60) for (let y = 40; y < H; y += 60) g.fillRect(x - 1.5, y - 1.5, 3, 3);
    [[70, 90, second, 0], [W - 70, 120, accent, 1], [60, safe - 75, third, 2], [W - 58, safe - 95, second, 0], [W - 95, 48, light, 2]].forEach(([x, y, c, k], i) => { const a = Math.sin(t * .9 + i * 1.7); at(x + a * 7, y + Math.cos(t * .7 + i) * 8, 1, () => { g.fillStyle = g.strokeStyle = c; g.lineWidth = 5; g.beginPath(); if (k === 0) g.fillRect(-9, -9, 18, 18); else if (k === 1) { g.arc(0, 0, 12, 0, 7); g.stroke(); } else { g.moveTo(0, -12); g.lineTo(11, 9); g.lineTo(-11, 9); g.fill(); } }, t * .35 + i, .8); }); };
  const wipe = (t, c = accent) => { const k = inout(P(t, 0, .34)); if (k < 1) { const x = lerp(-60, W + 100, k); g.fillStyle = c; g.beginPath(); g.moveTo(x + 60, 0); g.lineTo(W + 220, 0); g.lineTo(W + 220, H); g.lineTo(x - 60, H); g.fill(); } };
  return { W, H, safe, accent, second, third, dark, light, cl, lerp, P, out, inout, pop, box, text, at, label, line, arrow, tick, cross, tile, bubble, robot, person, gear, flag, burst, backdrop, wipe };
}
if (typeof module !== 'undefined') module.exports = makeKit;
