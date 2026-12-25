"""Captions and graphics, written as a web page that HyperFrames turns into video."""
import html, json, os, re, shutil
from fontTools.ttLib import TTFont
from . import overlay
from .reel import OVER, STAGE
from .util import *

SAFE_TOP, SAFE_BOTTOM = 230, 1560      # Instagram, TikTok and Shorts put their own buttons outside this
HEIGHT = {"title": 270, "name": 160, "number": 360, "keyword": 190, "quote": 380, "image": 470, "compare": 360, "definition": 350}


PLAY = '<svg viewBox="0 0 94 67"><rect width="94" height="67" rx="17" fill="#ff0033"/><path d="M36 18L64 33.5L36 49Z" fill="#fff"/></svg>'


def esc(s):
    return html.escape(str(s))


def groups(words, cfg, exact, phrases=False):
    """Captions: a few big words at a time, or (phrases) a calm line or two."""
    out, cur = [], []
    limit = 12 if phrases else int(cfg.get("max_words", 4)) + (0 if exact else 3)
    width = int(cfg.get("width") or 58) if phrases else 24 if exact else 44
    for i, w in enumerate(words):
        cur.append(w)
        nxt = words[i + 1] if i + 1 < len(words) else None
        if not nxt or len(cur) >= limit or len(" ".join(x["w"] for x in cur + [nxt])) > width \
                or nxt["a"] - w["b"] > .45 or re.search(r"[.?!]$" if phrases else r"[.?!,]$", w["w"]) \
                or phrases and re.search(r"[,;:]$", w["w"]) and len(" ".join(x["w"] for x in cur)) > 24 \
                and not any(re.search(r"[.?!]$", x["w"]) for x in words[i + 1:i + 3]):
            out.append(cur); cur = []
    res = []
    for i, g in enumerate(out):
        end = g[-1]["b"] + .25
        if i + 1 < len(out):
            end = min(max(end, out[i + 1][0]["a"] if out[i + 1][0]["a"] - g[-1]["b"] < .5 else end), out[i + 1][0]["a"])
        res.append((g, g[0]["a"], end))
    return res


def captions(words, cfg, exact, phrases, big):
    """Captions for everything except the stretches where big words take their place."""
    out, last = [], 0
    for a, b in sorted((x["t"], x["end"]) for x in big) + [(1e9, 1e9)]:
        # a sentence that begins just before the big words leave is shown whole, a moment late
        new = [w["a"] for v, w in zip(words, words[1:]) if max(last - 1.2, 0) < w["a"] < last and re.search(r"[.?!]$", v["w"])]
        part = [w | {"a": max(w["a"], last), "b": max(w["b"], last + .1)} for w in words if (new or [last])[-1] - .01 <= w["a"] < a - .01]
        out += [(g, t0, min(t1, a)) for g, t0, t1 in groups(part, cfg, exact, phrases)]
        last = b
    return out


def covered(top, height, t0, t1, spans, clips):
    """How much of a face a band would cover between two times (0 = clear)."""
    worst = 0
    for s in spans:
        if s["f0"] / FPS >= t1 or s["f1"] / FPS <= t0:
            continue
        if any(c["t"] <= max(t0, s["f0"] / FPS) and c["end"] >= min(t1, s["f1"] / FPS) and c.get("show", "full") == "full" for c in clips):
            continue
        for _, y, _, h in overlay.faces_during([s], t0, t1):
            worst = max(worst, (min(top + height, y + h) - max(top, y)) / max(1, h))
    for c in clips:
        if c.get("show", "full") != "full" and c["t"] < t1 and c["end"] > t0:
            y = c.get("y", 875)
            worst = max(worst, (min(top + height, y + 495) - max(top, y)) / 495)
    return max(0, worst)


def place(options, height, t0, t1, spans, clips):
    return min(options, key=lambda y: (round(covered(y, height, t0, t1, spans, clips), 1), options.index(y)))


