"""Photos, clips, type and the video writer. Every style is built from these."""
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

try:
    import pillow_heif
    pillow_heif.register_heif_opener()
except ImportError:
    pass

FPS = 30
FONTS = Path(__file__).resolve().parent.parent / "fonts"
VIDEO = {".mov", ".mp4", ".m4v", ".avi", ".mkv", ".webm", ".3gp"}
PHOTO = {".jpg", ".jpeg", ".png", ".heic", ".heif", ".webp", ".tif", ".tiff"}


def ffmpeg():
    found = shutil.which("ffmpeg")
    if found:
        return found
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def is_video(path):
    return Path(path).suffix.lower() in VIDEO


# ---------- photos -----------------------------------------------------------
def open_photo(path, limit=2600):
    im = Image.open(path)
    im.draft("RGB", (limit, limit))
    im = ImageOps.exif_transpose(im).convert("RGB")
    im.thumbnail((limit, limit), Image.LANCZOS)
    return im


def cover(im, w, h, focus=(0.5, 0.42)):
    """Fill a w x h box, keeping the focus point (0-1, 0-1) in view."""
    w, h = max(1, round(w)), max(1, round(h))
    s = max(w / im.width, h / im.height)
    bw, bh = min(im.width, w / s), min(im.height, h / s)              # the part of the picture that shows
    x = min(max(focus[0] * im.width - bw / 2, 0), im.width - bw)
    y = min(max(focus[1] * im.height - bh * 0.45, 0), im.height - bh)
    return im.resize((w, h), Image.LANCZOS, box=(x, y, x + bw, y + bh))


# ---------- clips ------------------------------------------------------------
_info = {}


def clip_info(path):
    """Length in seconds, and whether an iPhone saved it in HDR."""
    path = str(path)
    if path not in _info:
        log = subprocess.run([ffmpeg(), "-hide_banner", "-i", path], capture_output=True, text=True, errors="replace").stderr
        m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", log)
        secs = int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]) if m else 0
        _info[path] = dict(seconds=secs, hdr="arib-std-b67" in log, sound="Audio:" in log, ok="Video:" in log)
    return _info[path]


def hdr_to_normal(a):
    """iPhone HDR (HLG, wide colour) to ordinary video colour. `a` is 0-1."""
    lin = np.where(a <= 0.5, a * a / 3, (np.exp((a - 0.55991073) / 0.17883277) + 0.28466892) / 12)
    y = lin @ np.array([0.2627, 0.6780, 0.0593], np.float32)
    lin = lin * (np.maximum(y, 1e-6) ** 0.2)[..., None] * 3.6
    lin = lin @ np.array([[1.6605, -0.1246, -0.0182], [-0.5876, 1.1329, -0.1006], [-0.0728, -0.0083, 1.1187]], np.float32)
    lin = np.clip(lin, 0, None)
    lin = np.where(lin > 0.7, 0.7 + 0.3 * (1 - np.exp(-(lin - 0.7) / 0.3)), lin)  # roll bright skies off gently
    return np.clip(lin, 0, 1) ** (1 / 2.2)


class Clip:
    """Reads the frames it needs from a clip in one go, at the size you ask for. Holds the last frame if it runs out."""

    def __init__(self, path, w, h, start=0.0, focus=(0.5, 0.5), n=60):
        self.w, self.h = round(w), round(h)
        info = clip_info(path)
        if not info["ok"]:
            raise SystemExit(f"This clip can't be read, pick another: {path}")
        start = max(0, min(float(start), max(0, info["seconds"] - 0.3)))
        self.hdr = info["hdr"]
        fx, fy = focus
        crop = (f"crop='min(iw,ih*{self.w}/{self.h})':'min(ih,iw*{self.h}/{self.w})'"
                f":'min(max(iw*{fx}-ow/2,0),iw-ow)':'min(max(ih*{fy}-oh/2,0),ih-oh)'")
        scale = f"scale={self.w}:{self.h}:flags=lanczos" + (":in_color_matrix=bt2020" if self.hdr else "")
        self.tmp = tempfile.TemporaryFile()
        subprocess.run([ffmpeg(), "-v", "error", "-nostdin", "-ss", str(start), "-i", str(path), "-an", "-sn", "-dn", "-frames:v", str(n),
                        "-vf", f"fps={FPS},{crop},{scale},format={'rgb48le' if self.hdr else 'rgb24'}", "-f", "rawvideo", "-"], stdout=self.tmp, stderr=subprocess.DEVNULL)
        kind = np.dtype("<u2") if self.hdr else np.dtype(np.uint8)
        self.n = os.fstat(self.tmp.fileno()).st_size // (self.w * self.h * 3 * kind.itemsize)
        if not self.n:
            raise SystemExit(f"This clip gave no frames. Pick another one or an earlier start: {path}")
        self.all = np.memmap(self.tmp, kind, "r", shape=(self.n, self.h, self.w, 3))
        self.k, self.frame = -1, None

    def at(self, k):
        k = min(k, self.n - 1)
        if k != self.k:
            a = np.asarray(self.all[k])
            self.frame = (hdr_to_normal(a.astype(np.float32) / 65535) * 255).astype(np.uint8) if self.hdr else a
            self.k = k
        return self.frame

    def close(self):
        self.all = None
        self.tmp.close()


