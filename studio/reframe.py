"""Cut the chosen parts out of the episode, then turn wide footage into a vertical picture."""
import subprocess
import cv2
import numpy as np
from .overlay import zoom_at
from .reel import STAGE
from .util import *

AW = 640           # width used for looking at the picture
STEP = 5           # look for faces every 5th frame


def cut(p, out):
    """Join the kept ranges into one 30 fps clip with matching sound."""
    m, src, v = p["meta"], p["meta"]["video_path"], p.get("speed", 1)
    cmd, f, tags = ["ffmpeg", "-v", "error", "-y"], [], ""
    crop = "crop={}:{}:{}:{},".format(*m["bars"]) if m.get("bars") else ""
    for i, (a, b) in enumerate(p["keeps"]):
        d = b - a
        n = round(d / v * FPS)
        cmd += ["-ss", f"{a:.4f}", "-t", f"{d + .5:.4f}", "-i", src]
        f.append(f"[{i}:v:0]setpts=(PTS-STARTPTS)/{v},fps={FPS},{crop}scale=trunc(iw/2)*2:trunc(ih/2)*2,setsar=1,format=yuv420p,"
                 f"tpad=stop_mode=clone:stop_duration=1,trim=end_frame={n},setpts=PTS-STARTPTS[v{i}]")
        f.append(f"[{i}:a:0]asetpts=PTS-STARTPTS,aresample=48000,{f"atempo={v}," if v != 1 else ""}aformat=channel_layouts=stereo,apad,atrim=duration={n / FPS:.6f},"
                 f"afade=t=in:d=0.012,afade=t=out:st={max(0, n / FPS - .012):.4f}:d=0.012[a{i}]")
        tags += f"[v{i}][a{i}]"
    f.append(f"{tags}concat=n={len(p['keeps'])}:v=1:a=1[v][a]")
    run(cmd + ["-filter_complex", ";".join(f), "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "veryfast",
               "-crf", 14, "-c:a", "pcm_s16le", out])


