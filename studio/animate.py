"""Reels made from a script alone: the recipe, when each line and cue happens, and the page of drawn scenes."""
import json, os, re, shutil
from pathlib import Path
from . import voice
from .reel import SOUNDS, ending
from .util import *

LOOKS, LANGUAGES, VOICES = ("story", "collage"), ("en", "ml"), ("elevenlabs", "recording", "kokoro", "none")
CSS = """.sc{position:absolute;inset:0;visibility:hidden}.ahead{position:absolute;width:2px;height:2px;opacity:0}
.cap.two{top:1390px;display:block}.cap.two span{margin:0}
"""
GAP = .25                                                        # breath between two spoken lines
CAST = [ROOT / "assets/cast", ROOT / ".claude/skills/animate/cast"]
LIBRARY = ROOT / "assets/sfx/library"
BANNED = [(r"Math\s*\.\s*random|\bnew\s+Date\b|\bDate\s*[.(]|performance\s*\.|setTimeout|setInterval|requestAnimationFrame|\.animate\s*\(",
           "must depend only on the time it is given. Use d.rng(seed) for variety, and no timers or clocks"),
          (r"\bfetch\s*\(|XMLHttpRequest|\bimport\s*[({*\"']|\bimport\s+[\w$]+\s+from\b|@import|(?<!xmlns=[\"'])https?://(?!www\.w3\.org/)", "loads something from the internet"),
          (r"(?<=[{;\"'])\s*(transition|animation)(-\w+)*\s*:|<animate|@keyframes", "uses a CSS transition or animation, which can't be drawn frame by frame")]


def is_animated(d):
    return load_yaml(d / "reel.yaml").get("type") in LOOKS


def reading_time(text, language):
    return (.5 + .3 * len(text.split())) * (1.4 if language == "ml" else 1)


def new(script, name, look, language, voice_from):
    f = Path(script).expanduser()
    if not f.is_file():
        fail(f"{script} is not a file on this computer.")
    parts, cur = [], []
    for x in f.read_text().splitlines() + [""]:
        x = " ".join(x.split())
        if x.startswith("# "):                                   # a note; a #hashtag is part of the script
            continue
        if x:
            cur.append(x)
        elif cur:
            parts.append(cur); cur = []
    d = ROOT / "reels/animated" / slug(name or f.stem)
    if (d / "reel.yaml").exists():
        fail(f"{d.relative_to(ROOT)} already exists. Change its reel.yaml, or pick another name.")
    lines, scenes = [], []
    for n, part in enumerate(parts, 1):
        ids = [f"l{len(lines) + i}" for i in range(1, len(part) + 1)]
        lines += [{"id": i, "text": t} for i, t in zip(ids, part)]
        scenes.append({"file": f"scene-{n}.html", "lines": ids})
    b = brand()
    spec = check({"type": look, "language": language, "voice": {"from": voice_from}, "captions": {"show": look == "story"}, "music": None, "cast": [],
                  "progress_bar": False, "end_card": True, "end_card_text": b.get("handle") or b.get("name", ""), "lines": lines, "scenes": scenes})
    for k in ("scenes", "versions", "audio"):
        (d / k).mkdir(parents=True, exist_ok=True)
    shutil.copy(f, d / "script.txt")
    save_yaml(d / "reel.yaml", spec)
    total = timeline(spec, {})[-1]["b"]
    print(f"Created {(d / 'reel.yaml').relative_to(ROOT)}  ({len(lines)} lines, {len(scenes)} scenes, about {total:.0f} seconds)")
    if total > 90:
        warn(f"{total:.0f} seconds is long for a reel; 20-60 usually works best.")
    return d


