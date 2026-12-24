"""Things that sit on top of the speaker: big styled words, floating pictures, hand-drawn doodles and zooms."""
import html, re, shutil, unicodedata
from fontTools.ttLib import TTFont
from .util import *

SIDES = ("auto", "left", "right", "top", "low")
SIZES = {"small": 240, "medium": 350, "large": 500}
MOVES = ("float", "still", "spin")
LOOKS = ("glow", "flat")
COLORS = ("accent", "second", "third", "light", "dark")
BIG = 1.7                                  # how much larger a *starred* word is

# Line drawings in a 200 x 200 box. A path that starts with * is drawn in the accent colour
RUPEE = "M{0} {1}h{2}M{0} {3}h{2}M{0} {1}h{4}c{5} 0 {5} {6} 0 {6}h-{4}l{2} {7}"
DOODLES = {
    "sad-person": ["M132 52A32 32 0 1 1 68 52A32 32 0 1 1 132 52", "M83 46q6 6 12 0M106 46q6 6 12 0", "M88 70q12 -13 24 0", "M84 82L80 140Q100 148 120 140L116 82",
                   "M91 144V186H76M109 144V186H124", "M83 94Q48 108 78 128", "M117 94Q158 92 134 44"],
    "happy-person": ["M132 58A32 32 0 1 1 68 58A32 32 0 1 1 132 58", "M88 50v5M112 50v5", "M84 66q16 18 32 0", "M84 88L80 144Q100 152 120 144L116 88",
                     "M91 148V188H76M109 148V188H124", "M83 98Q56 92 42 54", "M117 98Q144 92 158 54"],
    "pill": ["M62 118L118 62a27 27 0 0 1 38 38L100 156a27 27 0 0 1 -38 -38Z", "M90 90L128 128", "*M34 60l14 8M60 32l8 14M150 166l-6 -14M172 142l-14 -6"],
    "bowl": ["M28 96H172Q168 164 100 164Q32 164 28 96Z", "M74 172H126", "*M74 80q-10 -12 0 -24t0 -24M100 80q-10 -12 0 -24t0 -24M126 80q-10 -12 0 -24t0 -24"],
    "idli": ["M30 122C30 82 60 66 100 66C140 66 170 82 170 122C170 144 140 152 100 152C60 152 30 144 30 122Z", "M34 130Q100 154 166 130", "M76 94v2M104 86v2M128 102v2M92 112v2M60 114v2M144 120v2",
             "*M78 50q-8 -10 0 -20M104 46q-8 -10 0 -20M130 50q-8 -10 0 -20"],
    "coin": ["M162 100A62 62 0 1 1 38 100A62 62 0 1 1 162 100", "*" + RUPEE.format(76, 70, 48, 88, 14, 26, 36, 32)],
    "money": ["M24 58H176V142H24Z", "M126 100A26 26 0 1 1 74 100A26 26 0 1 1 126 100", "*" + RUPEE.format(90, 86, 22, 94, 6, 12, 16, 14), "M40 74v2M160 124v2"],
    "card": ["M36 52H164Q176 52 176 64V136Q176 148 164 148H36Q24 148 24 136V64Q24 52 36 52Z", "*M24 80H176", "M42 122H84M132 122H158"],
    "bulb": ["M78 138C78 114 52 108 52 78A48 48 0 0 1 148 78C148 108 122 114 122 138Z", "M80 150H120M86 162H114", "M88 136L84 92L100 104L116 92L112 136", "*M100 8V18M30 30L40 38M170 30L160 38M14 82H28M186 82H172"],
    "heart": ["M100 166C16 110 32 44 74 44C92 44 100 58 100 70C100 58 108 44 126 44C168 44 184 110 100 166Z"],
    "star": ["M100 28L122 76L174 82L136 118L146 170L100 144L54 170L64 118L26 82L78 76Z"],
    "sparkles": ["M84 40Q90 102 146 108Q90 114 84 176Q78 114 22 108Q78 102 84 40Z", "*M152 20Q155 48 182 52Q155 56 152 84Q149 56 122 52Q149 48 152 20Z"],
    "question": ["M62 72C62 22 140 22 140 72C140 104 100 100 100 134", "M100 164V167"],
    "exclaim": ["M100 30V126", "M100 160V163"],
    "speech": ["M46 34H154Q170 34 170 50V110Q170 126 154 126H92L60 162L66 126H46Q30 126 30 110V50Q30 34 46 34Z", "*M68 80v2M100 80v2M132 80v2"],
    "angry-speech": ["M46 34H154Q170 34 170 50V110Q170 126 154 126H92L60 162L66 126H46Q30 126 30 110V50Q30 34 46 34Z",
                     "*M66 58L58 102M84 58L76 102M54 72H90M50 88H86", "*M108 58V86M108 100V102", "*M138 60V92M124 68L152 84M152 68L124 84"],
    "lips": ["M26 98C54 66 84 62 100 78C116 62 146 66 174 98C146 144 54 144 26 98Z", "M26 98Q100 112 174 98"],
    "clock": ["M164 100A64 64 0 1 1 36 100A64 64 0 1 1 164 100", "*M100 58V100L130 118", "M100 44V48M156 100H152M100 156V152M44 100H48"],
    "phone": ["M68 22H132Q146 22 146 36V164Q146 178 132 178H68Q54 178 54 164V36Q54 22 68 22Z", "M54 148H146M54 48H146", "M100 162V164", "*M74 84H126M74 104H110"],
    "laptop": ["M50 44H150Q156 44 156 50V124H44V50Q44 44 50 44Z", "M24 146L38 126H162L176 146Q176 152 170 152H30Q24 152 24 146Z", "*M84 70L68 84L84 98M116 70L132 84L116 98"],
    "robot": ["M56 62H144Q156 62 156 74V138Q156 150 144 150H56Q44 150 44 138V74Q44 62 56 62Z", "M100 62V38", "*M108 30A8 8 0 1 1 92 30A8 8 0 1 1 108 30", "M80 92v8M120 92v8", "M76 122H124", "M44 92H30V122H44M156 92H170V122H156"],
    "chart": ["M34 30V166H172", "*M50 144L82 108L108 124L158 58M130 58H159V88"],
    "arrow": ["M26 146C54 62 108 48 164 88", "M132 58L166 89L126 104"],
    "tick": ["*M40 106L82 150L164 50"],
    "cross": ["*M50 50L150 150", "*M150 50L50 150"],
    "fire": ["M102 22C112 60 154 78 150 124C148 156 124 172 100 172C74 172 50 152 50 122C50 98 66 90 72 66C84 76 88 88 88 98C100 80 108 54 102 22Z", "*M100 172C82 172 78 146 100 122C122 146 118 172 100 172"],
    "sleep": ["M34 112H82L34 166H82", "*M96 66H132L96 106H132", "M144 28H170L144 58H170"],
    "house": ["M28 100L100 38L172 100", "M48 86V164H152V86", "*M84 164V120H116V164"],
    "rocket": ["M100 18C134 50 138 100 124 138H76C62 100 66 50 100 18Z", "M114 78A14 14 0 1 1 86 78A14 14 0 1 1 114 78", "M70 104L44 144L76 134M130 104L156 144L124 134", "*M84 150Q100 206 116 150"],
}

