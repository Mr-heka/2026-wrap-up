# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = [
#   "pillow>=11", "numpy>=2", "pillow-heif>=0.20", "imageio-ffmpeg>=0.6",
#   "pyobjc-framework-Vision>=11 ; sys_platform == 'darwin'",
#   "pyobjc-framework-Quartz>=11 ; sys_platform == 'darwin'",
# ]
# ///
"""Make a year wrap-up video from a plan.

  uv run recap.py styles                     list the videos
uv run recap.py guide                      the picture guide to show the user
  uv run recap.py check plan.json            say what is missing or wrong
  uv run recap.py sheet plan.json            a contact sheet of every picture in the plan
  uv run recap.py preview plan.json          twenty frames of the video in one picture
  uv run recap.py render plan.json           the video
"""
import argparse
import base64
import json
import re
import subprocess
import sys
import tempfile
import webbrowser
from datetime import date
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

import cutout
from media import cover, FPS, VIDEO, PHOTO, Writer, clip_info, ffmpeg, font, is_video, still_of
from styles import STYLES

SIZE = {"tall": (1080, 1920), "wide": (1920, 1080)}
LISTS = ("photos", "strips", "scenes", "calm", "pops")
SINGLES = ("opening", "you", "table")
WORDS = {"counter": ("title_word", "lines", "counter_text"), "wall": ("thanks",), "postcards": ("place_lead", "place"), "grid": ("tagline",), "fill": (), "frames": ("frames_text",),
         "months": ("goodbye",), "everyday": (), "credits": ("film_title", "credits"), "scrapbook": ("scrap_title",)}
NEEDS = {"counter": ("photos", "opening"), "wall": ("photos", "you"), "postcards": ("you", "strips", "scenes", "calm", "place")}


def load(path):
    path = Path(path).expanduser().resolve()
    if not path.is_file():
        raise SystemExit(f"No plan at {path}. Make one with: uv run find.py draft --style counter")
    try:
        p = json.loads(path.read_text())
    except ValueError as e:
        raise SystemExit(f"The plan is not valid JSON: {e}")
    style = p.get("style")
    if style not in STYLES:
        raise SystemExit(f"Pick a style from: {', '.join(STYLES)}")
    p.setdefault("year", 2026)
    y = p["year"]
    for k, v in dict(title_word="MOMENT", lines=["The best one", "Yet..."], counter_text=f"Thank you {y}", thanks="THANK YOU", tagline="from my camera roll",
                     frames_text=[str(y), "in frames"], place_lead="moving postcards from", goodbye=f"see you in {y + 1}", film_title=f"The end of {y}", scrap_title=str(y),
                     credits=[["Starring", "Me"], ["Thank you for watching", f"See you in {y + 1}"]]).items():
        p.setdefault(k, v)
    p.setdefault("shape", STYLES[style][1][0])

    def fix(i):
        i = {"file": i} if isinstance(i, str) else dict(i)
        i["file"] = str((path.parent / Path(i["file"]).expanduser()).resolve())
        return i
    for k in LISTS:
        p[k] = [fix(i) for i in p.get(k, [])]
    for k in SINGLES:
        if p.get(k):
            p[k] = fix(p[k])
    p["_dir"] = path.parent
    p["_out"] = (path.parent / Path(p.get("out") or f"{style}-{y}-{p['shape']}.mp4").expanduser()).resolve()
    return p


def everything(p):
    for k in SINGLES:
        if p.get(k):
            yield k, p[k]
    for k in LISTS:
        for i, item in enumerate(p[k]):
            yield f"{k} {i + 1}", item