def check(spec):
    """Everything in the recipe that can be wrong before looking at any other file."""
    if spec.get("type") not in LOOKS:
        fail(f"type: must be one of {', '.join(LOOKS)}")
    if spec.get("language") not in LANGUAGES:
        fail(f"language: must be one of {', '.join(LANGUAGES)}")
    v = spec.get("voice") or "none"
    spec["voice"] = v = v if isinstance(v, dict) else {"from": v}
    if v.get("from") not in VOICES:
        fail(f"voice: must come from one of {', '.join(VOICES)}")
    if v["from"] == "kokoro" and spec["language"] == "ml":
        fail("Kokoro has no Malayalam voice. Use elevenlabs, your own recording, or none.")
    lines, ids = spec.get("lines") or [], set()
    if not lines:
        fail("reel.yaml needs lines: with the words of the script.")
    for n, x in enumerate(lines, 1):
        if not isinstance(x, dict) or not x.get("id") or not str(x.get("text") or "").strip():
            fail(f"Line {n} needs an id: and a text:.")
        x["id"], x["text"] = str(x["id"]), " ".join(str(x["text"]).split())
        if not re.fullmatch(r"\w[\w-]*", x["id"]):
            fail(f"Line id '{x['id']}' may only have letters, numbers and dashes.")
        if x["id"] in ids:
            fail(f"The line id '{x['id']}' is used twice.")
        ids.add(x["id"])
        if x.get("hold") is not None and not (isinstance(x["hold"], (int, float)) and .3 <= x["hold"] <= 30):
            fail(f"Line {x['id']}: hold: must be seconds, from 0.3 to 30.")
    if not spec.get("scenes"):
        fail("reel.yaml needs scenes:.")
    used = []
    for n, s in enumerate(spec["scenes"], 1):
        if not s.get("file") or not s.get("lines"):
            fail(f"Scene {n} needs a file: and its lines:.")
        s["lines"] = [str(x) for x in s["lines"]]
        for x in s["lines"]:
            if x not in ids:
                fail(f"Scene {n} ({s['file']}) uses line '{x}', which is not in lines:.")
        used += s["lines"]
    want = [x["id"] for x in lines]
    if set(want) - set(used):
        fail(f"No scene shows line {', '.join(x for x in want if x not in used)}.")
    if used != want:
        fail("Scenes must use every line once, in the order of the script.")
    return spec


def load(d):
    b = brand()                                                  # there is no episode to point to, and no speaker's progress to show
    return check({"end_card_text": b.get("handle") or b.get("name", ""), "progress_bar": False} | load_yaml(d / "reel.yaml"))


