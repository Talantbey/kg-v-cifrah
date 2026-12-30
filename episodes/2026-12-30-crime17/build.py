import json, os

D = os.path.dirname(os.path.abspath(__file__))
TITLE = "Шантаж на 20 миллионов"
HOOK = "ПЛАТИ|20 МИЛЛИОНОВ"
SUBT = "США · 11.05.2025"
TAGS = "#криминал #реальныеистории #truecrime #шантаж #хакеры #криптовалюта #мошенничество #биткоин"
SRC = ("Coinbase insider data breach / $20M extortion (2025). Cross-checked 2026-12-30: Fortune 15.05.2025 (extortion "
       "email, $20M in bitcoin, threat to publish; data: addresses, phones, government IDs, partial bank & SSN; no "
       "log-in credentials or wallet access; <1% of monthly transacting users; bribed support agents in India, fired; "
       "$20M reward; working with US & international law enforcement); SecurityWeek 15.05.2025 (contact May 11 per "
       "SEC filing; names, addresses, phones, emails, last 4 SSN, masked bank numbers, ID images, balance snapshots; "
       "no passwords/2FA/private keys; rogue contractors in non-US support centers paid to copy data they could "
       "view; abuse detected months earlier, linked later; reimburse duped retail customers; new US support hub; "
       "cost estimate $180-400M; Armstrong: 'won't fund criminal activity'); Engadget 15/21.05.2025 (Maine AG "
       "filing: 69,461 customers, breach began 26.12.2024 and ran until 11.05.2025; $180-400M); Decrypt 15.05.2025 "
       "(India; Armstrong video: 'We are not going to pay your ransom', '$20 million award ... arrest and conviction', "
       "'Now you have my answer'); The Block 27.12.2025 (former customer service agent arrested by Hyderabad Police; "
       "69,461; Q2 cost $307M; 'Another one down and more still to come'; Indian police no public statement); "
       "CryptoSlate 28.12.2025 (arrest announced 27.12; $307M Q2 + $48M Q3 = $355M; Maine AG 69,461); Siasat "
       "26-27.12.2025 (Hyderabad Police; cash offers to bribe employees to copy data from support tools; $20M "
       "reward fund). No names used (arrested person unnamed in sources; not convicted). Status used: last reliable "
       "report December 2025 — one former agent detained, no public charges or trial reported, organisers not named.")


def S(tts, sub, **kw):
    d = {"type": "shot"}
    d.update(kw)
    d["parts"] = [[tts, sub]]
    return d


def cover(tts, bg, figs, props=None, mood="night"):
    return {"type": "cover", "hook": HOOK, "subtitle": SUBT, "status": "РАССЛЕДУЕТСЯ", "bg": bg, "mood": mood,
            "figs": figs, "props": props or [], "parts": [[tts, ""]]}


def nxt(n):
    return {"type": "next", "text": f"ЧАСТЬ {n} →", "hold": 1.6, "parts": [["", ""]]}


man = lambda pose="stand", x=0.5, s=0.85, rim="cool", **k: dict(k="man", pose=pose, x=x, s=s, rim=rim, **k)
woman = lambda pose="stand", x=0.5, s=0.85, rim="cool", **k: dict(k="woman", pose=pose, x=x, s=s, rim=rim, **k)
P = lambda k, x=0.5, y=0.7, s=1.0, **o: dict(k=k, x=x, y=y, s=s, **o)

