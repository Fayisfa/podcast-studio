"""The reel recipe (reel.yaml): creating it, checking it, and working out what happens when."""
import difflib, hashlib, json, re, shutil
from pathlib import Path
from . import overlay
from .util import *
from .prepare import prepare, sentences

# type -> the settings a new reel of that type starts with
TYPES = {"animated": {}, "footage": {}, "mixed": {}, "clean": {},
         "spotlight": {"style": "full", "channel_name": True, "progress_bar": False},
         "doodle": {"style": "square", "trim_pauses": .4, "progress_bar": False},
         "trailer": {"style": "square", "trim_pauses": .4, "progress_bar": False}}
LAYOUTS = {"auto", "follow", "split", "fit"}
# animation -> (needed fields, default seconds on screen)
KINDS = {"title": (["text"], 3), "name": (["text"], 3.5), "number": (["value"], 2.6), "keyword": (["text"], 1.8),
         "quote": (["text"], 3.5), "list": (["items"], 4.5), "image": (["file"], 3), "flow": (["items"], 4.5),
         "compare": (["left", "right"], 4), "definition": (["term", "text"], 4), "clip": (["file"], 3), "scene": (["file"], 8),
         "words": (["lines"], 3), "float": (["file"], 3), "doodle": (["draw"], 3), "zoom": ([], 2.5)}
OVER = {"float", "doodle"}          # these can share the screen with anything
STYLES = set(FRAMES)
# in the panel and square styles these take over the picture while the voice carries on
STAGE = {"scene", "number", "quote", "list", "image", "flow", "compare", "definition", "clip"}
SOUNDS = {"pop", "tick", "swoosh", "hit", "error", "success", "none"}
FILLERS = {"um", "uh", "umm", "uhh", "erm", "hmm"}


def snap(words, a, b, reach=4):
    """Move a rough range to whole sentences when one is close enough."""
    ss = sentences([w for w in words if a - 60 < w["a"] < b + 60])
    if not ss:
        return a, b
    na = min((s["a"] for s in ss), key=lambda x: abs(x - a))
    nb = min((s["b"] for s in ss), key=lambda x: abs(x - b))
    a2 = na if abs(na - a) <= reach else a
    b2 = nb if abs(nb - b) <= reach else b
    return (a2, b2) if b2 - a2 > 1 else (a, b)


def reel_dir(video, name):
    return ROOT / "reels" / slug(video) / slug(name)


def new(video, rng, name=None, kind="mixed", exact=False, style=None):
    meta, tr, _ = prepare(video)
    dur = meta["duration"]
    segs = []
    for r in rng:
        a, b = parse_range(r)
        if b > dur + .5:
            fail(f"{r} runs past the end: the video is {clock(dur)} long.")
        a2, b2 = (a, b) if exact else snap(tr["words"], a, b)
        if abs(a2 - a) > .3 or abs(b2 - b) > .3:
            print(f"Moved {clock(a)}-{clock(b)} to {clock(a2)}-{clock(b2)} so it starts and ends on whole sentences.")
        segs.append({"from": round(max(0, a2 - .08), 2), "to": round(min(dur, b2 + .15), 2)})
    if kind not in TYPES:
        fail(f"Reel type must be one of: {', '.join(sorted(TYPES))}")
    if style and style not in STYLES:
        fail(f"Style must be one of: {', '.join(sorted(STYLES))}")
    stem = Path(meta["video_path"]).stem
    base = ROOT / "reels" / slug(stem)
    if not name:
        n = 1
        while (base / f"reel-{n:02d}").exists():
            n += 1
        name = f"reel-{n:02d}"
    d = reel_dir(stem, name)
    if (d / "reel.yaml").exists():
        fail(f"{d.relative_to(ROOT)} already exists. Change its reel.yaml, or pick another name.")
    (d / "versions").mkdir(parents=True)
    save_yaml(d / "reel.yaml", {
        "video": meta["video_path"], "type": kind, "style": "full", "headline": [], "segments": segs, "layout": "auto",
        "trim_pauses": .7, "remove_fillers": True,
        "captions": {"show": True, "fixes": {}}, "animations": [],
        "music": None, "progress_bar": True, "end_card": True} | TYPES[kind] | ({"style": style} if style else {}))
    total = sum(s["to"] - s["from"] for s in segs)
    print(f"Created {(d / 'reel.yaml').relative_to(ROOT)}  ({total:.0f} seconds)")
    if total > 90:
        warn(f"{total:.0f} seconds is long for a reel; 30-60 usually works best.")
    for s in segs:
        print(f"[{clock(s['from'])}-{clock(s['to'])}] " + " ".join(w["w"] for w in tr["words"] if s["from"] <= w["a"] < s["to"]))
    return d


