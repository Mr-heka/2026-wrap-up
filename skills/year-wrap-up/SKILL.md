---
name: year-wrap-up
description: "Make a year wrap-up video from the user's own camera roll. Finds the photos and clips for them (by tagged person, album, trip, month), then renders one of ten recap videos: day counter, photo wall, moving postcards, camera roll grid, giant 2026, 2026 in frames, one shot a month, one second everyday, film credits, scrapbook. Use when the user says wrap up, year in review, 2026 recap, year recap, recap video, camera roll video, photo dump video, or asks to find photos of someone for a video."
---

# Year wrap-up

You find the footage, the user approves it, you render the video. The user should not have to hunt for a single photo.

Run every command yourself from this skill's `scripts/` folder. Everything stays on this computer. Nothing in the photo library is ever changed, moved or deleted.

## 1. Show the guide, then ask three things

Most people have no idea what to ask for, so show them first. Make the picture guide:

```bash
uv run recap.py guide
```

It prints the path of one page: ten numbered templates that move, what happens in each, the five steps, and a message that writes itself as they choose. Show it before you ask anything:

- **If you can publish an artifact** (Claude Code, the Claude app): publish that file as it is, as a private page, titled "Your 2026 wrap-up video", and give them the link. Never retype the page. If your tool wants an `index.html`, or only takes files from the folder you are in, make it there with `--work .` and serve it as `index.html`. Keep the link: later you update that same page.
- **Otherwise** (Codex, a plain terminal, or publishing is refused): run it with `--open`, which opens it in their browser.

Then say, in two or three lines: pick a template by number, tell me who it's about, tell me who to leave out. Offer to choose for them. If their message already names a template, they have seen the guide: don't show it again, just ask for what's missing.

A number means that template: 1 counter, 2 wall, 3 postcards, 4 grid, 5 fill, 6 frames, 7 months, 8 everyday, 9 credits, 10 scrapbook.

What you need to know:

1. Which video? For postcards, which trip: a place, an album or the dates. Offer your pick if they are unsure: **counter** for a whole year, **postcards** for one trip, **months** if they have few photos.
2. Who is it about? Just them, them and someone, the whole family. Ask for the names as they appear in their Photos app, theirs too: "me" can't be searched.
3. Anyone or anything to leave out? An ex, children's faces, a workplace, something not announced yet. Ask for a person's name ("my ex" can't be searched either), and look for them yourself in the sheet, because `--without` only catches tagged pictures.

Skip any question they have already answered. Then get going.

**Keep them in the picture.** When it's their turn, say the one thing to do and give them words they can reply with, like "Swap 4 and 12, the rest are good". Update the same guide page twice, using the step numbers on the page:

```bash
uv run recap.py guide --step 2 --video 3 --say "Switch on Full Disk Access, then quit and reopen this app."   # only if Photos is blocked
uv run recap.py guide --step 4 --video 3 --say "Look at the photos I sent in our chat, then tell me which numbers to swap."
```

Every picture on the sheet has its own number, so they can answer by number. Only stock pictures go on that page. Never add the user's photos to it.

## 2. Find the footage

```bash
uv run find.py scan --year 2026
uv run find.py people
uv run find.py sheet --person "Sam" --best 80
```

The first scan needs permission to read Photos. If it is blocked, the message says exactly which switch to turn on.

- **Names found:** use `--person`. Repeat it for more people. `--together` keeps pictures with two or more people. `--without "Name"` leaves someone out.
- **No names on this computer:** very common, the tags live on the phone. Offer both ways and let them choose:
  - They tell you what the person looks like, or send one photo of them, and you look for that person yourself: `sheet --best 480` gives six sheets across the whole year. Quickest for them.
  - The album trick in [find-footage.md](references/find-footage.md). A minute on their phone, and the surest.
- **Albums full of saved, AI or work pictures** (`find.py albums` lists them): `--without-album "Name"`.
- **Windows, Linux, Android, or no Photos library:** copy the photos into a folder and scan with `--folder PATH`.

[find-footage.md](references/find-footage.md) has the shot list for each video and every filter.

## 3. Draft it, then look

```bash
uv run find.py draft --style counter --person "Sam"
uv run recap.py sheet "~/Movies/Year wrap-up/counter.json"
```

`draft` picks a full set across the year, brings the originals down from iCloud, skips dark and blurry shots and writes the plan. It is a first pass, not the answer. **Open the sheet and look at every picture yourself.** Expect to swap a good part of it. Never pass it on with "looks fine". Swap out:

- people who are not who the user asked for (tags are sometimes wrong)
- anything they asked to leave out, and near repeats
- screens, paperwork, number plates, addresses, medical photos, anything private
- children, when asked: `--no-kids` misses some
- anyone undressed or in underwear, unless the user picked it
- AI pictures, graphics, adverts, product shots, empty rooms
- in `counter`, an opening clip where you can hardly see the person, or a last photo where the counter sits on a face (it stays up longest, across the middle)
- dull filler when the scan has something better: search with `--label beach`, `--place`, `--month 6`

`uv run find.py get ID ID` fetches replacements and prints entries to paste into the plan. The plan's words and settings are in [styles.md](references/styles.md).

**Before you render, show the user the sheet and the words that will be on screen** (it prints them, including any names in the credits), and name anything they should decide: children, a pregnancy, someone else's face up close, someone undressed. Wait for their yes. They know who is happy to be posted.

## 4. Preview, then render

```bash
uv run recap.py check PLAN
uv run recap.py preview PLAN
uv run recap.py render PLAN
```

Open the preview picture. Check that faces are not cropped, titles are readable, and the person in the middle is the right one. Fix the plan (`focus`, `start`, a different photo) and preview again. Then render. It takes a few minutes.

Watch the result back at a few points before you hand it over.

## 5. Hand it over

Give them the file, in one or two sentences, and tell them:

- The video is silent on purpose (except `everyday`, which keeps the real sound). Add the song inside Instagram or TikTok, so it is licensed and people can find it. [styles.md](references/styles.md) says which kind of song suits each one.
- On a Mac, AirDrop it to the phone to post.

Offer one next thing: the same photos in a second style takes only a few minutes.

## If something goes wrong

| What you see | What to do |
|---|---|
| Photos library is blocked | Turn on Full Disk Access for the app you are running in, quit and reopen it |
| `Automation` message | Turn on Photos under Privacy & Security > Automation for the same app |
| Some originals will not download | `draft` already picks others. If many fail, open Photos, check iCloud is syncing, run it again |
| Fewer photos than the video wants | Widen the filters, add `--folder` with photos from friends, or pick `months`, `frames` or `scrapbook` |
| A face is cut off | Set `"focus": [0.5, 0.3]` on that photo: across, then down, 0 to 1 |
| `uv` is missing | Follow SETUP.md step 1 |

Made by Selr AI.