# ---------------------------------------------------------------- PART 1
p1 = [
    cover("Криптобирже приходит письмо: плати двадцать миллионов.", "office",
          [man("sit", 0.3, 0.8, "cool", acc=["tie"])],
          [P("laptop", 0.62, 0.86, 1.0, mode="alert", text="ПЛАТИ $20 000 000")]),
    S("В биткоинах. Иначе данные клиентов увидят все.", "В [биткоинах]. Иначе данные {увидят все}.",
      bg="black", figs=[], props=[P("coin", 0.5, 0.72, 1.0)], sfx="boom", cam="shake",
      info={"k": "counter", "from": 0, "to": 20, "pre": "$", "suf": " МЛН", "label": "ВЫКУП", "y": 0.26}),
    S("Одиннадцатое мая двадцать пятого года.", "[11 мая 2025] года.",
      props=[], sticker="1. ПИСЬМО", sfx="whoosh", info={"k": "date", "d": 11, "m": 5, "year": 2025, "y": 0.3}),
    S("Биржа — Койнбейс. Крупнейшая в Америке.", "Биржа — [Coinbase]. Крупнейшая в [США].",
      bg="city", info=None, sticker=None, figs=[], props=[]),
    S("Шантажисты знают о клиентах всё.", "Шантажисты знают о клиентах {всё}.",
      bg="black", mood="danger", sfx="heart",
      props=[P("idcard", 0.5, 0.68, 1.0, text="КЛИЕНТ", sub="ДАННЫЕ ПОХИЩЕНЫ")]),
    S("Имена. Адреса. Телефоны. Фото паспортов.", "Имена. Адреса. Телефоны. [Фото паспортов].",
      mood="night", props=[], info={"k": "list", "items": ["ИМЯ", "АДРЕС", "ТЕЛЕФОН", "ФОТО ПАСПОРТА"],
                                    "done": 4, "y": 0.3}),
    S("Под ударом — шестьдесят девять тысяч человек.", "Под ударом — [69 461] человек.",
      props=[], sfx="tick", info={"k": "counter", "from": 0, "to": 69461, "label": "КЛИЕНТОВ В СПИСКЕ", "y": 0.26},
      figs=[dict(k="crowd", pose="stand", x=0.5, s=0.55, rim="cool", n=7)]),
    S("Но пароли целы. Ключи от кошельков — тоже.", "Но [пароли целы]. [Ключи] от кошельков — тоже.",
      info=None, figs=[], bg="vault", mood="night", sfx="riser", props=[P("lock", 0.5, 0.7, 1.0)]),
    S("Как же данные ушли наружу?", "Как данные {ушли наружу}?",
      bg="black", props=[P("question", 0.5, 0.66, 1.0)], mood="danger", sfx="heart"),
    S("Досмотри: ответ биржи удивит.", "Ответ биржи {удивит}.",
      bg="office", mood="night", props=[], figs=[man("think", 0.5, 0.9, "warm", acc=["tie"])], frame="close"),
    S("Безопасники смотрят назад.", "Безопасники смотрят [назад].",
      bg="board", frame=None, sticker="2. СЛЕД", sfx="whoosh",
      figs=[man("point", 0.3, 0.8, "warm", acc=["tie"])], props=[P("magnifier", 0.7, 0.62, 0.9)]),
    S("Утечка началась ещё двадцать шестого декабря.", "Началась ещё [26 декабря 2024].",
      sticker=None, bg="black", figs=[], props=[], info={"k": "date", "d": 26, "m": 12, "year": 2024, "y": 0.3}),
    S("Почти пять месяцев утечки.", "Почти [5 месяцев] {утечки}.",
      info={"k": "big", "text": "4,5 МЕС.", "label": "ДАННЫЕ УХОДЯТ", "y": 0.26},
      props=[P("server", 0.5, 0.82, 0.9, alert=True)]),
    S("И след ведёт не к хакерам.", "И след ведёт {не к хакерам}.",
      info=None, props=[], bg="board", mood="danger", sfx="riser", cam="shake",
      figs=[man("stand", 0.5, 0.85, "red", acc=["tie"])]),
    S("Он ведёт в службу поддержки.", "Он ведёт в [службу поддержки].",
      bg="office", mood="night", figs=[man("sit", 0.28, 0.75, "cool"), woman("sit", 0.72, 0.75, "cool", dir=-1)],
      props=[P("laptop", 0.5, 0.86, 0.8, mode="ok", text="ПОДДЕРЖКА")]),
    S("Агенты за рубежом, в Индии.", "Агенты [за рубежом] — в [Индии].",
      bg="map", figs=[], props=[], info={"k": "route", "pts": [[0.22, 0.24, "США"], [0.74, 0.3, "ИНДИЯ"]],
                                         "y": 0.3}),
    S("Им платят за копии данных клиентов.", "Им {платят} за копии данных.",
      bg="office", info=None, mood="danger", sfx="heart",
      figs=[man("sit", 0.3, 0.8, "red")], props=[P("money", 0.68, 0.86, 0.9, n=3)]),
    S("Подкупленные агенты. Внутри компании.", "Подкупленные агенты. {Внутри компании}.",
      frame=None, figs=[], props=[P("handcuffs", 0.5, 0.74, 1.4)], bg="black", stamp="ПОДКУП", stamp_at=0.25),
    S("Теперь у кого-то есть список.", "Теперь у кого-то есть {список}.",
      stamp=None, props=[P("note", 0.5, 0.74, 2.2, text="69 461 ИМЯ")], sfx="riser", cam="shake"),
    S("И у клиента звонит телефон.", "И у клиента {звонит телефон}.",
      bg="street", figs=[woman("stand", 0.3, 0.8, "red")],
      props=[P("call", 0.7, 0.76, 0.7, mode="incoming", name="COINBASE", num="СЛУЖБА ПОДДЕРЖКИ")],
      sfx="riser", cam="shake"),
    S("На экране — служба поддержки биржи.", "На экране — {«поддержка биржи»}.",
      bg="black", figs=[], frame="close",
      props=[P("call", 0.5, 0.78, 0.8, mode="incoming", name="COINBASE", num="СЛУЖБА ПОДДЕРЖКИ")], sfx="heart"),
    nxt(2),
]

