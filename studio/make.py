"""Preview and final render, with checks in between."""
import json, re, shutil, time
from . import animate, compose, reframe, sound, voice
from .reel import plan, remember, signature
from .util import *


def plan_of(d):
    return animate.plan(d) if animate.is_animated(d) else plan(d)


def srt(p, out):
    def ts(t):
        ms = round(t * 1000)
        return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"
    gs = [([{"w": x["text"]}], x["a"], x["b"]) for x in p["lines"]] if "lines" in p else compose.groups(p["words"], {"max_words": 8}, True)
    out.write_text("\n".join(f"{i}\n{ts(a)} --> {ts(b)}\n{' '.join(w['w'] for w in g)}\n" for i, (g, a, b) in enumerate(gs, 1)))


def check(path, p, graphics):
    """Measure the finished file. Returns problems; an empty list means it passed."""
    bad = []
    i = probe(path)
    if (i["width"], i["height"]) not in ((W, H), (540, 960)):
        bad.append(f"wrong size: {i['width']}x{i['height']}")
    if abs(i["duration"] - p["total"]) > .15:
        bad.append(f"length is {i['duration']:.2f}s, expected {p['total']:.2f}s")
    d = json.loads(run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,duration", "-of", "json", path]).stdout)["streams"]
    t = {s["codec_type"]: float(s["duration"]) for s in d}
    if abs(t.get("video", 0) - t.get("audio", 0)) > .1:
        bad.append(f"picture and sound lengths differ: {t}")
    e = run(["ffmpeg", "-hide_banner", "-i", path, "-vf", "blackdetect=d=0.2:pix_th=0.04", "-af", "ebur128=peak=true", "-f", "null", "-"]).stderr
    lufs = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", e)[-1])
    peak = float(re.findall(r"Peak:\s+(-?[\d.]+|-inf) dBFS", e)[-1])
    sparse = p.get("voice") is False and not p.get("music")      # a few effects and silence have no steady loudness
    if sparse and lufs > -12.5 or not sparse and not -16 <= lufs <= -12.5:
        bad.append(f"loudness is {lufs} LUFS (aim: -14)")
    if peak > -.3:
        bad.append(f"sound peaks at {peak} dB and may crackle")
    if "black_start" in e:
        bad.append("black frames at " + ", ".join(re.findall(r"black_start:([\d.]+)", e)) + "s")
    bad += [f"'{g['kind']}' at {g['t']}s covers a face" for g in graphics if g["face_covered"] > .4]
    return bad, lufs


def sheet(video, p, spans, out):
    """Still pictures at the moments worth checking: each graphic, camera change and the end."""
    ts = {.1, p["total"] - .3} | {min(a["t"] + .9, a["end"] - .25) for a in p["anims"]} | {s["f0"] / FPS + .2 for s in spans}
    ts |= {p["speech"] * k / 6 for k in range(1, 6)}
    if "lines" in p:                                             # a scripted reel: every line, and every scene as it opens and closes
        ts = {.02, p["total"] - .3} | {x["a"] + (x["b"] - x["a"]) * .7 for x in p["lines"]} | {t for s in p["scenes"] for t in (s["t"] + .1, s["end"] - .1)}
    ts = sorted(ts)
    ts = [t for i, t in enumerate(ts) if i == 0 or t - ts[i - 1] > .25][:24]
    sel = "+".join(f"eq(n,{round(t * FPS)})" for t in ts)
    cols = min(6, len(ts))
    run(["ffmpeg", "-v", "error", "-y", "-i", video, "-vf", f"select='{sel}',scale=270:480,tile={cols}x{-(-len(ts) // cols)}:padding=6",
         "-frames:v", 1, "-update", 1, out])
    return ts


def build(d, quality):
    t0 = time.time()
    p = plan_of(d)
    if shutil.disk_usage(ROOT).free < 5e9:
        fail("Less than 5 GB of free disk space. Free some space first.")
    b = p["work"] / "build" / d.name
    shutil.rmtree(b, ignore_errors=True)
    b.mkdir(parents=True)
    if "scenes" in p:
        print(f"Making {p['total']:.1f}s from {len(p['scenes'])} drawn scenes", flush=True)
        spans = []
        sound.mix(p, voice.track(d, p["lines"], p["total"], b / "voice.wav") if p["voice"] else None, b / "mix.wav")
    else:
        print(f"Making {p['total']:.1f}s: cutting", flush=True)
        reframe.cut(p, b / "cut.mov")
        print("Framing the speakers", flush=True)
        spans = reframe.base(p, b / "cut.mov", b / "base.mp4")
        sound.mix(p, b / "cut.mov", b / "mix.wav")
    info = compose.build(p, spans, b)
    print("Drawing captions and graphics", flush=True)
    compose.render(b, b / "picture.mp4", quality)
    return p, b, spans, info, t0


def preview(d):
    remember(d)
    p, b, spans, info, t0 = build(d, "draft")
    out = d / "preview.mp4"
    run(["ffmpeg", "-v", "error", "-y", "-i", b / "picture.mp4", "-i", b / "mix.wav", "-map", "0:v", "-map", "1:a", "-vf", "scale=540:960",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", 25, "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", out])
    ts = sheet(out, p, spans, d / "preview.jpg")
    bad, lufs = check(out, p, info)
    (d / "preview.json").write_text(json.dumps({"signature": signature(d, p), "problems": bad, "graphics": info, "stills_at": [round(t, 1) for t in ts],
        "framing": [[round(s["f0"] / FPS, 1), s["mode"]] for s in spans]}, indent=1))
    report(bad, lufs, t0)
    print(f"Preview: {out.relative_to(ROOT)}\nStills:  {(d / 'preview.jpg').relative_to(ROOT)}")


def final(d):
    p = plan_of(d)
    seen = load_json(d / "preview.json") if (d / "preview.json").exists() else {}
    if seen.get("signature") != signature(d, p):
        fail("This version has no preview yet. Run a preview, look at it, then render the final.")
    p, b, spans, info, t0 = build(d, "high")
    out = d / f"{d.parent.name}_{d.name}_1080x1920.mp4"
    run(["ffmpeg", "-v", "error", "-y", "-i", b / "picture.mp4", "-i", b / "mix.wav", "-map", "0:v", "-map", "1:a", "-c:v", "copy",
         "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out])
    cover = next((min(a["t"] + .9, a["end"] - .25) for a in p["anims"] if a["kind"] == "title"), min(float(p["spec"].get("cover") or 1), p["total"] - .1))
    run(["ffmpeg", "-v", "error", "-y", "-ss", cover, "-i", out, "-frames:v", 1, "-update", 1, "-q:v", 2, d / "cover.jpg"])
    srt(p, d / "captions.srt")
    bad, lufs = check(out, p, info)
    report(bad, lufs, t0)
    shutil.rmtree(b, ignore_errors=True)
    print(f"Final: {out.relative_to(ROOT)}  ({out.stat().st_size / 1e6:.0f} MB), with cover.jpg and captions.srt")


def report(bad, lufs, t0):
    print(f"Took {time.time() - t0:.0f}s. Loudness {lufs} LUFS.")
    print("Checks passed." if not bad else "PROBLEMS:\n  - " + "\n  - ".join(bad))