def timeline(spec, spoken):
    """When each line starts and ends, in whole frames."""
    out, t = [], 0
    for x in spec["lines"]:
        said = spoken.get(x["id"])
        long = max(said + GAP, float(x.get("hold") or 0)) if said else float(x.get("hold") or reading_time(x["text"], spec["language"]))
        n = max(1, int(-(-long * FPS // 1)) if said else round(long * FPS))
        out.append({"id": x["id"], "text": x["text"], "a": round(t / FPS, 4), "b": round((t + n) / FPS, 4)})
        t += n
    return out


def word_times(line, own):
    """Times inside the whole reel. A silent line has no speaker to follow, so its words are spread over the reading time."""
    if own:
        return [w | {"a": round(line["a"] + w["a"], 3), "b": round(line["a"] + w["b"], 3)} for w in own]
    ws = line["text"].split()
    t, span, size = line["a"] + .1, max(.1, (line["b"] - line["a"]) * .6), sum(len(w) + 2 for w in ws)
    out = []
    for w in ws:
        e = t + span * (len(w) + 2) / size
        out.append({"w": w, "a": round(t, 3), "b": round(e, 3)}); t = e
    return out


def captions(lines):
    """One line at a time. Long lines are split only where the word times are known."""
    out = []
    for x in lines:
        if not x["words"]:
            out.append({"a": x["a"], "b": x["b"], "words": [{"w": w} for w in x["text"].split()], "hot": False})
            continue
        size = len(x["text"])
        n, parts, cur = max(1, -(-size // 36)), [], []
        for w in x["words"]:
            if cur and len(parts) < n - 1 and sum(len(q["w"]) + 1 for q in cur) + len(w["w"]) / 2 > size / n:
                parts.append(cur); cur = []
            cur.append(w)
        parts.append(cur)
        for i, p in enumerate(parts):
            out.append({"a": x["a"] if i == 0 else p[0]["a"], "b": parts[i + 1][0]["a"] if i + 1 < len(parts) else x["b"], "words": p, "hot": x["said"]})
    return out


def find_sound(d, name, credits):
    """A built-in effect by name, or a file in this reel's audio/ or the shared library."""
    if name in SOUNDS:
        return None
    for base in (d / "audio", LIBRARY):
        f = inside_any(base, name)
        if f.is_file():
            if name not in credits:
                warn(f"No source written down for {name}. Add it to {base.name}/credits.yaml.")
            return f
    fail(f"The sound {name} is not in this reel's audio/ or in assets/sfx/library/. Built-in ones: {', '.join(sorted(SOUNDS))}.")


def inside_any(base, name):
    p = (base / str(name)).resolve()
    if not p.is_relative_to(base.resolve()):
        fail(f"'{name}' must be inside {base.name}/")
    return p


def credits_of(*files):
    out = {}
    for f in files:
        out |= load_yaml(f) if f.is_file() else {}
    return out


def split(f):
    """A scene file: its drawing, and the script that moves it."""
    src = f.read_text()
    js = re.findall(r"<script>(.*?)</script>", src, re.S)
    if len(js) != 1 or not re.search(r"\bdraw\b", js[0]):
        fail(f"{f.name} needs exactly one <script> with a draw(t, c, d) function.")
    for pattern, why in BANNED:
        m = re.search(pattern, src)
        if m:
            fail(f"{f.name}: the scene {why} (found '{m[0].strip()}').")
    return re.sub(r"<script>.*?</script>", "", src, flags=re.S).strip(), js[0]


def plan(d, draft=False):
    """The same kind of plan reel.plan() makes. draft: a storyboard, which may come before the voice."""
    spec, b = load(d), brand()
    silent = spec["voice"]["from"] == "none"
    spoken = {} if silent else voice.lengths(d, spec["lines"])
    waiting = [] if silent or draft else [x for x in spec["lines"] if x["id"] not in spoken]
    if waiting:
        fail("These lines have no voice yet, or their words changed since it was made: " + ", ".join(x["id"] for x in waiting) +
             f"\nAdd it with: ./bin/studio animate voice {d.name} <recording or folder>")
    lines = timeline(spec, spoken)
    for x in lines:
        own = voice.words(d, x) if x["id"] in spoken else None
        x["said"] = bool(own)
        x["words"] = word_times(x, own) if own or silent or x["id"] not in spoken else []
    at = {x["id"]: x for x in lines}
    speech = lines[-1]["b"]
    credits = credits_of(d / "audio/credits.yaml", LIBRARY / "credits.yaml")
    scenes, hits, uses, shown = [], [], [], ""
    cast = {}
    for n in spec.get("cast") or []:
        f = next((c / f"{n}.js" for c in CAST if (c / f"{n}.js").is_file()), None)
        if not f:
            fail(f"There is no character called '{n}'. Available: {', '.join(sorted({p.stem for c in CAST for p in c.glob('*.js')})) or '(none)'}")
        cast[n] = f.read_text(); uses.append(f)
    pics = credits_of(d / "pictures/credits.yaml")
    for s in spec["scenes"]:
        f = inside_any(d / "scenes", s["file"])
        if not f.is_file():
            fail(f"{s['file']} is not in this reel's scenes/ yet.")
        html, js = split(f)
        shown += html + js
        for pic in sorted(set(re.findall(r"pictures/([\w.\-/]+\.\w+)", html + js))):
            if not inside_any(d / "pictures", pic).is_file():
                fail(f"{s['file']} shows {pic}, which is not in this reel's pictures/.")
            if pic not in pics:
                warn(f"No source or licence written down for {pic}. Add it to pictures/credits.yaml.")
        a, z = at[s["lines"][0]]["a"], at[s["lines"][-1]]["b"]
        cues = {i: at[i]["a"] for i in s["lines"]}
        for name, c in (s.get("cues") or {}).items():
            c = c if isinstance(c, dict) else {"at": c} if isinstance(c, (int, float)) else {"line": c}
            if c.get("line") is not None:
                x = at.get(str(c["line"]))
                if not x:
                    fail(f"{s['file']}: cue '{name}' waits for line '{c['line']}', which does not exist.")
                t = x["a"]
                if c.get("word") is not None:
                    if not x["words"]:
                        fail(f"{s['file']}: cue '{name}' waits for a word, but this recording has no word times. Use the line and shift: instead.")
                    same = [w for w in x["words"] if norm(w["w"]) == norm(str(c["word"]))]
                    nth = int(c.get("nth", 1))
                    if len(same) < nth:
                        fail(f"{s['file']}: cue '{name}': the word '{c['word']}' is not in line {x['id']} (\"{x['text']}\").")
                    t = same[nth - 1]["a"]
            elif c.get("at") is not None:
                t = a + float(c["at"])
            else:
                fail(f"{s['file']}: cue '{name}' needs a line:, or at: (seconds from the start of the scene).")
            t += float(c.get("shift", 0))
            if not a - .001 <= t < z:
                fail(f"{s['file']}: cue '{name}' happens at {t:.1f}s, outside the scene ({a:.1f}-{z:.1f}s).")
            cues[str(name)] = round(t, 3)
            if c.get("sound", "none") != "none":
                p = find_sound(d, str(c["sound"]), credits)
                uses += [p] if p else []
                hits.append({"t": round(t, 3), "name": str(c["sound"]), "path": str(p) if p else None, "level": float(c.get("level", 1))})
        scenes.append({"file": s["file"], "path": str(f), "t": a, "end": z, "cues": cues, "html": html, "js": js, "still": s.get("still"),
                       "words": {i: [round(w["a"] - a, 3) for w in at[i]["words"]] for i in s["lines"]}})
    show = bool((spec.get("captions") or {}).get("show", True))
    if not show:
        seen = {norm(w) for w in re.split(r"[\s<>\"'`,;=(){}|]+|\\n", shown)}
        gone = [w for x in lines for w in x["text"].split() if norm(w) and norm(w) not in seen]
        if gone:
            warn(f"Captions are off, and these words of the script are not on any scene: {', '.join(dict.fromkeys(gone))}")
    music = None
    if spec.get("music"):
        music = next((f for f in (inside_any(d, spec["music"]), inside_any(d / "audio", spec["music"]), inside_any(ROOT / "assets/music", spec["music"])) if f.is_file()), None)
        if not music:
            fail(f"The music {spec['music']} is not in this reel's audio/ or in assets/music/.")
        uses.append(music)
    end, end_lines = ending(spec)
    p = {"spec": spec, "brand": b, "meta": {}, "keeps": [], "speed": 1, "words": [w for x in lines for w in x["words"]], "anims": [], "speech": speech,
         "end_lines": end_lines, "total": round(speech + end, 4), "exact_words": True, "work": ROOT / "work/animated", "dir": d,
         "lines": lines, "scenes": scenes, "captions": captions(lines) if show else [], "hits": hits, "cast": cast, "music": music,
         "voice": not silent and not waiting and len(spoken) == len(lines), "uses": uses}
    try_out(p)
    return p


def opts(p, s):
    """What a scene's draw function is told about itself."""
    a = s["t"]
    return {"a": a, "b": s["end"], "dur": round(s["end"] - a, 3), "cues": {k: round(t - a, 3) for k, t in s["cues"].items()}, "words": s["words"],
            "colors": p["brand"]["colors"], "language": p["spec"]["language"], "logo": "logo" + Path(p["brand"]["logo"]).suffix}


def wrap(js):
    return "(root,$,$$,d)=>{" + js + "\n;return draw}"


def cast_js(p):
    return "{" + ",".join(f"{json.dumps(n)}:(d)=>{{{js}\n;return draw}}" for n, js in p["cast"].items()) + "}"


def try_out(p):
    """Run every scene quickly without drawing, to catch mistakes before a long render."""
    if not shutil.which("node"):
        return
    for s in p["scenes"]:
        code = f"module.exports={{make:{wrap(s['js'])},cast:{cast_js(p)},o:{json.dumps(opts(p, s))}}}"
        r = subprocess.run(["node", str(ROOT / "studio/try_scene_page.js")], input=code, capture_output=True, text=True)
        if r.returncode:
            fail(f"{s['file']} has a mistake: {(r.stderr or r.stdout).strip()[-600:]}")


def page(p, bdir):
    """The scenes and captions, as page elements and the script that draws them."""
    shutil.copy(ROOT / "studio/scene_kit.js", bdir / "scene_kit.js")
    logo = inside(ROOT / "brand", p["brand"]["logo"])
    pics = []
    if logo.is_file():
        shutil.copy(logo, bdir / f"logo{logo.suffix}"); pics.append(f"logo{logo.suffix}")
    if (p["dir"] / "pictures").is_dir():
        shutil.copytree(p["dir"] / "pictures", bdir / "pictures", dirs_exist_ok=True)
        pics += [str(f.relative_to(p["dir"])) for f in sorted((p["dir"] / "pictures").rglob("*")) if f.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".svg")]
    safe = lambda x: json.dumps(x, ensure_ascii=False).replace("</", "<\\/").replace("<!--", "<\\!--")
    body = [f'<img class="ahead" src="{x}">' for x in pics]
    body += [f'<div class="sc" id="sc{i}"></div>' for i in range(len(p["scenes"]))]
    talk = voice.loudness(voice.read(voice.track(p["dir"], p["lines"], p["speech"], bdir / "talk.wav")), p["speech"]) if p["voice"] else []
    js = [f"const CAST={cast_js(p)},TALK={json.dumps(talk)},SCENES=[" + ",\n".join(
          f'{{el:"#sc{i}",html:{safe(s["html"])},make:{wrap(s["js"])},o:{safe(opts(p, s))}}}' for i, s in enumerate(p["scenes"])) + "];"]
    size = int((p["brand"].get("captions") or {}).get("size", 72))
    for i, c in enumerate(p["captions"]):
        body.append(f'<div class="cap two" id="c{i}" data-size="{size}">' + " ".join(f'<span id="c{i}_{j}">{escape(w["w"])}</span>' for j, w in enumerate(c["words"])) + "</div>")
        js.append(f'on("#c{i}",{c["a"]:.3f},{c["b"]:.3f});')
        if c["hot"]:
            for j, w in enumerate(c["words"]):
                e = c["words"][j + 1]["a"] if j + 1 < len(c["words"]) else c["b"]
                js.append(f'hot("#c{i}_{j}",{w["a"]:.3f},{e:.3f});')
    js.append(f'playScenes(tl,SCENES,CAST,TALK,{p["total"]});')
    return body, js


def escape(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def storyboard(d):
    """One still picture per scene, before anything is rendered."""
    import cv2, numpy as np
    from . import compose
    p = plan(d, draft=True)
    b = p["work"] / "storyboard" / d.name
    shutil.rmtree(b, ignore_errors=True); (b / "page").mkdir(parents=True)
    compose.build(p, [], b / "page")
    ts = []
    for s in p["scenes"]:
        t = s["t"] + (float(s["still"]) if s["still"] is not None else (s["end"] - s["t"]) * .8)
        ts.append(round(min(max(t, s["t"]), s["end"] - .05), 2))
    compose.stills(b / "page", ts, b / "stills")
    cells = []
    for i, (s, t) in enumerate(zip(p["scenes"], ts), 1):
        im = cv2.imread(str(next((b / "stills").glob(f"frame-{i - 1:02d}-*.png"))))
        im = cv2.resize(im, (432, 768), interpolation=cv2.INTER_AREA)
        for y in (compose.SAFE_TOP, compose.SAFE_BOTTOM):        # apps put their own buttons outside these lines
            for x in range(0, 432, 16):
                cv2.line(im, (x, int(y * .4)), (x + 6, int(y * .4)), (255, 255, 255), 1)
        head = np.full((44, 432, 3), 24, "uint8")
        cv2.putText(head, f"{i}. {s['file']}  {s['t']:.1f}-{s['end']:.1f}s", (10, 29), cv2.FONT_HERSHEY_SIMPLEX, .6, (255, 255, 255), 1, cv2.LINE_AA)
        cells.append(np.vstack([head, im]))
    cols = min(4, len(cells))
    cells += [np.full_like(cells[0], 24)] * (-len(cells) % cols)
    cv2.imwrite(str(d / "storyboard.jpg"), np.vstack([np.hstack(cells[i:i + cols]) for i in range(0, len(cells), cols)]), [cv2.IMWRITE_JPEG_QUALITY, 88])
    shutil.rmtree(b, ignore_errors=True)
    print(f"Storyboard: {(d / 'storyboard.jpg').relative_to(ROOT)}  ({len(ts)} scenes, {p['total']:.1f}s)")
    if not p["voice"] and p["spec"]["voice"]["from"] != "none":
        print("Times are estimates until the voice is added.")


def add_voice(d, source):
    spec = load(d)
    if spec["voice"]["from"] == "none":
        fail("This reel is set to have no voice. Change voice: in reel.yaml first.")
    got = voice.take(d, source, spec["lines"], spec["language"])
    for x in spec["lines"]:
        print(f"{x['id']}  {got[x['id']]:.1f}s  {'word times' if voice.words(d, x) else 'line times'}  {x['text']}")
    print(f"Voice ready: {timeline(spec, got)[-1]['b']:.1f} seconds in all.")
