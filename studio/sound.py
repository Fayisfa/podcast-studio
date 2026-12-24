"""Voice, music and sound effects. Effects are generated here, so there is no licence to worry about."""
import wave
import numpy as np
from .util import *

SR = 48000
CUE = {"title": "hit", "number": "hit", "keyword": "pop", "name": "swoosh", "quote": "swoosh", "list": "pop", "image": "swoosh",
       "flow": "pop", "compare": "swoosh", "definition": "swoosh", "clip": "swoosh"}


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
    return d


def mix(p, src, out):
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
        for a in p["anims"]:
            ins += ["-i", d / f"{CUE[a['kind']]}.wav"]
            ms = max(0, int(a["t"] * 1000) - (80 if CUE[a["kind"]] == "swoosh" else 0))
            f.append(f"[{k}:a]aformat=channel_layouts=stereo,volume=0.22,adelay={ms}:all=1,apad,atrim=duration={total}[s{k}]")
            tags.append(f"[s{k}]"); k += 1
    f.append(f"{''.join(tags)}amix=inputs={len(tags)}:normalize=0:duration=first,loudnorm=I=-14:TP=-1.5:LRA=9,aresample=48000,asetpts=N/SR/TB,apad,atrim=duration={total}[out]")
    run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex", ";".join(f), "-map", "[out]", "-t", total, "-c:a", "pcm_s16le", out])