class Still:
    """A photo that behaves like a clip, with a very slow push in."""

    def __init__(self, path, w, h, focus=(0.5, 0.42), push=0.0006):
        self.w, self.h, self.push = round(w), round(h), push
        self.im = cover(open_photo(path), self.w * 1.04, self.h * 1.04, focus) if push else cover(open_photo(path), w, h, focus)
        self.flat = None if push else np.asarray(self.im)

    def at(self, k):
        if self.flat is not None:
            return self.flat
        g = 1 + self.push * k
        w, h = self.im.width / g, self.im.height / g
        x, y = (self.im.width - w) / 2, (self.im.height - h) / 2
        return np.asarray(self.im.resize((self.w, self.h), Image.BICUBIC, box=(x, y, x + w, y + h)))

    def close(self):
        pass


def shot(item, w, h, push=0.0006, n=60):
    """A photo or clip from the plan, ready to draw at w x h. n is how many frames of a clip are needed."""
    if is_video(item["file"]):
        return Clip(item["file"], w, h, item.get("start", 0), item.get("focus") or (0.5, 0.5), n)
    return Still(item["file"], w, h, item.get("focus") or (0.5, 0.42), push)


def still_of(item, limit=1600):
    """One picture of anything: the photo itself, or a frame from the clip."""
    if not is_video(item["file"]):
        return open_photo(item["file"], limit)
    info = clip_info(item["file"])
    raw = subprocess.run([ffmpeg(), "-v", "error", "-nostdin", "-ss", str(min(item.get("start", 0.5), max(0, info["seconds"] - 0.3))), "-i", str(item["file"]),
                          "-frames:v", "1", "-vf", f"scale='min({limit},iw)':-2", "-f", "image2pipe", "-c:v", "png", "-"], capture_output=True).stdout
    import io
    im = Image.open(io.BytesIO(raw)).convert("RGB")
    if info["hdr"]:
        im = Image.fromarray((hdr_to_normal(np.asarray(im).astype(np.float32) / 255) * 255).astype(np.uint8))
    return im


# ---------- type -------------------------------------------------------------
def font(name, size, weight=None):
    f = ImageFont.truetype(str(FONTS / f"{name}.ttf"), round(size))
    if weight:
        try:
            axes = f.get_variation_axes()
            f.set_variation_by_axes([weight if b"eight" in a["name"] else a["default"] for a in axes])
        except OSError:
            pass
    return f


def word(text, name, width=None, height=None, weight=None, track=0.0, bold=0, tall=1.0):
    """Text as a 0-1 mask with exact ink width (or height). Also returns where each letter starts."""
    f = font(name, 300, weight)
    im = Image.new("L", (int(300 * (len(text) + 3)), 700))
    d = ImageDraw.Draw(im)
    x, starts = 80, []
    for i, c in enumerate(text):
        starts.append(x)
        d.text((x, 150), c, font=f, fill=255, stroke_width=bold)
        x += f.getlength(text[i:i + 2]) - f.getlength(text[i + 1:i + 2]) + track * 300
    b = im.getbbox()
    k = width / (b[2] - b[0]) if width else height / (b[3] - b[1])
    m = im.crop(b).resize((max(1, round((b[2] - b[0]) * k)), max(1, round((b[3] - b[1]) * k * tall))), Image.LANCZOS)
    return np.asarray(m).astype(np.float32) / 255, [(s - b[0]) * k for s in starts]


def line(text, f, stroke=0, pad=30):
    """One line of text as a mask, padded so a soft shadow has room."""
    b = f.getbbox(text, stroke_width=stroke)
    asc, desc = f.getmetrics()
    im = Image.new("L", (round(b[2] - b[0]) + pad * 2, asc + desc + pad * 2))
    ImageDraw.Draw(im).text((pad - b[0], pad), text, font=f, fill=255, stroke_width=stroke)
    return np.asarray(im).astype(np.float32) / 255


