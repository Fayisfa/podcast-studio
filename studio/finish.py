"""Clean up a finished episode: keep the final reels, move everything else to the Trash."""
import contextlib, fcntl, filecmp, hashlib, re, shutil
from pathlib import Path
from .prepare import EXT
from .util import *

OURS = {"reel.yaml", "scenes", "versions", "preview.mp4", "preview.jpg", "preview.json", "cover.jpg", "captions.srt"}


def files(p):
    """Every real file in p (or p itself), without the hidden ones macOS adds."""
    return [f for f in ([p] if not p.is_dir() else sorted(p.rglob("*"))) if (f.is_file() or f.is_symlink()) and f.name not in (".DS_Store", "busy.lock")]


def size(paths):
    return sum(f.lstat().st_size for p in paths for f in files(p))


def mb(n):
    return f"{n / 1e9:.1f} GB" if n >= 1e9 else f"{max(n, 1e5) / 1e6:.{0 if n >= 1e7 else 1}f} MB"


def show(p):
    return str(p.relative_to(ROOT)) + ("/" if p.is_dir() else "")


def find_episode(ref):
    """The episode's short name and its video. Exact names only: a near match is not good enough when removing things."""
    name = ref.strip().rstrip("/").removeprefix("originals/").removeprefix("reels/")
    key = slug(Path(name).stem if Path(name).suffix.lower() in EXT else name)
    if key == "animated" or name.startswith("animated/"):
        fail("reels/animated holds the reels made from scripts with /animate. It is not an episode, so nothing was moved.")
    videos = [p for p in sorted((ROOT / "originals").rglob("*")) if p.suffix.lower() in EXT]
    mine = [p for p in videos if slug(p.stem) == key]
    if len(mine) > 1:
        fail("These videos share a name, so their reels can't be told apart. Rename one first:\n  " + "\n  ".join(show(p) for p in mine))
    if not mine and not (ROOT / "reels" / key).is_dir() and not works(key):
        have = sorted({slug(p.stem) for p in videos} | {d.name for d in (ROOT / "reels").glob("*") if d.is_dir() and d.name != "animated"})
        fail(f"There is no episode called '{ref}'. Episodes:\n  " + ("\n  ".join(have) or "(none)"))
    return key, mine[0] if mine else None


def works(key):
    return [d for d in sorted((ROOT / "work").glob("*")) if d.is_dir() and re.fullmatch(re.escape(key) + r"-[0-9a-f]{8}", d.name)]


def look(ref):
    """What would be kept and removed. Changes nothing."""
    key, video = find_episode(ref)
    base = ROOT / "reels" / key
    e = {"key": key, "video": video, "keep": [], "unfinished": [], "changed": [], "extra": [], "outside": set()}
    for d in sorted(x for x in base.glob("*") if x.is_dir()) if base.is_dir() else []:
        final = d / f"{key}_{d.name}_1080x1920.mp4"
        e["extra"] += [x for x in sorted(d.iterdir()) if x.name not in OURS | {final.name, ".DS_Store"}]
        recipe = d / "reel.yaml"
        if recipe.exists():
            src = Path(str(load_yaml(recipe).get("video") or ""))
            if src.is_file() and not src.resolve().is_relative_to((ROOT / "originals").resolve()):
                e["outside"].add(src)
        if not final.is_file():
            e["unfinished"].append(d)
            continue
        try:
            ok = probe(final)
            ok = ok["video"] and ok["duration"] > 0
        except (StudioError, KeyError, ValueError):
            ok = False
        if not ok:
            fail(f"{show(final)} is damaged or incomplete. Make that final again first.")
        parts = [recipe, d / "preview.mp4"] + files(d / "scenes")
        if any(p.exists() and p.stat().st_mtime > final.stat().st_mtime for p in parts):
            e["changed"].append(d)
        e["keep"].append((d, [p for p in (final, d / "cover.jpg", d / "captions.srt") if p.is_file()]))
    if base.is_dir():
        e["extra"] += [x for x in sorted(base.iterdir()) if not x.is_dir() and x.name != ".DS_Store"]
    if video:
        for r in (ROOT / "reels").glob("*/*/reel.yaml"):
            if r.parent.parent != base and Path(str(load_yaml(r).get("video") or "")).resolve() == video.resolve():
                fail(f"{show(r.parent)} belongs to another episode but uses this video. Finish or remove that reel first.")
    # the video goes last, so that a problem on the way never costs the original
    e["remove"] = works(key) + ([base] if base.is_dir() else []) + ([video] if video else [])
    h = hashlib.sha1()
    for p in e["remove"]:
        for f in files(p):
            st = f.lstat(); h.update(f"{f}|{st.st_size}|{st.st_mtime_ns}\n".encode())
    e["code"] = h.hexdigest()[:6]
    return e


