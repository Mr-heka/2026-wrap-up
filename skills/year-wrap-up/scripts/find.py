# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = [
#   "pillow>=11", "numpy>=2", "pillow-heif>=0.20", "imageio-ffmpeg>=0.6",
#   "osxphotos>=0.75 ; sys_platform == 'darwin'",
#   "pyobjc-framework-Vision>=11 ; sys_platform == 'darwin'",
#   "pyobjc-framework-Quartz>=11 ; sys_platform == 'darwin'",
# ]
# ///
"""Look through a camera roll and pick the pictures for a year wrap-up.
Reads the Photos library on a Mac, or any folder of photos and videos. It never changes or deletes anything.

  uv run find.py scan --year 2026            read the Photos library (or add --folder PATH)
  uv run find.py people                      who is tagged, and how often
  uv run find.py sheet --person "Sam"        numbered contact sheets to look at
  uv run find.py draft --style counter       choose a full set and write plan.json
  uv run find.py get ID ID ...               copy the full-size originals in, even from iCloud

Everything lands in one work folder (default: ~/Movies/Year wrap-up).
"""
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from datetime import date, datetime
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageOps

import cutout
from media import PHOTO, VIDEO, clip_info, font, is_video, open_photo, still_of
from styles import STYLES

PAPERWORK = {"Document", "Receipt", "Screenshot", "Printed Page", "Web Page", "Computer Program", "Graph", "Diagram", "Map", "Handwriting", "Whiteboard", "Credit Card", "Identity Document", "Video Game"}
# What Photos says is in a picture, used to rank the first draft.
LIFE = {"People", "Selfie", "Crowd", "Animal", "Dog", "Cat", "Food", "Meal", "Dish", "Drink", "Beach", "Sunset", "Sunrise", "Ocean", "Lake", "Mountain", "Snow", "Boat", "Christmas Tree", "Cake", "Concert", "Sport"}
ALIVE = {"People", "Selfie", "Crowd", "Animal", "Dog", "Cat", "Food", "Meal", "Dish"}
ROOMS = {"Furniture", "Interior Room", "Interior Design", "Door", "Ceiling", "Wall", "Cabinet", "Cord", "Consumer Electronics", "Television", "Computer Monitor", "Machine", "Container", "Tool", "Luggage", "Housewares", "Bedding"}
AWKWARD = {"Swimsuit", "Brassiere", "Underwear", "Lingerie", "Sunbathing", "Bath", "Bathtub", "Bathroom", "Toilet", "Toilet Seat", "Hospital", "Number Plate", "Cigarette", "Cigar", "Drawing", "Cartoon", "Painting", "Sign", "Darkness"}
KIDS = {"Child", "Baby", "Toddler", "Infant", "Newborn"}


# ---------- reading ----------------------------------------------------------
def from_photos(year):
    import osxphotos
    try:
        db = osxphotos.PhotosDB()
        found = db.photos(from_date=datetime(year, 1, 1), to_date=datetime(year + 1, 1, 1), images=True, movies=True)
    except (PermissionError, OSError) as e:
        raise SystemExit("macOS is blocking the Photos library. Open System Settings > Privacy & Security > Full Disk Access, switch on the app Claude is running in "
                         f"(Claude, Terminal or your editor), quit and reopen it, then run this again. ({e})")
    out = []
    for p in found:
        if p.hidden or p.intrash or p.screenshot or getattr(p, "screen_recording", False) or (p.burst and not p.burst_selected and not p.burst_key):
            continue
        if getattr(p, "syndicated", None) and not getattr(p, "saved_to_library", True):       # things friends sent, never saved
            continue
        labels = list(p.labels or [])
        if PAPERWORK & set(labels):
            continue
        thumbs = [t for t in (p.path_derivatives or []) if t.lower().endswith((".jpg", ".jpeg")) and Path(t).is_file()]
        s = p.score
        length = getattr(p.exif_info, "duration", None) if p.ismovie and p.exif_info else None
        local = [q for q in (p.path_edited, p.path) if q and Path(q).suffix.lower() in PHOTO | VIDEO and Path(q).is_file()]
        out.append(dict(key=p.uuid, date=p.date.isoformat(), kind="video" if p.ismovie else "photo", w=p.width, h=p.height, seconds=length,
                        people=[q for q in p.persons if q and not q.startswith("_UNKNOWN")], faces=len(p.face_info or []), albums=list(p.albums or []), labels=labels,
                        place=p.place.name if p.place else "", favourite=bool(p.favorite), score=float(s.overall if s else 0.4), camera=bool(p.exif_info and (p.exif_info.camera_make or p.exif_info.camera_model)),
                        thumb=min(thumbs, key=lambda t: abs(Path(t).stat().st_size - 90000)) if thumbs else None, local=local[0] if local else None, source="photos"))
    return out


