"""The ten videos. Each one is a generator that hands back finished frames."""
import calendar
import random
from datetime import date

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import cutout
from media import (FPS, LUMA, Clip, cover, draw, ease, ease_out, font, is_video, line, look, shot, still_of, type_on, word)

MONTHS = list(calendar.month_name)[1:]
OFFWHITE = (250, 248, 238)


def black(w, h):
    return np.zeros((h, w, 3), np.float32)


def day_number(item):
    return date.fromisoformat(item["date"][:10]).timetuple().tm_yday


def in_order(items):
    return sorted(items, key=lambda i: i["date"])


def close(*things):
    for t in things:
        t.close()


# =============================================================================
# 1. COUNTER: big title, one slow opening shot, then a photo every five frames
#    while a day counter runs to the end of the year.
# =============================================================================
def counter(p, W, H):
    year, wide = str(p["year"]), W > H
    photos = in_order(p["photos"])
    total = 366 if calendar.isleap(p["year"]) else 365
    per, begin = int(p.get("frames_per_photo", 5)), 313 if wide else 307
    if wide:
        big, _ = word(year, "Inter", width=636, weight=700, track=-0.055, tall=1.1)
        small, _ = word(p["title_word"], "Inter", height=66, weight=650, track=-0.055)
        a = word(p["lines"][0], "LuxuriousScript", height=112)
        b = word(p["lines"][1], "LuxuriousScript", height=112)
        big_y, small_y, line_y = 530, 697, 540
        when = dict(a=(4.55, 0.105), a_out=(6.75, 0.2), b=(7.15, 0.10), b_out=(8.65, 0.5))
        flips = [(5, 26, 0, 0), (26, 48, 1, 1), (48, 70, 0, 1), (70, 117, 1, 1)]
        opening = 102
    else:
        big, _ = word(year, "InstrumentSerif", width=731, track=-0.035, bold=3, tall=0.84)
        small, _ = word(p["title_word"], "InstrumentSerif", width=716, track=-0.045, bold=3, tall=0.88)
        a = word(p["lines"][0], "InstrumentSerif", height=88, track=-0.025, bold=2)
        b = word(p["lines"][1], "InstrumentSerif", height=88, track=-0.025, bold=2)
        big_y, small_y, line_y = 945, 1180, 950
        when = dict(a=(4.35, 0.09), a_out=(5.5, 0.4), b=(6.95, 0.085), b_out=(9.65, 0.5))
        flips = [(0, 19, 0, 0), (19, 44, 1, 1), (44, 67, 0, 1), (67, 120, 1, 1)]
        opening = 120
    end = when["a"][0] + len(p["lines"][0]) * when["a"][1] + 0.45               # a longer line gets time to be read
    when["a_out"] = (min(max(when["a_out"][0], end), when["b"][0] - when["a_out"][1]), when["a_out"][1])
    labels = {}

    def label(fr, day, alpha=1.0):
        if day not in labels:
            im = Image.new("L", (W, 260 if wide else 220))
            d = ImageDraw.Draw(im)
            if wide:
                f, n = font("Inter", 56, 450), font("Inter", 70, 700)
                d.text((W / 2, 62), p["counter_text"], font=f, fill=255, anchor="ms")
                d.text((W / 2 - 109, 152), str(day), font=n, fill=255, anchor="ms")
                d.text((W / 2 - 5, 152), "/", font=n, fill=255, anchor="ms")
                d.text((W / 2 + 83, 152), str(total), font=n, fill=255, anchor="ms")
                d.text((W / 2, 228), "days", font=f, fill=255, anchor="ms")
            else:
                f = font("InstrumentSerif", 68)
                for y, s in ((75, p["counter_text"]), (133, f"{day} / {total}"), (191, "Days")):
                    d.text((W / 2, y), s, font=f, fill=255, anchor="ms", stroke_width=1)
            labels[day] = np.asarray(im).astype(np.float32) / 255
        draw(fr, labels[day], W / 2, 555 if wide else 925, alpha=alpha, shadow=0.5)

    tone = dict(colour=1.12, contrast=0.1, light=0.96) if wide else dict(colour=1.05)
    first = shot(p["opening"], W, H, 0.0004, begin - opening)
    for f in range(begin):
        t, fr = f / FPS, black(W, H)
        for s, e, dark, both in flips:
            if s <= f < e:
                fr[:] = 0 if dark else 253
                ink = (255,) * 3 if dark else (0,) * 3
                draw(fr, big, W / 2, big_y, ink)
                if both:
                    draw(fr, small, W / 2, small_y, ink)
        if f >= opening:
            bg = look(first.at(f - opening), **tone)
            if wide and f < opening + 26:
                fr = bg * min(1, (f - opening) / 14)
                fade = 1 - np.clip((f - opening - 3) / 22, 0, 1)
                draw(fr, big, W / 2, big_y, alpha=fade)
                draw(fr, small, W / 2, small_y, alpha=fade)
            else:
                fr = bg
            for (m, xs), (t0, each), (out, long) in ((a, when["a"], when["a_out"]), (b, when["b"], when["b_out"])):
                if t0 <= t < out + long:
                    draw(fr, type_on(m, xs, t, t0, each), W / 2, line_y, alpha=1 - np.clip((t - out) / long, 0, 1), shadow=0.55, blur=22)
            if wide and t > 9.1:
                label(fr, 0, np.clip((t - 9.1) / 0.8, 0, 1))
        yield fr
    first.close()
    days = [day_number(i) for i in photos]
    for j, item in enumerate(photos):
        pic = look(cover(still_of(item, 2600), W, H, item.get("focus") or (0.5, 0.42)), **tone)
        last = j == len(photos) - 1
        for k in range(per * (3 if last else 1)):
            nxt = days[j + 1] if not last else total
            day = total if last and k > per else round(days[j] + (nxt - days[j]) * k / per)
            fr = pic.copy()
            label(fr, max(1, min(total, day)))
            yield fr