def find_reel(ref):
    p = ROOT / "reels"
    hits = [f.parent for f in p.glob("*/*/reel.yaml") if str(f.parent.relative_to(p)) == ref.strip("/").removeprefix("reels/")] or \
           [f.parent for f in p.glob("*/*/reel.yaml") if f.parent.name == ref]
    if len(hits) != 1:
        have = "\n  ".join(sorted(str(f.parent.relative_to(p)) for f in p.glob("*/*/reel.yaml"))) or "(none yet)"
        fail(f"{'More than one reel matches' if hits else 'No reel matches'} '{ref}'. Reels:\n  {have}")
    return hits[0]


def keep_ranges(spec, tr):
    """Source ranges that survive after long pauses and fillers are removed."""
    out, limit = [], float(spec.get("trim_pauses") or 0)
    for s in spec["segments"]:
        a, b = parse_time(s["from"]), parse_time(s["to"])
        ws = [w for w in tr["words"] if a <= w["a"] < b]
        drop = []
        if limit:
            pts = [a] + [x for w in ws for x in (w["a"], min(w["b"], b))] + [b]
            for g0, g1 in zip(pts[::2], pts[1::2]):
                for q0, q1 in tr.get("silences", []):      # only where the sound is quiet too, so laughter stays
                    x, y = max(g0, q0) + .18, min(g1, q1) - .18
                    if y - x > max(.1, limit - .36):
                        drop.append((x, y))
        if spec.get("remove_fillers") and tr.get("exact_words"):
            drop += [(w["a"], w["b"]) for w in ws if norm(w["w"]) in FILLERS and w["b"] - w["a"] > .12]
        cur = a
        for x, y in sorted(drop):
            if x - cur > .15:
                out.append((cur, x))
            cur = max(cur, y)
        if b - cur > .1:
            out.append((cur, b))
    # whole output frames, so picture and sound stay together over many cuts
    v = pace(spec)
    return [(a, a + max(1, round((b - a) / v * FPS)) / FPS * v) for a, b in out]


def pace(spec):
    """How much faster than real life the reel plays (1 = as recorded)."""
    try:
        v = float(spec.get("speed") or 1)
    except (TypeError, ValueError):
        v = 0
    if not 1 <= v <= 1.5:
        fail("speed: must be a number from 1 (as recorded) to 1.5. Up to 1.2 still sounds natural.")
    return v


def replace_lines(words, lines):
    """Swap whole caption lines for corrected wording, spread evenly over the time given (episode times)."""
    done = 0
    for n, x in enumerate(sorted(lines or [], key=lambda x: parse_time(x.get("from", 0))), 1):
        if any(x.get(k) in (None, "") for k in ("from", "to", "text")):
            fail(f"Caption line {n} needs from:, to: and text:.")
        a, b, new = parse_time(x["from"]), parse_time(x["to"]), str(x["text"]).split()
        if b <= a or a < done:
            fail(f"Caption line {n} ({x['from']}-{x['to']}) ends before it starts, or overlaps the line before it.")
        done, size, t, put = b, sum(len(w) + 1 for w in new), a, []
        for w in new:
            e = t + (b - a) * (len(w) + 1) / size
            put.append({"w": w, "a": t, "b": e})
            t = e
        words = [w for w in words if w["a"] < a] + put + [w for w in words if w["a"] >= b]
    return words