def taken(f):
    if f.suffix.lower() in PHOTO:
        try:
            with Image.open(f) as im:
                ex = im.getexif()
                raw = ex.get_ifd(0x8769).get(36867) or ex.get(306)
            if raw:
                return datetime.strptime(raw[:19], "%Y:%m:%d %H:%M:%S")
        except Exception:
            pass
    elif f.suffix.lower() in VIDEO:
        import re
        from media import ffmpeg
        log = subprocess.run([ffmpeg(), "-hide_banner", "-i", str(f)], capture_output=True, text=True, errors="replace").stderr
        m = re.search(r"com\.apple\.quicktime\.creationdate\s*: (\S{19})", log) or re.search(r"creation_time\s*: (\S{19})", log)
        if m:
            return datetime.fromisoformat(m[1])
    return datetime.fromtimestamp(f.stat().st_mtime)


def from_camera(f):
    try:
        with Image.open(f) as im:
            return bool(im.getexif().get(271) or im.getexif().get(272))
    except Exception:
        return False


def is_screenshot(f, inside=()):
    name = " / ".join([*inside, f.name]).lower().replace("_", " ").replace("-", " ")
    if any(q in name for q in ("screenshot", "screen shot", "screen recording", "screenrecording", "rpreplay")):
        return True
    if f.suffix.lower() in PHOTO:                              # iPhone writes the word into the picture's notes
        try:
            with Image.open(f) as im:
                return "screenshot" in str(im.getexif().get_ifd(0x8769).get(37510, "")).lower().replace("\\x00", "")
        except Exception:
            pass
    return False


def from_folder(folder, year):
    root = Path(folder).expanduser().resolve()
    if not root.is_dir():
        raise SystemExit(f"No folder at {root}")
    out = []
    for f in sorted(root.rglob("*")):
        ext = f.suffix.lower()
        inside = f.relative_to(root).parts
        if not f.is_file() or any(q.startswith(".") for q in inside) or ext not in PHOTO | VIDEO or is_screenshot(f, inside):
            continue
        if ext in VIDEO and any(f.with_suffix(e).exists() for e in (".HEIC", ".heic", ".JPG", ".jpg")) and clip_info(f)["seconds"] < 4:
            continue                                                                        # the moving half of a Live Photo
        when = taken(f)
        if when.year != year:
            continue
        try:
            im = still_of(dict(file=str(f)), 900)
        except Exception:
            continue
        g = np.asarray(im.convert("L").resize((400, 400))).astype(np.float32)
        sharp = float(np.abs(np.diff(g, 2, 0)).mean() + np.abs(np.diff(g, 2, 1)).mean())
        light = 1 - abs(float(g.mean()) - 125) / 125
        parts = f.relative_to(root).parts[:-1]
        out.append(dict(key=hashlib.sha1(str(f).encode()).hexdigest().upper(), date=when.isoformat(), kind="video" if ext in VIDEO else "photo", w=im.width, h=im.height,
                        seconds=clip_info(f)["seconds"] if ext in VIDEO else None, people=[], faces=len(cutout.faces(im)), albums=list(parts), labels=[], place=" ".join(parts), favourite=False,
                        score=min(1, sharp / 30) * 0.6 + light * 0.4, camera=ext in VIDEO or from_camera(f), thumb=None, local=str(f), source="folder",
                        stamp=f"{f.stat().st_size}-{f.stat().st_mtime_ns}"))
    return out