def check(p):
    stop, note = [], []
    _, shapes, want, least, _ = STYLES[p["style"]]
    for k in NEEDS.get(p["style"], ("photos",)):
        if not p.get(k):
            stop.append(f"'{k}' is empty")
    if p["style"] != "postcards" and len(p["photos"]) < least:
        stop.append(f"needs at least {least} photos, has {len(p['photos'])}")
    elif p["style"] != "postcards" and len(p["photos"]) < want * 0.7:
        note.append(f"works best with about {want} photos, has {len(p['photos'])}")
    if p["shape"] not in SIZE:
        stop.append("shape must be tall or wide")
    elif p["shape"] not in shapes:
        stop.append(f"this style is made for: {' or '.join(shapes)}")
    seen = {}
    if p["style"] == "postcards" and len(p["scenes"]) < least:
        stop.append(f"needs at least {least} scenes, has {len(p['scenes'])}")
    if p["_out"].suffix.lower() != ".mp4":
        stop.append("'out' must end in .mp4")
    mine = {Path(i["file"]) for _, i in everything(p)} | ({track(p)} if p.get("music") else set())
    if mine & {p["_out"], p["_out"].with_suffix(".sheet.jpg"), p["_out"].with_suffix(".preview.jpg")}:
        stop.append("'out' is one of your own files. Give the video another name")
    if p.get("music") and not track(p).is_file():
        stop.append(f"music file not found: {track(p)}")
    for name, item in everything(p):
        f = Path(item["file"])
        if not f.is_file():
            stop.append(f"{name}: file not found: {f}")
            continue
        if f.suffix.lower() not in VIDEO | PHOTO:
            stop.append(f"{name}: not a photo or video: {f.name}")
            continue
        if name.startswith("photos"):
            try:
                if not re.fullmatch(r"\d{4}-\d\d-\d\d", str(item.get("date"))) or date.fromisoformat(item["date"]).year != p["year"]:
                    raise ValueError
            except (ValueError, TypeError):
                stop.append(f"{name}: needs a real date in {p['year']}, like {p['year']}-03-14: {f.name}")
            if f in seen and p["style"] != "everyday":
                note.append(f"{name} repeats {seen[f]}: {f.name}")
            seen[f] = name
        if is_video(f):
            if not clip_info(f)["ok"]:
                stop.append(f"{name}: this clip can't be read: {f.name}")
        else:
            try:
                with Image.open(f) as im:
                    if min(im.size) < 700 and p["style"] not in ("wall", "grid", "fill"):
                        note.append(f"{name}: small picture ({im.width}x{im.height}), it may look soft: {f.name}")
            except Exception:
                stop.append(f"{name}: this picture can't be opened: {f.name}")
    if p["style"] in ("wall", "postcards") and not cutout.available():
        note.append("cut-outs need a Mac, so this will use the simpler version without them")
    return stop, note


def frames_of(p):
    W, H = SIZE[p["shape"]]
    return STYLES[p["style"]][0](p, W, H), W, H


def track(p):
    return (p["_dir"] / Path(p["music"]).expanduser()).resolve()


def sound_of(p, box):
    """Your own track, or for 'everyday' the real sound of each clip."""
    if p.get("music"):
        return track(p)
    if p["style"] != "everyday":
        return None
    raw = Path(box) / "sound.raw"
    n = 48000 * 2 * 2
    with raw.open("wb") as f:
        for item in sorted(p["photos"], key=lambda i: i["date"]):
            data = b""
            if is_video(item["file"]) and clip_info(item["file"])["sound"]:
                data = subprocess.run([ffmpeg(), "-v", "error", "-nostdin", "-ss", str(item.get("start", 0)), "-i", item["file"], "-t", "1", "-vn", "-ac", "2", "-ar", "48000",
                                       "-af", "afade=t=in:d=0.04,afade=t=out:st=0.94:d=0.06", "-f", "s16le", "-"], capture_output=True).stdout[:n]
            f.write(data.ljust(n, b"\0"))
    wav = raw.with_suffix(".wav")
    subprocess.run([ffmpeg(), "-v", "error", "-y", "-f", "s16le", "-ar", "48000", "-ac", "2", "-i", str(raw), str(wav)], check=True)
    return wav


