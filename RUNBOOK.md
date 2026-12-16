# Daily crime stories 2025–2026 — runbook (night.mare.share)

**Topic since 2026-12-16 (user's wish): real CRIME STORIES OF 2025–2026** — recent heists, thefts, frauds and scams,
crypto and cyber crime, smuggling, escapes, unusual police operations and arrests. (History: true crime of the past
until 2026-12-06, state-level espionage 2026-12-07…15; everything else in this runbook — format, look, schedule,
publishing — stays the same.)

**Two real, documented criminal cases per day**, each told in **3 Reels of 45–60 s** (parts 1, 2, 3) as **2D animation**
(flat night illustration, faceless silhouettes, infographics, stickers, stamps — theme `toon`, tools/toon.py), with a
slow, weighty Russian narrator (Ruslan) over continuous dark-ambient music and sound effects, for Instagram account
**night.mare.share** (Windsor.ai connector `instagram`, account id `17841455308124550`).

| slot | publish time (Asia/Bishkek) | episode folder | video files |
|------|-----------------------------|----------------|-------------|
| `17` | **part 1 at 17:00, part 2 at 17:20, part 3 at 17:40** | `episodes/YYYY-MM-DD-crime17/part1..3/` | `videos/YYYY-MM-DD-crime17-p1..p3.mp4` |
| `21` | **part 1 at 21:00, part 2 at 21:20, part 3 at 21:40** | `episodes/YYYY-MM-DD-crime21/part1..3/` | `videos/YYYY-MM-DD-crime21-p1..p3.mp4` |

Each scheduled run makes ONE slot. The three parts of a case are published **in order part 1 → part 2 → part 3,
20 minutes apart** (user's wish, 2026-12-01; the old 3 → 2 → 1 order is no longer used).

The user's wishes (keep them):
- The narrator never says the part number. On screen the part number appears ONLY as the silent paper sticker
  «ЧАСТЬ 2 →» / «ЧАСТЬ 3 →» at the very end of parts 1 and 2 (scene type `next`). No «продолжение» in the voice.
- The description is only about the video (what happens in this part) + hashtags: «<Title> — часть N из 3» in the first
  line. **No sources and no credits in the description.** No sources card in the video either.
- Everything is drawn (no photos), so no picture credits are needed.

(Archived workflows: `RUNBOOK-fruits.md`, `RUNBOOK-horror-fiction.md`; the photo look `theme: horror` is kept only as a fallback.)

Videos are hosted on GitHub Pages: `https://talantbey.github.io/kg-v-cifrah/videos/<file>.mp4`.

## Choosing a case (strict) — crime stories of 2025–2026

- Before choosing, `git pull --rebase` and read `episodes.md` AND the folder names in `episodes/` (the other slot of the
  same day may already have taken a case). Never repeat a case. Also look at the last 7 days of `episodes-youtube.md`
  (the YouTube channel tells recent crime news too) and prefer a story that was not on YouTube this week.
  Make the two cases of a day different in kind and country.
- **What fits**: crimes that happened (or were solved / came to court) in **2025 or 2026**, with enough reliable detail
  for three parts: heists and robberies, museum and jewel thefts, big frauds and scams, crypto thefts and cybercrime,
  smuggling, forgeries, prison escapes, unusual police operations and arrests, strange or absurd crimes.
  Pick stories with a twist, big numbers and a clear chain of events.
- **Never**: crimes against children, sexual crimes, terrorism, mass shootings or massacres, suicides, torture, hate
  crimes, graphic violence; stories about private people that are only gossip; anything that teaches how to commit
  a crime (no step-by-step methods); anything political or about current wars.
- **Recent cases need extra care (presumption of innocence)**:
  - Facts only from official statements (police, prosecutors, courts, the company/museum) and reliable media; every
    fact confirmed by **at least two reliable sources** found today. Keep sources in `package.source` (internal, never
    published).
  - Say clearly what is proven and what is not: «подозреваемый», «обвиняемый», «по версии следствия», «вину не
    признаёт», «приговора пока нет». Never call an unconvicted person a criminal.
  - **No names** of suspects or defendants unless they are convicted, or the person is a public figure and the charge is
    widely reported — even then use «обвиняется». No names of victims, witnesses or relatives (roles only).
  - Part 3 ends with the current status (arrested / charged / on trial / convicted / still wanted / money not found)
    as of the latest reliable report, with month and year («на ноябрь 2026-го…»), then the either-or question.
- All characters are faceless silhouettes; never try to portray a real face.

## Script rules (the user's 20 rules + lessons from the statistics, 2026-12-02)

What the numbers showed (first 9 Reels, all views from non-followers): viewers leave at 17–26 s on average; a concrete
creepy image in the first line was skipped least («В тюремной кровати лежит голова без тела.» — 25 % skip,
«Охранник трогает спящего. А это кукла.» — 27 %), «Представь: ты…» openings did worse (37–38 %), and a hook that gave
away the ending was worst («В номере отеля лежит украденная «Мона Лиза».» — 51 %). Parts 2 and 3 are shown to people
who never saw part 1. Nobody commented. Hence:

1. **Hook formula (first 3 s, the `cover` shot)** — ONE concrete, visual, creepy or impossible detail, stated as a fact:
   «В тюремной кровати лежит голова без тела.», «Пассажир в костюме протягивает записку: у меня бомба.»,
   «Сейф открыт. Денег нет. А охрана ничего не слышала.»
   Recent-crime examples: «Воры уносят корону императрицы — и роняют её на бегу.», «За двадцать минут с биржи
   уходят шесть миллиардов долларов.»
   - NOT: «Представь: ты…», a date, a place, a name, a question to the viewer, a greeting, or ANY spoiler of how it ends.
   - Shot 2 raises the stakes at once: a number, a danger or a riddle («И это — лучшая тюрьма Америки.»).
   - Parts 2 and 3 open the same way with the most gripping image of THAT part (not a recap, not a part number).
1a. **Context line for parts 2 and 3** — viewers of parts 2/3 usually haven't seen part 1. Right after the hook
   (shot 2 or 3) give ONE short sentence of context so the part works on its own: «1962-й. Трое бегут из Алькатраса.»,
   «Париж, 1911-й. Из Лувра пропала «Мона Лиза».» Then go on.
1b. **Re-hook every 15–20 seconds** — viewers drop around 15–25 s, so at ~15 s and ~35 s (and ~50 s) put a sentence
   that reopens curiosity: «Но это была не главная ошибка.», «И тут — деталь, которую заметят только через год.»,
   «Охрана уже рядом. А дыра ещё не готова.» Give it `sfx: riser` or `heart`, or a stamp / sticker on that shot.
2. **A promise that holds them to the end** (early in part 1, and once in parts 2–3): «Досмотри до конца. Там улика,
   которую не разгадали до сих пор.», «Он сделал всего одну ошибку.» The promise must be paid off later in the case.
3. **Exact numbers** instead of vague words: «200 000 долларов», «36 пассажиров», «за 4 минуты», «−20°C», «3 метра».
   Only verified numbers.
4. **Numbered chapters**: «Первое… Второе… Третье…» for demands, mistakes, clues, steps of the plan — shown with chapter
   stickers («1. БИЛЕТ», «2. ЗАПИСКА», «3. ТРЕБОВАНИЯ») and/or the `list` infographic.
5. **A hero**: tell it through one person (the perpetrator by alias, a guard, an investigator, a stewardess — by role),
   so it's a story, not a lecture.
6. **Riddles inside the facts**: unexpected turns («Платит наличными. Имя в билете — Дэн Купер. Но такого человека
   не существует.»).
7. **Parts 1 and 2 end at the MOST interesting point** (user's wish): cut the story right at the peak — the door opens,
   the guard turns around, the plan goes wrong, a shocking discovery is about to be revealed — and stop BEFORE the answer.
   Build the last 3–4 shots up (shorter sentences, `mood: danger`, `cam: shake`, `sfx: riser` / `heart`), the final line
   is a sharp unfinished moment or a burning question («Он открывает дверь. А за ней…», «И тут в коридоре — шаги.»),
   never a calm summary («Это письмо изменит всё» is too weak). Plan the split of the case so each part's end lands
   on such a peak. Then the silent sticker «ЧАСТЬ 2 →». Part 3 ends with the reveal / the unanswered question, often
   with a stamp («НЕ РАСКРЫТО», «ПОЙМАН»).
8. **Short sentences: 3–7 words, one sentence = one shot.** 20–28 shots per part (45–60 s). With the shorter length,
   keep only the strongest facts: cut background, keep the action, the numbers and the twists.
8a. **A reason to comment** (comments and shares push Reels to new viewers):
   - Part 3: the LAST spoken line (after the reveal / stamp) is a short either-or question to the viewer, e.g.
     «Выжил ли Купер? Пиши: да или нет.», «Утонули или доплыли? Твоя версия — в комментариях.» Subtitle it with the
     answer words in yellow. Keep it one sentence, then end.
   - Parts 1 and 2: no question in the voice (they end on the cliffhanger), but the description asks one
     (see `caption`).

## Visual rules

**Crime skin (user's choice 2026-12-16, Instagram and YouTube; tools/crimeskin.py, on by default):** the cover is a case
file — folder «ДЕЛО № YYYY-MMDD» (taken from the date in the cover `subtitle`, so always write it as «place · DD.MM.YYYY»),
a polaroid with the cover illustration, typed lines and a red status stamp from the cover field `"status"`
(«РАССЛЕДУЕТСЯ» by default; use «АРЕСТ», «СУД», «ПРИГОВОР», «В РОЗЫСКЕ», «НЕ РАСКРЫТО» to match the case);
every shot has the yellow police tape and the typed case line; chapter `sticker`s are drawn as evidence tags
(«1. БИЛЕТ» → «ЭПИЗОД / №1 · БИЛЕТ»); `mood: "danger"` adds red/blue police lights. Nothing else to do in the JSON.


9. **Each shot 1–2 s** (one short sentence). No still frames: every shot has a camera move (auto), shots longer than
   2.6 s get an automatic punch-in cut. Change background, framing (`frame: close`) or the infographic often.
10. **Colour = emotion**: dark blue/black night by default; warm yellow/orange for safety, money, light; red (`mood: danger`)
    for threat. Rim light `warm` for the hero, `cool` for others, `red` for danger.
11. **Infographics** on every 3–5th shot: `timer` (02:59), `thermo`, `route` on a map, `radius`, `counter`, `people`, `date`,
    `clock`, `big` number, `list`. Numbers move on screen.
12. **Chapter stickers**: white paper stickers («1. БИЛЕТ», «НОЧЬ 1», «ДЕНЬ 2») open each chapter.
13. **Stamps**: a red stamp for the key moment / rule («УГОН», «ПУСТО», «ПОЙМАН», «НЕ РАСКРЫТО»).
14. **Faceless characters**: simple silhouettes, so the viewer can put themselves in their place.
- **Series cover** (user's wish): the cover headline (`hook`) and the place/date line (`subtitle`) are the SAME in all three
  parts of a case, so the three Reels look like one series in the grid. make.py copies them from part1 automatically;
  write the headline as the case's strongest 2–4 words («ГОЛОВА|БЕЗ ТЕЛА»). The cover illustration may differ per part.

## Subtitles and sound

15. Word-by-word subtitles, big Montserrat Black in the middle of the screen (automatic).
16. Colour key words in the subtitle (2nd) string: `[yellow]` = good/money/important, `{red}` = danger. Digits are yellow
    automatically. Write numbers as digits in subtitles, as words in the TTS text.
17. Continuous slow dark-ambient music (automatic) + a sound effect on every turn: `"sfx": "boom|whoosh|tick|riser|thunder|
    siren|heart"`. Stamps, stickers, timers and counters get their sounds automatically.
18. Narrator slow and weighty: `"speed": 1.06` (this is Piper length_scale: bigger = slower; keep 1.02–1.10).

## Format

19. 9:16, **45–60 s per part** (aim 50–58 s; ≈ 110–140 words). Instagram text: «<Title> — часть N из 3» (description only).
20. Every part ends with a hook into the next one (rule 7).

## Episode format (one `episode.json` per part) — see `tools/examples/toon_cooper_part1.json`

(The example shows the JSON format only: it is 37 shots / 83 s and has no context line or re-hooks — the current target
is 20–28 shots / 45–60 s with the rules above.)

```
{"theme": "toon", "audio": "toon", "title": "<Дело …>", "part": 1, "parts_total": 3, "speed": 1.06,
 "caption": "...", "package": {"title": "...", "source": "<sources, internal>"},
 "scenes": [
   {"type": "cover", "hook": "<2–4 words, «|» = line break — SAME in all 3 parts>", "subtitle": "<place · date — SAME in all 3 parts>", "bg": "...", "figs": [...],
    "parts": [["<spoken hook sentence>", ""]]},
   {"type": "shot", "bg": "...", "figs": [...], "props": [...], "fx": [...], "mood": "...", "info": {...},
    "sticker": "...", "stamp": "...", "sfx": "...", "frame": "close", "focus": [x, y],
    "parts": [["<TTS: one sentence, 3–7 words>", "<subtitle with [yellow] / {red} words, digits>"]]},
   ...  (20–28 shots)
   parts 1–2 only, last: {"type": "next", "text": "ЧАСТЬ 2 →", "hold": 1.6, "parts": [["", ""]]}
 ]}
```
- `bg`, `figs`, `props`, `fx`, `mood`, `focus` carry over to the next shots until changed (set `"figs": []`, `"props": []`
  to clear). Camera (`cam`) and framing vary automatically; set `"cam": "shake"` for impacts.
- Backgrounds `bg`: city, street, airport, sky (plane flying), cabin (airliner interior), forest, river, office (desk lamp),
  board (investigation board with red strings), vault, prison (searchlight), road, museum (frames), black (for infographics
  and props), map, rail (train). Ground line is automatic.
- Figures `figs`: `{"k": "man|woman|cop|crowd", "pose": "stand|walk|run|sit|point|hold|hands_up|jump|fall|think|crouch|kneel",
  "x": 0..1, "s": scale (1 = 600 px tall), "dir": 1|-1, "acc": ["hat","cap","briefcase","bag","note","tie","coat"],
  "move": px/s (walking), "rim": "warm|cool|red"}`. `jump` draws a parachute. `crowd` has `"n"`.
- Props `props`: `{"k": ..., "x": 0..1, "y": 0..1, "s": scale}` — briefcase, bomb (open briefcase with wires), money (`n`
  stacks), bag ($ sack), note (`text`), parachute, plane, car, police (car with flashing lights), door, safe, phone (`ring`),
  clock, magnifier, fingerprint, footprints, handcuffs, newspaper (`text` headline), ticket (`text`, `sub`), frame (empty
  picture frame), question, key, lamp, tie, laptop (`mode`: code|alert|ok, `text`), coin, server (`alert`),
  spycam (mini camera), spyradio (suitcase spy transmitter, `on`), passport (`text` = country/name line), film (microfilm strip). Also: sub (surfacing submarine, y = water line), canister (steel container with cold vapour, `vapour`, `text`), body (lying
  faceless officer with life jacket and a briefcase on a chain, `float`), photo (old photo of a woman), grave (headstone, `text`), tank. mirror (two-way wall mirror; `xray`: shows the hidden camera room behind it, `rec`: blinking red light). fatman (1945 implosion bomb; `plan`: as a blueprint), mushroom (atomic explosion growing from the horizon; `at`, `grow`, `h` = stem length — use `h: 1.4, s: 0.8` to keep the cap above the subtitles).
  Background `sea` (night coast with lighthouse; `"beach": false` = open water). Background `desert` (New Mexico night desert with mesas and a test tower). Background `gas` (Soviet city gas station at night, canopy, pumps, «АЗС» sign; put a `car` at y 0.86). jet (generic fighter jet side view; `radar`: pulsing radar arcs from the nose, `plan`: blueprint, `fly`: px/s), pill (poison capsule in a small box, `text`). Background `spytunnel` (inside a round steel-ring tunnel with cables and lamps; `far`: lamp|dark|door|light). Background `borderx` (cut-away across a sector border: West warehouse + radar dome, East road with cables, tunnel underneath; `dig`/`dig_from` 0..1, `tap`, `breach`, `side_labels`, `tlabel`; surface y 760, figures s≈0.3). Add `"in": 0.3` to pop a prop in after 0.3 s.
- FX `fx`: rain, snow, dust, fog, lightning, siren.
- Info `info` (drawn in the upper part, `y` = centre 0..1, default 0.24; keep it above 0.40 so it doesn't hit the subtitles):
  `counter {to, from, pre, suf, label}`, `big {text, label}`, `timer {from: "02:59", to: "02:40", label}`,
  `thermo {value, unit, label}`, `date {d, m, year}`, `clock {time}`, `route {pts: [[x, y, "label"], ...], label}`
  (with `bg: "map"` the points are screen positions — keep them between y 0.1 and 0.42), `radius {x, yy, label}`,
  `people {n, label, hl: [i], missing: true}`, `list {items, done, active}`.
- Stickers: `"sticker": "1. БИЛЕТ"` (top). Stamps: `"stamp": "УГОН", "stamp_at": 0.25` (+ automatic shake and thud).
  Don't put a stamp and an `info` in the same shot (they overlap); a sticker + info is fine.
- `caption`:
  ```
  <Title> — часть N из 3
  <2–4 sentences about what happens in THIS part; tease, don't spoil later parts; no gore>
  <a question that invites a comment, tied to this part's cliffhanger / ending:
   part 1: «Как думаете, что будет дальше? 👇» + «Часть 2 — в профиле 👉»;
   part 2: «Ваша версия — получится у них или нет? 👇» + «Начало — в части 1, финал — в части 3.»;
   part 3: the same either-or question as in the voice («Выжил ли Купер? Да или нет 👇») + «Начало — в части 1.»>
  <one line asking to share: «Отправь тому, кто любит загадки.»>

  #криминал #реальныеистории #truecrime #ограбление #новости … (5–8 hashtags, fit the case)
  ```

## Steps (S = your slot, 17 or 21)

1. `bash tools/setup.sh`
2. Pull, choose and research the case; write `episodes/YYYY-MM-DD-crimeS/part1|part2|part3/episode.json`.
3. For each part: `python3 tools/make.py episodes/YYYY-MM-DD-crimeS/partN --stills` → LOOK at `stills/sheet.png`: text
   readable, infographics not hitting the subtitles, figures visible, nothing cut off; fix. Each part 45–60 s (if longer, cut sentences, don't speed up the voice).
4. For each part: `python3 tools/make.py episodes/YYYY-MM-DD-crimeS/partN --reuse-audio` → `video.mp4`, `caption.txt`,
   `package.md`, `subtitles.srt` (~2 min per part). Spot-check 3 frames per part.
   `--reuse-audio` takes subtitle text from `build/timing.json`: after changing any text, run `--stills` again (no reuse) first.
5. Copy to `videos/YYYY-MM-DD-crimeS-p1.mp4`, `-p2.mp4`, `-p3.mp4`. Delete files in `videos/` older than 2 days.
   Commit the episode folders (episode.json, caption.txt, package.md, subtitles.srt) and the videos;
   `git pull --rebase origin main`; push (on a push conflict pull and push again).
6. Wait for GitHub Pages: poll `https://api.github.com/repos/Talantbey/kg-v-cifrah/deployments` until the deployment for your
   pushed sha (or newer) has status `success`.
7. Publish with Windsor `execute_action`: connector `instagram`, action `create_video_post`, account `17841455308124550`,
   params `{video_url, caption: <caption.txt>, share_to_feed: true, thumb_offset: 1000}`:
   **part 1 at the slot time (17:00 / 21:00), part 2 at +20 min (17:20 / 21:20), part 3 at +40 min (17:40 / 21:40)**
   Asia/Bishkek. Wait in the session with `sleep` between posts (check the clock with `TZ=Asia/Bishkek date`); if a time
   has already passed, publish that part now and keep 20 minutes before the next one. Never publish a later part before
   an earlier one. On a failure retry that part once after 2 minutes, then continue with the next part on schedule.
8. Append three rows to `episodes.md` (date, slot `crimeS-p1/p2/p3`, case title, video path, media id); pull --rebase,
   commit, push.
9. Check the repo size (`https://api.github.com/repos/Talantbey/kg-v-cifrah` → `size`, in KB). If it is over 3 000 000,
   mention in the report that the repo history needs a cleanup (don't rewrite history yourself).
10. Send the user a short message in Kyrgyz: slot, case title, one-line summary, the three media ids, anything that failed.
