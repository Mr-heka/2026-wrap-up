# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = [
#   "pillow>=11", "numpy>=2", "pillow-heif>=0.20", "imageio-ffmpeg>=0.6",
#   "pyobjc-framework-Vision>=11 ; sys_platform == 'darwin'",
#   "pyobjc-framework-Quartz>=11 ; sys_platform == 'darwin'",
# ]
# ///
"""uv run tests/test_wrap_up.py   Makes its own coloured pictures. Touches nothing outside a temporary folder."""
import json
import re
import sys
import tempfile
import types
import unittest
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "skills" / "year-wrap-up" / "scripts"))
import find  # noqa: E402
import recap  # noqa: E402


def options(work, **k):
    base = dict(work=str(work), year=2026, folder=None, add=False, person=None, without=None, together=False, no_kids=False, album=None, without_album=None, place=None, label=None, kind=None,
                after=None, before=None, month=None, skip=[], best=None, pages=6, style=None, shape=None, count=None, name=None)
    return types.SimpleNamespace(**{**base, **k})


def picture(path, when, seed):
    r = np.random.default_rng(seed)
    im = Image.fromarray(r.integers(40, 255, (12, 9, 3), np.uint8)).resize((900, 1200), Image.NEAREST)
    e = Image.Exif()
    e[306] = when.strftime("%Y:%m:%d %H:%M:%S")
    im.save(path, exif=e)


