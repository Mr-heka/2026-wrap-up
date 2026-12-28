# Finding the footage

## What each video needs

| Video | Look for |
|---|---|
| counter | About 100 photos from all year, plus one opening clip of the person, 7 seconds or longer, calm and well lit |
| wall | One clip of the person talking, working or sitting still, 8 seconds or longer, with the head clear of the edges. About 80 photos, mixed tall and wide |
| postcards | One trip. A clip of the person, waist up, against anything. 8 to 24 scenery clips: water, roads, mountains, streets, food |
| grid | About 11 photos for each pair of months. The last one in each pair stays on screen, so make it the best (`"keep": true`) |
| fill | About 36 bright, colourful photos |
| frames | About 14 of the strongest photos |
| months | One strong photo or clip for each month |
| everyday | 30 to 60 clips with nice real sound: laughing, waves, a street, a song in the car |
| credits | About 14 clips that feel like film scenes: walking away, driving, looking out a window, wide views |
| scrapbook | 12 to 14 photos of people and places, with a short caption for each if they have one |

A good year has range. Aim for people, places, food, work, home, pets, sport and one or two silly ones, not forty selfies.

## Finding one person

The Photos app groups faces, and the user has probably named the important ones.

1. `uv run find.py people` lists the names and how often each appears.
2. `uv run find.py sheet --person "Sam"` shows them. Check it really is Sam.
3. Add `--person "Alex"` for either of them, or `--together` for pictures with company.

**No names showing?** Names often stay on the phone. Walk the user through this on their iPhone:

1. Open **Photos**, go to **People & Pets** and tap the person. If they have no name yet, add one.
2. Tap **Select**, choose the pictures (drag a finger to select many), then add them to a **new album** called `Wrap up`.
3. With iCloud Photos on, the album reaches the Mac by itself, usually within a few minutes. Scan again and use `--album "Wrap up"`.

**No iCloud Photos?** Select the same pictures on the phone, AirDrop them to the computer, put them in one folder and run `scan --folder PATH`. In the iPhone share sheet, tap **Options** and switch on **All Photos Data** so the dates come along.

**Android or Google Photos:** open the person in Google Photos, add them to an album, download the album on a computer, unzip it and scan the folder.

## Filters

These work with both `sheet` and `draft`, and can be combined.

| Filter | Does |
|---|---|
| `--person NAME` | Only this tagged person. Repeat for more |
| `--together` | Two or more people in it |
| `--without NAME` | Leaves out anything this tagged person is in |
| `--no-kids` | Leaves out pictures Photos has labelled as children. It misses some, so still look |
| `--album NAME` | One album |
| `--place "New Zealand"` | One place. `find.py places` lists them |
| `--label beach` | What is in the picture: beach, dog, food, sunset, snow |
| `--kind video` | Only clips, or `photo` |
| `--after 2026-03-01 --before 2026-03-20` | A date range |
| `--month 6` | One month |
| `--skip ID ID` | Leaves these out |
| `--best 80` | For `sheet`: the best 80, spread over the year |

`--without` and `--no-kids` rely on tags. Someone nobody has tagged will not be caught, so always look at the sheet.

Photos from friends or a second phone: `scan --folder PATH --add` puts them in with the rest.

From the Photos library, hidden and deleted photos, screenshots, receipts and documents are left out before anything is looked at. From a plain folder, only hidden files and screenshots are, because a folder has no labels. If a folder might hold private papers, ask the user to take them out first.

## Permissions on a Mac

- **Full Disk Access** lets the scan read the library. System Settings > Privacy & Security > Full Disk Access, switch on the app you are running in, then quit and reopen it.
- **Automation > Photos** lets the Photos app hand over originals that live in iCloud. macOS asks the first time.

The user can switch both off again afterwards.
