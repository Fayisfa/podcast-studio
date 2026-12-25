"""The voice of a scripted reel: one tidy sound file per line of the script. Nothing here goes online."""
import difflib, json, re, shutil, subprocess, tempfile, wave
from pathlib import Path
import numpy as np
from .util import *

SR = 48000
AUDIO = (".wav", ".mp3", ".m4a", ".aac", ".flac", ".ogg", ".aiff", ".mp4", ".mov")
PAUSE, EDGE = .45, .08             # a pause this long separates two lines; this much quiet stays around each one


def read(path):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True)
    if r.returncode or not r.stdout:
        fail(f"{Path(path).name} has no sound that can be read.")
    return np.frombuffer(r.stdout, "<f4").copy()


def write(path, x):
    with wave.open(str(path), "wb") as f:
        f.setparams((1, 2, SR, 0, "NONE", "")); f.writeframes((np.clip(x, -1, 1) * 32000).astype("<i2").tobytes())
    return path


def level(x, step=.02):
    n = int(SR * step)
    x = np.pad(x, (0, -len(x) % n))
    return np.sqrt((x.reshape(-1, n) ** 2).mean(1))


def speech(x):
    """Stretches of speech between pauses, judged against how loud this recording is."""
    v = level(x)
    loud, floor = np.percentile(v, 95), np.percentile(v, 5)
    if loud < .001:
        return []
    on = np.flatnonzero(v > min(max(loud * .06, floor * 2.5), loud * .4))
    out = []
    for i in on:
        a, b = i * .02, (i + 1) * .02
        if out and a - out[-1][1] < PAUSE:
            out[-1][1] = b
        else:
            out.append([a, b])
    return [(round(a, 2), round(b, 2)) for a, b in out if b - a > .12]


def pieces(path):
    return speech(read(path))


def even(x):
    """Bring one line to the usual speaking loudness without letting it crackle."""
    with tempfile.TemporaryDirectory() as t:
        r = run(["ffmpeg", "-hide_banner", "-i", write(Path(t) / "x.wav", x), "-af", "ebur128", "-f", "null", "-"]).stderr
    now = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", r)[-1])
    if now < -60:                                                # too short to be measured that way
        now = 20 * np.log10(max(1e-6, np.sqrt((x ** 2).mean())))
    return x * min(10 ** ((-16 - now) / 20), .9 / max(1e-6, abs(x).max()))


def given_words(f):
    """Word times that came with an ElevenLabs voice."""
    js = load_json(f)
    js = js.get("words", js) if isinstance(js, dict) else js
    return [{"w": str(w["text"]).strip(), "a": float(w["start"]), "b": float(w["end"])} for w in js if w.get("type", "word") == "word" and str(w["text"]).strip()]


def fit(ws, long):
    """The speech model often runs past the end of a short clip. Squeeze its times into the real length."""
    if not ws or ws[-1]["b"] <= long:
        return ws
    a = ws[0]["a"]
    k = max(0, long - a) / (ws[-1]["b"] - a)
    return [w | {"a": round(a + (w["a"] - a) * k, 3), "b": round(a + (w["b"] - a) * k, 3)} for w in ws]


def heard_words(wav, text):
    """Word times in an English recording, or None when the speech model is missing or heard something else."""
    model = ROOT / "models/ggml-large-v3-turbo.bin"
    if not model.exists() or not shutil.which("whisper-cli"):
        return None
    with tempfile.TemporaryDirectory() as t:
        run(["ffmpeg", "-v", "error", "-y", "-i", wav, "-ac", 1, "-ar", 16000, f"{t}/v.wav"])
        run(["whisper-cli", "-m", model, "-f", f"{t}/v.wav", "-l", "en", "-oj", "-of", f"{t}/v", "-np", "-mc", 0, "-ml", 1, "-sow", "--prompt", text])
        js = json.loads(Path(f"{t}/v.json").read_text(errors="replace"))
    got = [{"w": s["text"].strip(), "a": s["offsets"]["from"] / 1000, "b": s["offsets"]["to"] / 1000} for s in js["transcription"] if re.search(r"\w", s["text"])]
    like = difflib.SequenceMatcher(None, [norm(w) for w in text.split()], [norm(w["w"]) for w in got]).ratio()
    if like < .6:
        warn(f"The recording for \"{text}\" sounds like \"{' '.join(w['w'] for w in got)}\". Check that it is the right line.")
    return fit(got, len(read(wav)) / SR - EDGE)