CSS = """
.shade{position:absolute;opacity:0}
.words{position:absolute;opacity:0;display:flex;flex-direction:column;justify-content:center;font-family:Bold,Other,sans-serif;color:#fff;line-height:1.16}
.wl{white-space:nowrap;width:max-content}.ww{display:inline-block;margin:0 .12em;text-shadow:0 .04em .1em rgba(0,0,0,.65)}
.ww.big{font-size:1.7em;line-height:1.08;color:var(--hue)}
.glow .ww.big{text-shadow:0 0 .1em color-mix(in srgb,var(--hue) 75%,transparent),0 0 .38em color-mix(in srgb,var(--hue) 55%,transparent),0 .03em .08em rgba(0,0,0,.5)}
.glow .ww{text-shadow:0 0 .22em rgba(255,255,255,.35),0 .04em .1em rgba(0,0,0,.65)}
.st{position:absolute;opacity:0}.st img{width:100%;height:100%;object-fit:contain;display:block;filter:drop-shadow(0 14px 22px rgba(0,0,0,.45))}
.st.glow img{filter:drop-shadow(0 0 16px var(--hue)) drop-shadow(0 0 42px var(--hue))}
.st svg{width:100%;height:100%;overflow:visible;display:block;filter:drop-shadow(0 3px 5px rgba(0,0,0,.55))}
.st path{fill:none;stroke-width:6;stroke-linecap:round;stroke-linejoin:round;stroke-dasharray:1;stroke-dashoffset:1}
"""

