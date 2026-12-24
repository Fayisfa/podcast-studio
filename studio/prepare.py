"""Once per episode: check the file and make a word-timed transcript. Saved, and resumed if interrupted."""
import contextlib, fcntl, hashlib, re, shutil
from collections import Counter
from pathlib import Path
from .util import *

CHUNK = 600
EXT = {".mp4", ".mov", ".mkv", ".m4v", ".webm", ".avi"}


def find_video(name):
    d = ROOT / "originals"
    files = [p for p in d.rglob("*") if p.suffix.lower() in EXT]
    p = Path(name).expanduser()
    if p.is_file():
        return p.resolve()
    hits = [f for f in files if f.name.lower() == name.lower() or str(f.relative_to(d)) == name] or \
           [f for f in files if f.stem.lower() == name.lower()] or [f for f in files if name.lower() in f.name.lower()]
    if len(hits) == 1:
        return hits[0].resolve()
    have = "\n  ".join(str(f.relative_to(d)) for f in files) or "(the folder is empty)"
    fail(f"{'More than one video matches' if hits else 'No video matches'} '{name}'. In originals/:\n  {have}")


def fingerprint(p):
    n = p.stat().st_size
    h = hashlib.sha1(str(n).encode())
    with open(p, "rb") as f:
        h.update(f.read(1 << 20)); f.seek(max(0, n - (1 << 20))); h.update(f.read())
    return h.hexdigest()[:8]


def workdir(video):
    # the fingerprint means a different video under the same name is prepared afresh
    return ROOT / "work" / f"{slug(video.stem)}-{fingerprint(video)}"


def bars(video, info):
    """Black bars baked into the picture -> crop rectangle [w, h, x, y], or None."""
    seen = Counter()
    for k in range(1, 8):
        r = run(["ffmpeg", "-hide_banner", "-ss", info["duration"] * k / 8, "-i", video, "-frames:v", 12,
                 "-vf", "cropdetect=limit=20:round=2:reset=0", "-f", "null", "-"])
        m = re.findall(r"crop=(\d+):(\d+):(\d+):(\d+)", r.stderr)
        if m:
            seen[m[-1]] += 1
    if not seen:
        return None
    w, h, x, y = map(int, seen.most_common(1)[0][0])
    big = w >= info["width"] * .5 and h >= info["height"] * .5
    cut = info["width"] - w > info["width"] * .02 or info["height"] - h > info["height"] * .02
    return [w, h, x, y] if seen.most_common(1)[0][1] >= 5 and big and cut else None


def model(name):
    p = ROOT / "models" / f"ggml-{name}.bin"
    if not p.exists():
        fail(f"The speech model {p.name} is not installed. Run ./setup.sh{' --translate' if name == 'large-v3' else ''}")
    return p


def detect_language(wav, dur):
    votes = Counter()
    for k in (.2, .5, .8):
        clip = wav.with_name("lang.wav")
        run(["ffmpeg", "-v", "error", "-y", "-ss", dur * k, "-t", 30, "-i", wav, clip])
        r = run(["whisper-cli", "-m", model("large-v3-turbo"), "-f", clip, "-l", "auto", "-dl"])
        m = re.search(r"auto-detected language: (\w+)", r.stderr + r.stdout)
        clip.unlink()
        if m:
            votes[m[1]] += 1
    return votes.most_common(1)[0][0] if votes else "en"


def silences(wav):
    r = run(["ffmpeg", "-hide_banner", "-i", wav, "-af", "silencedetect=noise=-38dB:d=0.3", "-f", "null", "-"])
    a = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", r.stderr)]
    b = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", r.stderr)]
    return [[max(0, x), y] for x, y in zip(a, b + [1e9] * (len(a) - len(b)))]


def clean(words):
    out = []
    for w in words:
        t = w["w"].strip()
        if not t or re.fullmatch(r"[\[(♪].*|.*[\])♪]", t):
            continue
        if not re.search(r"\w|[%$€₹£]", t):          # lone punctuation belongs to the word before it
            if out:
                out[-1]["w"] += t
            continue
        if len(out) >= 3 and all(norm(o["w"]) == norm(t) for o in out[-3:]):
            continue                                  # the speech model looping on silence
        out.append({"w": t, "a": round(w["a"], 3), "b": round(max(w["b"], w["a"] + .04), 3)})
    return out


def read_chunk(js, t0, spread):
    words = []
    for s in js["transcription"]:
        a, b = t0 + s["offsets"]["from"] / 1000, t0 + s["offsets"]["to"] / 1000
        ws = s["text"].split() if spread else [s["text"]]
        n = sum(len(x) + 1 for x in ws) or 1
        for x in ws:
            e = a + (b - a) * (len(x) + 1) / n if spread else b
            words.append({"w": x, "a": a, "b": e})
            a = e
    return words