def to_output(t, keeps, speed=1):
    pos = 0
    for a, b in keeps:
        if a <= t < b:
            return (pos + t - a) / speed
        pos += b - a
    return None


def locate(phrase, words, nth=1, after=0):
    everything = words
    words = [w for w in words if w["a"] >= after - .01]
    want = [norm(x) for x in str(phrase).split() if norm(x)]
    have = [norm(w["w"]) for w in words]
    hits = [i for i in range(len(have) - len(want) + 1) if have[i:i + len(want)] == want] if want else []
    if len(hits) >= nth:
        return words[hits[nth - 1]]["a"]
    close = difflib.get_close_matches(want[0] if want else "", sorted(set(have)), 4, .55)
    said = f"only said {len(hits)} time(s)" if hits else "not said"
    fail(f"\"{phrase}\" is {said} in this clip." + (f" Similar words that are: {', '.join(close)}." if close else "") +
         " The clip says:\n  " + " ".join(w["w"] for w in everything))


def plan(d):
    spec = load_yaml(d / "reel.yaml")
    b = brand()
    for k in ("video", "segments"):
        if not spec.get(k):
            fail(f"reel.yaml needs '{k}'.")
    kind = spec.get("type", "mixed")
    if kind not in TYPES:
        fail(f"type: must be one of {', '.join(sorted(TYPES))}")
    if spec.get("layout", "auto") not in LAYOUTS:
        fail(f"layout: must be one of {', '.join(sorted(LAYOUTS))}")
    if spec.get("style", "full") not in STYLES:
        fail(f"style: must be one of {', '.join(sorted(STYLES))}")
    panel = spec.get("style") == "panel"
    head = spec.get("headline") or []
    head = [head] if isinstance(head, str) else head
    if panel and not 1 <= len(head) <= 4:
        fail("The panel style needs a headline: of 1 to 4 short lines.")
    spec["headline"] = [str(x) for x in head]
    meta, tr, wd = prepare(spec["video"])
    for s in spec["segments"]:
        if parse_time(s["to"]) <= parse_time(s["from"]) or parse_time(s["to"]) > meta["duration"] + .5:
            fail(f"Segment {s['from']}-{s['to']} is not inside the video ({clock(meta['duration'])} long).")
    keeps, speed = keep_ranges(spec, tr), pace(spec)
    cap = spec.get("captions") or {}
    fixes = {norm(k): v for k, v in ((b.get("fixes") or {}) | (cap.get("fixes") or {})).items()}
    words = []
    for w in replace_lines(tr["words"], cap.get("lines")):
        t = to_output(w["a"] + .001, keeps, speed)
        if t is None:
            continue
        txt = w["w"]
        if norm(txt) in fixes:
            txt = str(fixes[norm(txt)]) + "".join(re.findall(r"[.,?!]+$", txt))
        e = to_output(w["b"], keeps, speed)
        words.append({"w": txt, "a": round(t, 3), "b": round(e if e is not None and e > t else t + (w["b"] - w["a"]) / speed, 3)})
    if not words:
        fail("Nobody speaks in this part of the video.")
    speech = round(sum(y - x for x, y in keeps) / speed, 4)
    words = [w | {"b": min(w["b"], speech)} for w in words]
    joins = [sum(y - x for x, y in keep_ranges(spec | {"segments": spec["segments"][:i]}, tr)) / speed for i in range(1, len(spec["segments"]))]
    anims, credits = [], load_yaml(ROOT / "assets/clips/credits.yaml") if (ROOT / "assets/clips/credits.yaml").exists() else {}
    for n, raw in enumerate(spec.get("animations") or [], 1):
        x = dict(raw)
        x["on"] = x.pop("on", x.pop(True, None))           # YAML reads a bare `on:` as true
        k = x.get("kind")
        if k not in KINDS:
            fail(f"Animation {n}: kind must be one of {', '.join(KINDS)} (got '{k}').")
        miss = [f for f in KINDS[k][0] if not x.get(f)]
        if miss:
            fail(f"Animation {n} ({k}) needs: {', '.join(miss)}.")
        if x["on"] is not None:
            x["t"] = locate(x["on"], words, int(x.get("nth", 1)))
        elif x.get("at") is not None:
            x["t"] = parse_time(x["at"])
        elif k == "title":
            x["t"] = 0
        else:
            fail(f"Animation {n} ({k}) needs 'on:' (words that are spoken) or 'at:' (seconds into the reel).")
        if x["t"] >= speech:
            fail(f"Animation {n} starts at {x['t']}s but the reel's speech is {speech:.1f}s long.")
        x["end"] = min(speech, x["t"] + float(x.get("hold", KINDS[k][1])))
        if x.get("until"):
            x["end"] = locate(x["until"], words, 1, x["t"] + .3)
        if k in OVER | {"words", "zoom"}:
            overlay.check(n, x)
        if k == "words":
            overlay.timing(n, x, words, speech, locate)
        if x.get("hold") is None and not x.get("until") and k not in ("title", "scene", "clip"):
            # what belongs to one moment doesn't hang over the next one
            seen = max([w["t"] for row in x["lines"] for w in row]) + .3 if k == "words" else x["t"] + .8
            x["end"] = min([x["end"]] + [max(j, seen) for j in joins if j > seen - .5][:1])
        if x.get("blur") and k in ("clip", "scene", "zoom"):
            fail(f"Animation {n}: blur: does nothing on a {k}. Put it on the words, picture or doodle in front of the speaker.")
        if x.get("sound", "none") not in SOUNDS:
            fail(f"Animation {n}: sound '{x['sound']}' must be one of {', '.join(sorted(SOUNDS))}.")
        if k == "scene":
            scene(x, n, d, words, spec, b)
        if k in ("image", "float", "clip"):
            x["path"] = str(inside(ROOT / "assets" / ("clips" if k == "clip" else "images"), x["file"]))
            if not Path(x["path"]).is_file():
                fail(f"Animation {n}: {x['file']} is not in assets/{'clips' if k == 'clip' else 'images'}/.")
            if k == "clip":
                ci = probe(x["path"])
                if not ci["video"]:
                    fail(f"Animation {n}: {x['file']} is not a video.")
                left = ci["duration"] - float(x.get("start", 0))
                if left <= .3:
                    fail(f"Animation {n}: {x['file']} is only {ci['duration']:.1f}s long.")
                x["end"] = min(x["end"], x["t"] + left)
                if x["file"] not in credits:
                    warn(f"No source or licence recorded for {x['file']}. Add it with ./bin/studio add-clip.")
        anims.append(x)
    anims.sort(key=lambda x: x["t"])
    for group in ([x for x in anims if x["kind"] == "clip"], [x for x in anims if x["kind"] == "zoom"],
                  [x for x in anims if x["kind"] not in OVER | {"clip", "zoom"}]):
        for p, q in zip(group, group[1:]):                  # one thing at a time in the same place
            if q["t"] < p["end"]:
                p["end"] = max(p["t"] + .8, q["t"] - .05)
                if p["end"] > q["t"]:
                    warn(f"'{p['kind']}' and '{q['kind']}' at {q['t']:.1f}s are very close; the second waits a moment.")
                    late = p["end"] + .05 - q["t"]
                    q["end"] = min(speech, max(q["end"], p["end"] + 1.2)); q["t"] += late
                    if q["kind"] == "scene":                # it starts later, but its moments stay on their words
                        q["cue_t"] = {k: round(max(0, v - late), 3) for k, v in q["cue_t"].items()}
    for x in anims:
        if x["kind"] == "scene":
            x["sounds"] = [(t, s) for t, s in x["sounds"] if x["t"] <= t < x["end"]]
    has = {x["kind"] for x in anims}
    if kind == "footage" and "clip" not in has:
        warn("This is a footage reel but it has no 'clip' yet.")
    if kind == "animated" and not has - {"clip", "title", "name", "zoom"}:
        warn("This is an animated reel but it has no graphics yet.")
    if kind == "clean" and has - {"title", "name", "zoom"}:
        warn("This is a clean reel but it has graphics or clips.")
    if kind == "spotlight" and not has & {"words", "float"}:
        warn("This is a spotlight reel but it has no big words or floating pictures yet.")
    if kind == "doodle" and "doodle" not in has:
        warn("This is a doodle reel but it has no doodles yet.")
    if kind == "trailer" and "words" not in has:
        warn("This is a trailer but it has no big words yet.")
    if kind == "trailer" and len(spec["segments"]) < 3:
        warn("A trailer usually joins three or more short moments.")
    main = [x for x in anims if x["kind"] not in OVER | {"zoom"}]
    if len(main) > speech / 4 + 1:
        warn(f"{len(main)} effects in {speech:.0f}s is busy. Consider removing some.")
    over = [x for x in anims if x["kind"] in OVER]
    if any(sum(y["t"] <= x["t"] < y["end"] for y in over) > 4 for x in over):
        warn("More than four pictures or doodles are on screen at once. Consider removing some.")
    end, end_lines = ending(spec)
    return {"spec": spec, "brand": b, "meta": meta, "keeps": keeps, "speed": speed, "words": words, "anims": anims, "speech": speech,
            "end_lines": end_lines,
            "total": round(speech + end, 4), "exact_words": tr["exact_words"], "work": wd}


