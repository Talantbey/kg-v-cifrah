# Daily true-crime stories — runbook (night.mare.share)

**Two real, documented criminal cases per day**, each told in **3 Reels of about 1 minute** (parts 1, 2, 3), Russian
clear voice-over (Ruslan, natural pitch, no echo; quiet ambient bed that ducks under the voice) over cinematic photos, for
Instagram account **night.mare.share** (Windsor.ai connector `instagram`, account id `17841455308124550`).

| slot | publish time (Asia/Bishkek) | episode folder | video files |
|------|-----------------------------|----------------|-------------|
| `17` | **17:00** | `episodes/YYYY-MM-DD-crime17/part1..3/` | `videos/YYYY-MM-DD-crime17-p1..p3.mp4` |
| `21` | **21:00** | `episodes/YYYY-MM-DD-crime21/part1..3/` | `videos/YYYY-MM-DD-crime21-p1..p3.mp4` |

Each scheduled run makes ONE slot. The three parts of a case are published one right after another in the order
**part 3 → part 2 → part 1**, so part 1 ends up on top of the profile grid.

The user's wishes (keep them):
- The narrator never says the part number, and the video never shows «Часть N» / «N из 3» / «продолжение».
  The part number is only in the description.
- The description is only about the video (what happens in this part) + hashtags. **No sources and no photo credits
  in the description.**
- The video is only the story. Part 3 gets a short silent «ФОТО» card at the very end automatically, only when a picture
  of the case is CC BY (that licence requires naming the author); with only CC0 / Public domain pictures there is no card.

