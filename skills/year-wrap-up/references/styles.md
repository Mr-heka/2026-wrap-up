# The ten videos

All are 30 frames a second. Tall is 1080x1920 for Reels and TikTok, wide is 1920x1080.

| Video | What happens | Shape | Length | Sound that suits it |
|---|---|---|---|---|
| counter | Big title, one slow shot, then a photo every five frames while a day counter runs to 365 | tall, wide | 27 s with 100 photos | A song that builds, with the drop about 10 seconds in |
| wall | The person in the middle, their year floating round them, then fast three-photo flashes | wide, tall | 20 s | Warm and nostalgic, with the beat landing at 8 seconds |
| postcards | The person in front while scenes slide in behind, the place name unscrambles, then the trip plays | tall | 20 s | Something cinematic from the place |
| grid | "2026, from my camera roll": photos shrink into six two-month boxes | tall | 9 to 12 s | Soft and quick |
| fill | A giant 2026 draws itself out of their photos, then the camera dives through it | tall, wide | 15 s | Fast, with a clear beat |
| frames | Each picture shrinks into a small tile inside the next one | tall, wide | 17 s | Slow and dreamy |
| months | One shot per month, with the month in big type | tall, wide | 17 s | A steady beat, about 100 beats a minute |
| everyday | One second per clip, dated, with the real sound | tall, wide | 1 s a clip | None needed |
| credits | The months spin past, then the year plays as a film with their people in the credits | wide, tall | 20 s | An end-of-film song |
| scrapbook | Their prints taped into a scrapbook, the camera wandering over them | tall, wide | 15 s | Acoustic |

## The plan file

`draft` writes it. Change it by hand after that.

```json
{
 "style": "counter", "year": 2026, "shape": "tall",
 "opening": {"file": "media/A1B2C3.mov", "start": 4.0},
 "photos": [
  {"file": "media/D4E5F6.heic", "date": "2026-01-14", "focus": [0.5, 0.35]}
 ],
 "lines": ["The best one", "Yet..."]
}
```

For any picture: `file`, `date` (YYYY-MM-DD), `focus` (where the important part is: across then down, 0 to 1), `start` (for clips, the second to begin on), `caption` (months, everyday, scrapbook).

| Video | Extra settings, with the default |
|---|---|
| counter | `opening`, `title_word` "MOMENT", `lines` ["The best one", "Yet..."], `counter_text` "Thank you 2026", `frames_per_photo` 5 |
| wall | `you`, `thanks` "THANK YOU" |
| postcards | `you`, `strips` (6), `scenes`, `calm` (7), `place`, `place_lead` "moving postcards from", `pops` (someone cut out over a calm scene: add `"over": 2`) |
| grid | `tagline` "from my camera roll", `"keep": true` on the photo that stays in each box |
| fill, months, credits | `frames_per_photo` to go faster or slower |
| frames | `frames_text` ["2026", "in frames"], `"tile": [0.76, 0.75]` on a photo to place the small tile |
| months | `goodbye` "see you in 2027" |
| credits | `film_title` "The end of 2026", `credits` [["Starring", ["Sam", "Alex"]], ["Location", "Lisbon"]] |
| scrapbook | `scrap_title` "2026", `table` (the photo blurred behind the page) |
| all | `out` for the file name, `music` for a track the user owns |

Write titles the way the user talks. Ask for the names in the credits, and never guess who someone is.

The person cut-outs in `wall` and `postcards` need a Mac. Anywhere else the same videos are made without the cut-out.

## Credit

These are our own builds of recap ideas going round at the end of 2026. The day counter and photo wall were inspired by @romariovisual, @tommyyoung11 and @kaha.natives, and the postcards by @antarikshh, all on Instagram. If the user posts one, tagging the creator is a nice thing to do.