def card(a, i, d, bdir):
    k = a["kind"]
    items = lambda cls: "".join(f'<div class="{cls} it">{esc(x)}</div>' for x in a["items"])
    if k == "title":
        return f'<div class="title">{esc(a["text"])}</div>'
    if k == "name":
        role = f'<div class="role">{esc(a["role"])}</div>' if a.get("role") else ""
        return f'<div class="name"><b>{esc(a["text"])}</b>{role}</div>'
    if k == "number":
        lab = f'<div class="lab">{esc(a["label"])}</div>' if a.get("label") else ""
        m = re.fullmatch(r"(\D*)(\d+(?:\.\d+)?)(\D*)", str(a["value"]).replace(",", ""))
        a["count"] = [m[1], float(m[2]), m[3], len(m[2].split(".")[1]) if "." in m[2] else 0, "," in str(a["value"])] if m else None
        return f'<div class="card num"><div class="val">{esc(a["value"])}</div>{lab}</div>'
    if k == "keyword":
        return f'<div class="kw">{esc(a["text"])}</div>'
    if k == "quote":
        by = f'<div class="by">{esc(a["by"])}</div>' if a.get("by") else ""
        return f'<div class="card quote"><div class="mark">&ldquo;</div>{esc(a["text"])}{by}</div>'
    if k == "list":
        head = f'<div class="head">{esc(a["title"])}</div>' if a.get("title") else ""
        return f'<div class="card list">{head}{items("li")}</div>'
    if k == "flow":
        return '<div class="flow">' + '<div class="arrow it">&darr;</div>'.join(f'<div class="step it">{esc(x)}</div>' for x in a["items"]) + "</div>"
    if k == "compare":
        def side(v, c):
            v = v if isinstance(v, dict) else {"title": v}
            return f'<div class="side {c} it"><b>{esc(v["title"])}</b><span>{esc(v.get("text", ""))}</span></div>'
        return f'<div class="cmp">{side(a["left"], "l")}<div class="vs it">vs</div>{side(a["right"], "r")}</div>'
    if k == "definition":
        return f'<div class="card def"><div class="term">{esc(a["term"])}</div>{esc(a["text"])}</div>'
    if k == "image":
        ext = os.path.splitext(a["path"])[1]
        shutil.copy(a["path"], bdir / f"img{i}{ext}")
        cap = f'<div class="lab">{esc(a["caption"])}</div>' if a.get("caption") else ""
        return f'<div class="card pic"><img src="img{i}{ext}">{cap}</div>'


def height(a, boxed=False):
    k = a["kind"]
    if boxed and k == "flow":
        return 200
    if k == "list":
        return 90 + 92 * len(a["items"]) + (80 if a.get("title") else 0)
    if k == "flow":
        return 165 * len(a["items"]) - 50
    return HEIGHT[k]