# One picture of the same wobbly line for each of three filters; swapping them looks like it is drawn by hand, frame by frame
DEFS = '<svg width="0" height="0" style="position:absolute"><defs>' + "".join(
    f'<filter id="wob{i}" filterUnits="userSpaceOnUse" x="-20" y="-20" width="240" height="240"><feTurbulence type="fractalNoise" baseFrequency=".022" numOctaves="2" seed="{i + 3}"/>'
    f'<feDisplacementMap in="SourceGraphic" scale="7"/></filter>' for i in range(3)) + "</defs></svg>"

JS = """
const cl=x=>Math.min(1,Math.max(0,x)),spring=k=>k<=0?0:k>=1?1:1+2.4*Math.pow(k-1,3)+1.4*Math.pow(k-1,2);
const during=(a,b,fn)=>{const o={x:0},go=()=>fn(Math.max(0,Math.min(b-a,tl.time()-a)),b-a);tl.to(o,{x:1,duration:b-a,ease:"none",onStart:go,onUpdate:go},a)};
const fit=(e,w,h,max)=>{if(e._f===document.fonts.status)return;e._f=document.fonts.status;e.style.fontSize="100px";
 const L=[...e.children],ww=Math.max(...L.map(x=>x.offsetWidth)),hh=L.reduce((s,x)=>s+x.offsetHeight,0);e.style.fontSize=Math.min(max,100*w/ww,100*h/hh)+"px"};
const say=(s,shade,a,b,at,w,h,max)=>{const e=document.querySelector(s),d=document.querySelector(shade),W=[...e.querySelectorAll(".ww")];tl.set([s,shade],{opacity:0},b);
 during(a,b,(t,n)=>{fit(e,w,h,max);const z=cl((n-t)/.16);e.style.opacity=t<n?z:0;d.style.opacity=t<n?Math.min(z,cl(t/.3)):0;
 W.forEach((x,i)=>{const k=cl((t-at[i])/.3);x.style.opacity=cl(k*1.6);x.style.transform=`translateY(${(1-spring(k))*.45}em) scale(${.8+.2*spring(k)})`;x.style.filter=k<1?`blur(${(1-k)*7}px)`:"none"})})};
const stick=(s,a,b,move,tilt,ph)=>{const e=document.querySelector(s),P=[...e.querySelectorAll("path")],g=e.querySelector("g");tl.set(s,{opacity:0},b);
 during(a,b,(t,n)=>{const k=g?1:spring(cl(t/.4)),z=cl((n-t)/.16),f=move==="still"?0:1;e.style.opacity=t<n?Math.min(z,cl(t/.08)):0;
 const r=move==="spin"?t*50:tilt+f*Math.sin(t*1.3+ph)*3;e.style.transform=`translateY(${f*Math.sin(t*1.9+ph)*9}px) rotate(${r}deg) scale(${k*(.85+.15*z)})`;
 if(g){g.setAttribute("filter",`url(#wob${Math.floor(t*6)%3})`);const q=Math.min(.16,.8/P.length);P.forEach((p,i)=>{const d=cl((t-i*q)/.34);p.style.strokeDashoffset=1-d;p.style.opacity=d>0?1:0})}})};
"""


def esc(s):
    return html.escape(str(s))


def one_of(n, x, field, choices, default):
    v = x.get(field, default)
    if v not in choices:
        fail(f"Animation {n}: {field} must be one of {', '.join(map(str, choices))} (got '{v}').")
    x[field] = v