class Library:
    def __init__(self, work):
        self.work = Path(work).expanduser().resolve()
        self.path = self.work / "library.json"
        self.ids = {}                                           # every id ever given out, so none is used twice

    def load(self):
        if not self.path.is_file():
            raise SystemExit("Run the scan first: uv run find.py scan --year 2026")
        d = json.loads(self.path.read_text())
        self.year, self.items = d["year"], d["items"]
        self.ids = d.get("ids") or {i["key"]: i["id"] for i in self.items}
        return self

    def save(self):
        self.work.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(dict(year=self.year, items=self.items, ids=self.ids), indent=0))

    def by_id(self, ids):
        m = {i["id"]: i for i in self.items}
        bad = [q for q in ids if q not in m]
        if bad:
            raise SystemExit(f"These ids are not in the scan: {', '.join(bad)}")
        return [m[q] for q in ids]


def scan(a):
    lib = Library(a.work)
    if a.folder:
        items = from_folder(a.folder, a.year)
    elif sys.platform == "darwin":
        items = from_photos(a.year)
    else:
        raise SystemExit("There is no Photos library on this computer. Copy the photos into a folder and add --folder PATH.")
    old = {}
    if lib.path.is_file():
        lib.load()
        old = {i["key"]: i for i in lib.items}
        if a.folder and a.add:
            fresh = {i["key"] for i in items}
            items += [i for i in lib.items if i["key"] not in fresh and i["date"][:4] == str(a.year)]
    items.sort(key=lambda i: i["date"])
    used = set(lib.ids.values())
    for i in items:
        was = old.get(i["key"])
        if i["key"] in lib.ids:
            i["id"] = lib.ids[i["key"]]
        else:
            n = 6
            while i["key"][:n] in used:
                n += 1
            i["id"] = i["key"][:n]
            lib.ids[i["key"]] = i["id"]
            used.add(i["id"])
        file = was.get("file") if was and was.get("stamp") == i.get("stamp") else None
        i["file"] = file if file and Path(file).is_file() else None
    lib.year, lib.items = a.year, items
    lib.save()
    kinds = Counter(i["kind"] for i in items)
    print(f"{a.year}: {kinds['photo']} photos and {kinds['video']} videos worth looking at. Saved in {lib.work}")
    print("By month: " + "  ".join(f"{m}:{n}" for m, n in sorted(Counter(i['date'][5:7] for i in items).items())))
    tagged = Counter(q for i in items for q in i["people"])
    print("Tagged people: " + (", ".join(f"{k} ({v})" for k, v in tagged.most_common(12)) or "none on this computer. See references/find-footage.md for the iPhone album trick."))


# ---------- choosing ---------------------------------------------------------
def same(a, b):
    return a.strip().lower() == b.strip().lower()


def pool(lib, a):
    out = lib.items
    if a.person:
        out = [i for i in out if any(same(q, n) for q in i["people"] for n in a.person)]
    if a.together:
        out = [i for i in out if len(i["people"]) > 1 or i["faces"] > 1]
    if a.without:
        out = [i for i in out if not any(same(q, n) for q in i["people"] for n in a.without)]
    if a.no_kids:
        out = [i for i in out if not KIDS & set(i["labels"])]
    if a.album:
        out = [i for i in out if any(same(q, a.album) for q in i["albums"])]
    if a.without_album:
        out = [i for i in out if not any(same(q, n) for q in i["albums"] for n in a.without_album)]
    if a.place:
        out = [i for i in out if a.place.lower() in i["place"].lower()]
    if a.label:
        out = [i for i in out if any(n.lower() in q.lower() for q in i["labels"] for n in a.label)]
    if a.kind:
        out = [i for i in out if i["kind"] == a.kind]
    if a.after:
        out = [i for i in out if i["date"][:10] >= a.after]
    if a.before:
        out = [i for i in out if i["date"][:10] <= a.before]
    if a.month:
        out = [i for i in out if int(i["date"][5:7]) == a.month]
    if a.skip:
        out = [i for i in out if i["id"] not in a.skip]
    return out