# ---------------------------------------------------------------- PART 2
p2 = [
    cover("Звонит «поддержка биржи» — и знает всё.", "street",
          [woman("stand", 0.32, 0.8, "cool")],
          [P("call", 0.68, 0.6, 0.85, mode="incoming", name="COINBASE", num="СЛУЖБА ПОДДЕРЖКИ")]),
    S("Двадцать пятый. Данные клиентов Койнбейс утекли.", "[2025]. Данные клиентов [Coinbase] {утекли}.",
      bg="city", figs=[], props=[], sfx="whoosh"),
    S("Шестьдесят девять тысяч — в чужом списке.", "[69 461] — в {чужом списке}.",
      bg="black", props=[P("note", 0.5, 0.76, 2.0, text="СПИСОК: 69 461")],
      info={"k": "people", "n": 12, "hl": [3, 7, 10], "label": "В СПИСКЕ", "y": 0.28}),
    S("Мошенники звонят от имени биржи.", "Мошенники звонят [от имени биржи].",
      info=None, sticker="1. ЗВОНОК", bg="office", mood="danger",
      figs=[man("sit", 0.3, 0.8, "red", acc=["cap"])],
      props=[P("call", 0.68, 0.6, 0.85, mode="active", name="COINBASE", num="ИСХОДЯЩИЙ", wave=True)]),
    S("Называют адрес. И цифры документов.", "Называют [адрес]. И цифры [документов].",
      sticker=None, bg="black", figs=[], mood="night",
      props=[P("idcard", 0.5, 0.68, 1.0, text="КЛИЕНТ", sub="SSN •••• ••12")]),
    S("Как не поверить? Они знают всё.", "Как {не поверить}? Они знают всё.",
      bg="street", figs=[woman("think", 0.5, 0.9, "cool")], props=[], frame="close", sfx="heart"),
    S("И уговаривают перевести криптовалюту.", "И уговаривают {перевести крипту}.",
      frame=None, bg="black", figs=[],
      props=[P("transfer", 0.5, 0.77, 0.72, amount="₿ 1,5", dest="ПОЛУЧАТЕЛЬ: ???")], sfx="whoosh"),
    S("Звонок — фальшивый. Деньги — настоящие.", "Звонок — {фальшивый}. Деньги — [настоящие].",
      props=[P("call", 0.5, 0.77, 0.72, mode="fake", name="COINBASE", num="СЛУЖБА ПОДДЕРЖКИ")],
      stamp="ФЕЙК", stamp_at=0.3),
    S("Сколько поверило — биржа молчит.", "Сколько поверило — {биржа молчит}.",
      stamp=None, props=[], mood="danger", sfx="riser",
      info={"k": "big", "text": "???", "label": "ОБМАНУТЫХ", "y": 0.28}),
    S("А внутри биржи ищут, кто слил.", "Внутри биржи ищут, [кто слил].",
      info=None, bg="board", mood="night", sticker="2. КРОТЫ",
      figs=[man("point", 0.3, 0.8, "warm", acc=["tie"])], props=[P("magnifier", 0.7, 0.62, 0.9)]),
    S("Система замечала странное ещё месяцы назад.", "Система замечала странное [месяцы назад].",
      sticker=None, bg="office", figs=[], props=[P("laptop", 0.5, 0.86, 1.1, mode="alert", text="ПОДОЗРИТЕЛЬНО")],
      sfx="tick"),
    S("Агенты поддержки копировали лишнее.", "Агенты поддержки {копировали лишнее}.",
      figs=[man("sit", 0.3, 0.8, "red")], props=[P("laptop", 0.66, 0.86, 0.9, mode="code", text="КОПИЯ")]),
    S("Их увольняют.", "Их {увольняют}.",
      figs=[man("walk", 0.4, 0.8, "cool", move=-80, dir=-1, acc=["bag"])], props=[], stamp="УВОЛЕН", stamp_at=0.2),
    S("А шантажисты уже ставят условие.", "А шантажисты ставят {условие}.",
      stamp=None, bg="black", figs=[], mood="danger", sfx="riser", cam="shake",
      props=[P("laptop", 0.5, 0.86, 1.1, mode="alert", text="ПЛАТИ $20 000 000")]),
    S("Двадцать миллионов — и всё останется тайной.", "[$20 млн] — и всё останется {тайной}.",
      sticker="3. ВЫБОР", props=[P("coin", 0.5, 0.74, 0.9)],
      info={"k": "big", "text": "$20 МЛН", "label": "ЦЕНА МОЛЧАНИЯ", "y": 0.28}),
    S("Отказ — и список увидит весь мир.", "Отказ — и список увидит {весь мир}.",
      sticker=None, info=None, props=[P("newspaper", 0.5, 0.74, 1.2, text="УТЕЧКА 69 461 КЛИЕНТА")],
      sfx="boom"),
    S("Ущерб — до четырёхсот миллионов.", "Ущерб — до [$400 млн].",
      props=[P("money", 0.5, 0.86, 1.0, n=5)], mood="night",
      info={"k": "counter", "from": 180, "to": 400, "pre": "$", "suf": " МЛН", "label": "ОЦЕНКА УЩЕРБА",
            "y": 0.26}),
    S("В двадцать раз больше выкупа.", "В [20 раз] больше выкупа.",
      props=[], info={"k": "big", "text": "×20", "label": "БОЛЬШЕ ВЫКУПА", "y": 0.28}, sfx="tick"),
    S("Заплатить — кажется проще.", "Заплатить — {кажется проще}.",
      info=None, bg="office", figs=[man("think", 0.5, 0.9, "warm", acc=["tie"])], frame="close", sfx="heart"),
    S("Глава биржи садится перед камерой.", "Глава биржи садится [перед камерой].",
      frame=None, figs=[man("sit", 0.4, 0.85, "warm", acc=["tie"])],
      props=[P("mobile", 0.75, 0.6, 0.7, scene="none")], mood="danger"),
    S("Включает запись.", "Включает {запись}.", frame="close", sfx="tick", cam="shake"),
    S("Смотрит в объектив. И говорит шантажистам…", "Смотрит в объектив. И говорит {шантажистам}…",
      frame="close", figs=[man("stand", 0.5, 0.95, "red", acc=["tie"])], props=[], sfx="riser", cam="shake"),
    nxt(3),
]