def check(n, x):
    """Look over the options of a zoom, float, doodle or words before anything is made."""
    k = x["kind"]
    if k == "zoom":
        one_of(n, x, "speed", ("quick", "slow"), "quick")
        try:
            x["to"] = float(x.get("to", 1.25))
        except (TypeError, ValueError):
            fail(f"Animation {n}: to: is how much larger the picture gets, like 1.25.")
        if not 1.02 <= x["to"] <= 2:
            fail(f"Animation {n}: a zoom goes to: between 1.02 and 2 (got {x['to']:g}).")
        return
    one_of(n, x, "place", SIDES, "auto")
    one_of(n, x, "color", COLORS, "light" if k == "doodle" else "accent")
    if k == "words":
        return one_of(n, x, "look", LOOKS, "glow")
    one_of(n, x, "size", tuple(SIZES), "medium")
    one_of(n, x, "move", MOVES, "float")
    if k == "doodle":
        d = x["draw"]
        if isinstance(d, str) and d not in DOODLES:
            fail(f"Animation {n}: there is no doodle called '{d}'. Ready ones: {', '.join(DOODLES)}. Or give a list of SVG paths in a 200 x 200 box.")
        if not isinstance(d, str) and not all(re.fullmatch(r"\*?\s*M[MmLlHhVvCcSsQqTtAaZz\d\s,.\-]+", str(p)) for p in d):
            fail(f"Animation {n}: draw: needs a doodle name, or a list of SVG paths that each start with M.")


def timing(n, x, words, speech, find):
    """Split the lines into words, and give each word the moment it is said."""
    lines, clock_, i = x["lines"] if isinstance(x["lines"], list) else [x["lines"]], x["t"], 0
    heard = [w for w in words if w["a"] >= x["t"] - .05]
    out, known = [], []
    for ln in lines:
        on = None
        if isinstance(ln, dict):
            on, ln = ln.get("on", ln.get(True)), ln.get("text")
        if not str(ln or "").strip():
            fail(f"Animation {n}: one of the lines: has no text.")
        row, star = [], False
        if on is not None:                                     # this line waits for these words
            clock_ = find(on, words, 1, clock_)
            i = next(j for j, w in enumerate(heard) if w["a"] >= clock_ - .01)
        for j, tok in enumerate(str(ln).split()):
            big = star or "*" in tok
            star ^= tok.count("*") % 2 == 1
            tok = tok.replace("*", "")
            if not tok:
                continue
            key, at = norm(tok), clock_ if on is not None and not row else None
            hit = next((m for m in range(i, min(len(heard), i + 8)) if key and norm(heard[m]["w"]) == key), None)
            if hit is not None and (at is None or hit == i):
                at, i = heard[hit]["a"], hit + 1
                clock_, x["last"] = at, heard[hit]["b"]
            row.append({"w": tok, "big": big})
            known.append(at)
        out.append(row)
    known[0] = x["t"] if known[0] is None else known[0]
    for a, v in enumerate(known):                              # words that were not heard come between their neighbours
        if v is None:
            b = next((k for k in range(a, len(known)) if known[k] is not None), None)
            step = .14 if b is None else min(.3, max(0, known[b] - known[a - 1]) / (b - a + 1))
            known[a] = known[a - 1] + step
    it = iter(known)
    for w in (w for row in out for w in row):
        w["t"] = round(next(it), 3)
    x["lines"] = out
    if x.get("hold") is None and not x.get("until"):
        x["end"] = min(speech, max(x["t"] + 1.6, known[-1] + 1, x.pop("last", 0) + .5))
    said = {q for w in words if x["t"] - .5 <= w["a"] < x["end"] + .5 for q in re.findall(r"[a-z0-9]+", w["w"].lower())}
    shown = [q for row in out for w in row for q in re.findall(r"[a-z0-9]+", w["w"].lower())]
    if len(shown) >= 3 and sum(q in said for q in shown) < len(shown) / 2:
        warn(f"The big words at {x['t']:.1f}s don't match what is said there. Check that they keep the speaker's meaning.")
    if known[-1] > x["end"] - .3:
        warn(f"Some of the big words at {x['t']:.1f}s appear after they are due to leave. Use a longer hold:, or fewer words.")


def zoom_at(t, zooms):
    """How much closer than usual the picture is at a moment (1 = usual)."""
    z = 1.0
    for a, b, to, speed in zooms:
        if a <= t < b:
            out = min(.4, (b - a) / 3)
            come = min(.35, (b - a) / 3) if speed == "quick" else b - a - out
            k = min(1, (t - a) / come, (b - t) / out)
            z = max(z, 1 + (to - 1) * k * k * (3 - 2 * k))
    return z


