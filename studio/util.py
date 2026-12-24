"""Small helpers shared by every step."""
import json, re, subprocess, sys
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parent.parent
W, H, FPS = 1080, 1920, 30
# style -> where the video sits: x, y, width, height
FRAMES = {"full": (0, 0, W, H), "panel": (0, 450, 1080, 800), "square": (0, 384, 1080, 1152)}
BAND = FRAMES["panel"]


def frame_of(spec):
    return FRAMES[spec.get("style") or "full"]


class StudioError(Exception):
    """A problem the user can fix. Printed without a traceback."""


def fail(msg):
    raise StudioError(msg)


def warn(msg):
    print(f"NOTE: {msg}", file=sys.stderr)


def run(cmd, **kw):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, **kw)
    if r.returncode:
        fail(f"{Path(str(cmd[0])).name} failed:\n{(r.stderr or r.stdout)[-1500:]}")
    return r


def parse_time(s):
    """'90' = seconds, '1:30' = 1 min 30 s, '1:30:00' = 1 h 30 min."""
    if isinstance(s, (int, float)):
        return float(s)
    p = str(s).strip().split(":")
    if not 1 <= len(p) <= 3 or not all(re.fullmatch(r"\d+(\.\d+)?", x) for x in p):
        fail(f"'{s}' is not a time. Use 12:30 (minutes:seconds) or 1:02:30 (hours:minutes:seconds).")
    v = [float(x) for x in p]
    if any(x >= 60 for x in v[1:]):
        fail(f"'{s}' is not a valid time: minutes and seconds must be below 60.")
    return sum(x * 60 ** i for i, x in enumerate(reversed(v)))


def parse_range(s):
    p = re.split(r"\s*(?:-|–|—|to)\s*", str(s).strip())
    if len(p) != 2:
        fail(f"'{s}' is not a time range. Example: 12:30-13:15")
    a, b = map(parse_time, p)
    if b <= a:
        fail(f"The end ({p[1]}) must be after the start ({p[0]}).")
    return a, b


def clock(t):
    t = max(0, t)
    h, m, s = int(t // 3600), int(t % 3600 // 60), t % 60
    return f"{h}:{m:02d}:{s:04.1f}" if h else f"{m}:{s:04.1f}"


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-") or "untitled"


def norm(w):
    return re.sub(r"[^\w%$€₹£.]+", "", w.lower()).strip(".")


def load_yaml(p):
    try:
        return yaml.safe_load(Path(p).read_text()) or {}
    except yaml.YAMLError as e:
        fail(f"{p} has a formatting mistake: {e}")


def save_yaml(p, d):
    Path(p).write_text(yaml.safe_dump(d, sort_keys=False, allow_unicode=True, width=100))


def load_json(p):
    return json.loads(Path(p).read_text())


def brand():
    p = ROOT / "brand/brand.yaml"
    return load_yaml(p if p.exists() else ROOT / "brand/starter/brand.yaml")


def inside(base, name):
    """A file under base; refuses paths that climb out of it."""
    p = (base / name).resolve()
    if not p.is_relative_to(base.resolve()):
        fail(f"'{name}' must be inside {base.relative_to(ROOT)}/")
    return p


def probe(path):
    d = json.loads(run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", path]).stdout)
    v = next((s for s in d["streams"] if s["codec_type"] == "video" and not s.get("disposition", {}).get("attached_pic")), None)
    au = [s for s in d["streams"] if s["codec_type"] == "audio"]
    info = {"duration": float(d["format"].get("duration", 0)), "audio_tracks": len(au), "video": bool(v)}
    if v:
        w, h = v["width"], v["height"]
        rot = next((abs(int(x.get("rotation", 0))) for x in v.get("side_data_list", []) if "rotation" in x), 0)
        if rot in (90, 270):
            w, h = h, w
        info |= {"width": w, "height": h, "fps": v.get("avg_frame_rate"),
                 "hdr": v.get("color_transfer") in ("smpte2084", "arib-std-b67")}
    return info