def ending(spec):
    """How long the end card stays, and its lines."""
    card = spec.get("end_card", True)
    if not isinstance(card, (bool, dict)) and card is not None:
        fail("end_card: must be true, false, or have lines: under it.")
    end = float(card.get("hold", 2.2 + .9 * len(card.get("lines") or []))) if isinstance(card, dict) else 2.2 if card else 0
    return round(end * FPS) / FPS, [str(x) for x in (card.get("lines") or [])] if isinstance(card, dict) else []


def scene(x, n, d, words, spec, b):
    """Work out when a hand-drawn scene's cues happen, and try it out before any rendering."""
    f = inside(d / "scenes", x["file"])
    if not f.is_file():
        fail(f"Animation {n}: {x['file']} is not in {(d / 'scenes').relative_to(ROOT)}/.")
    x["path"], x["cue_t"], x["sounds"], last = str(f), {}, [], x["t"]
    for name, c in (x.get("cues") or {}).items():
        c = c if isinstance(c, dict) else {"at": c} if isinstance(c, (int, float)) else {"on": c}
        said = c.get("on", c.get(True))
        if said is None and c.get("at") is None:
            fail(f"Animation {n}: cue '{name}' needs the words it happens on, or seconds from the start of the scene.")
        # each cue is looked for after the one before it, so repeated words are found in order
        t = locate(said, words, int(c.get("nth", 1)), last) if said is not None else x["t"] + float(c["at"])
        t += float(c.get("shift", 0))
        if not x["t"] <= t < x["end"]:
            fail(f"Animation {n}: cue '{name}' happens at {t:.1f}s, outside the scene ({x['t']:.1f}-{x['end']:.1f}s).")
        last = max(last, t) if said is not None else last
        x["cue_t"][str(name)] = round(t - x["t"], 3)
        s = c.get("sound", "pop")
        if s not in SOUNDS:
            fail(f"Animation {n}: sound '{s}' must be one of {', '.join(sorted(SOUNDS))}.")
        x["sounds"].append((t, s))
    _, _, w, h = frame_of(spec)
    x["size"] = {"W": w, "H": h, "safe": {"full": 1340, "panel": 595, "square": 800}[spec.get("style") or "full"]}
    run(["node", ROOT / "studio/try_scene.js", f, json.dumps(x["size"] | {"cues": x["cue_t"], "dur": x["end"] - x["t"], "colors": b["colors"]})])