def draw(frame, mask, cx, cy, colour=(255, 255, 255), alpha=1.0, shadow=0.0, blur=9):
    """Lay a mask on the frame, centred on cx, cy. Clips at the edges."""
    if alpha <= 0:
        return
    h, w = mask.shape
    x, y = round(cx - w / 2), round(cy - h / 2)
    H, W = frame.shape[:2]
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if x1 <= x0 or y1 <= y0:
        return
    if shadow:
        s = Image.fromarray((mask * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(blur))
        s = np.asarray(s).astype(np.float32)[y0 - y:y1 - y, x0 - x:x1 - x, None] / 255
        frame[y0:y1, x0:x1] *= 1 - s * shadow * alpha
    m = mask[y0 - y:y1 - y, x0 - x:x1 - x, None] * alpha
    frame[y0:y1, x0:x1] = frame[y0:y1, x0:x1] * (1 - m) + np.array(colour, np.float32) * m


def type_on(mask, starts, t, begin, per):
    """Letters fade in one after another."""
    g = np.zeros(mask.shape[1], np.float32)
    ends = list(starts[1:]) + [mask.shape[1]]
    for i, (a, b) in enumerate(zip(starts, ends)):
        g[max(0, round(a)):round(b)] = np.clip((t - begin - i * per) / 0.17, 0, 1)
    return mask * np.convolve(np.pad(g, 12, mode="edge"), np.ones(25) / 25, "valid")


# ---------- colour and movement ----------------------------------------------
LUMA = np.array([0.299, 0.587, 0.114], np.float32)


def look(a, colour=1.0, contrast=0.0, tint=(1, 1, 1), light=1.0):
    a = np.asarray(a).astype(np.float32) / 255
    grey = (a @ LUMA)[..., None]
    a = np.clip(grey + (a - grey) * colour, 0, 1)
    a = a * (1 - contrast) + a * a * (3 - 2 * a) * contrast
    return np.clip(a * np.array(tint, np.float32) * light, 0, 1) * 255


def ease(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * x * (x * (6 * x - 15) + 10)


def ease_out(x):
    return 1 - (1 - min(max(x, 0.0), 1.0)) ** 3


# ---------- writing the video ------------------------------------------------
class Writer:
    """Encodes two seconds at a time, then joins the pieces, so only one ffmpeg ever runs."""

    def __init__(self, out, w, h):
        self.out = Path(out)
        self.out.parent.mkdir(parents=True, exist_ok=True)
        self.w, self.h, self.buf, self.parts = w, h, [], []
        self.dir = tempfile.TemporaryDirectory(prefix="wrap-up-")

    def add(self, frame):
        self.buf.append(np.clip(frame, 0, 255).astype(np.uint8))
        if len(self.buf) == FPS * 2:
            self.flush()

    def flush(self):
        if not self.buf:
            return
        part = Path(self.dir.name) / f"{len(self.parts):04d}.mp4"
        r = subprocess.run([ffmpeg(), "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{self.w}x{self.h}", "-r", str(FPS), "-i", "-",
                            "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-bf", "0",
                            "-maxrate", "18M", "-bufsize", "36M", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", str(part)],
                           input=b"".join(f.tobytes() for f in self.buf), capture_output=True)
        if r.returncode:
            raise SystemExit("The video did not finish writing. Check there is free disk space and run it again.\n" + r.stderr.decode(errors="replace")[-400:])
        self.parts.append(part)
        self.buf = []

    def finish(self, audio=None, seconds=None):
        self.flush()
        names = Path(self.dir.name) / "list.txt"
        names.write_text("".join(f"file '{p.name}'\n" for p in self.parts))
        done = Path(self.dir.name) / "finished.mp4"
        cmd = [ffmpeg(), "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(names)]
        if audio:
            cmd += ["-i", str(audio), "-map", "0:v", "-map", "1:a:0", "-c:a", "aac", "-b:a", "256k", "-af", f"apad,afade=t=out:st={max(0, seconds - 0.6)}:d=0.6", "-t", str(seconds)]
        subprocess.run(cmd + ["-c:v", "copy", "-movflags", "+faststart", str(done)], check=True)
        with tempfile.TemporaryDirectory(prefix=".wrap-up-", dir=self.out.parent) as beside:       # copy next to it first, then swap in one step
            near = Path(beside) / "finished.mp4"
            shutil.copyfile(done, near)
            os.replace(near, self.out)
        self.dir.cleanup()