def match(text, got):
    """Put the script's own spelling on the times. No guessing: a different number of words means no word times."""
    want = text.split()
    return [{"w": w, "a": g["a"], "b": g["b"]} for w, g in zip(want, got)] if got and len(got) == len(want) else None


def current(d, line):
    """Is there a voice for exactly these words?"""
    f = d / "voice" / f"{line['id']}.json"
    return (d / "voice" / f"{line['id']}.wav").is_file() and f.is_file() and load_json(f).get("text") == line["text"]


def take(d, source, lines, language="en"):
    """Bring in one recording with pauses, or a folder with one file per line. All of it works, or nothing changes."""
    source = Path(source).expanduser()
    parts = {}
    if source.is_dir():
        for x in lines:
            f = next((source / f"{x['id']}{e}" for e in AUDIO if (source / f"{x['id']}{e}").is_file()), None)
            if f:
                w = source / f"{x['id']}.json"
                parts[x["id"]] = (read(f), given_words(w) if w.is_file() else None)
        missing = [x for x in lines if x["id"] not in parts and not current(d, x)]
        if missing:
            fail("No voice yet for: " + "; ".join(f"{x['id']} (\"{x['text']}\")" for x in missing) + f"\nName each file after its line, for example {missing[0]['id']}.mp3.")
        for k, (x, w) in parts.items():
            s = speech(x)
            if not s:
                fail(f"The voice file for {k} is silent.")
            parts[k] = (x, s[0][0], s[-1][1], w)
    elif source.is_file():
        x = read(source)
        s = speech(x)
        if len(s) != len(lines):
            fail(f"The recording has {len(s)} parts between pauses, but the script has {len(lines)} lines. Parts found:\n  " +
                 "\n  ".join(f"{clock(a)} to {clock(b)}" for a, b in s) +
                 "\nLeave about a second of quiet between lines and none inside a line, or record one file per line.")
        parts = {l["id"]: (x, a, b, None) for l, (a, b) in zip(lines, s)}
    else:
        fail(f"{source} is not on this computer.")
    v = d / "voice"
    text = {x["id"]: x["text"] for x in lines}
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        for k, (x, a, b, w) in parts.items():
            a0 = max(0, a - EDGE)
            write(t / f"{k}.wav", even(x[int(a0 * SR):int((b + EDGE) * SR)]))
            if w:
                w = [q | {"a": round(max(0, q["a"] - a0), 3), "b": round(max(.05, q["b"] - a0), 3)} for q in w]
            elif language == "en":
                w = heard_words(t / f"{k}.wav", text[k])
            (t / f"{k}.json").write_text(json.dumps({"text": text[k], "words": match(text[k], w)}, ensure_ascii=False))
        v.mkdir(exist_ok=True)
        for f in t.iterdir():
            shutil.copy(f, v / f.name)
    return lengths(d, lines)


def lengths(d, lines):
    out = {}
    for x in lines:
        if current(d, x):
            with wave.open(str(d / "voice" / f"{x['id']}.wav")) as f:
                out[x["id"]] = round(f.getnframes() / f.getframerate(), 3)
    return out


def words(d, line):
    return load_json(d / "voice" / f"{line['id']}.json").get("words") if current(d, line) else None


def track(d, lines, total, out):
    """All the lines, each at its own time."""
    x = np.zeros(int(round(total * SR)) + SR, "f4")
    for l in lines:
        v = read(d / "voice" / f"{l['id']}.wav"); i = int(l["a"] * SR); v = v[:max(0, len(x) - i)]
        x[i:i + len(v)] += v
    return write(out, x[:int(round(total * SR))])


def loudness(x, total):
    """How open a mouth should be, 0 to 1, for every frame."""
    v = level(np.pad(x, (0, SR)), 1 / FPS)[:int(total * FPS) + 1]
    v = np.convolve(v, [.25, .5, .25], "same")
    return [round(float(q), 2) for q in np.clip(v / max(1e-4, np.percentile(v, 97)), 0, 1)]