def signature(d, p):
    h = hashlib.sha1(state(d) + (ROOT / "brand/brand.yaml").read_bytes())
    for x in p["anims"]:
        if "path" in x:
            st = Path(x["path"]).stat(); h.update(f"{x['path']}{st.st_size}{st.st_mtime}".encode())
    for f in p.get("uses", []):                             # characters, music and shared effects of a scripted reel
        h.update(f.name.encode() + f.read_bytes())
    return h.hexdigest()


MEDIA = ("voice", "audio", "pictures")                      # folders only a scripted reel has


def drawings(folder):
    return sorted(x for x in folder.glob("*") if x.suffix in (".js", ".html"))


def parts(d):
    """Every file besides the recipe that makes up a version."""
    return drawings(d / "scenes") + [f for m in MEDIA for f in sorted((d / m).rglob("*")) if f.is_file() and f.name != ".DS_Store"]


def media(d):
    """The voice, sounds and pictures a reel has now: where each one is, and a mark that changes when it does."""
    return {str(f.relative_to(d)): hashlib.sha1(f.read_bytes()).hexdigest() + f.suffix for f in parts(d) if f.parent != d / "scenes"}


def state(d):
    """Everything that makes up a version: the recipe, its drawn scenes and its sounds."""
    saved = d.suffix == ".yaml"
    f = d if saved else d / "reel.yaml"
    sc = f.with_suffix("") if f.parent.name == "versions" else d / "scenes"
    if saved:
        m = load_json(f.with_suffix(".json")) if f.with_suffix(".json").exists() else {}
    else:
        m = media(d)
    return f.read_bytes() + b"".join(x.name.encode() + x.read_bytes() for x in drawings(sc)) + (json.dumps(m, sort_keys=True).encode() if m else b"")


