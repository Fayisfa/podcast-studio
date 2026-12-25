"""Voice, music and sound effects. Effects are generated here, so there is no licence to worry about."""
import wave
import numpy as np
from .util import *

SR = 48000
CUE = {"title": "hit", "number": "hit", "keyword": "pop", "name": "swoosh", "quote": "swoosh", "list": "pop", "image": "swoosh",
       "flow": "pop", "compare": "swoosh", "definition": "swoosh", "clip": "swoosh", "scene": "swoosh", "words": "hit", "float": "pop", "doodle": "pop", "zoom": "swoosh"}
LEVEL = {"tick": .13, "error": .16, "success": .16}


def effects():
    d = ROOT / "assets/sfx"
    d.mkdir(exist_ok=True)
    def save(name, x):
        if not (d / f"{name}.wav").exists():
            with wave.open(str(d / f"{name}.wav"), "wb") as f:
                f.setparams((1, 2, SR, 0, "NONE", "")); f.writeframes((np.clip(x, -1, 1) * 32000).astype("<i2").tobytes())
    t = np.arange(int(.12 * SR)) / SR
    save("pop", np.sin(2 * np.pi * (420 * t + 1800 * t ** 2)) * np.exp(-t * 38) * .7)
    t = np.arange(int(.5 * SR)) / SR
    save("hit", (np.sin(2 * np.pi * (52 * t - 9 * np.exp(-t * 14))) * np.exp(-t * 9) * .9))
    t = np.arange(int(.38 * SR)) / SR
    x, y = np.random.default_rng(3).normal(size=t.size), 0.0
    out = np.empty_like(x)
    for i, c in enumerate(.02 + .22 * np.sin(np.pi * t / t[-1]) ** 2):
        y += c * (x[i] - y); out[i] = y
    save("swoosh", out * np.sin(np.pi * t / t[-1]) ** 2 * .9)
    t = np.arange(int(.05 * SR)) / SR
    save("tick", np.sin(2 * np.pi * 2100 * t) * np.exp(-t * 130) * .6)
    t = np.arange(int(.34 * SR)) / SR
    save("error", np.sign(np.sin(2 * np.pi * 150 * t)) * .25 * np.exp(-t * 7) + np.sin(2 * np.pi * 110 * t) * .5 * np.exp(-t * 7))
    t = np.arange(int(.7 * SR)) / SR
    save("success", sum(np.where(t > o, np.sin(2 * np.pi * h * (t - o)) * np.exp(-(t - o) * 7), 0) for o, h in ((0, 660), (.09, 880), (.18, 1320))) * .3)
    return d


def own_effect(path, out):
    """An effect from a file: skip the quiet before it, so it starts on its moment, and bring it to a known level."""
    from . import voice
    x = voice.read(path)
    v = voice.level(x, .01)
    if v.max() < .0005:
        fail(f"The sound {Path(path).name} is silent.")
    i = max(0, int(np.flatnonzero(v > v.max() * .12)[0]) - 1) * int(SR * .01)
    return voice.write(out, x[i:] / abs(x).max() * .9)