CSS = """
@font-face{font-family:Bold;src:url(bold.ttf)}@font-face{font-family:Reg;src:url(reg.ttf)}
#fontload{position:absolute;opacity:0;font-family:Bold}
*{box-sizing:border-box;margin:0}body{margin:0;background:#000}
#root{position:relative;width:1080px;height:1920px;overflow:hidden;font-family:Reg,sans-serif;color:var(--light)}
#base{position:absolute;inset:0;width:1080px;height:1920px}
.a{position:absolute;left:70px;width:940px;display:flex;justify-content:center;opacity:0}
.cap{position:absolute;left:60px;width:960px;text-align:center;font-family:Bold,Other;line-height:1.12;color:#fff;opacity:0;
 text-shadow:0 0 14px rgba(0,0,0,.75),0 4px 10px rgba(0,0,0,.8);-webkit-text-stroke:10px rgba(0,0,0,.72);paint-order:stroke fill}
.cap span{display:inline-block;margin:0 .13em}
.card{background:var(--dark);border-radius:36px;padding:38px 46px;max-width:940px;box-shadow:0 18px 60px rgba(0,0,0,.45);font-size:50px;line-height:1.22}
.title{font-family:Bold;font-size:78px;line-height:1.08;text-align:center;background:var(--accent);color:var(--dark);padding:26px 40px;border-radius:28px;text-wrap:balance}
.name{background:var(--dark);border-left:14px solid var(--accent);border-radius:14px;padding:20px 36px;font-size:54px;margin-right:auto}
.name b{font-family:Bold;font-weight:400}.role{font-size:36px;color:var(--accent);margin-top:2px}
.num{text-align:center;min-width:520px}.val{font-family:Bold;font-size:190px;line-height:1;color:var(--accent);font-variant-numeric:tabular-nums}.lab{font-size:44px;margin-top:12px;text-align:center}
.kw{font-family:Bold;font-size:116px;line-height:1;text-align:center;color:var(--accent);-webkit-text-stroke:16px var(--dark);paint-order:stroke fill}
.quote{font-size:54px}.mark{font-family:Bold;font-size:130px;height:72px;line-height:1;color:var(--accent)}.by{font-size:36px;color:var(--accent);margin-top:18px}
.list{min-width:720px}.head{font-family:Bold;font-size:52px;color:var(--accent);margin-bottom:14px}.li{padding:12px 0 12px 52px;position:relative;font-size:48px}
.li:before{content:"";position:absolute;left:4px;top:30px;width:22px;height:22px;border-radius:6px;background:var(--accent)}
.flow{display:flex;flex-direction:column;align-items:center}.step{font-family:Bold;font-size:50px;background:var(--dark);border:5px solid var(--accent);border-radius:24px;padding:18px 44px;text-align:center}
.arrow{font-size:52px;line-height:62px;color:var(--second);font-family:Bold;text-shadow:0 2px 8px rgba(0,0,0,.7)}
.cmp{display:flex;align-items:stretch;width:940px;position:relative}.side{flex:1;padding:40px 34px;border-radius:32px;font-size:40px;min-height:250px;text-align:center}
.side b{display:block;font-family:Bold;font-weight:400;font-size:56px;margin-bottom:12px}.l{background:var(--dark);margin-right:10px}.r{background:var(--accent);color:var(--dark);margin-left:10px}
.vs{position:absolute;z-index:2;left:425px;top:80px;width:90px;height:90px;border-radius:50%;background:var(--second);color:#fff;font-family:Bold;font-size:40px;display:flex;align-items:center;justify-content:center}
.def{width:880px}.term{font-family:Bold;font-size:66px;color:var(--accent);margin-bottom:12px}
.pic{padding:18px}.pic img{display:block;max-width:800px;max-height:380px;border-radius:22px;margin:auto}
.stage{position:absolute;opacity:0;overflow:hidden;background:var(--dark)}.stage canvas{display:block}
.pcap{position:absolute;left:50px;width:980px;text-align:center;font-size:42px;line-height:1.5;color:#fff;opacity:0;text-wrap:balance}
.pcap span{background:rgba(0,0,0,.72);padding:6px 18px;border-radius:8px;-webkit-box-decoration-break:clone;box-decoration-break:clone}
.panel{position:absolute;left:0;width:1080px;overflow:hidden;background-color:var(--panel);background-size:cover;background-position:center}
.panel.grid{background-image:radial-gradient(rgba(255,255,255,.10) 1.6px,transparent 2px),linear-gradient(135deg,rgba(255,255,255,.05),transparent 60%);background-size:36px 36px,100% 100%}
#top{top:0;height:400px;display:flex;align-items:center;justify-content:center}#top img.logo{max-width:640px;max-height:230px}#top img.full{width:1080px;height:400px;object-fit:cover}
#low{top:1290px;height:630px;display:flex;flex-direction:column;align-items:center;justify-content:flex-start;padding-top:20px}
.hl{font-family:Bold;line-height:1;text-transform:uppercase;white-space:nowrap;padding:.04em .2em .08em;margin-bottom:8px}
.inband .flow{flex-direction:row;gap:14px}.inband .step{font-size:42px;padding:26px 24px}.inband .arrow{transform:rotate(-90deg);line-height:1}
.inband .card,.inband .l{box-shadow:0 0 0 4px rgba(255,255,255,.22)}
#mark{position:absolute;right:56px;top:226px;height:114px;max-width:480px;object-fit:contain;object-position:right center}
#handle{position:absolute;left:0;top:1590px;width:1080px;text-align:center;font-size:40px;color:#fff;opacity:.9;text-shadow:0 2px 8px rgba(0,0,0,.8)}
#bar{position:absolute;left:0;top:0;height:10px;width:1080px;background:var(--accent);transform-origin:0 0}
#end{position:absolute;inset:0;background:var(--dark);display:flex;flex-direction:column;align-items:center;justify-content:center;gap:60px;opacity:0}#end .el{padding:.12em .4em;line-height:1.1;font-size:64px;text-transform:uppercase;max-width:980px}#end .els{display:flex;flex-direction:column;align-items:center;gap:22px;padding:0}#end .els .last{font-family:Reg;font-size:50px;text-transform:none}
#end.top{justify-content:flex-start;padding-top:225px}#end.top img{width:856px;margin-top:40px}#end .els .last svg{height:67px;vertical-align:middle;margin-right:26px}#end .tag{font-family:Reg;font-size:58px;line-height:1.28;color:var(--light)}#end .tag u{text-decoration:none;border-bottom:8px solid var(--second);border-radius:0 0 12px 12px}
#end img{width:760px}#end div{font-family:Bold;font-size:60px;text-align:center;padding:0 90px}
"""