def worth(i, shape):
    wide = i["w"] > i["h"]
    seen = set(i["labels"])
    look = 0.2 * bool(seen & {"People", "Selfie"} or i["people"] or i["faces"]) + 0.12 * bool(seen & LIFE) - (0.45 if not seen & ALIVE else 0.2 if not seen & (ALIVE - {"People"}) else 0) * bool(seen & ROOMS) - 0.7 * bool(seen & AWKWARD)
    look -= 0.8 * (not i.get("camera", True))                  # no camera behind it: saved graphics, AI pictures, downloads
    return look + i["score"] + 0.35 * i["favourite"] + 0.1 * bool(i["people"]) + 0.12 * (wide == (shape == "wide")) - 0.6 * (min(i["w"], i["h"]) < 900)


def lead(items, shape):
    """Clips for the big moment, the ones with one clear face first."""
    best = sorted(items, key=lambda i: -worth(i, shape))[:60]

    def face(i):
        try:
            fs = cutout.faces(open_photo(i["thumb"], 900)) if i["thumb"] else []
        except Exception:
            fs = []
        return len(fs) in (1, 2) and 0.07 < max(f[2] for f in fs) < 0.45
    return sorted(best, key=lambda i: not face(i)) if cutout.available() else best


def apart(i, chosen, minutes):
    t = datetime.fromisoformat(i["date"]).timestamp()
    return all(abs(t - datetime.fromisoformat(q["date"]).timestamp()) > minutes * 60 for q in chosen)


def spread(items, n, shape):
    """The best n, spread over the whole stretch of time, never two from the same moment."""
    if not items:
        return []
    items = sorted(items, key=lambda i: i["date"])
    days = [date.fromisoformat(i["date"][:10]).toordinal() for i in items]
    lo, width, out = days[0], max(1, days[-1] - days[0] + 1) / n, []
    for s in range(n):
        slot = [i for i, d in zip(items, days) if lo + s * width <= d < lo + (s + 1) * width]
        for i in sorted(slot, key=lambda q: -worth(q, shape)):
            if apart(i, out, 25):
                out.append(i)
                break
    for gap in (25, 5, 0.5):
        ids = {q["id"] for q in out}
        for i in sorted(items, key=lambda q: -worth(q, shape)):
            if len(out) >= n:
                return sorted(out, key=lambda q: q["date"])
            if i["id"] not in ids and apart(i, out, gap):
                out.append(i)
                ids.add(i["id"])
    return sorted(out, key=lambda q: q["date"])


def free(dest, name, ext):
    """A name nobody is using. An older plan keeps the picture it was approved with."""
    n, t = 1, dest / (name + ext)
    while t.exists():
        n += 1
        t = dest / f"{name}-{n}{ext}"
    return t


def cast(plan, year):
    """Credits for the people who really are in the video."""
    names = Counter(q for i in plan["photos"] for q in i.get("people", []))
    if names:
        top = [k for k, _ in names.most_common(12)]
        plan["credits"] = [["Starring", top[:3]]] + ([["Also featuring", top[3:]]] if top[3:] else []) + [["Thank you for watching", f"See you in {year + 1}"]]