def alone(p, src, out):
    """A scripted reel: a voice or none, its own effects, and music that carries the reel when nobody speaks."""
    d, total, ins, f, tags = effects(), p["total"], [], [], []
    def add(source, chain, *before):
        ins.extend([*before, "-i", source]); f.append(f"[{len(tags)}:a]aresample=48000,aformat=channel_layouts=stereo,{chain}[t{len(tags)}]"); tags.append(f"[t{len(tags)}]")
    add(src or "anullsrc=r=48000:cl=stereo", ("highpass=f=75,loudnorm=I=-16:TP=-2:LRA=9,aresample=48000," if src else "") + f"apad=whole_dur={total},atrim=duration={total}", *([] if src else ["-f", "lavfi"]))
    if p["music"]:
        add(p["music"], f"loudnorm=I={-27 if src else -17}:TP=-4,aresample=48000,atrim=duration={total},afade=t=in:d=0.3,afade=t=out:st={max(0, total - 1.2):.3f}:d=1.2", "-stream_loop", "-1")
    hits = p["hits"] if p["brand"].get("sound_effects", True) and p["spec"].get("sound_effects", True) else []
    for n, h in enumerate(sorted(hits, key=lambda h: h["t"])):
        path = own_effect(h["path"], Path(out).with_name(f"effect-{n}.wav")) if h["path"] else d / f"{h['name']}.wav"
        vol = (.4 if h["path"] else LEVEL.get(h["name"], .22)) * h["level"] * (1 if src else 1.7)
        ms = max(0, int(h["t"] * 1000) - (80 if h["name"] == "swoosh" else 0))
        add(path, f"volume={vol:.3f},adelay={ms}:all=1,apad=whole_dur={total},atrim=duration={total}")
    if src and p["music"]:                                       # the music steps back while someone speaks
        f += ["[t0]asplit[v0][key]", "[t1][key]sidechaincompress=threshold=0.03:ratio=5:attack=40:release=450[m1]"]
        tags[:2] = ["[v0]", "[m1]"]
    finish = "loudnorm=I=-14:TP=-1.5:LRA=9,aresample=48000" if src or p["music"] else "alimiter=limit=0.8:level=false"
    f.append(f"{''.join(tags)}amix=inputs={len(tags)}:normalize=0:duration=first,{finish},asetpts=N/SR/TB,apad=whole_dur={total},atrim=duration={total}[out]")
    run(["ffmpeg", "-nostdin", "-v", "error", "-y", *ins, "-filter_complex", ";".join(f), "-map", "[out]", "-t", total, "-c:a", "pcm_s16le", out])


def mix(p, src, out):
    if "scenes" in p:
        return alone(p, src, out)
    d, total = effects(), p["total"]
    b = p["brand"]
    ins, f, tags = ["-i", src], [], ["[voice]"]
    music = p["spec"].get("music")
    f.append(f"[0:a]highpass=f=75,loudnorm=I=-16:TP=-2:LRA=9,aresample=48000,apad,atrim=duration={total}" +
             (",asplit[voice][key]" if music else "[voice]"))
    k = 1
    if music:
        m = inside(ROOT / "assets/music", music)
        if not m.is_file():
            fail(f"{music} is not in assets/music/.")
        ins += ["-stream_loop", "-1", "-i", m]
        f.append(f"[{k}:a]aresample=48000,aformat=channel_layouts=stereo,loudnorm=I=-27:TP=-6,aresample=48000,atrim=duration={total},"
                 f"afade=t=in:d=0.4,afade=t=out:st={max(0, total - 1.2):.3f}:d=1.2[m0]")
        f.append("[m0][key]sidechaincompress=threshold=0.03:ratio=5:attack=40:release=450[music]")
        tags.append("[music]"); k += 1
    if b.get("sound_effects", True) and p["spec"].get("sound_effects", True):
        hits = [(a["t"], a.get("sound") or ("none" if a.get("speed") == "slow" else CUE[a["kind"]])) for a in p["anims"]]
        hits = [h for h in hits + [h for a in p["anims"] for h in a.get("sounds", [])] if h[1] != "none"]
        hits += [(p["speech"] + .5 + .35 * i, "pop") for i in range(len(p["end_lines"]))]
        for t, name in sorted(hits):
            ins += ["-i", d / f"{name}.wav"]
            ms = max(0, int(t * 1000) - (80 if name == "swoosh" else 0))
            f.append(f"[{k}:a]aformat=channel_layouts=stereo,volume={LEVEL.get(name, .22)},adelay={ms}:all=1,apad,atrim=duration={total}[s{k}]")
            tags.append(f"[s{k}]"); k += 1
    f.append(f"{''.join(tags)}amix=inputs={len(tags)}:normalize=0:duration=first,loudnorm=I=-14:TP=-1.5:LRA=9,aresample=48000,asetpts=N/SR/TB,apad,atrim=duration={total}[out]")
    run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex", ";".join(f), "-map", "[out]", "-t", total, "-c:a", "pcm_s16le", out])