def describe(e):
    out = [f"Episode {e['key']}", "", f"KEEP, in finished/{e['key']}/:"]
    for d, fs in e["keep"]:
        out.append(f"  {d.name}  ({mb(size(fs))}: {', '.join({'.mp4': 'video', '.jpg': 'cover', '.srt': 'subtitles'}[f.suffix] for f in fs)})")
    if not e["keep"]:
        out.append("  nothing: this episode has no final reels")
    out += ["", "MOVE TO THE TRASH:"]
    kept = [f for _, fs in e["keep"] for f in fs]
    for p in e["remove"]:
        what = "original episode video" if p == e["video"] else "transcript and temporary files" if p.parent.name == "work" else "previews, versions, scenes and settings"
        out.append(f"  {show(p)}  ({mb(size([p]) - (size(kept) if p.parent.name == 'reels' else 0))}: {what})")
    out.append(f"  Frees about {mb(size(e['remove']) - size(kept))}, once you empty the Trash.")
    if e["unfinished"]:
        out += ["", "WARNING, no final version, so these reels would be lost:"] + [f"  {d.name}" for d in e["unfinished"]]
    if e["changed"]:
        out += ["", "WARNING, changed after the final was made, so the final may be out of date:"] + [f"  {d.name}" for d in e["changed"]]
    if e["extra"]:
        out += ["", "WARNING, files the studio did not make, which would go too:"] + [f"  {show(x)}" for x in e["extra"]]
    if e["video"] and e["video"].is_symlink():
        e["outside"].add(e["video"].resolve())
    if e["outside"]:
        out += ["", "Not touched, because it is outside originals/:"] + [f"  {x}" for x in sorted(e["outside"])]
    return "\n".join(out)


def trash_tool():
    for cmd in (["/usr/bin/trash", "-s"], ["gio", "trash"]):
        if shutil.which(cmd[0]):
            return cmd
    fail("This computer has no Trash command (it needs macOS 15 or newer). Nothing was changed.")


def to_trash(p, tool):
    top = next((ROOT / n for n in ("originals", "reels", "work") if p.parent.resolve().is_relative_to((ROOT / n).resolve())), None)
    if not top or p == top:
        fail(f"{p} is not part of an episode, so it was left alone.")
    run([*tool, p])
    if p.exists() or p.is_symlink():
        fail(f"{show(p)} could not be moved to the Trash.")


def save_finals(e):
    """Copy the finals, compare every byte, and only then give them their real names."""
    out = ROOT / "finished" / e["key"]
    copies, saved = [], []
    try:
        for d, fs in e["keep"]:
            out.mkdir(parents=True, exist_ok=True)
            stem, n = f"{e['key']}_{d.name}", 1
            there = lambda: [out / f"{name}{f.suffix}" for f in fs if (out / f"{name}{f.suffix}").exists()]
            same = lambda: len(there()) == len(fs) and all(filecmp.cmp(f, out / f"{name}{f.suffix}", shallow=False) for f in fs)
            name = stem
            while there() and not same():                    # never write over an earlier finished reel
                n += 1
                name = f"{stem}-{n}"
            saved += [out / f"{name}{f.suffix}" for f in fs]
            if there():
                continue                                     # saved already, by a clean-up that stopped halfway
            for f in fs:
                tmp, dst = out / f".{name}{f.suffix}.part", out / f"{name}{f.suffix}"
                copies.append((tmp, dst))
                shutil.copy2(f, tmp)
                if not filecmp.cmp(f, tmp, shallow=False):
                    fail(f"{f.name} did not copy correctly. Nothing was removed.")
        for tmp, dst in copies:
            tmp.rename(dst)
    except OSError as x:
        fail(f"The final reels could not be saved ({x.strerror}). Nothing was removed.")
    finally:
        for tmp, _ in copies:
            tmp.unlink(missing_ok=True)
    return saved


def finish(ref, code=None, drop=False):
    e = look(ref)
    if not e["remove"]:
        fail(f"There is nothing left to clean up for {e['key']}.")
    if not code:
        print(describe(e))
        print(f"\nNothing has been changed. After a clear yes:\n  ./bin/studio finish {e['key']} --yes {e['code']}" + (" --drop-unfinished" if e["unfinished"] else ""))
        return
    if code != e["code"]:
        fail("Something in this episode changed since the list was shown. Look at the list again first. Nothing was removed.")
    if e["unfinished"] and not drop:
        fail(f"No final version yet: {', '.join(d.name for d in e['unfinished'])}. Make the finals first, or add --drop-unfinished to lose them. Nothing was removed.")
    tool = trash_tool()
    with contextlib.ExitStack() as held:
        for w in works(e["key"]):
            f = held.enter_context(open(w / "busy.lock", "a"))
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                fail("Another session is reading this episode. Try again when it is done. Nothing was removed.")
        saved, freed = save_finals(e), size(e["remove"]) - size([f for _, fs in e["keep"] for f in fs])
        for i, p in enumerate(e["remove"]):
            try:
                to_trash(p, tool)
            except StudioError as x:
                left = "\n  ".join(show(q) for q in e["remove"][i:])
                fail(f"{x}\nThe final reels are safe in finished/{e['key']}/. Still in place:\n  {left}")
    print(f"Done. {len(e['keep'])} final reel{'' if len(e['keep']) == 1 else 's'} kept" + (f" in finished/{e['key']}/:" if saved else "."))
    for p in saved:
        print(f"  {p.name}")
    print(f"The rest is in the Trash. Empty it to free about {mb(freed)}.")
