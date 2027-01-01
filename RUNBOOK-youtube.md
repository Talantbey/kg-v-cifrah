# YouTube Shorts — recent crime news (1 a day) — runbook

**User's wish (2026-12-29): only ONE YouTube Short a day** (slot `y17`, 17:00 Asia/Bishkek), because the Windsor.ai plan
allows 1 YouTube upload a day. One scheduled run a day («YouTube crime news — 1 Short a day (17:00)», ~13:47) makes it and
uploads it after the limit resets at 14:00 Bishkek; batch A (y11/y13/y15) is turned off and batch B makes only y17.

The Short is about **real crime news of recent years**, in **Russian** (until 2026-12-29 there were 6 a day),
**one Short of 45–60 s** (a complete story, no parts), in the same 2D animated look as Instagram
(`theme: toon`, tools/toon.py; read RUNBOOK.md for the format, script rules, look and tools — this file only lists
what is different).
The «crime skin» (case-file cover, police tape, evidence tags — see RUNBOOK.md, Visual rules) applies here too;
set the cover `"status"` to the case's current status and write the cover `subtitle` as «place · DD.MM.YYYY».

- Channel: the YouTube channel connected in Windsor.ai (connector `youtube`, account id **`144664`**, channel
  «TechNews AI», UCgSbuiojhUCrQfJbIrI19Bw — the user may rename it; the id stays).
- Schedule (Asia/Bishkek): **17:00 only** (slot `y17`) since 2026-12-29. Old schedule (until 2026-12-29):
  11:00, 13:00, 15:00, 17:00, 19:00, 21:00 in two batches of three. The video is uploaded as **scheduled**
  (private + `publish_at` 17:00) right after 14:01, so the run does not have to wait for the slot time.
- Files: `episodes/YYYY-MM-DD-yHH/episode.json` (+ caption.txt etc.), video `videos/YYYY-MM-DD-yHH.mp4`;
  log every upload in `episodes-youtube.md`.
- Instagram (night.mare.share, spy stories, RUNBOOK.md) is a separate workflow — don't touch it.

## Choosing the news (strict)

- **Real crime news of recent years** (2020 → today, prefer the last 1–2 years), from different countries:
  heists and robberies, museum and jewel thefts, big frauds and scams, crypto thefts and cybercrime, smuggling,
  forgeries, escapes, unusual police operations and arrests, strange or absurd crimes. Pick stories with a twist,
  a big number or a striking detail. Three stories of a batch must be different in kind and country.
- Before choosing, `git pull --rebase` and read `episodes-youtube.md`: never repeat a story already on YouTube
  (an update of an old story only if there is real news, and say so).
- **Never**: crimes against children, sexual crimes, terrorism, mass shootings or massacres, suicides, torture,
  hate crimes, graphic violence; stories about private people that are only gossip; anything that teaches how to
  commit a crime (no step-by-step methods); anything political or about current wars.
- **Recent cases need extra care (presumption of innocence)**:
  - Facts only from official statements (police, prosecutors, courts, the company/museum) and reliable media;
    every fact confirmed by **at least two reliable sources** found today. Keep sources in `package.source`
    (internal, never published).
  - Say clearly what is proven and what is not: «подозреваемый», «обвиняемый», «по версии следствия»,
    «вину не признаёт», «суд ещё не вынес приговор». Never call an unconvicted person a criminal.
  - **No names** of suspects or defendants unless they are convicted, or the person is a public figure and the
    charge is widely reported — even then use «обвиняется». No names of victims, witnesses or relatives (roles only).
  - Give the current status at the end (arrested / charged / on trial / convicted / still wanted / money not found)
    as of the latest reliable report, with its month and year if it is not recent («на октябрь 2026-го…»).
- No photos of real people anywhere: everything is drawn (faceless silhouettes).

## Script (one Short, 45–60 s, 20–28 shots)

Same rules as RUNBOOK.md (hook formula, short 3–7-word sentences, one shot per sentence, exact numbers, a re-hook
every 15–20 s, chapter stickers, infographics, stamps, coloured key words, sound effects), but as ONE complete story:
1. Hook (cover shot): one concrete, striking detail, stated as a fact. Cover `hook` 2–4 words («88 МЛН €|ЗА 8 МИНУТ»),
   `subtitle` «place · date».
2. Shot 2 raises the stakes; shot 3 is a promise («Досмотри — финал тебя удивит.» only if it is true).
3. Chapters 1–3 with stickers (how it happened → the twist → the hunt / the outcome).
4. The end: the current status in one or two shots (stamp «АРЕСТ», «ПРИГОВОР», «В РОЗЫСКЕ», «НЕ НАЙДЕНО» …),
   then an either-or question to the viewer as the last spoken line («Найдут ли сокровища? Пиши: да или нет.»).
5. No «ЧАСТЬ» stickers, no `next` scene. No sources and no credits in the video or the description.

## Upload (Windsor.ai)

After pushing the videos and waiting for GitHub Pages (as in RUNBOOK.md), for each video call
`youtube_upload_video` (or `execute_action` with connector `youtube`, action `upload_video`), account `144664`:
- `video_url`: `https://talantbey.github.io/kg-v-cifrah/videos/YYYY-MM-DD-yHH.mp4`
- `title` (≤ 100 chars, Russian, intriguing, no spoiler of the end, 1 emoji at most, end with ` #shorts`):
  e.g. «Ограбили Лувр за 8 минут — и уронили корону 👑 #shorts»
- `description`: 2–3 sentences about the story (what happened, current status), the either-or question,
  a line «Подпишись — криминальные новости каждый день.», then hashtags
  `#shorts #криминал #новости #ограбление …` (5–8, fit the story). No sources, no links.
- `tags`: 6–12 Russian keywords; `category_id`: `"25"` (News & Politics); `made_for_kids`: `false`.
- `privacy_status`: `"private"` and `publish_at`: the slot time with the offset, e.g. `"2026-12-15T13:00:00+06:00"`
  (YouTube publishes it at that time). If a slot time has already passed, upload with `privacy_status: "public"`
  and no `publish_at`.
- **Upload limit (found 2026-12-16):** the user's Windsor.ai plan allows only **1 YouTube upload a day** (counter resets at
  00:00 Pacific = 14:00 Bishkek). If an upload fails with «daily YouTube upload limit», don't retry until the reset; keep
  the rendered video in videos/, log it as not uploaded and tell the user (Basic plan = up to 100 uploads a day).
- **Weekly limit (found 2027-01-01):** Windsor now answers «weekly YouTube upload limit for this team: 1 upload a week»,
  resetting at midnight Pacific on Monday (= Monday 14:00 Bishkek). On that error don't retry; log the video as not uploaded.
- Keep the files under 100 MB (our 45–60 s videos are ~10–20 MB).
- If an upload fails, retry once after 2 minutes; then continue with the next video and report the failure.
  If it fails with «publish_at must be in the future» (the slot time passed while you were working), upload it
  again right away with `privacy_status: "public"` and no `publish_at`.
- Upload each video as soon as it is ready (don't wait to finish all three): a slow or stuck call must not make the
  others miss their times.

Log one row per video in `episodes-youtube.md`: date | slot | title | video path | YouTube video id | publish time.
Then pull --rebase, commit, push, and send the user a short message in Kyrgyz: the three titles with their times and
video ids, and anything that failed.
