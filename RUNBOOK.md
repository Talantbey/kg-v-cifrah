# Daily horror stories — runbook (night.mare.share)

One new **original horror story per day**, told in **3 Reels** (part 1/3, 2/3, 3/3), Russian voice-over (Ruslan, deepened,
with echo) over dark real photos, for Instagram account **night.mare.share** (Windsor.ai connector `instagram`,
account id `17841455308124550`). All three are published at **21:00 Asia/Bishkek** one right after another in the order
**part 3 → part 2 → part 1**, so part 1 ends up on top of the profile grid.
(The fruit channel workflow is archived in `RUNBOOK-fruits.md`; don't use it.)

Videos are hosted on GitHub Pages: `https://talantbey.github.io/kg-v-cifrah/videos/<file>.mp4`.

## Backlog first

If `episodes/backlog/horror-*/part1..3/episode.json` exists, use the oldest story instead of writing a new one: re-read it,
`git mv` the folder to `episodes/YYYY-MM-DD-horror/`, then continue from step 3.

## The story

- **Original** fiction written today. Never retell existing creepypasta, books, films, urban legends attributed to real
  authors, or real crimes/tragedies; no real people or real named places where something terrible "really happened".
- Russian, first person or close third person, everyday setting (деревня, многоэтажка, дача, лифт, электричка, лагерь,
  больница, ночная смена, старая квартира…). Vary settings — check `episodes.md` and don't reuse a setting/idea from the last 60 days.
- Tension, not gore: no graphic violence, blood, torture, suicide/self-harm, harm to children or animals, sexual content,
  hate. Instagram-safe. Scary through sound, absence, wrong details, and a final twist.
- Structure: part 1 — setup + the rule/strange thing + a hook at the end; part 2 — escalation + cliffhanger;
  part 3 — climax + twist ending. Each part **30–50 s** (≈ 70–120 words). Short sentences; subtitles ≤ 45 characters per part.
- TTS text: numbers as words; subtitles use normal spelling. Titles: 2–4 words, intriguing («Не отвечай колодцу»).

## Episode format (one `episode.json` per part)

```
{"theme": "horror", "audio": "horror", "title": "<story title>", "part": 1, "parts_total": 3, "speed": 1.0,
 "caption": "...", "package": {"title": "..."},
 "scenes": [
   {"type": "htitle", "image": "horror/<key>", "parts": [["<Title>. Часть первая.", ""]]},
   {"type": "hstory", "image": "horror/<key>", "pan": "in|out|left|right|up|down", "focus": 0.5, "parts": [["tts", "subtitle"], ...], "prompt": "..."},
   ...  (5–8 hstory scenes, 1–3 short parts each; change picture every 3–6 s)
   {"type": "hend", "text": "Продолжение — в части 2" | "Продолжение — в части 3" | "Конец", "parts": [["Продолжение — во второй части.", ""]]}
 ]}
```
- Title and end cards have empty subtitles (the text is on screen). `focus` (0–1) picks which part of a wide picture
  stays in the vertical frame (0 = left, 1 = right) — use it when the important object is off-centre.
- `prompt` per scene: English AI-video prompt ending with:
  `Cinematic dark horror, desaturated cold teal palette, heavy fog, film grain, low-key lighting, slow creeping camera, eerie atmosphere, vertical 9:16, no text, no logos, no watermarks, no gore.`
- `caption`: `<Title> — часть N из 3 🕯️`, one teaser line (no spoilers), «Вымышленная история.», «Подпишись…», 5–8 hashtags
  (#страшныеистории #ужасы #крипипаста #мистика #страшилки #историинаночь #хоррор). Photo credits are appended
  automatically in `caption.txt` — **publish caption.txt**.
- Reference: `episodes/backlog/horror-kolodec/` (until used) or the latest `episodes/*-horror/`.

## Pictures (Wikimedia Commons, free licences only)

- Library: `assets/photos/horror/<key>/full.jpg` (+ meta.json with credit). `python3 tools/photos.py list` shows them.
  Reuse library pictures freely; the engine darkens, desaturates, tints and pans them, so generic atmospheric shots work.
- Need a new one? `python3 tools/photos.py search horror/<key> "<english query>" --n 6`, LOOK at `cand/sheet.png`, then
  `python3 tools/photos.py pick horror/<key> <n> --full`. Only CC0 / Public domain / CC BY are offered.
  Reject: nudity, famous paintings/artworks, identifiable people's faces, real accident/crime/war/disaster scenes, graves of real
  people, text/logos/watermarks, bright cheerful scenes that won't read as night.
- Wikimedia rate-limits this network hard (429). The tool waits and skips; don't loop. If you can't get a new picture,
  reuse library pictures — never block the publication on images.

## Steps

1. `bash tools/setup.sh`
2. Write the story (3 parts) → `episodes/YYYY-MM-DD-horror/part1|part2|part3/episode.json`.
3. For each part: `python3 tools/make.py episodes/YYYY-MM-DD-horror/partN --stills` → LOOK at `stills/sheet.png`
   (text clipped? picture too bright/empty? wrong image for the line?) and fix; each part 30–50 s.
4. For each part: `python3 tools/make.py episodes/YYYY-MM-DD-horror/partN --reuse-audio` → `video.mp4`, `caption.txt`,
   `package.md`, `subtitles.srt`. Spot-check 3 frames per part.
5. Copy to `videos/YYYY-MM-DD-horror-p1.mp4`, `-p2.mp4`, `-p3.mp4`; delete files in `videos/` older than 14 days.
   Commit the episode folders (episode.json, caption.txt, package.md, subtitles.srt), any new `assets/photos/horror/<key>/`
   and the videos; `git pull --rebase origin main`; push.
6. Wait for GitHub Pages: poll `https://api.github.com/repos/Talantbey/kg-v-cifrah/deployments` until the deployment for your
   pushed sha (or newer) has status `success`.
7. At 21:00 Asia/Bishkek (if already past, go on) publish with Windsor `execute_action`: connector `instagram`, action
   `create_video_post`, account `17841455308124550`, params `{video_url, caption: <caption.txt>, share_to_feed: true, thumb_offset: 500}`,
   **in this order: part 3, then part 2, then part 1**, waiting for each call to return (≈1 minute apart) before the next.
   On a failure retry that part once after 2 minutes before moving on; never publish a later-numbered part after part 1.
8. Append three rows to `episodes.md` (date, slot `horror-p3/p2/p1`, story title, video path, media id); pull --rebase, commit, push.
9. Send the user a short message in Kyrgyz: story title, one-line summary, the three media ids, anything that failed.