# ---------------------------------------------------------------- PART 3
p3 = [
    cover("Шантажистам отвечают: двадцать миллионов — награда за вас.", "office",
          [man("stand", 0.5, 0.85, "warm", acc=["tie"])],
          [P("wanted", 0.78, 0.55, 0.55, text="$20 000 000")]),
    S("Двадцать пятый. Шантаж криптобиржи Койнбейс.", "[2025]. Шантаж биржи [Coinbase].",
      bg="city", figs=[], props=[], sfx="whoosh"),
    S("Глава биржи записывает видео.", "Глава биржи записывает [видео].",
      bg="office", sticker="1. ОТВЕТ", figs=[man("stand", 0.4, 0.85, "warm", acc=["tie"])],
      props=[P("mobile", 0.76, 0.6, 0.7, scene="none")], sfx="tick"),
    S("«Мы не заплатим ваш выкуп».", "«Мы {не заплатим} ваш выкуп».",
      sticker=None, frame="close", figs=[man("point", 0.5, 0.95, "warm", acc=["tie"])], props=[],
      cam="shake", sfx="boom"),
    S("Вместо выкупа — фонд на двадцать миллионов.", "Вместо выкупа — фонд на [$20 млн].",
      frame=None, bg="black", figs=[], props=[P("money", 0.5, 0.86, 1.0, n=5)],
      info={"k": "counter", "from": 0, "to": 20, "pre": "$", "suf": " МЛН", "label": "НАГРАДА", "y": 0.26}),
    S("За сведения, которые приведут к аресту.", "За сведения, что приведут к [аресту].",
      info=None, props=[P("wanted", 0.5, 0.76, 0.6, text="$20 000 000")]),
    S("И к приговору.", "И к [приговору].", props=[P("gavel", 0.5, 0.7, 1.0)], bg="court", sfx="boom"),
    S("«Теперь вы знаете мой ответ».", "«Теперь вы знаете [мой ответ]».",
      bg="office", props=[], figs=[man("stand", 0.5, 0.9, "warm", acc=["tie"])], frame="close"),
    S("Но платить всё равно придётся. Только не им.", "Платить придётся. Только {не им}.",
      frame=None, mood="danger", sfx="riser", bg="black", figs=[], props=[P("question", 0.5, 0.66, 1.0)]),
    S("Обманутым обещают вернуть деньги.", "Обманутым клиентам — [вернуть деньги].",
      mood="night", sticker="2. ЦЕНА", props=[P("transfer", 0.5, 0.77, 0.72, amount="ВОЗВРАТ", dest="КЛИЕНТУ",
                                                  status="КОМПЕНСАЦИЯ")]),
    S("За квартал — триста семь миллионов.", "За один квартал — [$307 млн].",
      sticker=None, bg="black", props=[P("money", 0.5, 0.86, 1.0, n=6)],
      info={"k": "counter", "from": 0, "to": 307, "pre": "$", "suf": " МЛН", "label": "РАСХОДЫ БИРЖИ", "y": 0.26}),
    S("В пятнадцать раз больше выкупа.", "В [15 раз] больше выкупа.",
      props=[], info={"k": "big", "text": "×15", "label": "БОЛЬШЕ ВЫКУПА", "y": 0.28}, sfx="tick"),
    S("А в декабре — новость из Индии.", "А в декабре — новость из [Индии].",
      info=None, sticker="3. ИНДИЯ", mood="danger", sfx="heart", bg="map",
      props=[]),
    S("Хайдарабад. Задержан бывший агент поддержки.", "[Хайдарабад]. Задержан бывший {агент поддержки}.",
      sticker=None, bg="street", mood="danger",
      figs=[dict(k="cop", pose="stand", x=0.3, s=0.8, rim="cool"), man("stand", 0.65, 0.8, "red", dir=-1)],
      props=[P("police", 0.82, 0.86, 0.7)], fx=["siren"]),
    S("Его подозревают в связи с утечкой.", "Его {подозревают} в связи с утечкой.",
      fx=[], props=[P("handcuffs", 0.5, 0.74, 1.4)], figs=[], bg="black"),
    S("Глава биржи пишет: «Ещё один пойман».", "«Ещё один [пойман]».",
      props=[P("chat", 0.5, 0.77, 0.72, name="COINBASE CEO", msgs=[["Ещё один пойман.", "in"],
                                                                     ["И это не последний.", "in"]])],
      mood="night"),
    S("«И это не последний».", "«И это {не последний}».", props=[], stamp="АРЕСТ", stamp_at=0.2, bg="board"),
    S("Последние известия — декабрь двадцать пятого.", "Последние известия — [декабрь 2025].",
      stamp=None, bg="black", info={"k": "big", "text": "12.2025", "label": "ПОСЛЕДНИЕ ДАННЫЕ", "y": 0.28}),
    S("Приговора нет. Заказчики не названы.", "Приговора {нет}. Заказчики {не названы}.",
      info=None, props=[P("question", 0.5, 0.66, 1.0)], sfx="heart"),
    S("Задержанный считается невиновным до суда.", "Невиновен, пока [суд] не решит.",
      props=[], bg="court", figs=[]),
    S("А ты бы заплатил шантажистам? Пиши: да или нет.", "Заплатил бы? Пиши: [да] или [нет].",
      bg="black", props=[P("coin", 0.5, 0.72, 0.9)], sfx="riser"),
]