def fetch(lib, items):
    """Copy originals into the work folder. Anything that only lives in iCloud is downloaded by the Photos app."""
    dest = lib.work / "media"
    dest.mkdir(parents=True, exist_ok=True)
    away = []
    for i in items:
        if i.get("file") and Path(i["file"]).is_file() and Path(i["file"]).suffix.lower() in PHOTO | VIDEO:
            continue
        i["file"] = None                                       # camera RAW files and the like come through Photos as a JPEG
        if i["local"] and Path(i["local"]).is_file():
            t = free(dest, i["id"], Path(i["local"]).suffix.lower())
            shutil.copy2(i["local"], t)
            i["file"] = str(t)
        elif i["source"] == "photos":
            away.append(i)
    if away:
        print(f"Asking Photos for {len(away)} originals from iCloud. This can take a few minutes.", flush=True)
    for k in range(0, len(away), 10):
        for i in away[k:k + 10]:
            hold = tempfile.TemporaryDirectory(prefix="_", dir=dest)       # always a new, empty folder of our own
            box = Path(hold.name)
            script = f'with timeout of 280 seconds\ntell application "Photos" to export {{media item id "{i["key"]}/L0/001"}} to (POSIX file "{box}" as alias)\nend timeout'
            try:
                r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=300)
                if "not allowed" in r.stderr.lower() or "-1743" in r.stderr:
                    raise SystemExit("macOS needs a yes: System Settings > Privacy & Security > Automation, switch on Photos for the app Claude is running in, then run this again.")
            except subprocess.TimeoutExpired:
                pass
            got = [f for f in box.iterdir() if f.suffix.lower() in PHOTO | VIDEO]
            got.sort(key=lambda f: ((f.suffix.lower() in VIDEO) != (i["kind"] == "video"), -f.stat().st_size))
            if got:
                t = free(dest, i["id"], got[0].suffix.lower())
                got[0].replace(t)
                i["file"] = str(t)
            hold.cleanup()
        lib.save()
        print(f"  {min(k + 10, len(away))} of {len(away)}", flush=True)
    lib.save()
    return [i for i in items if not i.get("file")]


def looks(im):
    """How bright (0 to 255) and how crisp a picture is. Under about 38 is nearly black, under about 2 is a blur."""
    g = np.asarray(im.convert("L").resize((400, 400), Image.BILINEAR)).astype(np.float32)
    return float(g.mean()), float(np.percentile(np.abs(np.diff(g, 1, 1)), 98))


def clear(i):
    """True when it is worth showing. For a clip this also finds a good second to start on."""
    if i["kind"] == "photo":
        light, crisp = looks(open_photo(i["file"], 1400))
        return light > 38 and crisp > 5
    n = clip_info(i["file"])["seconds"]
    tries = []
    for part in (0.3, 0.55, 0.1, 0.8):
        at = round(max(0, min(n * part, n - 2.5)), 1)
        light, crisp = looks(still_of(dict(file=i["file"], start=at), 1000))
        tries.append((crisp, light, at))
        if light > 45 and crisp > 14:
            break
    crisp, light, i["start"] = max(tries, key=lambda q: (q[1] > 38, q[0]))
    return light > 38 and crisp > 5


def entry(i, start=None):
    e = dict(id=i["id"], file=i["file"], date=i["date"][:10])
    if i["people"]:
        e["people"] = i["people"]
    if i["kind"] == "video":
        n = clip_info(i["file"])["seconds"]
        start = i.get("start") if start is None else start
        e["start"] = round(start if start is not None else max(0, min(n * 0.3, n - 2.5)), 1)
    else:
        fs = cutout.faces(open_photo(i["file"], 1400))
        if fs:
            big = max(f[2] for f in fs)
            fs = [f for f in fs if f[2] > big * 0.45]
            e["focus"] = [round(sum(f[0] for f in fs) / len(fs), 3), round(sum(f[1] for f in fs) / len(fs), 3)]
    return e


def draft(a):
    """Choose, fetch, and choose again if iCloud would not hand something over."""
    lib = Library(a.work).load()
    seen = {}
    for turn in range(5):
        plan, parts, every = choose(lib, a)
        gone = {i["id"] for i in fetch(lib, every)}
        for i in every:
            if i["id"] not in gone and i["id"] not in seen:
                seen[i["id"]] = clear(i)
        poor = {i["id"] for i in every if not seen.get(i["id"], True)} if turn < 4 else set()
        if gone:
            print(f"{len(gone)} would not download, picking others: {', '.join(sorted(gone))}", flush=True)
        if poor:
            print(f"{len(poor)} too dark or blurry, picking others: {', '.join(sorted(poor))}", flush=True)
        if not gone | poor:
            break
        a.skip = [*a.skip, *gone, *poor]
    made = {i["id"]: entry(i) for i in every if i["id"] not in gone}
    for k, v in parts.items():
        v = [made[i["id"]] for i in v if i["id"] in made]
        plan[k] = (v[0] if v else None) if k in ("you", "opening") else v
    if a.style == "credits":
        cast(plan, lib.year)
    if a.style == "counter" and plan.get("opening") and is_video(plan["opening"]["file"]):       # leave enough clip for the whole opening
        plan["opening"]["start"] = round(max(0, min(plan["opening"]["start"], clip_info(plan["opening"]["file"])["seconds"] - 7.2)), 1)
    if a.style == "wall" and plan.get("you") and is_video(plan["you"]["file"]):
        plan["you"]["start"] = round(max(0, min(plan["you"]["start"], clip_info(plan["you"]["file"])["seconds"] - 8.2)), 1)       # the shot runs 8 seconds
    out = lib.work / ((a.name or a.style).removesuffix(".json") + ".json")
    if out.exists():
        out.replace(out.with_suffix(".previous.json"))
    out.write_text(json.dumps(plan, indent=1))
    print(f"{out}  ({len(plan.get('photos', plan.get('scenes', [])))} pictures). Look at them with: uv run recap.py sheet \"{out}\"")