def text_width(s, font):
    """Width of a line of text, as a multiple of the font size."""
    f = TTFont(font)
    cmap, w = f.getBestCmap(), f["hmtx"]
    return sum(w[cmap.get(ord(c), ".notdef")][0] for c in s) / f["head"].unitsPerEm


def brand_art(name, key, bdir):
    """Copy one of the show's own pictures in, and return its new name."""
    f = inside(ROOT / "brand", name)
    if not f.is_file():
        fail(f"The picture {name} is not in brand/. Add it there, or change its name in brand.yaml.")
    shutil.copy(f, bdir / f"{key}{f.suffix}")
    return f"{key}{f.suffix}"


def panels(p, bdir, tl):
    """The logo panel above the video and the big headline below it."""
    b, pn = p["brand"], p["brand"].get("panel") or {}
    art = lambda name, key: brand_art(name, key, bdir)
    grid, bg = "grid", ""
    if pn.get("background_image"):
        grid, bg = "", f"background-image:url({art(pn['background_image'], 'panelbg')})"
    top = f'<img class="full" src="{art(pn["header_image"], "header")}">' if pn.get("header_image") else f'<img class="logo" src="{art(b["logo"], "panellogo")}">'
    heads = p["spec"]["headline"]
    face = inside(ROOT / "brand/fonts", b["fonts"]["bold"])
    size = min([178, int((465 / max(1, len(heads)) - 8) / 1.12)] + [int(1000 / (text_width(x.upper(), face) + .46)) for x in heads])
    if size < 60:
        warn("The headline is long, so it will be small. Use shorter lines.")
    looks = ["background:var(--second);color:#fff", "color:#fff", "background:var(--accent);color:var(--dark)", "color:#fff"]
    if len(heads) == 2:
        looks[1] = looks[2]
    for i, x in enumerate(pn.get("headline_colors") or []):
        if i < 4 and x:
            looks[i] = f"background:{x};color:{'#fff' if sum(int(x[j:j + 2], 16) * m for j, m in ((1, .3), (3, .59), (5, .11))) < 140 else '#15171C'}"
    rows = "".join(f'<div class="hl" style="font-size:{size}px;{looks[i]}">{esc(x)}</div>' for i, x in enumerate(heads))
    logos = p.get("logo_times", [])
    first = logos[0][1] if logos and logos[0][0] <= 0 else 0           # an opening logo animation: the still logo waits for it
    hide = ";opacity:0" if first else ""
    tl += [f'on("#top",{first:.3f},{p["total"]});']
    for a, z in logos[1 if first else 0:]:
        tl += [f'tl.set("#top",{{opacity:0}},{a:.3f});', f'tl.set("#top",{{opacity:1}},{z:.3f});']
    return [f'<div class="panel {grid}" id="top" style="{bg}{hide}">{top}</div>', f'<div class="panel {grid}" id="low" style="{bg}">{rows}</div>']