def frames(path, w, h, vf=""):
    q = subprocess.Popen(["ffmpeg", "-v", "fatal", "-i", str(path), "-vf", f"{vf}scale={w}:{h}", "-f", "rawvideo",
                          "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE)
    n = w * h * 3
    try:
        while len(buf := q.stdout.read(n)) == n:
            yield np.frombuffer(buf, np.uint8).reshape(h, w, 3)
    finally:
        q.stdout.close(); q.kill(); q.wait()


class Faces:
    def __init__(self, w, h):
        m = ROOT / "models/yunet.onnx"
        self.net = cv2.FaceDetectorYN.create(str(m), "", (w, h), .7) if m.exists() else None
        if not self.net:
            warn("Using the basic face finder. Run ./setup.sh for the better one.")
            self.haar = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")

    def __call__(self, img):
        if self.net:
            r = self.net.detect(img)[1]
            return [] if r is None else [tuple(map(float, x[:4])) for x in r if x[2] > img.shape[1] * .03]
        g = cv2.equalizeHist(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY))
        return [tuple(map(float, x)) for x in self.haar.detectMultiScale(g, 1.08, 6, minSize=(48, 48))]


def look(path, w, h):
    """One pass over the clip: camera changes, faces, and small grey frames to measure mouth movement."""
    ah = round(AW * h / w / 2) * 2
    find, grey, faces, cuts, last = Faces(AW, ah), [], {}, [0], None
    for i, img in enumerate(frames(path, AW, ah)):
        g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        s = cv2.resize(img, (64, 36), interpolation=cv2.INTER_AREA).astype(np.int16)
        if last is not None and np.abs(s - last).mean() > 22 and i - cuts[-1] > 4:
            cuts.append(i)
        last = s
        if i % STEP == 0 or i == cuts[-1]:
            faces[i] = find(img)
        grey.append(g)
    return grey, faces, cuts, ah


def people(faces, f0, f1):
    """Group face sightings in one shot into people, left to right. Brief false sightings are dropped."""
    groups, looks = [], [i for i in faces if f0 <= i < f1]
    for i in looks:
        for b in faces[i]:
            cx = b[0] + b[2] / 2
            g = next((g for g in groups if abs(np.median([x[0] + x[2] / 2 for x in g]) - cx) < max(b[2], g[-1][2]) * .9), None)
            g.append(b) if g else groups.append([b])
    keep = [np.median(g, axis=0) for g in groups if len(g) >= max(1, .3 * len(looks))]
    if keep:
        big = max(b[2] for b in keep)
        keep = [b for b in keep if b[2] > big * .45]        # ignore people far in the background
    return sorted(keep, key=lambda b: b[0])


def talking(grey, box, f0, f1):
    x, y, w, h = box
    x0, x1, y0, y1 = int(max(0, x + w * .15)), int(x + w * .85), int(y + h * .55), int(y + h * 1.05)
    e = [0.0]
    for i in range(f0 + 1, f1):
        a, b = grey[i][y0:y1, x0:x1], grey[i - 1][y0:y1, x0:x1]
        e.append(float(cv2.absdiff(a, b).mean()) if a.size else 0.0)
    return np.array(e)


def follow(grey, ppl, f0, f1):
    """Who is speaking, by mouth movement. Holds each choice so a quick 'yeah' doesn't move the camera."""
    n = f1 - f0
    k = np.ones(25) / 25
    e = np.stack([np.convolve(v / (np.median(v) + .3), k, "same")[:n] if n >= 25 else np.full(n, v.mean())
                  for v in (talking(grey, b, f0, f1) for b in ppl)])
    who, cur, start, out = e.argmax(0), int(e[:, :min(n, 30)].mean(1).argmax()), 0, []
    i = 0
    while i < n:
        j = min(n, i + 40)
        if who[i] != cur and (who[i:j] != cur).mean() > .8 and i - start >= 40 and n - i >= 30:
            out.append((f0 + start, f0 + i, cur))
            start, cur = i, int(np.bincount(who[i:j]).argmax())
        i += 1
    return out + [(f0 + start, f1, cur)]


def glide(faces, box, f0, f1, cw):
    """Camera centre for every frame of a span: still while the face is near the middle, easing after it when it leaves."""
    seen = [(i, min((b[0] + b[2] / 2 for b in faces[i]), key=lambda c: abs(c - box[0] - box[2] / 2)))
            for i in sorted(faces) if f0 <= i < f1 and faces[i]]
    seen = [(i, c) for i, c in seen if abs(c - box[0] - box[2] / 2) < cw * .8]
    if len(seen) < 3:
        return None
    xs = np.array([c for _, c in seen])
    xs = np.array([np.median(xs[max(0, i - 2):i + 3]) for i in range(len(xs))])
    path = np.interp(np.arange(f0, f1), [i for i, _ in seen], xs)
    cam, out = path[:15].mean(), []
    for c in path:
        cam += max(0, abs(c - cam) - cw * .07) * np.sign(c - cam)
        out.append(cam)
    r = min(24, (f1 - f0) // 2)
    k = np.hanning(2 * r + 3)[1:-1]
    return np.convolve(np.pad(out, r, "edge"), k / k.sum(), "valid")[:f1 - f0]


def spans(path, w, h, layout, fw=W, fh=H):
    """List of {f0, f1, mode, boxes}: how to frame every stretch of the reel. Boxes are in source pixels."""
    grey, faces, cuts, _ = look(path, w, h)
    n, k, out, prev = len(grey), w / AW, [], None
    for f0, f1 in zip(cuts, cuts[1:] + [n]):
        ppl = people(faces, f0, f1)
        up = [[float(v * k) for v in b] for b in ppl]
        if w / h <= fw / fh * 1.03:
            out.append({"f0": f0, "f1": f1, "mode": "whole", "boxes": up})
        elif layout == "fit" or (not ppl and layout != "follow" and prev is None):
            out.append({"f0": f0, "f1": f1, "mode": "fit", "boxes": up})
        elif not ppl:
            # no face: a slide or a turned head. A short stretch keeps the last framing; a long one shows everything
            hold = prev is not None and f1 - f0 < 45
            out.append({"f0": f0, "f1": f1, "mode": "follow" if hold or layout == "follow" else "fit", "boxes": [prev] if prev and hold else []})
        elif len(ppl) >= 2 and layout == "split":
            two = sorted(sorted(up, key=lambda b: -b[2])[:2], key=lambda b: b[0])
            out.append({"f0": f0, "f1": f1, "mode": "split", "boxes": two})
        elif len(ppl) >= 2:
            out += [{"f0": a, "f1": b, "mode": "follow", "boxes": [up[i]]} for a, b, i in follow(grey, ppl, f0, f1)]
        else:
            out.append({"f0": f0, "f1": f1, "mode": "follow", "boxes": up})
        if out[-1]["mode"] == "follow" and out[-1]["boxes"]:
            prev = out[-1]["boxes"][0]
    for s in out:
        if s["mode"] == "follow" and s["boxes"]:
            g = glide(faces, [v / k for v in s["boxes"][0]], s["f0"], s["f1"], min(w, h * fw / fh) / k)
            s["path"] = None if g is None else g * k
    return out


def window(box, w, h, ar, zoom=1.0):
    """The part of the source to show: aspect ratio ar, centred on the face, inside the picture."""
    ch = h / zoom
    cw = ch * ar
    if cw > w:
        cw, ch = w, w / ar
    cx = box[0] + box[2] / 2 if box else w / 2
    cy = box[1] + box[3] * .9 if box else h / 2
    return min(max(0, cx - cw / 2), w - cw), min(max(0, cy - ch / 2), h - ch), cw, ch


def logo_box(p, w, h):
    """Where the logo that is already in the episode sits, as (left, top, right, bottom) in the cut clip. None if there is none."""
    v = p["spec"].get("video_logo", p["brand"].get("video_logo"))
    if not v:
        return None
    try:
        x0, y0, x1, y1 = (float(v[k]) / 100 for k in ("left", "top", "right", "bottom"))
    except (KeyError, TypeError, ValueError):
        fail("video_logo: needs left, top, right and bottom, in % of the picture.")
    m = p["meta"]
    bw, bh, bx, by = m.get("bars") or [m["width"], m["height"], 0, 0]
    kx, ky = w / bw, h / bh
    return (x0 * m["width"] - bx) * kx, (y0 * m["height"] - by) * ky, (x1 * m["width"] - bx) * kx, (y1 * m["height"] - by) * ky


def avoid(s, w, h, ar, mark):
    """Limit where a speaker's crop may go, so it doesn't slice the episode's own logo. Zooms in slightly if that is needed."""
    path = s.get("path")
    box = s["boxes"][0]
    cs = [box[0] + box[2] / 2] if path is None else [float(np.percentile(path, q)) for q in (5, 50, 95)]
    l, top, r, bottom = mark
    for zoom in (1, 1.1, 1.2, 1.3):
        _, y, cw, ch = window(box, w, h, ar, zoom)
        left = [min(max(0, c - cw / 2), w - cw) for c in cs]
        if bottom <= y or top >= y + ch or all(x >= r or x + cw <= l or (x <= l and x + cw >= r and zoom == 1) for x in left):
            s["zoom"] = zoom
            return
        fits = []
        for whole, lo, hi in ((0, r, w - cw), (0, 0, l - cw), (1, max(0, r - cw), min(l, w - cw))):
            if 0 <= lo <= hi:
                at = [(c - min(max(x, lo), hi)) / cw for c, x in zip(cs, left)]
                if min(at) >= .25 and max(at) <= .75:       # the speaker must stay well inside the picture
                    fits.append((whole, max(abs(v - .5) for v in at), lo, hi))
        if fits:
            s["zoom"], s["limit"] = zoom, min(fits)[2:]
            return


def views(s, w, h, W=W, H=H):
    """[(source window, output rectangle)] for one span."""
    if s["mode"] == "whole":
        return [(window(None, w, h, W / H), (0, 0, W, H))]
    if s["mode"] == "split" and W > H:                         # a wide frame puts two people side by side
        return [(window(b, w, h, W / 2 / H, min(2.2, max(1, h / (b[3] * 3.2)))), (i * W // 2, 0, W // 2, H)) for i, b in enumerate(s["boxes"])]
    if s["mode"] == "split":
        out = []
        for i, b in enumerate(s["boxes"]):
            zoom = min(2.2, max(1, h / (b[3] * 3.2)))
            out.append((window(b, w, h, W / (H / 2), zoom), (0, i * H // 2, W, H // 2)))
        return out
    if s["mode"] == "follow":
        x, y, cw, ch = window(s["boxes"][0] if s["boxes"] else None, w, h, W / H, s.get("zoom", 1))
        lo, hi = s.get("limit", (0, w - cw))
        return [((min(max(x, lo), hi), y, cw, ch), (0, 0, W, H))]
    k = min(W / w, H / h)
    ww, hh = round(w * k), round(h * k)
    return [((0, 0, w, h), ((W - ww) // 2, max(0, (H - hh) // 2 - (120 if H > 1.5 * W else 0)), ww, hh))]


def faces_out(s, w, h, frame):
    """Face rectangles in reel pixels, so graphics can stay off them."""
    out = []
    fx, fy, fw, fh = frame
    vs = views(s, w, h, fw, fh)
    for i, b in enumerate(s["boxes"]):
        (x, y, cw, ch), (ox, oy, ow, oh) = vs[i if s["mode"] == "split" else 0]
        k = ow / cw
        out.append([fx + ox + (b[0] - x) * k, fy + oy + (b[1] - y) * k, b[2] * k, b[3] * k])
    return out


def closer(view, box, z):
    """Zoom a window in by z. The face stays exactly where it is on screen."""
    x, y, cw, ch = view
    cx, cy = (box[0] + box[2] / 2, box[1] + box[3] / 2) if box else (x + cw / 2, y + ch / 2)
    k = 1 - 1 / z
    return x + (min(max(cx, x), x + cw) - x) * k, y + (min(max(cy, y), y + ch) - y) * k, cw / z, ch / z


def draw(img, s, w, h, push, f=0, W=W, H=H, near=1.0):
    if s["mode"] == "fit":
        small = cv2.resize(img, (max(8, W // 20), max(8, H // 20)), interpolation=cv2.INTER_AREA)
        canvas = (cv2.resize(cv2.GaussianBlur(small, (0, 0), 5), (W, H), interpolation=cv2.INTER_CUBIC) * .45).astype(np.uint8)
    else:
        canvas = np.empty((H, W, 3), np.uint8)
    for i, ((x, y, cw, ch), (ox, oy, ow, oh)) in enumerate(views(s, w, h, W, H)):
        box = s["boxes"][i if s["mode"] == "split" else 0] if s["boxes"] else None
        if s["mode"] == "follow":                             # a slow push-in keeps a still shot alive
            z = 1 + .035 * push
            if s.get("path") is not None:
                lo, hi = s.get("limit", (0, w - cw))
                mid = float(s["path"][min(f, len(s["path"]) - 1)])
                x = min(max(lo, mid - cw / 2), hi)
                box = [mid - box[2] / 2, *box[1:]] if box else None
            x, y, cw, ch = x + cw * (1 - 1 / z) / 2, y + ch * (1 - 1 / z) * .4, cw / z, ch / z
        if near > 1:
            x, y, cw, ch = closer((x, y, cw, ch), box, near)
        m = np.float32([[ow / cw, 0, -x * ow / cw], [0, oh / ch, -y * oh / ch]])
        big = cw > ow * 1.3
        part = cv2.resize(img[int(y):int(y + ch), int(x):int(x + cw)], (ow, oh), interpolation=cv2.INTER_AREA) if big else \
            cv2.warpAffine(img, m, (ow, oh), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        canvas[oy:oy + oh, ox:ox + ow] = part
    if s["mode"] == "split":
        if W > H:
            canvas[:, W // 2 - 3:W // 2 + 3] = (18, 18, 18)
        else:
            canvas[H // 2 - 3:H // 2 + 3] = (18, 18, 18)
    return canvas


def soften(pic, k):
    """Blur and darken the speaker so that what is in front stands out. k goes from 0 (sharp) to 1."""
    h, w = pic.shape[:2]
    small = cv2.GaussianBlur(cv2.resize(pic, (w // 8, h // 8), interpolation=cv2.INTER_AREA), (0, 0), 3)
    return cv2.addWeighted(pic, 1 - k, cv2.resize(small, (w, h), interpolation=cv2.INTER_CUBIC), .8 * k, 0)


def panel_logo(p):
    """When the brand has a logo animation, play it in the top panel while the speaker is on screen."""
    name = (p["brand"].get("panel") or {}).get("logo_video")
    p["logo_times"] = []
    if not name:
        return []
    v = inside(ROOT / "brand", name)
    if not v.is_file():
        fail(f"The logo animation {name} is not in brand/.")
    d, t, out = min(12, probe(v)["duration"]), 0, []
    busy = [(a["t"], a["end"]) for a in p["anims"] if a["kind"] in STAGE]
    while t + d < p["speech"]:
        hit = [b for a, b in busy if a < t + d and b > t]
        if hit and out:                                        # the opening one always plays
            t = max(hit) + .3
            continue
        vf = f"fps={FPS},scale={W}:{BAND[1]}:force_original_aspect_ratio=increase,crop={W}:{BAND[1]},"
        f0, f1 = round(t * FPS), round((t + d) * FPS)
        out.append((f0, f1, frames(v, W, BAND[1], vf)))
        p["logo_times"].append(((f0 - .5) / FPS, (f1 - .5) / FPS))  # half a frame early, so the still logo swaps on exactly the same frame
        t += d + 14
    return out


def base(p, src, out):
    """Write the vertical picture: framing, plus real footage where the recipe asks for it."""
    i = probe(src)
    w, h = i["width"], i["height"]
    frame = fx, fy, fw, fh = frame_of(p["spec"])
    boxed = fh < H                                              # the video has a frame around it
    logo = panel_logo(p) if p["spec"].get("style") == "panel" else []
    sp = spans(src, w, h, p["spec"].get("layout", "auto"), fw, fh)
    mark = logo_box(p, w, h)
    for s in sp if mark else []:
        if s["mode"] == "follow" and s["boxes"]:
            avoid(s, w, h, fw / fh, mark)
    total = round(p["total"] * FPS)
    zooms = [(a["t"], a["end"], a["to"], a["speed"]) for a in p["anims"] if a["kind"] == "zoom"]
    blurs = [(a["t"], a["end"]) for a in p["anims"] if a.get("blur")]
    for s in sp:
        s["zooms"], s["blurs"] = zooms, blurs
    soft = max([z[2] * r[2] / v[2] for z in zooms for s in sp if s["f0"] / FPS < z[1] and s["f1"] / FPS > z[0] for v, r in views(s, w, h, fw, fh)] or [0])
    if soft > 2.6:
        warn(f"The zoom stretches the picture to {soft:.1f} times its real size, so it will look soft. Use a smaller to:, or the panel style.")
    clips = []
    for a in (x for x in p["anims"] if x["kind"] == "clip"):
        # 'window' keeps the speaker on screen; 'full' covers the picture while the voice carries on
        size = (fw, fh) if boxed or a.get("show", "full") == "full" else (880, 495)
        vf = f"trim=start={float(a.get('start', 0))},setpts=PTS-STARTPTS,fps={FPS},scale={size[0]}:{size[1]}:force_original_aspect_ratio=increase,crop={size[0]}:{size[1]},"
        clips.append((round(a["t"] * FPS), round(a["end"] * FPS), size, frames(a["path"], *size, vf), a))
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS),
                            "-i", "-", "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast",
                            "-crf", "13", "-g", "15", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                            "-movflags", "+faststart", str(out)], stdin=subprocess.PIPE)
    n = j = 0
    img = pic = None
    for img in frames(src, w, h):
        while j + 1 < len(sp) and n >= sp[j]["f1"]:
            j += 1
        s = sp[j]
        pic = draw(img, s, w, h, (n - s["f0"]) / max(90, s["f1"] - s["f0"]), n - s["f0"], fw, fh, zoom_at(n / FPS, zooms))
        k = max([min(1, (n / FPS - a) / .25, (b - n / FPS) / .25) for a, b in blurs] or [0])
        if k > 0:
            pic = soften(pic, k)
        for f0, f1, size, it, a in clips:
            if f0 <= n < f1:
                c = next(it, None)
                if c is None:
                    c = a.get("_last")
                a["_last"] = c
                if c is not None and size == (fw, fh):
                    pic = c
                elif c is not None:
                    y = a["y"] = a.get("y") or 875
                    pic[y - 6:y + size[1] + 6, 94:94 + size[0] + 12] = 255
                    pic[y:y + size[1], 100:100 + size[0]] = c
        if boxed:
            full = np.zeros((H, W, 3), np.uint8)
            full[fy:fy + fh, fx:fx + fw] = pic
            for f0, f1, it in logo:
                if f0 <= n < f1 and (c := next(it, None)) is not None:
                    full[:fy] = c
            pic = full
        enc.stdin.write(np.ascontiguousarray(pic).tobytes())
        n += 1
    while pic is not None and n < total:
        enc.stdin.write(np.ascontiguousarray(pic).tobytes()); n += 1
    enc.stdin.close()
    if enc.wait() or not n:
        fail("Could not write the vertical picture.")
    for a in p["anims"]:
        a.pop("_last", None)
    for s in sp:
        s["faces"] = faces_out(s, w, h, frame)
    return sp