def choose(lib, a):
    items = pool(lib, a)
    _, shapes, want, least, _ = STYLES[a.style]
    shape = a.shape or shapes[0]
    n = a.count or want
    photos, videos = [i for i in items if i["kind"] == "photo"], [i for i in items if i["kind"] == "video"]
    long = [i for i in videos if (i["seconds"] or 99) >= 3]
    plan = dict(style=a.style, year=lib.year, shape=shape)
    parts = {}
    if a.style == "postcards":
        if not (a.place or a.album or (a.after and a.before)):
            raise SystemExit("Postcards come from one trip. Add --place \"New Zealand\", --album \"Japan\", or --after and --before dates.")
        views = items
        if a.person:                                            # the person goes in front; the places behind don't need them in
            views = [i for i in pool(lib, argparse.Namespace(**{**vars(a), "person": None, "together": False})) if all(any(same(q, n) for n in a.person) for q in i["people"])]
        moving = [i for i in views if i["kind"] == "video" and (i["seconds"] or 99) >= 3]
        mix = moving if len(moving) >= 10 else moving + [i for i in views if i["kind"] == "photo"]
        scenes = spread(mix, 24, "wide")
        parts = dict(strips=spread(scenes, 6, "wide"), scenes=scenes, calm=spread(scenes, 7, "wide"))
        me = [i for i in long if i["people"] or i["faces"]] or long or photos or mix
        parts["you"] = sorted(me, key=lambda i: -worth(i, "wide"))[:1]
        plan["place"] = a.place or a.album or "THE TRIP"
    elif a.style == "months":
        parts["photos"] = [max(m, key=lambda i: worth(i, shape) - 0.2 * (i["kind"] == "video")) for k in range(1, 13) if (m := [i for i in items if int(i["date"][5:7]) == k])]
    elif a.style == "grid":
        parts["photos"] = [i for k in range(6) for i in spread([q for q in photos if (int(q["date"][5:7]) - 1) // 2 == k], max(2, n // 6), "wide")]
    elif a.style == "everyday":
        parts["photos"] = spread(long if len(long) >= least else long + photos, n, shape)
    elif a.style == "credits":
        parts["photos"] = spread(long if len(long) >= n else long + photos, n, shape)
    else:
        parts["photos"] = spread(photos, n, shape)
    if a.style == "counter":
        parts["opening"] = lead([i for i in videos if (i["seconds"] or 0) >= 7.2] or videos or photos, shape)[:1]
    if a.style == "wall":
        me = [i for i in videos if (i["seconds"] or 0) >= 8.5 and (i["people"] or i["faces"])]
        parts["you"] = lead(me or [i for i in long if (i["seconds"] or 0) >= 8.5] or photos, shape)[:1]
    every = list({i["id"]: i for v in parts.values() for i in v}.values())
    return plan, parts, every


def sheet(a):
    lib = Library(a.work).load()
    items = pool(lib, a)
    if a.best:
        items = spread(items, a.best, "tall")
    if not items:
        raise SystemExit("Nothing matches. Loosen the filters.")
    dest = lib.work / "sheets"
    dest.mkdir(parents=True, exist_ok=True)
    run = 1 + max([int(f.name[:2]) for f in dest.glob("[0-9][0-9]-*.jpg")], default=0)       # earlier sheets stay
    cols, rows, w, h = 10, 8, 200, 200
    pages = -(-len(items) // (cols * rows))
    for g in range(min(pages, a.pages)):
        im = Image.new("RGB", (cols * w, rows * (h + 40)), "white")
        d = ImageDraw.Draw(im)
        for k, i in enumerate(items[g * cols * rows:(g + 1) * cols * rows]):
            x, y = k % cols * w, k // cols * (h + 40)
            try:
                src = i.get("file") or i["thumb"] or i["local"]
                t = still_of(dict(file=src), 400) if src else Image.new("RGB", (180, 180), "#ddd")
                im.paste(ImageOps.contain(t, (w - 6, h - 4)), (x + 3, y + 38))
            except Exception:
                pass
            tag = f" {i['seconds']:.0f}s" if i["kind"] == "video" and i["seconds"] else " video" if i["kind"] == "video" else ""
            d.text((x + 4, y + 2), i["id"] + tag, font=font("Inter", 16, 700), fill="#c00" if i["kind"] == "video" else "black")
            d.text((x + 4, y + 20), f"{i['date'][5:10]} {', '.join(i['people'])}"[:26], font=font("Inter", 13, 500), fill="#444")
        out = dest / f"{run:02d}-{g + 1}.jpg"
        im.save(out, quality=85)
        print(out)
    if pages > a.pages:
        print(f"{len(items)} matches, showing the first {a.pages} sheets. Narrow it down, or add --best 80.")


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("do", choices=["scan", "people", "albums", "places", "sheet", "draft", "get"])
    a.add_argument("ids", nargs="*")
    a.add_argument("--work", default="~/Movies/Year wrap-up", help="where everything is kept")
    a.add_argument("--year", type=int, default=2026)
    a.add_argument("--folder", help="scan this folder instead of the Photos library")
    a.add_argument("--add", action="store_true", help="with --folder: add to the last scan")
    a.add_argument("--person", action="append", help="only this tagged person (repeat for more)")
    a.add_argument("--without", action="append", help="leave out anything this tagged person is in")
    a.add_argument("--together", action="store_true", help="only pictures with two or more people")
    a.add_argument("--no-kids", action="store_true", help="leave out pictures Photos labels as children")
    a.add_argument("--album")
    a.add_argument("--without-album", action="append", help="leave out an album, such as one full of saved or AI pictures")
    a.add_argument("--place")
    a.add_argument("--label", action="append", help="what is in it: beach, dog, food, sunset")
    a.add_argument("--kind", choices=["photo", "video"])
    a.add_argument("--after", help="2026-03-01")
    a.add_argument("--before", help="2026-03-31")
    a.add_argument("--month", type=int)
    a.add_argument("--skip", nargs="*", default=[], help="ids to leave out")
    a.add_argument("--best", type=int, help="sheet: only the best N, spread over the year")
    a.add_argument("--pages", type=int, default=6)
    a.add_argument("--style", choices=list(STYLES))
    a.add_argument("--shape", choices=["tall", "wide"])
    a.add_argument("--count", type=int)
    a.add_argument("--name", help="draft: file name for the plan")
    a = a.parse_args()
    if a.do == "scan":
        scan(a)
    elif a.do in ("people", "albums", "places"):
        lib = Library(a.work).load()
        c = Counter(q for i in lib.items for q in ([i["place"]] if a.do == "places" else i[a.do]) if q)
        print("\n".join(f"{v:5}  {k}" for k, v in c.most_common(40)) or f"No {a.do} found on this computer.")
    elif a.do == "sheet":
        sheet(a)
    elif a.do == "draft":
        if not a.style:
            raise SystemExit("Add --style. The choices: " + ", ".join(STYLES))
        draft(a)
    else:
        lib = Library(a.work).load()
        want = lib.by_id(a.ids)
        gone = fetch(lib, want)
        for i in want:
            print(json.dumps(entry(i)) if i.get("file") else f"{i['id']}: would not download")
        if gone:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