def faces_during(spans, t0, t1):
    """Every face on screen between two moments, larger while the picture is zoomed in. A blurred one may be covered."""
    out = []
    for s in spans:
        if any(a <= t0 + .05 and b >= t1 - .05 for a, b in s.get("blurs", [])):
            continue
        if s["f0"] / FPS < t1 and s["f1"] / FPS > t0:
            z = max([to for a, b, to, _ in s.get("zooms", []) if a < t1 and b > t0] or [1])
            out += [[x - w * (z - 1) / 2, y - h * (z - 1) / 2, w * z, h * z] for x, y, w, h in s["faces"]]
    return out


def width(row, cmap, font):
    """Rough width of a line, in font sizes. Other alphabets are estimated; the page makes the exact fit."""
    n = 0
    for w in row:
        s = sum(font["hmtx"][cmap[ord(c)]][0] / font["head"].unitsPerEm if ord(c) in cmap else
                0 if unicodedata.category(c) == "Mn" else .62 for c in w["w"])
        n += (s + .24) * (BIG if w["big"] else 1)
    return n


def region(x, faces, area, font_file):
    """Where the big words go: beside, above or below the face, wherever they can be largest."""
    ax, ay, aw, ah = area
    tall = ah > 1.5 * aw
    top, low = (ay + 230, 1540) if tall else (ay + 24, ay + ah - 24)
    left, right = ax + 56, ax + aw - 56
    f = TTFont(font_file)
    cmap = f.getBestCmap()
    w = max(width(r, cmap, f) for r in x["lines"])
    h = sum(1.16 * (BIG * .94 if any(q["big"] for q in r) else 1) for r in x["lines"])
    most = 165 if tall else 125 if ah > aw else 104
    rooms = {}
    if faces:
        l, r = min(q[0] for q in faces), max(q[0] + q[2] for q in faces)
        t, b = min(q[1] for q in faces), max(q[1] + q[3] for q in faces)
        rooms = {"low": (left, max(top, b + 36), right - left, low - max(top, b + 36)), "top": (left, top, right - left, t - 30 - top),
                 "left": (left, top, l - 56 - left, low - top), "right": (r + 56, top, right - r - 56, low - top)}
    size = {k: min(most, v[2] / w, v[3] / h) for k, v in rooms.items() if v[2] > 40 and v[3] > 40}
    want = x["place"]
    if want == "auto":
        want = max(size, key=lambda k: size[k] * ((1.15 if tall else .65) if k == "low" else 1), default="low")
    if size.get(want, 0) < 40:                                  # no clear room: a sensible spot, and the check reports the face
        half = (right - left) // 2 - 20
        rooms[want] = {"left": (left, top, half, low - top), "right": (right - half, top, half, low - top),
                       "top": (left, top, right - left, (low - top) * .34)}.get(want, (left, low - (low - top) * .36, right - left, (low - top) * .36))
    rx, ry, rw, rh = rooms[want]
    size = min(most, rw / w, rh / h)
    if size < 40:
        warn(f"The big words at {x['t']:.1f}s will be small. Use fewer words, or more lines with one or two words each.")
    th = min(rh, h * size + 24)
    ry = ry + rh - th if want == "low" and not tall else ry + min(rh - th, 60) if want == "low" else ry if want == "top" else \
        min(max(ry, (sum(q[1] + q[3] / 2 for q in faces) / len(faces) if faces else ry + rh / 2) - th / 2), ry + rh - th)
    return want, [round(v) for v in (rx, ry, rw, th)], most


def shade(side, box, area, color):
    """Darkens the picture softly behind the words so they stay readable."""
    ax, ay, aw, ah = area
    x, y, w, h = box
    if side == "low":
        y0 = max(ay, y - 170)
        return ax, y0, aw, ay + ah - y0, f"linear-gradient(to bottom,transparent,{color}b0 {min(60, 17000 // (ay + ah - y0))}%,{color}d8)"
    if side == "top":
        return ax, ay, aw, y + h + 150 - ay, f"linear-gradient(to top,transparent,{color}b0 45%,{color}d8)"
    if side == "left":
        return ax, ay, x + w + 90 - ax, ah, f"linear-gradient(to left,transparent,{color}a0 45%,{color}c0)"
    return x - 90, ay, ax + aw - x + 90, ah, f"linear-gradient(to right,transparent,{color}a0 45%,{color}c0)"


def overlap(a, b):
    return max(0, min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])) * max(0, min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])) / (a[2] * a[3])


