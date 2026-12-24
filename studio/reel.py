"""The reel recipe (reel.yaml): creating it, checking it, and working out what happens when."""
import difflib, hashlib, re, shutil
from pathlib import Path
from .util import *
from .prepare import prepare, sentences

TYPES = {"animated", "footage", "mixed", "clean"}
LAYOUTS = {"auto", "follow", "split", "fit"}
# animation -> (needed fields, default seconds on screen)
KINDS = {"title": (["text"], 3), "name": (["text"], 3.5), "number": (["value"], 2.6), "keyword": (["text"], 1.8),
         "quote": (["text"], 3.5), "list": (["items"], 4.5), "image": (["file"], 3), "flow": (["items"], 4.5),
         "compare": (["left", "right"], 4), "definition": (["term", "text"], 4), "clip": (["file"], 3)}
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


def new(video, rng, name=None, kind="mixed", exact=False):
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
        "video": meta["video_path"], "type": kind, "segments": segs, "layout": "auto",
        "trim_pauses": 0 if len(segs) == 0 else .7, "remove_fillers": True,
        "captions": {"show": True, "fixes": {}}, "animations": [],
        "music": None, "progress_bar": True, "end_card": True})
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
    return [(a, a + max(1, round((b - a) * FPS)) / FPS) for a, b in out]


def to_output(t, keeps):
    pos = 0
    for a, b in keeps:
        if a <= t < b:
            return pos + t - a
        pos += b - a
    return None


def locate(phrase, words, nth=1):
    want = [norm(x) for x in str(phrase).split() if norm(x)]
    have = [norm(w["w"]) for w in words]
    hits = [i for i in range(len(have) - len(want) + 1) if have[i:i + len(want)] == want] if want else []
    if len(hits) >= nth:
        return words[hits[nth - 1]]["a"]
    close = difflib.get_close_matches(want[0] if want else "", sorted(set(have)), 4, .55)
    said = f"only said {len(hits)} time(s)" if hits else "not said"
    fail(f"\"{phrase}\" is {said} in this clip." + (f" Similar words that are: {', '.join(close)}." if close else "") +
         " The clip says:\n  " + " ".join(w["w"] for w in words))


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
    meta, tr, wd = prepare(spec["video"])
    for s in spec["segments"]:
        if parse_time(s["to"]) <= parse_time(s["from"]) or parse_time(s["to"]) > meta["duration"] + .5:
            fail(f"Segment {s['from']}-{s['to']} is not inside the video ({clock(meta['duration'])} long).")
    keeps = keep_ranges(spec, tr)
    cap = spec.get("captions") or {}
    fixes = {norm(k): v for k, v in ((b.get("fixes") or {}) | (cap.get("fixes") or {})).items()}
    words = []
    for w in tr["words"]:
        t = to_output(w["a"] + .001, keeps)
        if t is None:
            continue
        txt = w["w"]
        if norm(txt) in fixes:
            txt = str(fixes[norm(txt)]) + "".join(re.findall(r"[.,?!]+$", txt))
        e = to_output(w["b"], keeps)
        words.append({"w": txt, "a": round(t, 3), "b": round(e if e is not None and e > t else t + w["b"] - w["a"], 3)})
    if not words:
        fail("Nobody speaks in this part of the video.")
    speech = round(sum(y - x for x, y in keeps), 4)
    words = [w | {"b": min(w["b"], speech)} for w in words]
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
        if k in ("image", "clip"):
            x["path"] = str(inside(ROOT / "assets" / ("images" if k == "image" else "clips"), x["file"]))
            if not Path(x["path"]).is_file():
                fail(f"Animation {n}: {x['file']} is not in assets/{'images' if k == 'image' else 'clips'}/.")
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
    for group in ([x for x in anims if x["kind"] == "clip"], [x for x in anims if x["kind"] != "clip"]):
        for p, q in zip(group, group[1:]):                  # one thing at a time in the same place
            if q["t"] < p["end"]:
                p["end"] = max(p["t"] + .8, q["t"] - .05)
                if p["end"] > q["t"]:
                    warn(f"'{p['kind']}' and '{q['kind']}' at {q['t']:.1f}s are very close; the second waits a moment.")
                    q["end"] = min(speech, max(q["end"], p["end"] + 1.2)); q["t"] = p["end"] + .05
    has = {x["kind"] for x in anims}
    if kind == "footage" and "clip" not in has:
        warn("This is a footage reel but it has no 'clip' yet.")
    if kind == "animated" and not has - {"clip", "title", "name"}:
        warn("This is an animated reel but it has no graphics yet.")
    if kind == "clean" and has - {"title", "name"}:
        warn("This is a clean reel but it has graphics or clips.")
    if len(anims) > speech / 4 + 1:
        warn(f"{len(anims)} effects in {speech:.0f}s is busy. Consider removing some.")
    end = 2.2 if spec.get("end_card", True) else 0
    return {"spec": spec, "brand": b, "meta": meta, "keeps": keeps, "words": words, "anims": anims, "speech": speech,
            "total": round(speech + end, 4), "exact_words": tr["exact_words"], "work": wd}


def signature(d, p):
    h = hashlib.sha1((d / "reel.yaml").read_bytes() + (ROOT / "brand/brand.yaml").read_bytes())
    for x in p["anims"]:
        if "path" in x:
            st = Path(x["path"]).stat(); h.update(f"{x['path']}{st.st_size}{st.st_mtime}".encode())
    return h.hexdigest()


def remember(d):
    v = sorted((d / "versions").glob("v*.yaml"))
    if not v or v[-1].read_bytes() != (d / "reel.yaml").read_bytes():
        n = int(v[-1].stem[1:]) + 1 if v else 1
        shutil.copy(d / "reel.yaml", d / "versions" / f"v{n:03d}.yaml")


def restore(d, version=None):
    remember(d)
    v = sorted((d / "versions").glob("v*.yaml"))
    if version:
        pick = d / "versions" / f"v{int(str(version).lstrip('v')):03d}.yaml"
    else:
        cur = (d / "reel.yaml").read_bytes()
        same = [i for i, x in enumerate(v) if x.read_bytes() == cur]
        pick = v[same[0] - 1] if same and same[0] > 0 else None
    if not pick or not pick.exists():
        fail("There is no earlier version to go back to.")
    shutil.copy(pick, d / "reel.yaml")
    print(f"Went back to {pick.stem}. Make a new preview to see it.")