def remember(d):
    v = sorted((d / "versions").glob("v*.yaml"))
    if not v or state(v[-1]) != state(d):
        n = int(v[-1].stem[1:]) + 1 if v else 1
        if m := media(d):                                   # each different file is kept once, however many versions use it
            (d / "versions/files").mkdir(exist_ok=True)
            for f, mark in m.items():
                if not (d / "versions/files" / mark).exists():
                    shutil.copy(d / f, d / "versions/files" / mark)
            (d / "versions" / f"v{n:03d}.json").write_text(json.dumps(m, indent=1, sort_keys=True))
        if (d / "scenes").is_dir():
            shutil.copytree(d / "scenes", d / "versions" / f"v{n:03d}")
        shutil.copy(d / "reel.yaml", d / "versions" / f"v{n:03d}.yaml")


def restore(d, version=None):
    remember(d)
    v = sorted((d / "versions").glob("v*.yaml"))
    if version:
        pick = d / "versions" / f"v{int(str(version).lstrip('v')):03d}.yaml"
    else:
        same = [i for i, x in enumerate(v) if state(x) == state(d)]
        pick = v[same[0] - 1] if same and same[0] > 0 else None
    if not pick or not pick.exists():
        fail("There is no earlier version to go back to.")
    shutil.copy(pick, d / "reel.yaml")
    for x in parts(d):                                      # remember() has just saved these
        x.unlink()
    if pick.with_suffix("").is_dir():
        shutil.copytree(pick.with_suffix(""), d / "scenes", dirs_exist_ok=True)
    for f, mark in (load_json(pick.with_suffix(".json")) if pick.with_suffix(".json").exists() else {}).items():
        (d / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(d / "versions/files" / mark, d / f)
    print(f"Went back to {pick.stem}. Make a new preview to see it.")