class WrapUp(unittest.TestCase):
    def setUp(self):
        self.box = tempfile.TemporaryDirectory()
        self.root = Path(self.box.name)
        self.roll, self.work = self.root / "roll", self.root / "work"
        (self.roll / "trip").mkdir(parents=True)
        for k in range(48):
            picture(self.roll / ("trip" if k % 4 == 0 else "") / f"{k:03d}.jpg", datetime(2026, 1, 3, 9) + timedelta(days=7.5 * k), k)

    def tearDown(self):
        self.box.cleanup()

    def scan(self, **k):
        find.scan(options(self.work, folder=str(self.roll), **k))
        return find.Library(self.work).load().items

    def draft(self, style, **k):
        find.draft(options(self.work, style=style, **k))
        return self.work / f"{style}.json"

    def test_every_video_draws(self):
        self.scan()
        for style in recap.STYLES:
            with self.subTest(style):
                path = self.draft(style, **(dict(album="trip") if style == "postcards" else {}))
                p = recap.load(path)
                self.assertEqual(recap.check(p)[0], [])
                made, W, H = recap.frames_of(p)
                for k, f in enumerate(made):
                    if k in (0, 40):
                        self.assertEqual(f.shape, (H, W, 3))
                    if k == 40:
                        break

    def test_originals_never_change(self):
        before = {f: f.read_bytes() for f in self.roll.rglob("*.jpg")}
        self.scan()
        self.draft("frames")
        self.assertEqual(before, {f: f.read_bytes() for f in self.roll.rglob("*.jpg")})

    def test_private_things_in_a_folder_are_left_out(self):
        (self.roll / ".private").mkdir()
        picture(self.roll / ".private" / "a.jpg", datetime(2026, 5, 1), 90)
        picture(self.roll / "Screenshot 2026-05-01.jpg", datetime(2026, 5, 1), 91)
        (self.roll / "Screenshots").mkdir()
        picture(self.roll / "Screenshots" / "IMG_1.jpg", datetime(2026, 5, 1), 96)
        self.assertEqual(len(self.scan()), 48)

    def test_an_id_never_changes_hands(self):
        first = {i["key"]: i["id"] for i in self.scan()}
        picture(self.roll / "early.jpg", datetime(2026, 1, 1), 92)
        again = {i["key"]: i["id"] for i in self.scan()}
        self.assertTrue(all(again[k] == v for k, v in first.items()))
        self.assertEqual(len(set(again.values())), 49)

    def test_an_edited_photo_is_copied_again(self):
        self.scan()
        self.draft("frames")
        f = self.roll / "001.jpg"
        picture(f, datetime(2026, 1, 10), 93)
        item = next(i for i in self.scan() if i["local"] == str(f.resolve()))
        self.assertIsNone(item["file"])

    def test_adding_a_folder_keeps_to_one_year(self):
        self.scan()
        extra = self.root / "extra"
        extra.mkdir()
        picture(extra / "a.jpg", datetime(2025, 5, 1), 94)
        find.scan(options(self.work, folder=str(extra), year=2025, add=True))
        self.assertEqual({i["date"][:4] for i in find.Library(self.work).load().items}, {"2025"})

    def test_first_pick_prefers_real_photos_of_life(self):
        base = dict(w=1200, h=1600, score=0.5, favourite=False, people=[], faces=0, labels=["People"], camera=True)
        good = find.worth(base, "tall")
        for worse in (dict(camera=False), dict(labels=["Furniture"]), dict(labels=["People", "Swimsuit"]), dict(labels=["Cartoon"])):
            self.assertGreater(good, find.worth({**base, **worse}, "tall") + 0.3)

    def test_guide_shows_every_template(self):
        page = recap.guide(4, "3", "Swap </script> 2", self.root).read_text(encoding="utf-8")
        self.assertEqual(re.findall(r'\{k:"(\w+)"', page), list(recap.STYLES))
        self.assertNotRegex(page, r"\{\{[A-Z]+\}\}")
        self.assertNotIn("Swap </script>", page)
        self.assertIn('"video": "postcards"', page)
        self.assertEqual(re.findall(r'(?:src|href)="(http[^"]+)"', page), re.findall(r'"(https://fonts\.googleapis[^"]+)"', page))
        with self.assertRaises(SystemExit):
            recap.guide(1, "11", None, self.root)

    def test_a_trip_keeps_its_places(self):
        self.scan()
        lib = find.Library(self.work).load()
        for k, i in enumerate(lib.items):
            i["people"] = ["Sam"] if k % 6 == 0 else ["Jamie"] if k % 6 == 1 else []
        _, parts, _ = find.choose(lib, options(self.work, style="postcards", person=["Sam"], after="2026-01-01", before="2026-12-31"))
        self.assertEqual(parts["you"][0]["people"], ["Sam"])
        self.assertTrue(any(not i["people"] for i in parts["scenes"]))
        self.assertFalse(any("Jamie" in i["people"] for i in parts["scenes"]))

    def test_credits_only_name_people_in_the_video(self):
        self.scan()
        lib = find.Library(self.work).load()
        for i in lib.items:
            i["people"], i["score"] = ["Not Shown"], 0.1
        for i in lib.items[::4]:
            i["people"], i["score"] = ["Sam"], 0.9
        lib.save()
        real, lost = find.fetch, set()

        def flaky(lib, items):                                  # one named person's pictures never download
            real(lib, items)
            lost.update(i["id"] for i in items if i["people"] == ["Not Shown"])
            return [i for i in items if i["id"] in lost]
        find.fetch = flaky
        try:
            plan = json.loads(self.draft("credits", count=12).read_text())
        finally:
            find.fetch = real
        shown = {q for i in plan["photos"] for q in i["people"]}
        named = {q for _, who in plan["credits"] if isinstance(who, list) for q in who}
        self.assertEqual(named, shown)
        self.assertEqual(shown, {"Sam"})

    def test_bad_plans_are_refused(self):
        self.scan()
        path = self.draft("frames")
        good = json.loads(path.read_text())
        for change in (dict(music="nothing.mp3"), dict(photos=[{**good["photos"][0], "date": "2026-02-30"}] * 8), dict(photos=good["photos"][:2])):
            path.write_text(json.dumps({**good, **change}))
            self.assertTrue(recap.check(recap.load(path))[0], change)

    def test_never_writes_over_your_files(self):
        self.scan()
        path = self.draft("frames")
        good = json.loads(path.read_text())
        for own, out in (("clip.mp4", "clip.mp4"), ("holiday.sheet.jpg", "holiday.mp4"), ("holiday.preview.jpg", "holiday.mp4")):
            first = dict(good["photos"][0], file=str(self.work / own))
            (self.work / own).write_bytes(Path(good["photos"][0]["file"]).read_bytes())
            path.write_text(json.dumps({**good, "out": out, "photos": [first, *good["photos"][1:]]}))
            self.assertTrue(any("one of your own files" in s for s in recap.check(recap.load(path))[0]), own)

    def test_an_old_plan_keeps_its_picture(self):
        self.scan()
        plan = json.loads(self.draft("frames").read_text())
        first = plan["photos"][0]
        copy = Path(first["file"])
        before, src = copy.read_bytes(), next(i["local"] for i in find.Library(self.work).load().items if i["id"] == first["id"])
        picture(Path(src), datetime.fromisoformat(first["date"] + "T09:00:00"), 95)
        self.scan()
        self.draft("frames")
        self.assertEqual(copy.read_bytes(), before)

    def test_render_keeps_your_music_file(self):
        self.scan()
        path = self.draft("months", count=12)
        import subprocess
        song = self.work / "mine.sound.wav"
        subprocess.run([recap.ffmpeg(), "-v", "error", "-f", "lavfi", "-i", "sine=duration=3", str(song)], check=True)
        plan = json.loads(path.read_text())
        plan.update(music=str(song), photos=plan["photos"][:6], frames_per_photo=3)
        path.write_text(json.dumps(plan))
        old, sys.argv = sys.argv, ["recap.py", "render", str(path)]
        try:
            recap.main()
        finally:
            sys.argv = old
        self.assertTrue(song.is_file())
        info = recap.clip_info(self.work / "months-2026-tall.mp4")
        self.assertTrue(info["ok"] and info["sound"])


if __name__ == "__main__":
    unittest.main()