(Archived workflows: `RUNBOOK-fruits.md`, `RUNBOOK-horror-fiction.md` — don't use them.)

Videos are hosted on GitHub Pages: `https://talantbey.github.io/kg-v-cifrah/videos/<file>.mp4`.

## Backlog first

If `episodes/backlog/crime-*/part1..3/episode.json` exists, use the oldest case instead of researching a new one: re-check
its facts quickly, `git mv` the folder to `episodes/YYYY-MM-DD-crime<slot>/`, then continue from step 3.

## Choosing a case (strict)

- Before choosing, `git pull --rebase` and read `episodes.md` AND the folder names in `episodes/` (the other slot of the
  same day may already have taken a case). Never repeat a case. Make the two cases of a day different in kind and
  country (e.g. a heist at 17:00, a mystery or escape at 21:00).
- **Real and well documented**: at least 15 years old, and either decided in court or officially documented by police/FBI/
  archives (famous unsolved cases are fine when described only through official facts).
- Prefer cases without graphic violence: heists and robberies, art and museum thefts, hijackings, prison escapes, cons and
  frauds, forgeries, smuggling, famous unsolved mysteries. If a case involves deaths, mention them briefly and neutrally.
- **Never**: cases with child victims, sexual crimes, terrorism or mass shootings, suicides, torture; recent cases; cases
  still in court; anything that could glorify the criminal or teach how to commit a crime (no method details beyond what
  the story needs).
- **People**: never name or hint at suspects who were not convicted. Don't name private victims; use names only of
  convicted perpetrators or of the alias/case name everyone uses (e.g. «Дэн Купер»). No speculation presented as fact.

## Research and script

- Every fact (dates, places, sums, numbers, outcomes) must come from at least **two reliable sources** found today:
  official (FBI, police, courts, national archives), encyclopedias (Britannica), major media, serious local history sites.
  If something can't be confirmed, leave it out. Keep the sources in `package.source` (internal only, not published).
- Russian, calm documentary voice, short sentences, present tense for tension. Part 1 — setting and the crime begins;
  part 2 — the crime unfolds / the escape; part 3 — investigation, what is known, how it ended or why it is unsolved.
  Each part **55–65 s** (≈ 130–150 words). Parts 1–2 end on a natural hook line, never «продолжение следует».
- TTS text: numbers as words in the right case; foreign names spelled for the voice («Нортвест Ориент», «Норджек»).
  Subtitles (2nd string) use normal spelling and digits in every grammatical case («Боинга‑727»), ≤ 45 characters each.

## Episode format (one `episode.json` per part)

```
{"theme": "horror", "audio": "horror", "title": "<Дело …>", "part": 1, "parts_total": 3, "speed": 1.0,
 "caption": "...", "package": {"title": "...", "source": "<sources, internal>"},
 "scenes": [
   {"type": "htitle", "image": "horror/<key>", "hook": "<2–5 word headline, «|» = line break>", "subtitle": "<place · date>",
    "parts": [["<spoken hook>", ""]]},
   {"type": "hstory", "image": "horror/<key>", "pan": "in|out|left|right|up|down", "focus": 0.5,
    "parts": [["tts", "subtitle"], ...], "prompt": "..."},
   ...  (6–9 hstory scenes; change picture every 5–8 s)
   part 3 only, last: {"type": "hsource", "hold": 3.0, "parts": [["", ""]]}
 ]}
```
- Title scene speech = the hook said aloud, **never the part number**. Part 1: «<Title>. <hook>.»
  (e.g. «Дело Дэна Купера. Двести тысяч долларов и парашют.»); parts 2 and 3: only the hook
  (e.g. «Прыжок в темноту.», «Восемьсот подозреваемых. И ни одного ответа.»).
- `prompt` per scene: English AI-video prompt ending with:
  `Cinematic true-crime reconstruction, period-accurate look, teal-and-orange cinematic grade, warm practical light, night, light film grain, low-key lighting, slow camera, no real faces, vertical 9:16, no text, no logos, no watermarks, no gore.`
- `caption` (published as is via caption.txt):
  ```
  <Title> — часть N из 3
  <2–4 sentences about what happens in THIS part: who, where, when, what is at stake; tease, don't spoil later parts; no gore>
  <part 1: «Смотрите все 3 части 👆» / part 2–3: «Начало — в части 1.» (or similar)>

  #реальныеистории #truecrime #загадки #историипреступлений … (5–8 hashtags)
  ```
  No «Источники», no «Фото:», no links.
- Reference: the latest `episodes/*-crime*/`.

## Look (like late.night.stories__ covers)

- Cover (`htitle`): picture, small «ОСНОВАНО НА РЕАЛЬНЫХ СОБЫТИЯХ», short red line, a big **hook** headline in Oswald
  (line 1 white, the rest yellow→orange), the case title in yellow at the bottom and «place · date» under it. Every part
  gets its OWN hook that teases that part, e.g. Cooper: «200 000 $|и парашют», «Прыжок|в темноту», «800 подозреваемых|0 ответов».
  Pick the most striking picture of the part for the cover (it becomes the Instagram thumbnail).
- Story scenes: teal/orange grade, round lens vignette, yellow case title at the top, bold white outlined captions
  (numbers in yellow). No part number anywhere.
- Fonts: tools/fonts/Oswald-*.ttf (installed by setup.sh), Inter.

## Pictures (Wikimedia Commons, free licences only)

- Library: `assets/photos/horror/<key>/full.jpg` (+ meta.json). `python3 tools/photos.py list`. Generic atmospheric
  shots work (airport, plane, money, river, corridor, forest, fog, rain, street, station, door, window, stairs, room…).
  Reuse freely. Prefer CC0 / Public domain pictures (no credit card needed).
- New one: `python3 tools/photos.py search horror/<key> "<english query>" --n 6`, LOOK at `cand/sheet.png`, then
  `python3 tools/photos.py pick horror/<key> <n> --full`. Only CC0 / Public domain / CC BY are offered.
- **Never** use photos of real people (perpetrators, victims, investigators, mugshots, composite sketches), real crime
  scenes, bodies, weapons pointed at people, nudity, famous artworks, text/logos/watermarks.
- Wikimedia rate-limits this network hard (429). The tool waits and skips; don't loop. Reuse library pictures rather than
  block the publication.

## Steps (S = your slot, 17 or 21)

1. `bash tools/setup.sh`
2. Pull, choose and research the case; write `episodes/YYYY-MM-DD-crimeS/part1|part2|part3/episode.json`.
3. For each part: `python3 tools/make.py episodes/YYYY-MM-DD-crimeS/partN --stills` → LOOK at `stills/sheet.png` and fix;
   each part 55–65 s (adjust text, not speed beyond 0.95–1.05).
4. For each part: `python3 tools/make.py episodes/YYYY-MM-DD-crimeS/partN --reuse-audio` → `video.mp4`, `caption.txt`,
   `package.md`, `subtitles.srt`. Spot-check 3 frames per part (no «часть» on screen, nothing cut off).
   `--reuse-audio` takes subtitle text from `build/timing.json`: after changing any text, run `--stills` again (no reuse) first.
5. Copy to `videos/YYYY-MM-DD-crimeS-p1.mp4`, `-p2.mp4`, `-p3.mp4`. Delete files in `videos/` older than 2 days
   (they are already published; Pages sites are limited to 1 GB). Commit the episode folders (episode.json, caption.txt,
   package.md, subtitles.srt), new pictures and the videos; `git pull --rebase origin main`; push (on a push conflict pull
   and push again).
6. Wait for GitHub Pages: poll `https://api.github.com/repos/Talantbey/kg-v-cifrah/deployments` until the deployment for your
   pushed sha (or newer) has status `success`.
7. At the slot time (17:00 or 21:00 Asia/Bishkek; if already past, go on) publish with Windsor `execute_action`: connector
   `instagram`, action `create_video_post`, account `17841455308124550`, params
   `{video_url, caption: <caption.txt>, share_to_feed: true, thumb_offset: 1000}`,
   **in this order: part 3, then part 2, then part 1**, waiting for each call to return before the next.
   On a failure retry that part once after 2 minutes; never publish part 2 or 3 after part 1 has gone out.
8. Append three rows to `episodes.md` (date, slot `crimeS-p3/p2/p1`, case title, video path, media id); pull --rebase,
   commit, push.
9. Check the repo size (`https://api.github.com/repos/Talantbey/kg-v-cifrah` → `size`, in KB). If it is over 3 000 000,
   mention in the report that the repo history needs a cleanup (don't rewrite history yourself).
10. Send the user a short message in Kyrgyz: slot, case title, one-line summary, the three media ids, anything that failed.