# =============================================================================
# 2. WALL: you talking or working, your year floating round you, then fast
#    three-up flashes behind a giant year.
# =============================================================================
class Tile:
    def __init__(self, wall, t, first=False):
        self.w0, r = wall, wall["r"]
        W, H = wall["W"], wall["H"]
        self.t0, self.first = t, first
        side = r.choices("lrbt", [0.35, 0.35, 0.22, 0.08] if W > H else [0.2, 0.2, 0.32, 0.28])[0]
        if side in "lr":
            x, y = r.uniform(0.25, 0.48) * (-1 if side == "l" else 1), r.uniform(-0.46, 0.4)
        else:
            x, y = r.uniform(-0.4, 0.4), r.uniform(0.34, 0.48) * (1 if side == "b" else -1)
        self.x, self.y = x * W, y * H
        self.speed = r.choice([0.05, 0.07, 0.09, 0.12, 0.16])
        self.wide = r.random() < 0.25
        unit = W / 1920 if W > H else 1.05
        self.w = unit * (r.triangular(150, 290, 190) if self.wide else r.triangular(80, 200, 118))
        self.h = self.w * (r.choice([0.62, 0.68]) if self.wide else r.choice([1.25, 1.33, 1.6]))
        keep_x, keep_y = (0.17, 0.38) if W > H else (0.3, 0.27)          # leave the face and title clear
        if abs(self.x) - self.w / 2 < keep_x * W and abs(self.y) - self.h / 2 < keep_y * H:
            if abs(self.y) > 0.3 * H:
                self.y = np.sign(self.y) * (keep_y * H + self.h / 2)
            else:
                self.x = (np.sign(self.x) or 1) * (keep_x * W + self.w / 2)
        self.soft = r.choices([0, 1.6, 3.2, 6], [0.62, 0.2, 0.13, 0.05])[0]
        self.swap(t)

    def swap(self, t):
        r = self.w0["r"]
        pic = self.w0["next"](self.wide)
        self.im = Image.fromarray(film(cover(pic[0], self.w * 1.5, self.h * 1.5, pic[1]), 1.08).astype(np.uint8))
        self.change = t + r.uniform(0.45, 1.7)

    def draw(self, fr, t):
        H, W = fr.shape[:2]
        g = float(np.exp(self.speed * (t - self.t0)))
        w, h, x, y = round(self.w * g), round(self.h * g), W / 2 + self.x * g, H / 2 + self.y * g
        if x + w / 2 < 0 or x - w / 2 > W or y + h / 2 < 0 or y - h / 2 > H:
            return False
        if t >= self.change:
            self.swap(t)
        pad = 12 + round(self.soft * 2)
        im = self.im.resize((w, h), Image.LANCZOS)
        edge = im.resize((w + 2 * pad, h + 2 * pad))
        edge.paste(im, (pad, pad))
        m = Image.new("L", edge.size)
        ImageDraw.Draw(m).rectangle((pad, pad, w + pad - 1, h + pad - 1), fill=255)
        m = m.filter(ImageFilter.GaussianBlur(1.6 + self.soft))
        if self.soft:
            edge = edge.filter(ImageFilter.GaussianBlur(self.soft))
        a = 1 if self.first else min(1, (t - self.t0) / 0.13)
        paste(fr, np.asarray(edge), np.asarray(m).astype(np.float32) / 255 * a, x, y)
        return True


def paste(fr, im, m, cx, cy):
    h, w = m.shape
    H, W = fr.shape[:2]
    x, y = round(cx - w / 2), round(cy - h / 2)
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if x1 > x0 and y1 > y0:
        k = m[y0 - y:y1 - y, x0 - x:x1 - x, None]
        fr[y0:y1, x0:x1] = fr[y0:y1, x0:x1] * (1 - k) + im[y0 - y:y1 - y, x0 - x:x1 - x] * k


def film(a, light=1.0):
    return look(a, colour=0.94, contrast=0.28, tint=(1.0, 0.925, 0.80), light=0.93 * light)