def guide(step=1, video=None, say=None, work=None):
    """The picture guide, as one page. It holds stock pictures only, never the user's photos."""
    names = list(STYLES)
    if video and str(video).isdigit() and 1 <= int(video) <= len(names):
        video = names[int(video) - 1]
    if video and video not in names:
        raise SystemExit(f"No template called {video}. Pick 1 to {len(names)}, or: {', '.join(names)}")
    here = Path(__file__).resolve().parent.parent / "guide"

    def data(f, kind):
        return f"data:image/{kind};base64," + base64.b64encode(f.read_bytes()).decode()
    pics = {k: {"move": data(here / "previews" / f"{k}.webp", "webp"), "still": data(here / "previews" / f"{k}.jpg", "jpeg")} for k in names}
    page = (here / "page.html").read_text(encoding="utf-8")
    for tag, value in (("{{LOGO}}", (here / "loup.svg").read_text(encoding="utf-8")), ("{{PICS}}", json.dumps(pics)),
                       ("{{STATE}}", json.dumps({"step": step, "video": video, "say": say}).replace("<", "\\u003c"))):
        page = page.replace(tag, value)
    out = Path(work or "~/Movies/Year wrap-up").expanduser() / "guide.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding="utf-8")
    return out


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("do", choices=["styles", "guide", "check", "sheet", "preview", "render"])
    a.add_argument("plan", nargs="?")
    a.add_argument("--step", type=int, default=1, help="guide: the step you are on, 1 to 5")
    a.add_argument("--video", help="guide: the template they chose, by number or name")
    a.add_argument("--say", help="guide: the one thing they need to do now")
    a.add_argument("--work", help="guide: folder to save the page in")
    a.add_argument("--open", action="store_true", help="guide: open it in the browser")
    a = a.parse_args()
    if a.do == "styles":
        for n, (k, (_, shapes, want, least, text)) in enumerate(STYLES.items(), 1):
            print(f"{n:2} {k:10} {text}. Shape: {' or '.join(shapes)}. Photos: about {want}, at least {least}.")
        return
    if a.do == "guide":
        page = guide(a.step, a.video, a.say, a.work)
        print(page)
        if a.open:
            webbrowser.open(page.resolve().as_uri())
        return
    if not a.plan:
        raise SystemExit("Give me the plan file too.")
    p = load(a.plan)
    stop, note = check(p)
    for n in note:
        print("note:", n)
    if stop:
        raise SystemExit("Fix these first:\n- " + "\n- ".join(stop))
    if a.do == "check":
        print("Ready to render.")
        return
    if a.do == "sheet":
        items = list(everything(p))
        full = p["style"] in ("counter", "frames", "months", "everyday", "credits")       # shown exactly as cropped in the video
        w, h = SIZE[p["shape"]]
        s, cols = 230, 8
        im = Image.new("RGB", (s * cols, (s + 26) * -(-len(items) // cols)), "white")
        for i, (name, item) in enumerate(items):
            t = still_of(item, 500)
            if full:
                t = cover(t, w, h, item.get("focus") or (0.5, 0.42))
            t.thumbnail((s - 6, s - 6))
            x, y = i % cols * s, i // cols * (s + 26)
            im.paste(t, (x + 3, y + 24))
            ImageDraw.Draw(im).text((x + 4, y + 3), f"{i + 1}  {name.replace('photos ', 'photo ')}  {item.get('date', '')[5:10]}", font=font("Inter", 15, 600), fill="black")
        out = p["_out"].with_suffix(".sheet.jpg")
        im.save(out, quality=88)
        print(out)
        words = {k: p[k] for k in WORDS[p["style"]]}
        caps = [i["caption"] for i in p["photos"] if i.get("caption")]
        print("Words on screen: " + json.dumps(words, ensure_ascii=False) + (f"  Captions: {caps}" if caps else ""))
        return
    made, W, H = frames_of(p)
    if a.do == "preview":
        keep, small = [], (384, 216) if W > H else (200, 356)
        for f in made:
            keep.append(Image.fromarray(np.clip(f, 0, 255).astype(np.uint8)).resize(small))
        cols = 5 if W > H else 10
        im = Image.new("RGB", (small[0] * cols, small[1] * (20 // cols)))
        for q in range(20):
            im.paste(keep[round(q * (len(keep) - 1) / 19)], (q % cols * small[0], q // cols * small[1]))
        out = p["_out"].with_suffix(".preview.jpg")
        im.save(out, quality=88)
        print(f"{out}  ({len(keep) / FPS:.1f} seconds)")
        return
    w, n = Writer(p["_out"], W, H), 0
    for f in made:
        w.add(f)
        n += 1
        if n % 150 == 0:
            print(f"  {n / FPS:.0f} seconds done", flush=True)
    with tempfile.TemporaryDirectory(prefix="wrap-up-") as box:
        audio = sound_of(p, box)
        w.finish(audio, n / FPS)
    print(f"{p['_out']}  ({n / FPS:.1f} seconds, {W}x{H}{'' if audio else ', silent so you can add the sound in Instagram'})")


if __name__ == "__main__":
    main()