CAP = {
    1: (f"{TITLE} — часть 1 из 3\n"
        "Май 2025-го. Крупнейшей криптобирже США приходит письмо: 20 миллионов долларов в биткоинах — или данные "
        "клиентов увидят все. Имена, адреса, фото паспортов 69 461 человека. Пароли целы — так откуда утечка? "
        "След ведёт в службу поддержки… а у клиентов начинают звонить телефоны.\n"
        "Как думаете, что будет дальше? 👇 Часть 2 — в профиле 👉\n"
        "Отправь тому, кто держит деньги в крипте.\n\n" + TAGS),
    2: (f"{TITLE} — часть 2 из 3\n"
        "Мошенники звонят от имени биржи и знают о человеке всё — адрес, цифры документов. Звонок фальшивый, деньги "
        "настоящие. Внутри компании находят подкупленных агентов, а шантажисты ставят условие: 20 миллионов — и всё "
        "останется тайной. Глава биржи включает камеру.\n"
        "Ваша версия — заплатит он или нет? 👇 Начало — в части 1, финал — в части 3.\n"
        "Отправь тому, кто берёт трубку от «службы безопасности».\n\n" + TAGS),
    3: (f"{TITLE} — часть 3 из 3\n"
        "«Мы не заплатим ваш выкуп» — и вместо выкупа биржа объявляет награду в 20 миллионов за помощь в аресте. "
        "Утечка обходится ей в сотни миллионов, обманутым клиентам обещают вернуть деньги. В декабре 2025-го полиция "
        "Хайдарабада задерживает бывшего агента поддержки. Приговора пока нет, заказчики не названы.\n"
        "А ты бы заплатил шантажистам? Да или нет 👇 Начало — в части 1.\n"
        "Отправь тому, кто думает, что его данные в безопасности.\n\n" + TAGS),
}

for n, sc in ((1, p1), (2, p2), (3, p3)):
    ep = {"theme": "toon", "audio": "toon", "title": TITLE, "part": n, "parts_total": 3, "speed": 1.06,
          "caption": CAP[n], "package": {"title": f"{TITLE} — часть {n}", "source": SRC}, "scenes": sc}
    os.makedirs(f"{D}/part{n}", exist_ok=True)
    json.dump(ep, open(f"{D}/part{n}/episode.json", "w"), ensure_ascii=False, indent=1)
    shots = sum(1 for s in sc if s["type"] in ("shot", "cover"))
    words = sum(len(s["parts"][0][0].split()) for s in sc)
    print(n, "shots", shots, "words", words)