def wall(p, W, H):
    r, year = random.Random(26), str(p["year"])
    items = p["photos"]
    pics = [(still_of(i, 1300), i.get("focus") or (0.5, 0.42)) for i in items]
    decks = {True: [], False: []}

    def nxt(wide):
        kind = [q for q in pics if (q[0].width > q[0].height) == wide] or pics
        if not decks[wide]:
            decks[wide] = r.sample(kind, len(kind))
        return decks[wide].pop()

    state = dict(r=r, W=W, H=H, next=nxt)
    tiles = sorted((Tile(state, 0, True) for _ in range(66)), key=lambda q: q.speed)
    you = p["you"]
    centre = Clip(you["file"], W, H, you.get("start", 0), you.get("focus") or (0.5, 0.5), 241) if is_video(you["file"]) else shot(you, W, H)
    cut = cutout.available() and you.get("cutout", True)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    glow = np.exp(-(((xx / W - 0.58) / 0.27) ** 2 + ((yy / H - 0.3) / 0.48) ** 2))[..., None]
    edge = np.clip(1.12 - (((xx / W - 0.49) / 0.52) ** 2 + ((yy / H - 0.46) / 0.64) ** 2), 0, 1)[..., None] ** 1.15
    fall = np.clip(1.25 - yy / H * 0.75, 0, 1)[..., None]
    big, _ = word(year, "Barlow", width=min(700, W * 0.6), track=0.02)
    thanks, _ = word(p["thanks"], "Barlow", width=min(700, W * 0.6), track=0.045)
    for f in range(241):
        t = f / FPS
        raw = centre.at(f)
        z = (0.76 + 0.165 * (f / 241) ** 1.25) if cut else 1 + 0.28 * (f / 241) ** 1.25       # cut out, you can sit further back in the room
        w, h = W / z, H / z
        if cut:                                                 # feet of the shot stay on the bottom edge
            pad = np.pad(raw, ((H // 3, 0), (W // 4, W // 4), (0, 0)), mode="edge")
            x0, y0 = W // 4 + (W - w) / 2, H // 3 + H - h - max(0, H - h) * 0.45
        else:
            pad, x0, y0 = raw, (W - w) / 2, (H - h) * 0.42
        box = (x0, y0, x0 + w, y0 + h)
        im = np.asarray(Image.fromarray(pad).resize((W, H), Image.BICUBIC, box=box))
        if cut:
            m = np.pad((cutout.mask(raw) * 255).astype(np.uint8), ((H // 3, 0), (W // 4, W // 4)))
            m = Image.fromarray(m).resize((W, H), Image.BICUBIC, box=box)
            m = np.asarray(m).astype(np.float32)[..., None] / 255
            a = im.astype(np.float32) / 255
            grey = (a @ LUMA)[..., None]
            room = np.clip(0.42 + grey * 0.5, 0, 1) ** 2 * np.array([0.86, 0.47, 0.15], np.float32) * (0.30 + 1.0 * glow) * fall
            person = (grey + (a - grey) * 0.95) ** 1.32 * np.array([0.84, 0.64, 0.46], np.float32)
            fr = np.clip(room * (1 - m) + person * m, 0, 1) * edge * 255
        else:
            fr = look(im, colour=0.85, contrast=0.35, tint=(0.95, 0.74, 0.52), light=0.8) * edge
        tiles = [q for q in tiles if q.draw(fr, t)]
        while len(tiles) < 70:
            tiles.append(Tile(state, t))
        w = (172 + 128 * (t / 8.03) ** 1.45) * (1 if W > H else 1.35)
        cy = H * (0.493 if W > H else 0.52)
        for m, dy, k in ((big, 0, 1), (thanks, 1, 1.08)):
            mm = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).resize((round(w * k), max(1, round(m.shape[0] * w * k / m.shape[1]))), Image.LANCZOS)).astype(np.float32) / 255
            draw(fr, mm, W / 2, cy + dy * (big.shape[0] * w / big.shape[1] / 2 + w * 0.085 + mm.shape[0] / 2), OFFWHITE)
        yield fr
    centre.close()
    # flashes: 2 or 3 frames each, mostly three-up, now and then one full frame
    huge, xs = word(year, "Barlow", width=866 if W > H else 820, track=0.015)
    ends = xs[1:] + [huge.shape[1]]
    n, f, j, bg = 606 - 241, 0, 0, None
    left = 0
    cols = 3
    while f < n:
        if left == 0:
            left = 2 if j % 2 else 3
            if j % 6 == 4:
                pic = nxt(W > H)
                bg = film(cover(pic[0], W, H, pic[1]))
            else:
                bg = black(W, H)
                for q in range(cols):
                    if W > H:
                        x0, x1 = q * W // cols, (q + 1) * W // cols
                        pic = nxt(False)
                        bg[:, x0:x1] = film(cover(pic[0], x1 - x0, H, pic[1]))
                    else:
                        y0, y1 = q * H // cols, (q + 1) * H // cols
                        pic = nxt(True)
                        bg[y0:y1] = film(cover(pic[0], W, y1 - y0, pic[1]))
            j += 1
        fr, g = bg.copy(), huge.copy()
        for q, start in enumerate((1, 7, 14, 23)[:len(xs)]):
            g[:, max(0, round(xs[q])):round(ends[q])] *= np.clip((f - start + 1) / 3, 0, 1)
        draw(fr, g, W / 2, H * 0.46, OFFWHITE)
        yield fr
        f, left = f + 1, left - 1


# =============================================================================
# 3. POSTCARDS: you in front while scenes slide in behind, the place name
#    unscrambles, a strip of fast scenes opens up, then the calm ones.
# =============================================================================
def travel(a):
    a = look(a, colour=0.86, contrast=0.45, light=0.9) / 255
    grey = (a @ LUMA)[..., None]
    a = a + (1 - grey) ** 2 * np.array([-0.012, 0.012, 0.018], np.float32) + grey ** 1.5 * np.array([0.03, 0.005, -0.085], np.float32)
    return np.clip(a * np.array([1.0, 0.985, 0.93], np.float32), 0, 1) * 255


def postcards(p, W, H):
    SW, SH = W, round(W * 0.75) if H > W else H
    top = (H - SH) // 2
    cut = cutout.available()

    def subject(item, n):
        c = shot(item, SW, SH, n=n)
        out = []
        for k in range(n):
            a = c.at(k)
            m = cutout.mask(a, person=item.get("person", True)) if cut else np.zeros((SH, SW), np.float32)
            m = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1))).astype(np.float32)[..., None] / 255
            out.append((a, m))
        c.close()
        return out

    def page(pic, y0=0, y1=None):
        fr = black(W, H)
        fr[top + y0:top + (SH if y1 is None else y1)] = pic[y0:y1]
        return fr

    you = subject(p["you"], 39)
    edges = [round(SW * k / 6) for k in range(7)]
    slides = [shot(i, edges[k + 1] - edges[k], SH, n=104) for k, i in enumerate((p["strips"] * 6)[:6])]
    arrive = [5, 10, 16, 20, 24, 28]
    for f in range(108):
        a, m = you[min(f, 38)]
        if f < 5:
            yield page(travel(a))
            continue
        bg = a.astype(np.float32).copy() if f < 39 else black(SW, SH)
        for k, s in enumerate(slides):
            if f >= arrive[k]:
                n = round((edges[k + 1] - edges[k]) * min(1, (f - arrive[k] + 1) / 3))
                bg[:, edges[k]:edges[k] + n] = s.at(f - arrive[k])[:, :n]
        bg = travel(bg)
        if f < 39:
            me = np.array([244, 240, 226], np.float32) if f >= 35 else travel(a)
            bg = bg * (1 - m) + me * m
        shut = round(SH / 2 * ease((f - 62) / 44)) if f >= 62 else 0
        yield page(bg, shut, max(shut + 1, SH - shut)) if shut * 2 < SH else black(W, H)
    close(*slides)

    place = p["place"].upper()
    f1 = font("Inter", 27, 650)
    small = Image.new("L", (W, 50))
    d = ImageDraw.Draw(small)
    L, Rr = round(W * 0.15), round(W * 0.825)
    words = (p.get("place_lead") or "moving postcards from").upper().split()
    spots = np.linspace(L, Rr, len(words)) if len(words) > 1 else [W / 2]
    for i, w in enumerate(words):
        d.text((spots[i], 25), w, font=f1, fill=255, anchor="lm" if i == 0 and len(words) > 1 else "rm" if i == len(words) - 1 and len(words) > 1 else "mm")
    small = np.asarray(small).astype(np.float32) / 255
    size = 92
    while sum(font("Cabin", size).getlength(c) if c != " " else 14 for c in place) > (Rr - L) * 0.92:
        size -= 2
    big = font("Cabin", size)

    def title(fr, f):
        step = min(11, max(0, (f - 114) // 4))
        rr = random.Random(step)
        s = [c if c == " " or f >= 156 or rr.random() < (step / 11) ** 1.6 else rr.choice("ABCDEFHJKLNTUVXZ23459") for c in place]
        wide = [big.getlength(c) if c != " " else 14 for c in s]
        gap = min((Rr - L - sum(wide)) / max(1, len(s) - 1), 60)
        x = W / 2 + (L + Rr - W) / 2 - (sum(wide) + gap * (len(s) - 1)) / 2
        im = Image.new("L", (W, 120))
        dd = ImageDraw.Draw(im)
        for c, w in zip(s, wide):
            dd.text((x, 95), c, font=big, fill=255, anchor="ls")
            x += w + gap
        a = min(1, (f - 111) / 4)
        draw(fr, small, W / 2, H / 2 - 30, OFFWHITE, a, shadow=0.35)
        draw(fr, np.asarray(im).astype(np.float32) / 255, W / 2, H / 2 + 45, OFFWHITE, a, shadow=0.35)

    for f in range(108, 180):
        fr = black(W, H)
        if f >= 112:
            title(fr, f)
        yield fr
    starts = [180, 187, 195, 203, 211, 219] + list(range(223, 405, 4))
    fast = p["scenes"]
    cur, j = None, -1
    for f in range(180, 405):
        while j + 1 < len(starts) and f >= starts[j + 1]:
            j += 1
            if cur:
                cur.close()
            item = dict(fast[j % len(fast)])
            item["start"] = item.get("start", 0.3) + 1.3 * (j // len(fast))
            cur = shot(item, SW, SH, n=10)
        x = (f - 180) / 224
        half = max(10, round(SH / 2 * (0.02 + 0.98 * (x if x < 0.35 else 0.35 + 0.65 * ease_out((x - 0.35) / 0.65)))))
        fr = page(travel(cur.at(f - starts[j])), SH // 2 - half, SH // 2 + half)
        title(fr, f)
        yield fr
    if cur:
        cur.close()
    calm, pops = p["calm"], {q.get("over", i + 1): q for i, q in enumerate(p.get("pops", []))} if cut else {}
    for i, item in enumerate(calm):
        last = i == len(calm) - 1
        n = 46 if last else 28
        s, pop = shot(item, SW, SH, n=n), None
        if i in pops:
            pop = subject(pops[i], n - 12)
        for k in range(n):
            bg = travel(s.at(k))
            if pop and k >= 12:
                a, m = pop[k - 12]
                bg = bg * (1 - m) + travel(a) * m
            yield page(bg)
        s.close()


# =============================================================================
# 4. GRID: "2026, from my camera roll". Photos shrink into six two-month boxes.
# =============================================================================
def grid(p, W, H):
    paper, ink = np.array([238, 236, 227], np.float32), (43, 38, 32)
    page = black(W, H) + paper
    page += np.random.default_rng(1).normal(0, 1.2, (H, W, 1)).astype(np.float32)

    def put(text, size, x, y, right=False):
        f = font("RedHatMono", size, 400)
        im = Image.new("L", (W, 90))
        ImageDraw.Draw(im).text((x, 60), text, font=f, fill=255, anchor="rs" if right else "ls")
        draw(page, np.asarray(im).astype(np.float32) / 255, W / 2, y - 15, ink)

    put(f"{p['year']},", 37, 82, 288)
    put(p["tagline"], 32, 995, 319, True)
    bw, bh, cells = 422, 316, []
    for i in range(6):
        x, y = (81, 574)[i % 2], (423, 903, 1383)[i // 2]
        put(f"{MONTHS[i * 2]} - {MONTHS[i * 2 + 1]}".lower(), 27, x, y - 20)
        cells.append((x + bw / 2, y + bh / 2))
    short = ["jan - feb", "mar - apr", "may - june", "july - aug", "sept - oct", "nov - dec"]
    tag = [line(s, font("Inter", 58, 330)) for s in short]
    items = in_order(p["photos"])
    for _ in range(4):
        yield page.copy()
    for i in range(6):
        mine = [q for q in items if (int(q["date"][5:7]) - 1) // 2 == i]
        if not mine:
            continue
        keep = next((q for q in mine if q.get("keep")), mine[-1])
        run = [q for q in mine if q is not keep][:12] + [keep]
        n = len(run) * 3
        for j, item in enumerate(run):
            pic = cover(still_of(item, 1500), 1080, 810, item.get("focus") or (0.5, 0.42))
            for k in range(3):
                g = (j * 3 + k) / max(1, n - 1)
                w = 1080 + (bw - 1080) * g
                h = w * bh / bw
                cx, cy = W / 2 + (cells[i][0] - W / 2) * g, 957 + (cells[i][1] - 957) * g
                fr = page.copy()
                paste(fr, np.asarray(pic.resize((round(w), round(h)), Image.LANCZOS)), np.ones((round(h), round(w)), np.float32), cx, cy)
                if j < len(run) - 1:
                    m = Image.fromarray((tag[i] * 255).astype(np.uint8))
                    m = np.asarray(m.resize((round(m.width * w / 1080), round(m.height * w / 1080)), Image.LANCZOS)).astype(np.float32) / 255
                    draw(fr, m, cx, cy, shadow=0.8, blur=5)
                yield fr
        paste(page, np.asarray(pic.resize((bw, bh), Image.LANCZOS)), np.ones((bh, bw), np.float32), *cells[i])
        for _ in range(3):
            yield page.copy()
    for _ in range(50):
        yield page.copy()


# =============================================================================
# 5. FILL: the year drawn on one digit at a time, made of your photos.
# =============================================================================
def fill(p, W, H):
    year, wide = str(p["year"]), W > H
    items = in_order(p["photos"])
    rows = [year] if wide else [year[:2], year[2:]]
    digits = []
    gap = W * 0.015
    dh = H * 0.62 if wide else H * 0.30
    for r_, row in enumerate(rows):
        ms = [word(c, "Anton", height=dh)[0] for c in row]
        x = W / 2 - (sum(m.shape[1] for m in ms) + gap * (len(ms) - 1)) / 2
        for m in ms:
            digits.append((m, x + m.shape[1] / 2, H / 2 if wide else H / 2 + (r_ - 0.5) * (dh + gap * 2)))
            x += m.shape[1] + gap
    k, made = 0, []
    for m, cx, cy in digits:                                   # a small collage inside each digit
        h, w = m.shape
        im = Image.new("RGB", (w, h))
        cols, nrows = 2, 4
        for q in range(cols * nrows):
            it = items[k % len(items)]
            k += 1
            x0, x1, y0, y1 = q % cols * w // cols, (q % cols + 1) * w // cols, q // cols * h // nrows, (q // cols + 1) * h // nrows
            im.paste(cover(still_of(it, 900), x1 - x0, y1 - y0, it.get("focus") or (0.5, 0.42)), (x0, y0))
        yy, xx = np.mgrid[0:h, 0:w]
        sweep = (np.arctan2(xx - w / 2, -(yy - h / 2)) / (2 * np.pi)) % 1     # clockwise wipe from twelve o'clock
        made.append((look(im, colour=1.08, contrast=0.12), m, sweep.astype(np.float32), cx, cy))
    each, draw_on = 27, 20
    n = each * len(made) + 24
    for f in range(n):
        fr = black(W, H)
        for i, (im, m, sweep, cx, cy) in enumerate(made):
            g = ease((f - i * each) / draw_on) * 1.04
            if g > 0:
                paste(fr, im, m * np.clip((g - sweep) / 0.04, 0, 1), cx, cy)
        yield fr
    base = fr.copy()                                          # dive through the year into the photos
    for f in range(12):
        z = 1 + 9 * ease(f / 11) ** 2
        w, h = W / z, H / z
        cx, cy = made[-1][3] - made[-1][1].shape[1] * 0.28, made[-1][4]
        yield np.asarray(Image.fromarray(np.clip(base, 0, 255).astype(np.uint8)).resize((W, H), Image.BICUBIC, box=(max(0, min(W - w, cx - w / 2)), max(0, min(H - h, cy - h / 2)), max(0, min(W - w, cx - w / 2)) + w, max(0, min(H - h, cy - h / 2)) + h))).astype(np.float32)
    beat = int(p.get("frames_per_photo", 8))
    for j, item in enumerate(items):
        long = beat if j < len(items) - 1 else 45
        s = shot(item, W, H, 0.002, long)
        for q in range(long):
            yield look(s.at(q), colour=1.08, contrast=0.12)
        s.close()


# =============================================================================
# 6. FRAMES: each picture shrinks into a small tile that stays inside the next.
# =============================================================================
def frames(p, W, H):
    r = random.Random(7)
    items = in_order(p["photos"])
    f1 = font("Inter", 44, 400)
    left, right = line(p["frames_text"][0], f1), line(p["frames_text"][1], f1)

    def words(fr):
        y = H * 0.5
        draw(fr, left, W * 0.045 + left.shape[1] / 2 - 20, y, shadow=0.45)
        draw(fr, right, W * 0.955 - right.shape[1] / 2 + 20, y, shadow=0.45)
        return fr

    hold, move = int(p.get("hold", 13)), 21
    now = look(cover(still_of(items[0], 2600), W, H, items[0].get("focus") or (0.5, 0.42)), colour=1.03)
    for _ in range(18):
        yield words(now.copy())
    spots = [(0.76, 0.75), (0.24, 0.26), (0.78, 0.24), (0.25, 0.76), (0.72, 0.68), (0.3, 0.2)]
    for i, item in enumerate(items[1:]):
        nxt = look(cover(still_of(item, 2600), W, H, item.get("focus") or (0.5, 0.42)), colour=1.03)
        im = Image.fromarray(now.clip(0, 255).astype(np.uint8))
        sx, sy = item.get("tile") or spots[i % len(spots)]
        size = r.uniform(0.2, 0.27)
        for k in range(1, move + 1):
            g = 1 - (1 - k / move) ** 3.2
            z = 1 + (size - 1) * g
            fr = nxt.copy()
            w, h = max(2, round(W * z)), max(2, round(H * z))
            paste(fr, np.asarray(im.resize((w, h), Image.LANCZOS)), np.ones((h, w), np.float32), W / 2 + (sx * W - W / 2) * g, H / 2 + (sy * H - H / 2) * g)
            if k == move:
                now = fr
            yield words(fr.copy())
        for _ in range(hold if i < len(items) - 2 else 45):
            yield words(now.copy())


# =============================================================================
# 7. MONTHS: one shot per month on the beat, with the month in big type.
# =============================================================================
def months(p, W, H):
    items = in_order(p["photos"])
    beat = int(p.get("frames_per_photo", 36))
    big, _ = word(str(p["year"]), "Inter", width=W * 0.72 if W < H else W * 0.4, weight=800, track=-0.05)
    first = shot(items[0], W, H, n=1)
    for f in range(36):
        fr = look(first.at(0), colour=0.6, light=0.45)
        draw(fr, big, W / 2, H / 2, alpha=min(1, f / 5))
        yield fr
    first.close()
    size = H * 0.085 if W < H else H * 0.13
    for item in items:
        s = shot(item, W, H, 0.0012, beat)
        name = MONTHS[int(item["date"][5:7]) - 1][:3].upper()
        m, _ = word(name, "Inter", height=size, weight=800, track=-0.045)
        cap = line(item["caption"], font("Inter", 40, 500)) if item.get("caption") else None
        for k in range(beat):
            fr = look(s.at(k), colour=1.04, contrast=0.08)
            up = ease_out(k / 7)
            y = H * (0.76 if W < H else 0.84)
            draw(fr, m, W * 0.075 + m.shape[1] / 2, y + 40 * (1 - up), alpha=up, shadow=0.4, blur=18)
            if cap is not None:
                draw(fr, cap, W * 0.075 + cap.shape[1] / 2 - 28, y + size * 0.5 + 45, alpha=ease_out((k - 4) / 7), shadow=0.5)
            yield fr
        s.close()
    end = line(p["goodbye"], font("Inter", 62, 600))
    for f in range(45):
        fr = black(W, H)
        draw(fr, end, W / 2, H / 2, alpha=min(1, f / 8))
        yield fr


# =============================================================================
# 8. EVERYDAY: one second from each day or week, dated, with its own sound.
# =============================================================================
def everyday(p, W, H):
    f1, f2 = font("Inter", 38, 500), font("Inter", 46, 750)
    for item in in_order(p["photos"]):
        s = shot(item, W, H, n=FPS)
        d = date.fromisoformat(item["date"][:10])
        stamp = line(f"{calendar.month_abbr[d.month].upper()} {d.day:02d} {d.year}", f2)
        cap = line(item["caption"], f1) if item.get("caption") else None
        y = H * (0.79 if W < H else 0.9)
        for k in range(FPS):
            fr = look(s.at(k), colour=1.03)
            draw(fr, stamp, W * 0.06 + stamp.shape[1] / 2 - 28, y, shadow=0.55)
            if cap is not None:
                draw(fr, cap, W * 0.06 + cap.shape[1] / 2 - 28, y - 58, shadow=0.55)
            yield fr
        s.close()


# =============================================================================
# 9. CREDITS: the months spin past, then your year plays as a film with the
#    credits rolling over it.
# =============================================================================
def credits(p, W, H):
    glow = (214, 246, 232)
    year = line(str(p["year"]), font("MontserratItalic", 104 if W < H else 120, 500))
    names = [line(m, font("MontserratItalic", 84 if W < H else 96, 800)) for m in MONTHS]
    halo = [np.asarray(Image.fromarray((np.pad(n, 40) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(20))).astype(np.float32) / 255 for n in names]
    small = font("MontserratItalic", 36, 400)
    lx, rx = (W * 0.24, W * 0.67) if W < H else (W * 0.3, W * 0.62)
    for f in range(105):
        fr = black(W, H) + np.array([3, 4, 12], np.float32)
        pos = 11 * ease_out(f / 78)
        fade = 1 - np.clip((f - 95) / 10, 0, 1)
        draw(fr, year, lx, H / 2 - 18, glow, fade)
        fr[round(H / 2 + 46):round(H / 2 + 49), round(lx - 130):round(lx + 130)] = np.array(glow) * 0.6 * fade
        draw(fr, line(f"{round(100 * min(1, (pos + 1) / 12))}%", small), lx - 85, H / 2 + 80, glow, 0.7 * fade)
        for i in range(12):
            off = i - pos
            if abs(off) < 2.4:
                a = max(0, 1 - abs(off) / 1.9) ** 1.5 * fade
                tilt = Image.fromarray((names[i] * 255).astype(np.uint8)).rotate(-off * 14, expand=True, resample=Image.BICUBIC)
                if abs(off) < 0.6:
                    draw(fr, halo[i], rx + abs(off) * 40, H / 2 + off * 150, glow, 0.45 * a)
                draw(fr, np.asarray(tilt).astype(np.float32) / 255, rx - abs(off) * 40, H / 2 + off * 150, glow, a)
        yield fr
    items = in_order(p["photos"])
    beat = int(p.get("frames_per_photo", 34))
    total = beat * len(items) + 30
    head, body = font("Inter", 34, 700), font("Inter", 34, 400)
    rows = [(p["film_title"].upper(), font("InstrumentSerif", 92), 190)]
    for role, who in p["credits"]:
        rows.append((role.upper(), font("Inter", 24, 500), 50))
        for i, n in enumerate(who if isinstance(who, list) else [who]):
            rows.append((n, head if i == 0 else body, 50))
        rows.append(("", body, 62))
    roll = Image.new("L", (W, sum(q[2] for q in rows) + 200))
    d, y = ImageDraw.Draw(roll), 120
    for text, f1, step in rows:
        d.text((W / 2, y), text, font=f1, fill=255, anchor="ms")
        y += step
    roll = np.asarray(roll).astype(np.float32) / 255
    speed = (H * 0.72 + roll.shape[0]) / total
    f = 0
    for j, item in enumerate(items):
        last = j == len(items) - 1
        s = shot(item, W, H, 0.0008, beat + 30)
        for k in range(beat + (30 if last else 0)):
            fr = look(s.at(k), colour=0.78, contrast=0.4, tint=(0.86, 0.97, 0.94), light=0.72)
            if last:
                fr *= 1 - np.clip((k - beat) / 28, 0, 1)
            y = H * 0.72 - f * speed
            draw(fr, roll, W / 2, y + roll.shape[0] / 2, (245, 246, 240), 0.95, shadow=0.45)
            yield fr
            f += 1
        s.close()


# =============================================================================
# 10. SCRAPBOOK: your prints taped to a table, the camera wandering over them.
# =============================================================================
def torn(w, h, r, colour=(236, 238, 241)):
    m = Image.new("L", (w, h))
    pts, step = [], 22
    for x in range(0, w, step):
        pts.append((x, r.uniform(4, 20)))
    for y in range(0, h, step):
        pts.append((w - r.uniform(4, 20), y))
    for x in range(w, 0, -step):
        pts.append((x, h - r.uniform(4, 20)))
    for y in range(h, 0, -step):
        pts.append((r.uniform(4, 20), y))
    ImageDraw.Draw(m).polygon(pts, fill=255)
    im = Image.new("RGB", (w, h), colour)
    im.putalpha(m)
    return im


def scrapbook(p, W, H):
    r = random.Random(12)
    items = in_order(p["photos"])[:14]
    cols = 2
    cw, ch = 860, 1000
    rows = -(-len(items) // cols)
    CW, CH = cols * cw + 360, rows * ch + 560
    bg = cover(still_of(p.get("table") or items[0], 1600), CW, CH).filter(ImageFilter.GaussianBlur(26))
    table = Image.fromarray(look(bg, colour=0.6, light=0.5).astype(np.uint8)).convert("RGBA")

    def lay(im, cx, cy, angle, shade=0.55):
        im = im.rotate(angle, expand=True, resample=Image.BICUBIC)
        sh = Image.new("RGBA", (im.width + 80, im.height + 80))
        sh.paste((0, 0, 0, 255), (40, 40), im.getchannel("A").point(lambda v: round(v * shade)))
        sh = sh.filter(ImageFilter.GaussianBlur(16))
        table.alpha_composite(sh, (max(0, round(cx - sh.width / 2 + 8)), max(0, round(cy - sh.height / 2 + 18))))
        table.alpha_composite(im, (max(0, round(cx - im.width / 2)), max(0, round(cy - im.height / 2))))

    lay(torn(CW - 200, CH - 200, r), CW / 2, CH / 2, 0.6)
    head = Image.new("RGBA", (1100, 260))
    ImageDraw.Draw(head).text((550, 130), p["scrap_title"], font=font("Caveat", 190, 700), fill=(40, 36, 32, 255), anchor="mm")
    table.alpha_composite(head, (CW // 2 - 550, 130))
    centres = []
    for i, item in enumerate(items):
        cx, cy = 180 + (i % cols + 0.5) * cw + r.uniform(-28, 28), 430 + (i // cols + 0.5) * ch + (60 if i % cols else -30) + r.uniform(-20, 20)
        angle = r.uniform(-6, 6)
        pic = still_of(item, 1500)
        focus = item.get("focus") or (0.5, 0.42)
        kind = i % 3
        text = item.get("caption") or f"{MONTHS[int(item['date'][5:7]) - 1].lower()}"
        if kind < 2:                                       # instant print with a handwritten line
            w, h = (700, 680) if kind == 0 else (640, 760)
            card = Image.new("RGBA", (w + 60, h + 170), (251, 251, 252, 255))
            card.paste(cover(pic, w, h, focus), (30, 30))
            d = ImageDraw.Draw(card)
            size = 78
            while font("Caveat", size, 600).getlength(text) > w and size > 30:
                size -= 4
            d.text((card.width / 2, h + 100), text, font=font("Caveat", size, 600), fill=(45, 42, 48, 255), anchor="mm")
        else:                                              # torn edge print with a paper label
            card = torn(740, 860, r, (252, 252, 253))
            inner = torn(700, 820, r)
            photo = cover(pic, 700, 820, focus).convert("RGBA")
            photo.putalpha(inner.getchannel("A"))
            card.alpha_composite(photo, (20, 20))
            f1 = font("Caveat", 70, 600)
            tag = torn(min(680, round(f1.getlength(text)) + 90), 104, r, (238, 226, 178))
            ImageDraw.Draw(tag).text((tag.width / 2, 52), text, font=f1, fill=(50, 44, 36, 255), anchor="mm")
            card.alpha_composite(tag, (max(0, 700 - tag.width), 720))
        lay(card, cx, cy, angle)
        tape = Image.new("RGBA", (210, 62), (226, 208, 160, 205))
        lay(tape, cx + r.uniform(-60, 60), cy - card.height / 2 + 4, r.uniform(-9, 9), 0.2)
        centres.append((cx, cy, angle))
    base = table.convert("RGB")
    whole = max(CW / W, CH / H)
    pad = Image.new("RGB", (round(whole * W * 1.02), round(whole * H * 1.02)), (18, 17, 16))
    blur = cover(base, pad.width, pad.height).filter(ImageFilter.GaussianBlur(60))
    pad.paste(Image.fromarray((np.asarray(blur) * 0.45).astype(np.uint8)))
    ox, oy = (pad.width - CW) // 2, (pad.height - CH) // 2
    pad.paste(base, (ox, oy))
    close_up = 930 / W if W < H else 1150 / H
    stops = [(CW / 2, 520 if W < H else 420, 1.75 if W < H else 1.4, 0.0)] + [(x, y, close_up, a) for x, y, a in centres] + [(CW / 2, CH / 2, whole, 0.0)]

    def view(cx, cy, scale, angle):
        w, h = W * scale, H * scale
        cx = min(max(cx + ox, w / 2), pad.width - w / 2)
        cy = min(max(cy + oy, h / 2), pad.height - h / 2)
        c, s = np.cos(np.radians(angle)) * scale, np.sin(np.radians(angle)) * scale
        # one affine step: where each output pixel comes from on the table
        src = pad if scale < 1.6 else small[min(small, key=lambda q: abs(q - scale))]
        k = 1 if src is pad else src.width / pad.width
        return np.asarray(src.transform((W, H), Image.AFFINE, (c * k, -s * k, (cx - c * W / 2 + s * H / 2) * k, s * k, c * k, (cy - s * W / 2 - c * H / 2) * k), Image.BICUBIC)).astype(np.float32)

    small = {q: pad.resize((round(pad.width / q), round(pad.height / q)), Image.LANCZOS) for q in (1.6, 2.4, 3.6, 5.0)}
    move, hold = 13, int(p.get("hold", 17))
    for i, (x, y, s, a) in enumerate(stops):
        n = 30 if i == 0 else 60 if i == len(stops) - 1 else hold
        for k in range(n):
            drift = 1 - 0.0012 * k
            yield view(x, y, s * drift, a * 0.6)
        if i < len(stops) - 1:
            x2, y2, s2, a2 = stops[i + 1]
            e = 1 - 0.0012 * (n - 1)
            long = move if i < len(stops) - 2 else 26
            for k in range(1, long):
                g = ease(k / long)
                lift = 1 + 0.16 * np.sin(np.pi * g)
                yield view(x + (x2 - x) * g, y + (y2 - y) * g, (s * e + (s2 - s * e) * g) * lift, (a + (a2 - a) * g) * 0.6)


# name: (function, shapes it suits, photos it wants, fewest photos, one line)
STYLES = {
    "counter": (counter, ("tall", "wide"), 100, 40, "Thank you 2026: a day counter over a photo every five frames"),
    "wall": (wall, ("wide", "tall"), 80, 30, "You in the middle with your year floating round you, then fast flashes"),
    "postcards": (postcards, ("tall",), 24, 8, "Moving postcards from one trip, with you cut out in front"),
    "grid": (grid, ("tall",), 66, 12, "2026, from my camera roll: photos shrink into six boxes"),
    "fill": (fill, ("tall", "wide"), 36, 12, "A giant 2026 made of your photos, then straight through it"),
    "frames": (frames, ("tall", "wide"), 14, 6, "2026 in frames: each picture shrinks inside the next one"),
    "months": (months, ("tall", "wide"), 12, 6, "One shot per month with the month in big type"),
    "everyday": (everyday, ("tall", "wide"), 45, 10, "One second a day or a week, dated, with the real sound"),
    "credits": (credits, ("wide", "tall"), 14, 6, "Your year as a film, your people in the rolling credits"),
    "scrapbook": (scrapbook, ("tall", "wide"), 12, 6, "Your prints taped into a scrapbook, camera wandering over them"),
}