def transcribe(wav, dur, wd, translate):
    cfg = brand()
    lang = cfg.get("language", "auto")
    if lang == "auto":
        lang = detect_language(wav, dur)
    if lang != "en" and not translate:
        fail(f"The speech sounds like '{lang}', not English. For English captions run:\n"
             f"  ./setup.sh --translate   (once)\n  ./bin/studio prepare <video> --translate\n"
             f"If that is the wrong language, set language: in brand/brand.yaml (en, hi, ml...).")
    mode = "translate" if lang != "en" else "transcribe"
    quiet = silences(wav)
    cuts = [0.0]
    while dur - cuts[-1] > CHUNK * 1.2:
        want = cuts[-1] + CHUNK
        near = [(a + min(b, dur)) / 2 for a, b in quiet if abs((a + min(b, dur)) / 2 - want) < 60]
        cuts.append(min(near, key=lambda x: abs(x - want)) if near else want)
    cuts.append(dur)
    parts = wd / "parts"
    parts.mkdir(exist_ok=True)
    words = []
    terms = ", ".join(cfg.get("terms") or [])
    for i, (a, b) in enumerate(zip(cuts, cuts[1:])):
        out = parts / f"{mode}-{lang}-{i:03d}"
        if not out.with_suffix(".json").exists():
            print(f"Listening to {clock(a)} - {clock(b)}  ({i + 1} of {len(cuts) - 1})", flush=True)
            clip, tmp = parts / f"clip-{lang}-{i:03d}.wav", parts / f"partial-{lang}-{i:03d}"
            run(["ffmpeg", "-v", "error", "-y", "-ss", a, "-t", b - a, "-i", wav, clip])
            cmd = ["whisper-cli", "-m", model("large-v3" if mode == "translate" else "large-v3-turbo"), "-f", clip,
                   "-l", lang, "-oj", "-of", tmp, "-np", "-mc", 0]
            cmd += ["-tr"] if mode == "translate" else ["-ml", 1, "-sow"]
            run(cmd + (["--prompt", terms] if terms else []))
            tmp.with_suffix(".json").rename(out.with_suffix(".json"))   # only finished parts keep this name
            clip.unlink()
        words += read_chunk(json.loads(out.with_suffix(".json").read_text(errors="replace")), a, mode == "translate")
    return {"language": lang, "mode": mode, "exact_words": mode == "transcribe", "words": clean(words), "silences": quiet}


@contextlib.contextmanager
def one_at_a_time(wd):
    """Two sessions reading the same episode would mix up each other's files, so the second one waits."""
    with open(wd / "busy.lock", "w") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("This episode is already being read by another session. Waiting for it to finish.", flush=True)
            fcntl.flock(f, fcntl.LOCK_EX)
        yield                                                # let go when the file closes, even after a crash


def prepare(name, translate=False):
    video = find_video(name)
    wd = workdir(video)
    wd.mkdir(parents=True, exist_ok=True)
    with one_at_a_time(wd):
        return read_episode(video, wd, translate)


def read_episode(video, wd, translate):
    meta_p, tr_p = wd / "meta.json", wd / "transcript.json"
    if meta_p.exists():
        meta = load_json(meta_p)
    else:
        info = probe(video)
        if not info["video"]:
            fail(f"{video.name} has no picture. Audio-only episodes are not supported yet.")
        if not info["audio_tracks"]:
            fail(f"{video.name} has no sound.")
        meta = info | {"video_path": str(video), "bars": bars(video, info)}
        meta_p.write_text(json.dumps(meta, indent=1))
        w, h = (meta["bars"] or [info["width"], info["height"]])[:2]
        if w > h and h < 1000:
            warn(f"The picture is only {h} pixels tall, so a vertical reel will look soft. Record in 1080p or 4K if you can.")
        if info["audio_tracks"] > 1:
            warn(f"{info['audio_tracks']} audio tracks found; using the first.")
        if info["hdr"]:
            warn("This is an HDR video. Colours may look washed out; export a standard (SDR) copy for best results.")
    meta["video_path"] = str(video)
    want, redo = brand().get("language", "auto"), False
    translate = translate or want not in ("auto", "en")
    if tr_p.exists():
        old = load_json(tr_p)["language"]
        redo = want != "auto" and want != old
        if redo:
            print(f"This episode was read as '{old}', but your brand settings say '{want}'. Reading it again.", flush=True)
    if redo or not tr_p.exists():
        if shutil.disk_usage(ROOT).free < 5e9:
            fail("Less than 5 GB of free disk space. Free some space first.")
        wav = wd / "voice.wav"
        if not wav.exists():
            run(["ffmpeg", "-v", "error", "-y", "-i", video, "-map", "0:a:0", "-ac", 1, "-ar", 16000, wd / "voice.tmp.wav"])
            (wd / "voice.tmp.wav").rename(wav)
        tr = transcribe(wav, meta["duration"], wd, translate)
        if not tr["words"]:
            fail("No speech was found in this video.")
        tr_p.write_text(json.dumps(tr))
    return meta, load_json(tr_p), wd


def sentences(words):
    out, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        gap = words[i + 1]["a"] - w["b"] if i + 1 < len(words) else 9
        if re.search(r"[.?!][\"')\]]*$", w["w"]) or gap > .9:
            out.append({"a": cur[0]["a"], "b": cur[-1]["b"], "text": " ".join(x["w"] for x in cur)})
            cur = []
    return out