def build(p, spans, bdir):
    b, sp = p["brand"], p["spec"]
    c, f, cc = b["colors"], b["fonts"], (b.get("captions") or {}) | {k: v for k, v in (p["spec"].get("captions") or {}).items() if k == "width"}
    from .prepare import ROOT
    shutil.copy(ROOT / "node_modules/gsap/dist/gsap.min.js", bdir / "gsap.min.js")
    shutil.copy(ROOT / "studio/kit.js", bdir / "kit.js")
    for k, n in (("bold", "bold.ttf"), ("regular", "reg.ttf")):
        shutil.copy(inside(ROOT / "brand/fonts", f[k]), bdir / n)
    clips = [a for a in p["anims"] if a["kind"] == "clip"]
    tl, body, info = [], [], []
    size = int(cc.get("size", 72)) if p["exact_words"] else int(cc.get("size", 72)) * .8
    from . import animate                                         # here, because animate also uses this file
    drawn = p.get("scenes") is not None                          # a reel made from a script: scenes instead of footage
    show = (sp.get("captions") or {}).get("show", True) and not drawn
    caps = []
    panel, square = sp.get("style") == "panel", sp.get("style") == "square"
    bx, by, bw, bh = frame_of(sp)
    boxed, room = bh < H, 640 if panel else 800                # room: what is left above the captions
    stages = []
    if panel:
        body += panels(p, bdir, tl)
    if square:
        size *= .75 if p["exact_words"] else .95
        body.append(f'<img id="mark" src="{brand_art(b["logo"], "mark", bdir)}">')
    if boxed:
        clips = [x | {"show": "full"} for x in clips]          # a clip always fills the frame
    big = [a for a in p["anims"] if a["kind"] == "words"]
    for i, (g, t0, t1) in enumerate(captions(p["words"], cc, p["exact_words"], panel, big) if show else []):
        if panel:
            two = len(" ".join(w["w"] for w in g)) > 42
            y = by + bh - 26 - (126 if two else 63)
            caps.append((y, t0, t1))
            stages.append(f'<div class="pcap" id="c{i}" style="top:{y}px"><span>{esc(" ".join(w["w"] for w in g))}</span></div>')
            tl.append(f'on("#c{i}",{t0:.3f},{t1:.3f});')
            continue
        y = place([by + 830, by + bh - 150, by + 30] if square else [1390, 1240, 890], 120 if square else 180, t0, t1, spans, clips)
        caps.append((y, t0, t1))
        ws = "".join(f'<span id="w{i}_{j}">{esc(w["w"].upper() if cc.get("uppercase") else w["w"])}</span>' for j, w in enumerate(g))
        body.append(f'<div class="cap" id="c{i}" style="top:{y}px;font-size:{size}px">{ws}</div>')
        tl.append(f'on("#c{i}",{t0:.3f},{t1:.3f});')
        if p["exact_words"]:
            for j, w in enumerate(g):
                e = g[j + 1]["a"] if j + 1 < len(g) else t1
                tl.append(f'hot("#w{i}_{j}",{w["a"]:.3f},{e:.3f});')
    area, taken, floats = (bx, by, bw, bh), [], []
    taken += [((60, y, 960, 130), t0, t1) for y, t0, t1 in caps]
    for i, a in enumerate(x for x in p["anims"] if x["kind"] not in ("clip", "zoom")):
        if a["kind"] in OVER:
            floats.append((i, a))
            continue
        if a["kind"] == "words":
            faces = overlay.faces_during(spans, a["t"], a["end"])
            side, box, most = overlay.region(a, faces, area, inside(ROOT / "brand/fonts", f["bold"]))
            sx, sy, sw, sh, paint = overlay.shade(side, box, area, c["dark"])
            hide = overlay.hidden(box, faces)
            if hide > .25:
                warn(f"The big words at {a['t']:.1f}s cover part of a face. Try fewer words, or place: {'low' if side != 'low' else 'left'}.")
            info.append({"kind": "words", "t": round(a["t"], 2), "end": round(a["end"], 2), "y": box[1], "face_covered": round(hide, 2)})
            body += [f'<div class="shade" id="d{i}" style="left:{sx}px;top:{sy}px;width:{sw}px;height:{sh}px;background:{paint}"></div>', overlay.lines_html(i, a, box, side)]
            at = [round(max(0, w["t"] - a["t"]), 3) for row in a["lines"] for w in row]
            tl.append(f'say("#a{i}","#d{i}",{a["t"]:.3f},{a["end"]:.3f},{json.dumps(at)},{box[2]},{box[3]},{most});')
            taken.append((box, a["t"], a["end"]))
            continue
        if a["kind"] == "scene":
            body.insert(0, f'<div class="stage" id="a{i}" style="left:{bx}px;top:{by}px;width:{bw}px;height:{bh}px"><canvas id="cv{i}" width="{bw}" height="{bh}"></canvas></div>')
            tl.append(f'on("#a{i}",{a["t"]:.3f},{a["end"]:.3f});scene("#cv{i}",{json.dumps(a["size"])},{json.dumps(a["cue_t"])},{a["t"]:.3f},{a["end"]:.3f},(()=>{{{open(a["path"]).read()}\n;return draw}})());')
            info.append({"kind": "scene", "t": round(a["t"], 2), "end": round(a["end"], 2), "y": by, "face_covered": 0})
            continue
        h = height(a, boxed)
        floor = min([y for y, t0, t1 in caps if t0 < a["end"] and t1 > a["t"]] or [SAFE_BOTTOM]) - 24
        opts = [y for y in ([SAFE_TOP] if a["kind"] == "title" else []) + [floor - h, 940, SAFE_TOP] if SAFE_TOP <= y <= floor - h] or [SAFE_TOP]
        if boxed:
            if a["kind"] in STAGE:                              # the graphic takes over the picture
                if h > room - 20:
                    fail(f"The {a['kind']} at {a['t']:.1f}s is too tall for the {sp['style']} style. Use fewer items.")
                body.append(f'<div class="stage" id="s{i}" style="left:{bx}px;top:{by}px;width:{bw}px;height:{bh}px"></div>')
                tl.append(f'on("#s{i}",{a["t"]:.3f},{a["end"]:.3f});')
                opts = [by + max(16, (room - h) // 2)]
            elif square:
                low = by + bh - h - 24                          # a name tag goes under the captions when there is room
                under = a["kind"] == "name" and all(cy + 125 <= low for cy, t0, t1 in caps if t0 < a["end"] and t1 > a["t"])
                opts = [y for y in ([low] if under else []) + [min(floor, by + bh) - h, by + 24] if y >= by + 16]
            else:
                opts = [max(by + 16, min(floor, by + bh - 110) - h)]
        y = place(opts, h, a["t"], a["end"], [] if boxed and a["kind"] in STAGE else spans, clips)
        hide = 0 if boxed and a["kind"] in STAGE else covered(y, h, a["t"], a["end"], spans, clips)
        if hide > .25:
            warn(f"'{a['kind']}' at {a['t']:.1f}s covers part of a face. Try a shorter one, or another moment.")
        info.append({"kind": a["kind"], "t": round(a["t"], 2), "end": round(a["end"], 2), "y": y, "face_covered": round(hide, 2)})
        taken.append(((70, y, 940, h), a["t"], a["end"]))
        body.append(f'<div class="a{" inband" if boxed else ""}" id="a{i}" style="top:{y}px;height:{h}px;align-items:center">{card(a, i, h, bdir)}</div>')
        tl.append(f'pop("#a{i}",{a["t"]:.3f},{a["end"]:.3f});')
        if a["kind"] in ("list", "flow", "compare"):
            tl.append(f'each("#a{i} .it",{a["t"]:.3f},{min(.25 if a["kind"] == "compare" else .55, (a["end"] - a["t"]) * .5 / max(1, len(a.get("items", [1, 2])))):.3f});')
        if a.get("count"):
            tl.append(f'count("#a{i} .val",{json.dumps(a["count"])},{a["t"]:.3f});')
    body += stages
    for i, a in floats:                                         # last, so they can keep clear of everything else
        side = overlay.SIZES[a["size"]] * (.72 if panel else .85 if square else 1) * (1.3 if a.get("blur") else 1)
        art, shape = (overlay.doodle_svg(a), 1) if a["kind"] == "doodle" else overlay.picture(i, a, bdir)
        w, h = round(side * min(1, shape)), round(side / max(1, shape))
        faces = overlay.faces_during(spans, a["t"], a["end"])
        x, y = overlay.spot(w, h, a["place"], faces, [b for b, t0, t1 in taken if t0 < a["end"] and t1 > a["t"]], area)
        taken.append(((x, y, w, h), a["t"], a["end"]))
        hide = overlay.hidden((x, y, w, h), faces)
        if hide > .25:
            warn(f"The {'doodle' if a['kind'] == 'doodle' else 'picture'} at {a['t']:.1f}s covers part of a face. Try size: small, or another place:.")
        info.append({"kind": a["kind"], "t": round(a["t"], 2), "end": round(a["end"], 2), "y": y, "face_covered": round(hide, 2)})
        body.append(f'<div class="st{" glow" if a.get("glow") else ""}" id="a{i}" style="--hue:var(--{a["color"]});left:{x}px;top:{y}px;width:{w}px;height:{h}px">{art}</div>')
        tl.append(f'stick("#a{i}",{a["t"]:.3f},{a["end"]:.3f},"{a["move"]}",{float(a.get("tilt", 0)):g},{i * 1.7 % 6.28:.2f});')
    if drawn:
        more, js = animate.page(p, bdir)
        body, tl = more + body, tl + js
    if sp.get("channel_name") and not boxed:
        body.append(f'<div id="handle">{esc(b.get("handle") or b.get("name", ""))}</div>')
    if sp.get("progress_bar", True):
        body.append('<div id="bar"></div>')
        tl.append(f'tl.fromTo("#bar",{{scaleX:0}},{{scaleX:1,duration:{p["speech"]},ease:"none"}},0);')
    if sp.get("end_card", True):
        logo = inside(ROOT / "brand", b["logo"])
        if not logo.is_file():
            fail(f"The logo {b['logo']} is not in brand/. Add it there, or set end_card: false in reel.yaml.")
        shutil.copy(logo, bdir / f"logo{logo.suffix}")
        text = sp.get("end_card_text") or b.get("end_card_text", "")
        lines = p["end_lines"]
        if lines:
            looks = ["background:var(--second);color:#fff", "background:var(--accent);color:var(--dark);font-size:92px"]
            els = "".join(f'<div class="el{" last" if j == len(lines) - 1 and j > 0 else ""}" id="el{j}" style="{"" if j == len(lines) - 1 and j > 0 else looks[j % 2]}">{esc(x)}</div>' for j, x in enumerate(lines))
            if "youtube" in lines[-1].lower() and len(lines) > 1:
                els = els.replace(f'id="el{len(lines) - 1}" style="">', f'id="el{len(lines) - 1}" style="">{PLAY}')
            tag = sp["end_card"].get("tagline")                 # *starred* words are underlined
            line = "" if not tag else '<div class="tag">' + "<br>".join(re.sub(r"\*(.+?)\*", r"<u>\1</u>", esc(x)) for x in ([tag] if isinstance(tag, str) else tag)) + "</div>"
            body.append(f'<div id="end"{" class=top" if tag else ""}><div class="els">{els}</div><img src="logo{logo.suffix}">{line}</div>')
            if tag:
                tl.append(f'tl.fromTo("#end .tag",{{opacity:0,y:30}},{{opacity:1,y:0,duration:.35}},{p["speech"] + .3:.3f});')
            tl += [f'tl.fromTo("#el{j}",{{opacity:0,scale:.7}},{{opacity:1,scale:1,duration:.35,ease:"back.out(1.8)"}},{p["speech"] + .5 + .35 * j:.3f});' for j in range(len(lines))]
        else:
            body.append(f'<div id="end"><img src="logo{logo.suffix}"><div>{esc(text)}</div></div>')
        tl.append(f'tl.to("#end",{{opacity:1,duration:.25}},{p["speech"]});tl.fromTo("#end img",{{scale:.85}},{{scale:1,duration:.6,ease:"back.out(1.6)"}},{p["speech"]});')
    other = f"url({'other' + Path(f['other']).suffix})" if f.get("other") else 'local("Baloo Chettan 2 ExtraBold")'
    if f.get("other"):
        shutil.copy(inside(ROOT / "brand/fonts", f["other"]), bdir / f"other{Path(f['other']).suffix}")
    faces_css = f"@font-face{{font-family:Other;src:{other}}}"   # for alphabets the show's own font doesn't have
    vars_ = ";".join(f"--{k}:{v}" for k, v in c.items()) + f";--panel:{(b.get('panel') or {}).get('background', c['dark'])}"
    (bdir / "index.html").write_text(f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>:root{{{vars_}}}{faces_css}{CSS}{overlay.CSS}{animate.CSS if drawn else ''}</style><script src="gsap.min.js"></script><script src="kit.js"></script>{'<script src="scene_kit.js"></script>' if drawn else ""}</head><body>
<div id="root" data-composition-id="main" data-start="0" data-width="{W}" data-height="{H}" data-duration="{p['total']}" data-fps="{FPS}">
<span id="fontload">A<i style="font-family:Reg">A</i><i style="font-family:Other">Aഅअ</i></span>{overlay.DEFS if floats else ""}
{"" if drawn else f'<video id="base" src="base.mp4" data-start="0" data-duration="{p["total"]}" data-media-start="0" data-track-index="0" muted playsinline></video>'}
{chr(10).join(body)}
</div><script>
const tl=gsap.timeline({{paused:true}});
const on=(s,a,b)=>{{tl.set(s,{{opacity:1}},a);tl.set(s,{{opacity:0}},b)}};
const hot=(s,a,b)=>{{tl.set(s,{{color:"{c['accent']}"}},a);tl.set(s,{{color:"#fff"}},b)}};
const pop=(s,a,b)=>{{tl.fromTo(s,{{opacity:0,y:46,scale:.9}},{{opacity:1,y:0,scale:1,duration:.32,ease:"back.out(1.7)",immediateRender:false}},a);tl.to(s,{{opacity:0,y:-20,duration:.18}},Math.max(a+.34,b-.18))}};
const COL={json.dumps(c)};
const scene=(s,z,cues,a,b,draw)=>{{const g=document.querySelector(s).getContext("2d"),k=makeKit(g,z.W,z.H,z.safe,COL),o={{x:0}};
 const go=()=>{{g.setTransform(1,0,0,1,0,0);g.globalAlpha=1;g.clearRect(0,0,z.W,z.H);draw(g,Math.max(0,Math.min(b-a,tl.time()-a)),cues,k)}};
 tl.to(o,{{x:1,duration:b-a,ease:"none",onStart:go,onUpdate:go}},a)}};
const each=(s,a,g)=>gsap.utils.toArray(s).forEach((e,i)=>tl.fromTo(e,{{opacity:0,x:-24}},{{opacity:1,x:0,duration:.25}},a+.12+i*g));
const count=(s,[p,v,u,d,c],a)=>{{const o={{n:0}},e=document.querySelector(s);tl.to(o,{{n:v,duration:.8,ease:"power2.out",onUpdate:()=>{{e.textContent=p+(c?Number(o.n.toFixed(d)).toLocaleString("en-US"):o.n.toFixed(d))+u}}}},a)}};
{overlay.JS if big or floats else ""}
{chr(10).join(tl)}
document.fonts.load("40px Bold");document.fonts.load("40px Reg");document.fonts.load("40px Other","അ").catch(()=>{{}});
window.__timelines=window.__timelines||{{}};window.__timelines["main"]=tl;
</script></body></html>""")
    return info


def quiet_env():
    """No usage reports, and no Gemini key: with one, the engine would send stills to Google."""
    return {k: v for k, v in os.environ.items() if k not in ("GEMINI_API_KEY", "GOOGLE_API_KEY")} | \
        {"HYPERFRAMES_NO_TELEMETRY": "1", "DO_NOT_TRACK": "1", "HYPERFRAMES_NO_UPDATE_CHECK": "1"}


def stills(bdir, times, out):
    """Single pictures at the given seconds: frame-00-at-..., in order."""
    run([ROOT / "node_modules/.bin/hyperframes", "snapshot", bdir, "--at", ",".join(f"{t:g}" for t in times), "--no-end", "--describe", "false", "-o", out],
        env=quiet_env(), cwd=bdir)


def render(bdir, out, quality):
    env = quiet_env()
    run([ROOT / "node_modules/.bin/hyperframes", "render", bdir, "-o", out, "-q", quality, "-f", FPS, "--sdr", "--quiet",
         "--no-best-effort"], env=env, cwd=bdir)
