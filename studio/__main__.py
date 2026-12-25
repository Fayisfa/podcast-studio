import argparse, shutil, sys
try:
    from . import animate, finish, make, reel
    from .prepare import EXT, find_video, prepare, sentences
    from .util import *
except ModuleNotFoundError as e:
    if (e.name or "").startswith("studio"):
        raise
    sys.exit(f"PROBLEM: this version needs a package that is not installed yet ({e.name}). This can happen after an update.\n"
             "Run this once, then try again:\n  ./setup.sh --no-models")


def doctor(_):
    ok = True
    def row(good, what, fix, need=True):
        nonlocal ok
        ok &= good or not need
        print(f"{'ok     ' if good else 'MISSING' if need else 'optional'}  {what}" + ("" if good else f"  -> {fix}"))
    for t in ("ffmpeg", "ffprobe", "whisper-cli", "node"):
        row(bool(shutil.which(t)), t, "run ./setup.sh")
    row((ROOT / "node_modules/.bin/hyperframes").exists(), "animation engine", "run ./setup.sh")
    row((ROOT / "models/ggml-large-v3-turbo.bin").exists(), "speech model (English)", "run ./setup.sh")
    row((ROOT / "models/ggml-large-v3.bin").exists(), "translation model (other languages to English)", "run ./setup.sh --translate", False)
    row((ROOT / "models/yunet.onnx").exists(), "face finder", "run ./setup.sh (a basic one is used until then)", False)
    for s in ("ghost-editor", "clipify"):
        row((ROOT / ".claude/skills" / s).exists(), f"public skill {s}", "run ./setup.sh", False)
    row((ROOT / "vendor/hyperframes/skills/faceless-explainer").exists(), "drawing guides for /animate", "run ./setup.sh", False)
    row(brand().get("name") != "My Podcast", "your own branding", "type /brand in Claude to add your name, logo and colours", False)
    free = shutil.disk_usage(ROOT).free / 1e9
    row(free > 10, f"disk space ({free:.0f} GB free)", "free up some space")
    print("\nReady." if ok else "\nNot ready yet.")
    return 0 if ok else 1


def transcript(a):
    _, tr, _ = prepare(a.video, a.translate)
    lo, hi = parse_range(a.range) if a.range else (0, 1e9)
    for s in sentences(tr["words"]):
        if s["b"] >= lo and s["a"] <= hi and (not a.find or a.find.lower() in s["text"].lower()):
            print(f"[{clock(s['a'])}-{clock(s['b'])}] {s['text']}")


def add_clip(a):
    from pathlib import Path
    src = Path(a.file).expanduser()
    if not src.is_file() or src.suffix.lower() not in EXT:
        fail(f"{a.file} is not a video file on this computer.")
    d = ROOT / "assets/clips"
    dst = d / f"{slug(src.stem)}{src.suffix.lower()}"
    if dst.exists() and dst.resolve() != src.resolve():
        fail(f"{dst.name} already exists in assets/clips/.")
    if dst.resolve() != src.resolve():
        shutil.copy(src, dst)
    c = load_yaml(d / "credits.yaml") if (d / "credits.yaml").exists() else {}
    c[dst.name] = {"source": a.source, "licence": a.licence, "shows": a.shows}
    save_yaml(d / "credits.yaml", c)
    print(f"Added {dst.name}")


def scripted(ref):
    d = reel.find_reel(ref)
    if not animate.is_animated(d):
        fail(f"{ref} is made from an episode. This command is only for reels made from a script.")
    return d


def main():
    ap = argparse.ArgumentParser(prog="studio", description="Turn podcast episodes into reels.")
    s = ap.add_subparsers(dest="cmd", required=True)
    s.add_parser("doctor", help="check that everything is installed").set_defaults(f=doctor)
    x = s.add_parser("prepare", help="read an episode (once)"); x.add_argument("video"); x.add_argument("--translate", action="store_true")
    x.set_defaults(f=lambda a: print(f"Ready: {clock(prepare(a.video, a.translate)[0]['duration'])} long."))
    x = s.add_parser("transcript", help="show what is said, with times"); x.add_argument("video"); x.add_argument("--range"); x.add_argument("--find")
    x.add_argument("--translate", action="store_true"); x.set_defaults(f=transcript)
    x = s.add_parser("new", help="start a reel"); x.add_argument("video"); x.add_argument("range", nargs="+"); x.add_argument("--name")
    x.add_argument("--type", default="mixed"); x.add_argument("--style", help="left out, the type decides"); x.add_argument("--exact", action="store_true", help="do not move to whole sentences")
    x.set_defaults(f=lambda a: reel.new(a.video, a.range, a.name, a.type, a.exact, a.style) and None)
    for n, fn, h in (("preview", make.preview, "quick low-resolution version"), ("final", make.final, "full quality, after the preview is approved")):
        x = s.add_parser(n, help=h); x.add_argument("reel"); x.set_defaults(f=lambda a, fn=fn: fn(reel.find_reel(a.reel)))
    x = s.add_parser("undo", help="go back to an earlier version"); x.add_argument("reel"); x.add_argument("version", nargs="?")
    x.set_defaults(f=lambda a: reel.restore(reel.find_reel(a.reel), a.version))
    x = s.add_parser("add-clip", help="add real footage"); x.add_argument("file"); x.add_argument("--source", required=True)
    x.add_argument("--licence", required=True); x.add_argument("--shows", required=True, help="what is in the clip"); x.set_defaults(f=add_clip)
    x = s.add_parser("finish", help="keep an episode's final reels, move the rest to the Trash"); x.add_argument("episode")
    x.add_argument("--yes", metavar="CODE", help="the code shown with the list, after the user says yes")
    x.add_argument("--drop-unfinished", action="store_true", help="also lose reels that have no final version")
    x.set_defaults(f=lambda a: finish.finish(a.episode, a.yes, a.drop_unfinished))
    y = s.add_parser("animate", help="a reel made only from a script").add_subparsers(dest="step", required=True)
    x = y.add_parser("new", help="start one from a text file"); x.add_argument("script"); x.add_argument("--name")
    x.add_argument("--look", required=True, choices=animate.LOOKS); x.add_argument("--language", default="en", choices=animate.LANGUAGES)
    x.add_argument("--voice", default="none", choices=animate.VOICES)
    x.set_defaults(f=lambda a: animate.new(a.script, a.name, a.look, a.language, a.voice) and None)
    x = y.add_parser("storyboard", help="one still picture per scene"); x.add_argument("reel"); x.set_defaults(f=lambda a: animate.storyboard(scripted(a.reel)))
    x = y.add_parser("voice", help="add a recording, or a folder with one file per line"); x.add_argument("reel"); x.add_argument("source")
    x.set_defaults(f=lambda a: animate.add_voice(scripted(a.reel), a.source))
    a = ap.parse_args()
    try:
        return a.f(a) or 0
    except StudioError as e:
        print(f"PROBLEM: {e}", file=sys.stderr)
        return 1


sys.exit(main())