def spot(w, h, place, faces, taken, area):
    """The clearest place for a floating picture: off the face, off other graphics, and near the speaker."""
    ax, ay, aw, ah = area
    tall = ah > 1.5 * aw
    x0, x1, y0, y1 = ax + 40, ax + aw - 40 - w, ay + (240 if tall else 20), (1540 if tall else ay + ah - 20) - h
    fx = sum(f[0] + f[2] / 2 for f in faces) / len(faces) if faces else ax + aw / 2
    fy = sum(f[1] + f[3] / 2 for f in faces) / len(faces) if faces else ay + ah * .4
    # the neck and chest: better than the face, but beside the speaker is better still
    chest = [(f[0] - f[2] * .1, f[1] + f[3], f[2] * 1.2, max(1, ay + ah - f[1] - f[3])) for f in faces]
    body = [(f[0] - f[2] * 1.3, f[1] + f[3] * 1.2, f[2] * 3.6, max(1, ay + ah - f[1] - f[3] * 1.2)) for f in faces]
    head = [(f[0] - f[2] * .28, f[1] - f[3] * .3, f[2] * 1.56, f[3] * 1.35) for f in faces]     # with hair and ears
    best = None
    for i in range(19):
        for j in range(25):
            x, y = x0 + (x1 - x0) * i / 18, y0 + (y1 - y0) * j / 24
            cx, cy = x + w / 2, y + h / 2
            if place == "left" and cx > min(fx, ax + aw * .5) or place == "right" and cx < max(fx, ax + aw * .5) or \
                    place == "top" and cy > ay + ah * .4 or place == "low" and cy < ay + ah * .55:
                continue
            c = 9 * sum(overlap((x, y, w, h), f) for f in faces) + 2 * sum(overlap((x, y, w, h), f) for f in head) + 5 * sum(overlap((x, y, w, h), q) for q in taken) + \
                .6 * sum(overlap((x, y, w, h), q) for q in chest) + .25 * sum(overlap((x, y, w, h), q) for q in body) + (abs(cx - fx) + 1.4 * abs(cy - fy)) / 4000
            if best is None or c < best[0]:
                best = c, x, y
    return (round(best[1]), round(best[2])) if best else (round((x0 + x1) / 2), round((y0 + y1) / 2))


def hidden(box, faces):
    """The largest part of any one face that a box covers."""
    return max([overlap(f, box) for f in faces] or [0])


def lines_html(i, x, box, side):
    align = {"left": "flex-start", "right": "flex-start"}.get(side, "center")
    rows = "".join('<div class="wl">' + "".join(f'<span class="ww{" big" if w["big"] else ""}">{esc(w["w"])}</span>' for w in r) + "</div>" for r in x["lines"])
    return f'<div class="words {x["look"]}" id="a{i}" style="--hue:var(--{x["color"]});left:{box[0]}px;top:{box[1]}px;width:{box[2]}px;height:{box[3]}px;align-items:{align}">{rows}</div>'


def doodle_svg(x):
    out = []
    for p in DOODLES[x["draw"]] if isinstance(x["draw"], str) else [str(p) for p in x["draw"]]:
        c = "var(--accent)" if p.startswith("*") and x["color"] != "accent" else "var(--hue)"
        out += [f'<path pathLength="1" style="stroke:{c}" d="{esc(q.strip())}"/>' for q in re.findall(r"M[^M]+", p.lstrip("* "))]
    return f'<svg viewBox="0 0 200 200"><g>{"".join(out)}</g></svg>'


def picture(i, x, bdir):
    """Copy a picture in, and return its shape (width / height)."""
    import cv2
    ext = Path(x["path"]).suffix.lower()
    shutil.copy(x["path"], bdir / f"img{i}{ext}")
    if ext == ".svg":
        return f'<img src="img{i}{ext}">', 1
    img = cv2.imread(x["path"], cv2.IMREAD_UNCHANGED)
    if img is None:
        fail(f"{x['file']} could not be opened as a picture. Use a PNG with a see-through background.")
    if img.ndim < 3 or img.shape[2] < 4 or img[..., 3].min() > 250:
        warn(f"{x['file']} has no see-through background, so it will float as a square. A PNG with the background removed looks better.")
    return f'<img src="img{i}{ext}">', img.shape[1] / img.shape[0]
