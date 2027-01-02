"""2D animated true-crime theme (episode "theme": "toon", "audio": "toon") for night.mare.share.

Every scene is ONE short shot (one sentence of 3–7 words, ~1–2 s). Flat 2D night illustration drawn with cairo:
dark blue backgrounds with parallax, faceless silhouettes, props, infographics, paper stickers, red stamps.
Nothing stands still: every shot has a camera move; long shots get a punch-in cut in the middle.

Scene types
  cover — first shot (hook sentence): illustration + «ОСНОВАНО НА РЕАЛЬНЫХ СОБЫТИЯХ», big "hook" headline
          («|» = line break), case title in yellow. No subtitles on the cover.
  shot  — {"bg": "<background>", "figs": [...], "props": [...], "fx": [...], "mood": "night|danger|warm",
           "cam": "push|pull|pan_l|pan_r|up|down|shake", "frame": "wide|close", "focus": [x, y],
           "info": {...}, "sticker": "1. БИЛЕТ", "stamp": "ЗАХВАЧЕН", "sfx": "boom|whoosh|tick|riser|thunder|siren|heart",
           "parts": [["tts text", "subtitle with [yellow] and {red} words"]]}
          bg / figs / props / fx / mood are inherited from the previous shot when omitted; cam/frame vary automatically.
  next  — silent end sticker of parts 1–2: {"type": "next", "text": "ЧАСТЬ 2 →", "hold": 1.6, "parts": [["", ""]]}

Backgrounds: city, street, airport, sky, cabin, forest, river, office, board, vault, prison, road, museum, black, map, rail
Figures: {"k": "man|woman|cop|crowd", "pose": "stand|walk|run|sit|point|hold|hands_up|jump|fall|think|crouch|kneel",
          "x": 0..1, "y": ground 0..1 (default per background), "s": scale, "dir": 1|-1, "acc": ["hat","cap","briefcase","bag",
          "note","coat","tie","mask","pickel","rifle","peak"], "move": px/s, "rim": "cool|warm|red"}
Props:   {"k": "<name>", "x": 0..1, "y": 0..1, "s": scale, ...}  names in PROPS below.
Info:    counter, timer, thermo, date, clock, route, radius, people, list, big  (see draw_info)
"""
import math, random, os, json, wave
import numpy as np
import cairo
import engine as E
from engine import p, eo, hexc

W, H = 1080, 1920
C = dict(sky0="#0A1530", sky1="#1B3157", far="#1A2C50", mid="#111F3A", near="#080F1E", sil="#03060C",
         warm="#FFB547", cool="#86B6FF", yel="#FFC83D", ora="#FF8A1F", red="#E5262A", paper="#F3EEE2", ink="#15171D",
         win="#FFCF6B", moon="#EAF0FA", wall="#1A2A47", floor="#0B1426", money="#B9D38E", wood="#3A2A1C")
SUBF = "Montserrat Black"
HEADF = "Montserrat Black"
LABF = "Montserrat ExtraBold"

E.THEMES["toon"] = dict(BG1=C["sky0"], BG2="#000000", CARD="#101A30", GOLD=C["yel"], DARK="#FFFFFF", MUTED="#9AA7C0",
                        TEXT="#FFFFFF", LEAD=0.05,
                        PAL={"gold": C["yel"], "teal": C["cool"], "red": C["red"], "grey": "#5B6B8A", "blue": C["mid"],
                             "violet": "#3B2A6B", "green": "#2E6B4F", "orange": C["ora"], "white": "#FFFFFF", "muted": "#9AA7C0"})
E.NO_HEADER.update({"shot", "cover", "next"})
E.TYPE_TAIL.update({"shot": 0.10, "cover": 0.30, "next": 0.0})
E.NO_FADE.add("toon")
E.BG_HOOKS["toon"] = lambda ctx, tg: (ctx.set_source_rgb(0, 0, 0), ctx.paint())

_CACHE = {}


def rgb(h, a=1.0):
    r, g, b = (h[:3] if isinstance(h, tuple) else hexc(h)[:3])
    return (r, g, b, a)


def src(ctx, h, a=1.0):
    ctx.set_source_rgba(*rgb(h, a))


def mix(h1, h2, k):
    a, b = hexc(h1)[:3], hexc(h2)[:3]
    return tuple(a[i] + (b[i] - a[i]) * k for i in range(3))


def sm(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def pop(t, t0, d=0.25):
    """0 -> overshoot -> 1 scale for pop-ins."""
    k = p(t, t0, d)
    if k <= 0:
        return 0.0
    if k >= 1:
        return 1.0
    c1 = 1.70158
    return 1 + (c1 + 1) * (k - 1) ** 3 + c1 * (k - 1) ** 2


def rrect(ctx, x, y, w, h, r):
    r = min(r, w / 2, h / 2)
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0); ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi); ctx.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    ctx.close_path()


def glow(ctx, x, y, r, col, a):
    g = cairo.RadialGradient(x, y, 0, x, y, r)
    g.add_color_stop_rgba(0, *rgb(col, a)); g.add_color_stop_rgba(1, *rgb(col, 0))
    ctx.set_source(g); ctx.arc(x, y, r, 0, 2 * math.pi); ctx.fill()


def face(ctx, fam, size):
    ctx.select_font_face(fam, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL); ctx.set_font_size(size)


def tw(ctx, s, fam, size):
    face(ctx, fam, size)
    return ctx.text_extents(s).x_advance


def label(ctx, s, x, y, size, col="#FFFFFF", fam=LABF, a=1.0, align="c", stroke=0, spacing=0, shadow=True):
    if a <= 0 or not s:
        return 0
    s = str(s).replace("\u2011", "-")
    face(ctx, fam, size)
    w = ctx.text_extents(s).x_advance + spacing * max(0, len(s) - 1)
    x0 = x - w / 2 if align == "c" else (x - w if align == "r" else x)

    def path(dx=0, dy=0):
        cx = x0 + dx
        if spacing:
            for ch in s:
                ctx.move_to(cx, y + dy); ctx.text_path(ch); cx += ctx.text_extents(ch).x_advance + spacing
        else:
            ctx.move_to(cx, y + dy); ctx.text_path(s)
    if shadow:
        path(size * 0.03, size * 0.07); ctx.set_source_rgba(0, 0, 0, 0.45 * a); ctx.fill()
    path()
    if stroke:
        ctx.set_line_join(cairo.LINE_JOIN_ROUND); ctx.set_line_width(stroke); ctx.set_source_rgba(0, 0, 0, 0.9 * a)
        ctx.stroke_preserve()
    src(ctx, col, a); ctx.fill()
    return w


# ============================================================ camera

CAMS = ["push", "pan_r", "pull", "pan_l", "up", "push", "down", "pan_r"]


class Cam:
    def __init__(self, sc, t, T):
        mode = sc.get("cam", "push"); k = sm(p(t, 0, max(T, 0.1)))
        self.fx, self.fy = (sc.get("focus") or [0.5, 0.62])
        self.fx *= W; self.fy *= H
        z, ox, oy = 1.0, 0.0, 0.0
        if mode == "push":
            z = 1.0 + 0.12 * k
        elif mode == "pull":
            z = 1.12 - 0.12 * k
        elif mode in ("pan_l", "pan_r"):
            z = 1.08; ox = (90 - 180 * k) * (1 if mode == "pan_l" else -1)
        elif mode in ("up", "down"):
            z = 1.08; oy = (70 - 140 * k) * (1 if mode == "up" else -1)
        elif mode == "shake":
            z = 1.06 + 0.05 * k
        if sc.get("frame") == "close":
            z *= 1.38
        if T > 2.6 and t > T * 0.5:   # punch-in cut so no shot holds still for long
            z *= 1.14
        sh = 0.0
        if mode == "shake":
            sh = 7.0
        st = sc.get("_stamp_t")
        if st is not None and st <= t < st + 0.3:
            sh = max(sh, 18 * (1 - (t - st) / 0.3))
        if sh:
            ox += sh * math.sin(t * 91.0); oy += sh * math.cos(t * 77.0)
        self.z, self.ox, self.oy = z, ox, oy

    def apply(self, ctx, depth):
        ctx.translate(self.fx + self.ox * (0.3 + 0.7 * depth), self.fy + self.oy * (0.3 + 0.7 * depth))
        zz = 1 + (self.z - 1) * (0.35 + 0.65 * depth)
        ctx.scale(zz, zz); ctx.translate(-self.fx, -self.fy)


class Layer:
    def __init__(self, ctx, cam, depth):
        self.ctx, self.cam, self.d = ctx, cam, depth

    def __enter__(self):
        self.ctx.save(); self.cam.apply(self.ctx, self.d); return self.ctx

    def __exit__(self, *a):
        self.ctx.restore()


# ============================================================ background pieces

def sky(ctx, top=None, bot=None):
    g = cairo.LinearGradient(0, -200, 0, H)
    g.add_color_stop_rgb(0, *hexc(top or C["sky0"])[:3]); g.add_color_stop_rgb(1, *hexc(bot or C["sky1"])[:3])
    ctx.set_source(g); ctx.rectangle(-400, -400, W + 800, H + 800); ctx.fill()


def stars(ctx, t, n=80, ymax=1000, seed=3):
    rnd = random.Random(seed)
    for _ in range(n):
        x, y, r = rnd.uniform(-200, W + 200), rnd.uniform(-200, ymax), rnd.uniform(1.2, 3.0)
        a = 0.35 + 0.65 * abs(math.sin(t * rnd.uniform(0.6, 2.2) + rnd.uniform(0, 6)))
        ctx.arc(x, y, r, 0, 2 * math.pi); src(ctx, "#FFFFFF", a * 0.8); ctx.fill()


def moon(ctx, x, y, r=70):
    glow(ctx, x, y, r * 4.5, C["cool"], 0.22)
    ctx.arc(x, y, r, 0, 2 * math.pi); src(ctx, C["moon"]); ctx.fill()
    for dx, dy, rr in ((-20, -12, 14), (18, 16, 10), (8, -26, 7)):
        ctx.arc(x + dx * r / 70, y + dy * r / 70, rr * r / 70, 0, 2 * math.pi); src(ctx, "#C9D3E6", 0.7); ctx.fill()


def ground(ctx, gy, col=None, top_col=None):
    g = cairo.LinearGradient(0, gy, 0, H + 300)
    g.add_color_stop_rgb(0, *hexc(top_col or col or C["near"])[:3]); g.add_color_stop_rgb(1, *hexc(col or C["near"])[:3])
    ctx.set_source(g); ctx.rectangle(-400, gy, W + 800, H); ctx.fill()


def skyline(ctx, t, seed, base, hmin, hmax, col, win_p=0.25, win_a=0.9, wmin=80, wmax=170):
    rnd = random.Random(seed); x = -320
    while x < W + 320:
        w = rnd.uniform(wmin, wmax); h = rnd.uniform(hmin, hmax)
        src(ctx, col); ctx.rectangle(x, base - h, w, h + 900); ctx.fill()
        if rnd.random() < 0.3:
            ctx.rectangle(x + w * 0.45, base - h - 40, 5, 40); ctx.fill()
            ctx.arc(x + w * 0.45 + 2.5, base - h - 42, 4, 0, 2 * math.pi); src(ctx, C["red"], 0.5 + 0.5 * math.sin(t * 3 + x)); ctx.fill()
        cw, chh = 16, 22
        for yy in np.arange(base - h + 24, base - 20, 40):
            for xx in np.arange(x + 14, x + w - 20, 30):
                if rnd.random() < win_p:
                    fl = 1.0 if rnd.random() > 0.05 else (0.4 + 0.6 * (math.sin(t * 7 + xx) > 0))
                    src(ctx, C["win"], win_a * rnd.uniform(0.45, 1.0) * fl); ctx.rectangle(xx, yy, cw, chh); ctx.fill()
        x += w + rnd.uniform(0, 14)


def pine(ctx, x, base, h, col):
    w = h * 0.42
    ctx.move_to(x, base - h)
    for i in range(1, 5):
        yy = base - h + h * i * 0.2; ww = w * (0.35 + 0.65 * i / 4) / 2
        ctx.line_to(x + ww, yy); ctx.line_to(x + ww * 0.45, yy - h * 0.02)
    ctx.line_to(x + w * 0.08, base - h * 0.05); ctx.line_to(x + w * 0.08, base); ctx.line_to(x - w * 0.08, base)
    ctx.line_to(x - w * 0.08, base - h * 0.05)
    for i in range(4, 0, -1):
        yy = base - h + h * i * 0.2; ww = w * (0.35 + 0.65 * i / 4) / 2
        ctx.line_to(x - ww * 0.45, yy - h * 0.02); ctx.line_to(x - ww, yy)
    ctx.close_path(); src(ctx, col); ctx.fill()


def treeline(ctx, seed, base, hmin, hmax, col, step=(40, 90)):
    rnd = random.Random(seed); x = -320
    while x < W + 320:
        pine(ctx, x, base, rnd.uniform(hmin, hmax), col); x += rnd.uniform(*step)
    src(ctx, col); ctx.rectangle(-400, base - 2, W + 800, 1200); ctx.fill()


def fog_band(ctx, t, y, h, a=0.18, speed=12, col="#9FB6DA"):
    for i in range(5):
        x = ((i * 380 + t * speed * (1 + i * 0.2)) % (W + 900)) - 450
        g = cairo.RadialGradient(x, y, 0, x, y, h)
        g.add_color_stop_rgba(0, *rgb(col, a)); g.add_color_stop_rgba(1, *rgb(col, 0))
        ctx.save(); ctx.translate(x, y); ctx.scale(2.6, 0.55); ctx.translate(-x, -y)
        ctx.set_source(g); ctx.arc(x, y, h, 0, 2 * math.pi); ctx.fill(); ctx.restore()


def lamp_post(ctx, x, gy, t, h=760, a=1.0):
    src(ctx, C["sil"]); ctx.rectangle(x - 7, gy - h, 14, h); ctx.fill()
    ctx.rectangle(x - 7, gy - h, 90, 10); ctx.fill()
    rrect(ctx, x + 60, gy - h + 4, 60, 26, 8); ctx.fill()
    fl = 0.92 + 0.08 * math.sin(t * 23) * math.sin(t * 7)
    cx, cy = x + 90, gy - h + 30
    g = cairo.LinearGradient(cx, cy, cx, gy)
    g.add_color_stop_rgba(0, *rgb(C["warm"], 0.42 * fl * a)); g.add_color_stop_rgba(1, *rgb(C["warm"], 0.02))
    ctx.move_to(cx - 26, cy); ctx.line_to(cx + 26, cy); ctx.line_to(cx + 260, gy); ctx.line_to(cx - 260, gy); ctx.close_path()
    ctx.set_source(g); ctx.fill()
    ctx.save(); ctx.translate(cx, gy); ctx.scale(1, 0.18); glow(ctx, 0, 0, 300, C["warm"], 0.35 * fl * a); ctx.restore()
    glow(ctx, cx, cy, 70, C["warm"], 0.9 * fl * a)


def plane_side(ctx, x, y, s, t, col=None, lights=True, dir=1, windows=True):
    col = col or C["sil"]
    ctx.save(); ctx.translate(x, y); ctx.scale(s * dir, s)
    src(ctx, col)
    # fuselage
    ctx.move_to(-300, 0); ctx.curve_to(-300, -38, -270, -46, -230, -46); ctx.line_to(250, -46)
    ctx.curve_to(290, -46, 320, -30, 330, -8); ctx.curve_to(320, 14, 290, 18, 250, 18); ctx.line_to(-230, 18)
    ctx.curve_to(-280, 18, -300, 10, -300, 0); ctx.close_path(); ctx.fill()
    # T-tail (727 style) + rear engines
    ctx.move_to(-230, -46); ctx.line_to(-285, -150); ctx.line_to(-250, -150); ctx.line_to(-170, -46); ctx.close_path(); ctx.fill()
    ctx.rectangle(-310, -158, 110, 14); ctx.fill()
    rrect(ctx, -220, -40, 90, 26, 12); ctx.fill()
    # wing
    ctx.move_to(-20, 4); ctx.line_to(80, 4); ctx.line_to(-60, 70); ctx.line_to(-110, 70); ctx.close_path(); ctx.fill()
    if windows:
        for i in range(18):
            wx = -170 + i * 22
            ctx.arc(wx, -22, 4.5, 0, 2 * math.pi); src(ctx, C["win"], 0.85); ctx.fill()
        ctx.move_to(285, -30); ctx.line_to(305, -30); ctx.line_to(312, -18); ctx.line_to(285, -18); ctx.close_path()
        src(ctx, C["win"], 0.6); ctx.fill()
    if lights:
        on = (t * 1.3) % 1 < 0.15
        glow(ctx, -290, -152, 26, C["red"], 0.9 if on else 0.25)
        glow(ctx, -60, 70, 18, "#38E07B", 0.7)
    ctx.restore()


# ============================================================ backgrounds

def bg_city(ctx, t, cam, sc):
    with Layer(ctx, cam, 0.0) as c:
        sky(c); stars(c, t, 90, 900); moon(c, 790, 360, 64)
    with Layer(ctx, cam, 0.25) as c:
        skyline(c, t, 11, 1420, 300, 700, C["far"], 0.18, 0.5)
    with Layer(ctx, cam, 0.5) as c:
        fog_band(c, t, 1380, 260, 0.12)
        skyline(c, t, 23, 1560, 200, 520, C["mid"], 0.25, 0.85, 120, 220)
    with Layer(ctx, cam, 0.85) as c:
        ground(c, 1650, C["near"]); lamp_post(c, 170, 1660, t)


def bg_street(ctx, t, cam, sc):
    with Layer(ctx, cam, 0.0) as c:
        sky(c, "#0A1430", "#172A4C"); stars(c, t, 40, 500)
    with Layer(ctx, cam, 0.4) as c:
        src(c, C["mid"]); c.rectangle(-400, 380, W + 800, 1400); c.fill()
        rnd = random.Random(5)
        for row in range(5):
            for col in range(-1, 6):
                x, y = 40 + col * 210, 470 + row * 230
                lit = rnd.random() < 0.45
                src(c, "#0A1222"); c.rectangle(x, y, 120, 160); c.fill()
                if lit:
                    src(c, C["win"], rnd.uniform(0.55, 0.9)); c.rectangle(x + 8, y + 8, 104, 144); c.fill()
                    src(c, "#0A1222"); c.rectangle(x + 57, y + 8, 6, 144); c.fill()
        src(c, "#060B16"); c.rectangle(-400, 1430, W + 800, 30); c.fill()
    with Layer(ctx, cam, 0.85) as c:
        ground(c, 1650, "#070C18", "#0E1A30")
        # wet reflections
        for i in range(10):
            x = (i * 137) % W
            src(c, C["win"], 0.08); c.rectangle(x, 1680 + (i % 3) * 40, 70, 8); c.fill()
        lamp_post(c, 900, 1660, t, 820)
    if "rain" not in sc.get("fx", []):
        pass


def bg_airport(ctx, t, cam, sc):
    with Layer(ctx, cam, 0.0) as c:
        sky(c, "#081228", "#1D3459"); stars(c, t, 60, 800)
    with Layer(ctx, cam, 0.25) as c:
        skyline(c, t, 41, 1300, 60, 160, C["far"], 0.35, 0.6, 50, 110)
    with Layer(ctx, cam, 0.5) as c:
        # terminal with big lit windows
        src(c, C["mid"]); c.rectangle(-400, 1020, W + 800, 520); c.fill()
        c.move_to(-400, 1020); c.line_to(W + 400, 1020); c.line_to(W + 400, 990); c.line_to(-400, 1000); c.close_path(); c.fill()
        for i in range(-2, 12):
            src(c, C["win"], 0.55 + 0.25 * ((i * 7) % 3) / 2); c.rectangle(i * 110 + 10, 1080, 86, 200); c.fill()
        src(c, "#0B1426"); c.rectangle(-400, 1300, W + 800, 240); c.fill()
        # control tower
        src(c, C["mid"]); c.rectangle(860, 640, 60, 400); c.fill(); rrect(c, 820, 580, 140, 80, 10); c.fill()
        src(c, C["win"], 0.6); c.rectangle(832, 595, 116, 30); c.fill()
    with Layer(ctx, cam, 0.85) as c:
        ground(c, 1540, "#060B16", "#0D1830")
        for row in range(4):
            y = 1600 + row * 70; n = 12 + row * 3
            for i in range(n):
                x = -200 + i * (W + 400) / n + (row * 30)
                on = 0.5 + 0.5 * math.sin(t * 4 - i * 0.6)
                glow(c, x, y, 16 + row * 4, C["warm"] if row % 2 else C["cool"], 0.5 * on + 0.25)
        if sc.get("plane", True):
            plane_side(c, 560 + 30 * math.sin(t * 0.2), 1480, 1.25, t)


def bg_sky(ctx, t, cam, sc):
    with Layer(ctx, cam, 0.0) as c:
        sky(c, "#050C1E", "#1C2F55"); stars(c, t, 110, 1400); moon(c, 260, 420, 80)
    with Layer(ctx, cam, 0.3) as c:
        for i in range(6):
            x = ((i * 300 - t * 60) % (W + 800)) - 400; y = 1100 + (i % 3) * 180
            src(c, "#24395F", 0.85)
            for dx, dy, r in ((0, 0, 90), (80, -30, 80), (160, 0, 95), (240, 10, 70), (-70, 15, 70)):
                c.arc(x + dx, y + dy, r, 0, 2 * math.pi); c.fill()
    with Layer(ctx, cam, 0.6) as c:
        if sc.get("plane", True):
            plane_side(c, 520 + 40 * math.sin(t * 0.3), 820 + 12 * math.sin(t * 1.1), 1.35, t)
    with Layer(ctx, cam, 0.9) as c:
        for i in range(4):
            x = ((i * 420 - t * 220) % (W + 1000)) - 500; y = 1600 + (i % 2) * 160
            src(c, "#2C4472", 0.9)
            for dx, dy, r in ((0, 0, 130), (120, -40, 120), (240, 0, 140), (-110, 20, 100)):
                c.arc(x + dx, y + dy, r, 0, 2 * math.pi); c.fill()


def seat(ctx, x, gy, s=1.0, col=None):
    col = col or "#0A1222"
    ctx.save(); ctx.translate(x, gy); ctx.scale(s, s); src(ctx, col)
    rrect(ctx, -10, -520, 70, 400, 26); ctx.fill()           # back
    rrect(ctx, -10, -150, 230, 60, 20); ctx.fill()           # cushion
    ctx.rectangle(80, -100, 22, 100); ctx.fill()             # leg
    rrect(ctx, -20, -560, 90, 70, 20); ctx.fill()            # headrest
    ctx.restore()


def bg_cabin(ctx, t, cam, sc):
    with Layer(ctx, cam, 0.15) as c:
        g = cairo.LinearGradient(0, 300, 0, 1700)
        g.add_color_stop_rgb(0, *hexc("#16264A")[:3]); g.add_color_stop_rgb(1, *hexc("#0D182E")[:3])
        c.set_source(g); c.rectangle(-400, -400, W + 800, H + 800); c.fill()
        # overhead bins and light strip
        src(c, "#0A1326"); c.rectangle(-400, 420, W + 800, 220); c.fill()
        src(c, C["warm"], 0.55); c.rectangle(-400, 640, W + 800, 8); c.fill()
        g = cairo.LinearGradient(0, 648, 0, 900); g.add_color_stop_rgba(0, *rgb(C["warm"], 0.18)); g.add_color_stop_rgba(1, *rgb(C["warm"], 0))
        c.set_source(g); c.rectangle(-400, 648, W + 800, 260); c.fill()
        # windows with night outside
        for i in range(-2, 7):
            x = i * 230 + 60
            c.save(); c.translate(x + 50, 900); c.scale(1, 1.45); c.arc(0, 0, 50, 0, 2 * math.pi); c.restore()
            src(c, "#050A16"); c.fill_preserve() if False else c.fill()
            c.save(); c.translate(x + 50, 900); c.scale(1, 1.45); c.arc(0, 0, 42, 0, 2 * math.pi); c.restore()
            g = cairo.LinearGradient(0, 840, 0, 960); g.add_color_stop_rgb(0, *hexc("#0B1A3A")[:3]); g.add_color_stop_rgb(1, *hexc("#1F3766")[:3])
            c.set_source(g); c.fill()
            if sc.get("rain_win") or "rain" in sc.get("fx", []):
                for k in range(6):
                    yy = 850 + ((t * 120 + k * 23 + i * 11) % 110)
                    src(c, "#9FB6DA", 0.5); c.rectangle(x + 30 + k * 7, yy, 2, 10); c.fill()
    with Layer(ctx, cam, 0.6) as c:
        src(c, "#08101F"); c.rectangle(-400, 1660, W + 800, 600); c.fill()
        for i in range(-1, 5):
            seat(c, i * 300 - 40, 1660, 1.0, "#0A1427")
    with Layer(ctx, cam, 0.95) as c:
        pass


def bg_forest(ctx, t, cam, sc):
    with Layer(ctx, cam, 0.0) as c:
        sky(c, "#060E22", "#1A2D52"); stars(c, t, 90, 800); moon(c, 780, 380, 70)
    with Layer(ctx, cam, 0.2) as c:
        treeline(c, 7, 1250, 200, 340, "#1B2E52", (30, 60))
        fog_band(c, t, 1240, 240, 0.16)
    with Layer(ctx, cam, 0.5) as c:
        treeline(c, 9, 1450, 380, 620, "#0F1C36", (60, 120))
        fog_band(c, t * 1.4, 1450, 260, 0.14)
    with Layer(ctx, cam, 0.9) as c:
        treeline(c, 13, 1700, 900, 1300, "#04070F", (260, 420))
        ground(c, 1690, "#04070F")


def bg_river(ctx, t, cam, sc):
    with Layer(ctx, cam, 0.0) as c:
        sky(c, "#0A1430", "#2A3F66"); stars(c, t, 60, 700); moon(c, 540, 520, 66)
    with Layer(ctx, cam, 0.3) as c:
        treeline(c, 17, 1150, 90, 170, "#101D38", (24, 46))
        g = cairo.LinearGradient(0, 1148, 0, 1620)
        g.add_color_stop_rgb(0, *hexc("#21365E")[:3]); g.add_color_stop_rgb(1, *hexc("#0B1528")[:3])
        c.set_source(g); c.rectangle(-400, 1148, W + 800, 520); c.fill()
        for i in range(26):
            y = 1170 + i * 17; ww = 30 + i * 6 + 20 * math.sin(t * 2 + i)
            src(c, C["moon"], max(0, 0.55 - i * 0.018)); c.rectangle(540 - ww / 2 + 10 * math.sin(t * 1.5 + i * 0.7), y, ww, 4); c.fill()
        for i in range(30):
            x = (i * 97 + t * 30) % (W + 400) - 200; y = 1200 + (i * 53) % 400
            src(c, "#6F8FC4", 0.18); c.rectangle(x, y, 40, 2); c.fill()
    with Layer(ctx, cam, 0.85) as c:
        c.move_to(-400, 1640)
        for x in range(-400, W + 450, 60):
            c.line_to(x, 1630 + 14 * math.sin(x * 0.01))
        c.line_to(W + 400, H + 300); c.line_to(-400, H + 300); c.close_path()
        g = cairo.LinearGradient(0, 1620, 0, H); g.add_color_stop_rgb(0, *hexc("#2A2B33")[:3]); g.add_color_stop_rgb(1, *hexc("#0B0C12")[:3])
        c.set_source(g); c.fill()


def bg_office(ctx, t, cam, sc):
    with Layer(ctx, cam, 0.15) as c:
        src(c, "#14223F"); c.rectangle(-400, -400, W + 800, H + 800); c.fill()
        # window with blinds and moonlight
        src(c, "#0A1328"); c.rectangle(560, 380, 420, 560); c.fill()
        for i in range(14):
            src(c, "#2B4677", 0.9); c.rectangle(570, 395 + i * 39, 400, 22); c.fill()
        g = cairo.LinearGradient(560, 500, 300, 1500)
        g.add_color_stop_rgba(0, *rgb(C["cool"], 0.13)); g.add_color_stop_rgba(1, *rgb(C["cool"], 0))
        c.move_to(560, 380); c.line_to(980, 380); c.line_to(700, 1660); c.line_to(80, 1660); c.close_path(); c.set_source(g); c.fill()
        # filing cabinet
        src(c, "#0B1428"); c.rectangle(60, 980, 260, 680); c.fill()
        for i in range(4):
            src(c, "#1B2C4E"); c.rectangle(80, 1000 + i * 165, 220, 140); c.fill()
            src(c, "#0B1428"); rrect(c, 160, 1060 + i * 165, 60, 14, 6); c.fill()
    with Layer(ctx, cam, 0.7) as c:
        src(c, "#0B1428"); c.rectangle(-400, 1660, W + 800, 600); c.fill()
        src(c, C["wood"]); c.rectangle(380, 1380, 760, 34); c.fill()
        src(c, "#21170F"); c.rectangle(420, 1414, 40, 250); c.fill(); c.rectangle(1040, 1414, 40, 250); c.fill()
        # desk lamp with warm cone
        src(c, C["sil"]); c.rectangle(860, 1360, 90, 20); c.fill()
        c.set_line_width(12); c.set_line_cap(cairo.LINE_CAP_ROUND); c.move_to(905, 1365); c.line_to(860, 1200); c.line_to(760, 1150); c.stroke()
        c.move_to(700, 1120); c.line_to(800, 1110); c.line_to(790, 1170); c.close_path(); c.fill()
        g = cairo.LinearGradient(750, 1150, 700, 1380)
        g.add_color_stop_rgba(0, *rgb(C["warm"], 0.5)); g.add_color_stop_rgba(1, *rgb(C["warm"], 0.05))
        c.move_to(705, 1150); c.line_to(790, 1160); c.line_to(900, 1380); c.line_to(520, 1380); c.close_path(); c.set_source(g); c.fill()
        c.save(); c.translate(710, 1382); c.scale(1, 0.12); glow(c, 0, 0, 260, C["warm"], 0.5); c.restore()
        for i, (x, r) in enumerate(((600, -6), (660, 4))):
            c.save(); c.translate(x, 1370); c.rotate(math.radians(r)); src(c, C["paper"], 0.9); c.rectangle(-60, -8, 120, 10); c.fill(); c.restore()


def bg_board(ctx, t, cam, sc):
    with Layer(ctx, cam, 0.3) as c:
        src(c, "#2A2219"); c.rectangle(-400, -400, W + 800, H + 800); c.fill()
        rnd = random.Random(9)
        for _ in range(900):
            src(c, "#3B3024", 0.6); c.arc(rnd.uniform(-300, W + 300), rnd.uniform(-300, H + 300), rnd.uniform(1, 3), 0, 6.3); c.fill()
        pins = []
        rnd = random.Random(sc.get("seed", 4))
        spots = [(200, 420), (760, 380), (480, 760), (180, 1120), (820, 1040), (500, 1420), (860, 1560), (170, 1600)]
        for i, (x, y) in enumerate(spots):
            r = rnd.uniform(-8, 8); kind = i % 3
            c.save(); c.translate(x, y); c.rotate(math.radians(r))
            if kind == 0:   # photo of a faceless figure
                src(c, "#E9E4D8"); c.rectangle(-110, -130, 220, 260); c.fill()
                src(c, "#2B3448"); c.rectangle(-95, -115, 190, 190); c.fill()
                src(c, C["sil"]); c.arc(0, -45, 38, 0, 6.3); c.fill(); rrect(c, -70, 0, 140, 90, 40); c.fill()
                label(c, "?", 0, -25, 70, C["yel"], HEADF, shadow=False)
            elif kind == 1:   # note
                src(c, C["paper"]); c.rectangle(-120, -90, 240, 180); c.fill()
                for k in range(5):
                    src(c, "#59606E", 0.8); c.rectangle(-95, -60 + k * 28, rnd.uniform(110, 190), 7); c.fill()
            else:   # map scrap
                src(c, "#CFD9C4"); c.rectangle(-120, -100, 240, 200); c.fill()
                src(c, "#8FB0C9"); c.move_to(-120, 30); c.curve_to(-40, 0, 40, 80, 120, 40); c.line_to(120, 100); c.line_to(-120, 100); c.close_path(); c.fill()
                src(c, C["red"]); c.arc(20, -20, 10, 0, 6.3); c.fill()
            c.restore()
            pins.append((x, y - 110))
        k = sm(p(t, 0.1, 1.2))
        c.set_line_width(4); src(c, C["red"], 0.9)
        for a_, b_ in ((0, 2), (2, 1), (2, 3), (2, 4), (4, 5), (3, 5), (5, 6), (5, 7)):
            (x0, y0), (x1, y1) = pins[a_], pins[b_]
            c.move_to(x0, y0); c.line_to(x0 + (x1 - x0) * k, y0 + (y1 - y0) * k); c.stroke()
        for x, y in pins:
            src(c, C["red"]); c.arc(x, y, 11, 0, 6.3); c.fill(); src(c, "#FFFFFF", 0.6); c.arc(x - 3, y - 3, 3, 0, 6.3); c.fill()


def bg_vault(ctx, t, cam, sc):
    with Layer(ctx, cam, 0.2) as c:
        src(c, "#121E36"); c.rectangle(-400, -400, W + 800, H + 800); c.fill()
        for i in range(-3, 14):
            src(c, "#0E1830"); c.rectangle(-400, i * 160, W + 800, 6); c.fill()
    with Layer(ctx, cam, 0.6) as c:
        cx, cy, R = 540, 1000, 400
        glow(c, cx, cy, 700, C["cool"], 0.12)
        src(c, "#0A1222"); c.arc(cx, cy, R + 40, 0, 6.3); c.fill()
        g = cairo.RadialGradient(cx - 120, cy - 120, 40, cx, cy, R)
        g.add_color_stop_rgb(0, *hexc("#3A5380")[:3]); g.add_color_stop_rgb(1, *hexc("#16233F")[:3])
        c.set_source(g); c.arc(cx, cy, R, 0, 6.3); c.fill()
        for r in (R * 0.82, R * 0.5):
            c.set_line_width(10); src(c, "#0E1830"); c.arc(cx, cy, r, 0, 6.3); c.stroke()
        for i in range(16):
            a = i * math.pi / 8
            src(c, "#7D93BC"); c.arc(cx + math.cos(a) * R * 0.91, cy + math.sin(a) * R * 0.91, 14, 0, 6.3); c.fill()
        rot = t * 0.6 * (sc.get("spin", 1))
        c.set_line_width(26); c.set_line_cap(cairo.LINE_CAP_ROUND); src(c, "#9CB0D6")
        for i in range(3):
            a = rot + i * 2 * math.pi / 3
            c.move_to(cx, cy); c.line_to(cx + math.cos(a) * 170, cy + math.sin(a) * 170); c.stroke()
        src(c, "#C7D4EE"); c.arc(cx, cy, 50, 0, 6.3); c.fill()
    with Layer(ctx, cam, 0.9) as c:
        src(c, "#070D1A"); c.rectangle(-400, 1660, W + 800, 600); c.fill()


def bg_prison(ctx, t, cam, sc):
    with Layer(ctx, cam, 0.0) as c:
        sky(c, "#070E22", "#1A2D52"); stars(c, t, 70, 900)
    with Layer(ctx, cam, 0.35) as c:
        # watch tower + searchlight
        src(c, C["mid"]); c.rectangle(760, 560, 60, 900); c.fill(); rrect(c, 700, 470, 180, 120, 10); c.fill()
        c.move_to(690, 470); c.line_to(790, 410); c.line_to(890, 470); c.close_path(); c.fill()
        a = math.radians(115 + 35 * math.sin(t * 0.9))
        x0, y0 = 760, 540
        g = cairo.LinearGradient(x0, y0, x0 + math.cos(a) * 1400, y0 + math.sin(a) * 1400)
        g.add_color_stop_rgba(0, 1, 1, 0.9, 0.42); g.add_color_stop_rgba(1, 1, 1, 0.9, 0)
        c.move_to(x0, y0)
        c.line_to(x0 + math.cos(a - 0.12) * 1600, y0 + math.sin(a - 0.12) * 1600)
        c.line_to(x0 + math.cos(a + 0.12) * 1600, y0 + math.sin(a + 0.12) * 1600); c.close_path(); c.set_source(g); c.fill()
        glow(c, x0, y0, 60, "#FFFFFF", 0.9)
    with Layer(ctx, cam, 0.6) as c:
        src(c, "#0E1A30"); c.rectangle(-400, 1080, W + 800, 700); c.fill()
        for i in range(-3, 14):
            src(c, "#0B1527"); c.rectangle(i * 120, 1080, 4, 700); c.fill()
        c.set_line_width(3); src(c, "#5C6E92")
        for i in range(-6, 20):
            x = i * 70
            c.arc(x, 1050, 30, 0, 6.3); c.stroke()
        src(c, "#2A3A5C"); c.rectangle(-400, 1076, W + 800, 8); c.fill()
    with Layer(ctx, cam, 0.9) as c:
        ground(c, 1700, "#05090F")


def bg_road(ctx, t, cam, sc):
    with Layer(ctx, cam, 0.0) as c:
        sky(c, "#081128", "#22385F"); stars(c, t, 70, 800); moon(c, 820, 420, 54)
    with Layer(ctx, cam, 0.3) as c:
        c.move_to(-400, 1250)
        for x in range(-400, W + 450, 50):
            c.line_to(x, 1180 - 90 * math.sin(x * 0.004 + 1) - 40 * math.sin(x * 0.013))
        c.line_to(W + 400, 1300); c.line_to(-400, 1300); c.close_path(); src(c, "#14244A"); c.fill()
        treeline(c, 31, 1300, 70, 140, "#0D1A33", (30, 60))
    with Layer(ctx, cam, 0.8) as c:
        src(c, "#060B16"); c.rectangle(-400, 1290, W + 800, 1000); c.fill()
        src(c, "#151E30"); c.move_to(500, 1290); c.line_to(580, 1290); c.line_to(1300, H + 100); c.line_to(-200, H + 100); c.close_path(); c.fill()
        off = (t * 2.2) % 1
        for i in range(8):
            k = (i + off) / 8; kk = k * k
            y = 1290 + kk * 700; w = 4 + 40 * kk; h = 10 + 120 * kk
            src(c, C["yel"], 0.8); c.rectangle(540 - w / 2, y, w, h); c.fill()


def bg_museum(ctx, t, cam, sc):
    with Layer(ctx, cam, 0.2) as c:
        src(c, "#1E1A2A"); c.rectangle(-400, -400, W + 800, H + 800); c.fill()
        src(c, "#151221"); c.rectangle(-400, 1500, W + 800, 30); c.fill()
        frames = [(-60, 620, 300, 380), (380, 560, 320, 420), (820, 640, 280, 340)]
        empty = sc.get("empty", 1)
        for i, (x, y, w, h) in enumerate(frames):
            g = cairo.LinearGradient(x, 0, x + w, 0)
            g.add_color_stop_rgb(0, *hexc("#B8862B")[:3]); g.add_color_stop_rgb(0.5, *hexc("#F2C45C")[:3]); g.add_color_stop_rgb(1, *hexc("#8A6420")[:3])
            c.set_source(g); c.rectangle(x - 24, y - 24, w + 48, h + 48); c.fill()
            if i == empty:
                src(c, "#2A2438"); c.rectangle(x, y, w, h); c.fill()
                src(c, "#3A3350"); c.rectangle(x + 10, y + 10, w - 20, h - 20); c.fill()
            else:   # abstract landscape, not a real artwork
                src(c, "#2D4B6B"); c.rectangle(x, y, w, h); c.fill()
                src(c, "#C98B3A"); c.arc(x + w * 0.7, y + h * 0.35, w * 0.12, 0, 6.3); c.fill()
                src(c, "#1B3048"); c.move_to(x, y + h); c.line_to(x + w * 0.35, y + h * 0.5); c.line_to(x + w * 0.6, y + h * 0.75)
                c.line_to(x + w * 0.85, y + h * 0.45); c.line_to(x + w, y + h * 0.6); c.line_to(x + w, y + h); c.close_path(); c.fill()
            cx = x + w / 2
            g = cairo.LinearGradient(cx, 0, cx, y + h + 300)
            g.add_color_stop_rgba(0, *rgb(C["warm"], 0.32)); g.add_color_stop_rgba(1, *rgb(C["warm"], 0))
            c.move_to(cx - 20, -100); c.line_to(cx + 20, -100); c.line_to(cx + w * 0.8, y + h + 300); c.line_to(cx - w * 0.8, y + h + 300); c.close_path()
            c.set_source(g); c.fill()
    with Layer(ctx, cam, 0.8) as c:
        src(c, "#0C0A14"); c.rectangle(-400, 1660, W + 800, 600); c.fill()
        for x in (180, 540, 900):
            src(c, "#B8862B"); c.rectangle(x - 8, 1430, 16, 230); c.fill(); c.arc(x, 1430, 18, 0, 6.3); c.fill()
        c.set_line_width(14); src(c, "#7A1420"); c.move_to(180, 1450); c.curve_to(300, 1540, 420, 1540, 540, 1450)
        c.curve_to(660, 1540, 780, 1540, 900, 1450); c.stroke()


def bg_black(ctx, t, cam, sc):
    with Layer(ctx, cam, 0.3) as c:
        g = cairo.RadialGradient(540, 900, 50, 540, 900, 1300)
        g.add_color_stop_rgb(0, *hexc("#17284A")[:3]); g.add_color_stop_rgb(1, *hexc("#03060D")[:3])
        c.set_source(g); c.rectangle(-400, -400, W + 800, H + 800); c.fill()
        rnd = random.Random(2)
        for _ in range(60):
            x, y = rnd.uniform(0, W), (rnd.uniform(0, H) - t * rnd.uniform(10, 40)) % H
            src(c, "#9FB6DA", rnd.uniform(0.1, 0.35)); c.arc(x, y, rnd.uniform(1, 3), 0, 6.3); c.fill()


def _land(seed):
    rnd = random.Random(seed); pts = []
    for i in range(40):
        a = i / 40 * 2 * math.pi
        r = 1 + 0.25 * math.sin(3 * a + rnd.uniform(0, 1)) + rnd.uniform(-0.08, 0.08)
        pts.append((math.cos(a) * r, math.sin(a) * r))
    return pts


def bg_map(ctx, t, cam, sc):
    with Layer(ctx, cam, 0.3) as c:
        src(c, "#0C1B36"); c.rectangle(-400, -400, W + 800, H + 800); c.fill()
        c.set_line_width(1.5); src(c, "#1B3260", 0.8)
        for i in range(-4, 30):
            c.move_to(-400, i * 90); c.line_to(W + 400, i * 90); c.stroke(); c.move_to(i * 90 - 400, -400); c.line_to(i * 90 - 400, H + 400); c.stroke()
        for (cx, cy, s, seed) in ((360, 760, 520, 3), (860, 1380, 380, 8), (120, 1500, 300, 12)):
            pts = _land(seed)
            c.move_to(cx + pts[0][0] * s, cy + pts[0][1] * s * 1.2)
            for x, y in pts[1:]:
                c.line_to(cx + x * s, cy + y * s * 1.2)
            c.close_path(); src(c, "#1E3A63"); c.fill_preserve(); c.set_line_width(4); src(c, "#4E78B5", 0.8); c.stroke()


def bg_rail(ctx, t, cam, sc):
    with Layer(ctx, cam, 0.0) as c:
        sky(c, "#081128", "#1E3358"); stars(c, t, 70, 900); moon(c, 260, 400, 56)
    with Layer(ctx, cam, 0.3) as c:
        treeline(c, 51, 1250, 80, 160, "#12213F", (30, 60))
    with Layer(ctx, cam, 0.6) as c:
        x0 = 1300 - (t * 160) % 900 - 500
        for i in range(5):
            x = x0 + i * 330 - 600
            src(c, "#0A1325"); rrect(c, x, 1180, 310, 300, 14); c.fill()
            for k in range(4):
                src(c, C["win"], 0.75); c.rectangle(x + 22 + k * 72, 1230, 50, 70); c.fill()
            src(c, "#04070F"); c.arc(x + 60, 1490, 32, 0, 6.3); c.fill(); c.arc(x + 250, 1490, 32, 0, 6.3); c.fill()
    with Layer(ctx, cam, 0.85) as c:
        ground(c, 1520, "#05090F"); src(c, "#3A4766"); c.rectangle(-400, 1520, W + 800, 8); c.fill()


BGS = dict(city=bg_city, street=bg_street, airport=bg_airport, sky=bg_sky, cabin=bg_cabin, forest=bg_forest,
           river=bg_river, office=bg_office, board=bg_board, vault=bg_vault, prison=bg_prison, road=bg_road,
           museum=bg_museum, black=bg_black, map=bg_map, rail=bg_rail)
GROUND = dict(city=1660, street=1660, airport=1560, sky=1500, cabin=1660, forest=1700, river=1640, office=1660,
              board=1700, vault=1670, prison=1710, road=1700, museum=1670, black=1650, map=1650, rail=1520)


# ============================================================ figures (faceless silhouettes)

def pose_angles(pose, t, ph=0.0):
    """Absolute angles (deg, 0 = straight down, + = forward) for upper arm, forearm, thigh, shin of both sides."""
    A = dict(lean=0, ua=(6, -6), fa=(10, -2), th=(3, -3), sh=(0, 0), rot=0)
    s = math.sin(t * 6 + ph)
    if pose == "walk":
        A.update(ua=(-22 * s, 22 * s), fa=(-10 * s + 15, 22 * s + 15), th=(24 * s, -24 * s), sh=(24 * s - 12 * max(0, s), -24 * s - 12 * max(0, -s)), lean=4)
    elif pose == "run":
        s = math.sin(t * 10 + ph)
        A.update(ua=(-50 * s, 50 * s), fa=(-50 * s + 70, 50 * s + 70), th=(42 * s, -42 * s), sh=(42 * s - 50, -42 * s - 50), lean=14)
    elif pose == "sit":
        A.update(ua=(25, 18), fa=(80, 75), th=(90, 88), sh=(0, -4), lean=-6)
    elif pose == "point":
        A.update(ua=(85, -8), fa=(88, 0))
    elif pose == "hold":
        A.update(ua=(45, -6), fa=(95, 4))
    elif pose == "hands_up":
        A.update(ua=(165, -165), fa=(178, -178))
    elif pose == "jump":
        A.update(ua=(158, -158), fa=(172, -172), th=(12 + 6 * s, -8 - 6 * s), sh=(2, -14))
    elif pose == "fall":
        A.update(ua=(120 + 10 * s, -110), fa=(150, -140), th=(40, -30), sh=(10, -50), rot=t * 70)
    elif pose == "think":
        A.update(ua=(28, -6), fa=(165, 0))
    elif pose == "crouch":
        A.update(ua=(70, 55), fa=(80, 60), th=(100, 95), sh=(-40, -45), lean=40)
    elif pose == "kneel":
        A.update(ua=(50, 20), fa=(80, 40), th=(90, 5), sh=(0, -95), lean=10)
    elif pose == "dance":   # graceful stage dance: one arm raised over the head, the other out, hips sway (crime21 2026-12-09)
        s2 = math.sin(t * 2.4 + ph)
        A.update(ua=(150 + 12 * s2, -95 - 15 * s2), fa=(200 + 10 * s2, -60 - 20 * s2), th=(8 + 10 * s2, -14), sh=(0, -30 - 10 * s2),
                 lean=-4 + 6 * s2)
    return A


def draw_person(ctx, x, gy, h, pose="stand", t=0.0, dir=1, acc=(), kind="man", col=None, rim="cool", ph=0.0, a=1.0):
    col = col or C["sil"]
    A = pose_angles(pose, t, ph)
    hr = h * 0.068
    ua, fa, th, shn = h * 0.17, h * 0.16, h * 0.25, h * 0.245
    lw_arm, lw_leg = h * 0.062, h * 0.082

    def seg(px, py, ang, L):
        r = math.radians(ang)
        return px + math.sin(r) * L * dir, py + math.cos(r) * L

    # leg extent decides hip height (sit/crouch automatically lower)
    ext = max(th * math.cos(math.radians(A["th"][i])) + shn * math.cos(math.radians(A["sh"][i])) for i in (0, 1))
    hip = (x, gy - ext - lw_leg * 0.3)
    if pose == "jump":
        hip = (x, gy - th - shn)
    lean = math.radians(A["lean"])
    torso = h * 0.33
    sh_pt = (hip[0] + math.sin(lean) * torso * dir, hip[1] - math.cos(lean) * torso)
    head = (sh_pt[0] + math.sin(lean) * h * 0.1 * dir, sh_pt[1] - h * 0.1 - hr * 0.6)

    def body(c, colr):
        c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND)
        src(c, colr, a)
        # legs
        for i in (1, 0):
            k = seg(*hip, A["th"][i], th); f = seg(*k, A["sh"][i], shn)
            c.set_line_width(lw_leg); c.move_to(*hip); c.line_to(*k); c.line_to(*f); c.stroke()
            c.move_to(f[0] - lw_leg * 0.2 * dir, f[1]); c.line_to(f[0] + lw_leg * 0.9 * dir, f[1]); c.set_line_width(lw_leg * 0.7); c.stroke()
        # torso / coat
        wsh, whip = h * 0.105, h * 0.085
        nx, ny = math.cos(lean), math.sin(lean)
        c.move_to(sh_pt[0] - wsh * nx, sh_pt[1] - wsh * ny * dir); c.line_to(sh_pt[0] + wsh * nx, sh_pt[1] + wsh * ny * dir)
        coat = ("coat" in acc or kind in ("man", "cop")) and pose not in ("sit", "crouch", "kneel", "jump", "fall")
        bot = h * (0.14 if coat else 0.02)
        c.line_to(hip[0] + whip * 1.15 * nx + math.sin(lean) * bot * -dir, hip[1] + bot)
        c.line_to(hip[0] - whip * 1.15 * nx + math.sin(lean) * bot * -dir, hip[1] + bot)
        c.close_path(); c.fill()
        if kind == "woman":
            c.move_to(hip[0] - whip, hip[1] - 10); c.line_to(hip[0] + whip, hip[1] - 10)
            c.line_to(hip[0] + whip * 1.9, hip[1] + h * 0.22); c.line_to(hip[0] - whip * 1.9, hip[1] + h * 0.22); c.close_path(); c.fill()
        c.arc(sh_pt[0], sh_pt[1], wsh * 0.9, 0, 6.3); c.fill()
        # neck + head
        c.set_line_width(h * 0.05); c.move_to(*sh_pt); c.line_to(*head); c.stroke()
        c.arc(head[0], head[1], hr, 0, 6.3); c.fill()
        if kind == "woman":
            c.arc(head[0] - hr * 0.9 * dir, head[1] - hr * 0.2, hr * 0.62, 0, 6.3); c.fill()
        if "hat" in acc:
            c.save(); c.translate(head[0], head[1] - hr * 0.55); c.scale(1, 0.22); c.arc(0, 0, hr * 1.75, 0, 6.3); c.restore(); c.fill()
            rrect(c, head[0] - hr * 1.0, head[1] - hr * 1.65, hr * 2.0, hr * 1.15, hr * 0.35); c.fill()
        if "cap" in acc or kind == "cop":
            rrect(c, head[0] - hr * 1.05, head[1] - hr * 1.35, hr * 2.1, hr * 0.85, hr * 0.3); c.fill()
            c.move_to(head[0], head[1] - hr * 0.55); c.line_to(head[0] + hr * 1.7 * dir, head[1] - hr * 0.45); c.line_to(head[0], head[1] - hr * 0.3)
            c.close_path(); c.fill()
        if "pickel" in acc:   # Prussian spiked helmet (crime21 2026-12-06)
            c.arc(head[0], head[1] - hr * 0.25, hr * 1.12, math.pi, 2 * math.pi); c.close_path(); c.fill()
            rrect(c, head[0] - hr * 1.35, head[1] - hr * 0.35, hr * 2.7, hr * 0.32, hr * 0.12); c.fill()
            c.move_to(head[0] - hr * 0.22, head[1] - hr * 1.3); c.line_to(head[0], head[1] - hr * 2.25)
            c.line_to(head[0] + hr * 0.22, head[1] - hr * 1.3); c.close_path(); c.fill()
        if "peak" in acc:     # officer's peaked cap
            rrect(c, head[0] - hr * 1.0, head[1] - hr * 1.15, hr * 2.0, hr * 0.62, hr * 0.15); c.fill()
            c.save(); c.translate(head[0] + hr * 0.12 * dir, head[1] - hr * 1.2); c.scale(1, 0.32); c.arc(0, 0, hr * 1.4, 0, 6.3); c.restore(); c.fill()
            c.move_to(head[0], head[1] - hr * 0.6); c.line_to(head[0] + hr * 1.6 * dir, head[1] - hr * 0.35); c.line_to(head[0], head[1] - hr * 0.3)
            c.close_path(); c.fill()
        # arms (far arm first, near arm last)
        hands = []
        for i in (1, 0):
            e = seg(*sh_pt, A["ua"][i], ua); hd = seg(*e, A["fa"][i], fa)
            c.set_line_width(lw_arm); c.move_to(*sh_pt); c.line_to(*e); c.line_to(*hd); c.stroke()
            c.arc(hd[0], hd[1], lw_arm * 0.62, 0, 6.3); c.fill()
            hands.append(hd)
        return hands

    rimc = {"cool": C["cool"], "warm": C["warm"], "red": C["red"]}.get(rim, rim)
    ctx.save()
    if A["rot"]:
        ctx.translate(hip[0], hip[1] - h * 0.2); ctx.rotate(math.radians(A["rot"])); ctx.translate(-hip[0], -(hip[1] - h * 0.2))
    if pose == "sit" and kind != "crowd":   # seat behind the sitter
        ctx.save(); ctx.translate(hip[0] - 0.13 * h * dir, gy); ctx.scale(dir * h / 560, h / 560)
        src(ctx, "#0C1730"); rrect(ctx, -40, -560, 90, 470, 30); ctx.fill(); rrect(ctx, -40, -150, 280, 70, 22); ctx.fill()
        ctx.rectangle(80, -90, 26, 90); ctx.fill(); rrect(ctx, -52, -600, 112, 80, 24); ctx.fill()
        ctx.restore()
    if rim and rim != "none":
        ctx.save(); ctx.translate(-7 * dir, -4); body(ctx, rimc); ctx.restore()
    hands = body(ctx, col)
    near = hands[-1]
    if "mask" in acc:   # pale rubber Halloween mask over the faceless head (crime17 2026-12-06)
        draw_mask(ctx, head[0] + hr * 0.18 * dir, head[1] + hr * 0.05, hr / 100, a)
    if "rifle" in acc:    # rifle with bayonet on the shoulder
        bx, by = sh_pt[0] + h * 0.07 * dir, sh_pt[1] + h * 0.24
        tx, ty = sh_pt[0] + h * 0.12 * dir, sh_pt[1] - h * 0.30
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.set_line_width(h * 0.03); src(ctx, col, a); ctx.move_to(bx, by); ctx.line_to(tx, ty); ctx.stroke()
        ctx.set_line_width(h * 0.045); ctx.move_to(bx, by); ctx.line_to(bx + (tx - bx) * 0.22, by + (ty - by) * 0.22); ctx.stroke()
        ctx.set_line_width(h * 0.009); src(ctx, "#C9D3E6", 0.9 * a)
        ctx.move_to(tx, ty); ctx.line_to(tx + (tx - bx) * 0.2, ty + (ty - by) * 0.2); ctx.stroke()
    if "peak" in acc:     # gold epaulettes + cap band + sabre for the captain
        for sx in (-1, 1):
            glow(ctx, sh_pt[0] + sx * h * 0.085, sh_pt[1] - h * 0.005, h * 0.05, C["yel"], 0.55 * a)
            src(ctx, C["yel"], 0.9 * a); ctx.save(); ctx.translate(sh_pt[0] + sx * h * 0.085, sh_pt[1] - h * 0.005); ctx.scale(1, 0.45)
            ctx.arc(0, 0, h * 0.032, 0, 6.3); ctx.restore(); ctx.fill()
        src(ctx, C["red"], 0.9 * a); ctx.rectangle(head[0] - hr * 1.0, head[1] - hr * 0.85, hr * 2.0, hr * 0.22); ctx.fill()
        ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.set_line_width(h * 0.012); src(ctx, "#C9D3E6", 0.85 * a)
        ctx.move_to(hip[0] - h * 0.02 * dir, hip[1] + h * 0.02)
        ctx.curve_to(hip[0] - h * 0.08 * dir, hip[1] + h * 0.15, hip[0] - h * 0.13 * dir, hip[1] + h * 0.26, hip[0] - h * 0.2 * dir, hip[1] + h * 0.33)
        ctx.stroke()
    if "pickel" in acc:   # brass glint on the helmet spike
        glow(ctx, head[0], head[1] - hr * 1.9, hr * 0.7, C["yel"], 0.35 * a)
    if "briefcase" in acc:
        PROPS["briefcase"](ctx, near[0] + 4 * dir, near[1] + h * 0.07, h / 900, t, {})
    if "bag" in acc:
        PROPS["bag"](ctx, near[0], near[1] + h * 0.09, h / 1000, t, {})
    if "note" in acc:
        PROPS["note"](ctx, near[0] + 30 * dir, near[1] - 10, h / 1100, t, {})
    if "tie" in acc:
        src(ctx, "#000000", a); ctx.move_to(sh_pt[0], sh_pt[1] + 8); ctx.line_to(sh_pt[0] + 10, sh_pt[1] + h * 0.14); ctx.line_to(sh_pt[0] - 10, sh_pt[1] + h * 0.14); ctx.close_path(); ctx.fill()
    if pose == "jump":
        PROPS["parachute"](ctx, head[0], head[1] - h * 1.05, h / 520, t, {})
        ctx.set_line_width(2.5); src(ctx, "#C9D3E6", 0.8)
        for dx in (-1, -0.4, 0.4, 1):
            ctx.move_to(head[0] + dx * h * 0.55, head[1] - h * 0.85); ctx.line_to(near[0], near[1]); ctx.stroke()
    ctx.restore()
    return near


def draw_figs(ctx, figs, t, gy0):
    for i, f in enumerate(figs):
        k = f.get("k", "man")
        x = f.get("x", 0.5) * W + f.get("move", 0) * t
        gy = f["y"] * H if "y" in f else gy0
        h = 600 * f.get("s", 1.0)
        if k == "crowd":
            rnd = random.Random(i + 7)
            for j in range(int(f.get("n", 7))):
                xx = x + (j - f.get("n", 7) / 2) * h * 0.24 + rnd.uniform(-10, 10)
                draw_person(ctx, xx, gy + rnd.uniform(-8, 8), h * rnd.uniform(0.85, 1.05), "stand", t, rnd.choice((1, -1)),
                            ("hat",) if rnd.random() < 0.4 else (), "woman" if rnd.random() < 0.35 else "man", rim=f.get("rim", "cool"))
            continue
        draw_person(ctx, x, gy, h, f.get("pose", "stand"), t, f.get("dir", 1), tuple(f.get("acc", ())),
                    "woman" if k == "woman" else ("cop" if k == "cop" else "man"), rim=f.get("rim", "cool"), ph=i * 1.7)


# ============================================================ props

def pr_briefcase(c, x, y, s, t, o):
    c.save(); c.translate(x, y); c.scale(s, s)
    if o.get("open"):
        src(c, "#1B140E"); rrect(c, -95, -150, 190, 120, 10); c.fill()            # lid
        src(c, "#2A1F15"); rrect(c, -95, -30, 190, 100, 10); c.fill()
        for i in range(4):
            src(c, C["red"]); rrect(c, -78 + i * 40, -22, 30, 80, 6); c.fill()
        c.set_line_width(4)
        for col, dy in ((C["yel"], 0), ("#5BA7FF", 14)):
            src(c, col); c.move_to(-80, 10 + dy); c.curve_to(-20, -40 + dy, 20, 60 + dy, 85, 0 + dy); c.stroke()
        glow(c, 0, 10, 160, C["red"], 0.18 + 0.1 * math.sin(t * 6))
    else:
        src(c, "#20170F"); rrect(c, -95, -60, 190, 125, 12); c.fill()
        c.set_line_width(10); c.arc(0, -66, 26, math.pi, 2 * math.pi); c.stroke()
        src(c, "#B99657"); c.rectangle(-60, -46, 16, 12); c.fill(); c.rectangle(44, -46, 16, 12); c.fill()
    c.restore()


def pr_money(c, x, y, s, t, o):
    c.save(); c.translate(x, y); c.scale(s, s)
    n = int(o.get("n", 5))
    for i in range(n):
        dx, dy = (i % 3) * 70 - 70, -(i // 3) * 42
        for k in range(6):
            src(c, mix(C["money"], "#6E8A4E", k / 8) if k < 5 else C["money"]); rrect(c, dx - 60, dy - k * 6, 120, 52, 4); c.fill()
        src(c, C["yel"]); c.rectangle(dx - 12, dy - 30, 24, 52); c.fill()
        label(c, "$", dx + 34, dy + 8, 26, "#4E6A36", HEADF, shadow=False)
    glow(c, 0, -20, 220, C["yel"], 0.12)
    c.restore()


def pr_bag(c, x, y, s, t, o):
    c.save(); c.translate(x, y); c.scale(s, s)
    src(c, "#4C4231"); c.move_to(-40, -110); c.curve_to(-120, -40, -120, 90, 0, 90); c.curve_to(120, 90, 120, -40, 40, -110); c.close_path(); c.fill()
    src(c, "#2F2A20"); c.rectangle(-46, -122, 92, 18); c.fill()
    label(c, "$", 0, 40, 90, C["yel"], HEADF, shadow=False)
    c.restore()


def pr_note(c, x, y, s, t, o):
    c.save(); c.translate(x, y); c.rotate(math.radians(o.get("r", -6))); c.scale(s, s)
    src(c, C["paper"]); c.rectangle(-110, -75, 220, 150); c.fill()
    if o.get("text"):
        lines = o["text"].split("|"); fs = 34
        while fs > 16 and max(tw(c, l, HEADF, fs) for l in lines) > 196:
            fs -= 1
        y0 = 10 - (len(lines) - 1) * fs * 0.55
        for i, l in enumerate(lines):
            label(c, l, 0, y0 + i * fs * 1.1, fs, C["red"], HEADF, shadow=False)
    else:
        for k in range(4):
            src(c, "#4B5263", 0.85); c.rectangle(-85, -45 + k * 30, 150 - k * 22, 8); c.fill()
    c.restore()


def pr_parachute(c, x, y, s, t, o):
    c.save(); c.translate(x, y + 6 * math.sin(t * 2)); c.scale(s, s)
    for i in range(6):
        a0, a1 = math.pi + i * math.pi / 6, math.pi + (i + 1) * math.pi / 6
        src(c, "#E9E4D8" if i % 2 else C["ora"]); c.move_to(0, 40); c.arc(0, 40, 230, a0, a1); c.close_path(); c.fill()
    src(c, "#0A1222", 0.35); c.save(); c.scale(1, 0.25); c.arc(0, 160, 230, 0, math.pi); c.restore(); c.fill()
    c.restore()


def pr_plane(c, x, y, s, t, o):
    plane_side(c, x, y, s, t, dir=o.get("dir", 1))


def pr_car(c, x, y, s, t, o):
    c.save(); c.translate(x, y); c.scale(s * o.get("dir", 1), s)
    src(c, "#05080F")
    c.move_to(-260, -30); c.line_to(-250, -100); c.line_to(-140, -110); c.line_to(-80, -180); c.line_to(90, -180); c.line_to(160, -110)
    c.line_to(250, -100); c.line_to(265, -30); c.close_path(); c.fill()
    src(c, "#1F3159"); c.move_to(-60, -165); c.line_to(0, -165); c.line_to(0, -115); c.line_to(-110, -115); c.close_path(); c.fill()
    c.move_to(20, -165); c.line_to(80, -165); c.line_to(130, -115); c.line_to(20, -115); c.close_path(); c.fill()
    for wx in (-160, 160):
        src(c, "#000000"); c.arc(wx, -30, 52, 0, 6.3); c.fill(); src(c, "#3A4766"); c.arc(wx, -30, 20, 0, 6.3); c.fill()
    g = cairo.LinearGradient(260, -70, 900, -70)
    g.add_color_stop_rgba(0, *rgb("#FFF3C4", 0.55)); g.add_color_stop_rgba(1, *rgb("#FFF3C4", 0))
    c.move_to(262, -80); c.line_to(900, -190); c.line_to(900, 60); c.line_to(262, -55); c.close_path(); c.set_source(g); c.fill()
    glow(c, 262, -70, 40, "#FFF3C4", 0.9); glow(c, -258, -75, 30, C["red"], 0.9)
    if o.get("police"):
        on = (t * 4) % 1 < 0.5
        rrect(c, -40, -200, 80, 22, 6); src(c, "#111111"); c.fill()
        glow(c, -20, -192, 120, C["red"] if on else "#2E6BFF", 0.7); glow(c, 20, -192, 120, "#2E6BFF" if on else C["red"], 0.7)
    c.restore()


def pr_door(c, x, y, s, t, o):
    c.save(); c.translate(x, y); c.scale(s, s)
    src(c, "#0A1222"); c.rectangle(-150, -620, 300, 620); c.fill()
    op = o.get("open", 0.25 + 0.05 * math.sin(t * 2))
    g = cairo.LinearGradient(-120, 0, 120, 0); g.add_color_stop_rgba(0, *rgb(C["warm"], 0.9)); g.add_color_stop_rgba(1, *rgb(C["warm"], 0.5))
    c.set_source(g); c.rectangle(-130, -600, 260 * op, 600); c.fill()
    src(c, "#1B2A47"); c.move_to(-130 + 260 * op, -600); c.line_to(130, -620); c.line_to(130, 20); c.line_to(-130 + 260 * op, 0); c.close_path(); c.fill()
    c.move_to(-130, 0); c.line_to(-130 + 260 * op, 0); c.line_to(-130 + 900 * op, 300); c.line_to(-130, 300); c.close_path()
    src(c, C["warm"], 0.18); c.fill()
    c.restore()


def pr_safe(c, x, y, s, t, o):
    c.save(); c.translate(x, y); c.scale(s, s)
    src(c, "#1E2E50"); rrect(c, -170, -340, 340, 340, 18); c.fill()
    src(c, "#2C416B"); rrect(c, -140, -310, 280, 280, 12); c.fill()
    src(c, "#9CB0D6"); c.arc(0, -170, 60, 0, 6.3); c.fill(); src(c, "#2C416B"); c.arc(0, -170, 44, 0, 6.3); c.fill()
    a = t * 3; c.set_line_width(8); src(c, "#C7D4EE"); c.move_to(0, -170); c.line_to(math.cos(a) * 40, -170 + math.sin(a) * 40); c.stroke()
    c.restore()


def pr_phone(c, x, y, s, t, o):
    c.save(); c.translate(x, y + (3 * math.sin(t * 40) if o.get("ring") else 0)); c.scale(s, s)
    if o.get("style") == "smart":
        # smartphone (encrypted chat): dark body, glowing screen with message bubbles and a lock; y = bottom
        glow(c, 0, -170, 230, C["cool"], 0.18)
        src(c, "#0A0F1C"); rrect(c, -95, -340, 190, 340, 28); c.fill()
        src(c, "#33415F"); c.set_line_width(4); rrect(c, -95, -340, 190, 340, 28); c.stroke()
        src(c, "#13233F"); rrect(c, -80, -318, 160, 290, 14); c.fill()
        for i, (bx, bw, col) in enumerate(((-62, 100, "#2F7BFF"), (-20, 92, "#3FCB7A"), (-62, 84, "#2F7BFF"), (-30, 102, "#3FCB7A"))):
            if (t * 2.2) % 5 < i:
                break
            src(c, col, 0.9); rrect(c, bx, -298 + i * 52, bw, 36, 12); c.fill()
        src(c, C["yel"]); c.set_line_width(6); c.arc(0, -78, 16, 3.14, 6.28); c.stroke()
        rrect(c, -22, -78, 44, 34, 6); c.fill()
        if o.get("text"):
            label(c, o["text"], 0, 50, 40, C["yel"], HEADF, shadow=False)
        c.restore(); return
    src(c, "#0A0F1C"); c.move_to(-120, 0); c.line_to(-90, -110); c.line_to(90, -110); c.line_to(120, 0); c.close_path(); c.fill()
    rrect(c, -130, -170, 260, 50, 24); c.fill()
    src(c, "#2C416B"); c.arc(0, -55, 42, 0, 6.3); c.fill()
    if o.get("ring"):
        c.set_line_width(5); src(c, C["yel"])
        for r in (170, 210):
            c.arc(0, -90, r, -2.4, -0.7); c.stroke()
    c.restore()


def pr_clock(c, x, y, s, t, o):
    c.save(); c.translate(x, y); c.scale(s, s)
    src(c, "#E9E4D8"); c.arc(0, 0, 120, 0, 6.3); c.fill(); src(c, "#0A1222"); c.set_line_width(12); c.arc(0, 0, 120, 0, 6.3); c.stroke()
    for i in range(12):
        a = i * math.pi / 6; c.set_line_width(5); c.move_to(math.sin(a) * 96, -math.cos(a) * 96); c.line_to(math.sin(a) * 108, -math.cos(a) * 108); c.stroke()
    a1, a2 = t * 0.5 + 1, t * 6
    c.set_line_width(9); c.move_to(0, 0); c.line_to(math.sin(a1) * 60, -math.cos(a1) * 60); c.stroke()
    src(c, C["red"]); c.set_line_width(5); c.move_to(0, 0); c.line_to(math.sin(a2) * 95, -math.cos(a2) * 95); c.stroke()
    c.restore()


def pr_magnifier(c, x, y, s, t, o):
    c.save(); c.translate(x + 20 * math.sin(t * 1.5), y + 10 * math.cos(t * 1.3)); c.scale(s, s)
    c.set_line_width(26); c.set_line_cap(cairo.LINE_CAP_ROUND); src(c, "#1B1510"); c.move_to(90, 90); c.line_to(200, 200); c.stroke()
    glow(c, 0, 0, 130, C["cool"], 0.25)
    c.set_line_width(16); src(c, "#B99657"); c.arc(0, 0, 120, 0, 6.3); c.stroke()
    src(c, "#FFFFFF", 0.35); c.arc(-40, -40, 30, 0, 6.3); c.fill()
    c.restore()


def pr_fingerprint(c, x, y, s, t, o):
    c.save(); c.translate(x, y); c.scale(s, s)
    glow(c, 0, 0, 260, C["cool"], 0.25)
    c.set_line_width(7); src(c, C["cool"], 0.9)
    k = sm(p(t, 0, 0.8))
    for i in range(1, 10):
        c.save(); c.scale(0.8, 1); c.arc(0, 0, i * 18, math.pi * (0.1 + 0.05 * (i % 3)), math.pi * (0.1 + 1.85 * k)); c.restore(); c.stroke()
    c.restore()


def pr_footprints(c, x, y, s, t, o):
    c.save(); c.translate(x, y); c.scale(s, s)
    for i in range(8):
        if t < i * 0.18:
            break
        dx, dy = i * 110, (-1) ** i * 30
        src(c, "#9FB6DA", 0.6); c.save(); c.translate(dx, dy); c.scale(1.6, 0.8); c.arc(0, 0, 22, 0, 6.3); c.restore(); c.fill()
    c.restore()


def pr_handcuffs(c, x, y, s, t, o):
    c.save(); c.translate(x, y); c.rotate(0.2 * math.sin(t * 2)); c.scale(s, s)
    c.set_line_width(22); src(c, "#AAB6CC")
    c.arc(-90, 0, 70, 0, 6.3); c.stroke(); c.arc(90, 0, 70, 0, 6.3); c.stroke()
    c.set_line_width(10); c.move_to(-20, 0); c.line_to(20, 0); c.stroke()
    c.restore()


def pr_newspaper(c, x, y, s, t, o):
    c.save(); c.translate(x, y); c.rotate(math.radians(o.get("r", -4) + 360 * (1 - sm(p(t, 0, 0.5))))); c.scale(s * (0.2 + 0.8 * sm(p(t, 0, 0.5))), s * (0.2 + 0.8 * sm(p(t, 0, 0.5))))
    src(c, "#E7E2D5"); c.rectangle(-260, -330, 520, 660); c.fill()
    head = o.get("text", "СЕНСАЦИЯ")
    sz = 64
    while sz > 26 and tw(c, head, HEADF, sz) > 470:
        sz -= 4
    label(c, head, 0, -230, sz, C["ink"], HEADF, shadow=False)
    src(c, C["ink"]); c.rectangle(-230, -205, 460, 6); c.fill()
    src(c, "#3A4766"); c.rectangle(-230, -180, 220, 240); c.fill()
    src(c, C["sil"]); c.arc(-120, -100, 40, 0, 6.3); c.fill(); rrect(c, -190, -55, 140, 110, 40); c.fill()
    label(c, "?", -120, -78, 60, C["yel"], HEADF, shadow=False)
    for k in range(10):
        src(c, "#6B6F7A"); c.rectangle(10 if k < 6 else -230, -170 + k * 34 if k < 6 else 90 + (k - 6) * 34, 220 if k < 6 else 460, 10); c.fill()
    c.restore()


def pr_ticket(c, x, y, s, t, o):
    c.save(); c.translate(x, y); c.rotate(math.radians(-8)); c.scale(s, s)
    src(c, C["paper"]); rrect(c, -230, -95, 460, 190, 14); c.fill()
    src(c, C["ora"]); c.rectangle(-230, -95, 110, 190); c.fill()
    c.set_line_width(4); c.set_dash([10, 8]); src(c, "#7A7368"); c.move_to(-120, -95); c.line_to(-120, 95); c.stroke(); c.set_dash([])
    label(c, o.get("text", "БИЛЕТ"), 50, -10, 44, C["ink"], HEADF, shadow=False)
    label(c, o.get("sub", ""), 50, 46, 30, "#59606E", LABF, shadow=False)
    c.restore()


def pr_frame(c, x, y, s, t, o):
    c.save(); c.translate(x, y); c.scale(s, s)
    g = cairo.LinearGradient(-200, 0, 200, 0)
    g.add_color_stop_rgb(0, *hexc("#B8862B")[:3]); g.add_color_stop_rgb(0.5, *hexc("#F2C45C")[:3]); g.add_color_stop_rgb(1, *hexc("#8A6420")[:3])
    c.set_source(g); c.rectangle(-200, -250, 400, 500); c.fill()
    src(c, "#2A2438" if o.get("empty", True) else "#2D4B6B"); c.rectangle(-165, -215, 330, 430); c.fill()
    c.restore()


def pr_question(c, x, y, s, t, o):
    c.save(); c.translate(x, y + 10 * math.sin(t * 2)); c.scale(s, s)
    glow(c, 0, -60, 260, C["yel"], 0.25)
    label(c, "?", 0, 60, 300, C["yel"], HEADF, stroke=10)
    c.restore()


def pr_key(c, x, y, s, t, o):
    c.save(); c.translate(x, y); c.rotate(0.3 * math.sin(t * 2)); c.scale(s, s)
    c.set_line_width(26); src(c, C["yel"]); c.arc(-90, 0, 55, 0, 6.3); c.stroke()
    c.rectangle(-35, -13, 200, 26); c.fill(); c.rectangle(120, 13, 22, 40); c.fill(); c.rectangle(80, 13, 22, 30); c.fill()
    c.restore()


def pr_lamp(c, x, y, s, t, o):
    lamp_post(c, x, y, t, 700 * s)


def pr_tie(c, x, y, s, t, o):
    c.save(); c.translate(x, y); c.rotate(0.15 * math.sin(t)); c.scale(s, s)
    glow(c, 0, 80, 240, C["cool"], 0.2)
    src(c, "#05070D"); c.move_to(-40, -110); c.line_to(40, -110); c.line_to(25, -60); c.line_to(-25, -60); c.close_path(); c.fill()
    c.move_to(-25, -60); c.line_to(25, -60); c.line_to(55, 200); c.line_to(0, 260); c.line_to(-55, 200); c.close_path(); c.fill()
    src(c, "#B99657"); c.rectangle(-60, -10, 120, 14); c.fill()
    c.restore()


def pr_police(c, x, y, s, t, o):
    pr_car(c, x, y, s, t, dict(o, police=True))


PROPS = dict(briefcase=pr_briefcase, bomb=lambda c, x, y, s, t, o: pr_briefcase(c, x, y, s, t, dict(o, open=True)),
             money=pr_money, bag=pr_bag, note=pr_note, parachute=pr_parachute, plane=pr_plane, car=pr_car, police=pr_police,
             door=pr_door, safe=pr_safe, phone=pr_phone, clock=pr_clock, magnifier=pr_magnifier, fingerprint=pr_fingerprint,
             footprints=pr_footprints, handcuffs=pr_handcuffs, newspaper=pr_newspaper, ticket=pr_ticket, frame=pr_frame,
             question=pr_question, key=pr_key, lamp=pr_lamp, tie=pr_tie)


def pr_laptop(c, x, y, s, t, o):
    """Laptop seen from the front; o: {"mode": "code|alert|ok", "text": "..."}."""
    c.save(); c.translate(x, y); c.scale(s, s)
    mode = o.get("mode", "code")
    glowc = {"code": C["cool"], "alert": C["red"], "ok": "#38E07B"}.get(mode, C["cool"])
    glow(c, 0, -150, 420, glowc, 0.22 + (0.1 * (math.sin(t * 8) > 0) if mode == "alert" else 0))
    src(c, "#0B1220"); rrect(c, -230, -320, 460, 300, 16); c.fill()                  # lid
    scr = "#081A2E" if mode != "alert" else "#2A0608"
    src(c, scr); rrect(c, -210, -300, 420, 260, 8); c.fill()                         # screen
    if mode == "alert":
        on = (t * 2.5) % 1 < 0.6
        c.move_to(0, -270); c.line_to(70, -150); c.line_to(-70, -150); c.close_path(); src(c, C["red"], 1 if on else 0.5); c.fill()
        label(c, "!", 0, -168, 80, "#FFFFFF", HEADF, shadow=False)
        label(c, o.get("text", "ДОСТУП"), 0, -90, 34, C["red"], HEADF, shadow=False)
    else:
        rnd = random.Random(7); n = int((t * 9) % 9) + 1
        for i in range(9):
            if i >= n and mode == "code":
                break
            w_ = rnd.uniform(90, 330); col = rnd.choice([C["cool"], "#38E07B", C["yel"], "#9AA7C0"])
            src(c, col, 0.85); c.rectangle(-190 + (i % 3) * 16, -285 + i * 26, w_, 10); c.fill()
        if o.get("text"):
            label(c, o["text"], 0, -60, 30, C["yel"], HEADF, shadow=False)
    src(c, "#111A2C"); c.move_to(-280, -20); c.line_to(280, -20); c.line_to(300, 10); c.line_to(-300, 10); c.close_path(); c.fill()  # base
    src(c, "#1E2A44"); c.rectangle(-60, -16, 120, 8); c.fill()
    c.restore()


def pr_coin(c, x, y, s, t, o):
    """Spinning gold crypto coin with a ₿ mark; o: {"n": stack count, "mark": other text instead of ₿ (e.g. "UST")}."""
    c.save(); c.translate(x, y + 8 * math.sin(t * 2)); c.scale(s, s)
    glow(c, 0, 0, 260, C["yel"], 0.25)
    sx = max(0.15, abs(math.cos(t * 2.2)))
    c.save(); c.scale(sx, 1)
    src(c, "#B8862B"); c.arc(0, 8, 120, 0, 2 * math.pi); c.fill()
    g = cairo.RadialGradient(-40, -40, 10, 0, 0, 125)
    g.add_color_stop_rgb(0, *hexc("#FFE28A")[:3]); g.add_color_stop_rgb(1, *hexc("#E0A21E")[:3])
    c.set_source(g); c.arc(0, 0, 120, 0, 2 * math.pi); c.fill()
    c.set_line_width(8); src(c, "#B8862B"); c.arc(0, 0, 96, 0, 2 * math.pi); c.stroke()
    if sx > 0.45:
        mk = o.get("mark", "₿")
        label(c, mk, 0, 46 if len(mk) < 2 else 24, 130 if len(mk) < 2 else (64 if len(mk) <= 4 else 48), "#8A5A10", HEADF, shadow=False)
    c.restore(); c.restore()


def pr_server(c, x, y, s, t, o):
    """Server rack with blinking lights (red when o.alert)."""
    c.save(); c.translate(x, y); c.scale(s, s)
    src(c, "#0A1222"); rrect(c, -150, -620, 300, 620, 12); c.fill()
    for i in range(8):
        yy = -600 + i * 74
        src(c, "#16233F"); rrect(c, -130, yy, 260, 60, 6); c.fill()
        for k in range(4):
            on = math.sin(t * (5 + k) + i * 1.7 + k) > 0
            col = C["red"] if o.get("alert") else ("#38E07B" if k % 2 else C["cool"])
            glow(c, 70 + k * 14, yy + 30, 10, col, 0.9 if on else 0.2)
        src(c, "#0A1222"); c.rectangle(-115, yy + 22, 120, 14); c.fill()
    c.restore()


PROPS.update(laptop=pr_laptop, coin=pr_coin, server=pr_server)


# ---- sewer tunnel / safe-deposit wall backgrounds + moto, wine, torch props (crime17 2026-12-04)

def bg_sewer(ctx, t, cam, sc):
    """Brick sewer tunnel with an arch, a water channel and a lamp glow."""
    with Layer(ctx, cam, 0.15) as c:
        src(c, "#0B1324"); c.rectangle(-400, -400, W + 800, H + 800); c.fill()
        # far arch (vanishing tunnel)
        glow(c, 540, 1180, 420, C["warm"], 0.10)
        src(c, "#04070E"); c.arc(540, 1150, 170, math.pi, 0); c.line_to(710, 1420); c.line_to(370, 1420); c.close_path(); c.fill()
    with Layer(ctx, cam, 0.45) as c:
        # brick arch walls
        for ring in range(10):
            r0 = 300 + ring * 70
            c.set_line_width(64); src(c, "#1C2B49" if ring % 2 else "#16243F")
            c.arc(540, 1150, r0, math.pi, 2 * math.pi); c.stroke()
            for k in range(14):
                a = math.pi + k * math.pi / 13 + (ring % 2) * 0.12
                c.set_line_width(4); src(c, "#0B1324")
                c.move_to(540 + math.cos(a) * (r0 - 32), 1150 + math.sin(a) * (r0 - 32))
                c.line_to(540 + math.cos(a) * (r0 + 32), 1150 + math.sin(a) * (r0 + 32)); c.stroke()
        src(c, "#16243F"); c.rectangle(-400, 1150, 640, 560); c.fill(); c.rectangle(840, 1150, 640, 560); c.fill()
        for i in range(9):
            src(c, "#0B1324"); c.rectangle(-400, 1180 + i * 60, 640, 4); c.fill(); c.rectangle(840, 1180 + i * 60, 640, 4); c.fill()
        # pipe + lamp
        src(c, "#2B3B5C"); c.rectangle(-400, 1000, 560, 34); c.fill()
        glow(c, 900, 760, 260, C["warm"], 0.35); src(c, C["warm"]); c.arc(900, 760, 18, 0, 6.3); c.fill()
    with Layer(ctx, cam, 0.85) as c:
        g = cairo.LinearGradient(0, 1600, 0, H)
        g.add_color_stop_rgb(0, *hexc("#1E3A4A")[:3]); g.add_color_stop_rgb(1, *hexc("#0A161E")[:3])
        c.set_source(g); c.move_to(240, 1420); c.line_to(840, 1420); c.line_to(W + 400, H + 300); c.line_to(-400, H + 300); c.close_path(); c.fill()
        for i in range(22):
            x = 540 + ((i * 131 + t * 60) % 900 - 450) * (1 + i * 0.05); y = 1450 + i * 22
            src(c, "#7FB3C9", 0.22); c.rectangle(x, y, 50 + i * 3, 3); c.fill()
        src(c, "#0E1626"); c.rectangle(-400, 1660, 420, 600); c.fill(); c.rectangle(1060, 1660, 420, 600); c.fill()


def bg_boxes(ctx, t, cam, sc):
    """Wall of safe-deposit boxes; o.get('open') of them hang open and glow gold."""
    rnd = random.Random(sc.get("seed", 11))
    with Layer(ctx, cam, 0.35) as c:
        src(c, "#0D1729"); c.rectangle(-400, -400, W + 800, H + 800); c.fill()
        glow(c, 540, 900, 900, C["cool"], 0.10)
        bw, bh = 150, 110
        n_open = sc.get("open_boxes", 0.35)
        for row in range(-2, 15):
            for col in range(-3, 10):
                x, y = col * (bw + 14) + 30, row * (bh + 14) + 120
                op = rnd.random() < n_open
                src(c, "#2A3B5E" if not op else "#06090F"); rrect(c, x, y, bw, bh, 6); c.fill()
                if op:
                    glow(c, x + bw / 2, y + bh / 2, 70, C["yel"], 0.35)
                    src(c, "#3C4F78"); c.move_to(x, y); c.line_to(x - 40, y + 14); c.line_to(x - 40, y + bh + 14); c.line_to(x, y + bh); c.close_path(); c.fill()
                else:
                    src(c, "#7D93BC"); c.arc(x + bw - 26, y + bh / 2, 9, 0, 6.3); c.fill()
                    src(c, "#1B2A47"); c.rectangle(x + 16, y + 16, 50, 12); c.fill()
    with Layer(ctx, cam, 0.9) as c:
        src(c, "#070D1A"); c.rectangle(-400, 1670, W + 800, 600); c.fill()


def pr_moto(c, x, y, s, t, o):
    """Motorbike silhouette with a headlight; y = ground."""
    c.save(); c.translate(x, y); c.scale(s * o.get("dir", 1), s)
    for wx in (-150, 150):
        src(c, "#000000"); c.arc(wx, -70, 70, 0, 6.3); c.fill(); src(c, "#3A4766"); c.arc(wx, -70, 26, 0, 6.3); c.fill()
        c.save(); c.translate(wx, -70); c.rotate(t * 12)
        src(c, "#5A6A8E"); c.rectangle(-60, -3, 120, 6); c.fill(); c.restore()
    src(c, "#05080F")
    c.move_to(-150, -80); c.line_to(-60, -170); c.line_to(60, -170); c.line_to(150, -70); c.line_to(100, -60); c.line_to(-40, -90); c.close_path(); c.fill()
    rrect(c, -110, -200, 130, 36, 14); c.fill()
    c.set_line_width(14); c.move_to(80, -170); c.line_to(120, -250); c.line_to(80, -270); c.stroke()
    g = cairo.LinearGradient(140, -220, 800, -220)
    g.add_color_stop_rgba(0, *rgb("#FFF3C4", 0.55)); g.add_color_stop_rgba(1, *rgb("#FFF3C4", 0))
    c.move_to(140, -230); c.line_to(800, -330); c.line_to(800, -90); c.line_to(140, -205); c.close_path(); c.set_source(g); c.fill()
    glow(c, 140, -218, 36, "#FFF3C4", 0.9)
    c.restore()


def pr_wine(c, x, y, s, t, o):
    """Wine bottle and a glass."""
    c.save(); c.translate(x, y); c.scale(s, s)
    glow(c, 0, -120, 200, C["warm"], 0.18)
    src(c, "#3B0F1A"); rrect(c, -50, -260, 100, 260, 18); c.fill(); c.rectangle(-16, -360, 32, 110); c.fill()
    src(c, C["paper"], 0.9); c.rectangle(-40, -170, 80, 70); c.fill()
    src(c, "#B99657"); c.rectangle(-18, -370, 36, 20); c.fill()
    src(c, "#9AB3D9", 0.5); c.move_to(90, -180); c.line_to(170, -180); c.curve_to(170, -110, 140, -90, 130, -90)
    c.line_to(130, -10); c.line_to(160, 0); c.line_to(100, 0); c.line_to(130, -10); c.line_to(130, -90)
    c.curve_to(120, -90, 90, -110, 90, -180); c.close_path(); c.fill()
    src(c, "#8A1628"); c.move_to(95, -150); c.line_to(165, -150); c.curve_to(160, -110, 140, -100, 130, -100); c.curve_to(120, -100, 100, -110, 95, -150); c.fill()
    c.restore()


def pr_torch(c, x, y, s, t, o):
    """Gas cylinder with a cutting torch flame and sparks; o.n = cylinders."""
    c.save(); c.translate(x, y); c.scale(s, s)
    n = int(o.get("n", 1))
    for i in range(n):
        cx = -90 * (n - 1) / 2 + i * 90
        src(c, "#2E4A7A" if i % 2 else "#7A2E2E"); rrect(c, cx - 36, -330, 72, 330, 30); c.fill()
        src(c, "#B9C5DB"); c.rectangle(cx - 10, -360, 20, 34); c.fill()
    c.set_line_width(8); src(c, "#111827"); c.move_to(0, -360); c.curve_to(120, -460, 220, -320, 260, -300); c.stroke()
    fl = 1 + 0.15 * math.sin(t * 40)
    glow(c, 300, -300, 160 * fl, C["ora"], 0.6); glow(c, 300, -300, 60 * fl, "#CFE6FF", 0.9)
    rnd = random.Random(int(t * 20))
    for _ in range(14):
        a = rnd.uniform(-0.6, 1.2); d = rnd.uniform(40, 220)
        src(c, C["yel"], 0.9); c.arc(300 + math.cos(a) * d, -300 + math.sin(a) * d, 4, 0, 6.3); c.fill()
    c.restore()


PROPS.update(moto=pr_moto, wine=pr_wine, torch=pr_torch)
BGS.update(sewer=bg_sewer, boxes=bg_boxes)
GROUND.update(sewer=1660, boxes=1670)


# ---- Tower / jewel cellar / palace backgrounds + crown, orb, sceptre, mallet, pistol, throne props (crime21 2026-12-04)

def _battlements(c, x0, x1, y, h, col, step=60):
    src(c, col); c.rectangle(x0, y, x1 - x0, h); c.fill()
    x = x0
    while x < x1:
        c.rectangle(x, y - 36, step * 0.55, 38); c.fill(); x += step


def bg_tower(ctx, t, cam, sc):
    """Night fortress: square keep with four turrets behind a crenellated wall, river in front."""
    with Layer(ctx, cam, 0.0) as c:
        sky(c, "#060C1E", "#1A2B4E"); stars(c, t, 80, 800); moon(c, 820, 330, 60)
    with Layer(ctx, cam, 0.3) as c:
        kx, ky, kw, kh = 250, 760, 580, 620
        glow(c, 540, 1000, 600, C["cool"], 0.10)
        src(c, "#1C2C4D"); c.rectangle(kx, ky, kw, kh); c.fill()
        _battlements(c, kx, kx + kw, ky, 10, "#1C2C4D", 58)
        for tx in (kx - 30, kx + kw - 60):
            src(c, "#22355B"); c.rectangle(tx, ky - 160, 90, kh + 160); c.fill()
            src(c, "#2A4170"); c.move_to(tx - 10, ky - 160); c.curve_to(tx + 10, ky - 250, tx + 80, ky - 250, tx + 100, ky - 160); c.close_path(); c.fill()
            src(c, "#3A4F7A"); c.rectangle(tx + 42, ky - 300, 6, 60); c.fill()
            src(c, C["red"]); c.move_to(tx + 48, ky - 300); c.line_to(tx + 48 + 40 + 6 * math.sin(t * 3), ky - 286); c.line_to(tx + 48, ky - 272); c.close_path(); c.fill()
        for r in range(3):
            for k in range(4):
                wx = kx + 70 + k * 130; wy = ky + 90 + r * 170
                on = (r * 4 + k) in (2, 5, 9)
                src(c, C["win"] if on else "#0B1428", 0.85 if on else 1); c.move_to(wx, wy + 90); c.line_to(wx, wy + 20)
                c.curve_to(wx, wy - 8, wx + 40, wy - 8, wx + 40, wy + 20); c.line_to(wx + 40, wy + 90); c.close_path(); c.fill()
                if on:
                    glow(c, wx + 20, wy + 50, 80, C["warm"], 0.25)
    with Layer(ctx, cam, 0.6) as c:
        _battlements(c, -400, W + 400, 1300, 300, "#111C33", 70)
        src(c, "#0A1222"); c.move_to(440, 1600); c.line_to(440, 1440); c.curve_to(440, 1360, 640, 1360, 640, 1440); c.line_to(640, 1600); c.close_path(); c.fill()
        c.set_line_width(6); src(c, "#2A3B5E")
        for i in range(5):
            c.move_to(460 + i * 40, 1400); c.line_to(460 + i * 40, 1600); c.stroke()
        glow(c, 380, 1420, 70, C["warm"], 0.6); src(c, C["warm"]); c.arc(380, 1420, 10, 0, 6.3); c.fill()
        glow(c, 700, 1420, 70, C["warm"], 0.6); src(c, C["warm"]); c.arc(700, 1420, 10, 0, 6.3); c.fill()
    with Layer(ctx, cam, 0.85) as c:
        ground(c, 1600, "#060B16", "#0E1830")
        for i in range(18):
            x = (i * 151 + t * 40) % (W + 400) - 200; y = 1700 + (i % 6) * 40
            src(c, "#86B6FF", 0.12); c.rectangle(x, y, 90, 3); c.fill()


def _regalia(c, cx, cy, s, t, alpha=1.0):
    pr_crown(c, cx, cy, s, t, {})
    pr_orb(c, cx - 230 * s, cy, s * 0.8, t, {})
    pr_sceptre(c, cx + 230 * s, cy + 10, s * 0.8, t, {})


def bg_jewels(ctx, t, cam, sc):
    """Stone cellar: arched niche, regalia glowing behind an iron grille (sc.empty -> no regalia, sc.open -> grille open)."""
    with Layer(ctx, cam, 0.2) as c:
        src(c, "#121A2C"); c.rectangle(-400, -400, W + 800, H + 800); c.fill()
        rnd = random.Random(5)
        for row in range(-3, 22):
            off = (row % 2) * 70
            for col in range(-3, 10):
                src(c, "#18223A" if rnd.random() < 0.5 else "#151E33"); c.rectangle(col * 140 + off, row * 90, 134, 84); c.fill()
    with Layer(ctx, cam, 0.5) as c:
        src(c, "#070B15"); c.move_to(180, 1600); c.line_to(180, 900); c.curve_to(180, 620, 900, 620, 900, 900); c.line_to(900, 1600); c.close_path(); c.fill()
        if not sc.get("empty"):
            glow(c, 540, 1150, 420, C["yel"], 0.30)
            src(c, "#3A1020"); c.rectangle(250, 1300, 580, 40); c.fill()
            _regalia(c, 540, 1290, 1.0, t)
        if not sc.get("open"):
            c.set_line_width(14); src(c, "#4A5878")
            for i in range(8):
                x = 200 + i * 97
                c.move_to(x, 1600); c.line_to(x, 700 if 300 < x < 800 else 820); c.stroke()
            for yy in (900, 1250):
                c.move_to(180, yy); c.line_to(900, yy); c.stroke()
        glow(c, 110, 860, 120, C["ora"], 0.5 + 0.1 * math.sin(t * 9)); src(c, C["ora"]); c.arc(110, 860, 14, 0, 6.3); c.fill()
        src(c, "#3A2A1C"); c.rectangle(100, 870, 20, 80); c.fill()
    with Layer(ctx, cam, 0.9) as c:
        src(c, "#070D1A"); c.rectangle(-400, 1670, W + 800, 600); c.fill()


def bg_palace(ctx, t, cam, sc):
    """Royal hall: red curtains, columns, a throne under a canopy, candles."""
    with Layer(ctx, cam, 0.2) as c:
        src(c, "#1A1226"); c.rectangle(-400, -400, W + 800, H + 800); c.fill()
        glow(c, 540, 900, 700, C["warm"], 0.12)
        for x in (60, 1020):
            src(c, "#5A0F1E"); c.move_to(x - 200, -100); c.line_to(x + 200, -100); c.curve_to(x + 120, 700, x + 60, 1300, x + 120, 1700)
            c.line_to(x - 120, 1700); c.curve_to(x - 60, 1300, x - 120, 700, x - 200, -100); c.close_path(); c.fill()
        for x in (250, 830):
            src(c, "#2A2140"); c.rectangle(x - 40, 300, 80, 1400); c.fill(); src(c, "#B8862B"); c.rectangle(x - 55, 290, 110, 30); c.fill()
        src(c, "#7A1420"); c.move_to(360, 380); c.line_to(720, 380); c.line_to(680, 520); c.line_to(400, 520); c.close_path(); c.fill()
        src(c, "#B8862B"); c.rectangle(360, 370, 360, 18); c.fill()
        if sc.get("throne", 1):
            pr_throne(c, 540, 1660, 1.0, t, {})
        for x in (150, 930):
            src(c, C["paper"]); c.rectangle(x - 10, 1100, 20, 90); c.fill()
            fl = 1 + 0.12 * math.sin(t * 11 + x)
            glow(c, x, 1085, 90 * fl, C["warm"], 0.6); src(c, C["yel"]); c.arc(x, 1088, 9 * fl, 0, 6.3); c.fill()
    with Layer(ctx, cam, 0.9) as c:
        src(c, "#0E0A16"); c.rectangle(-400, 1670, W + 800, 600); c.fill()
        src(c, "#5A0F1E"); c.move_to(300, 1670); c.line_to(780, 1670); c.line_to(1000, H + 200); c.line_to(80, H + 200); c.close_path(); c.fill()


def pr_crown(c, x, y, s, t, o):
    """Royal crown; y = bottom. o.flat -> squashed by a mallet."""
    c.save(); c.translate(x, y); c.scale(s, s * (0.45 if o.get("flat") else 1))
    if o.get("flat"):
        c.rotate(math.radians(-4))
    glow(c, 0, -110, 230, C["yel"], 0.35)
    src(c, "#5A0F1E"); c.move_to(-110, -30); c.curve_to(-120, -200, 120, -200, 110, -30); c.close_path(); c.fill()
    g = cairo.LinearGradient(-140, 0, 140, 0)
    g.add_color_stop_rgb(0, *hexc("#B8862B")[:3]); g.add_color_stop_rgb(0.5, *hexc("#FFE28A")[:3]); g.add_color_stop_rgb(1, *hexc("#8A6420")[:3])
    c.set_source(g)
    rrect(c, -140, -60, 280, 60, 10); c.fill()
    for i, xx in enumerate((-130, -65, 0, 65, 130)):
        c.set_source(g); c.move_to(xx - 26, -50); c.line_to(xx, -150 - (40 if i == 2 else 0)); c.line_to(xx + 26, -50); c.close_path(); c.fill()
        c.arc(xx, -158 - (40 if i == 2 else 0), 14, 0, 6.3); c.fill()
    c.set_source(g); c.rectangle(-6, -250, 12, 60); c.fill(); c.rectangle(-26, -232, 52, 12); c.fill()
    for xx, col in ((-90, C["red"]), (-30, "#2E8BFF"), (30, "#38E07B"), (90, C["red"])):
        tw_ = 0.7 + 0.3 * math.sin(t * 5 + xx)
        src(c, col); c.arc(xx, -30, 13, 0, 6.3); c.fill(); src(c, "#FFFFFF", 0.6 * tw_); c.arc(xx - 4, -34, 4, 0, 6.3); c.fill()
    c.restore()


def pr_orb(c, x, y, s, t, o):
    """Royal orb with a cross; y = bottom."""
    c.save(); c.translate(x, y); c.scale(s, s)
    glow(c, 0, -90, 170, C["yel"], 0.3)
    g = cairo.RadialGradient(-30, -120, 10, 0, -90, 95)
    g.add_color_stop_rgb(0, *hexc("#FFE28A")[:3]); g.add_color_stop_rgb(1, *hexc("#B8862B")[:3])
    c.set_source(g); c.arc(0, -90, 90, 0, 6.3); c.fill()
    src(c, "#8A6420"); c.rectangle(-90, -98, 180, 16); c.fill(); c.rectangle(-8, -180, 16, 90); c.fill()
    c.set_source(g); c.rectangle(-7, -260, 14, 80); c.fill(); c.rectangle(-30, -235, 60, 14); c.fill()
    src(c, C["red"]); c.arc(0, -90, 12, 0, 6.3); c.fill()
    c.restore()


def pr_sceptre(c, x, y, s, t, o):
    """Long royal sceptre standing upright; y = bottom. o.cut -> sawn in two halves."""
    c.save(); c.translate(x, y); c.scale(s, s)
    glow(c, 0, -300, 160, C["yel"], 0.25)
    g = cairo.LinearGradient(-14, 0, 14, 0)
    g.add_color_stop_rgb(0, *hexc("#8A6420")[:3]); g.add_color_stop_rgb(0.5, *hexc("#FFE28A")[:3]); g.add_color_stop_rgb(1, *hexc("#8A6420")[:3])
    gap = 50 if o.get("cut") else 0
    c.save()
    if gap:
        c.translate(-40, 0); c.rotate(math.radians(-8))
    c.set_source(g); c.rectangle(-12, -290, 24, 290); c.fill()
    c.restore()
    c.save()
    if gap:
        c.translate(40, -gap); c.rotate(math.radians(8))
    c.set_source(g); c.rectangle(-12, -580, 24, 290); c.fill()
    src(c, "#B8862B"); c.arc(0, -600, 34, 0, 6.3); c.fill()
    src(c, "#B44CFF"); c.arc(0, -600, 20, 0, 6.3); c.fill()
    c.set_source(g); c.rectangle(-5, -680, 10, 50); c.fill(); c.rectangle(-22, -665, 44, 10); c.fill()
    c.restore()
    if gap:
        rnd = random.Random(int(t * 20))
        for _ in range(10):
            src(c, C["yel"], 0.9); c.arc(rnd.uniform(-60, 60), -300 + rnd.uniform(-40, 40), 4, 0, 6.3); c.fill()
    c.restore()


def pr_mallet(c, x, y, s, t, o):
    """Wooden mallet; o.swing -> swings down repeatedly; y = point of the head."""
    c.save(); c.translate(x, y); c.scale(s * o.get("dir", 1), s)
    a = -50 + 60 * abs(math.sin(t * 5)) if o.get("swing") else o.get("r", -30)
    c.rotate(math.radians(a))
    src(c, "#5A3A22"); rrect(c, -14, -20, 28, 420, 10); c.fill()
    src(c, "#7A5232"); rrect(c, -110, -90, 220, 110, 18); c.fill()
    src(c, "#4A2F1A"); c.rectangle(-110, -50, 220, 12); c.fill()
    c.restore()


def pr_pistol(c, x, y, s, t, o):
    """Old flintlock pistol pointing right; o.fire -> muzzle flash blinking."""
    c.save(); c.translate(x, y); c.scale(s * o.get("dir", 1), s)
    src(c, "#3A2A1C"); c.move_to(-160, 40); c.curve_to(-200, 120, -150, 160, -110, 150); c.line_to(-60, 20); c.close_path(); c.fill()
    src(c, "#6E7A92"); rrect(c, -80, -10, 260, 34, 10); c.fill()
    src(c, "#3A2A1C"); c.rectangle(-90, 14, 140, 26); c.fill()
    if o.get("fire") and (t * 3) % 1 < 0.35:
        glow(c, 220, 6, 150, C["ora"], 0.9); glow(c, 220, 6, 60, "#FFF3C4", 1)
    c.restore()


def pr_throne(c, x, y, s, t, o):
    """Throne silhouette with gold trim; y = floor."""
    c.save(); c.translate(x, y); c.scale(s, s)
    glow(c, 0, -400, 380, C["warm"], 0.15)
    src(c, "#B8862B"); rrect(c, -170, -760, 340, 760, 30); c.fill()
    src(c, "#7A1420"); rrect(c, -140, -730, 280, 470, 24); c.fill()
    src(c, "#B8862B"); c.arc(0, -770, 40, 0, 6.3); c.fill()
    src(c, "#5A0F1E"); c.rectangle(-200, -300, 400, 80); c.fill()
    src(c, "#B8862B"); c.rectangle(-210, -310, 420, 16); c.fill(); c.rectangle(-200, -220, 30, 220); c.fill(); c.rectangle(170, -220, 30, 220); c.fill()
    c.restore()


PROPS.update(crown=pr_crown, orb=pr_orb, sceptre=pr_sceptre, mallet=pr_mallet, pistol=pr_pistol, throne=pr_throne)
BGS.update(tower=bg_tower, jewels=bg_jewels, palace=bg_palace)
GROUND.update(tower=1650, jewels=1670, palace=1670)


# ---- bank hall background + smg, drill, gasmask props (crime17 2026-12-05)

def bg_bank(ctx, t, cam, sc):
    """1970s bank hall: tall windows, columns, wall clock, teller counter with glass windows and lamps."""
    with Layer(ctx, cam, 0.2) as c:
        src(c, "#16233F"); c.rectangle(-400, -400, W + 800, H + 800); c.fill()
        glow(c, 540, 700, 700, C["warm"], 0.08)
        for wx in (130, 470, 810):
            src(c, "#0B1530"); c.rectangle(wx - 10, 300, 160, 560); c.fill()
            src(c, "#1F3561"); c.rectangle(wx, 310, 140, 540); c.fill()
            src(c, "#0B1530"); c.rectangle(wx + 66, 310, 8, 540); c.fill(); c.rectangle(wx, 570, 140, 8); c.fill()
        for cx in (60, 380, 720, 1040):
            src(c, "#22345A"); c.rectangle(cx - 34, 220, 68, 1300); c.fill()
            src(c, "#2C4170"); c.rectangle(cx - 46, 220, 92, 30); c.fill(); c.rectangle(cx - 46, 1490, 92, 30); c.fill()
        # wall clock
        src(c, C["paper"]); c.arc(540, 180, 70, 0, 6.3); c.fill()
        c.set_line_width(8); src(c, C["ink"])
        c.move_to(540, 180); c.line_to(540, 130); c.stroke()
        a = t * 0.8
        c.set_line_width(5); c.move_to(540, 180); c.line_to(540 + math.sin(a) * 55, 180 - math.cos(a) * 55); c.stroke()
    with Layer(ctx, cam, 0.55) as c:
        # teller counter with glass windows
        src(c, C["wood"]); c.rectangle(-400, 1250, W + 800, 60); c.fill()
        src(c, "#2A1E14"); c.rectangle(-400, 1310, W + 800, 360); c.fill()
        for i in range(5):
            x = -60 + i * 260
            src(c, "#9AB3D9", 0.14); c.rectangle(x, 950, 220, 300); c.fill()
            c.set_line_width(6); src(c, "#3A4F7A"); c.rectangle(x, 950, 220, 300); c.stroke()
            src(c, "#0A1222"); c.rectangle(x + 70, 1210, 80, 40); c.fill()
            glow(c, x + 110, 930, 90, C["warm"], 0.35); src(c, C["warm"]); c.arc(x + 110, 930, 10, 0, 6.3); c.fill()
            src(c, "#3A2A1C", 0.8); c.rectangle(x + 30, 1360, 160, 220); c.fill()
    with Layer(ctx, cam, 0.9) as c:
        src(c, "#070D1A"); c.rectangle(-400, 1670, W + 800, 600); c.fill()
        for i in range(-3, 12):
            src(c, "#0E1830"); c.rectangle(i * 140, 1670, 6, 600); c.fill()


def pr_smg(c, x, y, s, t, o):
    """Submachine gun silhouette pointing right; o.fire -> muzzle flash blinking."""
    c.save(); c.translate(x, y); c.scale(s * o.get("dir", 1), s); c.rotate(math.radians(o.get("r", 0)))
    glow(c, 0, 0, 380, C["cool"], 0.18)
    src(c, "#3A4A6E"); rrect(c, -200, -40, 380, 70, 14); c.fill()          # body
    src(c, "#4A5A80"); c.rectangle(180, -22, 130, 30); c.fill()           # barrel
    src(c, "#0D111C"); c.rectangle(-40, 30, 50, 150); c.fill()            # magazine
    src(c, "#0D111C"); c.move_to(-150, 30); c.line_to(-110, 30); c.line_to(-130, 140); c.line_to(-175, 140); c.close_path(); c.fill()
    src(c, "#0D111C"); c.move_to(-200, -30); c.line_to(-360, -10); c.line_to(-360, 50); c.line_to(-200, 20); c.close_path(); c.fill()
    src(c, "#8FA6CF"); c.rectangle(-180, -36, 340, 8); c.fill()
    if o.get("fire") and (t * 6) % 1 < 0.4:
        glow(c, 330, -8, 160, C["ora"], 0.9); glow(c, 330, -8, 60, "#FFF3C4", 1)
    c.restore()


def pr_drill(c, x, y, s, t, o):
    """A drill bit coming down through the ceiling (y = ceiling line), spinning, with falling dust; o.hole -> hole + gas."""
    c.save(); c.translate(x, y); c.scale(s, s)
    src(c, "#0A1222"); c.rectangle(-600, -400, 1200, 400); c.fill()                     # slab above
    src(c, "#2A3B5E"); c.rectangle(-600, -20, 1200, 20); c.fill()
    k = sm(p(t, 0.0, 1.2))
    if o.get("hole"):
        src(c, "#000000"); c.save(); c.scale(1, 0.4); c.arc(0, 0, 50, 0, 6.3); c.restore(); c.fill()
        for i in range(10):
            ph = (t * 0.5 + i / 10) % 1
            glow(c, math.sin(i * 2.1 + t) * 160 * ph, 60 + ph * 650, 90 + ph * 220, "#C9E7A8", 0.45 * (1 - ph))
        glow(c, 0, 20, 90, "#C9E7A8", 0.6)
    else:
        L = 60 + 220 * k
        src(c, "#9AA7C0"); c.rectangle(-14, -20, 28, L); c.fill()
        c.set_line_width(5); src(c, "#4A5878")
        off = (t * 120) % 30
        yy = -20 + off
        while yy < L - 20:
            c.move_to(-14, yy); c.line_to(14, yy + 14); c.stroke(); yy += 30
        c.move_to(-14, L - 20); c.line_to(0, L + 20); c.line_to(14, L - 20); c.close_path(); src(c, "#9AA7C0"); c.fill()
        rnd = random.Random(int(t * 15))
        for _ in range(16):
            dx = rnd.uniform(-60, 60); dy = rnd.uniform(10, 600)
            src(c, "#B9C5DB", 0.6); c.arc(dx, dy, rnd.uniform(2, 5), 0, 6.3); c.fill()
    c.restore()


PROPS.update(smg=pr_smg, drill=pr_drill)
BGS.update(bank=bg_bank)
GROUND.update(bank=1670)


# ---- white police motorbike, flare smoke, wanted poster (crime21 2026-12-05)

def pr_wmoto(c, x, y, s, t, o):
    """Police-style motorbike: white fairing and tank, windshield, blinking red lamp; y = ground."""
    pr_moto(c, x, y, s, t, o)
    c.save(); c.translate(x, y); c.scale(s * o.get("dir", 1), s)
    src(c, "#E6ECF5"); c.move_to(-70, -168); c.line_to(55, -168); c.line_to(130, -92); c.line_to(-30, -98); c.close_path(); c.fill()
    src(c, "#E6ECF5"); c.move_to(95, -250); c.line_to(165, -175); c.line_to(150, -120); c.line_to(95, -170); c.close_path(); c.fill()
    src(c, "#9AB3D9", 0.55); c.move_to(100, -255); c.line_to(130, -330); c.line_to(150, -320); c.line_to(125, -250); c.close_path(); c.fill()
    on = (t * 3) % 1 < 0.55
    src(c, "#3A0A0A"); c.arc(60, -290, 16, 0, 6.3); c.fill()
    if on and o.get("lamp", True):
        glow(c, 60, -290, 110, C["red"], 0.85)
    c.restore()


def pr_smoke(c, x, y, s, t, o):
    """Burning flare on the ground with thick white smoke rising; y = ground."""
    c.save(); c.translate(x, y); c.scale(s, s)
    fl = 1 + 0.25 * math.sin(t * 37) + 0.15 * math.sin(t * 23)
    k = min(1.0, t / 0.6) if o.get("grow") else 1.0
    for i in range(18):
        ph = (t * 0.45 + i / 18) % 1
        xx = math.sin(i * 1.7 + t * 0.8) * 140 * ph + (i % 5 - 2) * 30
        glow(c, xx, -40 - ph * 760 * k, (90 + ph * 300) * k, "#D7DCE4", 0.55 * (1 - ph) * k)
    glow(c, 0, -20, 260 * fl, C["red"], 0.55)
    glow(c, 0, -20, 70 * fl, "#FFD9C4", 0.95)
    c.restore()


def pr_wanted(c, x, y, s, t, o):
    """Paper wanted poster with a faceless helmeted silhouette; o.text = bottom line."""
    c.save(); c.translate(x, y); c.rotate(math.radians(o.get("r", -3))); c.scale(s, s)
    src(c, "#000000", 0.35); c.rectangle(-200, -270, 420, 580); c.fill()
    src(c, C["paper"]); c.rectangle(-210, -290, 420, 580); c.fill()
    label(c, "РАЗЫСКИВАЕТСЯ", 0, -225, 44, C["red"], HEADF, shadow=False)
    src(c, "#C9C2B0"); c.rectangle(-150, -180, 300, 330); c.fill()
    src(c, "#2A2F3A"); c.move_to(-130, 150); c.curve_to(-120, 40, 120, 40, 130, 150); c.close_path(); c.fill()
    c.arc(0, -10, 78, 0, 6.3); c.fill()
    src(c, "#F2F4F8"); c.arc(0, -30, 84, math.pi, 2 * math.pi); c.close_path(); c.fill()
    c.rectangle(-92, -34, 184, 16); c.fill()
    if o.get("text"):
        label(c, o["text"], 0, 215, 38, C["ink"], HEADF, shadow=False)
    c.restore()


PROPS.update(wmoto=pr_wmoto, smoke=pr_smoke, wanted=pr_wanted)


def pr_spycam(c, x, y, s, t, o):
    """Miniature spy camera (Minox-like) with a flash of light."""
    c.save(); c.translate(x, y); c.rotate(-0.15 + 0.05 * math.sin(t * 2)); c.scale(s, s)
    src(c, "#C9D3E6"); rrect(c, -170, -60, 340, 120, 30); c.fill()
    src(c, "#7D8AA6"); c.rectangle(-170, -14, 340, 28); c.fill()
    src(c, "#0A1222"); c.arc(110, 0, 34, 0, 2 * math.pi); c.fill(); src(c, "#3E6DB5"); c.arc(110, 0, 18, 0, 2 * math.pi); c.fill()
    src(c, "#FFFFFF", 0.7); c.arc(104, -7, 6, 0, 2 * math.pi); c.fill()
    if (t * 1.2) % 1 < 0.12:
        glow(c, 110, 0, 320, "#FFFFFF", 0.7)
    c.restore()


def pr_spyradio(c, x, y, s, t, o):
    """Suitcase spy radio transmitter with blinking light and morse waves."""
    c.save(); c.translate(x, y); c.scale(s, s)
    src(c, "#2A1F15"); rrect(c, -240, -170, 480, 200, 16); c.fill()
    src(c, "#14100B"); rrect(c, -220, -150, 440, 160, 10); c.fill()
    for i, xx in enumerate((-150, -60)):
        src(c, "#B9C2D6"); c.arc(xx, -70, 30, 0, 2 * math.pi); c.fill()
        a = t * 1.5 + i; c.set_line_width(5); src(c, "#14100B"); c.move_to(xx, -70); c.line_to(xx + 22 * math.cos(a), -70 + 22 * math.sin(a)); c.stroke()
    src(c, "#0B1220"); rrect(c, 20, -120, 170, 70, 6); c.fill()
    for k in range(7):
        h = 10 + 40 * abs(math.sin(t * 7 + k))
        src(c, "#38E07B", 0.9); c.rectangle(34 + k * 22, -60 - h, 12, h); c.fill()
    on = o.get("on", True) and (t * 3) % 1 < 0.5
    glow(c, 160, -20, 40, C["red"], 0.95 if on else 0.2)
    c.set_line_width(6); c.set_line_cap(cairo.LINE_CAP_ROUND); src(c, "#7D8AA6"); c.move_to(200, -170); c.line_to(260, -420); c.stroke()
    if o.get("on", True):
        c.set_line_width(5)
        for r in (60, 110, 160):
            src(c, C["yel"], max(0.0, 0.8 - ((t * 0.8 + r / 200) % 1))); c.arc(260, -420, r, -1.2, -0.3); c.stroke()
    c.restore()


def pr_passport(c, x, y, s, t, o):
    """Closed passport with a gold emblem; o.text printed on it (e.g. «ПАСПОРТ»)."""
    c.save(); c.translate(x, y); c.rotate(math.radians(o.get("r", -8))); c.scale(s, s)
    src(c, o.get("col", "#6B1A24")); rrect(c, -150, -210, 300, 420, 16); c.fill()
    c.set_line_width(4); src(c, C["yel"], 0.85); c.arc(0, -10, 62, 0, 2 * math.pi); c.stroke()
    c.arc(0, -10, 40, 0, 2 * math.pi); c.stroke()
    label(c, o.get("text", "ПАСПОРТ"), 0, 140, 34, C["yel"], HEADF, shadow=False)
    c.restore()


def pr_film(c, x, y, s, t, o):
    """Strip of microfilm frames sliding in."""
    c.save(); c.translate(x - 120 * (1 - sm(p(t, 0, 0.6))), y); c.rotate(-0.12); c.scale(s, s)
    src(c, "#14161C"); c.rectangle(-320, -70, 640, 140); c.fill()
    for i in range(16):
        src(c, "#E9E4D8", 0.8); c.rectangle(-310 + i * 40, -62, 22, 12); c.fill(); c.rectangle(-310 + i * 40, 50, 22, 12); c.fill()
    for i in range(4):
        g = cairo.LinearGradient(0, -40, 0, 40)
        g.add_color_stop_rgb(0, *hexc("#3B5A86")[:3]); g.add_color_stop_rgb(1, *hexc("#1B2C4E")[:3])
        c.set_source(g); c.rectangle(-300 + i * 155, -40, 135, 80); c.fill()
        c.set_line_width(2); src(c, "#9FB6DA", 0.8)
        for k in range(4):
            c.move_to(-290 + i * 155, -28 + k * 18); c.line_to(-180 + i * 155 - k * 10, -28 + k * 18); c.stroke()
    glow(c, 0, 0, 380, C["cool"], 0.12)
    c.restore()


PROPS.update(spycam=pr_spycam, spyradio=pr_spyradio, passport=pr_passport, film=pr_film)


# --- spy21 2026-12-07 (Operation Pimlico): shopping bag, chocolate bar, border dog, open car boot, barrier, music ---
def pr_shopbag(c, x, y, s, t, o):
    """Plastic carrier bag swaying slightly; o.text printed on it, o.col stripe colour."""
    c.save(); c.translate(x, y); c.rotate(0.04 * math.sin(t * 2.2)); c.scale(s, s)
    glow(c, 0, -120, 260, C["warm"], 0.12)
    src(c, "#E9E6DE"); c.move_to(-150, -230); c.line_to(150, -230); c.line_to(175, 0); c.curve_to(60, 18, -60, 18, -175, 0); c.close_path(); c.fill()
    c.set_line_width(18); src(c, "#E9E6DE")
    c.arc(-60, -230, 50, math.pi, 2 * math.pi); c.stroke(); c.arc(60, -230, 50, math.pi, 2 * math.pi); c.stroke()
    src(c, o.get("col", C["red"])); c.rectangle(-158, -150, 316, 54); c.fill()
    if o.get("text"):
        label(c, o["text"], 0, -112, 40, "#FFFFFF", HEADF, shadow=False)
    src(c, "#B8B3A6", 0.6); c.set_line_width(3)
    for k in (-90, 20, 110):
        c.move_to(k, -80); c.curve_to(k + 10, -40, k - 10, -20, k + 5, 0); c.stroke()
    c.restore()


def pr_choco(c, x, y, s, t, o):
    """Chocolate bar in a dark wrapper, one end bitten."""
    c.save(); c.translate(x, y); c.rotate(math.radians(o.get("r", -12))); c.scale(s, s)
    glow(c, 0, 0, 240, C["warm"], 0.14)
    src(c, "#2B1A12"); rrect(c, -170, -46, 250, 92, 10); c.fill()           # wrapper
    src(c, "#C0392B"); c.rectangle(-170, -46, 26, 92); c.fill()
    src(c, C["yel"]); c.rectangle(-120, -10, 150, 20); c.fill()
    src(c, "#5A3420"); rrect(c, 70, -40, 110, 80, 8); c.fill()             # bare chocolate
    src(c, "#3E2416")
    for k in range(2):
        c.rectangle(84 + k * 48, -30, 36, 26); c.fill(); c.rectangle(84 + k * 48, 6, 36, 26); c.fill()
    src(c, "#000000"); c.arc(186, -20, 22, 0, 6.3); c.fill(); c.arc(186, 18, 20, 0, 6.3); c.fill()   # bite
    c.restore()


def pr_dog(c, x, y, s, t, o):
    """Border-guard dog silhouette sniffing (head bobs), tail wagging; y = ground."""
    c.save(); c.translate(x, y); c.scale(s * o.get("dir", 1), s)
    sniff = 10 * math.sin(t * 9)
    glow(c, 0, -160, 340, C["cool"], 0.22)
    src(c, o.get("col", "#03060C"))
    c.move_to(-170, -200); c.curve_to(-120, -250, 80, -250, 130, -205); c.line_to(140, -140); c.curve_to(60, -120, -100, -120, -170, -140); c.close_path(); c.fill()
    for lx, ph in ((-150, 0), (-115, 1.5), (95, 0.8), (125, 2.3)):
        c.rectangle(lx - 12, -150, 24, 150 + 4 * math.sin(t * 4 + ph)); c.fill()
    c.save(); c.translate(130, -200); c.rotate(0.55 + sniff * 0.012)                    # neck + head down
    c.rectangle(-10, -30, 70, 60); c.fill()
    c.move_to(40, -40); c.line_to(150, -10); c.line_to(150, 25); c.line_to(40, 40); c.close_path(); c.fill()
    c.move_to(45, -38); c.line_to(60, -95); c.line_to(80, -36); c.close_path(); c.fill()        # ear
    c.restore()
    c.save(); c.translate(-170, -190); c.rotate(-0.9 + 0.35 * math.sin(t * 10))               # tail
    c.move_to(0, 0); c.curve_to(-40, -30, -70, -60, -100, -70); c.set_line_width(18); c.set_line_cap(cairo.LINE_CAP_ROUND); c.stroke()
    c.restore()
    if o.get("eyes", True):
        glow(c, 230, -120, 18, C["red"], 0.8)
    c.restore()


def pr_trunk(c, x, y, s, t, o):
    """Car seen from behind with the boot lid open and a curled-up hidden figure inside; o.closed closes it."""
    c.save(); c.translate(x, y); c.scale(s, s)
    src(c, "#000000", 0.5); c.save(); c.scale(1, 0.18); c.arc(0, 0, 360, 0, 6.3); c.restore(); c.fill()
    src(c, "#05080F"); rrect(c, -330, -330, 660, 300, 30); c.fill()                         # body
    for wx in (-250, 250):
        src(c, "#000000"); rrect(c, wx - 55, -60, 110, 80, 14); c.fill()
    glow(c, -280, -230, 50, C["red"], 0.9); glow(c, 280, -230, 50, C["red"], 0.9)
    src(c, "#0E1830"); rrect(c, -250, -310, 500, 120, 14); c.fill()                         # boot cavity
    closed = o.get("closed", False)
    if not closed:
        g = cairo.LinearGradient(0, -310, 0, -190); g.add_color_stop_rgba(0, *rgb(C["cool"], 0.35)); g.add_color_stop_rgba(1, *rgb(C["cool"], 0.05))
        c.set_source(g); rrect(c, -250, -310, 500, 120, 14); c.fill()
        src(c, "#03060C"); c.arc(-150, -250, 42, 0, 6.3); c.fill()                         # head
        c.move_to(-110, -285); c.curve_to(0, -300, 150, -290, 210, -250); c.curve_to(150, -205, 0, -200, -110, -215); c.close_path(); c.fill()
        src(c, "#BFC8D8", 0.25 + 0.1 * math.sin(t * 3)); c.move_to(-120, -290); c.curve_to(20, -315, 170, -300, 230, -245)
        c.line_to(220, -200); c.curve_to(60, -190, -60, -195, -120, -205); c.close_path(); c.fill()    # space blanket sheen
        src(c, "#0A1222"); c.move_to(-300, -330); c.line_to(300, -330); c.line_to(260, -560); c.line_to(-260, -560); c.close_path(); c.fill()  # lid up
        src(c, "#1F3159"); c.move_to(-220, -380); c.line_to(220, -380); c.line_to(200, -520); c.line_to(-200, -520); c.close_path(); c.fill()
    else:
        src(c, "#0A1222"); rrect(c, -260, -320, 520, 140, 12); c.fill()
        src(c, "#1F3159"); c.move_to(-220, -330); c.line_to(220, -330); c.line_to(170, -450); c.line_to(-170, -450); c.close_path(); c.fill()
    src(c, C["paper"]); rrect(c, -80, -150, 160, 44, 6); c.fill()                           # plate
    label(c, o.get("plate", "D 04"), 0, -118, 30, C["ink"], HEADF, shadow=False)
    c.restore()


def pr_barrier(c, x, y, s, t, o):
    """Red-white striped border barrier on a post; o.up 0..1 (or o.raise = true to lift over the shot); y = ground."""
    c.save(); c.translate(x, y); c.scale(s, s)
    src(c, "#2A3346"); c.rectangle(-30, -300, 60, 300); c.fill()
    up = o.get("up", 0.0)
    if o.get("raise"):
        up = sm(p(t, 0.3, 1.4))
    c.save(); c.translate(0, -260); c.rotate(-up * 1.2)
    for i in range(8):
        src(c, C["red"] if i % 2 == 0 else "#F3EEE2"); c.rectangle(10 + i * 80, -18, 80, 36); c.fill()
    c.restore()
    glow(c, 0, -320, 40, C["red"], 0.9 if (t * 2) % 1 < 0.5 else 0.3)
    c.restore()


def pr_music(c, x, y, s, t, o):
    """Floating music notes rising and fading."""
    c.save(); c.translate(x, y); c.scale(s, s)
    for i in range(6):
        k = (t * 0.45 + i / 6) % 1
        xx = -220 + i * 85 + 30 * math.sin(t * 2 + i); yy = 120 - k * 420
        a = math.sin(k * math.pi)
        src(c, C["yel"] if i % 2 else "#FFFFFF", a)
        c.save(); c.translate(xx, yy); c.rotate(-0.3)
        c.save(); c.scale(1.3, 1); c.arc(0, 0, 22, 0, 6.3); c.restore(); c.fill()
        c.rectangle(22, -110, 9, 110); c.fill()
        if i % 2:
            c.move_to(31, -110); c.curve_to(70, -90, 60, -60, 50, -40); c.set_line_width(9); c.stroke()
        c.restore()
    c.restore()


PROPS.update(shopbag=pr_shopbag, choco=pr_choco, dog=pr_dog, trunk=pr_trunk, barrier=pr_barrier, music=pr_music)


def draw_props(ctx, props, t):
    for o in props:
        f = PROPS.get(o.get("k"))
        if not f:
            continue
        k = o.get("in", 0)
        sc_ = pop(t, k) if k is not None else 1
        if sc_ < 0.01:
            continue
        x, y, s = o.get("x", 0.5) * W, o.get("y", 0.8) * H, o.get("s", 1.0)
        ctx.save(); ctx.translate(x, y); ctx.scale(sc_, sc_); ctx.translate(-x, -y)
        f(ctx, x + o.get("move", 0) * t, y, s, t, o)
        ctx.restore()


# ============================================================ fx

def fx_rain(ctx, t, a=0.5):
    rnd = random.Random(1)
    ctx.set_line_width(2.2)
    for _ in range(170):
        x0, y0, sp = rnd.uniform(-200, W + 200), rnd.uniform(0, H), rnd.uniform(1400, 2200)
        y = (y0 + t * sp) % (H + 200) - 100; x = x0 - (y - y0) * 0.12
        src(ctx, "#A9C1E8", a * rnd.uniform(0.3, 0.8)); ctx.move_to(x, y); ctx.line_to(x - 6, y + 46); ctx.stroke()


def fx_snow(ctx, t):
    rnd = random.Random(2)
    for _ in range(140):
        x0, y0, sp, r = rnd.uniform(0, W), rnd.uniform(0, H), rnd.uniform(60, 180), rnd.uniform(2, 6)
        y = (y0 + t * sp) % H; x = x0 + 30 * math.sin(t + y0)
        src(ctx, "#FFFFFF", 0.7); ctx.arc(x, y, r, 0, 6.3); ctx.fill()


def fx_dust(ctx, t):
    rnd = random.Random(3)
    for _ in range(50):
        x, y = rnd.uniform(0, W), (rnd.uniform(0, H) - t * rnd.uniform(8, 30)) % H
        src(ctx, C["warm"], rnd.uniform(0.1, 0.3)); ctx.arc(x, y, rnd.uniform(1.5, 3.5), 0, 6.3); ctx.fill()


def fx_lightning(ctx, t, T):
    for tt in (0.25 * T, 0.32 * T):
        if tt <= t < tt + 0.08:
            ctx.set_source_rgba(0.85, 0.9, 1, 0.55); ctx.paint()


def fx_siren(ctx, t):
    on = (t * 3) % 1 < 0.5
    g = cairo.RadialGradient(0 if on else W, 300, 0, 0 if on else W, 300, 1100)
    g.add_color_stop_rgba(0, *rgb(C["red"] if on else "#2E6BFF", 0.35)); g.add_color_stop_rgba(1, 0, 0, 0, 0)
    ctx.set_source(g); ctx.paint()


def overlay(ctx, t, mood):
    vg = cairo.RadialGradient(540, 900, 380, 540, 960, 1250)
    vg.add_color_stop_rgba(0, 0, 0, 0, 0); vg.add_color_stop_rgba(1, 0, 0, 0, 0.78)
    ctx.set_source(vg); ctx.paint()
    if mood == "danger":
        k = 0.5 + 0.5 * math.sin(t * 5)
        vg = cairo.RadialGradient(540, 960, 500, 540, 960, 1200)
        vg.add_color_stop_rgba(0, *rgb(C["red"], 0)); vg.add_color_stop_rgba(1, *rgb(C["red"], 0.25 + 0.15 * k))
        ctx.set_source(vg); ctx.paint()
    elif mood == "warm":
        ctx.set_source_rgba(*rgb(C["ora"], 0.07)); ctx.paint()
    # top shade so stickers/infographics read
    g = cairo.LinearGradient(0, 0, 0, 520); g.add_color_stop_rgba(0, 0, 0, 0, 0.45); g.add_color_stop_rgba(1, 0, 0, 0, 0)
    ctx.set_source(g); ctx.rectangle(0, 0, W, 520); ctx.fill()


# ============================================================ infographics

def fmt_num(v):
    s = f"{abs(int(round(v))):,}".replace(",", " ")
    return ("−" if v < 0 else "") + s


def card(ctx, x, y, w, h, a=1.0, col="#0B1428"):
    ctx.save()
    rrect(ctx, x + 6, y + 10, w, h, 26); ctx.set_source_rgba(0, 0, 0, 0.35 * a); ctx.fill()
    rrect(ctx, x, y, w, h, 26); src(ctx, col, 0.88 * a); ctx.fill_preserve()
    ctx.set_line_width(3); src(ctx, "#FFFFFF", 0.12 * a); ctx.stroke()
    ctx.restore()


def draw_info(ctx, info, t, T, sc):
    if not info:
        return
    k = info.get("k"); a = eo(p(t, 0.05, 0.2)); cy = info.get("y", 0.24) * H
    s_ = pop(t, 0.05, 0.3)
    if s_ < 0.01:
        return
    ctx.save(); ctx.translate(540, cy); ctx.scale(s_, s_); ctx.translate(-540, -cy)
    colk = info.get("color", "yel")
    col = C.get(colk, colk)
    if k == "counter":
        v0, v1 = float(info.get("from", 0)), float(info["to"])
        v = v0 + (v1 - v0) * eo(p(t, 0.1, info.get("dur", 0.9)))
        txt = info.get("pre", "") + fmt_num(v) + info.get("suf", "")
        size = 150
        while size > 60 and tw(ctx, txt, HEADF, size) > 960:
            size -= 6
        label(ctx, txt, 540, cy + size * 0.35, size, col, HEADF, a, stroke=10)
        if info.get("label"):
            label(ctx, info["label"], 540, cy + size * 0.35 + 70, 44, "#FFFFFF", LABF, a, stroke=6, spacing=3)
    elif k == "big":
        txt = info.get("text", "")
        size = info.get("size", 170)
        while size > 60 and tw(ctx, txt, HEADF, size) > 980:
            size -= 6
        label(ctx, txt, 540, cy + size * 0.35, size, col, HEADF, a, stroke=10)
        if info.get("label"):
            label(ctx, info["label"], 540, cy + size * 0.35 + 70, 44, "#FFFFFF", LABF, a, stroke=6, spacing=3)
    elif k == "timer":
        def secs(s):
            m_, s2 = s.split(":"); return int(m_) * 60 + int(s2)
        v0, v1 = secs(info.get("from", "03:00")), secs(info.get("to", "02:50"))
        v = v0 + (v1 - v0) * p(t, 0.1, max(0.2, T - 0.3))
        v = int(math.floor(v)) if v1 < v0 else int(math.ceil(v))
        txt = f"{v // 60:02d}:{v % 60:02d}"
        card(ctx, 250, cy - 120, 580, 220, a, "#06080F")
        label(ctx, txt, 540, cy + 50, 160, C.get(info.get("color", "red"), C["red"]), "Oswald", a, shadow=False)
        glow(ctx, 540, cy, 260, C["red"], 0.12 * a)
        if info.get("label"):
            label(ctx, info["label"], 540, cy + 160, 40, "#FFFFFF", LABF, a, stroke=6, spacing=3)
    elif k == "thermo":
        val = float(info.get("value", -20)); kk = eo(p(t, 0.1, 0.9))
        x0 = 300
        card(ctx, 190, cy - 190, 700, 380, a)
        src(ctx, "#E9E4D8", a); rrect(ctx, x0 - 26, cy - 160, 52, 260, 26); ctx.fill(); ctx.arc(x0, cy + 120, 50, 0, 6.3); ctx.fill()
        fillc = "#4FA3FF" if val < 0 else C["red"]
        lvl = (0.15 + 0.7 * (1 - min(1, abs(val) / 60))) if val < 0 else min(0.95, 0.3 + val / 60)
        hh = 240 * lvl * kk
        src(ctx, fillc, a); ctx.rectangle(x0 - 14, cy + 100 - hh, 28, hh + 20); ctx.fill(); ctx.arc(x0, cy + 120, 36, 0, 6.3); ctx.fill()
        txt = ("−" if val < 0 else "+") + f"{abs(val * kk):.0f}" + info.get("unit", "°C")
        label(ctx, txt, 620, cy + 45, 130, fillc if val < 0 else C["red"], HEADF, a, stroke=8)
        if info.get("label"):
            label(ctx, info["label"], 620, cy + 120, 38, "#FFFFFF", LABF, a, stroke=5)
    elif k == "date":
        card(ctx, 290, cy - 190, 500, 400, a, C["paper"])
        src(ctx, C["red"], a); rrect(ctx, 290, cy - 190, 500, 100, 26); ctx.fill(); ctx.rectangle(290, cy - 120, 500, 30); ctx.fill()
        label(ctx, info.get("m", ""), 540, cy - 122, 46, "#FFFFFF", HEADF, a, shadow=False)
        label(ctx, str(info.get("d", "")), 540, cy + 80, 170, C["ink"], HEADF, a, shadow=False)
        label(ctx, str(info.get("y_", info.get("year", ""))), 540, cy + 165, 52, "#59606E", HEADF, a, shadow=False)
    elif k == "clock":
        hh, mm = [int(v) for v in info.get("time", "20:00").split(":")]
        kk = eo(p(t, 0.1, 0.9))
        tot = (hh % 12) * 60 + mm; cur = tot * kk + (1 - kk) * (tot - 180)
        ctx.save(); ctx.translate(540, cy)
        src(ctx, C["paper"], a); ctx.arc(0, 0, 170, 0, 6.3); ctx.fill(); ctx.set_line_width(14); src(ctx, C["ink"], a); ctx.arc(0, 0, 170, 0, 6.3); ctx.stroke()
        for i in range(12):
            an = i * math.pi / 6; ctx.set_line_width(6); ctx.move_to(math.sin(an) * 140, -math.cos(an) * 140); ctx.line_to(math.sin(an) * 155, -math.cos(an) * 155); ctx.stroke()
        ah, am = cur / 720 * 2 * math.pi, (cur % 60) / 60 * 2 * math.pi
        ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.set_line_width(14); ctx.move_to(0, 0); ctx.line_to(math.sin(ah) * 85, -math.cos(ah) * 85); ctx.stroke()
        ctx.set_line_width(9); src(ctx, C["red"], a); ctx.move_to(0, 0); ctx.line_to(math.sin(am) * 130, -math.cos(am) * 130); ctx.stroke()
        ctx.restore()
    elif k == "route":
        pts = info.get("pts", [])
        x0, y0, w, h = 110, cy - 300, 860, 600
        full = sc.get("bg") == "map"
        if not full:
            card(ctx, x0, y0, w, h, a, "#0C1B36")
            ctx.save(); rrect(ctx, x0, y0, w, h, 26); ctx.clip()
            for (cx_, cy_, s__, seed) in ((x0 + 250, y0 + 220, 200, 3), (x0 + 650, y0 + 450, 160, 8)):
                pl = _land(seed); ctx.move_to(cx_ + pl[0][0] * s__, cy_ + pl[0][1] * s__)
                for xx, yy in pl[1:]:
                    ctx.line_to(cx_ + xx * s__, cy_ + yy * s__)
                ctx.close_path(); src(ctx, "#1E3A63", a); ctx.fill()
            ctx.restore()
            P = [(x0 + px * w, y0 + py * h, lab) for px, py, *lab in pts]
        else:
            P = [(px * W, py * H, lab) for px, py, *lab in pts]
        kk = sm(p(t, 0.15, max(0.4, T * 0.7)))
        if len(P) >= 2:
            segs = [(P[i], P[i + 1]) for i in range(len(P) - 1)]
            L = [math.hypot(b[0] - a_[0], b[1] - a_[1]) for a_, b in segs]; tot = sum(L) or 1; done = kk * tot
            ctx.set_line_width(9); ctx.set_dash([26, 16], -t * 60); ctx.set_line_cap(cairo.LINE_CAP_ROUND)
            src(ctx, C["yel"] if info.get("color") != "red" else C["red"], a)
            head = P[0][:2]
            for (a_, b), l in zip(segs, L):
                if done <= 0:
                    break
                f = min(1, done / l); ex, ey = a_[0] + (b[0] - a_[0]) * f, a_[1] + (b[1] - a_[1]) * f
                ctx.move_to(a_[0], a_[1]); ctx.line_to(ex, ey); ctx.stroke(); head = (ex, ey); done -= l
            ctx.set_dash([])
            if info.get("icon", "plane") == "plane":
                ctx.save(); ctx.translate(*head); src(ctx, "#FFFFFF", a)
                ctx.move_to(-22, 0); ctx.line_to(22, -6); ctx.line_to(22, 6); ctx.close_path(); ctx.fill(); ctx.restore()
            glow(ctx, head[0], head[1], 50, C["yel"], 0.5 * a)
        for (px, py, lab) in P:
            src(ctx, C["red"], a); ctx.arc(px, py, 16, 0, 6.3); ctx.fill(); src(ctx, "#FFFFFF", a); ctx.arc(px, py, 6, 0, 6.3); ctx.fill()
            if lab:
                label(ctx, lab[0], px, py - 34, 40, "#FFFFFF", LABF, a, stroke=6)
        if info.get("label"):
            label(ctx, info["label"], 540, (y0 + h + 70) if not full else cy + 360, 56, C["yel"], HEADF, a, stroke=8)
    elif k == "radius":
        x, y = info.get("x", 0.5) * W, info.get("yy", 0.5) * H
        kk = eo(p(t, 0.1, 0.9))
        for i in range(3):
            r = 330 * kk * (0.5 + 0.5 * ((t * 0.6 + i / 3) % 1))
            ctx.set_line_width(5); src(ctx, C["red"], a * (1 - (t * 0.6 + i / 3) % 1) * 0.8); ctx.arc(x, y, r, 0, 6.3); ctx.stroke()
        ctx.set_line_width(8); src(ctx, C["yel"], a); ctx.arc(x, y, 330 * kk, 0, 6.3); ctx.stroke()
        src(ctx, C["yel"], 0.12 * a); ctx.arc(x, y, 330 * kk, 0, 6.3); ctx.fill()
        ctx.set_dash([16, 10]); ctx.set_line_width(5); ctx.move_to(x, y); ctx.line_to(x + 330 * kk, y); ctx.stroke(); ctx.set_dash([])
        src(ctx, C["red"], a); ctx.arc(x, y, 16, 0, 6.3); ctx.fill()
        if info.get("label"):
            label(ctx, info["label"], x + 165 * kk, y - 26, 54, C["yel"], HEADF, a, stroke=8)
    elif k == "people":
        n = int(info.get("n", 20)); cols = 10 if n > 40 else (9 if n > 16 else 6)
        size = 58 if n <= 40 else 44
        rows = math.ceil(n / cols)
        x0 = 540 - (cols - 1) * size * 0.6; y0 = cy - (rows - 1) * size * 0.75
        shown = int(n * eo(p(t, 0.05, 0.8)) + 0.999)
        hl = set(info.get("hl", []) if isinstance(info.get("hl", []), list) else [info.get("hl")])
        for i in range(shown):
            r_, c_ = divmod(i, cols); x, y = x0 + c_ * size * 1.2, y0 + r_ * size * 1.5
            col_ = C["red"] if (i + 1) in hl or (info.get("missing") and i == n - 1) else "#DDE6F7"
            aa = a * (0.35 if (info.get("missing") and i == n - 1 and (t * 2) % 1 < 0.5) else 1)
            src(ctx, col_, aa); ctx.arc(x, y - size * 0.32, size * 0.2, 0, 6.3); ctx.fill(); rrect(ctx, x - size * 0.28, y - size * 0.08, size * 0.56, size * 0.55, size * 0.2); ctx.fill()
        if info.get("label"):
            label(ctx, info["label"], 540, y0 + rows * size * 1.5 + 30, 50, C["yel"], HEADF, a, stroke=8)
    elif k == "list":
        items = info.get("items", []); done = int(info.get("done", 0)); act = int(info.get("active", done + 1))
        h_ = 104; y0 = cy - (len(items) - 1) * h_ / 2
        for i, it in enumerate(items):
            y = y0 + i * h_; aa = a * eo(p(t, 0.05 + i * 0.1, 0.2))
            col_ = "#FFFFFF" if i + 1 == act else ("#7F8BA6" if i + 1 <= done else "#B7C2D9")
            card(ctx, 110, y - 44, 860, 88, aa * (1 if i + 1 == act else 0.6), "#0B1428" if i + 1 != act else "#2A1E05")
            label(ctx, f"{i + 1}.", 160, y + 20, 54, C["yel"], HEADF, aa, align="l", shadow=False)
            label(ctx, it, 240, y + 19, 50, col_, LABF, aa, align="l", shadow=False)
            if i + 1 <= done:
                src(ctx, C["red"], aa); ctx.set_line_width(6); ctx.move_to(235, y + 2); ctx.line_to(235 + tw(ctx, it, LABF, 50), y + 2); ctx.stroke()
    ctx.restore()


# ============================================================ sticker, stamp

def sticker(ctx, text, t, x=None, y=None, size=56, rot=-3.0, t0=0.0):
    s_ = pop(t, t0, 0.3)
    if s_ < 0.01 or not text:
        return
    w = tw(ctx, text, HEADF, size) + 70; h = size * 1.7
    x = x if x is not None else 540; y = y if y is not None else 250
    ctx.save(); ctx.translate(x, y); ctx.rotate(math.radians(rot + 2 * math.sin(t * 1.5))); ctx.scale(s_, s_)
    ctx.set_source_rgba(0, 0, 0, 0.35); ctx.rectangle(-w / 2 + 8, -h / 2 + 12, w, h); ctx.fill()
    src(ctx, C["paper"]); ctx.move_to(-w / 2, -h / 2)
    for i in range(9):
        ctx.line_to(-w / 2 + w * (i + 1) / 9, -h / 2 + (3 if i % 2 else -2))
    ctx.line_to(w / 2, h / 2); ctx.line_to(-w / 2, h / 2 + 2); ctx.close_path(); ctx.fill()
    src(ctx, "#E8E2BF", 0.75); ctx.save(); ctx.rotate(math.radians(4)); ctx.rectangle(-70, -h / 2 - 18, 140, 36); ctx.fill(); ctx.restore()
    label(ctx, text, 0, size * 0.36, size, C["ink"], HEADF, shadow=False)
    ctx.restore()


def stamp(ctx, text, t, t0, x=540, y=640, size=110, rot=-11, col=None):
    if t < t0 or not text:
        return
    k = eo(p(t, t0, 0.16))
    s_ = 2.4 - 1.4 * k
    col = col or C["red"]
    ctx.save(); ctx.translate(x, y); ctx.rotate(math.radians(rot)); ctx.scale(s_, s_)
    w = tw(ctx, text, HEADF, size) + 80; h = size * 1.55
    a = k * 0.92
    ctx.set_line_width(12); src(ctx, col, a); rrect(ctx, -w / 2, -h / 2, w, h, 18); ctx.stroke()
    ctx.set_line_width(4); rrect(ctx, -w / 2 + 16, -h / 2 + 16, w - 32, h - 32, 10); ctx.stroke()
    label(ctx, text, 0, size * 0.36, size, col, HEADF, a, shadow=False)
    # worn ink: knock out speckles
    rnd = random.Random(len(text))
    ctx.set_operator(cairo.OPERATOR_DEST_OUT)
    for _ in range(160):
        ctx.arc(rnd.uniform(-w / 2, w / 2), rnd.uniform(-h / 2, h / 2), rnd.uniform(1.5, 5), 0, 6.3)
        ctx.set_source_rgba(0, 0, 0, rnd.uniform(0.3, 0.8)); ctx.fill()
    ctx.set_operator(cairo.OPERATOR_OVER)
    ctx.restore()


# ============================================================ scenes

def draw_world(ctx, t, T, sc):
    cam = Cam(sc, t, T)
    bg = sc.get("bg", "city")
    BGS.get(bg, bg_black)(ctx, t, cam, sc)
    gy = GROUND.get(bg, 1650)
    with Layer(ctx, cam, 0.85) as c:
        draw_props(c, [o for o in sc.get("props", []) if not o.get("front")], t)
        draw_figs(c, sc.get("figs", []), t, gy)
        draw_props(c, [o for o in sc.get("props", []) if o.get("front")], t)
    fx = sc.get("fx", [])
    if "rain" in fx:
        fx_rain(ctx, t)
    if "snow" in fx:
        fx_snow(ctx, t)
    if "dust" in fx:
        fx_dust(ctx, t)
    if "lightning" in fx:
        fx_lightning(ctx, t, T)
    if "siren" in fx:
        fx_siren(ctx, t)
    if "fog" in fx:
        fog_band(ctx, t, 1500, 380, 0.22)
    overlay(ctx, t, sc.get("mood", "night"))


def s_shot(ctx, t, c):
    sc = c.sc; T = c.T
    draw_world(ctx, t, T, sc)
    draw_info(ctx, sc.get("info"), t, T, sc)
    if sc.get("sticker"):
        sticker(ctx, sc["sticker"], t, y=sc.get("sticker_y", 0.12) * H)
    if sc.get("stamp"):
        stamp(ctx, sc["stamp"], t, sc.get("_stamp_t", 0.35), y=sc.get("stamp_y", 0.33) * H)
    # short white flash on cuts that open a new chapter
    if sc.get("sticker") and t < 0.08:
        ctx.set_source_rgba(1, 1, 1, 0.25 * (1 - t / 0.08)); ctx.paint()


def s_cover(ctx, t, c):
    sc = c.sc; T = c.T; ep = E.CURRENT_EP
    draw_world(ctx, t, T, sc)
    g = cairo.LinearGradient(0, 0, 0, 900); g.add_color_stop_rgba(0, 0, 0, 0, 0.8); g.add_color_stop_rgba(1, 0, 0, 0, 0)
    ctx.set_source(g); ctx.rectangle(0, 0, W, 900); ctx.fill()
    q = lambda d: eo(p(t, d, 0.2))
    label(ctx, "ОСНОВАНО НА РЕАЛЬНЫХ СОБЫТИЯХ", 540, 150, 28, "#DDE3EE", LABF, q(0), spacing=5)
    src(ctx, C["red"], q(0)); ctx.rectangle(470, 182, 140, 6); ctx.fill()
    hook = sc.get("hook", ep.get("title", "")).upper()
    lines = [l.strip() for l in hook.split("|")]
    size = 150
    while size > 70 and max(tw(ctx, l, HEADF, size) for l in lines) > 980:
        size -= 4
    y = 260 + size * 0.8
    for i, l in enumerate(lines[:3]):
        s_ = pop(t, 0.04 + 0.06 * i, 0.28)
        if s_ < 0.01:
            y += size * 1.02
            continue
        ctx.save(); ctx.translate(540, y - size * 0.35); ctx.scale(s_, s_); ctx.translate(-540, -(y - size * 0.35))
        label(ctx, l, 540, y, size, "#FFFFFF" if (i == 0 and len(lines) > 1) else C["yel"], HEADF, min(1, s_ * 2), stroke=10)
        ctx.restore()
        y += size * 1.02
    title = ep.get("title", "").upper()
    ts = 54
    while ts > 30 and tw(ctx, title, HEADF, ts) > 940:
        ts -= 2
    label(ctx, title, 540, y + 30, ts, C["ora"], HEADF, q(0.15), stroke=7)
    if sc.get("subtitle"):
        label(ctx, sc["subtitle"], 540, y + 90, 32, "#DDE3EE", LABF, q(0.2), stroke=5)


def s_next(ctx, t, c):
    sc = c.sc
    bg_black(ctx, t, Cam({"cam": "push"}, t, c.T), sc)
    overlay(ctx, t, "night")
    sticker(ctx, sc.get("text", "ЧАСТЬ 2 →"), t, y=900, size=92, rot=-4, t0=0.05)


E.SCENES.update(shot=s_shot, cover=s_cover, next=s_next)


# ============================================================ subtitles (word by word)

def parse_sub(s):
    """«[yellow words] normal {red words}» -> [(word, colour)]; digits are yellow by default."""
    s = s.replace("\u2011", "-").replace("\u00a0", " ")
    out, mode, cur = [], None, ""
    for ch in s:
        if ch in "[{":
            carry = ""
            if cur and not cur[-1].isspace():          # «[word] -> keep « glued to the coloured word
                parts_ = cur.split(); carry = parts_.pop() if parts_ else ""
                cur = " ".join(parts_)
            if cur.strip():
                out += [(w, mode) for w in cur.split()]
            cur = carry; mode = "yel" if ch == "[" else "red"
        elif ch in "]}":
            out += [(w, mode) for w in cur.split()]; cur = ""; mode = None
            continue
        else:
            cur += ch
    out += [(w, mode) for w in cur.split()]
    res = []
    for w, m in out:
        if res and all(not ch.isalnum() for ch in w) and w[0] not in "«—–($€₽№%":
            res[-1] = (res[-1][0] + w, res[-1][1])   # punctuation sticks to the previous word
            continue
        if m is None and (any(ch.isdigit() for ch in w) or w.strip(",.!?:;") in ("$", "€", "₽")):
            m = "yel"
        res.append((w, m))
    return res


def subtitle(ctx, tm, t):
    sc = None
    ta = t - E.LEAD
    for (s, e, sub) in tm["parts"]:
        if not sub or s - 0.05 > ta:
            continue
        words = parse_sub(sub)
        if not words:
            continue
        # per-word times by character share
        L = [len(w) + 1.5 for w, _ in words]; tot = sum(L); span = max(0.3, (e - s) * 0.92)
        starts, acc = [], s
        for l in L:
            starts.append(acc); acc += span * l / tot
        if ta > e + 0.6:
            continue
        size = 78
        maxw = 940

        def lay(sz):
            face(ctx, SUBF, sz); sp = ctx.text_extents(" ").x_advance
            lines, cur, cw = [], [], 0
            for i, (w, m) in enumerate(words):
                ww = tw(ctx, w, SUBF, sz)
                if cur and cw + sp + ww > maxw:
                    lines.append(cur); cur, cw = [], 0
                cur.append((i, w, m, ww)); cw += (sp if cw else 0) + ww
            if cur:
                lines.append(cur)
            return lines, sp
        lines, sp = lay(size)
        if len(lines) > 3:
            size = 64; lines, sp = lay(size)
        lh = size * 1.18
        yc = 960 if not E.CURRENT_EP else E.CURRENT_EP.get("sub_y", 0.5) * H
        y0 = yc - (len(lines) - 1) * lh / 2
        for pass_ in (0, 1):
            for li, ln in enumerate(lines):
                tot_w = sum(x[3] for x in ln) + sp * (len(ln) - 1)
                x = 540 - tot_w / 2; y = y0 + li * lh
                for (i, w, m, ww) in ln:
                    if ta >= starts[i] - 0.02:
                        k = p(ta, starts[i] - 0.02, 0.14); s_ = 1.25 - 0.25 * eo(k)
                        ctx.save(); ctx.translate(x + ww / 2, y - size * 0.35); ctx.scale(s_, s_); ctx.translate(-(x + ww / 2), -(y - size * 0.35))
                        face(ctx, SUBF, size); ctx.move_to(x, y); ctx.text_path(w)
                        if pass_ == 0:
                            ctx.set_line_join(cairo.LINE_JOIN_ROUND); ctx.set_line_width(13); ctx.set_source_rgba(0, 0, 0, 0.95); ctx.stroke()
                        else:
                            src(ctx, {"yel": C["yel"], "red": "#FF3B3B"}.get(m, "#FFFFFF")); ctx.fill()
                        ctx.restore()
                    x += ww + sp
        return


E.SUB_HOOKS["toon"] = subtitle


# ============================================================ prepare (inheritance, auto camera)

INHERIT = ("bg", "figs", "props", "fx", "mood", "focus")


def series_cover(ep, epdir):
    """All parts of a case show the SAME cover headline and subtitle (taken from part1), so the three Reels look like a series."""
    if not epdir:
        return
    p1 = os.path.join(os.path.dirname(os.path.abspath(epdir)), "part1", "episode.json")
    if not os.path.exists(p1) or os.path.abspath(os.path.dirname(p1)) == os.path.abspath(epdir):
        return
    try:
        c1 = next(s for s in json.load(open(p1))["scenes"] if s["type"] == "cover")
    except Exception:
        return
    for sc in ep["scenes"]:
        if sc["type"] == "cover":
            for k in ("hook", "subtitle"):
                if c1.get(k):
                    sc[k] = c1[k]


def prepare(ep, epdir=None):
    """Fill inherited fields and vary the camera so consecutive shots never look the same."""
    series_cover(ep, epdir)
    prev = {}
    n = 0
    for sc in ep["scenes"]:
        if sc["type"] not in ("shot", "cover"):
            continue
        for k in INHERIT:
            if k not in sc and k in prev:
                sc[k] = prev[k]
        if "cam" not in sc:
            sc["cam"] = CAMS[n % len(CAMS)]
        if "frame" not in sc:
            sc["frame"] = "close" if (n % 3 == 2 and sc.get("figs")) else "wide"
        if sc.get("frame") == "close" and "focus" not in sc and sc.get("figs"):
            f = sc["figs"][0]; gy = GROUND.get(sc.get("bg", "city"), 1650) / H
            sc["focus"] = [f.get("x", 0.5), min(0.9, f.get("y", gy) - 0.14 * f.get("s", 1.0))]
        if sc.get("stamp") and "_stamp_t" not in sc:
            sc["_stamp_t"] = float(sc.get("stamp_at", 0.35))
        prev = {k: sc[k] for k in INHERIT if k in sc}
        n += 1
    return ep


# ============================================================ sound: dark ambient music + effects

def _noise(n, sr, fc, rnd):
    x = rnd.standard_normal(n); X = np.fft.rfft(x); f = np.fft.rfftfreq(n, 1 / sr)
    X *= 1 / (1 + (f / fc) ** 4); y = np.fft.irfft(X, n)
    return y / (np.abs(y).max() + 1e-9)


def _tone(freq, t, harm=6):
    y = np.zeros_like(t)
    for h in range(1, harm + 1):
        y += np.sin(2 * np.pi * freq * h * t + h) / h ** 1.3
    return y


def sfx(kind, sr, rnd):
    if kind == "boom":
        L = int(2.4 * sr); tt = np.arange(L) / sr
        return (np.sin(2 * np.pi * (52 - 14 * tt) * tt) * np.exp(-tt * 2.0) * 0.9 + _noise(L, sr, 180, rnd) * np.exp(-tt * 4) * 0.4)
    if kind == "whoosh":
        L = int(0.7 * sr); tt = np.arange(L) / sr; env = np.sin(np.pi * tt / tt[-1]) ** 2
        return _noise(L, sr, 1400, rnd) * env * 0.35
    if kind == "tick":
        L = int(0.06 * sr); tt = np.arange(L) / sr
        return np.sin(2 * np.pi * 2400 * tt) * np.exp(-tt * 90) * 0.35 + _noise(L, sr, 5000, rnd) * np.exp(-tt * 120) * 0.15
    if kind == "stamp":
        L = int(0.6 * sr); tt = np.arange(L) / sr
        return np.sin(2 * np.pi * 70 * tt) * np.exp(-tt * 14) * 0.9 + _noise(L, sr, 900, rnd) * np.exp(-tt * 30) * 0.5
    if kind == "riser":
        L = int(1.6 * sr); tt = np.arange(L) / sr
        return _noise(L, sr, 2200, rnd) * (tt / tt[-1]) ** 2 * 0.3 + np.sin(2 * np.pi * (200 + 300 * tt) * tt) * (tt / tt[-1]) ** 2 * 0.12
    if kind == "thunder":
        L = int(3.0 * sr); tt = np.arange(L) / sr
        return _noise(L, sr, 300, rnd) * np.exp(-tt * 1.2) * 0.8
    if kind == "siren":
        L = int(2.5 * sr); tt = np.arange(L) / sr; f = 700 + 250 * np.sin(2 * np.pi * 1.2 * tt)
        return np.sin(2 * np.pi * np.cumsum(f) / sr) * 0.14 * np.minimum(1, tt * 3) * np.minimum(1, (tt[-1] - tt) * 3)
    if kind == "heart":
        L = int(1.9 * sr); y = np.zeros(L)
        for off in (0.0, 0.28, 0.95, 1.23):
            i0 = int(off * sr); tt = np.arange(int(0.25 * sr)) / sr
            seg_ = np.sin(2 * np.pi * 55 * tt) * np.exp(-tt * 20) * 0.8
            y[i0:i0 + len(seg_)] += seg_[:max(0, L - i0)]
        return y
    if kind == "pop":
        L = int(0.12 * sr); tt = np.arange(L) / sr
        return np.sin(2 * np.pi * (600 - 2500 * tt) * tt) * np.exp(-tt * 40) * 0.3
    return np.zeros(1)


def make_bed(path, dur, events, sr=48000, seed=1):
    """Continuous slow dark-ambient music (minor pad + sub + soft pulse) and the sound effects at their times."""
    rnd = np.random.default_rng(seed)
    n = int(dur * sr); t = np.arange(n) / sr
    roots = [110.0, 87.31, 73.42, 82.41]      # A, F, D, E  (Am - F - Dm - E)
    chords = [(1, 1.189, 1.498), (1, 1.26, 1.498), (1, 1.189, 1.498), (1, 1.26, 1.498)]
    pad = np.zeros(n); seg = 8.0
    for i in range(int(dur / seg) + 2):
        r = roots[i % 4]; ch = chords[i % 4]
        a0 = i * seg - 1.5; m = (t >= a0) & (t < a0 + seg + 3)
        if not m.any():
            continue
        tt = t[m] - a0; env = np.minimum(1, tt / 2.0) * np.minimum(1, np.maximum(0, (seg + 3 - tt) / 2.5))
        y = sum(_tone(r * k, t[m], 5) for k in ch) + 0.5 * _tone(r * 2, t[m] * 1.003, 3)
        pad[m] += y * env
    sub = np.sin(2 * np.pi * 55 * t) * 0.5
    pulse = np.zeros(n)
    for i in range(int(dur / 1.0)):
        i0 = int(i * 1.0 * sr); L = min(n - i0, int(0.3 * sr)); tt = np.arange(L) / sr
        pulse[i0:i0 + L] += np.sin(2 * np.pi * 48 * tt) * np.exp(-tt * 16) * (0.7 if i % 2 == 0 else 0.4)
    air = _noise(n, sr, 2500, rnd) * 0.05 * (0.6 + 0.4 * np.sin(2 * np.pi * 0.07 * t))
    # soft low-pass for the pad (moving average)
    k = 24; pad = np.convolve(pad, np.ones(k) / k, mode="same")
    y = 0.16 * pad / (np.abs(pad).max() + 1e-9) + 0.10 * sub + 0.22 * pulse + air
    for (at, kind) in events:
        s_ = sfx(kind, sr, rnd); i0 = int(max(0, at) * sr); L = min(len(s_), n - i0)
        if L > 0:
            y[i0:i0 + L] += s_[:L] * 0.9
    fade = np.minimum(1, np.minimum(t / 0.6, (dur - t) / 1.0))
    y *= np.clip(fade, 0, 1)
    y = y / (np.abs(y).max() + 1e-9) * 0.7
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes((y * 32767).astype(np.int16).tobytes())


def events_for(ep, offs, timing):
    ev = []
    for sc, o, tm in zip(ep["scenes"], offs, timing):
        T = E.scene_dur(sc, tm)
        if sc["type"] == "cover":
            ev.append((o + 0.02, "boom"))
        if sc["type"] == "next":
            ev.append((o, "whoosh"))
        kinds = sc.get("sfx", [])
        kinds = [kinds] if isinstance(kinds, str) else kinds
        for k in kinds:
            ev.append((o + (0.0 if k != "riser" else max(0, T - 1.6)), k))
        if sc.get("stamp"):
            ev.append((o + sc.get("_stamp_t", 0.35), "stamp"))
        if sc.get("sticker"):
            ev.append((o, "pop"))
        info = sc.get("info") or {}
        if info.get("k") == "timer":
            for i in range(int(T)):
                ev.append((o + 0.1 + i, "tick"))
        if info.get("k") in ("counter", "people"):
            for i in range(9):
                ev.append((o + 0.1 + i * 0.1, "tick"))
    return ev


# ---- Halloween rubber mask, stake-body truck, lock cylinder (crime17 2026-12-06, Brink's Boston 1950)

def draw_mask(c, x, y, s, a=1.0, t=0.0):
    """Pale rubber Halloween mask (no real face): oval, black eye holes, stitched grin. s = 1 -> ~100 px radius."""
    c.save(); c.translate(x, y); c.scale(s, s)
    src(c, "#000000", 0.35 * a); c.save(); c.translate(6, 10); c.scale(1, 1.22); c.arc(0, 0, 100, 0, 6.3); c.restore(); c.fill()
    g = cairo.RadialGradient(-25, -40, 10, 0, 0, 130)
    g.add_color_stop_rgba(0, *rgb("#F4EAD2", a)); g.add_color_stop_rgba(1, *rgb("#BFAF8E", a))
    c.save(); c.scale(1, 1.22); c.arc(0, 0, 100, 0, 6.3); c.restore(); c.set_source(g); c.fill()
    src(c, "#05070D", a)
    for ex in (-40, 40):
        c.save(); c.translate(ex, -22); c.rotate(0.35 if ex < 0 else -0.35); c.scale(1, 0.62); c.arc(0, 0, 24, 0, 6.3); c.restore(); c.fill()
    c.set_line_width(7); c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.move_to(-48, 52); c.curve_to(-20, 74, 20, 74, 48, 52); c.stroke()
    c.set_line_width(4)
    for k in range(-3, 4):
        xx = k * 13; yy = 52 + 20 * (1 - (k / 3.6) ** 2)
        c.move_to(xx, yy - 9); c.line_to(xx, yy + 9); c.stroke()
    src(c, "#8C7B5C", a); c.move_to(-6, 0); c.line_to(6, 0); c.line_to(0, 22); c.close_path(); c.fill()
    c.restore()


def pr_mask(c, x, y, s, t, o):
    """Big floating Halloween mask (for close-ups); sways slightly; o.glow = red|warm|cool."""
    c.save(); c.translate(x, y); c.rotate(0.06 * math.sin(t * 1.6))
    glow(c, 0, 0, 420 * s, {"red": C["red"], "warm": C["warm"]}.get(o.get("glow"), C["cool"]), 0.28)
    c.restore()
    draw_mask(c, x, y + 8 * math.sin(t * 1.3), s * 2.2, 1.0, t)


def pr_truck(c, x, y, s, t, o):
    """1949-style stake-body truck with a canvas top; y = ground; o.dir; o.color."""
    c.save(); c.translate(x, y); c.scale(s * o.get("dir", 1), s)
    body = o.get("color", "#2F5A3A")
    src(c, "#000000", 0.4); c.save(); c.scale(1, 0.12); c.arc(0, -20, 330, 0, 6.3); c.restore(); c.fill()
    src(c, "#05080F"); c.rectangle(-320, -95, 640, 50); c.fill()
    src(c, mix(body, "#000000", 0.35)); rrect(c, -330, -330, 420, 240, 26); c.fill()            # canvas top
    src(c, mix(body, "#000000", 0.55), 1)
    for k in range(5):
        c.rectangle(-310 + k * 92, -320, 8, 225); c.fill()
    src(c, body); c.rectangle(-330, -150, 420, 60); c.fill()                                    # stake sides
    src(c, mix(body, "#000000", 0.4)); c.rectangle(100, -280, 160, 190); c.fill()              # cab
    c.move_to(260, -230); c.line_to(330, -170); c.line_to(330, -95); c.line_to(260, -95); c.close_path(); c.fill()
    src(c, "#1F3159"); c.move_to(170, -262); c.line_to(245, -262); c.line_to(245, -200); c.line_to(170, -200); c.close_path(); c.fill()
    for wx in (-220, 230):
        src(c, "#000000"); c.arc(wx, -45, 55, 0, 6.3); c.fill(); src(c, "#3A4766"); c.arc(wx, -45, 20, 0, 6.3); c.fill()
    if o.get("lights", True):
        glow(c, 328, -120, 46, "#FFF3C4", 0.85); glow(c, -328, -120, 30, C["red"], 0.8)
    if o.get("cut"):   # cut to pieces: dark seams + sparks
        src(c, "#000000"); c.set_line_width(14)
        for xx in (-150, 40, 180):
            c.move_to(xx, -340); c.line_to(xx + 30, -20); c.stroke()
        for i in range(10):
            ph = (t * 1.7 + i / 10) % 1
            glow(c, 40 + 30 * ph + math.sin(i) * 40, -200 + ph * 120, 22, C["ora"], 0.9 * (1 - ph))
    c.restore()


def pr_lock(c, x, y, s, t, o):
    """Brass lock cylinder pulled out of a door, with a freshly cut key sliding in."""
    c.save(); c.translate(x, y); c.scale(s, s)
    glow(c, 0, 0, 300, C["warm"], 0.25)
    c.save(); c.rotate(0.08 * math.sin(t * 2))
    src(c, "#7A5A1C"); rrect(c, -150, -80, 300, 160, 40); c.fill()
    src(c, "#C99A3A"); rrect(c, -140, -70, 280, 140, 34); c.fill()
    src(c, "#E7C36A"); c.arc(-150, 0, 80, 0, 6.3); c.fill()
    src(c, "#7A5A1C"); c.arc(-150, 0, 58, 0, 6.3); c.fill()
    src(c, "#05070D"); c.rectangle(-158, -40, 16, 80); c.fill()
    c.restore()
    k = min(1.0, t / 0.8)
    pr_key(c, -150 - 420 + 260 * eo(k), 0, 0.9, 0, {})
    c.restore()


PROPS.update(mask=pr_mask, truck=pr_truck, lock=pr_lock)



# ---- town hall background + uniform prop (crime21 2026-12-06: Hauptmann von Köpenick)

def bg_townhall(ctx, t, cam, sc):
    """Red-brick neo-gothic town hall at dusk: tower with a lit clock, stepped gables, arched lit windows, big door."""
    with Layer(ctx, cam, 0.0) as c:
        sky(c, "#0B1430", "#3A2E52"); stars(c, t, 50, 700)
    with Layer(ctx, cam, 0.3) as c:
        brick, dark = "#5A2A26", "#3A1A1A"
        # tower
        src(c, dark); c.rectangle(440, 240, 200, 900); c.fill()
        c.move_to(420, 250); c.line_to(540, 60); c.line_to(660, 250); c.close_path(); c.fill()
        src(c, C["paper"]); c.arc(540, 360, 62, 0, 6.3); c.fill(); glow(c, 540, 360, 130, C["warm"], 0.25)
        c.set_line_width(7); src(c, C["ink"]); c.move_to(540, 360); c.line_to(540, 315); c.stroke()
        c.move_to(540, 360); c.line_to(540 + 40 * math.sin(t * 0.5 + 2), 360 - 40 * math.cos(t * 0.5 + 2)); c.stroke()
        # main block with stepped gables
        src(c, brick); c.rectangle(-60, 700, 1200, 980); c.fill()
        for gx in (60, 860):
            for k in range(4):
                c.rectangle(gx + k * 22, 700 - (k + 1) * 60, 160 - k * 44, 62); c.fill()
        src(c, dark); c.rectangle(-60, 690, 1200, 22); c.fill(); c.rectangle(-60, 1150, 1200, 14); c.fill()
        for row, wy in enumerate((800, 1200)):
            for i in range(6):
                wx = 40 + i * 180
                if row == 1 and i in (2, 3):
                    continue
                lit = (i * 7 + row * 3) % 4 != 0
                src(c, "#1A1420"); c.rectangle(wx, wy, 90, 220); c.fill(); c.arc(wx + 45, wy, 45, math.pi, 2 * math.pi); c.fill()
                if lit:
                    src(c, C["win"], 0.85); c.rectangle(wx + 10, wy + 4, 70, 206); c.fill(); c.arc(wx + 45, wy + 4, 35, math.pi, 2 * math.pi); c.fill()
                    glow(c, wx + 45, wy + 100, 140, C["warm"], 0.18)
                    src(c, "#1A1420"); c.rectangle(wx + 42, wy - 30, 6, 240); c.fill()
        # entrance arch + door
        src(c, dark); c.rectangle(400, 1260, 280, 420); c.fill(); c.arc(540, 1260, 140, math.pi, 2 * math.pi); c.fill()
        src(c, C["wood"]); c.rectangle(430, 1290, 220, 390); c.fill(); c.arc(540, 1290, 110, math.pi, 2 * math.pi); c.fill()
        src(c, "#1E140C"); c.rectangle(537, 1200, 6, 480); c.fill()
        glow(c, 540, 1240, 90, C["warm"], 0.4)
    with Layer(ctx, cam, 0.9) as c:
        ground(c, 1690, "#05090F")
        for lx in (120, 960):
            lamp_post(c, lx, 1690, t, 620)


def pr_uniform(c, x, y, s, t, o):
    """Captain's uniform on a hanger: dark coat, two rows of gold buttons, gold epaulettes, peaked cap above; y = hook."""
    c.save(); c.translate(x, y); c.scale(s, s)
    glow(c, 0, 300, 420, C["warm"], 0.22 + 0.06 * math.sin(t * 3))
    c.set_line_width(8); src(c, "#9AA7C0"); c.arc(0, -10, 26, math.pi, 2.3 * math.pi); c.stroke()
    c.move_to(0, 15); c.line_to(-170, 90); c.line_to(170, 90); c.close_path(); c.stroke()
    src(c, "#1E2C4A"); c.move_to(-175, 85); c.line_to(175, 85); c.line_to(210, 560); c.line_to(-210, 560); c.close_path(); c.fill()
    src(c, "#16223C"); c.move_to(-175, 85); c.line_to(-260, 140); c.line_to(-250, 470); c.line_to(-195, 470); c.line_to(-180, 200); c.close_path(); c.fill()
    c.move_to(175, 85); c.line_to(260, 140); c.line_to(250, 470); c.line_to(195, 470); c.line_to(180, 200); c.close_path(); c.fill()
    src(c, C["red"]); c.rectangle(-60, 85, 120, 40); c.fill()
    for sx in (-1, 1):
        src(c, C["yel"]); c.save(); c.translate(sx * 150, 95); c.scale(1, 0.4); c.arc(0, 0, 48, 0, 6.3); c.restore(); c.fill()
        for i in range(6):
            src(c, C["yel"]); c.arc(sx * 45, 160 + i * 62, 11, 0, 6.3); c.fill()
    src(c, "#0E1628"); c.rectangle(-210, 470, 420, 22); c.fill()
    c.restore()


PROPS.update(uniform=pr_uniform)
BGS.update(townhall=bg_townhall)
GROUND.update(townhall=1690)


# ---- street cross-section with a tunnel, rooftop, radio receiver, walkie-talkie, tape recorder
#      (crime17 2026-12-07: Baker Street robbery, London 1971)

def bg_xsection(ctx, t, cam, sc):
    """Cut-away street: shop | cafe | bank on the surface, earth below, a tunnel from the shop basement towards the
    bank vault. sc.dig = tunnel length 0..1 (grows from sc.dig_from during the first 1.5 s); sc.hole -> breach into the
    vault (glowing); sc.xlabels = False hides the shop signs."""
    with Layer(ctx, cam, 0.0) as c:
        sky(c, "#081128", "#14244A"); stars(c, t, 50, 560)
    with Layer(ctx, cam, 0.35) as c:
        sy = 700   # street surface
        # buildings
        blds = [(40, 340, 170, "#24365C", "МАГАЗИН"), (360, 700, 260, "#2A2F4F", "КАФЕ"), (720, 1050, 110, "#1E2E52", "БАНК")]
        for (x0, x1, top, col, name) in blds:
            src(c, col); c.rectangle(x0, top, x1 - x0, sy - top); c.fill()
            src(c, "#0A1222"); c.rectangle(x0, top, x1 - x0, 14); c.fill()
            rows = int((sy - 230 - top) / 150)
            for r in range(rows):
                for k in range(2):
                    wx = x0 + 40 + k * ((x1 - x0) - 140); wy = top + 50 + r * 150
                    lit = (r + k + x0) % 3 == 0
                    src(c, C["win"] if lit else "#0A1222", 0.85 if lit else 1); c.rectangle(wx, wy, 60, 90); c.fill()
            # shop front / sign
            src(c, "#0A1222"); c.rectangle(x0 + 30, sy - 200, (x1 - x0) - 60, 200); c.fill()
            src(c, C["win"], 0.35 if name != "БАНК" else 0.15); c.rectangle(x0 + 40, sy - 190, (x1 - x0) - 80, 120); c.fill()
            if sc.get("xlabels", True):
                src(c, C["paper"]); c.rectangle(x0 + 30, sy - 250, (x1 - x0) - 60, 50); c.fill()
                label(c, name, (x0 + x1) / 2, sy - 210, 34, C["ink"] if name != "БАНК" else C["red"], HEADF, shadow=False)
        # bank columns
        for cx in (770, 1000):
            src(c, "#2C4170"); c.rectangle(cx - 16, 140, 32, sy - 340); c.fill()
        src(c, "#05090F"); c.rectangle(-400, sy - 6, W + 800, 12); c.fill()
        # earth
        src(c, "#2A1E16"); c.rectangle(-400, sy + 6, W + 800, H); c.fill()
        rnd = random.Random(7)
        for _ in range(140):
            src(c, "#3A2A1E", 0.9); c.arc(rnd.uniform(0, W), rnd.uniform(sy + 30, H), rnd.uniform(3, 10), 0, 6.3); c.fill()
        for k in range(4):
            src(c, "#20160F"); c.rectangle(-400, sy + 120 + k * 190, W + 800, 6); c.fill()
        # shop basement + shaft
        src(c, "#0B1220"); c.rectangle(40, sy + 10, 290, 150); c.fill()
        glow(c, 185, sy + 80, 120, C["warm"], 0.35)
        src(c, "#05080F"); c.rectangle(150, sy + 160, 90, 400); c.fill()
        # bank vault
        vx0, vx1, vy0, vy1 = 720, 1050, sy + 70, sy + 320
        src(c, "#4A556E"); c.rectangle(vx0 - 20, vy0 - 20, vx1 - vx0 + 40, vy1 - vy0 + 40); c.fill()
        src(c, "#101A2E"); c.rectangle(vx0, vy0, vx1 - vx0, vy1 - vy0); c.fill()
        hole = sc.get("hole")
        for r in range(3):
            for k in range(5):
                bx, by = vx0 + 16 + k * 62, vy0 + 20 + r * 72
                src(c, "#2A3B5E"); rrect(c, bx, by, 52, 58, 4); c.fill()
                src(c, "#7D93BC"); c.arc(bx + 40, by + 29, 5, 0, 6.3); c.fill()
        if hole:
            glow(c, (vx0 + vx1) / 2, (vy0 + vy1) / 2, 260, C["yel"], 0.35 + 0.1 * math.sin(t * 6))
        # tunnel
        ty0, ty1 = sy + 540, sy + 740
        x_start, x_end = 150, 880
        d0 = sc.get("dig_from", sc.get("dig", 1.0)); d1 = sc.get("dig", 1.0)
        d = d0 + (d1 - d0) * sm(min(1.0, t / 1.5))
        xe = x_start + (x_end - x_start) * d
        src(c, "#05080F"); c.rectangle(x_start, ty0, xe - x_start, ty1 - ty0); c.fill()
        c.set_line_width(6); src(c, "#6B4A2E")
        for xx in range(int(x_start) + 60, int(xe) - 10, 90):
            c.move_to(xx, ty0); c.line_to(xx, ty1); c.stroke()            # props of the tunnel
        src(c, "#6B4A2E"); c.rectangle(x_start, ty0, xe - x_start, 8); c.fill()
        if d < 0.999:
            glow(c, xe, (ty0 + ty1) / 2, 70, C["warm"], 0.5)
        if hole:
            src(c, "#05080F"); c.rectangle(830, vy1, 60, ty0 - vy1 + 4); c.fill()
            glow(c, 860, vy1 + 20, 90, C["yel"], 0.6)
        if sc.get("tlabel"):
            label(c, sc["tlabel"], (x_start + xe) / 2, ty1 + 80, 54, C["yel"], HEADF, stroke=6)


def bg_roof(ctx, t, cam, sc):
    """London rooftop at night: chimney stacks with pots, TV aerial, parapet; city lights far below."""
    with Layer(ctx, cam, 0.0) as c:
        sky(c, "#0A1330", "#1E2F55"); stars(c, t, 90, 1000); moon(c, 820, 330, 58)
    with Layer(ctx, cam, 0.25) as c:
        skyline(c, t, 31, 1480, 220, 560, C["far"], 0.22, 0.55)
    with Layer(ctx, cam, 0.5) as c:
        fog_band(c, t, 1420, 220, 0.12)
    with Layer(ctx, cam, 0.85) as c:
        src(c, "#0C1526"); c.rectangle(-400, 1560, W + 800, 600); c.fill()
        src(c, "#1A2740"); c.rectangle(-400, 1540, W + 800, 26); c.fill()
        for i in range(-2, 14):
            src(c, "#08101E"); c.rectangle(i * 90, 1590, 4, 400); c.fill()
        for (cx, h) in ((110, 360), (950, 300)):
            src(c, "#2A1E1A"); c.rectangle(cx - 70, 1560 - h, 140, h); c.fill()
            src(c, "#1A1210"); c.rectangle(cx - 80, 1560 - h, 160, 26); c.fill()
            for k in (-36, 0, 36):
                src(c, "#3A2A22"); c.rectangle(cx + k - 12, 1560 - h - 60, 24, 60); c.fill()
            for r in range(h // 40):
                src(c, "#1A1210"); c.rectangle(cx - 70, 1560 - h + 30 + r * 40, 140, 3); c.fill()
        c.set_line_width(6); src(c, "#3A4766")
        c.move_to(950, 1260); c.line_to(950, 1050); c.stroke()
        for k in range(4):
            c.move_to(900 - k * 6, 1080 + k * 30); c.line_to(1000 + k * 6, 1080 + k * 30); c.stroke()


def _waves(c, x, y, t, col, n=3, r0=60, dr=55, a0=-0.9, a1=0.9):
    c.set_line_width(9); c.set_line_cap(cairo.LINE_CAP_ROUND)
    for i in range(n):
        ph = (t * 1.2 + i / n) % 1
        src(c, col, 0.9 * (1 - ph))
        c.arc(x, y, r0 + dr * i + 40 * ph, a0, a1); c.stroke()
        c.arc(x, y, r0 + dr * i + 40 * ph, math.pi + a0, math.pi + a1); c.stroke()


def pr_radio(c, x, y, s, t, o):
    """1970s radio receiver: wooden case, glowing tuning dial with a moving needle, knobs, telescopic aerial, sound
    waves (o.waves = False to hide); y = bottom."""
    c.save(); c.translate(x, y); c.scale(s, s)
    glow(c, 0, -170, 420, C["warm"], 0.22)
    src(c, "#000000", 0.4); c.rectangle(-300, -10, 610, 20); c.fill()
    c.set_line_width(7); src(c, "#B9C5DB"); c.move_to(220, -330); c.line_to(330, -640); c.stroke()
    src(c, C["wood"]); rrect(c, -300, -340, 600, 340, 24); c.fill()
    src(c, "#2A1E14"); rrect(c, -280, -320, 560, 300, 18); c.fill()
    src(c, "#14100C")
    for i in range(7):
        c.rectangle(-250, -290 + i * 34, 200, 16); c.fill()
    src(c, "#3B2A10"); rrect(c, -20, -300, 280, 110, 10); c.fill()
    glow(c, 120, -245, 150, C["yel"], 0.45)
    src(c, "#FFE7A3"); rrect(c, -8, -288, 256, 86, 8); c.fill()
    src(c, C["ink"])
    for i in range(12):
        c.rectangle(6 + i * 20, -280, 3, 18 if i % 3 else 30); c.fill()
    nx = 120 + 100 * math.sin(t * 0.9 + o.get("ph", 0))
    src(c, C["red"]); c.rectangle(nx, -290, 5, 88); c.fill()
    for kx in (30, 200):
        src(c, "#0A0F1C"); c.arc(kx, -110, 42, 0, 6.3); c.fill(); src(c, "#5A6A8A"); c.arc(kx, -110, 30, 0, 6.3); c.fill()
        c.set_line_width(6); src(c, "#0A0F1C"); c.move_to(kx, -110); c.line_to(kx + 22 * math.sin(t + kx), -110 - 22 * math.cos(t + kx)); c.stroke()
    c.restore()
    if o.get("waves", True):
        c.save(); c.translate(x, y); c.scale(s, s)
        _waves(c, -150, -170, t, C["yel"] if not o.get("red") else C["red"], 3, 330, 60, -0.5, 0.5)
        c.restore()


def pr_walkie(c, x, y, s, t, o):
    """Handheld walkie-talkie: black body, long aerial, blinking red LED, speaker grille, radio waves; y = centre."""
    c.save(); c.translate(x, y); c.rotate(math.radians(o.get("r", -8))); c.scale(s, s)
    glow(c, 0, 0, 360, C["red"] if o.get("red", True) else C["cool"], 0.22)
    c.set_line_width(14); src(c, "#1A2236"); c.move_to(70, -200); c.line_to(70, -520); c.stroke()
    src(c, "#2A3550"); c.arc(70, -526, 14, 0, 6.3); c.fill()
    src(c, "#0E1424"); rrect(c, -110, -220, 220, 440, 30); c.fill()
    src(c, "#1C2640"); rrect(c, -90, -200, 180, 400, 22); c.fill()
    src(c, "#0A0F1C")
    for i in range(6):
        c.rectangle(-70, -150 + i * 28, 140, 12); c.fill()
    on = (t * 3) % 1 < 0.55
    src(c, C["red"] if on else "#4A1416"); c.arc(-50, -180, 12, 0, 6.3); c.fill()
    if on:
        glow(c, -50, -180, 40, C["red"], 0.8)
    src(c, "#2A3550"); rrect(c, -140, -60, 34, 120, 10); c.fill()
    c.restore()
    if o.get("waves", True):
        c.save(); c.translate(x, y); c.scale(s, s)
        _waves(c, 30, -420, t, "#FFFFFF", 3, 120, 60, -0.7, 0.7)
        c.restore()


def pr_tape(c, x, y, s, t, o):
    """Reel-to-reel tape recorder with two spinning reels and a red REC light; y = bottom."""
    c.save(); c.translate(x, y); c.scale(s, s)
    glow(c, 0, -230, 420, C["cool"], 0.18)
    src(c, "#000000", 0.4); c.rectangle(-330, -10, 670, 20); c.fill()
    src(c, "#3A4766"); rrect(c, -330, -470, 660, 470, 24); c.fill()
    src(c, "#1E2740"); rrect(c, -310, -450, 620, 300, 16); c.fill()
    for rx in (-160, 160):
        c.save(); c.translate(rx, -300); c.rotate(t * 3.2)
        src(c, "#0A0F1C"); c.arc(0, 0, 125, 0, 6.3); c.fill()
        src(c, "#4A3A2A"); c.arc(0, 0, 95 if rx < 0 else 70, 0, 6.3); c.fill()
        src(c, "#B9C5DB"); c.arc(0, 0, 28, 0, 6.3); c.fill()
        for k in range(3):
            a = k * 2.094
            src(c, "#0A0F1C"); c.arc(math.cos(a) * 55, math.sin(a) * 55, 18, 0, 6.3); c.fill()
        c.restore()
    c.set_line_width(4); src(c, "#4A3A2A"); c.move_to(-160, -205); c.line_to(0, -170); c.line_to(160, -230); c.stroke()
    for i in range(5):
        src(c, "#0A0F1C"); rrect(c, -250 + i * 80, -120, 60, 60, 8); c.fill()
    on = (t * 2) % 1 < 0.6
    src(c, C["red"] if on else "#4A1416"); c.arc(250, -90, 20, 0, 6.3); c.fill()
    if on:
        glow(c, 250, -90, 60, C["red"], 0.8)
    label(c, "REC", 250, -30, 30, "#FFFFFF", HEADF, shadow=False)
    c.restore()


PROPS.update(radio=pr_radio, walkie=pr_walkie, tape=pr_tape)
BGS.update(xsection=bg_xsection, roof=bg_roof)
GROUND.update(xsection=1440, roof=1560)


# ============================================================ crime17 2026-12-08 (Operation Mincemeat): sea, submarine,
# canister with dry ice, drowned officer with a briefcase chained to the wrist, photo, headstone, tank

def bg_sea(ctx, t, cam, sc):
    """Night sea off a southern coast: low hills with a few lights and a lighthouse beam far away, moonlit water with
    moving wave lines, wet sand beach in front (ground 1660). sc.beach = False -> open sea to the bottom."""
    with Layer(ctx, cam, 0.0) as c:
        sky(c, "#0A1330", "#24395F"); stars(c, t, 80, 800); moon(c, 300, 430, 60)
    with Layer(ctx, cam, 0.25) as c:
        c.move_to(-400, 1110)
        for x in range(-400, W + 450, 50):
            c.line_to(x, 1080 - 70 * math.sin(x * 0.004 + 1.3) - 30 * math.sin(x * 0.013))
        c.line_to(W + 400, 1130); c.line_to(-400, 1130); c.close_path(); src(c, "#111D36"); c.fill()
        for i, lx in enumerate((120, 260, 610, 690, 980)):
            glow(c, lx, 1095 + (i % 2) * 8, 14, C["win"], 0.8)
        lx, ly = 860, 980
        src(c, "#1B2742"); c.move_to(lx - 18, 1110); c.line_to(lx - 10, ly); c.line_to(lx + 10, ly); c.line_to(lx + 18, 1110); c.fill()
        a = t * 0.9
        g = cairo.RadialGradient(lx, ly - 8, 0, lx, ly - 8, 900)
        g.add_color_stop_rgba(0, *rgb(C["warm"], 0.35)); g.add_color_stop_rgba(1, *rgb(C["warm"], 0))
        c.set_source(g); c.move_to(lx, ly - 8)
        c.arc(lx, ly - 8, 900, a % (2 * math.pi) - 0.08, a % (2 * math.pi) + 0.08); c.close_path(); c.fill()
        glow(c, lx, ly - 8, 30, C["warm"], 0.9)
    with Layer(ctx, cam, 0.45) as c:
        g = cairo.LinearGradient(0, 1120, 0, 1700)
        g.add_color_stop_rgb(0, *hexc("#22385F")[:3]); g.add_color_stop_rgb(1, *hexc("#0A1426")[:3])
        c.set_source(g); c.rectangle(-400, 1120, W + 800, 900); c.fill()
        for i in range(24):
            y = 1135 + i * 15; ww = 40 + i * 7 + 20 * math.sin(t * 2 + i)
            src(c, C["moon"], max(0, 0.5 - i * 0.018)); c.rectangle(300 - ww / 2 + 12 * math.sin(t * 1.4 + i * 0.7), y, ww, 4); c.fill()
        for i in range(46):
            x = (i * 131 + t * (18 + i % 5 * 6)) % (W + 500) - 250; y = 1150 + (i * 47) % 560
            src(c, "#7FA0D6", 0.10 + 0.12 * (y - 1150) / 560); c.rectangle(x, y, 50 + (i % 4) * 20, 3); c.fill()
    if sc.get("beach", True):
        with Layer(ctx, cam, 0.85) as c:
            sw = 1620 + 12 * math.sin(t * 1.3)
            c.move_to(-400, sw)
            for x in range(-400, W + 450, 60):
                c.line_to(x, sw + 10 * math.sin(x * 0.012 + t))
            c.line_to(W + 400, H + 300); c.line_to(-400, H + 300); c.close_path()
            g = cairo.LinearGradient(0, 1610, 0, H); g.add_color_stop_rgb(0, *hexc("#3A3A44")[:3]); g.add_color_stop_rgb(1, *hexc("#121218")[:3])
            c.set_source(g); c.fill()
            c.set_line_width(5); src(c, "#E9F0FA", 0.55)
            c.move_to(-400, sw)
            for x in range(-400, W + 450, 60):
                c.line_to(x, sw + 10 * math.sin(x * 0.012 + t))
            c.stroke()


def pr_sub(c, x, y, s, t, o):
    """WWII submarine surfacing: long low hull, conning tower with periscope, water line and foam; y = water line."""
    c.save(); c.translate(x, y + 6 * math.sin(t * 1.2)); c.scale(s * o.get("dir", 1), s)
    src(c, "#05080F")
    c.move_to(-460, -10); c.curve_to(-420, -60, -300, -70, -200, -70); c.line_to(330, -70)
    c.curve_to(420, -70, 470, -40, 500, -10); c.line_to(-460, -10); c.close_path(); c.fill()
    c.move_to(-60, -70); c.line_to(-40, -200); c.line_to(120, -200); c.line_to(160, -70); c.close_path(); c.fill()
    c.rectangle(10, -330, 10, 130); c.fill(); c.rectangle(60, -290, 8, 90); c.fill()
    rrect(c, 120, -110, 90, 24, 8); c.fill()
    c.set_line_width(3); src(c, "#2A3A5A")
    c.move_to(-420, -50); c.line_to(480, -50); c.stroke()
    glow(c, 40, -170, 30, C["red"], 0.55 if (t * 1.4) % 1 < 0.5 else 0.15)
    src(c, "#E9F0FA", 0.5)
    for i in range(9):
        xx = -470 + i * 120 + 20 * math.sin(t * 3 + i)
        c.save(); c.translate(xx, -8); c.scale(1, 0.3); c.arc(0, 0, 34 + 10 * math.sin(t * 4 + i), 0, 6.3); c.restore(); c.fill()
    c.restore()


def pr_canister(c, x, y, s, t, o):
    """Tall steel canister (dry ice inside): bolted lid, frost, white cold vapour drifting off; y = bottom."""
    c.save(); c.translate(x, y); c.scale(s, s)
    glow(c, 0, -300, 380, C["cool"], 0.2)
    g = cairo.LinearGradient(-130, 0, 130, 0)
    for k, col in ((0, "#3A465E"), (0.35, "#AEB9CF"), (0.6, "#6F7D99"), (1, "#2A3349")):
        g.add_color_stop_rgb(k, *hexc(col)[:3])
    c.set_source(g); rrect(c, -130, -620, 260, 620, 30); c.fill()
    src(c, "#1E2638"); rrect(c, -150, -650, 300, 60, 14); c.fill()
    for bx in range(-120, 130, 40):
        src(c, "#AEB9CF"); c.arc(bx, -620, 7, 0, 6.3); c.fill()
    for yy in (-470, -250):
        src(c, "#1E2638"); c.rectangle(-130, yy, 260, 14); c.fill()
    src(c, "#E9F0FA", 0.35)
    for i in range(12):
        c.arc(-110 + (i * 37) % 220, -590 + (i * 53) % 560, 6 + i % 3 * 3, 0, 6.3); c.fill()
    if o.get("vapour", True):
        for i in range(7):
            ph = (t * 0.45 + i / 7) % 1
            xx = -90 + (i * 61) % 180 + 70 * ph * (1 if i % 2 else -1); yy = -660 - 260 * ph
            gg = cairo.RadialGradient(xx, yy, 0, xx, yy, 70 + 80 * ph)
            gg.add_color_stop_rgba(0, 1, 1, 1, 0.35 * (1 - ph)); gg.add_color_stop_rgba(1, 1, 1, 1, 0)
            c.set_source(gg); c.arc(xx, yy, 70 + 80 * ph, 0, 6.3); c.fill()
    if o.get("text"):
        label(c, o["text"], 0, -340, 40, C["red"], HEADF, shadow=False)
    c.restore()


def pr_body(c, x, y, s, t, o):
    """Faceless officer lying on his back in a trench coat with a life jacket, bobbing on the water (o.float) or lying
    on the sand; a briefcase on a chain at the wrist with a glinting chain; y = the line he lies on."""
    bob = 8 * math.sin(t * 1.6) if o.get("float") else 0
    c.save(); c.translate(x, y + bob); c.scale(s, s); c.rotate(math.radians(-90 + o.get("tilt", 3)))
    draw_person(c, 0, 300, 600, "stand", 0.0, 1, ("coat",), "man", rim=o.get("rim", "cool"))
    src(c, "#C8722A", 0.95); rrect(c, -48, 0, 96, 120, 22); c.fill()       # life jacket
    src(c, "#7A3F12"); c.rectangle(-48, 50, 96, 10); c.fill()
    c.restore()
    if o.get("case", True):
        bx, by = x + 40 * s, y + bob + 110 * s
        c.save(); c.set_line_width(5 * s); src(c, C["yel"], 0.95)
        for k in range(5):
            c.save(); c.translate(x - 10 * s + k * 12 * s, y + bob + 40 * s + k * 14 * s); c.scale(1, 0.6)
            c.arc(0, 0, 7 * s, 0, 6.3); c.restore(); c.stroke()
        glow(c, x + 10 * s, y + bob + 70 * s, 50 * s, C["yel"], 0.25 + 0.2 * max(0, math.sin(t * 5)))
        c.restore()
        PROPS["briefcase"](c, bx + 40 * s, by + 40 * s, s * 0.9, t, {})
    if o.get("float"):
        c.save(); src(c, "#E9F0FA", 0.4)
        for i in range(6):
            xx = x + (i - 2.5) * 90 * s + 10 * math.sin(t * 3 + i)
            c.save(); c.translate(xx, y + bob + 40 * s); c.scale(1, 0.25); c.arc(0, 0, 30 * s, 0, 6.3); c.restore(); c.fill()
        c.restore()


def pr_photo(c, x, y, s, t, o):
    """Small wartime photo with a white border: a faceless young woman's silhouette; o.text = caption under it."""
    c.save(); c.translate(x, y); c.rotate(math.radians(o.get("r", 5))); c.scale(s, s)
    src(c, "#000000", 0.35); c.rectangle(-150, -185, 310, 390); c.fill()
    src(c, "#EFE7D6"); c.rectangle(-160, -200, 320, 400); c.fill()
    g = cairo.LinearGradient(0, -170, 0, 120)
    g.add_color_stop_rgb(0, *hexc("#8C8476")[:3]); g.add_color_stop_rgb(1, *hexc("#3E3A33")[:3])
    c.set_source(g); c.rectangle(-135, -175, 270, 290); c.fill()
    draw_person(c, 0, 330, 470, "stand", 0.0, 1, (), "woman", col="#1E1B17", rim="none")
    src(c, "#EFE7D6"); c.rectangle(-160, 115, 320, 85); c.fill()
    if o.get("text"):
        label(c, o["text"], 0, 165, 34, C["ink"], HEADF, shadow=False)
    c.restore()


def pr_grave(c, x, y, s, t, o):
    """Stone headstone with an engraved name (o.text, «|» = line break) and a small cross; y = bottom."""
    c.save(); c.translate(x, y); c.scale(s, s)
    glow(c, 0, -260, 360, C["cool"], 0.15)
    src(c, "#000000", 0.4); c.save(); c.translate(0, 0); c.scale(1, 0.15); c.arc(0, 0, 260, 0, 6.3); c.restore(); c.fill()
    src(c, "#8F97A6"); c.move_to(-190, 0); c.line_to(-190, -420); c.curve_to(-190, -560, 190, -560, 190, -420); c.line_to(190, 0); c.close_path(); c.fill()
    src(c, "#6B7383"); c.rectangle(170, -440, 20, 440); c.fill()
    c.set_line_width(12); src(c, "#4A5262")
    c.move_to(0, -480); c.line_to(0, -380); c.stroke(); c.move_to(-36, -445); c.line_to(36, -445); c.stroke()
    lines = o.get("text", "").split("|") if o.get("text") else []
    for i, l in enumerate(lines):
        label(c, l, 0, -300 + i * 62, 44, "#2A303C", HEADF, shadow=False)
    c.restore()


def pr_tank(c, x, y, s, t, o):
    """Side silhouette of a WWII tank rolling (tracks animated); y = ground."""
    c.save(); c.translate(x, y); c.scale(s * o.get("dir", 1), s)
    src(c, o.get("col", "#05080F"))
    rrect(c, -260, -120, 520, 120, 50); c.fill()
    c.move_to(-230, -120); c.line_to(-190, -200); c.line_to(220, -200); c.line_to(250, -120); c.close_path(); c.fill()
    rrect(c, -110, -290, 220, 100, 24); c.fill()
    c.rectangle(100, -260, 300, 26); c.fill()
    src(c, "#2A3A5A")
    for i in range(7):
        c.arc(-200 + i * 66, -55, 30, 0, 6.3); c.fill()
    c.set_line_width(4); src(c, "#5B6B8A")
    off = (t * 120) % 30
    for i in range(20):
        xx = -250 + i * 30 - off
        if -255 < xx < 255:
            c.move_to(xx, -8); c.line_to(xx, 2); c.stroke()
    c.restore()


PROPS.update(sub=pr_sub, canister=pr_canister, body=pr_body, photo=pr_photo, grave=pr_grave, tank=pr_tank)
BGS.update(sea=bg_sea)
GROUND.update(sea=1660)


# ============================================================ crime21 2026-12-08 (Rudolf Abel): hollow nickel that splits
# open with a microfilm of digits, hollow pencil, shaving brush, U-2 spy plane, night bridge with a white line

def pr_nickel(c, x, y, s, t, o):
    """Silver 5-cent coin. o.open: it falls apart into two halves (pops open at o.at s, default 0.35) and a tiny strip
    of microfilm with rows of digits slides out; otherwise it spins slowly; y = centre."""
    c.save(); c.translate(x, y); c.scale(s, s)
    glow(c, 0, 0, 280, C["cool"], 0.18)
    at = o.get("at", 0.35)
    k = sm(p(t, at, at + 0.5)) if o.get("open") else 0.0

    def face(cx, cy, rot, inner):
        c.save(); c.translate(cx, cy); c.rotate(rot)
        src(c, "#5E6573"); c.arc(0, 10, 130, 0, 2 * math.pi); c.fill()
        g = cairo.RadialGradient(-50, -50, 10, 0, 0, 135)
        g.add_color_stop_rgb(0, *hexc("#F2F4F8")[:3]); g.add_color_stop_rgb(1, *hexc("#9AA2B1")[:3])
        c.set_source(g); c.arc(0, 0, 130, 0, 2 * math.pi); c.fill()
        c.set_line_width(7); src(c, "#7D8596"); c.arc(0, 0, 112, 0, 2 * math.pi); c.stroke()
        if inner:     # hollowed inside
            src(c, "#2B303B"); c.arc(0, 0, 96, 0, 2 * math.pi); c.fill()
            src(c, "#0F1218", 0.6); c.arc(8, 8, 90, 0, 2 * math.pi); c.fill()
        else:
            label(c, "5¢", 0, 30, 92, "#4A5160", HEADF, shadow=False)
            label(c, "FIVE CENTS", 0, 92, 24, "#5E6573", LABF, shadow=False)
        c.restore()

    if k <= 0.001:
        sx = max(0.2, abs(math.cos(t * 1.6))) if not o.get("still") else 1
        c.save(); c.scale(sx, 1); face(0, 0, 0, False); c.restore()
    else:
        if k > 0.25:      # microfilm strip with digits
            fk = sm(p(t, at + 0.25, at + 0.9))
            c.save(); c.translate(0, -40 - 140 * fk); c.rotate(-0.08)
            src(c, "#14161C"); c.rectangle(-170 * fk - 20, -38, 340 * fk + 40, 76); c.fill()
            for i in range(int(6 * fk) + 1):
                xx = -150 + i * 52
                if xx < 170 * fk:
                    src(c, "#C9D2E3", 0.85); c.rectangle(xx, -26, 44, 52); c.fill()
                    for r in range(4):
                        src(c, "#14161C"); c.rectangle(xx + 5, -20 + r * 12, 34, 4); c.fill()
            c.restore()
        face(-120 * k, 50 * k, -0.5 * k, True)
        face(120 * k, 70 * k, 0.6 * k, False)
    c.restore()


def pr_pencil(c, x, y, s, t, o):
    """Yellow pencil; o.open: the end comes off and a rolled microfilm slides out; y = centre."""
    c.save(); c.translate(x, y); c.rotate(math.radians(o.get("r", -12))); c.scale(s, s)
    k = sm(p(t, 0.3, 0.8)) if o.get("open") else 0
    src(c, "#E0A21E"); c.rectangle(-260, -26, 400, 52); c.fill()
    src(c, "#B8862B"); c.rectangle(-260, -26, 400, 10); c.fill()
    src(c, "#F1D3A0"); c.move_to(140, -26); c.line_to(220, 0); c.line_to(140, 26); c.close_path(); c.fill()
    src(c, "#222222"); c.move_to(196, -8); c.line_to(220, 0); c.line_to(196, 8); c.close_path(); c.fill()
    ox = -60 * k
    src(c, "#9AA2B1"); c.rectangle(-300 + ox, -28, 44, 56); c.fill()
    src(c, "#E77A8A"); rrect(c, -350 + ox, -26, 56, 52, 14); c.fill()
    if k > 0.1:
        src(c, "#14161C"); c.rectangle(-256 - 120 * k, -14, 120 * k, 28); c.fill()
        src(c, "#C9D2E3", 0.7)
        for i in range(int(5 * k)):
            c.rectangle(-250 - 120 * k + i * 24, -8, 16, 16); c.fill()
    c.restore()


def pr_brush(c, x, y, s, t, o):
    """Shaving brush standing on its handle; o.open: the handle unscrews and a microfilm roll glows inside; y = bottom."""
    c.save(); c.translate(x, y); c.scale(s, s)
    k = sm(p(t, 0.3, 0.8)) if o.get("open") else 0
    src(c, "#000000", 0.35); c.save(); c.scale(1, 0.2); c.arc(0, 0, 130, 0, 6.3); c.restore(); c.fill()
    g = cairo.LinearGradient(-90, 0, 90, 0)
    for kk, col in ((0, "#3A2A1C"), (0.4, "#8A6A4A"), (1, "#2A1E14")):
        g.add_color_stop_rgb(kk, *hexc(col)[:3])
    c.set_source(g); rrect(c, -90, -230, 180, 230, 30); c.fill()
    lift = 160 * k
    c.save(); c.translate(-40 * k, -lift); c.rotate(-0.2 * k)
    src(c, "#C9B48A"); rrect(c, -100, -270, 200, 50, 12); c.fill()
    src(c, "#EDE3CE")
    c.move_to(-95, -262); c.curve_to(-140, -420, -40, -520, 0, -520); c.curve_to(40, -520, 140, -420, 95, -262); c.close_path(); c.fill()
    src(c, "#BFB197", 0.6); c.set_line_width(3)
    for i in range(7):
        c.move_to(-60 + i * 20, -270); c.line_to(-40 + i * 13, -480); c.stroke()
    c.restore()
    if k > 0.2:
        glow(c, 0, -240, 110, C["yel"], 0.5 * k)
        src(c, "#14161C"); c.rectangle(-34, -250 - 90 * k, 68, 90 * k); c.fill()
        src(c, "#C9D2E3", 0.7)
        for i in range(int(3 * k)):
            c.rectangle(-24, -240 - 90 * k + 8 + i * 26, 48, 18); c.fill()
    c.restore()


def pr_u2(c, x, y, s, t, o):
    """Black high-altitude spy plane (very long straight glider wings, slim fuselage) seen from above-front;
    o.hit: a missile flash at the tail after 0.3 s and the plane tilts and trails smoke; y = centre."""
    hit = o.get("hit")
    k = sm(p(t, 0.3, 1.4)) if hit else 0
    c.save(); c.translate(x + (0 if hit else 30 * math.sin(t * 0.5)), y + 120 * k); c.rotate(0.35 * k)
    c.scale(s * o.get("dir", 1), s)
    glow(c, 0, 0, 520, C["cool"], 0.18)
    src(c, "#0B1222")
    c.move_to(-430, -6); c.line_to(430, -6); c.line_to(440, 6); c.line_to(-440, 6); c.close_path(); c.fill()   # wings
    rrect(c, -60, -24, 300, 40, 18); c.fill()
    c.move_to(240, -24); c.curve_to(300, -20, 320, -4, 300, 16); c.line_to(240, 16); c.close_path(); c.fill()
    c.move_to(-60, -14); c.line_to(-200, -6); c.line_to(-200, 4); c.line_to(-60, 16); c.close_path(); c.fill()
    c.move_to(-180, -6); c.line_to(-210, -80); c.line_to(-170, -80); c.line_to(-150, -6); c.close_path(); c.fill()   # tail fin
    c.rectangle(-240, -4, 90, 8); c.fill()
    c.set_line_width(4); src(c, C["cool"], 0.85)
    c.move_to(-430, -7); c.line_to(430, -7); c.stroke()
    c.move_to(-60, -25); c.line_to(240, -25); c.curve_to(300, -21, 320, -5, 300, 16); c.stroke()
    c.move_to(-180, -7); c.line_to(-210, -80); c.line_to(-170, -80); c.line_to(-150, -7); c.stroke()
    src(c, "#2A3A5A"); rrect(c, 200, -22, 46, 14, 6); c.fill()
    glow(c, 430, 0, 14, C["red"], 0.9 if (t * 1.3) % 1 < 0.2 else 0.2)
    c.restore()
    if hit and t > 0.3:
        fx_ = x - 200 * s * o.get("dir", 1); fy = y
        f = max(0.0, 1 - (t - 0.3) / 0.7)
        glow(c, fx_, fy + 120 * k, 260 * s * (0.4 + f), C["ora"], 0.9 * f + 0.15)
        c.save(); src(c, "#C8CCD6", 0.35)
        for i in range(10):
            ph = i / 10
            c.arc(fx_ - 60 * i * s * o.get("dir", 1), fy + 120 * k - 30 * i * s, (20 + 8 * i) * s, 0, 6.3); c.fill()
        c.restore()


def bg_bridge(ctx, t, cam, sc):
    """Night steel truss bridge over dark water seen along the roadway: arches converging to a vanishing point, lamps,
    fog, and a white line painted across the middle of the road (ground 1660)."""
    vx, vy = W / 2, 1060
    with Layer(ctx, cam, 0.0) as c:
        sky(c, "#0A1330", "#22365C"); stars(c, t, 60, 700); moon(c, 820, 380, 54)
    with Layer(ctx, cam, 0.2) as c:
        src(c, "#111D36"); c.rectangle(-400, vy - 30, W + 800, 60); c.fill()
        for i, lx in enumerate((80, 200, 880, 1000)):
            glow(c, lx, vy - 10, 12, C["win"], 0.7)
    with Layer(ctx, cam, 0.6) as c:
        g = cairo.LinearGradient(0, vy, 0, H)
        g.add_color_stop_rgb(0, *hexc("#1A2238")[:3]); g.add_color_stop_rgb(1, *hexc("#0B0F1A")[:3])
        c.set_source(g); c.move_to(vx - 30, vy); c.line_to(vx + 30, vy); c.line_to(W + 500, H + 300); c.line_to(-500, H + 300)
        c.close_path(); c.fill()
        # white line across the road in the middle of the bridge
        wl = 1330
        hw = 30 + (W + 500 - 30) * (wl - vy) / (H + 300 - vy)
        src(c, "#F3F6FB", 0.92); c.move_to(vx - hw, wl - 8); c.line_to(vx + hw, wl - 8); c.line_to(vx + hw * 1.04, wl + 10)
        c.line_to(vx - hw * 1.04, wl + 10); c.close_path(); c.fill()
        # trusses on both sides
        c.set_line_width(14); src(c, "#4E6491")
        for side in (-1, 1):
            for i in range(8):
                f = (i / 7.0) ** 1.6
                bx = vx + side * (40 + 700 * f); top = vy - 40 - 900 * f; bot = vy + 20 + 700 * f
                c.set_line_width(3 + 16 * f)
                c.move_to(bx, bot); c.line_to(bx, top); c.stroke()
                if i < 7:
                    f2 = ((i + 1) / 7.0) ** 1.6
                    bx2 = vx + side * (40 + 700 * f2); top2 = vy - 40 - 900 * f2; bot2 = vy + 20 + 700 * f2
                    c.move_to(bx, top); c.line_to(bx2, top2); c.stroke()
                    c.move_to(bx, bot); c.line_to(bx2, top2); c.stroke()
                    c.move_to(bx, (top + bot) / 2); c.line_to(bx2, (top2 + bot2) / 2); c.stroke()
                if i in (2, 4, 6):
                    glow(c, bx - side * 10, top + 40 * f, 30 + 50 * f, C["warm"], 0.7)
        fog_band(c, t, vy + 60, 220, 0.10)


PROPS.update(nickel=pr_nickel, pencil=pr_pencil, brush=pr_brush, u2=pr_u2)
BGS.update(bridge=bg_bridge)
GROUND.update(bridge=1660)


# ============================================================ crime17 2026-12-09 (George Blake's escape, 1966): rope ladder
# with knitting-needle rungs, barred gothic prison window, 1960s camper van with a hidden compartment, prison wall outside

def pr_ladder(c, x, y, s, t, o):
    """Rope ladder whose rungs are thin knitting needles (with round knobs), hanging and swinging from a hook at (x, y);
    o.n rungs (default 9); o.drop: it unrolls downward over the first 0.7 s (thrown over a wall)."""
    c.save(); c.translate(x, y); c.scale(s, s)
    n = o.get("n", 9); step = 92
    k = sm(p(t, o.get("at", 0.0), 0.7)) if o.get("drop") else 1.0
    L = n * step * k + 20
    sw = 0.05 * math.sin(t * 1.7)
    c.rotate(sw)
    # hook over the top
    c.set_line_width(12); src(c, "#7E8798"); c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.arc(0, -10, 40, math.pi, 2 * math.pi); c.stroke()
    for side in (-90, 90):
        c.set_line_width(11); src(c, "#C9A56B")
        c.move_to(side * 0.5, 0); c.curve_to(side, L * 0.3, side * 1.02, L * 0.6, side + 6 * math.sin(t * 2), L); c.stroke()
        c.set_line_width(3); src(c, "#8C6C3E", 0.8)
        for i in range(int(L / 18)):
            yy = i * 18
            c.move_to(side - 5, yy); c.line_to(side + 5, yy + 10); c.stroke()
    for i in range(n):
        yy = 60 + i * step
        if yy > L - 10:
            break
        c.set_line_width(9); src(c, "#B8C4D9"); c.move_to(-112, yy); c.line_to(112, yy); c.stroke()
        c.set_line_width(3); src(c, "#FFFFFF", 0.7); c.move_to(-100, yy - 3); c.line_to(100, yy - 3); c.stroke()
        src(c, C["red"]); c.arc(-118, yy, 13, 0, 6.3); c.fill()
        src(c, "#8E9AB0"); c.move_to(112, yy - 5); c.line_to(132, yy); c.line_to(112, yy + 5); c.close_path(); c.fill()
    c.restore()


def pr_window(c, x, y, s, t, o):
    """Tall gothic prison window with iron bars and a lit corridor glow behind; o.gap: two bars bent apart into a narrow
    gap; o.broken: glass shards fly out at o.at (default 0.2); y = centre."""
    c.save(); c.translate(x, y); c.scale(s, s)
    glow(c, 0, 0, 420, C["warm"], 0.25)
    src(c, "#2A3550"); c.move_to(-200, 330); c.line_to(-200, -150); c.curve_to(-200, -330, 200, -330, 200, -150)
    c.line_to(200, 330); c.close_path(); c.fill()
    g = cairo.LinearGradient(0, -300, 0, 300)
    g.add_color_stop_rgb(0, *hexc("#FFD98A")[:3]); g.add_color_stop_rgb(1, *hexc("#C8802A")[:3])
    c.set_source(g); c.move_to(-160, 300); c.line_to(-160, -140); c.curve_to(-160, -290, 160, -290, 160, -140)
    c.line_to(160, 300); c.close_path(); c.fill()
    c.set_line_width(5); src(c, "#7A5A2A", 0.6)
    for yy in (-100, 20, 140, 260):
        c.move_to(-160, yy); c.line_to(160, yy); c.stroke()
    gap = o.get("gap"); bend = sm(p(t, 0.1, 0.6)) if gap else 0
    c.set_line_width(20); c.set_line_cap(cairo.LINE_CAP_ROUND); src(c, "#11151F")
    for i, bx in enumerate((-110, -40, 40, 110)):
        if gap and i in (1, 2):
            d = (-1 if i == 1 else 1) * 50 * bend
            c.move_to(bx, -250); c.curve_to(bx + d, -60, bx + d, 120, bx, 300); c.stroke()
        else:
            c.move_to(bx, -250); c.line_to(bx, 300); c.stroke()
    c.set_line_width(16); c.move_to(-160, 80); c.line_to(-70, 80); c.move_to(70, 80); c.line_to(160, 80); c.stroke()
    if o.get("broken"):
        k = p(t, o.get("at", 0.2), 0.8)
        if k > 0:
            rnd = random.Random(7)
            for _ in range(16):
                ang = rnd.uniform(0, 6.3); dist = rnd.uniform(80, 380) * k
                sx, sy = math.cos(ang) * dist, math.sin(ang) * dist + 300 * k * k
                c.save(); c.translate(sx, sy); c.rotate(ang + t * 5)
                src(c, "#DDEBFF", 0.85 * (1 - k * 0.6)); c.move_to(0, -18); c.line_to(14, 10); c.line_to(-12, 14)
                c.close_path(); c.fill(); c.restore()
    c.restore()


def pr_van(c, x, y, s, t, o):
    """1960s camper van, side view, two-tone; y = ground, o.dir; o.xray: the side becomes see-through, showing a man
    lying in a hidden compartment under the floor at the back (red glow) and a family (two adults, two small children)
    in the seats; o.drive: wheels spin and the body bobs."""
    c.save(); c.translate(x, y); c.scale(s * o.get("dir", 1), s)
    bob = 3 * math.sin(t * 14) if o.get("drive", True) else 0
    src(c, "#000000", 0.45); c.save(); c.scale(1, 0.12); c.arc(0, 0, 420, 0, 6.3); c.restore(); c.fill()
    c.translate(0, bob)
    xr = o.get("xray")
    # body
    lower = "#C9563A"; upper = "#EDE6D6"
    src(c, lower); rrect(c, -380, -250, 760, 190, 30); c.fill()
    src(c, upper); rrect(c, -380, -470, 760, 240, 50); c.fill()
    src(c, "#B8B0A0"); c.rectangle(-380, -255, 760, 12); c.fill()
    # V front (right side = front)
    src(c, "#F6F0E2"); c.move_to(300, -470); c.line_to(380, -380); c.line_to(380, -240); c.line_to(300, -240); c.close_path(); c.fill()
    if xr:
        src(c, "#0B1426", 0.92); rrect(c, -350, -440, 640, 360, 24); c.fill()
        # seats + family
        for sx_, h_ in ((180, 1.0), (60, 1.0), (-80, 0.62), (-170, 0.58)):
            src(c, "#2B3B60"); rrect(c, sx_ - 40, -270, 90, 100, 10); c.fill()
            src(c, "#03060C"); c.arc(sx_, -370 + (1 - h_) * 120, 30 * h_ + 6, 0, 6.3); c.fill()
            rrect(c, sx_ - 28 * h_ - 6, -342 + (1 - h_) * 120, 56 * h_ + 12, 100 * h_, 18); c.fill()
        src(c, "#5C6E92"); c.rectangle(-350, -168, 640, 10); c.fill()   # floor
        # hidden compartment under the floor
        pulse = 0.6 + 0.4 * math.sin(t * 4)
        glow(c, -60, -110, 380, C["red"], 0.35 * pulse)
        src(c, C["red"], 0.45 * pulse); rrect(c, -345, -155, 600, 92, 10); c.fill()
        c.set_line_width(6); src(c, C["red"]); c.set_dash([20, 10]); rrect(c, -345, -155, 600, 92, 10); c.stroke(); c.set_dash([])
        src(c, "#03060C"); c.arc(200, -112, 30, 0, 6.3); c.fill()
        rrect(c, -310, -136, 490, 52, 24); c.fill()
    else:
        for wx in (-300, -150, 0, 150):
            src(c, "#1F3159"); rrect(c, wx, -440, 120, 110, 14); c.fill()
            src(c, "#FFCF6B", 0.35); rrect(c, wx + 8, -432, 40, 94, 10); c.fill()
        src(c, "#9DB2D8"); c.move_to(300, -440); c.line_to(365, -380); c.line_to(300, -330); c.close_path(); c.fill()
        src(c, "#A9443A"); c.rectangle(-100, -230, 6, 160); c.fill()
    # headlight + bumper
    glow(c, 378, -150, 50, "#FFF3C4", 0.9); src(c, "#9AA2B1"); c.rectangle(-390, -80, 790, 20); c.fill()
    for wx in (-250, 250):
        src(c, "#050608"); c.arc(wx, -40, 72, 0, 6.3); c.fill(); src(c, "#C9CED8"); c.arc(wx, -40, 30, 0, 6.3); c.fill()
        a = -t * 9 if o.get("drive", True) else 0
        c.set_line_width(6); src(c, "#50586A")
        for i in range(3):
            aa = a + i * 2.1
            c.move_to(wx, -40); c.line_to(wx + math.cos(aa) * 28, -40 + math.sin(aa) * 28); c.stroke()
    c.restore()


def bg_wall(ctx, t, cam, sc):
    """Outside a Victorian prison at night: a towering brick wall (top at y≈560) across the right two-thirds, a narrow
    street with a lamp and a parked-car glow on the left (ground 1660)."""
    with Layer(ctx, cam, 0.0) as c:
        sky(c, "#060C1E", "#1A2A4C"); stars(c, t, 60, 600); moon(c, 180, 330, 48)
    with Layer(ctx, cam, 0.3) as c:
        skyline(c, t, 41, 1150, 120, 340, "#0D1830", win_p=0.18)
    with Layer(ctx, cam, 0.6) as c:
        wx = 300; top = 560
        src(c, "#3A2A26"); c.rectangle(wx, top, W + 500, 1660 - top); c.fill()
        rnd = random.Random(11)
        for r, yy in enumerate(range(top, 1660, 46)):
            off = 0 if r % 2 else 50
            for xx in range(wx - 100 + off, W + 400, 100):
                c.set_source_rgb(*mix("#5C4036", "#33241F", rnd.random())); c.rectangle(xx + 3, yy + 3, 94, 40); c.fill()
        src(c, "#1C1412"); c.rectangle(wx, top - 30, W + 500, 40); c.fill()
        src(c, "#000000", 0.35); c.rectangle(wx, top, 40, 1660 - top); c.fill()
        g = cairo.LinearGradient(wx, 0, wx + 700, 0)
        g.add_color_stop_rgba(0, *rgb("#000000", 0)); g.add_color_stop_rgba(1, *rgb("#000000", 0.45))
        c.set_source(g); c.rectangle(wx, top, W + 500, 1660 - top); c.fill()
        lamp_post(c, 150, 1660, t, 820)
    with Layer(ctx, cam, 0.9) as c:
        ground(c, 1660, "#05090F", "#141C2C")
        src(c, "#9FB6DA", 0.08); c.rectangle(-400, 1672, W + 800, 30); c.fill()


PROPS.update(ladder=pr_ladder, window=pr_window, van=pr_van)
BGS.update(wall=bg_wall)
GROUND.update(wall=1660)


# ============================================================ crime21 2026-12-09 (Mata Hari, agent H-21, 1916–1917): Paris night
# with the Eiffel Tower radio station, a belle-époque stage with curtains and a spotlight, a military courtroom, a telegram

def _eiffel(c, x, base, h, t, waves=True):
    """Eiffel Tower silhouette (lattice, arches, platforms) with a blinking aerial light and radio waves from the top."""
    w = h * 0.36
    top = base - h
    def side(sg):
        c.move_to(x + sg * w / 2, base)
        c.curve_to(x + sg * w * 0.30, base - h * 0.25, x + sg * w * 0.12, base - h * 0.55, x + sg * w * 0.035, top + h * 0.08)
    src(c, "#0B1328")
    c.move_to(x - w / 2, base); side(-1); c.line_to(x, top); c.line_to(x + w * 0.035, top + h * 0.08)
    c.curve_to(x + w * 0.12, base - h * 0.55, x + w * 0.30, base - h * 0.25, x + w / 2, base); c.close_path(); c.fill()
    # arch cut-out
    src(c, "#1B2C4E"); c.move_to(x - w * 0.36, base); c.curve_to(x - w * 0.25, base - h * 0.17, x + w * 0.25, base - h * 0.17, x + w * 0.36, base)
    c.close_path(); c.fill()
    # lattice
    c.set_line_width(2.5); src(c, C["warm"], 0.35)
    for i in range(18):
        f0 = i / 18; f1 = (i + 1) / 18
        def wd(f):
            return (w / 2) * (1 - f) ** 2.2 + w * 0.03
        y0 = base - h * f0 * 0.92; y1 = base - h * f1 * 0.92
        c.move_to(x - wd(f0), y0); c.line_to(x + wd(f1), y1); c.stroke()
        c.move_to(x + wd(f0), y0); c.line_to(x - wd(f1), y1); c.stroke()
    # outline glow + platforms
    c.set_line_width(4); src(c, C["warm"], 0.75)
    c.move_to(x - w / 2, base); side(-1); c.stroke(); c.move_to(x + w / 2, base); side(1); c.stroke()
    c.move_to(x - w * 0.035, top + h * 0.08); c.line_to(x, top); c.line_to(x + w * 0.035, top + h * 0.08); c.stroke()
    for f, ww in ((0.22, 0.30), (0.45, 0.17), (0.86, 0.06)):
        yy = base - h * f
        src(c, "#0B1328"); c.rectangle(x - w * ww - 10, yy - 10, 2 * w * ww + 20, 20); c.fill()
        src(c, C["warm"], 0.8); c.rectangle(x - w * ww - 10, yy - 10, 2 * w * ww + 20, 4); c.fill()
    c.set_line_width(5); src(c, "#B9C5DB"); c.move_to(x, top); c.line_to(x, top - 90); c.stroke()
    glow(c, x, top - 92, 26, C["red"], 0.95 if (t * 1.4) % 1 < 0.35 else 0.25)
    if waves:
        _waves(c, x, top - 92, t, C["yel"], 4, 60, 70, -0.8, 0.8)


def bg_paris(ctx, t, cam, sc):
    """Paris at night: the Eiffel Tower (radio station) on the right with radio waves from the top (sc.waves = False to
    hide), mansard roofs and chimneys, gas lamp (ground 1660)."""
    with Layer(ctx, cam, 0.0) as c:
        sky(c, "#081026", "#1F3157"); stars(c, t, 80, 800); moon(c, 220, 330, 56)
    with Layer(ctx, cam, 0.2) as c:
        _eiffel(c, sc.get("tx", 0.66) * W, 1500, 1180, t, sc.get("waves", True))
    with Layer(ctx, cam, 0.5) as c:
        fog_band(c, t, 1380, 240, 0.12)
        rnd = random.Random(5); x = -200
        while x < W + 300:
            bw = rnd.randint(150, 260); bh = rnd.randint(160, 330); base = 1660
            src(c, "#0A1222"); c.rectangle(x, base - bh, bw, bh); c.fill()
            c.move_to(x - 10, base - bh); c.line_to(x + 30, base - bh - 70); c.line_to(x + bw - 30, base - bh - 70)
            c.line_to(x + bw + 10, base - bh); c.close_path(); c.fill()
            src(c, "#0A1222"); c.rectangle(x + bw * 0.7, base - bh - 110, 26, 60); c.fill()
            for wy in range(base - bh + 30, base - 40, 70):
                for wx in range(x + 22, x + bw - 40, 56):
                    if rnd.random() < 0.3:
                        src(c, C["win"], 0.8); c.rectangle(wx, wy, 26, 38); c.fill()
            x += bw + rnd.randint(0, 20)
    with Layer(ctx, cam, 0.85) as c:
        ground(c, 1660, C["near"]); lamp_post(c, 150, 1660, t)


def bg_stage(ctx, t, cam, sc):
    """Belle-époque stage: heavy red curtains with gold fringe, footlights, a warm spotlight cone in the middle, dark
    audience heads at the bottom (ground 1500)."""
    with Layer(ctx, cam, 0.0) as c:
        src(c, "#120A10"); c.rectangle(-400, -400, W + 800, H + 800); c.fill()
        g = cairo.LinearGradient(0, 300, 0, 1500)
        g.add_color_stop_rgb(0, *hexc("#2A1420")[:3]); g.add_color_stop_rgb(1, *hexc("#4A2430")[:3])
        c.set_source(g); c.rectangle(-400, 300, W + 800, 1200); c.fill()
    with Layer(ctx, cam, 0.3) as c:
        sw = 10 * math.sin(t * 0.8)
        for side in (-1, 1):
            x0 = -300 if side < 0 else W + 300
            x1 = 250 + sw if side < 0 else W - 250 - sw
            src(c, "#7A0F1E"); c.move_to(x0, 150); c.line_to(x1, 150); c.curve_to(x1 - side * 40, 800, x1 + side * 60, 1200, x1 - side * 30, 1520)
            c.line_to(x0, 1520); c.close_path(); c.fill()
            c.set_line_width(6); src(c, "#4A0812", 0.8)
            for i in range(1, 6):
                xx = x0 + (x1 - x0) * i / 6
                c.move_to(xx, 150); c.curve_to(xx + 20, 600, xx - 20, 1000, xx, 1520); c.stroke()
        src(c, "#8E1426"); c.rectangle(-400, 80, W + 800, 170); c.fill()
        src(c, C["yel"], 0.85)
        for xx in range(-380, W + 400, 40):
            c.move_to(xx, 250); c.line_to(xx + 20, 290); c.line_to(xx + 40, 250); c.close_path(); c.fill()
        g = cairo.LinearGradient(540, 250, 540, 1520)
        g.add_color_stop_rgba(0, *rgb("#FFE7A3", 0.45)); g.add_color_stop_rgba(1, *rgb("#FFB547", 0.12))
        c.set_source(g); c.move_to(470, 250); c.line_to(610, 250); c.line_to(860, 1520); c.line_to(220, 1520); c.close_path(); c.fill()
    with Layer(ctx, cam, 0.85) as c:
        src(c, "#2A1810"); c.rectangle(-400, 1500, W + 800, 140); c.fill()
        src(c, "#5A3A20"); c.rectangle(-400, 1500, W + 800, 10); c.fill()
        for xx in range(60, W, 120):
            glow(c, xx, 1520, 40, C["warm"], 0.8)
        src(c, "#05030A")
        for i, xx in enumerate(range(-40, W + 80, 105)):
            yy = 1760 + 20 * (i % 2)
            c.arc(xx, yy, 48, 0, 6.3); c.fill(); rrect(c, xx - 70, yy + 30, 140, 200, 50); c.fill()


def bg_court(ctx, t, cam, sc):
    """Military courtroom, 1917: panelled wall, tall window, a long tribunal bench on a raised platform with seated
    officers in peaked caps (silhouettes), hanging lamps (ground 1660)."""
    with Layer(ctx, cam, 0.0) as c:
        g = cairo.LinearGradient(0, 0, 0, 1660)
        g.add_color_stop_rgb(0, *hexc("#141E36")[:3]); g.add_color_stop_rgb(1, *hexc("#24324F")[:3])
        c.set_source(g); c.rectangle(-400, -400, W + 800, 2100); c.fill()
        src(c, "#1A2440")
        for xx in range(-300, W + 300, 220):
            rrect(c, xx + 20, 700, 180, 380, 10); c.fill()
        src(c, "#0D1528"); c.move_to(390, 640); c.line_to(390, 260); c.curve_to(390, 150, 690, 150, 690, 260); c.line_to(690, 640)
        c.close_path(); c.fill()
        src(c, "#3A5078", 0.6); c.move_to(410, 620); c.line_to(410, 270); c.curve_to(410, 180, 670, 180, 670, 270); c.line_to(670, 620)
        c.close_path(); c.fill()
        c.set_line_width(10); src(c, "#0D1528"); c.move_to(540, 180); c.line_to(540, 620); c.move_to(410, 400); c.line_to(670, 400); c.stroke()
    with Layer(ctx, cam, 0.5) as c:
        for lx in (230, 850):
            c.set_line_width(4); src(c, "#0A0F1C"); c.move_to(lx, -100); c.line_to(lx, 330); c.stroke()
            src(c, "#0A0F1C"); c.move_to(lx - 60, 380); c.line_to(lx + 60, 380); c.line_to(lx + 30, 330); c.line_to(lx - 30, 330); c.close_path(); c.fill()
            glow(c, lx, 400, 160, C["warm"], 0.55)
        # bench + judges
        for i, jx in enumerate((300, 540, 780)):
            draw_person(c, jx, 1180, 520, "sit", t, 1 if i < 2 else -1, ("peak",), "man", rim="cool")
        src(c, "#2B1C12"); c.rectangle(-100, 1080, W + 200, 280); c.fill()
        src(c, "#4A3220"); c.rectangle(-100, 1080, W + 200, 22); c.fill()
        src(c, "#1A110A")
        for xx in range(20, W, 180):
            rrect(c, xx, 1130, 140, 190, 8); c.fill()
    with Layer(ctx, cam, 0.85) as c:
        ground(c, 1660, "#0A0F1A", "#1A2238")


def pr_telegram(c, x, y, s, t, o):
    """Yellowed telegram/decoded message form with typed lines; o.text = highlighted code word (red box, pops in at
    o.at, default 0.4); y = centre."""
    c.save(); c.translate(x, y); c.rotate(math.radians(o.get("r", -4))); c.scale(s, s)
    src(c, "#000000", 0.4); c.rectangle(-300, -200, 620, 430); c.fill()
    src(c, "#EADFC2"); c.rectangle(-310, -215, 620, 430); c.fill()
    src(c, "#C9B98F"); c.rectangle(-310, -215, 620, 60); c.fill()
    label(c, o.get("head", "TELEGRAMM"), 0, -185, 34, C["ink"], HEADF, shadow=False)
    rnd = random.Random(3)
    src(c, "#3A3A44", 0.75)
    for i in range(7):
        xx = -270
        while xx < 250:
            ww = rnd.randint(30, 90)
            c.rectangle(xx, -120 + i * 44, ww, 14); c.fill(); xx += ww + 18
    k = sm(p(t, o.get("at", 0.4), 0.3))
    if o.get("text") and k > 0:
        c.save(); c.translate(40, 30); c.scale(0.6 + 0.4 * k, 0.6 + 0.4 * k)
        src(c, "#EADFC2"); rrect(c, -120, -42, 240, 84, 6); c.fill()
        label(c, o["text"], 0, 0, 64, C["red"], HEADF, shadow=False)
        c.set_line_width(7); src(c, C["red"], k); rrect(c, -124, -46, 248, 92, 8); c.stroke()
        c.restore()
    c.restore()


PROPS.update(telegram=pr_telegram)
BGS.update(paris=bg_paris, stage=bg_stage, court=bg_court)
GROUND.update(paris=1660, stage=1500, court=1660)


# ============================================================ crime17 2026-12-10 (Robert Hanssen, FBI mole, 1985–2001): night
# park with a small wooden footbridge over a creek (dead-drop site), black plastic garbage bag, a pile of diamonds

def bg_park(ctx, t, cam, sc):
    """Suburban park at night: bare trees, a creek in a hollow and a small wooden footbridge across the middle
    (deck at y≈1330, dark gap underneath), a dirt path in front (ground 1660)."""
    with Layer(ctx, cam, 0.0) as c:
        sky(c, "#060E22", "#1A2D52"); stars(c, t, 70, 700); moon(c, 860, 930, 46)
    with Layer(ctx, cam, 0.2) as c:
        treeline(c, 21, 1180, 220, 380, "#16284A", (30, 60))
        fog_band(c, t, 1180, 220, 0.14)
    with Layer(ctx, cam, 0.5) as c:
        treeline(c, 22, 1300, 360, 560, "#0E1B34", (50, 110))
        # creek hollow
        src(c, "#0A1222"); c.move_to(-400, 1300); c.curve_to(200, 1300, 260, 1470, W / 2, 1470)
        c.curve_to(W - 260, 1470, W - 200, 1300, W + 400, 1300); c.line_to(W + 400, 1700); c.line_to(-400, 1700); c.close_path(); c.fill()
        g = cairo.LinearGradient(0, 1420, 0, 1500)
        g.add_color_stop_rgba(0, *rgb("#3B5A8C", 0.55)); g.add_color_stop_rgba(1, *rgb("#0A1222", 0.0))
        c.set_source(g); c.rectangle(-400, 1420, W + 800, 80); c.fill()
        for i in range(6):
            xx = (i * 190 + t * 40) % (W + 200) - 100
            src(c, C["moon"], 0.25); c.rectangle(xx, 1440 + (i % 3) * 12, 60, 3); c.fill()
        # footbridge
        bx0, bx1, deck = 170, W - 170, 1330
        src(c, "#000000", 0.55); c.rectangle(bx0 + 40, deck + 30, bx1 - bx0 - 80, 120); c.fill()   # dark gap underneath
        src(c, "#4A3524"); c.rectangle(bx0, deck, bx1 - bx0, 34); c.fill()
        src(c, "#2C1F15"); c.rectangle(bx0, deck + 34, bx1 - bx0, 12); c.fill()
        for xx in range(bx0, bx1, 46):
            src(c, "#5C4330", 0.8); c.rectangle(xx, deck + 2, 3, 30); c.fill()
        for xx in (bx0 + 10, bx0 + 260, W / 2 - 6, bx1 - 270, bx1 - 22):
            src(c, "#3A2A1C"); c.rectangle(xx, deck - 120, 16, 120); c.fill()
            src(c, "#2C1F15"); c.rectangle(xx + 2, deck + 46, 12, 130); c.fill()
        src(c, "#5C4330"); c.rectangle(bx0, deck - 124, bx1 - bx0, 14); c.fill()
        src(c, "#4A3524"); c.rectangle(bx0, deck - 66, bx1 - bx0, 9); c.fill()
        src(c, C["warm"], 0.25); c.rectangle(bx0, deck - 124, bx1 - bx0, 3); c.fill()
        fog_band(c, t * 1.3, 1440, 160, 0.12)
    with Layer(ctx, cam, 0.9) as c:
        ground(c, 1660, "#04070F", "#121A2A")
        src(c, "#2A2A2E", 0.5); c.move_to(W / 2 - 120, 1660); c.line_to(W / 2 + 120, 1660); c.line_to(W / 2 + 330, H + 50)
        c.line_to(W / 2 - 330, H + 50); c.close_path(); c.fill()


def pr_trashbag(c, x, y, s, t, o):
    """Black plastic garbage bag tied at the top, shiny highlights; o.small: a flat folded package instead; y = bottom."""
    c.save(); c.translate(x, y); c.scale(s, s)
    glow(c, 0, -130, 260, C["cool"], 0.14)
    src(c, "#000000", 0.45); c.save(); c.scale(1, 0.18); c.arc(0, 0, 200, 0, 6.3); c.fill(); c.restore()
    if o.get("small"):
        glow(c, 0, -60, 300, C["cool"], 0.3)
        src(c, "#262A34"); rrect(c, -190, -120, 380, 120, 26); c.fill()
        c.set_line_width(6); src(c, "#86B6FF", 0.7); rrect(c, -190, -120, 380, 120, 26); c.stroke()
        c.set_line_width(4); src(c, "#3A4050"); c.move_to(-170, -100); c.curve_to(-60, -80, 60, -110, 170, -90); c.stroke()
        src(c, "#9FB6DA", 0.35); c.move_to(-150, -95); c.curve_to(-100, -110, -40, -108, 0, -104); c.set_line_width(6); c.stroke()
        src(c, "#2A2E38"); c.rectangle(-40, -125, 80, 128); c.fill()                   # tape band
    else:
        src(c, "#121419"); c.move_to(-40, -300); c.curve_to(-190, -250, -230, -40, -150, 0); c.line_to(150, 0)
        c.curve_to(230, -40, 190, -250, 40, -300); c.close_path(); c.fill()
        src(c, "#121419"); c.move_to(-40, -300); c.line_to(-70, -370); c.line_to(-10, -330); c.line_to(10, -380)
        c.line_to(30, -330); c.line_to(80, -360); c.line_to(40, -300); c.close_path(); c.fill()   # tied ears
        c.set_line_width(5); src(c, "#2E3340")
        for k in (-80, 10, 95):
            c.move_to(k, -260); c.curve_to(k + 25, -180, k - 20, -90, k + 10, -20); c.stroke()
        c.set_line_width(10); src(c, "#B9C5DB", 0.35)
        c.move_to(-130, -200); c.curve_to(-150, -140, -140, -80, -110, -40); c.stroke()
        src(c, "#B9C5DB", 0.2); c.move_to(110, -230); c.curve_to(140, -170, 135, -110, 120, -70); c.stroke()
    c.restore()


def pr_diamonds(c, x, y, s, t, o):
    """Small pile of cut diamonds on a dark velvet cloth, twinkling; y = centre."""
    c.save(); c.translate(x, y); c.scale(s, s)
    glow(c, 0, 0, 320, C["cool"], 0.22)
    src(c, "#1A1030"); c.save(); c.scale(1, 0.45); c.arc(0, 40, 300, 0, 6.3); c.fill(); c.restore()
    rnd = random.Random(5)
    for i in range(9):
        dx = rnd.uniform(-190, 190); dy = rnd.uniform(-40, 60); r = rnd.uniform(34, 56)
        c.save(); c.translate(dx, dy)
        src(c, "#DDEBFF"); c.move_to(-r, 0); c.line_to(-r * 0.6, -r * 0.5); c.line_to(r * 0.6, -r * 0.5); c.line_to(r, 0)
        c.line_to(0, r * 0.95); c.close_path(); c.fill()
        src(c, "#9FC3F5"); c.move_to(-r, 0); c.line_to(r, 0); c.line_to(0, r * 0.95); c.close_path(); c.fill()
        src(c, "#FFFFFF", 0.8); c.move_to(-r * 0.6, -r * 0.5); c.line_to(-r * 0.15, 0); c.line_to(-r, 0); c.close_path(); c.fill()
        tw = 0.5 + 0.5 * math.sin(t * 5 + i * 1.7)
        if tw > 0.75:
            c.set_line_width(4); src(c, "#FFFFFF", tw)
            c.move_to(-r * 0.2, -r * 0.9); c.line_to(-r * 0.2, -r * 0.1); c.stroke()
            c.move_to(-r * 0.6, -r * 0.5); c.line_to(r * 0.2, -r * 0.5); c.stroke()
        c.restore()
    c.restore()


PROPS.update(trashbag=pr_trashbag, diamonds=pr_diamonds)
BGS.update(park=bg_park)
GROUND.update(park=1660)


# ============================================================ Tokyo (Sorge, 2026-12-10)

def _pagoda(c, x, base, h, col):
    """Five-tier pagoda silhouette with upturned eaves, spire on top."""
    tiers = 5; th = h * 0.78 / tiers; y = base
    for i in range(tiers):
        bw = 210 - i * 28; rw = bw + 90
        src(c, col); c.rectangle(x - bw / 2, y - th * 0.62, bw, th * 0.62); c.fill()
        ry = y - th * 0.62
        c.move_to(x - rw / 2 - 26, ry - 14); c.line_to(x - rw / 2 + 10, ry + 6); c.line_to(x + rw / 2 - 10, ry + 6)
        c.line_to(x + rw / 2 + 26, ry - 14); c.line_to(x + bw / 2 - 20, ry - th * 0.38); c.line_to(x - bw / 2 + 20, ry - th * 0.38)
        c.close_path(); c.fill()
        y = ry - th * 0.38
    c.rectangle(x - 6, y - h * 0.22, 12, h * 0.22); c.fill()
    for k in range(5):
        c.arc(x, y - 20 - k * 34, 14, 0, 2 * math.pi); c.fill()


def bg_tokyo(ctx, t, cam, sc):
    """Tokyo at night, 1930s–40s: a pagoda on the right, low wooden houses with curved roofs and glowing paper windows,
    a string of red paper lanterns, ground 1660."""
    with Layer(ctx, cam, 0.0) as c:
        sky(c, "#070D22", "#22305A"); stars(c, t, 80, 800); moon(c, 230, 360, 60)
    with Layer(ctx, cam, 0.2) as c:
        skyline(c, t, 7, 1430, 160, 380, C["far"], 0.12, 0.4)
        _pagoda(c, sc.get("px", 0.74) * W, 1440, 820, "#0E1A33")
    with Layer(ctx, cam, 0.5) as c:
        fog_band(c, t, 1400, 240, 0.12)
        rnd = random.Random(11); x = -160
        while x < W + 260:
            bw = rnd.randint(200, 300); bh = rnd.randint(120, 210); base = 1660
            src(c, "#0A1222"); c.rectangle(x, base - bh, bw, bh); c.fill()
            ry = base - bh
            c.move_to(x - 40, ry + 10); c.curve_to(x - 10, ry - 6, x + 20, ry - 40, x + 40, ry - 80)
            c.line_to(x + bw - 40, ry - 80); c.curve_to(x + bw - 20, ry - 40, x + bw + 10, ry - 6, x + bw + 40, ry + 10)
            c.close_path(); c.fill()
            for wx in range(x + 24, x + bw - 50, 70):
                if rnd.random() < 0.45:
                    src(c, "#F2C46B", 0.75); c.rectangle(wx, base - bh + 30, 46, 62); c.fill()
                    src(c, "#0A1222", 0.8); c.rectangle(wx + 21, base - bh + 30, 4, 62); c.fill()
                    c.rectangle(wx, base - bh + 59, 46, 4); c.fill()
            x += bw + rnd.randint(20, 60)
    with Layer(ctx, cam, 0.85) as c:
        ground(c, 1660, C["near"])
        y0 = 1250
        c.set_line_width(3); src(c, "#05080F"); c.move_to(-50, y0 - 20); c.curve_to(300, y0 + 60, 780, y0 + 60, W + 50, y0 - 20); c.stroke()
        for i in range(7):
            lx = 60 + i * 160; u = lx / W
            ly = y0 - 20 + 4 * 80 * u * (1 - u) * 0.75 + 40
            sw = math.sin(t * 1.6 + i) * 4
            glow(c, lx + sw, ly, 70, C["red"], 0.35)
            src(c, "#C8322E"); c.save(); c.translate(lx + sw, ly); c.scale(1, 1.25); c.arc(0, 0, 30, 0, 2 * math.pi); c.restore(); c.fill()
            src(c, "#2A0A0A"); c.rectangle(lx + sw - 18, ly - 40, 36, 8); c.fill(); c.rectangle(lx + sw - 18, ly + 32, 36, 8); c.fill()


BGS.update(tokyo=bg_tokyo)
GROUND.update(tokyo=1660)


def pr_candybox(c, x, y, s, t, o):
    """Soviet-style box of chocolates tied with a ribbon; o.open: lid lifts after 0.3 s and rolls of film show inside;
    y = centre."""
    c.save(); c.translate(x, y); c.rotate(math.radians(o.get("r", -6))); c.scale(s, s)
    glow(c, 0, 0, 300, C["warm"], 0.16)
    src(c, "#5A1420"); rrect(c, -230, -110, 460, 220, 14); c.fill()                       # box
    if o.get("open"):
        k = sm(p(t, 0.3, 0.9))
        src(c, "#2A0A10"); rrect(c, -210, -92, 420, 184, 10); c.fill()
        for i in range(4):                                                                  # film rolls inside
            cx = -150 + i * 100
            src(c, "#14161C"); c.arc(cx, 0, 40, 0, 6.3); c.fill()
            src(c, "#9FB6DA", 0.8); c.arc(cx, 0, 18, 0, 6.3); c.fill()
            src(c, "#E9E4D8", 0.7); c.rectangle(cx + 30, -8, 36, 16); c.fill()
        glow(c, 0, 0, 260, C["cool"], 0.18 * k)
        c.save(); c.translate(-200 * k, -110 - 120 * k); c.rotate(-0.35 * k)
        src(c, "#7A1C2C"); rrect(c, -240, -10, 480, 230, 14); c.fill()
        c.restore()
    else:
        src(c, "#7A1C2C"); rrect(c, -240, -120, 480, 230, 14); c.fill()                   # lid
        c.set_line_width(4); src(c, C["yel"], 0.8); rrect(c, -210, -95, 420, 180, 10); c.stroke()
        for i in range(3):                                                                  # flowers
            cx = -120 + i * 120
            for a in range(5):
                src(c, "#F3C6D0", 0.9); c.arc(cx + 22 * math.cos(a * 1.256), -5 + 22 * math.sin(a * 1.256), 14, 0, 6.3); c.fill()
            src(c, C["yel"]); c.arc(cx, -5, 10, 0, 6.3); c.fill()
        src(c, C["yel"]); c.rectangle(-240, -16, 480, 22); c.fill(); c.rectangle(-12, -120, 24, 230); c.fill()   # ribbon
        c.arc(-26, -20, 22, 0, 6.3); c.fill(); c.arc(26, -20, 22, 0, 6.3); c.fill()
        if o.get("text"):
            label(c, o["text"], 0, 70, 34, C["yel"], HEADF, shadow=False)
    c.restore()


def pr_missile(c, x, y, s, t, o):
    """Ballistic missile on a wheeled trailer seen from the side (y = ground); o.up: the missile rises to vertical after
    0.3 s; o.col silhouette colour."""
    k = sm(p(t, 0.3, 1.3)) if o.get("up") else 0
    c.save(); c.translate(x, y); c.scale(s * o.get("dir", 1), s)
    glow(c, 0, -200, 420, C["red"], 0.12)
    col = o.get("col", "#0A1222")
    src(c, col); rrect(c, -330, -90, 600, 50, 10); c.fill()                                # trailer
    c.move_to(270, -90); c.line_to(380, -60); c.line_to(380, -40); c.line_to(270, -40); c.close_path(); c.fill()
    for wx in (-260, -170, 150):
        src(c, "#1E2A44"); c.arc(wx, -30, 34, 0, 6.3); c.fill(); src(c, "#5B6B8A"); c.arc(wx, -30, 12, 0, 6.3); c.fill()
    c.save(); c.translate(-250, -110); c.rotate(-math.pi / 2 * k)                            # missile pivots at the tail
    src(c, "#C9D3E6"); rrect(c, 0, -34, 520, 68, 30); c.fill()
    c.move_to(520, -34); c.curve_to(600, -30, 640, -10, 660, 0); c.curve_to(640, 10, 600, 30, 520, 34); c.close_path(); c.fill()
    src(c, C["red"]); c.rectangle(380, -34, 24, 68); c.fill()
    src(c, "#7D8AA6")
    for sgn in (-1, 1):
        c.move_to(0, sgn * 34); c.line_to(-30, sgn * 80); c.line_to(70, sgn * 34); c.close_path(); c.fill()
    src(c, "#7D8AA6", 0.8); c.rectangle(120, -6, 220, 12); c.fill()
    c.restore()
    c.restore()


PROPS.update(candybox=pr_candybox, missile=pr_missile)


def _eagle(c, col, dark, a=1.0):
    """Stylised spread-wing eagle with a striped shield, centred at 0,0, about 380 px wide."""
    for sgn in (-1, 1):                                                                   # wings: fanned feathers
        for i in range(6):
            ang = math.radians(-70 + i * 17)
            L = 175 - i * 12
            x0, y0 = sgn * 30, -30 + i * 6
            x1, y1 = sgn * (30 + L * math.cos(ang)), -30 + L * math.sin(ang)
            c.move_to(x0, y0 - 14); c.line_to(x1, y1 - 10); c.line_to(x1 + sgn * 6, y1 + 16); c.line_to(x0, y0 + 18)
            c.close_path(); src(c, col if i % 2 == 0 else dark, a); c.fill()
    src(c, col, a); c.move_to(-34, 60); c.line_to(0, 130); c.line_to(34, 60); c.close_path(); c.fill()   # tail
    src(c, dark, a); c.move_to(-14, 70); c.line_to(0, 120); c.line_to(14, 70); c.close_path(); c.fill()
    src(c, col, a); c.save(); c.scale(1, 1.25); c.arc(0, -40, 34, 0, 6.3); c.restore(); c.fill()        # neck/head
    src(c, dark, a); c.arc(8, -62, 6, 0, 6.3); c.fill()                                    # eye
    src(c, C["yel"], a); c.move_to(26, -56); c.line_to(52, -44); c.line_to(26, -38); c.close_path(); c.fill()  # beak
    # shield
    c.move_to(-46, -6); c.line_to(46, -6); c.line_to(46, 40); c.curve_to(46, 70, 10, 84, 0, 92)
    c.curve_to(-10, 84, -46, 70, -46, 40); c.close_path()
    c.save(); c.clip_preserve(); src(c, "#E9E1CF", a); c.fill()
    for i in range(6):
        src(c, "#B5332E", 0.85 * a); c.rectangle(-46 + i * 16, 18, 8, 80); c.fill()
    src(c, "#2B3F73", 0.9 * a); c.rectangle(-50, -10, 100, 28); c.fill()
    c.restore()


def pr_seal(c, x, y, s, t, o):
    """Hand-carved wooden Great-Seal-style plaque (round, eagle with shield, ring of stars); y = centre.
    o.waves: red sound arcs radiate from it (it is listening); o.open: after 0.3 s the plaque splits apart and shows the
    hidden capsule with its thin antenna inside; o.hang: draws a nail and cord above it."""
    c.save(); c.translate(x, y); c.scale(s, s)
    R = 250
    if o.get("hang"):
        src(c, "#1A120A", 0.9); c.set_line_width(5); c.move_to(-120, -R + 40); c.line_to(0, -R - 90); c.line_to(120, -R + 40); c.stroke()
        src(c, "#9AA3B5"); c.arc(0, -R - 92, 10, 0, 6.3); c.fill()
    glow(c, 0, 0, R * 1.6, C["warm"], 0.16)
    k = sm(p(t, 0.3, 0.9)) if o.get("open") else 0
    if k > 0:                                                                                  # inner cavity + capsule
        glow(c, 0, 0, R, C["red"], 0.35 * k)
        src(c, "#120A06"); c.arc(0, 0, R * 0.62, 0, 6.3); c.fill()
        c.save(); c.scale(1.1 + 0.25 * k, 1.1 + 0.25 * k)
        src(c, "#B9C2D3"); rrect(c, -34, -10, 68, 52, 10); c.fill()
        src(c, "#6E7890"); c.rectangle(-34, -10, 68, 10); c.fill()
        c.set_line_width(4); src(c, "#D7DEEA"); c.move_to(0, -10); c.line_to(0, -150); c.stroke()
        c.restore()
    for half in ((-1, 0), (1, 0)) if k > 0 else ((0, 0),):
        sgn = half[0]
        c.save()
        if k > 0:
            c.translate(sgn * 260 * k, 30 * k); c.rotate(sgn * 0.25 * k)
            c.rectangle(0 if sgn > 0 else -R - 30, -R - 30, R + 30, 2 * R + 60); c.clip()
        g = cairo.RadialGradient(-60, -80, 20, 0, 0, R)
        g.add_color_stop_rgb(0, *mix("#C98A4B", "#C98A4B", 0)); g.add_color_stop_rgb(1, *mix("#7A4A22", "#7A4A22", 0))
        c.set_source(g); c.arc(0, 0, R, 0, 6.3); c.fill()
        c.set_line_width(14); src(c, "#4E2E14"); c.arc(0, 0, R - 8, 0, 6.3); c.stroke()
        c.set_line_width(3); src(c, "#E0A868", 0.6); c.arc(0, 0, R - 30, 0, 6.3); c.stroke()
        for i in range(13):                                                                    # star ring
            a = -math.pi / 2 + (i - 6) * 0.2
            sx, sy = (R - 58) * math.cos(a), (R - 58) * math.sin(a)
            src(c, "#F3D9A8", 0.9); c.arc(sx, sy, 7, 0, 6.3); c.fill()
        for j in range(9):                                                                     # wood grain
            src(c, "#5A3418", 0.18); c.set_line_width(3)
            c.move_to(-R, -150 + j * 38); c.curve_to(-80, -170 + j * 38, 80, -130 + j * 38, R, -150 + j * 38); c.stroke()
        c.save(); c.translate(0, 20); c.scale(0.95, 0.95); _eagle(c, "#E4B47A", "#8A5528"); c.restore()
        c.restore()
    if o.get("waves") and k == 0:
        for i in range(3):
            ph = (t * 0.9 + i / 3) % 1
            c.set_line_width(10 * (1 - ph) + 2); src(c, C["red"], 0.75 * (1 - ph))
            for sgn in (-1, 1):
                c.arc(0, 0, R + 20 + ph * 260, (math.pi if sgn < 0 else 0) - 0.5, (math.pi if sgn < 0 else 0) + 0.5)
                c.new_sub_path()
            c.stroke()
    c.restore()


def pr_bug(c, x, y, s, t, o):
    """Close-up of the passive listening capsule: a small metal cylinder with a membrane and a long thin antenna, no wires,
    no battery; o.beam: radio waves come in from the left and go back out (it 'wakes up'); y = centre of the capsule."""
    c.save(); c.translate(x, y); c.scale(s, s)
    glow(c, 0, 0, 340, C["cool"], 0.18)
    if o.get("beam"):
        for i in range(5):
            ph = (t * 1.2 + i / 5) % 1
            bx = -520 + ph * 420
            c.set_line_width(8); src(c, C["yel"], 0.9 * (1 - ph * 0.5))
            c.arc(bx, 0, 60 + 20 * i % 3, -0.6, 0.6); c.stroke()
        for i in range(4):
            ph = (t * 1.0 + i / 4) % 1
            c.set_line_width(7); src(c, C["red"], 0.85 * (1 - ph))
            c.arc(0, -330, 40 + ph * 240, -2.4, -0.7); c.stroke()
    src(c, "#2A3142"); rrect(c, -130, -70, 260, 200, 28); c.fill()
    g = cairo.LinearGradient(-130, 0, 130, 0)
    g.add_color_stop_rgb(0, *mix("#7C879E", "#7C879E", 0)); g.add_color_stop_rgb(0.45, *mix("#E3E8F2", "#E3E8F2", 0))
    g.add_color_stop_rgb(1, *mix("#5D6780", "#5D6780", 0))
    c.set_source(g); rrect(c, -120, -60, 240, 180, 24); c.fill()
    src(c, "#C9D1DF"); c.save(); c.scale(1, 0.32); c.arc(0, -190, 120, 0, 6.3); c.restore(); c.fill()    # membrane top
    src(c, "#9AA4B8"); c.save(); c.scale(1, 0.32); c.arc(0, -190, 90, 0, 6.3); c.restore(); c.fill()
    c.set_line_width(10); src(c, "#DDE3EE"); c.move_to(0, -66); c.line_to(0, -560); c.stroke()             # antenna
    src(c, "#DDE3EE"); c.arc(0, -560, 12, 0, 6.3); c.fill()
    c.restore()


def pr_theremin(c, x, y, s, t, o):
    """Theremin: a wooden cabinet on legs with a vertical rod antenna on the right and a loop antenna on the left;
    a faceless hand hovers in the air beside the rod and moves, music notes float up (y = floor)."""
    c.save(); c.translate(x, y); c.scale(s, s)
    glow(c, 0, -420, 420, C["warm"], 0.15)
    src(c, "#1E140C")
    for lx in (-200, 200):
        c.rectangle(lx - 10, -330, 20, 330); c.fill()
    src(c, "#6A4325"); rrect(c, -260, -470, 520, 150, 16); c.fill()
    src(c, "#8A5A32"); rrect(c, -240, -455, 480, 30, 10); c.fill()
    for kx in (-60, 0, 60):
        src(c, "#E9E1CF"); c.arc(kx, -380, 14, 0, 6.3); c.fill()
    c.set_line_width(10); src(c, "#D7DEEA"); c.move_to(220, -470); c.line_to(220, -900); c.stroke()      # pitch rod
    c.set_line_width(10); c.move_to(-260, -420); c.line_to(-330, -420); c.stroke()                        # volume loop
    c.save(); c.translate(-400, -420); c.scale(1, 0.55); c.arc(0, 0, 70, 0, 6.3); c.restore(); c.stroke()
    hx = 360 + 25 * math.sin(t * 3.2)
    hy = -700 + 30 * math.sin(t * 2.1)
    src(c, C["sil"]); c.save(); c.translate(hx, hy)
    rrect(c, -30, -40, 70, 90, 26); c.fill()
    for i in range(4):
        rrect(c, -36 + i * 18, -96, 14, 62, 7); c.fill()
    c.rectangle(10, 40, 50, 160); c.fill()
    c.restore()
    glow(c, 220, -700, 140, C["cool"], 0.25 + 0.1 * math.sin(t * 6))
    for i in range(3):
        ph = (t * 0.6 + i / 3) % 1
        nx, ny = 100 + 120 * i, -900 - ph * 320
        src(c, C["yel"], 0.9 * (1 - ph)); c.arc(nx, ny, 16, 0, 6.3); c.fill()
        c.set_line_width(5); c.move_to(nx + 14, ny); c.line_to(nx + 14, ny - 60); c.stroke()
    c.restore()


PROPS.update(seal=pr_seal, bug=pr_bug, theremin=pr_theremin)


def bg_mansion(ctx, t, cam, sc):
    """Neoclassical mansion at night (an embassy residence): white columned portico with a pediment, two wings with lit
    tall windows, a low iron fence and snow-dusted lawn (ground 1660)."""
    with Layer(ctx, cam, 0.0) as c:
        sky(c, "#081128", "#1E3058"); stars(c, t, 60, 700); moon(c, 180, 360, 46)
    with Layer(ctx, cam, 0.2) as c:
        treeline(c, 17, 1250, 160, 320, "#13213F", (30, 60))
    with Layer(ctx, cam, 0.45) as c:
        src(c, "#B9C2D3"); c.rectangle(-60, 900, 1200, 400); c.fill()                        # main block
        src(c, "#9AA4B8"); c.rectangle(-60, 880, 1200, 30); c.fill()
        for i in range(7):                                                                    # wing windows
            wx = -20 + i * 160
            if 330 < wx < 700:
                continue
            for row in (0, 1):
                lit = (i + row) % 3 != 1
                src(c, C["win"] if lit else "#24345A", 0.95 if lit else 1)
                rrect(c, wx, 960 + row * 160, 70, 120, 30); c.fill()
                if lit:
                    glow(c, wx + 35, 1020 + row * 160, 110, C["warm"], 0.18)
        src(c, "#DCE2EC"); c.move_to(300, 760); c.line_to(540, 600); c.line_to(780, 760); c.close_path(); c.fill()  # pediment
        src(c, "#9AA4B8"); c.move_to(340, 745); c.line_to(540, 625); c.line_to(740, 745); c.close_path(); c.fill()
        src(c, "#DCE2EC"); c.rectangle(290, 760, 500, 40); c.fill()
        for i in range(6):                                                                    # columns
            cx = 320 + i * 88
            src(c, "#EEF2F8"); c.rectangle(cx, 800, 40, 460); c.fill()
            src(c, "#C2CAD8"); c.rectangle(cx + 28, 800, 12, 460); c.fill()
        src(c, "#3A2A1C"); rrect(c, 495, 1080, 90, 180, 40); c.fill()                       # door
        glow(c, 540, 1170, 160, C["warm"], 0.2)
        src(c, "#8C96AB"); c.rectangle(260, 1260, 560, 40); c.fill()                          # steps
        src(c, "#7A8499"); c.rectangle(230, 1300, 620, 40); c.fill()
    with Layer(ctx, cam, 0.7) as c:
        ground(c, 1340, "#0B1426", "#2A3A5C")
        src(c, "#DCE6F5", 0.35); c.rectangle(-400, 1340, W + 800, 18); c.fill()
        src(c, C["sil"])
        c.rectangle(-400, 1560, W + 800, 12); c.fill(); c.rectangle(-400, 1640, W + 800, 14); c.fill()  # fence
        for i in range(-6, 30):
            fx = i * 44
            c.rectangle(fx, 1520, 8, 140); c.fill()
            c.move_to(fx - 6, 1522); c.line_to(fx + 4, 1500); c.line_to(fx + 14, 1522); c.close_path(); c.fill()
        ground(c, 1660, C["near"])


def bg_study(ctx, t, cam, sc):
    """An ambassador's study at night: dark wood panelling, bookshelves on the left, a curtained window on the right,
    a wide desk with a green lamp, a chair; the wall area x 260..820, y 380..1000 is left free for a plaque (prop seal)
    (ground 1660)."""
    with Layer(ctx, cam, 0.15) as c:
        src(c, "#2A1C14"); c.rectangle(-400, -400, W + 800, H + 800); c.fill()
        for i in range(-3, 14):                                                               # panels
            src(c, "#33231A"); rrect(c, i * 130 + 14, 1080, 102, 520, 8); c.fill()
        src(c, "#4A3222"); c.rectangle(-400, 1050, W + 800, 22); c.fill()
        glow(c, 540, 680, 520, C["warm"], 0.1)
        src(c, "#1A110B"); c.rectangle(-60, 200, 280, 860); c.fill()                         # bookshelf
        rnd = random.Random(5)
        for sh in range(5):
            y0 = 240 + sh * 165
            src(c, "#4A3222"); c.rectangle(-60, y0 + 130, 280, 14); c.fill()
            bx = -50
            while bx < 200:
                bw = rnd.randint(16, 30); bh = rnd.randint(80, 125)
                src(c, rnd.choice(["#6B2A22", "#2C4A3A", "#3B3F6B", "#7A5A2A", "#4E2E44"]))
                c.rectangle(bx, y0 + 130 - bh, bw, bh); c.fill(); bx += bw + 3
        src(c, "#0A1328"); c.rectangle(860, 300, 300, 640); c.fill()                         # window
        src(c, C["cool"], 0.12); c.rectangle(860, 300, 300, 640); c.fill()
        src(c, "#5A1420")
        c.move_to(830, 260); c.curve_to(900, 500, 860, 800, 900, 980); c.line_to(830, 980); c.close_path(); c.fill()
        c.move_to(1180, 260); c.curve_to(1110, 500, 1150, 800, 1110, 980); c.line_to(1180, 980); c.close_path(); c.fill()
    with Layer(ctx, cam, 0.7) as c:
        src(c, "#120C08"); c.rectangle(-400, 1660, W + 800, 600); c.fill()
        src(c, "#4A2E1A"); c.rectangle(240, 1360, 640, 40); c.fill()                         # desk
        src(c, "#2E1C10"); c.rectangle(260, 1400, 600, 260); c.fill()
        src(c, "#3E2716"); c.rectangle(300, 1440, 240, 80); c.fill(); c.rectangle(580, 1440, 240, 80); c.fill()
        src(c, "#1F6B4F"); c.save(); c.translate(760, 1290); c.scale(1, 0.5); c.arc(0, 0, 60, math.pi, 2 * math.pi); c.restore(); c.fill()
        src(c, "#B08A3A"); c.rectangle(755, 1290, 10, 70); c.fill(); c.rectangle(725, 1350, 70, 12); c.fill()
        c.save(); c.translate(760, 1360); c.scale(1, 0.15); glow(c, 0, 0, 240, C["warm"], 0.5); c.restore()
        src(c, C["paper"], 0.9); c.rectangle(420, 1346, 140, 12); c.fill()


BGS.update(mansion=bg_mansion, study=bg_study)
GROUND.update(mansion=1660, study=1660)


def bg_council(ctx, t, cam, sc):
    """A world council chamber (1960): tall blue-grey hall with a large abstract mural, a horseshoe table seen from the
    open end with seated silhouettes and small microphones, press lights (ground 1660). The free speaking spot is in the
    middle front (x≈0.5)."""
    with Layer(ctx, cam, 0.15) as c:
        src(c, "#16223C"); c.rectangle(-400, -400, W + 800, H + 800); c.fill()
        src(c, "#22335A"); c.rectangle(80, 260, 920, 640); c.fill()                         # mural
        rnd = random.Random(9)
        for i in range(14):
            src(c, rnd.choice(["#3B5A8A", "#2E4870", "#5A6F98", "#8A6A3A", "#4A3A6A"]), 0.8)
            x0, y0 = rnd.uniform(100, 900), rnd.uniform(280, 820)
            c.move_to(x0, y0); c.line_to(x0 + rnd.uniform(60, 180), y0 + rnd.uniform(-60, 80))
            c.line_to(x0 + rnd.uniform(-40, 120), y0 + rnd.uniform(60, 160)); c.close_path(); c.fill()
        src(c, "#0E1830"); c.set_line_width(14); c.rectangle(80, 260, 920, 640); c.stroke()
        for lx in (160, 540, 920):
            glow(c, lx, 200, 200, C["warm"], 0.18)
    with Layer(ctx, cam, 0.5) as c:
        src(c, "#0D1528"); c.rectangle(-400, 1000, W + 800, 700); c.fill()
        for i in range(9):                                                                    # seated delegates
            a = math.pi * (0.1 + 0.8 * i / 8)
            sx, sy = 540 - 470 * math.cos(a), 1180 - 160 * math.sin(a)
            src(c, C["sil"]); rrect(c, sx - 34, sy - 60, 68, 90, 24); c.fill(); c.arc(sx, sy - 88, 26, 0, 6.3); c.fill()
        c.set_line_width(60); src(c, "#3A2A1C")                                               # horseshoe table
        c.save(); c.translate(540, 1240); c.scale(1, 0.38); c.arc(0, 0, 470, math.pi * 1.0, math.pi * 2.0); c.restore(); c.stroke()
        for i in range(9):
            a = math.pi * (0.1 + 0.8 * i / 8)
            mx, my = 540 - 470 * math.cos(a), 1240 - 178 * math.sin(a)
            c.set_line_width(4); src(c, "#9AA4B8"); c.move_to(mx, my - 20); c.line_to(mx + 10, my - 60); c.stroke()
            src(c, "#9AA4B8"); c.arc(mx + 10, my - 62, 7, 0, 6.3); c.fill()
    with Layer(ctx, cam, 0.7) as c:
        ground(c, 1660, C["near"])


BGS.update(council=bg_council)
GROUND.update(council=1660)


def pr_mirror(c, x, y, s, t, o):
    """Big wall mirror in a dark frame (a two-way mirror); y = centre. o.xray: the glass fades (from o.at, default 0.2)
    to show the hidden room behind it — a movie camera on a tripod with a crouching operator, red glow; o.rec: a
    blinking red REC light."""
    c.save(); c.translate(x, y); c.scale(s, s)
    src(c, "#2A1F15"); rrect(c, -250, -320, 500, 640, 18); c.fill()
    src(c, "#4A3624"); c.set_line_width(10); rrect(c, -236, -306, 472, 612, 12); c.stroke()
    g = cairo.LinearGradient(-220, -290, 220, 290)
    g.add_color_stop_rgb(0, *hexc("#9FB6D8")[:3]); g.add_color_stop_rgb(0.5, *hexc("#4E6488")[:3])
    g.add_color_stop_rgb(1, *hexc("#7E95BC")[:3])
    c.set_source(g); c.rectangle(-220, -290, 440, 580); c.fill()
    k = sm(p(t, o.get("at", 0.2), 0.7)) if o.get("xray") else 0.0
    if k > 0:
        c.save(); c.rectangle(-220, -290, 440, 580); c.clip()
        src(c, "#1A0A0C", k); c.rectangle(-220, -290, 440, 580); c.fill()
        glow(c, 0, 40, 330, C["red"], 0.45 * k)
        # tripod
        c.set_line_width(10); c.set_line_cap(cairo.LINE_CAP_ROUND); src(c, "#05070C", k)
        for dx in (-70, 0, 70):
            c.move_to(-30, 20); c.line_to(-30 + dx, 270); c.stroke()
        # movie camera with two reels, lens to the viewer side
        src(c, "#05070C", k); rrect(c, -110, -60, 170, 90, 10); c.fill()
        for rx in (-75, 10):
            c.arc(rx, -95, 46, 0, 6.3); c.fill()
        c.rectangle(55, -40, 60, 50); c.fill()
        src(c, "#9AB8FF", 0.8 * k); c.arc(118, -15, 16, 0, 6.3); c.fill()
        # operator silhouette
        src(c, "#05070C", k); c.arc(-150, -70, 34, 0, 6.3); c.fill(); rrect(c, -200, -36, 100, 230, 40); c.fill()
        c.restore()
    # reflection streaks
    src(c, "#FFFFFF", 0.22 * (1 - k)); c.move_to(-180, -290); c.line_to(-110, -290); c.line_to(-220, -80)
    c.line_to(-220, -200); c.close_path(); c.fill()
    src(c, "#FFFFFF", 0.12 * (1 - k)); c.move_to(60, 290); c.line_to(140, 290); c.line_to(220, 130); c.line_to(220, 30)
    c.close_path(); c.fill()
    if o.get("rec") and (t * 2) % 1 < 0.55:
        glow(c, 180, -250, 34, C["red"], 0.95)
    c.restore()


PROPS.update(mirror=pr_mirror)


def bg_desert(ctx, t, cam, sc):
    """New Mexico desert at night (1940s atomic test sites / Los Alamos mesas): deep blue sky with stars, flat-topped
    mesas on the horizon, a steel test tower far away on the left, scrub bushes; ground 1640. Put prop `mushroom`
    above the horizon for an explosion."""
    with Layer(ctx, cam, 0.0) as c:
        sky(c, "#081028", "#2C3A62"); stars(c, t, 90, 1000, seed=11)
    with Layer(ctx, cam, 0.25) as c:
        src(c, "#1A2442")
        c.move_to(-400, 1300); c.line_to(-60, 1300); c.line_to(0, 1180); c.line_to(300, 1170); c.line_to(350, 1300)
        c.line_to(620, 1300); c.line_to(680, 1220); c.line_to(980, 1210); c.line_to(1040, 1300); c.line_to(W + 400, 1300)
        c.line_to(W + 400, 1400); c.line_to(-400, 1400); c.close_path(); c.fill()
        src(c, "#2A2A40"); c.rectangle(-400, 1300, W + 800, 120); c.fill()
        c.set_line_width(3); src(c, "#0B1022")                                               # test tower
        for dx in (-14, 14):
            c.move_to(160 + dx * 2, 1300); c.line_to(160 + dx * 0.6, 1150); c.stroke()
        for k in range(5):
            y = 1290 - k * 30; c.move_to(160 - 26 + k * 3, y); c.line_to(160 + 26 - k * 3, y); c.stroke()
        src(c, "#0B1022"); c.rectangle(148, 1140, 24, 14); c.fill()
    with Layer(ctx, cam, 0.5) as c:
        g = cairo.LinearGradient(0, 1400, 0, 1700)
        g.add_color_stop_rgb(0, *hexc("#3A3346")[:3]); g.add_color_stop_rgb(1, *hexc("#1A1626")[:3])
        c.set_source(g); c.rectangle(-400, 1400, W + 800, 400); c.fill()
        rnd = random.Random(21)
        for _ in range(16):
            bx, by = rnd.uniform(-100, W + 100), rnd.uniform(1430, 1620); r = rnd.uniform(14, 34)
            src(c, "#14111E"); c.arc(bx, by, r, math.pi, 2 * math.pi); c.fill()
    with Layer(ctx, cam, 0.8) as c:
        ground(c, 1640, "#0E0B16")


BGS.update(desert=bg_desert)
GROUND.update(desert=1640)


def pr_mushroom(c, x, y, s, t, o):
    """An atomic explosion: blinding flash, then a rising fireball that turns into a mushroom cloud; (x, y) = base
    of the stem on the horizon. o.h = stem length factor (default 1). o.at = start (s, default 0.1); o.grow = seconds to full size (default 1.2)."""
    k = sm(p(t, o.get("at", 0.1), o.get("grow", 1.2)))
    hh = o.get("h", 1.0)                                                                   # stem length factor
    fl = max(0.0, 1 - abs(t - o.get("at", 0.1)) / 0.35)
    c.save(); c.translate(x, y); c.scale(s, s)
    glow(c, 0, -300 * k * hh, 900, "#FFE6A8", 0.25 + 0.55 * fl)
    glow(c, 0, -300 * k * hh, 420, C["ora"], 0.35 * k)
    # stem
    sw = 50 + 30 * k
    g = cairo.LinearGradient(0, 0, 0, -520 * k * hh)
    g.add_color_stop_rgb(0, *hexc("#7A3A22")[:3]); g.add_color_stop_rgb(1, *hexc("#E8A04A")[:3])
    c.set_source(g)
    c.move_to(-sw * 1.4, 0); c.curve_to(-sw * 0.6, -150 * k * hh, -sw * 0.5, -380 * k * hh, -sw * 0.7, -520 * k * hh)
    c.line_to(sw * 0.7, -520 * k * hh); c.curve_to(sw * 0.5, -380 * k * hh, sw * 0.6, -150 * k * hh, sw * 1.4, 0); c.close_path(); c.fill()
    # cap
    cy = -560 * k * hh - 40; R = 60 + 210 * k
    rnd = random.Random(4)
    for i in range(14):
        a = i / 14 * 2 * math.pi
        bx, by = math.cos(a) * R * 0.8, cy + math.sin(a) * R * 0.38
        col = "#FFD27A" if math.sin(a) > 0.2 else ("#E07A2A" if math.sin(a) > -0.4 else "#9A4A2A")
        src(c, col); c.arc(bx, by, R * (0.34 + rnd.uniform(0, 0.08)) + 4 * math.sin(t * 3 + i), 0, 6.3); c.fill()
    src(c, "#FFF2C8", 0.8); c.arc(0, cy + R * 0.12, R * 0.45, 0, 6.3); c.fill()
    # base dust ring
    src(c, "#5A3A2E", 0.85 * k); c.save(); c.scale(1, 0.25); c.arc(0, 0, 120 + 260 * k, math.pi, 2 * math.pi); c.restore(); c.fill()
    c.restore()


def pr_fatman(c, x, y, s, t, o):
    """A stylised 1945 implosion bomb: fat dark-olive egg body with a box tail and bolts, drawn as a technical
    drawing when o.plan (blueprint lines and dimension marks on a blue sheet); y = centre."""
    c.save(); c.translate(x, y); c.scale(s, s)
    plan = o.get("plan")
    if plan:
        src(c, "#16447A"); rrect(c, -380, -260, 760, 520, 10); c.fill()
        c.set_line_width(1.5); src(c, "#3E6FA8", 0.6)
        for i in range(-360, 380, 40):
            c.move_to(i, -250); c.line_to(i, 250); c.stroke()
        for j in range(-240, 260, 40):
            c.move_to(-370, j); c.line_to(370, j); c.stroke()
    body, line = ("#16447A", "#EAF2FF") if plan else ("#4A5234", "#1A1D12")
    c.set_line_width(6 if plan else 5)
    # tail box
    src(c, body); c.rectangle(150, -120, 170, 240); c.fill(); src(c, line); c.rectangle(150, -120, 170, 240); c.stroke()
    c.move_to(150, -120); c.line_to(320, 120); c.stroke(); c.move_to(150, 120); c.line_to(320, -120); c.stroke()
    # egg body
    src(c, body); c.save(); c.scale(1.25, 1); c.arc(-60, 0, 170, 0, 6.3); c.restore(); c.fill_preserve()
    src(c, line); c.stroke()
    if not plan:
        src(c, "#FFFFFF", 0.12); c.save(); c.scale(1.25, 1); c.arc(-100, -60, 70, 0, 6.3); c.restore(); c.fill()
    for i in range(10):
        a = i / 10 * 2 * math.pi
        src(c, line); c.arc(-75 + math.cos(a) * 150 * 1.25, math.sin(a) * 150, 5, 0, 6.3); c.fill()
    src(c, line); c.set_line_width(4); c.move_to(-75, -170); c.line_to(-75, 170); c.stroke()
    if plan:
        c.set_line_width(2); src(c, "#EAF2FF", 0.9)                                         # dimension marks
        c.move_to(-290, 210); c.line_to(320, 210); c.stroke()
        for xx in (-290, 320):
            c.move_to(xx, 198); c.line_to(xx, 222); c.stroke()
        c.save(); c.scale(1.25, 1); c.set_dash([10, 8]); c.arc(-60, 0, 90, 0, 6.3); c.stroke(); c.restore()
        c.set_dash([])
    c.restore()


PROPS.update(mushroom=pr_mushroom, fatman=pr_fatman)


# ---- 2026-12-13 slot 21 (Tolkachev): gas station background, fighter jet with radar, poison capsule

def bg_gas(ctx, t, cam, sc):
    """Soviet-era city gas station on a winter night: apartment blocks with lit windows behind, a flat canopy with
    cold lamps over two old fuel pumps, snowy ground (ground 1660). Put a `car` prop at y 1660 next to the pumps."""
    with Layer(ctx, cam, 0.0) as c:
        sky(c, "#0A1430", "#1E3256"); stars(c, t, 50, 600, seed=7)
    with Layer(ctx, cam, 0.3) as c:
        rnd = random.Random(13)
        for i in range(5):
            bx = -120 + i * 260; bh = rnd.uniform(520, 760); top = 1420 - bh
            src(c, "#14213E"); c.rectangle(bx, top, 220, bh); c.fill()
            for row in range(int(bh // 70)):
                for col in range(4):
                    if rnd.random() < 0.35:
                        src(c, C["win"], rnd.uniform(0.35, 0.75))
                        c.rectangle(bx + 18 + col * 50, top + 24 + row * 70, 28, 34); c.fill()
    with Layer(ctx, cam, 0.7) as c:
        src(c, "#0B1426"); c.rectangle(-400, 1420, W + 800, 300); c.fill()
        # canopy
        src(c, "#1C2A44"); c.rectangle(80, 1000, 900, 70); c.fill()
        src(c, C["red"], 0.85); c.rectangle(80, 1050, 900, 12); c.fill()
        for lx in (250, 530, 810):
            glow(c, lx, 1080, 260, "#CFE3FF", 0.22)
            src(c, "#EAF4FF"); c.rectangle(lx - 50, 1068, 100, 10); c.fill()
        src(c, "#0A1222"); c.rectangle(140, 1070, 26, 590); c.fill(); c.rectangle(900, 1070, 26, 590); c.fill()
        # pumps
        for px in (380, 680):
            src(c, "#2A3A5A"); rrect(c, px - 45, 1420, 90, 240, 8); c.fill()
            src(c, "#EAF4FF", 0.85); c.rectangle(px - 30, 1445, 60, 40); c.fill()
            src(c, C["ink"]); face(c, LABF, 26)
            c.move_to(px - 22, 1475); c.show_text("А-76")
            c.set_line_width(6); src(c, "#0A1222"); c.move_to(px + 45, 1520); c.curve_to(px + 90, 1540, px + 80, 1610, px + 50, 1630); c.stroke()
        # sign
        src(c, "#0A1222"); c.rectangle(960, 900, 16, 760); c.fill()
        src(c, "#16305A"); rrect(c, 900, 820, 136, 110, 10); c.fill()
        src(c, "#FFFFFF"); face(c, HEADF, 52); c.move_to(928, 895); c.show_text("АЗС")
    with Layer(ctx, cam, 0.85) as c:
        ground(c, 1660, "#0C1424", "#1A2740")
        src(c, "#DCE6F5", 0.18); c.rectangle(-400, 1660, W + 800, 14); c.fill()


BGS.update(gas=bg_gas)
GROUND.update(gas=1660)


def pr_jet(c, x, y, s, t, o):
    """Side view of a twin-tail jet fighter silhouette (generic, no markings); y = centre; o.dir 1 = nose right.
    o.radar: radar arcs pulse out of the nose; o.plan: drawn as a white-line blueprint on a blue sheet;
    o.fly: px/s horizontal drift."""
    x = x + o.get("fly", 0) * t * o.get("dir", 1)
    c.save(); c.translate(x, y); c.scale(s * o.get("dir", 1), s)
    plan = o.get("plan")
    if plan:
        src(c, "#16447A"); rrect(c, -420, -230, 840, 460, 10); c.fill()
        c.set_line_width(1.5); src(c, "#3E6FA8", 0.6)
        for i in range(-400, 420, 40):
            c.move_to(i, -220); c.line_to(i, 220); c.stroke()
        for j in range(-200, 220, 40):
            c.move_to(-410, j); c.line_to(410, j); c.stroke()
    def body():
        c.move_to(360, 0); c.line_to(250, -26); c.line_to(120, -40); c.line_to(60, -70)          # nose, canopy
        c.curve_to(20, -88, -30, -80, -60, -46); c.line_to(-250, -46); c.line_to(-330, -170)   # spine, fins
        c.line_to(-380, -170); c.line_to(-350, -40); c.line_to(-380, -20); c.line_to(-380, 22)
        c.line_to(-250, 30); c.line_to(-40, 34); c.line_to(200, 22); c.close_path()
        c.move_to(-60, 20); c.line_to(-260, 110); c.line_to(-300, 110); c.line_to(-200, 20); c.close_path()   # wing
    if plan:
        c.set_line_width(5); src(c, "#EAF2FF"); body(); c.stroke()
        c.set_dash([10, 8]); c.arc(300, 0, 40, 0, 6.3); c.stroke(); c.set_dash([])
        c.set_line_width(2); c.move_to(-380, 160); c.line_to(360, 160); c.stroke()
        for xx in (-380, 360):
            c.move_to(xx, 148); c.line_to(xx, 172); c.stroke()
    else:
        src(c, o.get("col", "#1A2440")); body(); c.fill_preserve()
        c.set_line_width(5); src(c, C["cool"], 0.75); c.stroke()
        src(c, C["cool"], 0.55); c.move_to(110, -42); c.line_to(62, -66); c.curve_to(30, -80, 0, -74, -20, -50); c.close_path(); c.fill()
        on = (t * 1.5) % 1 < 0.2
        glow(c, -340, -165, 20, C["red"], 0.9 if on else 0.3)
        glow(c, -385, 0, 60, C["ora"], 0.5)
    if o.get("radar"):
        c.set_line_width(6)
        for i in range(4):
            k = ((t * 0.9) + i / 4) % 1
            src(c, "#7CF0B0", 0.8 * (1 - k))
            c.arc(360, 0, 40 + 380 * k, -0.45, 0.45); c.stroke()
    c.restore()


def pr_pill(c, x, y, s, t, o):
    """A tiny glass ampoule/capsule held in a small open box, glinting (the 'L-pill'); y = centre; o.text = label."""
    c.save(); c.translate(x, y); c.scale(s, s)
    src(c, "#2A2230"); rrect(c, -150, -40, 300, 120, 14); c.fill()
    src(c, "#4A2A3A"); rrect(c, -136, -28, 272, 96, 10); c.fill()
    c.save(); c.rotate(-0.12)
    src(c, "#E9F2FF", 0.85); rrect(c, -90, -10, 180, 44, 22); c.fill()
    src(c, C["red"], 0.9); rrect(c, -90, -10, 90, 44, 22); c.fill(); c.rectangle(-30, -10, 30, 44); c.fill()
    src(c, "#FFFFFF", 0.7); rrect(c, -70, -2, 120, 8, 4); c.fill()
    c.restore()
    glow(c, 60 + 20 * math.sin(t * 3), -10, 50, "#FFFFFF", 0.25 + 0.2 * math.sin(t * 5))
    if o.get("text"):
        src(c, C["paper"]); face(c, LABF, 34)
        ext = c.text_extents(o["text"]); c.move_to(-ext.width / 2, 130); c.show_text(o["text"])
    c.restore()


PROPS.update(jet=pr_jet, pill=pr_pill)


# ============================================================ crime17 2026-12-14 (Berlin spy tunnel, Operation Gold):
# round steel-lined tunnel interior, border cross-section with a tunnel under the sector line

def bg_spytunnel(ctx, t, cam, sc):
    """Inside a round tunnel lined with bolted steel rings, receding to a vanishing point (540, 1000); thick telephone
    cables along the right wall, caged lamps on top, duckboard floor (ground 1640). sc.far = "dark|lamp|door|light":
    door = steel door with a forbidding sign at the far end; light = torch beams coming from the far end."""
    vx, vy = 540, 1000
    far = sc.get("far", "lamp")
    with Layer(ctx, cam, 0.1) as c:
        src(c, "#05080F"); c.rectangle(-400, -400, W + 800, H + 800); c.fill()
        if far == "lamp":
            glow(c, vx, vy, 260, C["warm"], 0.35)
        elif far == "light":
            for k in range(3):
                a = 0.35 + 0.25 * math.sin(t * 4 + k * 2)
                glow(c, vx - 40 + k * 40 + 20 * math.sin(t * 2 + k), vy + 10, 200, "#EAF4FF", a * 0.6)
    with Layer(ctx, cam, 0.45) as c:
        n = 16
        for i in range(n, -1, -1):
            f = 0.78 ** i
            r = 900 * f
            shade = mix("#05080F", "#4B5A78", max(0.0, 1 - i / n) ** 1.2)
            c.set_line_width(max(2, 60 * f)); c.set_source_rgb(*shade)
            c.arc(vx, vy, r, 0, 2 * math.pi); c.stroke()
            if i < 9:   # bolts
                for k in range(16):
                    a = k * math.pi / 8
                    src(c, "#8C9BB8", 0.6 * (1 - i / 9))
                    c.arc(vx + math.cos(a) * r, vy + math.sin(a) * r, max(1.5, 9 * f), 0, 6.3); c.fill()
        # gaps between rings (darker bands)
        for i in range(n):
            f = 0.78 ** i
            c.set_line_width(max(1, 8 * f)); src(c, "#020409", 0.8)
            c.arc(vx, vy, 900 * f * 0.89, 0, 2 * math.pi); c.stroke()
        if far == "door":
            src(c, "#2A3550"); rrect(c, vx - 70, vy - 110, 140, 200, 8); c.fill()
            src(c, C["paper"]); c.rectangle(vx - 60, vy - 80, 120, 50); c.fill()
            src(c, C["red"]); c.rectangle(vx - 60, vy - 80, 120, 10); c.fill()
            for j in range(3):
                src(c, C["ink"], 0.8); c.rectangle(vx - 50, vy - 62 + j * 10, 100 - j * 20, 5); c.fill()
            glow(c, vx, vy, 160, C["cool"], 0.25)
        # lamps on top
        for i in (1, 3, 5, 7):
            f = 0.78 ** i; lx, ly = vx, vy - 900 * f * 0.86
            glow(c, lx, ly + 20 * f, 260 * f, C["warm"], 0.45)
            src(c, "#FFE7B0"); c.arc(lx, ly + 10 * f, 22 * f, 0, 6.3); c.fill()
        # cables along the right wall: 3 lines converging to the vanishing point
        for k, col in enumerate(("#121212", "#1C1C1C", "#0E0E0E")):
            a = -0.22 + k * 0.12
            x0, y0 = vx + math.cos(a) * 860, vy + math.sin(a) * 860
            c.set_line_width(46 - k * 6); src(c, col)
            c.move_to(x0, y0); c.line_to(vx + math.cos(a) * 30, vy + math.sin(a) * 30); c.stroke()
            c.set_line_width(4); src(c, "#3E4A62", 0.7)
            c.move_to(x0, y0 - 14); c.line_to(vx + math.cos(a) * 30, vy + math.sin(a) * 30 - 1); c.stroke()
    with Layer(ctx, cam, 0.8) as c:
        # duckboard floor
        src(c, "#2A1E14"); c.move_to(-400, 1700); c.line_to(W + 400, 1700); c.line_to(vx + 40, vy + 80); c.line_to(vx - 40, vy + 80); c.close_path(); c.fill()
        for i in range(14):
            f = 0.78 ** i
            yy = vy + 80 + (1700 - vy - 80) * f
            hw = 40 + (W / 2 + 400) * f
            c.set_line_width(max(1, 10 * f)); src(c, "#140E08")
            c.move_to(vx - hw, yy); c.line_to(vx + hw, yy); c.stroke()
        src(c, "#000000", 0.5); c.rectangle(-400, 1700, W + 800, 600); c.fill()
        g = cairo.LinearGradient(0, 1640, 0, H)
        g.add_color_stop_rgba(0, *rgb("#000000", 0)); g.add_color_stop_rgba(1, *rgb("#000000", 0.6))
        c.set_source(g); c.rectangle(-400, 1640, W + 800, H); c.fill()


def bg_borderx(ctx, t, cam, sc):
    """Cut-away view across a sector border at night. Surface at y 760: West on the left (a warehouse with a white
    radar dome, chain-link fence), the border line at x 560 (striped post + red dashed line down through the earth),
    East on the right (a road with a street lamp; three telephone cables run under it at y≈840). The tunnel runs from
    the warehouse basement (x 200) under the border to below the cables (x 880) at y 1250–1330 (BELOW the subtitles'
    centre band is avoided: keep sc.tlabel short). sc.dig 0..1 = tunnel length (grows from sc.dig_from in 1.5 s);
    sc.tap -> tap chamber up to the cables with a pulsing yellow glow; sc.breach -> the road above the cables is dug
    open (red torch glow); sc.side_labels (default True) -> «ЗАПАД» / «ВОСТОК» tags; sc.tlabel -> text under tunnel."""
    sy = 760
    with Layer(ctx, cam, 0.0) as c:
        sky(c, "#060C1E", "#16264A"); stars(c, t, 60, 600, seed=21)
    with Layer(ctx, cam, 0.35) as c:
        skyline(c, t, 77, sy - 120, 60, 200, "#0D1830", win_p=0.12)
        # West: warehouse + radar dome
        src(c, "#24365C"); c.rectangle(40, sy - 230, 380, 230); c.fill()
        src(c, "#0A1222"); c.rectangle(40, sy - 240, 380, 16); c.fill()
        for k in range(4):
            src(c, C["win"], 0.25); c.rectangle(70 + k * 90, sy - 170, 50, 40); c.fill()
        src(c, "#0A1222"); c.rectangle(300, sy - 330, 16, 100); c.fill()
        src(c, "#DCE6F5"); c.arc(308, sy - 350, 62, math.pi, 2 * math.pi); c.fill()
        src(c, "#B9C5DB"); c.rectangle(246, sy - 352, 124, 18); c.fill()
        glow(c, 308, sy - 380, 120, C["cool"], 0.18)
        c.set_line_width(2); src(c, "#7D8CA8", 0.6)
        for xx in range(20, 540, 24):
            c.move_to(xx, sy - 60); c.line_to(xx + 24, sy); c.stroke(); c.move_to(xx + 24, sy - 60); c.line_to(xx, sy); c.stroke()
        # border post
        for j in range(6):
            src(c, C["red"] if j % 2 == 0 else "#F3EEE2"); c.rectangle(552, sy - 180 + j * 30, 18, 30); c.fill()
        # East: road + lamp
        src(c, "#1A2236"); c.rectangle(600, sy - 24, W - 560, 24); c.fill()
        src(c, "#F3EEE2", 0.5)
        for xx in range(620, W + 40, 90):
            c.rectangle(xx, sy - 14, 44, 5); c.fill()
        lamp_post(c, 980, sy - 24, t, 300)
        src(c, "#05090F"); c.rectangle(-400, sy - 6, W + 800, 12); c.fill()
        # earth
        src(c, "#2A1E16"); c.rectangle(-400, sy + 6, W + 800, H); c.fill()
        rnd = random.Random(9)
        for _ in range(150):
            src(c, "#3A2A1E", 0.9); c.arc(rnd.uniform(-100, W + 100), rnd.uniform(sy + 30, H), rnd.uniform(3, 10), 0, 6.3); c.fill()
        for k in range(5):
            src(c, "#20160F"); c.rectangle(-400, sy + 140 + k * 200, W + 800, 6); c.fill()
        # border line down through the earth
        c.set_line_width(6); src(c, C["red"], 0.85); c.set_dash([22, 16])
        c.move_to(561, sy); c.line_to(561, H); c.stroke(); c.set_dash([])
        # cables under the road
        for k in range(3):
            c.set_line_width(14); src(c, "#0A0A0A"); c.move_to(600, sy + 70 + k * 24); c.line_to(W + 400, sy + 70 + k * 24); c.stroke()
        # warehouse basement + shaft
        src(c, "#0B1220"); c.rectangle(80, sy + 10, 300, 170); c.fill()
        glow(c, 230, sy + 90, 130, C["warm"], 0.35)
        ty0, ty1 = 1250, 1330
        src(c, "#05080F"); c.rectangle(170, sy + 180, 70, ty1 - sy - 180); c.fill()
        x_start, x_end = 170, 900
        d0 = sc.get("dig_from", sc.get("dig", 1.0)); d1 = sc.get("dig", 1.0)
        d = d0 + (d1 - d0) * sm(min(1.0, t / 1.5))
        xe = x_start + (x_end - x_start) * d
        src(c, "#05080F"); c.rectangle(x_start, ty0, xe - x_start, ty1 - ty0); c.fill()
        c.set_line_width(5); src(c, "#7D8CA8", 0.8)
        for xx in range(int(x_start) + 40, int(xe) - 6, 46):
            c.move_to(xx, ty0); c.line_to(xx, ty1); c.stroke()           # steel rings
        src(c, "#5A6884"); c.rectangle(x_start, ty0, xe - x_start, 6); c.fill(); c.rectangle(x_start, ty1 - 6, xe - x_start, 6); c.fill()
        if d < 0.999:
            glow(c, xe, (ty0 + ty1) / 2, 70, C["warm"], 0.5)
        else:
            for xx in range(260, 880, 150):
                glow(c, xx, ty0 + 30, 40, C["warm"], 0.45)
        if sc.get("tap"):
            src(c, "#05080F"); c.rectangle(850, sy + 130, 80, ty0 - sy - 120); c.fill()
            c.set_line_width(4); src(c, C["yel"], 0.9)
            for k in range(3):
                c.move_to(870 + k * 20, sy + 80 + k * 24); c.line_to(870 + k * 20, ty0 + 20); c.stroke()
            glow(c, 890, sy + 100, 120 + 20 * math.sin(t * 6), C["yel"], 0.55)
        if sc.get("breach"):
            src(c, "#05080F"); c.move_to(820, sy - 4); c.line_to(960, sy - 4); c.line_to(930, sy + 130); c.line_to(850, sy + 130); c.close_path(); c.fill()
            src(c, "#3A2A1E"); c.move_to(780, sy); c.line_to(820, sy - 40); c.line_to(860, sy); c.close_path(); c.fill()
            c.move_to(930, sy); c.line_to(980, sy - 46); c.line_to(1020, sy); c.close_path(); c.fill()
            for k in range(2):
                glow(c, 860 + k * 60 + 15 * math.sin(t * 3 + k), sy + 70, 90, "#EAF4FF", 0.30 + 0.1 * math.sin(t * 5 + k))
        if sc.get("side_labels", True):
            for (txt, x, col) in (("ЗАПАД", 270, C["cool"]), ("ВОСТОК", 830, C["red"])):
                label(c, txt, x, 1560, 46, col, HEADF, stroke=6)
        if sc.get("tlabel"):
            label(c, sc["tlabel"], (x_start + xe) / 2, ty1 + 90, 60, C["yel"], HEADF, stroke=6)


BGS.update(spytunnel=bg_spytunnel, borderx=bg_borderx)
GROUND.update(spytunnel=1560, borderx=760)


# ---- night freighter (crime17 2026-12-15, Philby's escape from Beirut)

def pr_ship(c, x, y, s, t, o):
    """Night cargo ship in side view: long dark hull, bridge house with lit windows, a funnel with drifting smoke, cargo
    cranes, a red mast light; y = water line; o.move = px/s drift (to the right with dir 1), o.dir = 1|-1."""
    d = o.get("dir", 1)
    c.save(); c.translate(x + o.get("move", 0) * t * d, y + 4 * math.sin(t * 1.1)); c.scale(s * d, s)
    src(c, "#05080F")
    c.move_to(-520, -150); c.line_to(470, -150); c.line_to(540, -210); c.line_to(560, -210)
    c.line_to(480, 0); c.line_to(-470, 0); c.line_to(-540, -170); c.close_path(); c.fill()        # hull
    src(c, "#0B1426"); c.rectangle(-500, -150, 980, 14); c.fill()                                   # deck line
    src(c, "#070C18"); c.rectangle(-420, -330, 250, 180); c.fill(); c.rectangle(-390, -400, 190, 70); c.fill()   # bridge
    src(c, "#070C18"); c.move_to(-130, -150); c.line_to(-110, -420); c.line_to(-40, -420); c.line_to(-30, -150); c.close_path(); c.fill()  # funnel
    src(c, C["red"], 0.85); c.rectangle(-112, -400, 74, 22); c.fill()
    for i in range(6):                                                                                # smoke
        ph = (t * 0.35 + i / 6) % 1
        xx = -75 - 220 * ph; yy = -440 - 200 * ph
        g = cairo.RadialGradient(xx, yy, 0, xx, yy, 50 + 90 * ph)
        g.add_color_stop_rgba(0, 0.55, 0.6, 0.7, 0.35 * (1 - ph)); g.add_color_stop_rgba(1, 0.55, 0.6, 0.7, 0)
        c.set_source(g); c.arc(xx, yy, 50 + 90 * ph, 0, 6.3); c.fill()
    c.set_line_width(10); src(c, "#070C18")
    for mx in (80, 300):                                                                              # cranes
        c.move_to(mx, -150); c.line_to(mx, -470); c.stroke()
        c.move_to(mx, -440); c.line_to(mx + 150, -260); c.stroke()
    c.set_line_width(3)
    for mx in (80, 300):
        c.move_to(mx + 150, -260); c.line_to(mx + 150, -170); c.stroke()
    for i in range(5):                                                                                # lit windows
        src(c, C["yel"], 0.85); c.rectangle(-405 + i * 46, -300, 26, 22); c.fill()
    for i in range(3):
        src(c, C["yel"], 0.75); c.rectangle(-370 + i * 52, -385, 30, 20); c.fill()
    for i in range(9):                                                                                # portholes
        src(c, C["warm"], 0.55 + 0.3 * ((i * 7) % 3 == 0)); c.arc(-380 + i * 95, -85, 11, 0, 6.3); c.fill()
    glow(c, 300, -480, 40, C["red"], 0.65 if (t * 1.2) % 1 < 0.5 else 0.2)
    glow(c, -300, -330, 160, C["warm"], 0.15)
    src(c, "#E9F0FA", 0.4)                                                                            # foam
    for i in range(8):
        xx = -500 + i * 140 + 20 * math.sin(t * 3 + i)
        c.save(); c.translate(xx, -4); c.scale(1, 0.25); c.arc(0, 0, 40 + 10 * math.sin(t * 4 + i), 0, 6.3); c.restore(); c.fill()
    c.restore()


PROPS.update(ship=pr_ship)


# ---- dentist chair and Paris pharmacy (crime21 2026-12-15, Leopold Trepper)

def pr_dchair(c, x, y, s, t, o):
    """Old dentist's chair in side view (facing right with dir 1): reclining red leather back, headrest, leg rest,
    chrome pedestal, a round overhead lamp on an arm and an instrument tray; y = floor. o.lamp = False hides the lamp."""
    d = o.get("dir", 1)
    c.save(); c.translate(x, y); c.scale(s * d, s)
    if o.get("lamp", True):
        glow(c, 60, -560, 380, C["warm"], 0.28)
        c.set_line_width(16); src(c, "#6F84AD")
        c.move_to(-360, 0); c.line_to(-360, -980); c.line_to(40, -900); c.stroke()
        src(c, "#8FA3CA"); c.save(); c.translate(70, -860); c.rotate(0.5); c.scale(1, 0.6)
        c.arc(0, 0, 90, 0, 6.3); c.restore(); c.fill()
        src(c, C["win"]); c.save(); c.translate(84, -836); c.rotate(0.5); c.scale(1, 0.45)
        c.arc(0, 0, 64, 0, 6.3); c.restore(); c.fill()
        g = cairo.LinearGradient(0, -830, 0, -300); g.add_color_stop_rgba(0, *rgb(C["win"], 0.35)); g.add_color_stop_rgba(1, *rgb(C["win"], 0))
        c.set_source(g); c.move_to(30, -840); c.line_to(140, -820); c.line_to(260, -300); c.line_to(-180, -300); c.close_path(); c.fill()
    src(c, "#5A6E96")
    c.move_to(-60, 0); c.line_to(60, 0); c.line_to(30, -260); c.line_to(-30, -260); c.close_path(); c.fill()  # pedestal
    rrect(c, -140, -16, 280, 20, 8); c.fill()
    src(c, "#9A3348")
    c.move_to(-170, -300); c.line_to(150, -300); c.line_to(150, -240); c.line_to(-170, -240); c.close_path(); c.fill()  # seat
    c.move_to(-170, -280); c.line_to(-270, -600); c.line_to(-200, -620); c.line_to(-105, -290); c.close_path(); c.fill()  # back
    rrect(c, -315, -705, 110, 86, 28); c.fill()                                                          # headrest
    c.move_to(150, -300); c.line_to(310, -130); c.line_to(255, -95); c.line_to(110, -250); c.close_path(); c.fill()  # leg rest
    src(c, "#C9566C", 0.9); c.rectangle(-165, -300, 310, 10); c.fill()
    c.set_line_width(8); src(c, "#6F84AD"); c.move_to(250, -320); c.line_to(250, -500); c.stroke()          # tray arm
    src(c, "#B8C7E4"); rrect(c, 170, -520, 170, 24, 6); c.fill()
    c.set_line_width(4); src(c, "#FFFFFF")
    for i in range(3):
        c.move_to(190 + i * 45, -526); c.line_to(222 + i * 45, -534); c.stroke()
    c.restore()


def pr_pharmacy(c, x, y, s, t, o):
    """Paris pharmacy front at night (y = pavement): dark shop with a lit window, a blinking green cross sign, the word
    PHARMACIE, the main door in front; o.back = True draws a second, half-open back door on the right (lit gap)."""
    c.save(); c.translate(x, y); c.scale(s, s)
    src(c, "#0C1528"); c.rectangle(-420, -760, 840, 760); c.fill()
    src(c, "#14203A"); c.rectangle(-440, -800, 880, 60); c.fill()
    label(c, "PHARMACIE", 0, -760, 50, "#7CE3A2", HEADF, shadow=False)
    on = 0.95 if (t * 1.3) % 1 < 0.75 else 0.45
    glow(c, -330, -900, 140, "#3FD47A", 0.35 * on)
    src(c, "#3FD47A", on); c.rectangle(-360, -960, 60, 160); c.fill(); c.rectangle(-410, -910, 160, 60); c.fill()
    g = cairo.LinearGradient(0, -640, 0, -200); g.add_color_stop_rgba(0, *rgb(C["win"], 0.85)); g.add_color_stop_rgba(1, *rgb(C["warm"], 0.55))
    c.set_source(g); c.rectangle(-380, -640, 360, 420); c.fill()
    src(c, "#0C1528"); c.rectangle(-206, -640, 12, 420); c.fill(); c.rectangle(-380, -440, 360, 10); c.fill()
    for i in range(4):                                                                       # jars on the shelves
        src(c, ["#3FD47A", "#E5262A", "#86B6FF", "#FFC83D"][i], 0.8)
        c.arc(-340 + i * 90, -470, 22, 0, 6.3); c.fill(); c.arc(-330 + i * 90, -260, 22, 0, 6.3); c.fill()
    src(c, "#060B16"); c.rectangle(40, -560, 200, 560); c.fill()                              # main door
    src(c, C["warm"], 0.55); c.rectangle(60, -540, 160, 200); c.fill()
    if o.get("back"):
        src(c, "#060B16"); c.rectangle(300, -520, 110, 520); c.fill()
        op = o.get("open", 0.35 + 0.1 * math.sin(t * 2))
        src(c, C["warm"], 0.85); c.rectangle(305, -510, 100 * op, 510); c.fill()
    c.restore()


PROPS.update(dchair=pr_dchair, pharmacy=pr_pharmacy)


def pr_goldbars(c, x, y, s, t, o):
    """Pyramid stack of shiny gold ingots (trapezoid bars) with a sweeping glint; y = bottom; o.n = bottom-row count
    (default 4); o.stamp = text engraved on the top bar (e.g. "999.9")."""
    c.save(); c.translate(x, y); c.scale(s, s)
    n = int(o.get("n", 4)); bw, bh = 150, 58
    glow(c, 0, -bh * n / 2, 120 + 60 * n, C["yel"], 0.16)
    rows = [(r, n - r) for r in range(n)]
    for r, k in rows:
        y0 = -r * (bh - 6)
        for i in range(k):
            cx = (i - (k - 1) / 2) * (bw + 8)
            c.move_to(cx - bw / 2, y0); c.line_to(cx + bw / 2, y0)
            c.line_to(cx + bw / 2 - 22, y0 - bh); c.line_to(cx - bw / 2 + 22, y0 - bh); c.close_path()
            g = cairo.LinearGradient(0, y0 - bh, 0, y0)
            g.add_color_stop_rgba(0, *rgb("#FFE38A")); g.add_color_stop_rgba(0.5, *rgb("#E7B53A")); g.add_color_stop_rgba(1, *rgb("#9C6E14"))
            c.set_source(g); c.fill()
            src(c, "#FFF4C8", 0.8); c.rectangle(cx - bw / 2 + 26, y0 - bh + 6, bw - 52, 6); c.fill()
    if o.get("stamp"):
        top = -(n - 1) * (bh - 6)
        label(c, o["stamp"], 0, top - bh / 2 + 10, 24, "#7A5410", HEADF, shadow=False)
    gx = ((t * 0.6) % 1.6 - 0.3) * (bw + 8) * n
    c.save(); c.rectangle(-(bw + 8) * n / 2, -bh * n, (bw + 8) * n, bh * n + 4); c.clip()
    src(c, "#FFFFFF", 0.22); c.move_to(gx - (bw + 8) * n / 2, 0); c.line_to(gx - (bw + 8) * n / 2 + 40, 0)
    c.line_to(gx - (bw + 8) * n / 2 + 120, -bh * n); c.line_to(gx - (bw + 8) * n / 2 + 80, -bh * n); c.close_path(); c.fill()
    c.restore()
    c.restore()


PROPS.update(goldbars=pr_goldbars)


def pr_cheese(c, x, y, s, t, o):
    """Pyramid stack of clothbound cheddar wheels (side view: cylinders with cloth texture); y = bottom;
    o.n = bottom-row count (default 3); o.cut = draw a cut-out wedge on the top wheel."""
    c.save(); c.translate(x, y); c.scale(s, s)
    n = int(o.get("n", 3)); ww, wh, eh = 170, 96, 22
    glow(c, 0, -wh * n / 2, 120 + 60 * n, C["warm"], 0.14)
    for r in range(n):
        k = n - r; y0 = -r * (wh + eh - 4)
        for i in range(k):
            cx = (i - (k - 1) / 2) * (ww + 10)
            # body
            g = cairo.LinearGradient(cx - ww / 2, 0, cx + ww / 2, 0)
            g.add_color_stop_rgba(0, *rgb("#B5761C")); g.add_color_stop_rgba(0.45, *rgb("#F2C14E")); g.add_color_stop_rgba(1, *rgb("#9A6114"))
            c.set_source(g); c.rectangle(cx - ww / 2, y0 - wh, ww, wh); c.fill()
            c.save(); c.translate(cx, y0); c.scale(1, eh / (ww / 2)); c.arc(0, 0, ww / 2, 0, math.pi); c.restore()
            c.set_source(g); c.fill()
            # cloth lines
            src(c, "#6B4E25", 0.35); c.set_line_width(2)
            for j in range(1, 6):
                yy = y0 - wh * j / 6; c.move_to(cx - ww / 2 + 4, yy); c.line_to(cx + ww / 2 - 4, yy); c.stroke()
            # top
            c.save(); c.translate(cx, y0 - wh); c.scale(1, eh / (ww / 2)); c.arc(0, 0, ww / 2, 0, 2 * math.pi); c.restore()
            src(c, "#FFE9A8"); c.fill()
            if o.get("cut") and r == n - 1:
                c.save(); c.translate(cx, y0 - wh); c.scale(1, eh / (ww / 2))
                c.move_to(0, 0); c.arc(0, 0, ww / 2, -0.2, 0.9); c.close_path(); c.restore()
                src(c, "#F6D16A"); c.fill()
    c.restore()


PROPS.update(cheese=pr_cheese)


# ---- golden Dacian helmet, gold spiral bracelet, glass museum case (crime17 2026-12-16, Drents Museum heist)

def _goldgrad(x0, x1):
    g = cairo.LinearGradient(x0, 0, x1, 0)
    g.add_color_stop_rgba(0, *rgb("#9C6E14")); g.add_color_stop_rgba(0.45, *rgb("#FFE38A")); g.add_color_stop_rgba(1, *rgb("#8A5E10"))
    return g


def pr_helmet(c, x, y, s, t, o):
    """Ancient golden helmet (rounded dome, two big eyes on the front, ornamental bands, cheek guards); y = bottom.
    o.dent -> a dark dent mark; o.glow (default True)."""
    c.save(); c.translate(x, y); c.scale(s, s)
    if o.get("glow", True):
        glow(c, 0, -170, 300, C["yel"], 0.30 + 0.06 * math.sin(t * 3))
    g = _goldgrad(-170, 170)
    # cheek guards
    for sx in (-1, 1):
        c.set_source(g); c.move_to(sx * 150, -120); c.line_to(sx * 175, 40); c.line_to(sx * 95, 30); c.line_to(sx * 100, -110); c.close_path(); c.fill()
        src(c, "#7A5410", 0.5); c.set_line_width(4); c.move_to(sx * 140, -80); c.line_to(sx * 160, 20); c.stroke()
    # dome
    c.set_source(g); c.move_to(-160, -40); c.line_to(-160, -200); c.curve_to(-160, -360, 160, -360, 160, -200); c.line_to(160, -40)
    c.curve_to(60, -20, -60, -20, -160, -40); c.close_path(); c.fill()
    # bands
    src(c, "#7A5410", 0.7); c.set_line_width(6)
    for yy in (-70, -110):
        c.move_to(-160, yy); c.curve_to(-60, yy + 14, 60, yy + 14, 160, yy); c.stroke()
    src(c, "#7A5410", 0.55); c.set_line_width(3)
    for i in range(9):
        xx = -140 + i * 35
        c.arc(xx, -90, 9, 0, 6.3); c.stroke()
    # eyes
    for sx in (-1, 1):
        cx_, cy_ = sx * 62, -190
        src(c, "#FFF1B8"); c.save(); c.translate(cx_, cy_); c.scale(1, 0.55); c.arc(0, 0, 46, 0, 6.3); c.restore(); c.fill()
        src(c, "#7A5410"); c.set_line_width(5); c.save(); c.translate(cx_, cy_); c.scale(1, 0.55); c.arc(0, 0, 46, 0, 6.3); c.restore(); c.stroke()
        src(c, "#5A3A08"); c.arc(cx_, cy_, 15, 0, 6.3); c.fill()
        c.set_line_width(4)
        for k in range(5):
            a = math.pi + 0.35 + k * 0.6
            c.move_to(cx_ + 50 * math.cos(a), cy_ + 30 * math.sin(a)); c.line_to(cx_ + 66 * math.cos(a), cy_ + 42 * math.sin(a)); c.stroke()
    # shine
    src(c, "#FFFFFF", 0.35); c.move_to(-110, -260); c.curve_to(-80, -310, -20, -320, 20, -318); c.set_line_width(10); c.stroke()
    if o.get("dent"):
        src(c, "#5A3A08", 0.75); c.save(); c.translate(100, -270); c.rotate(0.5); c.scale(1, 0.45); c.arc(0, 0, 34, 0, 6.3); c.restore(); c.fill()
        src(c, "#FFE38A", 0.6); c.set_line_width(3); c.save(); c.translate(100, -270); c.rotate(0.5); c.scale(1, 0.45); c.arc(0, 0, 34, 3.4, 5.9); c.restore(); c.stroke()
    c.restore()


def pr_bracelet(c, x, y, s, t, o):
    """Gold spiral bracelet (coil seen from the side, snake-head ends); y = bottom; o.missing -> dashed outline + «?»."""
    c.save(); c.translate(x, y); c.scale(s, s)
    if o.get("missing"):
        c.set_dash([14, 10]); src(c, "#FFFFFF", 0.7); c.set_line_width(5)
        c.save(); c.translate(0, -90); c.scale(1, 0.55); c.arc(0, 0, 120, 0, 6.3); c.restore(); c.stroke(); c.set_dash([])
        label(c, "?", 0, -60, 120, C["red"], HEADF, shadow=False)
        c.restore(); return
    glow(c, 0, -90, 200, C["yel"], 0.25)
    g = _goldgrad(-130, 130)
    if o.get("style") == "band":
        # solid gold band (Egyptian, 21st dynasty) with spherical lapis lazuli beads on the front
        for yy in (-60, -110):
            c.save(); c.translate(0, yy); c.scale(1, 0.38); c.arc(0, 0, 125, 0, 6.3); c.restore()
            c.set_source(g); c.set_line_width(30); c.stroke()
        c.set_source(g); c.rectangle(-125, -110, 250, 50); c.fill()
        c.save(); c.translate(0, -60); c.scale(1, 0.38); c.arc(0, 0, 125, 0, 3.15); c.restore(); c.set_source(g); c.fill()
        for i, bx in enumerate((-70, 0, 70)):
            by = -62 + (8 if i != 1 else 18)
            src(c, "#1B3FA8"); c.arc(bx, by, 22, 0, 6.3); c.fill()
            src(c, "#6F95FF", 0.8); c.arc(bx - 7, by - 7, 7, 0, 6.3); c.fill()
            src(c, "#E8C25A", 0.9); c.set_line_width(3); c.arc(bx, by, 22, 0, 6.3); c.stroke()
        c.restore(); return
    for i in range(6):
        yy = -30 - i * 24
        c.save(); c.translate(0, yy); c.scale(1, 0.32); c.arc(0, 0, 120, 0, 6.3); c.restore()
        c.set_source(g); c.set_line_width(16); c.stroke()
    for sx, yy in ((-1, -20), (1, -160)):
        c.set_source(g); c.save(); c.translate(sx * 128, yy); c.scale(1.3, 0.8); c.arc(0, 0, 18, 0, 6.3); c.restore(); c.fill()
    c.restore()


def pr_vitrine(c, x, y, s, t, o):
    """Museum glass case on a pedestal; y = bottom; o.item = helmet|bracelet|none; o.broken -> cracked/shattered glass."""
    c.save(); c.translate(x, y); c.scale(s, s)
    src(c, "#1A2440"); c.rectangle(-170, -360, 340, 360); c.fill()
    src(c, "#26335A"); c.rectangle(-170, -360, 340, 24); c.fill()
    item = o.get("item", "helmet")
    if item == "helmet":
        pr_helmet(c, 0, -370, 0.6, t, {"glow": True})
    elif item == "bracelet":
        for i, xx in enumerate((-90, 0, 90)):
            pr_bracelet(c, xx, -380, 0.32, t, {})
    elif item == "nugget":
        pr_nugget(c, 0, -372, 0.85, t, {})
    elif item == "nuggets":
        pr_nugget(c, 0, -372, 0.55, t, {"n": 3})
    else:
        _vitrine_item(c, item, t)
    # glass box
    src(c, "#BFE3FF", 0.10); c.rectangle(-190, -720, 380, 360); c.fill()
    src(c, "#DFF2FF", 0.55); c.set_line_width(4); c.rectangle(-190, -720, 380, 360); c.stroke()
    if o.get("broken"):
        src(c, "#FFFFFF", 0.85); c.set_line_width(3)
        cx_, cy_ = 30, -560; rnd = random.Random(9)
        for k in range(11):
            a = k * 0.57 + rnd.uniform(-0.2, 0.2); r = rnd.uniform(90, 200)
            c.move_to(cx_, cy_); c.line_to(cx_ + r * math.cos(a), cy_ + r * math.sin(a)); c.stroke()
        for k in range(14):
            src(c, "#DFF2FF", 0.8); xx = rnd.uniform(-180, 180); c.move_to(xx, -4); c.line_to(xx + 16, -12); c.line_to(xx + 6, -22); c.close_path(); c.fill()
    else:
        src(c, "#FFFFFF", 0.25); c.move_to(-160, -700); c.line_to(-110, -700); c.line_to(-180, -560); c.line_to(-180, -620); c.close_path(); c.fill()
    c.restore()




def pr_porcelain(c, x, y, s, t, o):
    """Blue-and-white Chinese porcelain; y = bottom; o.kind = vase|plate (plate stands on a small stand)."""
    c.save(); c.translate(x, y); c.scale(s, s)
    white, blue, dark = "#F2F4F8", "#2B4FA8", "#1A2F6B"
    if o.get("kind", "vase") == "plate":
        src(c, "#5A3A22"); c.move_to(-60, 0); c.line_to(60, 0); c.line_to(35, -40); c.line_to(-35, -40); c.close_path(); c.fill()
        cy = -170; R = 150
        glow(c, 0, cy, 260, "#9FC2FF", 0.12)
        src(c, white); c.arc(0, cy, R, 0, 2 * math.pi); c.fill()
        src(c, blue); c.set_line_width(14); c.arc(0, cy, R - 14, 0, 2 * math.pi); c.stroke()
        c.set_line_width(5); c.arc(0, cy, R - 40, 0, 2 * math.pi); c.stroke()
        # central lotus / waves
        for k in range(8):
            a = k * math.pi / 4 + t * 0.0
            src(c, blue); c.save(); c.translate(0, cy); c.rotate(a)
            c.move_to(0, 0); c.curve_to(22, -30, 18, -70, 0, -88); c.curve_to(-18, -70, -22, -30, 0, 0); c.fill(); c.restore()
        src(c, dark); c.arc(0, cy, 22, 0, 2 * math.pi); c.fill()
        src(c, "#FFFFFF", 0.5); c.arc(-60, cy - 70, 26, 0, 2 * math.pi); c.fill()
    else:
        glow(c, 0, -170, 260, "#9FC2FF", 0.12)
        def body():
            c.move_to(-50, 0); c.curve_to(-140, -60, -150, -210, -70, -280)
            c.curve_to(-40, -300, -40, -330, -60, -350); c.line_to(60, -350)
            c.curve_to(40, -330, 40, -300, 70, -280); c.curve_to(150, -210, 140, -60, 50, 0); c.close_path()
        src(c, white); body(); c.fill()
        c.save(); body(); c.clip()
        src(c, blue); c.rectangle(-160, -255, 320, 14); c.fill(); c.rectangle(-160, -40, 320, 12); c.fill()
        for k in range(5):
            xx = -100 + k * 50
            c.move_to(xx, -90); c.curve_to(xx - 20, -140, xx + 30, -180, xx + 10, -220); c.set_line_width(9); c.stroke()
            c.arc(xx + 10, -150, 14, 0, 2 * math.pi); c.fill()
        src(c, dark); c.rectangle(-70, -350, 140, 16); c.fill()
        c.restore()
        src(c, "#FFFFFF", 0.45); c.move_to(-95, -230); c.curve_to(-115, -170, -110, -110, -80, -60); c.set_line_width(10); c.stroke()
    c.restore()


def _vitrine_item(c, item, t):
    if item == "vase":
        pr_porcelain(c, 0, -362, 0.85, t, {"kind": "vase"})
        return True
    if item == "plates":
        pr_porcelain(c, -95, -362, 0.48, t, {"kind": "plate"})
        pr_porcelain(c, 95, -362, 0.48, t, {"kind": "plate"})
        pr_porcelain(c, 0, -362, 0.5, t, {"kind": "vase"})
        return True
    return False

PROPS.update(helmet=pr_helmet, bracelet=pr_bracelet, vitrine=pr_vitrine, porcelain=pr_porcelain)


# ============================================================ crime21 2026-12-16 (New Orleans jail escape, 2025): a jail cell
# with a steel sink-toilet combo, the hole behind it, graffiti on the wall; a steel combo prop

def _combo(c, x, base, s=1.0, tilt=0.0):
    """Stainless sink-toilet combo unit (front view), bottom-centre at (x, base)."""
    c.save(); c.translate(x, base); c.rotate(math.radians(tilt)); c.scale(s, s)
    g = cairo.LinearGradient(-130, 0, 130, 0)
    g.add_color_stop_rgb(0, *hexc("#6F7C93")[:3]); g.add_color_stop_rgb(0.45, *hexc("#C9D3E3")[:3])
    g.add_color_stop_rgb(1, *hexc("#56627A")[:3])
    c.set_source(g); rrect(c, -130, -470, 260, 470, 18); c.fill()
    src(c, "#2B3447"); rrect(c, -95, -430, 190, 70, 30); c.fill()          # sink bowl
    src(c, "#D9E2F0"); c.rectangle(-8, -462, 16, 36); c.fill()             # tap
    src(c, "#2B3447"); c.arc(0, -150, 92, math.pi, 2 * math.pi); c.fill()    # toilet bowl opening
    src(c, "#3E4A62"); c.rectangle(-110, -150, 220, 14); c.fill()
    src(c, "#9AA7C0", 0.6); c.rectangle(-122, -300, 6, 250); c.fill()
    c.restore()


def bg_cell(ctx, t, cam, sc):
    """Jail cell interior: cinder-block wall, steel bunk on the left, sink-toilet combo (x≈620) against the back wall,
    bars of the sliding door on the right (ground 1660). sc.hole -> combo pulled off, a dark hole with cut bars behind;
    sc.graffiti = text sprayed above the hole with an arrow down; sc.door_open -> the sliding door is pushed aside."""
    hole = sc.get("hole", False); gtxt = sc.get("graffiti", ""); dopen = sc.get("door_open", False)
    with Layer(ctx, cam, 0.0) as c:
        src(c, "#2A3346"); c.rectangle(-400, -400, W + 800, 2100); c.fill()
        for r, yy in enumerate(range(-400, 1660, 90)):
            off = 0 if r % 2 else 90
            for xx in range(-400 + off, W + 400, 180):
                src(c, "#323C52"); c.rectangle(xx + 4, yy + 4, 172, 82); c.fill()
        glow(c, 540, 300, 900, "#9FB6DA", 0.10)
    with Layer(ctx, cam, 0.4) as c:
        # bunk
        src(c, "#1B2233"); c.rectangle(40, 1250, 420, 40); c.fill(); c.rectangle(60, 1290, 20, 370); c.fill(); c.rectangle(420, 1290, 20, 370); c.fill()
        src(c, "#E7742B", 0.85); rrect(c, 50, 1200, 400, 56, 18); c.fill()   # orange blanket
        cx, base = 640, 1660
        if hole:
            src(c, "#05070C"); c.move_to(cx - 120, 1580)
            for k, (dx, dy) in enumerate(((-130, 1380), (-90, 1250), (0, 1215), (95, 1245), (135, 1390), (120, 1580))):
                c.line_to(cx + dx, dy)
            c.close_path(); c.fill()
            glow(c, cx, 1420, 220, "#000000", 0.5)
            c.set_line_width(14); src(c, "#7D8AA3")
            for k, bx in enumerate((-70, -20, 30, 80)):
                if k in (1, 2):   # cut bars: stubs only
                    c.move_to(cx + bx, 1230); c.line_to(cx + bx, 1290); c.stroke(); c.move_to(cx + bx, 1530); c.line_to(cx + bx, 1580); c.stroke()
                    src(c, C["yel"], 0.9); c.arc(cx + bx, 1292, 6, 0, 6.3); c.fill(); src(c, "#7D8AA3")
                else:
                    c.move_to(cx + bx, 1235); c.line_to(cx + bx, 1580); c.stroke()
            src(c, "#9AA7C0", 0.5)
            for k in range(9):
                rr = random.Random(k)
                c.rectangle(cx - 200 + rr.uniform(0, 400), 1610 + rr.uniform(0, 40), rr.uniform(12, 30), rr.uniform(8, 18)); c.fill()
            _combo(c, cx + 300, 1665, 0.55, 78)
        else:
            _combo(c, cx, base, 0.8)
        if gtxt:
            c.save(); c.translate(cx - 40, 860); c.rotate(math.radians(-7))
            label(c, gtxt, 0, 0, 84, "#E8F0FF", HEADF, a=0.92, shadow=False)
            c.restore()
            c.set_line_width(12); src(c, "#E8F0FF", 0.92); c.set_line_cap(cairo.LINE_CAP_ROUND)
            c.move_to(cx + 190, 900); c.curve_to(cx + 260, 1000, cx + 200, 1120, cx + 110, 1170); c.stroke()
            c.move_to(cx + 110, 1170); c.line_to(cx + 165, 1165); c.stroke(); c.move_to(cx + 110, 1170); c.line_to(cx + 135, 1120); c.stroke()
    with Layer(ctx, cam, 0.8) as c:
        ground(c, 1660, "#0A0F1A", "#1E2638")
        shift = 300 * sm(dopen if isinstance(dopen, (int, float)) and not isinstance(dopen, bool) else (1 if dopen else 0))
        c.set_line_width(22); src(c, "#4E5A72")
        for k in range(5):
            bx = 900 + k * 60 + shift
            c.move_to(bx, -300); c.line_to(bx, 1700); c.stroke()
        src(c, "#3A4459"); c.rectangle(880 + shift, 700, 300, 26); c.fill(); c.rectangle(880 + shift, 1100, 300, 26); c.fill()


def pr_toilet(c, x, y, s, t, o):
    """Steel sink-toilet combo, y = bottom; o.tilt degrees."""
    _combo(c, x, y, s, o.get("tilt", 0))


PROPS.update(toilet=pr_toilet)
BGS.update(cell=bg_cell)
GROUND.update(cell=1660)


# ============================================================ YouTube 2026-12-17 batch B: gold nugget (Paris museum theft),
# tarantula (Lima airport smuggling), heart (fake-celebrity romance scam)

def _nugget_shape(c, rnd, r):
    pts = []
    k = 11
    for i in range(k):
        a = 2 * math.pi * i / k
        rr = r * rnd.uniform(0.72, 1.08)
        pts.append((rr * math.cos(a) * 1.25, rr * math.sin(a) * 0.85))
    c.move_to((pts[-1][0] + pts[0][0]) / 2, (pts[-1][1] + pts[0][1]) / 2)
    for i in range(k):
        p, q = pts[i], pts[(i + 1) % k]
        c.curve_to(p[0], p[1], p[0], p[1], (p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
    c.close_path()


def pr_nugget(c, x, y, s, t, o):
    """Lumpy native-gold nuggets with a sweeping glint; y = bottom; o.n = count (1 = one big nugget, default 1);
    o.melted -> flat, poured gold blobs instead; o.missing -> dashed outline + «?»."""
    c.save(); c.translate(x, y); c.scale(s, s)
    n = int(o.get("n", 1))
    if o.get("missing"):
        c.set_dash([14, 10]); src(c, "#FFFFFF", 0.7); c.set_line_width(5)
        _nugget_shape(c, random.Random(3), 120); c.stroke(); c.set_dash([])
        label(c, "?", 0, -10, 130, C["red"], HEADF, shadow=False)
        c.restore(); return
    glow(c, 0, -80, 220 + 40 * n, C["yel"], 0.20)
    rnd = random.Random(int(o.get("seed", 7)))
    if n == 1:
        spots = [(0, -110, 130)]
    else:
        spots = []
        for i in range(n):
            cx = (i - (n - 1) / 2) * 150 + rnd.uniform(-20, 20)
            spots.append((cx, -60 - rnd.uniform(0, 30), rnd.uniform(55, 80)))
    for (cx, cy, r) in spots:
        c.save(); c.translate(cx, cy)
        if o.get("melted"):
            c.scale(1.4, 0.45)
        g = cairo.RadialGradient(-r * 0.35, -r * 0.4, r * 0.1, 0, 0, r * 1.3)
        g.add_color_stop_rgba(0, *rgb("#FFF1B0")); g.add_color_stop_rgba(0.35, *rgb("#F2C14E"))
        g.add_color_stop_rgba(0.8, *rgb("#B5821E")); g.add_color_stop_rgba(1, *rgb("#7A5210"))
        _nugget_shape(c, rnd, r); c.set_source(g); c.fill_preserve()
        src(c, "#5C3D0A", 0.6); c.set_line_width(3); c.stroke()
        # pits / dents
        for j in range(5):
            src(c, "#8A5E14", 0.55)
            c.arc(rnd.uniform(-r * 0.7, r * 0.7), rnd.uniform(-r * 0.4, r * 0.4), rnd.uniform(5, 12), 0, 6.3); c.fill()
        # glint
        gx = ((t * 0.7 + cx * 0.001) % 1.6 - 0.3) * r * 2 - r
        src(c, "#FFFFFF", 0.55); c.arc(gx * 0.5, -r * 0.35, r * 0.12, 0, 6.3); c.fill()
        c.restore()
    c.restore()


def pr_spider(c, x, y, s, t, o):
    """Hairy tarantula seen from above, legs twitching; y = centre; o.bag -> inside a small taped plastic bag;
    o.n -> a grid of n small bagged spiders (packets)."""
    n = int(o.get("n", 1))
    if n > 1:
        cols = min(n, 4); rows = (n + cols - 1) // cols
        for i in range(n):
            cx = x + (i % cols - (cols - 1) / 2) * 190 * s
            cy = y + (i // cols - (rows - 1) / 2) * 190 * s
            pr_spider(c, cx, cy, s * 0.42, t + i * 0.37, {"bag": True})
        return
    c.save(); c.translate(x, y); c.scale(s, s)
    if o.get("bag"):
        src(c, "#DFF2FF", 0.16); rrect(c, -210, -210, 420, 420, 30); c.fill()
        src(c, "#DFF2FF", 0.55); c.set_line_width(5); rrect(c, -210, -210, 420, 420, 30); c.stroke()
        src(c, "#E9D9A6", 0.85); c.rectangle(-210, -228, 420, 34); c.fill()           # tape
    leg_col = "#2A1A12"; hair = "#6B4A2F"
    for side in (-1, 1):
        for k in range(4):
            a0 = math.radians(-60 + k * 38) + 0.06 * math.sin(t * 9 + k * 1.7 + side)
            bx, by = 0, -20 + k * 14
            kx = bx + side * 120 * math.cos(a0); ky = by + 120 * math.sin(a0) - 30
            fx = kx + side * 90 * math.cos(a0 + 0.5); fy = ky + 110 * math.sin(a0 + 0.5) + 40
            src(c, leg_col); c.set_line_width(26); c.set_line_cap(cairo.LINE_CAP_ROUND)
            c.move_to(bx, by); c.line_to(kx, ky); c.line_to(fx, fy); c.stroke()
            src(c, hair, 0.7); c.set_line_width(4)
            for j in range(6):
                u = j / 6; px = bx + (kx - bx) * u; py = by + (ky - by) * u
                c.move_to(px, py); c.line_to(px + side * 10, py - 14); c.stroke()
    # abdomen
    g = cairo.RadialGradient(0, 90, 10, 0, 90, 110)
    g.add_color_stop_rgba(0, *rgb("#8A5A34")); g.add_color_stop_rgba(1, *rgb("#2A1A12"))
    c.save(); c.translate(0, 90); c.scale(1, 1.15); c.arc(0, 0, 95, 0, 6.3); c.restore(); c.set_source(g); c.fill()
    # cephalothorax
    src(c, "#3B2618"); c.save(); c.translate(0, -40); c.scale(1, 0.9); c.arc(0, 0, 72, 0, 6.3); c.restore(); c.fill()
    src(c, "#C9A37A", 0.5); c.arc(0, -40, 22, 0, 6.3); c.fill()
    for ex in (-12, 12):
        src(c, "#E5262A", 0.9); c.arc(ex, -92, 7, 0, 6.3); c.fill()
    c.restore()


def pr_heart(c, x, y, s, t, o):
    """Big glossy red heart, pulsing; y = centre; o.broken -> cracked in two halves drifting apart."""
    c.save(); c.translate(x, y)
    p = 1 + 0.06 * max(0, math.sin(t * 7)) if not o.get("broken") else 1
    c.scale(s * p, s * p)
    glow(c, 0, 0, 300, C["red"], 0.22)

    def half(side, dx):
        c.save(); c.translate(dx * side, 0)
        c.move_to(0, -90)
        if side < 0:
            c.curve_to(-40, -170, -190, -160, -180, -40); c.curve_to(-170, 50, -60, 120, 0, 190)
        else:
            c.curve_to(40, -170, 190, -160, 180, -40); c.curve_to(170, 50, 60, 120, 0, 190)
        c.line_to(side * 18, 120); c.line_to(-side * 10, 60); c.line_to(side * 16, 0); c.line_to(-side * 6, -60)
        c.close_path()
        g = cairo.LinearGradient(0, -170, 0, 190)
        g.add_color_stop_rgba(0, *rgb("#FF5A5F")); g.add_color_stop_rgba(1, *rgb("#9E0F14"))
        c.set_source(g); c.fill()
        c.restore()
    if o.get("broken"):
        d = 10 + 40 * min(1, t / 0.8)
        half(-1, d); half(1, d)
    else:
        c.move_to(0, -90); c.curve_to(40, -170, 190, -160, 180, -40); c.curve_to(170, 50, 60, 120, 0, 190)
        c.curve_to(-60, 120, -170, 50, -180, -40); c.curve_to(-190, -160, -40, -170, 0, -90); c.close_path()
        g = cairo.LinearGradient(0, -170, 0, 190)
        g.add_color_stop_rgba(0, *rgb("#FF5A5F")); g.add_color_stop_rgba(1, *rgb("#9E0F14"))
        c.set_source(g); c.fill()
        src(c, "#FFFFFF", 0.45); c.save(); c.translate(-90, -80); c.rotate(-0.6); c.scale(1, 0.55); c.arc(0, 0, 34, 0, 6.3); c.restore(); c.fill()
    c.restore()


PROPS.update(nugget=pr_nugget, spider=pr_spider, heart=pr_heart)


# ---- solid-gold toilet, sledgehammer, burst pipe, sweatpants with gold dust (crime17 2026-12-17, Blenheim gold toilet)

def _gtoilet_path(c):
    # bowl seen in 3/4 front view: tank on top, seat, bowl, pedestal
    c.new_path()
    rrect(c, -130, -470, 260, 170, 22)                       # tank
    c.new_sub_path(); c.save(); c.translate(0, -250); c.scale(1, 0.36); c.arc(0, 0, 175, 0, 6.3); c.restore()  # seat rim
    c.new_sub_path(); c.move_to(-170, -250); c.curve_to(-165, -120, -90, -70, -70, -40); c.line_to(-95, 0); c.line_to(95, 0)
    c.line_to(70, -40); c.curve_to(90, -70, 165, -120, 170, -250); c.close_path()


def pr_goldtoilet(c, x, y, s, t, o):
    """Solid-gold toilet (tank, open lid, seat, bowl, pedestal) with a sweeping glint; y = floor.
    o.missing -> only a dashed outline + red «?»; o.pipe -> a wall pipe behind it; o.glow (default True)."""
    c.save(); c.translate(x, y); c.scale(s, s)
    if o.get("missing"):
        c.set_dash([16, 12]); src(c, "#FFFFFF", 0.75); c.set_line_width(6); _gtoilet_path(c); c.stroke(); c.set_dash([])
        label(c, "?", 0, -200, 170, C["red"], HEADF, shadow=False)
        c.restore(); return
    if o.get("glow", True):
        glow(c, 0, -240, 360, C["yel"], 0.28 + 0.06 * math.sin(t * 3))
    if o.get("pipe"):
        src(c, "#8A8F99"); c.rectangle(-18, -720, 36, 260); c.fill()
    g = _goldgrad(-180, 180)
    # tank + lid (lid standing up behind the seat)
    c.set_source(g); rrect(c, -130, -470, 260, 170, 22); c.fill()
    src(c, "#7A5410", 0.6); c.set_line_width(4); rrect(c, -130, -470, 260, 170, 22); c.stroke()
    c.set_source(g); rrect(c, -150, -500, 300, 40, 14); c.fill()
    src(c, "#FFF1B8"); rrect(c, 70, -440, 40, 16, 8); c.fill()        # flush lever
    # pedestal + bowl
    c.set_source(g); c.move_to(-170, -250); c.curve_to(-165, -120, -90, -70, -70, -40); c.line_to(-95, 0); c.line_to(95, 0)
    c.line_to(70, -40); c.curve_to(90, -70, 165, -120, 170, -250); c.close_path(); c.fill()
    src(c, "#7A5410", 0.55); c.set_line_width(4); c.move_to(-120, -150); c.curve_to(-60, -110, 60, -110, 120, -150); c.stroke()
    # seat ring + dark hole
    c.save(); c.translate(0, -250); c.scale(1, 0.36)
    c.set_source(g); c.arc(0, 0, 178, 0, 6.3); c.fill()
    src(c, "#5A3A08"); c.arc(0, 0, 120, 0, 6.3); c.fill()
    g2 = cairo.RadialGradient(0, 30, 10, 0, 0, 120); g2.add_color_stop_rgba(0, *rgb("#C8962C")); g2.add_color_stop_rgba(1, *rgb("#3A2606"))
    c.set_source(g2); c.arc(0, 0, 112, 0, 6.3); c.fill()
    c.restore()
    # glint sweeping across
    ph = (t * 0.6) % 1.6 - 0.3
    c.save(); _gtoilet_path(c); c.clip()
    gx = -260 + ph * 520
    gl = cairo.LinearGradient(gx - 60, -500, gx + 60, 0)
    gl.add_color_stop_rgba(0, 1, 1, 1, 0); gl.add_color_stop_rgba(0.5, 1, 1, 1, 0.55); gl.add_color_stop_rgba(1, 1, 1, 1, 0)
    c.set_source(gl); c.rectangle(-300, -520, 600, 540); c.fill()
    c.restore()
    src(c, "#FFFFFF", 0.35); c.set_line_width(8); c.move_to(-100, -455); c.line_to(-100, -330); c.stroke()
    c.restore()


def pr_sledge(c, x, y, s, t, o):
    """Sledgehammer (steel head, long handle); o.swing -> swings repeatedly; o.r angle; y = head centre."""
    c.save(); c.translate(x, y); c.scale(s * o.get("dir", 1), s)
    a = -60 + 70 * abs(math.sin(t * 5)) if o.get("swing") else o.get("r", -20)
    c.rotate(math.radians(a))
    src(c, "#6B4A2A"); rrect(c, -12, -10, 24, 520, 10); c.fill()
    src(c, "#3A2A1C"); rrect(c, -15, 420, 30, 100, 10); c.fill()
    g = cairo.LinearGradient(0, -60, 0, 60); g.add_color_stop_rgba(0, *rgb("#C9D1DE")); g.add_color_stop_rgba(1, *rgb("#4A5263"))
    c.set_source(g); rrect(c, -120, -55, 240, 110, 12); c.fill()
    src(c, "#2A2F3A"); c.rectangle(-120, -55, 18, 110); c.fill(); c.rectangle(102, -55, 18, 110); c.fill()
    c.restore()


def pr_burstpipe(c, x, y, s, t, o):
    """A torn-off pipe sticking out of a wall, water gushing down and a spreading puddle; y = floor; x = pipe."""
    c.save(); c.translate(x, y); c.scale(s, s)
    src(c, "#8A8F99"); c.rectangle(-22, -620, 44, 300); c.fill()
    src(c, "#5A606B"); c.rectangle(-30, -330, 60, 26); c.fill()
    # jagged torn end
    src(c, "#5A606B"); c.move_to(-22, -304); c.line_to(-10, -288); c.line_to(2, -300); c.line_to(12, -284); c.line_to(22, -304); c.close_path(); c.fill()
    # water stream
    rnd = random.Random(5)
    for i in range(26):
        ph = (t * 1.8 + i / 26.0) % 1
        yy = -290 + ph * 290
        xx = rnd.uniform(-26, 26) + ph * 40 * (1 if i % 2 else -1)
        src(c, "#9FD3FF", 0.75 * (1 - ph * 0.4)); c.arc(xx, yy, rnd.uniform(5, 11), 0, 6.3); c.fill()
    src(c, "#BFE4FF", 0.55); c.set_line_width(18); c.move_to(0, -290); c.curve_to(6, -200, -4, -100, 0, -10); c.stroke()
    # puddle grows
    r = 160 + 140 * min(1, t / 2.5)
    c.save(); c.translate(0, 0); c.scale(1, 0.18)
    g = cairo.RadialGradient(0, 0, 10, 0, 0, r); g.add_color_stop_rgba(0, *rgb("#7FB8F0", 0.65)); g.add_color_stop_rgba(1, *rgb("#7FB8F0", 0.0))
    c.set_source(g); c.arc(0, 0, r, 0, 6.3); c.fill(); c.restore()
    for k in range(3):
        ph = (t * 0.9 + k / 3) % 1
        src(c, "#DFF1FF", 0.5 * (1 - ph)); c.set_line_width(3)
        c.save(); c.scale(1, 0.18); c.arc(0, 0, 40 + ph * 220, 0, 6.3); c.restore(); c.stroke()
    c.restore()


def pr_pants(c, x, y, s, t, o):
    """Dark tracksuit trousers laid flat, sprinkled with twinkling gold specks; y = bottom; o.zoom -> magnifier ring."""
    c.save(); c.translate(x, y); c.scale(s, s)
    src(c, "#1E2433")
    c.move_to(-150, -560); c.line_to(150, -560); c.line_to(185, 0); c.line_to(35, 0); c.line_to(0, -300)
    c.line_to(-35, 0); c.line_to(-185, 0); c.close_path(); c.fill()
    src(c, "#FFFFFF", 0.85); c.set_line_width(10)
    for sx in (-1, 1):
        c.move_to(sx * 158, -540); c.line_to(sx * 178, -10); c.stroke()
    src(c, "#2C3448"); c.rectangle(-150, -580, 300, 40); c.fill()
    src(c, "#FFFFFF", 0.7); c.set_line_width(4); c.move_to(-20, -560); c.line_to(-30, -500); c.move_to(20, -560); c.line_to(30, -500); c.stroke()
    rnd = random.Random(11)
    for i in range(140):
        px = rnd.uniform(-170, 170); py = rnd.uniform(-540, -20)
        if abs(px) < 20 + (py + 300) * -0.12 and py > -300:
            continue
        tw_ = 0.5 + 0.5 * math.sin(t * 6 + i)
        src(c, "#FFD95A", 0.45 + 0.55 * tw_); c.arc(px, py, rnd.uniform(2.5, 6), 0, 6.3); c.fill()
        if i % 9 == 0:
            glow(c, px, py, 18, "#FFE38A", 0.6 * tw_)
    c.restore()


PROPS.update(goldtoilet=pr_goldtoilet, sledge=pr_sledge, burstpipe=pr_burstpipe, pants=pr_pants)


# ============================================================ nightclub / supercar / watch / handbag (crime21 2026-12-17)

def bg_club(ctx, t, cam, sc):
    """Nightclub at night: dark hall, sweeping coloured laser beams from the ceiling, a mirror disco ball, a DJ booth with
    a glowing LED front (sc.club_text) in the middle, a dance floor with tiles that light up (ground 1660)."""
    txt = sc.get("club_text", "")
    with Layer(ctx, cam, 0.0) as c:
        g = cairo.LinearGradient(0, 0, 0, 1700)
        g.add_color_stop_rgb(0, *hexc("#0B0618")[:3]); g.add_color_stop_rgb(1, *hexc("#1C0B2E")[:3])
        c.set_source(g); c.rectangle(-400, -400, W + 800, 2200); c.fill()
        glow(c, 540, 1300, 700, "#B03CFF", 0.16)
        cols = ["#FF3CAC", "#3CE0FF", "#B03CFF", "#38E07B", "#FFD23C"]
        for k in range(10):
            ox = 60 + k * 110
            ang = math.radians(90 + 38 * math.sin(t * (0.9 + 0.13 * k) + k * 1.3))
            ex, ey = ox + math.cos(ang) * 2300, -60 + math.sin(ang) * 2300
            c.set_line_width(5); src(c, cols[k % len(cols)], 0.38)
            c.move_to(ox, -60); c.line_to(ex, ey); c.stroke()
            glow(c, ox, -40, 24, cols[k % len(cols)], 0.8)
    with Layer(ctx, cam, 0.25) as c:
        bx, by, r = 540, 260, 95
        c.set_line_width(3); src(c, "#9AA7C0", 0.7); c.move_to(bx, -100); c.line_to(bx, by - r); c.stroke()
        src(c, "#AFB8CC"); c.arc(bx, by, r, 0, 6.3); c.fill()
        rnd = random.Random(5)
        for i in range(60):
            a_ = rnd.uniform(0, 6.3); rr = rnd.uniform(0, r - 8)
            tw_ = 0.5 + 0.5 * math.sin(t * 7 + i)
            src(c, "#FFFFFF", 0.3 + 0.7 * tw_); c.rectangle(bx + math.cos(a_) * rr - 5, by + math.sin(a_) * rr - 5, 10, 10); c.fill()
        glow(c, bx, by, 220, "#FFFFFF", 0.12 + 0.08 * math.sin(t * 5))
    with Layer(ctx, cam, 0.5) as c:
        # DJ booth
        src(c, "#07040F"); rrect(c, 250, 1180, 580, 300, 18); c.fill()
        g = cairo.LinearGradient(250, 0, 830, 0)
        ph = (t * 0.6) % 1
        for i, col in enumerate(["#FF3CAC", "#B03CFF", "#3CE0FF", "#FF3CAC"]):
            g.add_color_stop_rgb(min(1, i / 3), *hexc(col)[:3])
        c.set_source(g); rrect(c, 270, 1230, 540, 120, 12); c.fill()
        src(c, "#000000", 0.35 + 0.25 * math.sin(t * 6)); rrect(c, 270, 1230, 540, 120, 12); c.fill()
        if txt:
            label(c, txt, 540, 1312, 64, "#FFFFFF", HEADF, shadow=False)
        src(c, "#1A1430"); c.rectangle(330, 1150, 120, 30); c.fill(); c.rectangle(630, 1150, 120, 30); c.fill()
    with Layer(ctx, cam, 0.8) as c:
        ground(c, 1660, "#05030A", "#140A22")
        cols = ["#FF3CAC", "#3CE0FF", "#B03CFF", "#FFD23C"]
        for i in range(12):
            for j in range(3):
                on = math.sin(t * 4 + i * 1.7 + j * 2.3) > 0.35
                x0 = -200 + i * 130 + j * 40; y0 = 1680 + j * 80
                src(c, cols[(i + j) % 4], 0.35 if on else 0.06); c.rectangle(x0, y0, 120, 70); c.fill()


def pr_supercar(c, x, y, s, t, o):
    """Low wedge-shaped supercar, side view; y = ground; o.col body colour (default yellow), o.dir, o.shine."""
    col = o.get("col", "#F2C21B")
    c.save(); c.translate(x, y); c.scale(s * o.get("dir", 1), s)
    src(c, "#000000", 0.45); c.save(); c.scale(1, 0.12); c.arc(0, 0, 330, 0, 6.3); c.restore(); c.fill()
    g = cairo.LinearGradient(0, -170, 0, -20)
    g.add_color_stop_rgb(0, *mix(col, "#FFFFFF", 0.35)); g.add_color_stop_rgb(1, *mix(col, "#000000", 0.35))
    c.set_source(g)
    c.move_to(-320, -40); c.line_to(-315, -95); c.line_to(-250, -120); c.line_to(-110, -150); c.line_to(-30, -185)
    c.line_to(80, -180); c.line_to(170, -125); c.line_to(320, -95); c.line_to(335, -55); c.line_to(325, -30); c.close_path(); c.fill()
    src(c, "#0B1426"); c.move_to(-90, -150); c.line_to(-25, -176); c.line_to(70, -172); c.line_to(140, -128); c.close_path(); c.fill()
    src(c, "#FFFFFF", 0.25); c.move_to(-60, -152); c.line_to(-20, -168); c.line_to(10, -168); c.line_to(-20, -150); c.close_path(); c.fill()
    src(c, mix(col, "#000000", 0.5)); c.move_to(-40, -95); c.line_to(60, -100); c.line_to(40, -70); c.line_to(-30, -70); c.close_path(); c.fill()
    for wx in (-205, 205):
        src(c, "#000000"); c.arc(wx, -38, 60, 0, 6.3); c.fill()
        src(c, "#5A6680"); c.arc(wx, -38, 34, 0, 6.3); c.fill()
        c.save(); c.translate(wx, -38); c.rotate(t * 8 * (1 if o.get("move") else 0))
        src(c, "#2A3346"); c.set_line_width(6)
        for k in range(5):
            a_ = k * 1.2566; c.move_to(0, 0); c.line_to(math.cos(a_) * 32, math.sin(a_) * 32)
        c.stroke(); c.restore()
    glow(c, 322, -70, 34, "#FFF3C4", 0.9); glow(c, -312, -80, 26, C["red"], 0.9)
    if o.get("shine", True):
        sx = -300 + ((t * 420) % 900)
        src(c, "#FFFFFF", 0.35); c.move_to(sx, -170); c.line_to(sx + 30, -170); c.line_to(sx - 20, -40); c.line_to(sx - 50, -40); c.close_path(); c.fill()
    c.restore()


def pr_watch(c, x, y, s, t, o):
    """Big gold wristwatch with a ticking second hand and diamond sparkles; y = centre."""
    c.save(); c.translate(x, y); c.scale(s, s)
    glow(c, 0, 0, 300, C["yel"], 0.22)
    src(c, "#8A5A10"); rrect(c, -70, -330, 140, 220, 20); c.fill(); rrect(c, -70, 110, 140, 220, 20); c.fill()
    src(c, "#D9A22A")
    for k in range(6):
        c.rectangle(-60, -320 + k * 36, 120, 26); c.fill(); c.rectangle(-60, 124 + k * 36, 120, 26); c.fill()
    g = cairo.RadialGradient(-50, -50, 10, 0, 0, 170)
    g.add_color_stop_rgb(0, *hexc("#FFE28A")[:3]); g.add_color_stop_rgb(1, *hexc("#C98A16")[:3])
    c.set_source(g); c.arc(0, 0, 165, 0, 6.3); c.fill()
    src(c, "#0B1426"); c.arc(0, 0, 130, 0, 6.3); c.fill()
    for k in range(12):
        a_ = k * math.pi / 6
        src(c, "#FFFFFF" if k % 3 else C["yel"]); c.arc(math.cos(a_) * 108, math.sin(a_) * 108, 9 if k % 3 else 13, 0, 6.3); c.fill()
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    src(c, "#FFE28A"); c.set_line_width(12); c.move_to(0, 0); c.line_to(math.cos(-1.2) * 60, math.sin(-1.2) * 60); c.stroke()
    c.set_line_width(8); c.move_to(0, 0); c.line_to(math.cos(0.4) * 92, math.sin(0.4) * 92); c.stroke()
    sa = -math.pi / 2 + int(t * 1) * math.pi / 30
    src(c, C["red"]); c.set_line_width(4); c.move_to(0, 0); c.line_to(math.cos(sa) * 110, math.sin(sa) * 110); c.stroke()
    src(c, "#FFE28A"); c.arc(0, 0, 12, 0, 6.3); c.fill()
    for i, (sx, sy) in enumerate(((-120, -120), (130, -90), (110, 130))):
        tw_ = max(0, math.sin(t * 4 + i * 2))
        src(c, "#FFFFFF", tw_); c.set_line_width(5)
        c.move_to(sx - 26 * tw_, sy); c.line_to(sx + 26 * tw_, sy); c.move_to(sx, sy - 26 * tw_); c.line_to(sx, sy + 26 * tw_); c.stroke()
    c.restore()


def pr_handbag(c, x, y, s, t, o):
    """Luxury handbag (trapezoid with a flap and a gold clasp), swinging; y = bottom; o.col colour (default orange)."""
    col = o.get("col", "#E8792B")
    c.save(); c.translate(x, y); c.rotate(math.radians(6 * math.sin(t * 2.5))); c.scale(s, s)
    src(c, mix(col, "#000000", 0.35)); c.set_line_width(22); c.arc(0, -300, 110, math.pi, 2 * math.pi); c.stroke()
    g = cairo.LinearGradient(0, -310, 0, 0)
    g.add_color_stop_rgb(0, *mix(col, "#FFFFFF", 0.2)); g.add_color_stop_rgb(1, *mix(col, "#000000", 0.3))
    c.set_source(g); c.move_to(-170, -300); c.line_to(170, -300); c.line_to(210, 0); c.line_to(-210, 0); c.close_path(); c.fill()
    src(c, mix(col, "#000000", 0.25)); c.move_to(-175, -300); c.line_to(175, -300); c.line_to(150, -170); c.line_to(-150, -170); c.close_path(); c.fill()
    glow(c, 0, -175, 60, C["yel"], 0.5)
    src(c, "#F2C21B"); rrect(c, -36, -200, 72, 52, 10); c.fill()
    src(c, "#8A5A10"); c.arc(0, -174, 10, 0, 6.3); c.fill()
    c.restore()


PROPS.update(supercar=pr_supercar, watch=pr_watch, handbag=pr_handbag)
BGS.update(club=bg_club)


# ---- ants (Kenya ant smuggling, YouTube 2026-12-18 y21) ----
def pr_ant(c, x, y, s, t, o):
    """Red harvester ant seen from above (head up), legs scuttling; y = centre; o.n -> a loose swarm of n ants;
    o.rot -> rotation in degrees."""
    n = int(o.get("n", 1))
    if n > 1:
        import random
        rnd = random.Random(7)
        for i in range(n):
            ax = x + (rnd.random() - 0.5) * 520 * s; ay = y + (rnd.random() - 0.5) * 300 * s
            ax += 14 * s * math.sin(t * 2.3 + i)
            pr_ant(c, ax, ay, s * 0.32, t + i * 0.41, {"rot": rnd.uniform(-180, 180)})
        return
    c.save(); c.translate(x, y); c.rotate(math.radians(o.get("rot", 0))); c.scale(s, s)
    body = "#8E2A16"; dark = "#3A120A"
    src(c, dark); c.set_line_cap(cairo.LINE_CAP_ROUND)
    for side in (-1, 1):
        for k in range(3):
            w = 0.25 * math.sin(t * 14 + k * 2.1 + (side + 1))
            bx, by = 0, -10 + k * 22
            kx = bx + side * 70; ky = by + (-40 + k * 40) * 0.6 + w * 40
            fx = kx + side * 50; fy = ky + (-40 + k * 50) * 0.7 + w * 30
            c.set_line_width(9); c.move_to(bx, by); c.line_to(kx, ky); c.line_to(fx, fy); c.stroke()
    # antennae
    c.set_line_width(7)
    for side in (-1, 1):
        a = 0.15 * math.sin(t * 6 + side)
        c.move_to(side * 14, -98); c.line_to(side * (40 + 10 * a), -150); c.line_to(side * (70 + 20 * a), -175); c.stroke()
    # gaster, petiole, thorax, head
    for (cy, rx, ry, col) in ((95, 52, 64, body), (38, 14, 12, dark), (8, 24, 36, body), (-78, 46, 40, body)):
        g = cairo.RadialGradient(-rx * 0.3, cy - ry * 0.3, 2, 0, cy, max(rx, ry))
        g.add_color_stop_rgba(0, *rgb("#D2553A")); g.add_color_stop_rgba(1, *rgb(col))
        c.save(); c.translate(0, cy); c.scale(rx / 50.0, ry / 50.0); c.arc(0, 0, 50, 0, 6.3); c.restore()
        c.set_source(g); c.fill()
    # mandibles
    src(c, dark); c.set_line_width(10)
    for side in (-1, 1):
        c.move_to(side * 18, -112); c.line_to(side * 6, -130); c.stroke()
    for ex in (-26, 26):
        src(c, "#1A0703"); c.arc(ex, -86, 7, 0, 6.3); c.fill()
    c.restore()


def pr_tubes(c, x, y, s, t, o):
    """A rack of glass test tubes, each with a cotton-wool plug and an ant inside; y = bottom of the rack;
    o.n -> number of tubes (default 7); o.rows -> rows of racks (default 1)."""
    n = int(o.get("n", 7)); rows = int(o.get("rows", 1))
    c.save(); c.translate(x, y); c.scale(s, s)
    for r in range(rows):
        oy = -r * 150; sc = 1 - r * 0.12
        c.save(); c.translate(0, oy); c.scale(sc, sc)
        w = n * 70 + 40
        for i in range(n):
            tx = -w / 2 + 40 + i * 70 + 15
            # glass
            src(c, "#DDEEFF", 0.18); rrect(c, tx - 22, -330, 44, 300, 22); c.fill()
            src(c, "#DDEEFF", 0.7); c.set_line_width(4); rrect(c, tx - 22, -330, 44, 300, 22); c.stroke()
            src(c, "#FFFFFF", 0.35); c.rectangle(tx - 14, -320, 6, 270); c.fill()
            # cotton plug
            src(c, "#F4F1EA"); rrect(c, tx - 24, -350, 48, 60, 18); c.fill()
            src(c, "#D9D3C4"); c.arc(tx - 8, -330, 10, 0, 6.3); c.fill()
            # the ant
            pr_ant(c, tx, -150 + 30 * math.sin(t * 1.5 + i * 1.3), 0.26, t + i * 0.5, {"rot": 180 * (i % 2) + 10 * math.sin(t + i)})
        # rack
        src(c, "#6B4A2F"); rrect(c, -w / 2, -120, w, 28, 6); c.fill()
        src(c, "#4A3220"); rrect(c, -w / 2, -10, w, 24, 6); c.fill()
        src(c, "#3A2618"); c.rectangle(-w / 2 + 6, -120, 14, 120); c.fill(); c.rectangle(w / 2 - 20, -120, 14, 120); c.fill()
        c.restore()
    c.restore()


PROPS.update(ant=pr_ant, tubes=pr_tubes)


def pr_tissue(c, x, y, s, t, o):
    """Roll(s) of soft white tissue paper lying on their side; y = bottom. o.n -> rolls side by side (default 1);
    o.open: the front roll is partly unrolled and live ants crawl out of its core."""
    n = int(o.get("n", 1))
    c.save(); c.translate(x, y); c.scale(s, s)
    for i in range(n):
        ox = (i - (n - 1) / 2) * 250
        c.save(); c.translate(ox, 0)
        # body of the roll (cylinder seen from the front-side)
        g = cairo.LinearGradient(0, -220, 0, 0)
        g.add_color_stop_rgba(0, *rgb("#FFFFFF")); g.add_color_stop_rgba(1, *rgb("#BFC6D2"))
        rrect(c, -100, -220, 200, 220, 30); c.set_source(g); c.fill()
        src(c, "#9AA3B3", 0.6); c.set_line_width(3)
        for k in range(5):
            c.move_to(-100, -190 + k * 40); c.line_to(100, -190 + k * 40); c.stroke()
        # end face with the core
        src(c, "#F2F4F8"); c.save(); c.translate(100, -110); c.scale(0.38, 1); c.arc(0, 0, 110, 0, 6.3); c.restore(); c.fill()
        src(c, "#B9A27A"); c.save(); c.translate(100, -110); c.scale(0.38, 1); c.arc(0, 0, 40, 0, 6.3); c.restore(); c.fill()
        src(c, "#3A2A18"); c.save(); c.translate(100, -110); c.scale(0.38, 1); c.arc(0, 0, 30, 0, 6.3); c.restore(); c.fill()
        c.restore()
    if o.get("open"):
        ox = ((n - 1) / 2) * 250
        # an unrolled sheet trailing on the ground
        src(c, "#EEF1F6"); c.move_to(ox - 100, 0); c.line_to(ox - 420, 10); c.line_to(ox - 400, -30); c.line_to(ox - 100, -40); c.close_path(); c.fill()
        import random
        rnd = random.Random(3)
        for i in range(9):
            k = (t * 0.35 + i / 9.0) % 1.0
            ax = ox + 100 + 40 * k + rnd.uniform(-30, 30) - 520 * k * (i % 2)
            ay = -110 + rnd.uniform(-60, 60) + 120 * k
            pr_ant(c, ax, ay, 0.22, t + i * 0.5, {"rot": rnd.uniform(-160, 160)})
    c.restore()


PROPS.update(tissue=pr_tissue)


def pr_duffel(c, x, y, s, t, o):
    """Big zipped canvas laundry bag strapped on a four-wheel luggage trolley; y = ground. o.xray: the canvas turns
    see-through and shows a curled-up hidden man inside (red glow); o.roll: wheels turn and the bag bobs; o.dir."""
    c.save(); c.translate(x, y); c.scale(s * o.get("dir", 1), s)
    roll = o.get("roll", False)
    bob = 4 * math.sin(t * 9) if roll else 0
    src(c, "#000000", 0.45); c.save(); c.scale(1, 0.14); c.arc(0, 0, 300, 0, 6.3); c.fill(); c.restore()
    # trolley: base plate, handle, wheels
    src(c, "#5B6577"); rrect(c, -250, -70, 500, 22, 6); c.fill()
    c.set_line_width(14); c.move_to(-235, -60); c.line_to(-280, -520); c.stroke()
    c.set_line_width(18); c.move_to(-300, -520); c.line_to(-250, -525); c.stroke()
    for wx in (-200, -70, 70, 200):
        src(c, "#0B0E14"); c.arc(wx, -26, 26, 0, 6.3); c.fill()
        src(c, "#8C96A8"); c.arc(wx, -26, 9, 0, 6.3); c.fill()
        a = t * 8 if roll else 0
        c.set_line_width(4); src(c, "#3A4250"); c.move_to(wx, -26); c.line_to(wx + 22 * math.cos(a), -26 + 22 * math.sin(a)); c.stroke()
    c.translate(0, bob)
    xr = o.get("xray", False)
    # bag body
    if xr:
        glow(c, 0, -230, 300, C["red"], 0.35)
        src(c, "#1B3157", 0.55)
    else:
        glow(c, 0, -230, 300, C["cool"], 0.12)
        src(c, "#2C4A7A")
    c.move_to(-230, -80); c.curve_to(-262, -200, -250, -330, -200, -380); c.curve_to(-80, -410, 80, -410, 200, -380)
    c.curve_to(250, -330, 262, -200, 230, -80); c.close_path(); c.fill()
    if xr:
        # curled-up hidden figure
        src(c, "#05070C"); c.save(); c.translate(0, -215)
        c.arc(-120, -70, 52, 0, 6.3); c.fill()                                       # head
        c.move_to(-80, -110); c.curve_to(40, -150, 150, -110, 170, -20); c.curve_to(170, 60, 60, 90, -40, 80)
        c.curve_to(-120, 70, -140, -20, -80, -110); c.close_path(); c.fill()           # curled back
        c.move_to(-60, 40); c.curve_to(-160, 40, -180, 120, -90, 125); c.line_to(80, 125); c.curve_to(30, 90, 0, 60, -60, 40); c.fill()  # knees
        c.restore()
        c.set_line_width(6); src(c, "#FF6B6E", 0.9)
        c.move_to(-230, -80); c.curve_to(-262, -200, -250, -330, -200, -380); c.curve_to(-80, -410, 80, -410, 200, -380)
        c.curve_to(250, -330, 262, -200, 230, -80); c.close_path(); c.stroke()
    else:
        c.set_line_width(5); src(c, "#4E6FA6")
        for k in (-130, 0, 130):
            c.move_to(k, -390); c.curve_to(k + 15, -280, k - 15, -170, k, -85); c.stroke()
        src(c, "#B9C5DB", 0.25); c.set_line_width(12); c.move_to(-200, -320); c.curve_to(-225, -250, -222, -170, -200, -110); c.stroke()
    # zip and straps
    c.set_line_width(7); src(c, "#C9CED8"); c.move_to(-190, -385); c.curve_to(-60, -408, 60, -408, 190, -385); c.stroke()
    src(c, "#E6E9EF"); rrect(c, 150, -400, 30, 18, 4); c.fill()
    c.set_line_width(16); src(c, "#11151D")
    c.move_to(-60, -400); c.curve_to(-50, -470, 50, -470, 60, -400); c.stroke()
    c.restore()


PROPS.update(duffel=pr_duffel)


def pr_shopfront(c, x, y, s, t, o):
    """Small one-storey shop turned into a bank office: lit glass front with a counter, a monitor and a ceiling lamp,
    a big sign band on top (o.text, o.col = band colour), a small banner (o.banner); y = ground. o.closed: shutter
    down; o.fake: a red diagonal crack/strike across the sign."""
    c.save(); c.translate(x, y); c.scale(s, s)
    W2 = 380
    src(c, "#000000", 0.45); c.save(); c.scale(1, 0.12); c.arc(0, 0, 440, 0, 6.3); c.fill(); c.restore()
    src(c, "#1E2C47"); c.rectangle(-W2, -620, 2 * W2, 620); c.fill()                     # wall
    src(c, "#2A3B5E"); c.rectangle(-W2 - 20, -640, 2 * W2 + 40, 30); c.fill()            # roof edge
    # glass front
    gx, gy, gw, gh = -W2 + 40, -400, 2 * W2 - 80, 400
    if o.get("closed"):
        src(c, "#4A5468"); c.rectangle(gx, gy, gw, gh); c.fill()
        c.set_line_width(4); src(c, "#323A4A")
        for k in range(1, 20):
            c.move_to(gx, gy + k * 20); c.line_to(gx + gw, gy + k * 20); c.stroke()
    else:
        glow(c, 0, -200, 420, C["warm"], 0.28)
        g = cairo.LinearGradient(0, gy, 0, 0); g.add_color_stop_rgb(0, *rgb("#FFD98A")[:3]); g.add_color_stop_rgb(1, *rgb("#C98A3A")[:3])
        c.set_source(g); c.rectangle(gx, gy, gw, gh); c.fill()
        src(c, "#FFF4D6", 0.8 + 0.2 * math.sin(t * 7)); c.rectangle(-60, gy + 14, 120, 10); c.fill()   # lamp
        src(c, "#6B3F1E"); c.rectangle(gx + 20, -150, gw - 40, 150); c.fill()           # counter
        src(c, "#8A5A2E"); c.rectangle(gx + 20, -160, gw - 40, 16); c.fill()
        for mx in (-170, 170):
            src(c, "#10141C"); rrect(c, mx - 60, -270, 120, 80, 6); c.fill()              # monitors
            src(c, "#86B6FF", 0.8); c.rectangle(mx - 52, -262, 104, 64); c.fill()
            src(c, "#10141C"); c.rectangle(mx - 8, -190, 16, 30); c.fill()
        for k in range(1, 4):
            src(c, "#FFFFFF", 0.18); c.rectangle(gx + k * gw / 4 - 3, gy, 6, gh); c.fill()  # mullions
    # sign band
    col = o.get("col", "#1F5FBF")
    src(c, col); rrect(c, -W2 - 10, -600, 2 * W2 + 20, 170, 10); c.fill()
    src(c, "#FFFFFF", 0.9); c.set_line_width(6); rrect(c, -W2 + 5, -585, 2 * W2 - 10, 140, 8); c.stroke()
    label(c, o.get("text", "БАНК"), 0, -515, 96, "#FFFFFF", shadow=False)
    if o.get("banner"):
        src(c, C["paper"]); c.rectangle(W2 - 230, -420, 200, 56); c.fill()
        label(c, o["banner"], W2 - 130, -392, 30, C["ink"], shadow=False)
    if o.get("fake"):
        c.set_line_width(22); src(c, C["red"], 0.9)
        c.move_to(-W2 + 20, -440); c.line_to(W2 - 20, -590); c.stroke()
    c.restore()


PROPS.update(shopfront=pr_shopfront)


def pr_container(c, x, y, s, t, o):
    """Shipping container seen from the back with both doors swung open, stacked banana boxes inside; y = ground.
    o.closed: doors shut (o.text on the side); o.xray: the boxes turn see-through and the back rows show white drug
    bricks with a red glow; o.scan: a green scanner line sweeps across; o.col = container colour."""
    c.save(); c.translate(x, y); c.scale(s, s)
    col = o.get("col", "#B4472B")
    src(c, "#000000", 0.45); c.save(); c.scale(1, 0.12); c.arc(0, 0, 520, 0, 6.3); c.fill(); c.restore()
    W2, H = 330, 640
    src(c, col); c.rectangle(-W2, -H, 2 * W2, H); c.fill()
    src(c, "#000000", 0.25); c.rectangle(-W2, -H, 2 * W2, 26); c.fill()
    if o.get("closed"):
        c.set_line_width(5); src(c, "#000000", 0.3)
        for k in range(-W2 + 40, W2, 44):
            c.move_to(k, -H + 30); c.line_to(k, -10); c.stroke()
        c.set_line_width(8); src(c, "#000000", 0.45); c.move_to(0, -H + 26); c.line_to(0, 0); c.stroke()
        for bx in (-60, 60):
            src(c, "#C9CED8"); c.rectangle(bx - 6, -H + 60, 12, H - 100); c.fill()
        if o.get("text"):
            label(c, o["text"], 0, -H + 90, 54, "#FFFFFF", shadow=False)
    else:
        src(c, "#0A0D14"); c.rectangle(-W2 + 24, -H + 34, 2 * W2 - 48, H - 50); c.fill()
        xr = o.get("xray", False)
        bw, bh = 120, 74
        rows = int((H - 70) // bh)
        for r in range(rows):
            for k in range(5):
                bx = -W2 + 34 + k * (bw + 4); by = -20 - (r + 1) * bh
                if xr:
                    src(c, "#C98A3A", 0.25); c.rectangle(bx, by, bw, bh - 4); c.fill()
                    src(c, C["red"], 0.16); c.rectangle(bx, by, bw, bh - 4); c.fill()
                    for q in range(2):
                        src(c, "#F4F1EA"); rrect(c, bx + 8 + q * 56, by + 14, 48, bh - 32, 6); c.fill()
                        src(c, "#BFC5CF"); c.rectangle(bx + 8 + q * 56, by + 30, 48, 5); c.fill()
                else:
                    src(c, "#C98A3A"); c.rectangle(bx, by, bw, bh - 4); c.fill()
                    src(c, "#8A5A22"); c.rectangle(bx, by + bh - 16, bw, 6); c.fill()
                    src(c, "#FFD83D"); c.arc(bx + bw / 2, by + 30, 13, 3.4, 6.0); c.set_line_width(9); c.stroke()
        if xr:
            glow(c, 0, -H / 2, 420, C["red"], 0.25)
        # open doors
        for side in (-1, 1):
            src(c, mix(col, "#000000", 0.25))
            c.move_to(side * W2, -H); c.line_to(side * (W2 + 150), -H + 40); c.line_to(side * (W2 + 150), 30); c.line_to(side * W2, 0); c.close_path(); c.fill()
            c.set_line_width(5); src(c, "#000000", 0.3)
            for k in (40, 80, 120):
                c.move_to(side * (W2 + k), -H + 14 + k * 0.27); c.line_to(side * (W2 + k), 10 + k * 0.13); c.stroke()
    if o.get("scan"):
        sx = -W2 - 40 + ((t * 0.9) % 1.0) * (2 * W2 + 80)
        glow(c, sx, -H / 2, 180, "#3DFF7A", 0.35)
        src(c, "#3DFF7A", 0.9); c.rectangle(sx - 5, -H - 40, 10, H + 60); c.fill()
    c.restore()


def pr_bricks(c, x, y, s, t, o):
    """Pile of wrapped white bricks (packets) on a pallet, tape bands; o.n rows (default 3); y = bottom."""
    c.save(); c.translate(x, y); c.scale(s, s)
    glow(c, 0, -120, 320, C["cool"], 0.16)
    src(c, "#000000", 0.45); c.save(); c.scale(1, 0.14); c.arc(0, 0, 300, 0, 6.3); c.fill(); c.restore()
    src(c, C["wood"]); c.rectangle(-280, -40, 560, 40); c.fill()
    n = int(o.get("n", 3))
    for r in range(n):
        cnt = 5 - (r % 2)
        w = cnt * 104
        for k in range(cnt):
            bx = -w / 2 + k * 104; by = -40 - (r + 1) * 62
            src(c, "#EDEBE4"); rrect(c, bx + 2, by, 100, 58, 8); c.fill()
            src(c, "#B9BEC8"); c.rectangle(bx + 2, by + 24, 100, 8); c.fill()
            src(c, "#FFFFFF", 0.5); c.rectangle(bx + 10, by + 6, 40, 6); c.fill()
    c.restore()


PROPS.update(container=pr_container, bricks=pr_bricks)


# ============================================================ bicycle + diamond ring (Paris "grandpa robbers", 2026-12-19)

def pr_bike(c, x, y, s, t, o):
    """Bicycle side view, y = ground. `rider`: faceless rider silhouette pedalling; `flat`: rear tyre flat
    (wobble); `bag`: sack on the handlebar; `dir`: 1|-1 facing; motion via `move` (px/s)."""
    d = o.get("dir", 1); flat = o.get("flat", False)
    c.save(); c.translate(x, y + (3 * math.sin(t * 22) if flat else 0)); c.scale(s * d, s)
    src(c, "#000000", 0.4); c.save(); c.scale(1, 0.12); c.arc(0, 0, 300, 0, 6.3); c.fill(); c.restore()
    R = 105; rx, fx, wy = -170, 170, -R
    for wx, fl in ((rx, flat), (fx, False)):
        c.save(); c.translate(wx, wy + (18 if fl else 0)); c.scale(1, 0.82 if fl else 1)
        c.set_line_width(16); src(c, "#111827"); c.arc(0, 0, R, 0, 6.3); c.stroke()
        c.set_line_width(4); src(c, "#9AA6BD")
        for k in range(8):
            a = k * 0.785 + t * (2 if fl else 9)
            c.move_to(0, 0); c.line_to(math.cos(a) * (R - 8), math.sin(a) * (R - 8)); c.stroke()
        src(c, "#C9D2E3"); c.arc(0, 0, 10, 0, 6.3); c.fill()
        c.restore()
    c.set_line_width(13); src(c, "#C8312E")
    bb = (-20, wy); seat = (-60, wy - 165); head = (120, wy - 170)
    c.move_to(rx, wy); c.line_to(*bb); c.line_to(*seat); c.close_path(); c.stroke()
    c.move_to(*seat); c.line_to(*head); c.line_to(*bb); c.stroke()
    c.move_to(*head); c.line_to(fx, wy); c.stroke()
    src(c, "#111827"); rrect(c, seat[0] - 40, seat[1] - 22, 80, 18, 8); c.fill()
    c.set_line_width(10); c.move_to(head[0] - 10, head[1] - 30); c.line_to(head[0] + 40, head[1] - 40); c.stroke()
    c.set_line_width(8); src(c, "#9AA6BD")
    pa = t * 9
    c.move_to(bb[0] + math.cos(pa) * 34, bb[1] + math.sin(pa) * 34); c.line_to(bb[0] - math.cos(pa) * 34, bb[1] - math.sin(pa) * 34); c.stroke()
    if o.get("bag"):
        src(c, "#6B5233"); c.save(); c.translate(head[0] + 30, head[1] + 30)
        c.move_to(-40, 0); c.curve_to(-60, 90, 60, 90, 40, 0); c.close_path(); c.fill()
        src(c, C["yel"]); label(c, "$", 0, 50, 46, C["yel"], HEADF, shadow=False); c.restore()
    if o.get("rider"):
        col = "#0B1020"
        hip = (seat[0], seat[1] - 20); sh = (hip[0] + 70, hip[1] - 175)
        src(c, col); c.set_line_width(46); c.set_line_cap(1)
        c.move_to(*hip); c.line_to(*sh); c.stroke()
        c.set_line_width(26)
        c.move_to(sh[0], sh[1] + 20); c.line_to(head[0] + 30, head[1] - 36); c.stroke()
        for sgn in (1, -1):
            px, py = bb[0] + sgn * math.cos(pa) * 34, bb[1] + sgn * math.sin(pa) * 34
            kx, ky = (hip[0] + px) / 2 + 40, (hip[1] + py) / 2 - 20
            c.set_line_width(30); c.move_to(*hip); c.line_to(kx, ky); c.line_to(px, py); c.stroke()
        c.arc(sh[0] + 30, sh[1] - 50, 44, 0, 6.3); c.fill()
        rim = {"warm": C["yel"], "red": C["red"]}.get(o.get("rim"), "#7FA6E8")
        c.set_line_width(5); src(c, rim, 0.8); c.arc(sh[0] + 30, sh[1] - 50, 46, 3.6, 5.6); c.stroke()
        c.set_line_cap(0)
    c.restore()


def pr_ring(c, x, y, s, t, o):
    """Huge diamond engagement ring, sparkling; y = centre. `text`: tag under it."""
    c.save(); c.translate(x, y + 6 * math.sin(t * 1.6)); c.scale(s, s)
    glow(c, 0, -60, 360, "#CFE3FF", 0.28)
    c.set_line_width(34); src(c, "#E8EDF5"); c.save(); c.scale(1, 0.55); c.arc(0, 150, 170, 0, 6.3); c.stroke(); c.restore()
    c.set_line_width(10); src(c, "#FFFFFF", 0.7); c.save(); c.scale(1, 0.55); c.arc(0, 150, 186, 3.4, 5.0); c.stroke(); c.restore()
    src(c, "#C9D2E3"); c.move_to(-60, 0); c.line_to(-40, -40); c.line_to(40, -40); c.line_to(60, 0); c.close_path(); c.fill()
    r = 120; cy = -110
    src(c, "#DDEBFF"); c.move_to(-r, cy); c.line_to(-r * 0.6, cy - r * 0.55); c.line_to(r * 0.6, cy - r * 0.55); c.line_to(r, cy)
    c.line_to(0, cy + r * 0.9); c.close_path(); c.fill()
    src(c, "#9FC3F5"); c.move_to(-r, cy); c.line_to(r, cy); c.line_to(0, cy + r * 0.9); c.close_path(); c.fill()
    src(c, "#7FA6E8"); c.move_to(0, cy); c.line_to(r, cy); c.line_to(0, cy + r * 0.9); c.close_path(); c.fill()
    src(c, "#FFFFFF", 0.85); c.move_to(-r * 0.6, cy - r * 0.55); c.line_to(-r * 0.15, cy); c.line_to(-r, cy); c.close_path(); c.fill()
    for i, (sx, sy) in enumerate(((-90, -200), (110, -150), (30, -250), (-140, -90))):
        tw = 0.5 + 0.5 * math.sin(t * 5 + i * 1.9)
        if tw > 0.55:
            L = 40 * tw; c.set_line_width(6); src(c, "#FFFFFF", tw)
            c.move_to(sx - L, sy); c.line_to(sx + L, sy); c.stroke(); c.move_to(sx, sy - L); c.line_to(sx, sy + L); c.stroke()
    if o.get("text"):
        label(c, o["text"], 0, 300, 64, C["yel"], HEADF)
    c.restore()


PROPS.update(bike=pr_bike, ring=pr_ring)


# ============================================================ eggs, semi-trailer, Street View, camera car, copper gold (YouTube 2026-12-20)
def pr_eggs(c, x, y, s, t, o):
    """Stack of open egg trays (6 eggs a row seen at a slight top angle); y = bottom; o.n = trays (default 5);
    o.cols = stacks side by side (default 1); o.gone: only empty trays (no eggs)."""
    c.save(); c.translate(x, y); c.scale(s, s)
    n = int(o.get("n", 5)); cols = int(o.get("cols", 1)); tw_, th = 300, 46
    glow(c, 0, -n * th / 2, 160 + 40 * n, C["warm"], 0.12)
    for ci in range(cols):
        cx = (ci - (cols - 1) / 2) * (tw_ + 24)
        for r in range(n):
            y0 = -r * th
            src(c, "#8C7B63"); rrect(c, cx - tw_ / 2, y0 - th + 6, tw_, th - 6, 6); c.fill()
            src(c, "#A8977C"); c.rectangle(cx - tw_ / 2, y0 - th + 6, tw_, 8); c.fill()
            if not o.get("gone") and r == n - 1:
                for k in range(6):
                    ex = cx - tw_ / 2 + 28 + k * 49
                    src(c, "#F6EBDD"); c.save(); c.translate(ex, y0 - th - 6); c.scale(1, 1.25); c.arc(0, 0, 21, 0, 6.3); c.restore(); c.fill()
                    src(c, "#FFFFFF", 0.7); c.arc(ex - 7, y0 - th - 16, 6, 0, 6.3); c.fill()
            elif not o.get("gone"):
                for k in range(6):
                    ex = cx - tw_ / 2 + 28 + k * 49
                    src(c, "#E9DCC8"); c.arc(ex, y0 - th + 4, 17, 3.3, 6.1); c.fill()
    if o.get("text"):
        label(c, o["text"], 0, 70, 54, C["yel"], HEADF)
    c.restore()


def pr_trailer(c, x, y, s, t, o):
    """Semi-truck: box trailer (o.text on the side) + cab; y = ground; o.dir; o.open: rear doors open showing
    egg trays inside (o.empty: dark, nothing inside); o.nocab: trailer alone (parked); o.col = trailer colour."""
    c.save(); c.translate(x, y); c.scale(s * o.get("dir", 1), s)
    src(c, "#000000", 0.45); c.save(); c.scale(1, 0.12); c.arc(0, 0, 560, 0, 6.3); c.fill(); c.restore()
    col = o.get("col", "#DCE3EE")
    L, R, H = -470, 230, 400
    src(c, col); rrect(c, L, -H - 70, R - L, H, 8); c.fill()
    src(c, "#000000", 0.12)
    for k in range(L + 50, R, 60):
        c.rectangle(k, -H - 60, 4, H - 20); c.fill()
    src(c, "#2C3646"); c.rectangle(L, -80, R - L, 12); c.fill()
    for wx in (L + 70, L + 190):
        src(c, "#000000"); c.arc(wx, -42, 44, 0, 6.3); c.fill(); src(c, "#3A4766"); c.arc(wx, -42, 16, 0, 6.3); c.fill()
    if o.get("text"):
        label(c, o["text"], (L + R) / 2, -H / 2 - 70, 64, "#2A3446", HEADF, shadow=False)
    if not o.get("nocab"):
        src(c, "#B3362F"); rrect(c, R + 20, -330, 200, 260, 18); c.fill()
        src(c, "#1F3159"); c.rectangle(R + 100, -305, 100, 90); c.fill()
        src(c, "#7A231F"); c.rectangle(R + 20, -110, 220, 40); c.fill()
        for wx in (R + 70, R + 190):
            src(c, "#000000"); c.arc(wx, -42, 44, 0, 6.3); c.fill(); src(c, "#3A4766"); c.arc(wx, -42, 16, 0, 6.3); c.fill()
        glow(c, R + 225, -120, 40, "#FFF3C4", 0.8)
    else:
        src(c, "#2C3646"); c.rectangle(R - 60, -70, 14, 70); c.fill()      # landing gear
    glow(c, L - 2, -110, 26, C["red"], 0.85)
    if o.get("open"):
        # rear end view inset: open doors at the left end
        src(c, "#0A0D14"); c.rectangle(L + 10, -H - 60, 150, H - 20); c.fill()
        if not o.get("empty"):
            for r in range(6):
                for k in range(2):
                    src(c, "#8C7B63"); c.rectangle(L + 18 + k * 70, -100 - r * 50, 62, 40); c.fill()
                    src(c, "#F6EBDD"); c.arc(L + 34 + k * 70, -104 - r * 50, 9, 3.2, 6.2); c.fill()
                    c.arc(L + 64 + k * 70, -104 - r * 50, 9, 3.2, 6.2); c.fill()
        src(c, mix(col, "#000000", 0.25)); c.move_to(L, -H - 70); c.line_to(L - 110, -H - 40); c.line_to(L - 110, -100); c.line_to(L, -70); c.close_path(); c.fill()
    c.restore()


def pr_streetview(c, x, y, s, t, o):
    """Phone/monitor-style Street View screenshot: a street with a fruit shop (green awning, crates), two pixelated
    faceless men talking, a yellow pegman and arrows; y = centre. o.zoom: red circle pulses around the left man;
    o.text: caption bar under the screen; o.blur: the whole picture is blocky (low-res)."""
    c.save(); c.translate(x, y); c.scale(s, s)
    W, H = 760, 520
    src(c, "#05070D"); rrect(c, -W / 2 - 22, -H / 2 - 22, W + 44, H + 44, 30); c.fill()
    c.save(); c.rectangle(-W / 2, -H / 2, W, H); c.clip()
    g = cairo.LinearGradient(0, -H / 2, 0, H / 2); g.add_color_stop_rgb(0, *rgb("#9CC6F0")[:3]); g.add_color_stop_rgb(1, *rgb("#D9E7F5")[:3])
    c.set_source(g); c.rectangle(-W / 2, -H / 2, W, H); c.fill()
    src(c, "#E7D9C0"); c.rectangle(-W / 2, -H / 2 + 40, W, 330); c.fill()                 # building
    src(c, "#C8B79A")
    for wx in (-300, -120, 60, 240):
        c.rectangle(wx, -H / 2 + 70, 90, 70); c.fill()
    for k in range(9):                                                                     # green striped awning
        src(c, "#2E8B57" if k % 2 == 0 else "#F2F2F2"); c.rectangle(-W / 2 + 40 + k * 76, -H / 2 + 175, 76, 44); c.fill()
    src(c, "#3B2A1A"); c.rectangle(-W / 2 + 40, -H / 2 + 219, 684, 150); c.fill()       # shop interior
    for k in range(6):                                                                     # fruit crates
        bx = -W / 2 + 60 + k * 112
        src(c, "#A9743F"); c.rectangle(bx, -H / 2 + 300, 96, 60); c.fill()
        for q in range(4):
            src(c, ["#E5262A", "#FF8A1F", "#FFC83D", "#4CAF50"][(k + q) % 4]); c.arc(bx + 14 + q * 22, -H / 2 + 300, 12, 0, 6.3); c.fill()
    src(c, "#8D949E"); c.rectangle(-W / 2, -H / 2 + 370, W, H - 370); c.fill()         # pavement
    # two men
    for i, (mx, sc) in enumerate(((-90, 1.0), (60, 0.96))):
        hy = -H / 2 + 250
        src(c, "#1B2433"); rrect(c, mx - 38, hy + 40, 76, 150, 20); c.fill()
        src(c, "#2A3346"); c.rectangle(mx - 30, hy + 180, 22, 90); c.fill(); c.rectangle(mx + 8, hy + 180, 22, 90); c.fill()
        # pixelated head
        for a in range(3):
            for b in range(3):
                src(c, ["#C9A68A", "#B38C70", "#D4B49A"][(a + b + i) % 3]); c.rectangle(mx - 27 + a * 18, hy - 22 + b * 18, 18, 18); c.fill()
    if o.get("blur"):
        for a in range(0, W, 40):
            for b in range(0, H, 40):
                src(c, "#FFFFFF", 0.05 * ((a // 40 + b // 40) % 2)); c.rectangle(-W / 2 + a, -H / 2 + b, 40, 40); c.fill()
    # street view UI: arrows + pegman
    src(c, "#FFFFFF", 0.85)
    for ax in (-60, 60):
        c.move_to(ax - 30, H / 2 - 40); c.line_to(ax, H / 2 - 70); c.line_to(ax + 30, H / 2 - 40); c.close_path(); c.fill()
    src(c, "#FFC83D"); c.arc(W / 2 - 50, -H / 2 + 45, 14, 0, 6.3); c.fill(); rrect(c, W / 2 - 64, -H / 2 + 62, 28, 44, 8); c.fill()
    c.restore()
    if o.get("zoom"):
        k = 0.5 + 0.5 * math.sin(t * 6)
        c.set_line_width(10); src(c, C["red"], 0.8 + 0.2 * k); c.arc(-90, -H / 2 + 260, 78 + 8 * k, 0, 6.3); c.stroke()
    if o.get("text"):
        label(c, o["text"], 0, H / 2 + 70, 52, C["yel"], HEADF)
    c.restore()


def pr_camcar(c, x, y, s, t, o):
    """Street-mapping car: a small hatchback with a tall mast and a ball camera on the roof (generic, no logo);
    y = ground; o.dir; o.flash: the camera flashes."""
    c.save(); c.translate(x, y); c.scale(s * o.get("dir", 1), s)
    src(c, "#000000", 0.4); c.save(); c.scale(1, 0.12); c.arc(0, 0, 300, 0, 6.3); c.restore(); c.fill()
    src(c, "#E9EEF5")
    c.move_to(-240, -30); c.line_to(-235, -150); c.line_to(-120, -230); c.line_to(120, -230); c.line_to(200, -130)
    c.line_to(250, -110); c.line_to(255, -30); c.close_path(); c.fill()
    src(c, "#1F3159"); c.move_to(-200, -150); c.line_to(-120, -210); c.line_to(-10, -210); c.line_to(-10, -150); c.close_path(); c.fill()
    c.move_to(10, -210); c.line_to(110, -210); c.line_to(170, -150); c.line_to(10, -150); c.close_path(); c.fill()
    for wx in (-150, 160):
        src(c, "#000000"); c.arc(wx, -30, 48, 0, 6.3); c.fill(); src(c, "#3A4766"); c.arc(wx, -30, 18, 0, 6.3); c.fill()
    src(c, "#3A4250"); c.rectangle(-12, -430, 24, 200); c.fill()
    src(c, "#1A1F29"); c.arc(0, -470, 52, 0, 6.3); c.fill()
    for k in range(6):
        a = k * 1.047 + t * 0.6
        src(c, "#86B6FF", 0.9); c.arc(math.cos(a) * 30, -470 + math.sin(a) * 30, 9, 0, 6.3); c.fill()
    if o.get("flash", True) and (t * 1.5) % 1 < 0.15:
        glow(c, 0, -470, 220, "#FFFFFF", 0.7)
    glow(c, 252, -80, 36, "#FFF3C4", 0.8)
    c.restore()


def pr_copperbars(c, x, y, s, t, o):
    """Gold bars like goldbars, but turning out to be copper: o.reveal wipes a copper colour over every bar from left
    to right (starting at o.at seconds, 0.9 s long), keeping only thin gold edges, with sparks on the wipe front;
    o.cut: everything already copper and a big «Cu» tag above the stack."""
    pr_goldbars(c, x, y, s, t, o)
    c.save(); c.translate(x, y); c.scale(s, s)
    n = int(o.get("n", 4)); bw, bh = 150, 58
    W = (bw + 8) * n
    if o.get("cut"):
        k = 1.0
    elif o.get("reveal"):
        k = max(0.0, min(1.0, (t - o.get("at", 0.3)) / 0.9))
    else:
        k = 0.0
    if k > 0:
        c.save(); c.rectangle(-W / 2 - 10, -bh * n - 10, (W + 20) * k, bh * n + 20); c.clip()
        for r in range(n):
            kk = n - r; y0 = -r * (bh - 6)
            for i in range(kk):
                cx = (i - (kk - 1) / 2) * (bw + 8)
                c.move_to(cx - bw / 2 + 8, y0 - 4); c.line_to(cx + bw / 2 - 8, y0 - 4)
                c.line_to(cx + bw / 2 - 28, y0 - bh + 8); c.line_to(cx - bw / 2 + 28, y0 - bh + 8); c.close_path()
                g = cairo.LinearGradient(0, y0 - bh, 0, y0)
                g.add_color_stop_rgba(0, *rgb("#E08A5A")); g.add_color_stop_rgba(0.5, *rgb("#B8582C")); g.add_color_stop_rgba(1, *rgb("#7A3216"))
                c.set_source(g); c.fill()
        c.restore()
        if k < 1:
            fx = -W / 2 - 10 + (W + 20) * k
            for i in range(8):
                ph = (t * 2.4 + i / 8) % 1
                glow(c, fx + ph * 50, -bh * n * (i / 8) - ph * 60, 18, C["ora"], 0.9 * (1 - ph))
        glow(c, 0, -bh * n / 2, 140 + 50 * n, "#E07A45", 0.18 * k)
    if o.get("cut"):
        label(c, "Cu", 0, -bh * n - 70, 110, "#F08A55", HEADF)
    c.restore()


PROPS.update(eggs=pr_eggs, trailer=pr_trailer, streetview=pr_streetview, camcar=pr_camcar, copperbars=pr_copperbars)


# ============================================================ YouTube 2026-12-20 batch B: Sycamore Gap (lone tree in a dip by
# a Roman wall, felling animation, chainsaw), Manching (Celtic gold «rainbow cups», telecom cabinet with cut fibres),
# fake pilot (crew ID badge on a lanyard)

def pr_sycamore(c, x, y, s, t, o):
    """Lone round-crowned sycamore; y = base of the trunk. o.fall_at: from that second the tree tips over to the right
    (1.3 s, with a bounce); o.angle: fixed tilt in degrees (90 = lying); o.stump: only the cut stump is left (with fresh
    pale cut face; o.shoots adds small green shoots); o.glow (default True): moonlit rim."""
    c.save(); c.translate(x, y); c.scale(s, s)
    if o.get("stump"):
        src(c, "#000000", 0.4); c.save(); c.scale(1, 0.16); c.arc(0, 0, 150, 0, 6.3); c.fill(); c.restore()
        src(c, "#3A2A1E"); c.move_to(-70, 0); c.line_to(-52, -70); c.line_to(52, -70); c.line_to(70, 0); c.close_path(); c.fill()
        src(c, "#E8C98F"); c.save(); c.translate(0, -70); c.scale(1, 0.32); c.arc(0, 0, 54, 0, 6.3); c.fill(); c.restore()
        c.set_line_width(3); src(c, "#B08850")
        for r in (14, 28, 42):
            c.save(); c.translate(0, -70); c.scale(1, 0.32); c.arc(0, 0, r, 0, 6.3); c.stroke(); c.restore()
        if o.get("shoots"):
            for k, (dx, h) in enumerate(((-44, 70), (40, 90), (-10, 55))):
                sw = 4 * math.sin(t * 2 + k)
                c.set_line_width(5); src(c, "#4FA35E"); c.move_to(dx, -40); c.curve_to(dx, -40 - h * 0.5, dx + sw, -40 - h * 0.8, dx + sw, -40 - h); c.stroke()
                src(c, "#6CCB74"); c.save(); c.translate(dx + sw, -40 - h); c.rotate(0.6); c.scale(1, 0.55); c.arc(0, 0, 18, 0, 6.3); c.fill(); c.restore()
        c.restore(); return
    ang = o.get("angle", 0)
    if o.get("fall_at") is not None:
        k = max(0.0, min(1.0, (t - o["fall_at"]) / 1.3))
        ang = 62 * (k ** 2.2)
        if k >= 1:
            ang = 62 - 4 * math.exp(-(t - o["fall_at"] - 1.3) * 6) * abs(math.sin((t - o["fall_at"] - 1.3) * 18))
    # stump stays when tilted
    if ang > 0:
        src(c, "#3A2A1E"); c.move_to(-46, 0); c.line_to(-40, -40); c.line_to(40, -40); c.line_to(46, 0); c.close_path(); c.fill()
        src(c, "#E8C98F"); c.save(); c.translate(0, -40); c.scale(1, 0.3); c.arc(0, 0, 38, 0, 6.3); c.fill(); c.restore()
    src(c, "#000000", 0.35); c.save(); c.scale(1, 0.14); c.arc(0, 0, 260, 0, 6.3); c.fill(); c.restore()
    c.save()
    if ang > 0:
        c.translate(30, -40); c.rotate(math.radians(ang)); c.translate(-30, 40)
    # trunk + main branches
    src(c, "#2B1F17")
    c.move_to(-46, 0); c.curve_to(-40, -150, -30, -260, -26, -380); c.line_to(26, -380); c.curve_to(30, -260, 40, -150, 46, 0)
    c.close_path(); c.fill()
    c.set_line_width(26); c.set_line_cap(cairo.LINE_CAP_ROUND)
    for a, l in ((-0.75, 220), (0.7, 230), (-0.2, 240), (0.25, 210)):
        c.move_to(0, -360); c.line_to(math.sin(a) * l, -360 - math.cos(a) * l); c.stroke()
    c.set_line_cap(cairo.LINE_CAP_BUTT)
    # crown: clustered blobs
    rnd = random.Random(42)
    blobs = [(rnd.uniform(-260, 260), rnd.uniform(-760, -420), rnd.uniform(90, 150)) for _ in range(26)]
    sway = 6 * math.sin(t * 1.3)
    for bx, by, br in blobs:
        src(c, "#14301F"); c.arc(bx + sway * (by / -700), by, br, 0, 6.3); c.fill()
    for bx, by, br in blobs:
        if by < -560 or bx > 80:
            src(c, "#2C5A3C", 0.9); c.arc(bx + sway * (by / -700) + br * 0.18, by - br * 0.2, br * 0.62, 0, 6.3); c.fill()
    if o.get("glow", True):
        for bx, by, br in blobs[:10]:
            src(c, "#9FC9B0", 0.16); c.arc(bx + br * 0.35, by - br * 0.4, br * 0.35, 0, 6.3); c.fill()
    c.restore()
    c.restore()


def bg_gap(ctx, t, cam, sc):
    """Moorland at night: two grassy hills meeting in a dip, an old stone wall running along the crests and down into
    the dip; a lone sycamore stands in the dip (sc.tree: full (default) | fall (falls at sc.fall_at, default 0.6) |
    felled (lying across the wall) | stump | shoots | none). Storm clouds; ground for figures 1700."""
    with Layer(ctx, cam, 0.0) as c:
        sky(c, "#050B1C", "#1C2B4A"); stars(c, t, 40, 500); moon(c, 820, 360, 54)
        for i in range(4):
            xx = ((i * 330 + t * 25) % (W + 700)) - 350
            src(c, "#0C1428", 0.75); c.save(); c.translate(xx, 260 + i * 90); c.scale(2.4, 0.5); c.arc(0, 0, 160, 0, 6.3); c.fill(); c.restore()
    with Layer(ctx, cam, 0.35) as c:
        src(c, "#0E1A2E"); c.move_to(-400, 1050); c.curve_to(0, 900, 300, 980, W / 2, 1250)
        c.curve_to(W - 300, 980, W, 880, W + 400, 1020); c.line_to(W + 400, H + 400); c.line_to(-400, H + 400); c.close_path(); c.fill()
    with Layer(ctx, cam, 0.55) as c:
        # near hills with the dip at (W/2, 1420)
        def crest(c):
            c.move_to(-400, 1120); c.curve_to(60, 1080, 300, 1200, W / 2, 1420)
            c.curve_to(W - 300, 1200, W - 60, 1060, W + 400, 1100)
        src(c, "#13233A"); crest(c); c.line_to(W + 400, H + 400); c.line_to(-400, H + 400); c.close_path(); c.fill()
        # stone wall along the crest
        c.set_line_width(34); src(c, "#5A5F68"); crest(c); c.stroke()
        c.set_line_width(6); src(c, "#8C93A0", 0.7)
        c.save(); c.translate(0, -16); crest(c); c.restore(); c.stroke()
        def bez(p0, p1, p2, p3, u):
            return tuple((1 - u) ** 3 * p0[i] + 3 * (1 - u) ** 2 * u * p1[i] + 3 * (1 - u) * u * u * p2[i] + u ** 3 * p3[i] for i in (0, 1))
        c.set_line_width(3); src(c, "#2E333B", 0.9)
        for seg in (((-400, 1120), (60, 1080), (300, 1200), (W / 2, 1420)), ((W / 2, 1420), (W - 300, 1200), (W - 60, 1060), (W + 400, 1100))):
            for k in range(1, 24):
                px, py = bez(*seg, k / 24)
                c.move_to(px, py - 16); c.line_to(px, py + 16); c.stroke()
        tree = sc.get("tree", "full")
        if tree in ("full", "fall"):
            pr_sycamore(c, W / 2, 1430, 0.72, t, {"fall_at": sc.get("fall_at", 0.6)} if tree == "fall" else {})
        elif tree == "felled":
            pr_sycamore(c, W / 2, 1430, 0.72, t, {"angle": 62})
        elif tree in ("stump", "shoots"):
            pr_sycamore(c, W / 2, 1430, 0.72, t, {"stump": True, "shoots": tree == "shoots"})
        fog_band(c, t, 1450, 220, 0.12)
    with Layer(ctx, cam, 0.9) as c:
        ground(c, 1700, "#04070F", "#0E1828")
        rnd = random.Random(8)
        src(c, "#1B2A3E")
        for i in range(40):
            xx = rnd.uniform(-200, W + 200); yy = rnd.uniform(1705, 1760)
            c.move_to(xx, yy); c.line_to(xx + 6, yy - 30); c.line_to(xx + 12, yy); c.close_path(); c.fill()


def pr_chainsaw(c, x, y, s, t, o):
    """Chainsaw seen from the side, bar pointing right; y = centre. o.on (default True): shakes, chain runs and sawdust
    flies off the tip; o.dir = -1 flips."""
    on = o.get("on", True)
    jx = (math.sin(t * 90) * 3) if on else 0
    c.save(); c.translate(x + jx, y + (math.cos(t * 77) * 2 if on else 0)); c.scale(s * o.get("dir", 1), s)
    # bar
    src(c, "#B8C2D0"); rrect(c, 40, -34, 420, 68, 34); c.fill()
    src(c, "#7D8899"); rrect(c, 60, -14, 380, 28, 14); c.fill()
    c.set_line_width(8); c.set_dash([14, 10], (-t * 600) % 24 if on else 0); src(c, "#3A404A"); rrect(c, 40, -34, 420, 68, 34); c.stroke()
    c.set_dash([])
    # body
    src(c, "#E8701E"); rrect(c, -260, -110, 320, 190, 34); c.fill()
    src(c, "#B34F0F"); rrect(c, -260, 30, 320, 50, 20); c.fill()
    src(c, "#1C1F25"); rrect(c, -210, -80, 120, 60, 12); c.fill()
    c.set_line_width(26); src(c, "#1C1F25")
    c.move_to(-280, -60); c.curve_to(-380, -60, -380, 40, -280, 40); c.stroke()                # rear handle
    c.move_to(-60, -110); c.curve_to(-60, -200, 40, -200, 40, -110); c.stroke()                  # top handle
    if on:
        rnd = random.Random(int(t * 12))
        for i in range(14):
            ph = (t * 3 + i / 14) % 1
            src(c, "#E8C98F", 1 - ph)
            c.arc(470 + ph * 220 + rnd.uniform(-20, 20), 20 + ph * 160 * rnd.uniform(-0.6, 1.2), 7, 0, 6.3); c.fill()
        src(c, "#9AA7C0", 0.25); c.arc(-300, -140 - (t * 80) % 120, 30, 0, 6.3); c.fill()
    c.restore()


def pr_staters(c, x, y, s, t, o):
    """Pile of small cup-shaped Celtic gold coins (bowl-shaped staters with a simple dotted pattern), glinting;
    y = bottom; o.n = coin count (default 18); o.missing: dashed empty outline + «?» instead."""
    c.save(); c.translate(x, y); c.scale(s, s)
    if o.get("missing"):
        c.set_line_width(6); c.set_dash([18, 12]); src(c, "#FFFFFF", 0.6)
        c.save(); c.scale(1, 0.42); c.arc(0, -120, 260, 0, 6.3); c.restore(); c.stroke(); c.set_dash([])
        label(c, "?", 0, -20, 220, C["yel"], HEADF)
        c.restore(); return
    glow(c, 0, -60, 340, C["yel"], 0.25)
    rnd = random.Random(11); n = int(o.get("n", 18))
    pts = []
    for i in range(n):
        row = int((math.sqrt(8 * i + 1) - 1) / 2)
        pts.append((rnd.uniform(-240, 240) * (1 - row * 0.12), -20 - row * 26 - rnd.uniform(0, 30), rnd.uniform(-0.5, 0.5)))
    pts.sort(key=lambda p: p[1])
    for i, (px, py, rot) in enumerate(pts):
        c.save(); c.translate(px, py); c.rotate(rot)
        src(c, "#8A5A10"); c.save(); c.scale(1, 0.55); c.arc(0, 10, 62, 0, 6.3); c.fill(); c.restore()
        g = cairo.RadialGradient(-18, -10, 4, 0, 0, 64)
        g.add_color_stop_rgb(0, *hexc("#FFF1A8")[:3]); g.add_color_stop_rgb(0.6, *hexc("#F0B92E")[:3]); g.add_color_stop_rgb(1, *hexc("#B07A16")[:3])
        c.set_source(g); c.save(); c.scale(1, 0.55); c.arc(0, 0, 60, 0, 6.3); c.fill(); c.restore()
        src(c, "#9A6A12", 0.8)
        for k in range(5):
            a = k * 1.256; c.arc(math.cos(a) * 30, math.sin(a) * 14, 5, 0, 6.3); c.fill()
        tw = 0.5 + 0.5 * math.sin(t * 4 + i * 1.9)
        if tw > 0.85:
            glow(c, -20, -8, 40, "#FFFFFF", 0.8 * tw)
        c.restore()
    c.restore()


def pr_cablebox(c, x, y, s, t, o):
    """Grey street telecom cabinet with its door open and bundles of coloured fibre-optic cables inside; y = bottom.
    o.cut: the bundles are cut in the middle (frayed glowing ends, sparks) and a red «нет сети» blink; o.glow: light
    pulses run along the fibres (default True when not cut)."""
    c.save(); c.translate(x, y); c.scale(s, s)
    src(c, "#000000", 0.4); c.save(); c.scale(1, 0.12); c.arc(0, 0, 260, 0, 6.3); c.fill(); c.restore()
    src(c, "#6B7383"); rrect(c, -200, -620, 400, 620, 14); c.fill()
    src(c, "#1A1F29"); rrect(c, -176, -596, 352, 560, 8); c.fill()
    # open door to the right
    src(c, "#575E6C"); c.move_to(200, -620); c.line_to(330, -580); c.line_to(330, -40); c.line_to(200, 0); c.close_path(); c.fill()
    cols = ["#E5262A", "#FFC83D", "#38E07B", "#4F8DFF", "#FF8A1F", "#E8E8E8", "#B05CFF", "#2ED3D3"]
    cut = o.get("cut")
    for i, col in enumerate(cols):
        xx = -140 + i * 40
        c.set_line_width(14); src(c, col)
        if cut:
            c.move_to(xx, -580); c.curve_to(xx + 6, -500, xx - 6, -420, xx + 4, -360); c.stroke()
            c.move_to(xx + 8, -260); c.curve_to(xx, -200, xx + 10, -120, xx, -40); c.stroke()
            glow(c, xx + 4, -360, 26, col, 0.6 + 0.4 * math.sin(t * 20 + i))
            glow(c, xx + 8, -260, 22, col, 0.5)
        else:
            c.move_to(xx, -580); c.curve_to(xx + 6, -400, xx - 6, -220, xx, -40); c.stroke()
            if o.get("glow", True):
                ph = (t * 0.9 + i * 0.13) % 1
                glow(c, xx, -580 + ph * 540, 26, "#FFFFFF", 0.7)
    if cut:
        rnd = random.Random(int(t * 15))
        for k in range(10):
            src(c, "#FFE28A", rnd.uniform(0.4, 1)); c.arc(rnd.uniform(-150, 150), rnd.uniform(-380, -240), rnd.uniform(3, 7), 0, 6.3); c.fill()
        if (t * 2) % 1 < 0.6:
            src(c, C["red"]); rrect(c, -170, -700, 340, 70, 14); c.fill()
            label(c, o.get("text", "НЕТ СЕТИ"), 0, -650, 46, "#FFFFFF", HEADF, shadow=False)
    c.restore()


def pr_badge(c, x, y, s, t, o):
    """Airline crew ID badge on a lanyard, swinging slightly: faceless silhouette photo, wings logo, o.text (big
    line, default «CREW»), o.sub (small line); o.fake: a red diagonal «FAKE» stamp across it."""
    c.save(); c.translate(x, y); c.rotate(math.radians(4 * math.sin(t * 1.6))); c.scale(s, s)
    c.set_line_width(18); src(c, "#2E5BBA"); c.move_to(-120, -520); c.line_to(-30, -200); c.move_to(120, -520); c.line_to(30, -200); c.stroke()
    src(c, "#9AA7C0"); rrect(c, -30, -215, 60, 40, 8); c.fill()
    glow(c, 0, 0, 380, C["cool"], 0.2)
    src(c, "#F4F6FA"); rrect(c, -210, -180, 420, 560, 26); c.fill()
    src(c, "#1F3B7A"); c.rectangle(-210, -150, 420, 100); c.fill()
    # wings
    src(c, C["yel"]); c.arc(0, -100, 20, 0, 6.3); c.fill()
    for d in (-1, 1):
        for k in range(3):
            c.move_to(d * 22, -108 + k * 10); c.line_to(d * (120 - k * 22), -118 + k * 12); c.line_to(d * 22, -96 + k * 10); c.close_path(); c.fill()
    # photo
    src(c, "#C9D3E6"); rrect(c, -110, -20, 220, 230, 12); c.fill()
    src(c, "#3A4766"); c.arc(0, 60, 52, 0, 6.3); c.fill()
    c.move_to(-90, 210); c.curve_to(-90, 120, 90, 120, 90, 210); c.close_path(); c.fill()
    label(c, o.get("text", "CREW"), 0, 290, 70, "#1F3B7A", HEADF, shadow=False)
    if o.get("sub"):
        label(c, o["sub"], 0, 345, 34, "#5B6B8A", LABF, shadow=False)
    if o.get("fake"):
        k = pop(t, o.get("at", 0.3))
        if k > 0:
            c.save(); c.rotate(-0.4); c.scale(k, k)
            c.set_line_width(10); src(c, C["red"], 0.9); rrect(c, -200, -60, 400, 120, 14); c.stroke()
            label(c, "FAKE", 0, 38, 100, C["red"], HEADF, shadow=False)
            c.restore()
    c.restore()


_old_vitrine = pr_vitrine


def pr_vitrine2(c, x, y, s, t, o):
    """pr_vitrine + o.item = coins (pile of Celtic staters) | empty."""
    item = o.get("item")
    if item in ("coins", "empty"):
        c.save(); c.translate(x, y); c.scale(s, s)
        if item == "coins":
            pr_staters(c, 0, -372, 0.55, t, {"n": 15})
        c.restore()
        _old_vitrine(c, x, y, s, t, dict(o, item="none"))
        return
    _old_vitrine(c, x, y, s, t, o)


def pr_mobile(c, x, y, s, t, o):
    """Modern smartphone held upright; y = centre. Screen shows a dark night video: o.scene = tree (lone tree, default)
    | none; a red «REC» dot and a play bar; o.text: caption under the phone."""
    c.save(); c.translate(x, y); c.scale(s, s)
    glow(c, 0, 0, 420, C["cool"], 0.22)
    src(c, "#0B0E14"); rrect(c, -190, -380, 380, 760, 50); c.fill()
    c.set_line_width(5); src(c, "#3A4250"); rrect(c, -190, -380, 380, 760, 50); c.stroke()
    c.save(); rrect(c, -170, -350, 340, 700, 32); c.clip()
    g = cairo.LinearGradient(0, -350, 0, 350); g.add_color_stop_rgb(0, *rgb("#0A1428")[:3]); g.add_color_stop_rgb(1, *rgb("#1E2C46")[:3])
    c.set_source(g); c.paint()
    if o.get("scene", "tree") == "tree":
        src(c, "#2B3D58"); c.move_to(-200, 120); c.curve_to(-60, 110, -40, 190, 0, 200); c.curve_to(40, 190, 60, 110, 200, 120)
        c.line_to(200, 400); c.line_to(-200, 400); c.close_path(); c.fill()
        pr_sycamore(c, 0, 205, 0.33, t, {"glow": False})
        for i in range(30):
            xx = ((i * 53 + t * 300) % 400) - 200; yy = ((i * 97 + t * 900) % 700) - 350
            src(c, "#9FB6DA", 0.35); c.move_to(xx, yy); c.line_to(xx - 6, yy + 24); c.set_line_width(2); c.stroke()
    if (t * 1.5) % 1 < 0.6:
        src(c, C["red"]); c.arc(-120, -300, 14, 0, 6.3); c.fill()
    label(c, "REC", -95, -288, 34, "#FFFFFF", HEADF, align="l", shadow=False)
    src(c, "#FFFFFF", 0.35); c.rectangle(-140, 300, 280, 8); c.fill()
    src(c, C["red"]); c.rectangle(-140, 300, 280 * ((t * 0.25) % 1), 8); c.fill()
    c.restore()
    src(c, "#05070D"); rrect(c, -50, -368, 100, 22, 11); c.fill()
    if o.get("text"):
        label(c, o["text"], 0, 470, 56, C["yel"], HEADF)
    c.restore()


PROPS.update(mobile=pr_mobile, sycamore=pr_sycamore, chainsaw=pr_chainsaw, staters=pr_staters, cablebox=pr_cablebox, badge=pr_badge,
             vitrine=pr_vitrine2)
BGS.update(gap=bg_gap)
GROUND.update(gap=1700)


# --- library book thefts (2026-12-20, «Охота за Пушкиным») ---------------------------------------------------------

def bg_library(ctx, t, cam, sc):
    """Old university reading room at night: tall bookshelves on both sides, an arched window in the middle,
    a long reading table with two green lamps in front (ground 1660)."""
    with Layer(ctx, cam, 0.15) as c:
        src(c, "#1E1812"); c.rectangle(-400, -400, W + 800, H + 800); c.fill()
        glow(c, 540, 760, 620, C["warm"], 0.08)
        src(c, "#0A1328"); c.move_to(380, 1050); c.line_to(380, 520); c.arc(540, 520, 160, math.pi, 2 * math.pi)
        c.line_to(700, 1050); c.close_path(); c.fill()
        src(c, C["cool"], 0.14); c.move_to(380, 1050); c.line_to(380, 520); c.arc(540, 520, 160, math.pi, 2 * math.pi)
        c.line_to(700, 1050); c.close_path(); c.fill()
        src(c, C["moon"], 0.8); c.arc(600, 470, 34, 0, 2 * math.pi); c.fill()
        c.set_line_width(10); src(c, "#2A2018")
        c.move_to(540, 360); c.line_to(540, 1050); c.stroke(); c.move_to(380, 760); c.line_to(700, 760); c.stroke()
        rnd = random.Random(11)
        for x0, x1 in ((-400, 330), (750, W + 400)):
            src(c, "#140F0A"); c.rectangle(x0, 120, x1 - x0, 1300); c.fill()
            for sh in range(7):
                y0 = 160 + sh * 180
                src(c, "#4A3222"); c.rectangle(x0, y0 + 150, x1 - x0, 16); c.fill()
                bx = x0 + 8
                while bx < x1 - 20:
                    bw = rnd.randint(18, 34); bh = rnd.randint(95, 145)
                    src(c, rnd.choice(["#6B2A22", "#2C4A3A", "#3B3F6B", "#7A5A2A", "#4E2E44", "#5A4630"]))
                    c.rectangle(bx, y0 + 150 - bh, bw, bh); c.fill()
                    src(c, C["yel"], 0.35); c.rectangle(bx + 3, y0 + 150 - bh + 18, bw - 6, 4); c.fill()
                    bx += bw + 3
    with Layer(ctx, cam, 0.7) as c:
        src(c, "#120C08"); c.rectangle(-400, 1660, W + 800, 600); c.fill()
        src(c, "#4A2E1A"); c.rectangle(-100, 1420, W + 200, 36); c.fill()            # reading table
        src(c, "#2E1C10"); c.rectangle(-100, 1456, W + 200, 40); c.fill()
        for lx in (190, 890):
            src(c, "#1F6B4F"); c.save(); c.translate(lx, 1330); c.scale(1, 0.5); c.arc(0, 0, 70, math.pi, 2 * math.pi); c.restore(); c.fill()
            src(c, "#B08A3A"); c.rectangle(lx - 5, 1330, 10, 80); c.fill(); c.rectangle(lx - 40, 1408, 80, 12); c.fill()
            c.save(); c.translate(lx, 1420); c.scale(1, 0.18); glow(c, 0, 0, 260, C["warm"], 0.55); c.restore()


BGS.update(library=bg_library)
GROUND.update(library=1660)


def pr_book(c, x, y, s, t, o):
    """Old 19th-century book, front cover; y = centre. o.text: title on the cover (e.g. «ПУШКИН»), o.sub: small line
    (year), o.stamp: round library stamp text (e.g. «БИБЛИОТЕКА»), o.fake: a red «КОПИЯ» band, o.open: shown open,
    o.col: cover colour, o.r: rotation in degrees."""
    c.save(); c.translate(x, y); c.rotate(math.radians(o.get("r", -4))); c.scale(s, s)
    glow(c, 0, 0, 380, C["warm"], 0.16)
    if o.get("open"):
        src(c, "#3A2016"); rrect(c, -330, -230, 660, 460, 14); c.fill()
        for sgn in (-1, 1):
            src(c, "#E9DFC6"); c.move_to(0, -200); c.curve_to(sgn * 120, -225, sgn * 220, -215, sgn * 310, -205)
            c.line_to(sgn * 310, 205); c.curve_to(sgn * 220, 195, sgn * 120, 200, 0, 215); c.close_path(); c.fill()
            c.set_line_width(4); src(c, "#7A6A50", 0.6)
            for k in range(9):
                yy = -150 + k * 34
                c.move_to(sgn * 40, yy); c.line_to(sgn * (270 - (k % 3) * 30), yy); c.stroke()
        src(c, "#8A7A60"); c.rectangle(-3, -205, 6, 420); c.fill()
        if o.get("text"):
            label(c, o["text"], 150, -170, 34, C["ink"], HEADF, shadow=False)
    else:
        src(c, "#E9DFC6"); rrect(c, -205, -275, 420, 560, 10); c.fill()                     # page block
        src(c, o.get("col", "#5A1E18")); rrect(c, -220, -290, 420, 560, 12); c.fill()
        src(c, "#3A120E"); c.rectangle(-220, -290, 46, 560); c.fill()                       # spine
        c.set_line_width(6); src(c, C["yel"], 0.8); rrect(c, -150, -240, 310, 460, 8); c.stroke()
        c.set_line_width(3); rrect(c, -132, -222, 274, 424, 6); c.stroke()
        if o.get("text"):
            label(c, o["text"], 5, -80, 50 if len(o["text"]) < 9 else 38, C["yel"], HEADF, shadow=False)
        if o.get("sub"):
            label(c, o["sub"], 5, 0, 34, C["yel"], LABF, shadow=False)
        src(c, C["yel"], 0.8); c.move_to(-60, 60); c.line_to(70, 60); c.set_line_width(4); c.stroke()
    if o.get("stamp"):
        st = sm(p(t, 0.2, 0.5)) if o.get("stamp_in") else 1
        c.save(); c.translate(110, 150); c.rotate(-0.25); c.scale(0.6 + 0.4 * st, 0.6 + 0.4 * st)
        c.set_line_width(7); src(c, "#3D6BD8", 0.85 * st); c.arc(0, 0, 86, 0, 2 * math.pi); c.stroke()
        c.set_line_width(3); c.arc(0, 0, 66, 0, 2 * math.pi); c.stroke()
        label(c, o["stamp"], 0, 10, 22, "#3D6BD8", HEADF, a=0.9 * st, shadow=False)
        c.restore()
    if o.get("fake"):
        c.save(); c.rotate(-0.35)
        src(c, C["red"], 0.9); c.rectangle(-330, -45, 660, 90); c.fill()
        label(c, o.get("fake_text", "КОПИЯ"), 0, 22, 64, "#FFFFFF", HEADF, shadow=False)
        c.restore()
    c.restore()


def pr_ruler(c, x, y, s, t, o):
    """Wooden measuring ruler with cm marks, slightly tilted; y = centre."""
    c.save(); c.translate(x, y); c.rotate(math.radians(o.get("r", -10))); c.scale(s, s)
    src(c, "#D9B26A"); rrect(c, -340, -38, 680, 76, 8); c.fill()
    src(c, "#A88445"); c.rectangle(-340, 22, 680, 16); c.fill()
    c.set_line_width(3); src(c, C["ink"], 0.85)
    for i in range(0, 31):
        xx = -320 + i * 21.3
        c.move_to(xx, -38); c.line_to(xx, -38 + (26 if i % 5 == 0 else 14)); c.stroke()
        if i % 5 == 0:
            label(c, str(i), xx, 14, 20, C["ink"], LABF, shadow=False)
    c.restore()


def pr_dna(c, x, y, s, t, o):
    """Glowing double helix (DNA), slowly turning; y = centre; o.text: caption under it."""
    c.save(); c.translate(x, y); c.scale(s, s)
    glow(c, 0, 0, 360, C["cool"], 0.25)
    for i in range(26):
        yy = -300 + i * 24
        ph = i * 0.45 + t * 2.4
        x1 = 110 * math.sin(ph); x2 = -x1
        c.set_line_width(5); src(c, "#9FB6DA", 0.5 + 0.4 * abs(math.cos(ph)))
        c.move_to(x1, yy); c.line_to(x2, yy); c.stroke()
        src(c, C["cool"]); c.arc(x1, yy, 11, 0, 6.3); c.fill()
        src(c, C["yel"]); c.arc(x2, yy, 11, 0, 6.3); c.fill()
    if o.get("text"):
        label(c, o["text"], 0, 380, 50, C["yel"], HEADF)
    c.restore()


def pr_cards(c, x, y, s, t, o):
    """Fan of library reader cards from different cities; y = centre; o.items: city names."""
    items = o.get("items", ["МЮНХЕН", "ВИЛЬНЮС", "ПАРИЖ", "ВЕНА"])
    c.save(); c.translate(x, y); c.scale(s, s)
    n = len(items)
    for i, it in enumerate(items):
        k = sm(p(t, 0.1 + i * 0.12, 0.35 + i * 0.12))
        c.save(); c.rotate(math.radians((i - (n - 1) / 2) * 14 * k)); c.translate(0, -40)
        src(c, ["#F3EEE2", "#DCE8F7", "#F7E6C8", "#E3F0DE", "#F2DDE0"][i % 5]); rrect(c, -170, -260, 340, 220, 14); c.fill()
        src(c, ["#3B5A86", "#7A2A22", "#2C6A4A", "#6B4A1A", "#4E2E64"][i % 5]); c.rectangle(-170, -260, 340, 54); c.fill()
        label(c, "ЧИТАТЕЛЬ", 0, -222, 26, "#FFFFFF", HEADF, shadow=False)
        label(c, it, 0, -120, 34, C["ink"], HEADF, shadow=False)
        src(c, "#9AA7C0"); c.rectangle(-140, -90, 70, 40); c.fill()
        c.restore()
    c.restore()


PROPS.update(book=pr_book, ruler=pr_ruler, dna=pr_dna, cards=pr_cards)


def bg_garage(ctx, t, cam, sc):
    """Multi-storey parking garage at night: low concrete ceiling with strip lights, round pillars, a big «P» sign,
    a stairwell door with a green exit sign on the right (ground 1660). sc.exit = False hides the stairwell door."""
    with Layer(ctx, cam, 0.15) as c:
        src(c, "#121A2A"); c.rectangle(-400, -400, W + 800, H + 800); c.fill()
        src(c, "#0A0F1A"); c.rectangle(-400, -400, W + 800, 760); c.fill()                     # ceiling slab
        src(c, "#1C2538"); c.rectangle(-400, 340, W + 800, 30); c.fill()
        for i, lx in enumerate((-120, 200, 520, 840, 1160)):
            fl = 0.55 if (i == 2 and (t * 3) % 1 < 0.12) else 1.0
            src(c, "#EAF2FF", 0.85 * fl); c.rectangle(lx, 380, 180, 14); c.fill()
            glow(c, lx + 90, 420, 260, "#BFD3FF", 0.12 * fl)
        src(c, "#0F1626"); c.rectangle(-400, 1100, W + 800, 560); c.fill()                    # back wall
        c.set_line_width(4); src(c, "#253048")
        for k in range(-3, 10):
            c.move_to(k * 160, 1100); c.line_to(k * 160, 1660); c.stroke()
        rrect(c, 130, 420, 140, 140, 16); src(c, "#1E5BC6"); c.fill()                       # P sign (above subtitles)
        label(c, "P", 200, 530, 110, "#FFFFFF", HEADF, shadow=False)
        if sc.get("exit", True):
            src(c, "#0A0E18"); c.rectangle(760, 1180, 200, 480); c.fill()                     # stairwell door
            src(c, "#24304A"); c.rectangle(772, 1192, 176, 468); c.fill()
            src(c, "#0B1020"); c.rectangle(800, 1230, 120, 150); c.fill()
            src(c, "#1F9A55"); rrect(c, 780, 1100, 160, 56, 8); c.fill()
            glow(c, 860, 1128, 180, "#2EE07A", 0.25)
            label(c, "ВЫХОД", 860, 1142, 30, "#FFFFFF", HEADF, shadow=False)
    with Layer(ctx, cam, 0.45) as c:
        for px in (40, 640):
            g = cairo.LinearGradient(px - 60, 0, px + 60, 0)
            g.add_color_stop_rgb(0, *hexc("#3A465E")[:3]); g.add_color_stop_rgb(1, *hexc("#161E30")[:3])
            c.set_source(g); c.rectangle(px - 60, 360, 120, 1300); c.fill()
            src(c, C["yel"], 0.75)
            for k in range(4):
                c.move_to(px - 60, 1500 + k * 40); c.line_to(px + 60, 1480 + k * 40); c.line_to(px + 60, 1500 + k * 40)
                c.line_to(px - 60, 1520 + k * 40); c.close_path(); c.fill()
    with Layer(ctx, cam, 0.8) as c:
        src(c, "#0B101C"); c.rectangle(-400, 1660, W + 800, 600); c.fill()
        c.set_line_width(8); src(c, "#E9EEF8", 0.5)
        for k in range(-2, 8):
            c.move_to(k * 220, 1700); c.line_to(k * 220 - 120, 1900); c.stroke()


BGS.update(garage=bg_garage)
GROUND.update(garage=1660)


def pr_hole(c, x, y, s, t, o):
    """Big round core-drilled hole in a thick brick-and-concrete wall, seen head-on; y = centre. o.glow: gold light
    from the vault behind (default True); o.dust: falling dust; o.grow: hole opens up during the first 1.2 s."""
    c.save(); c.translate(x, y); c.scale(s, s)
    src(c, "#3A2A24"); c.rectangle(-560, -520, 1120, 1040); c.fill()
    c.set_line_width(5); src(c, "#22160F")
    for row in range(-6, 7):
        yy = row * 80
        c.move_to(-560, yy); c.line_to(560, yy); c.stroke()
        off = 0 if row % 2 else 90
        for k in range(-4, 5):
            c.move_to(k * 180 + off, yy); c.line_to(k * 180 + off, yy + 80); c.stroke()
    gr = sm(p(t, 0, 1.2)) if o.get("grow") else 1
    R = 300 * (0.15 + 0.85 * gr)
    src(c, "#9C9488"); c.arc(0, 0, R + 34, 0, 2 * math.pi); c.fill()                         # concrete ring
    src(c, "#6E675E"); c.arc(0, 0, R + 14, 0, 2 * math.pi); c.fill()
    src(c, "#05070C"); c.arc(0, 0, R, 0, 2 * math.pi); c.fill()
    if o.get("glow", True):
        g = cairo.RadialGradient(0, 40, 10, 0, 0, R)
        g.add_color_stop_rgba(0, *rgb(C["warm"], 0.75)); g.add_color_stop_rgba(1, *rgb(C["warm"], 0.0))
        c.set_source(g); c.arc(0, 0, R, 0, 2 * math.pi); c.fill()
        for k in range(3):                                                                    # boxes behind
            src(c, "#7A5A2A", 0.5); c.rectangle(-R * 0.6 + k * R * 0.42, -R * 0.35, R * 0.34, R * 0.26); c.fill()
            c.rectangle(-R * 0.6 + k * R * 0.42, R * 0.0, R * 0.34, R * 0.26); c.fill()
    if o.get("dust", True):
        rnd = random.Random(5)
        for i in range(40):
            ph = rnd.random(); dx = rnd.uniform(-R, R)
            yy = -R * 0.2 + ((t * 0.35 + ph) % 1) * (R + 520)
            src(c, "#CFC6B8", 0.45); c.arc(dx, yy, rnd.uniform(2, 6), 0, 2 * math.pi); c.fill()
    c.restore()


def pr_alarm(c, x, y, s, t, o):
    """Red fire-alarm call box with a flashing beacon on top and pulsing alarm rings; y = centre. o.text: plate text."""
    c.save(); c.translate(x, y); c.scale(s, s)
    on = (t * 3) % 1 < 0.5
    for k in range(3):
        ph = ((t * 1.2) + k / 3) % 1
        c.set_line_width(10 * (1 - ph) + 2); src(c, C["red"], 0.55 * (1 - ph))
        c.arc(0, -260, 80 + ph * 360, math.pi * 1.1, math.pi * 1.9); c.stroke()
    glow(c, 0, -260, 360, C["red"], 0.55 if on else 0.2)
    src(c, "#3A0C0C"); rrect(c, -70, -300, 140, 70, 20); c.fill()
    src(c, "#FF3B30" if on else "#9E1F1A"); c.arc(0, -300, 62, math.pi, 2 * math.pi); c.fill()
    src(c, "#B3171B"); rrect(c, -220, -220, 440, 440, 34); c.fill()
    src(c, "#7A0E12"); rrect(c, -190, -190, 380, 380, 26); c.fill()
    src(c, "#F2EEE8"); rrect(c, -140, -140, 280, 200, 14); c.fill()
    src(c, "#B3171B"); c.arc(0, -40, 62, 0, 2 * math.pi); c.fill()
    label(c, o.get("text", "ПОЖАР"), 0, 150, 56, "#FFFFFF", HEADF, shadow=False)
    c.restore()


PROPS.update(hole=pr_hole, alarm=pr_alarm)


# --- YouTube y13 2026-12-21: looted portrait in a real-estate ad ---
def pr_portrait(c, x, y, s, t, o):
    """Old-master portrait of a lady in a thick gold frame (faceless silhouette on a dark warm ground); y = centre.
    o.tapestry: instead of the portrait, a patterned tapestry hangs there; o.glow: warm glow behind."""
    c.save(); c.translate(x, y); c.scale(s, s)
    if o.get("glow", True):
        glow(c, 0, 0, 420, C["yel"], 0.18)
    if o.get("tapestry"):
        src(c, "#000000", 0.35); c.rectangle(-205, -245, 430, 520); c.fill()
        src(c, "#6E2B2B"); c.rectangle(-210, -255, 420, 510); c.fill()
        c.set_line_width(10)
        for k in range(6):
            src(c, "#C9A24A" if k % 2 == 0 else "#2F5A4A")
            yy = -210 + k * 80
            c.move_to(-180, yy); 
            for j in range(9):
                c.line_to(-180 + j * 45, yy + (30 if j % 2 else 0))
            c.stroke()
        src(c, "#C9A24A")
        for j in range(12):
            c.rectangle(-200 + j * 35, 255, 8, 40); c.fill()
        c.restore(); return
    bw = o.get("bw")
    fr = ("#2A1E16", "#5A4330", "#2A1E16") if bw else ("#8A6420", "#F2C45C", "#8A6420")
    bgc = ("#9A9A9A", "#2E2E2E") if bw else ("#6B4A30", "#1E140C")
    src(c, "#000000", 0.35); c.rectangle(-190, -235, 410, 510); c.fill()
    g = cairo.LinearGradient(-210, 0, 210, 0)
    g.add_color_stop_rgb(0, *hexc(fr[0])[:3]); g.add_color_stop_rgb(0.5, *hexc(fr[1])[:3]); g.add_color_stop_rgb(1, *hexc(fr[2])[:3])
    c.set_source(g); c.rectangle(-210, -260, 420, 520); c.fill()
    src(c, "#1A120C" if bw else "#6B4A16"); c.set_line_width(6); c.rectangle(-180, -230, 360, 460); c.stroke()
    g2 = cairo.RadialGradient(0, -60, 20, 0, -40, 300)
    g2.add_color_stop_rgb(0, *hexc(bgc[0])[:3]); g2.add_color_stop_rgb(1, *hexc(bgc[1])[:3])
    c.set_source(g2); c.rectangle(-170, -220, 340, 440); c.fill()
    c.save(); c.rectangle(-170, -220, 340, 440); c.clip()
    draw_person(c, 0, 520, 640, "stand", 0.0, 1, (), o.get("who", "woman"), col="#0E0E0E" if bw else "#120C08", rim="none")
    c.restore()
    if o.get("text"):
        src(c, "#F3EAD7"); rrect(c, -150, 280, 300, 70, 8); c.fill()
        label(c, o["text"], 0, 315, 40, C["ink"], HEADF, shadow=False)
    c.restore()


def pr_sofa(c, x, y, s, t, o):
    """Green velvet sofa seen from the front; y = floor line. o.col: fabric colour."""
    c.save(); c.translate(x, y); c.scale(s, s)
    col = o.get("col", "#2E6B4A")
    src(c, "#000000", 0.35); c.save(); c.scale(1, 0.12); c.arc(0, 0, 420, 0, 6.3); c.restore(); c.fill()
    src(c, "#3A2414"); c.rectangle(-330, -30, 24, 30); c.fill(); c.rectangle(306, -30, 24, 30); c.fill()
    src(c, col); rrect(c, -340, -300, 680, 200, 40); c.fill()
    g = cairo.LinearGradient(0, -300, 0, -100)
    g.add_color_stop_rgba(0, 1, 1, 1, 0.12); g.add_color_stop_rgba(1, 0, 0, 0, 0.15)
    c.set_source(g); rrect(c, -340, -300, 680, 200, 40); c.fill()
    src(c, col); rrect(c, -360, -150, 720, 130, 30); c.fill()
    src(c, "#000000", 0.18); c.rectangle(-2, -150, 4, 120); c.fill()
    src(c, col); rrect(c, -400, -230, 90, 210, 36); c.fill(); rrect(c, 310, -230, 90, 210, 36); c.fill()
    src(c, "#000000", 0.15); rrect(c, -400, -230, 90, 210, 36); c.fill()
    c.restore()


PROPS.update(portrait=pr_portrait, sofa=pr_sofa)


# --- crime21 2026-12-21: «Звонок из коробки» (London stolen-phone smuggling network) -------------------------------
def bg_warehouse(ctx, t, cam, sc):
    """Night cargo warehouse: hanging lamps, tall racks stacked with cardboard boxes, a half-open roll-up door with a
    cold light on the right (ground 1660)."""
    with Layer(ctx, cam, 0.15) as c:
        src(c, "#10172A"); c.rectangle(-400, -400, W + 800, H + 800); c.fill()
        src(c, "#0A0F1C"); c.rectangle(-400, -400, W + 800, 700); c.fill()
        c.set_line_width(6); src(c, "#1B2540")
        for k in range(-3, 12):
            c.move_to(k * 140, 300); c.line_to(k * 140 + 70, 200); c.stroke()
        for i, lx in enumerate((180, 540, 900)):
            src(c, "#2A3550"); c.rectangle(lx - 3, 200, 6, 180); c.fill()
            src(c, "#1A2236"); c.move_to(lx - 70, 420); c.line_to(lx - 30, 380); c.line_to(lx + 30, 380); c.line_to(lx + 70, 420)
            c.close_path(); c.fill()
            fl = 0.5 if (i == 1 and (t * 2.3) % 1 < 0.1) else 1.0
            glow(c, lx, 440, 320, C["warm"], 0.22 * fl)
            src(c, "#FFE3A8", 0.9 * fl); c.arc(lx, 424, 16, 0, 6.3); c.fill()
        src(c, "#0B1120"); c.rectangle(760, 1060, 280, 600); c.fill()                         # roll-up door
        src(c, "#2B3754"); c.rectangle(760, 1060, 280, 330); c.fill()
        c.set_line_width(4); src(c, "#3C4A6C")
        for k in range(10):
            c.move_to(760, 1080 + k * 32); c.line_to(1040, 1080 + k * 32); c.stroke()
        g = cairo.LinearGradient(0, 1390, 0, 1660)
        g.add_color_stop_rgba(0, *rgb("#9FC3FF", 0.45)); g.add_color_stop_rgba(1, *rgb("#9FC3FF", 0.05))
        c.set_source(g); c.rectangle(760, 1390, 280, 270); c.fill()
    with Layer(ctx, cam, 0.4) as c:
        rnd = random.Random(11)
        for rx in (-60, 360):                                                                # racks with boxes
            src(c, "#2A3550")
            c.rectangle(rx, 760, 18, 900); c.fill(); c.rectangle(rx + 380, 760, 18, 900); c.fill()
            for sh in range(4):
                yy = 960 + sh * 230
                src(c, "#E07A2E", 0.85); c.rectangle(rx, yy, 398, 14); c.fill()
                bx = rx + 24
                while bx < rx + 360:
                    bw = rnd.choice((90, 110, 130)); bh = rnd.choice((110, 140, 170))
                    if bx + bw > rx + 380:
                        break
                    src(c, rnd.choice(("#8A6238", "#7A5530", "#9A7042"))); c.rectangle(bx, yy - bh, bw, bh); c.fill()
                    src(c, "#C9A56E", 0.7); c.rectangle(bx + bw / 2 - 6, yy - bh, 12, bh); c.fill()
                    if rnd.random() < 0.5:
                        src(c, "#F3EEE2"); c.rectangle(bx + 12, yy - bh + 20, bw * 0.45, 28); c.fill()
                    bx += bw + 10
    with Layer(ctx, cam, 0.8) as c:
        src(c, "#0B101C"); c.rectangle(-400, 1660, W + 800, 600); c.fill()
        src(c, C["yel"], 0.55); c.rectangle(-400, 1700, W + 800, 12); c.fill()


BGS.update(warehouse=bg_warehouse)
GROUND.update(warehouse=1660)


def _mini_phone(c, x, y, w, h, lit=False, foil=False, rnd=None):
    if foil:
        g = cairo.LinearGradient(x, y, x + w, y + h)
        g.add_color_stop_rgb(0, *hexc("#D8DDE6")[:3]); g.add_color_stop_rgb(0.5, *hexc("#8E96A6")[:3])
        g.add_color_stop_rgb(1, *hexc("#E9ECF2")[:3])
        c.set_source(g); rrect(c, x, y, w, h, 10); c.fill()
        src(c, "#6A7284", 0.8); c.set_line_width(3)
        for k in range(3):
            yy = y + h * (0.25 + 0.25 * k) + (rnd.uniform(-8, 8) if rnd else 0)
            c.move_to(x + 4, yy); c.line_to(x + w - 4, yy + (rnd.uniform(-10, 10) if rnd else 0)); c.stroke()
        return
    src(c, "#0A0D14"); rrect(c, x, y, w, h, 12); c.fill()
    src(c, "#3A4458"); c.set_line_width(3); rrect(c, x, y, w, h, 12); c.stroke()
    if lit:
        g = cairo.LinearGradient(x, y, x, y + h)
        g.add_color_stop_rgb(0, *hexc("#7FB2FF")[:3]); g.add_color_stop_rgb(1, *hexc("#2F5FD0")[:3])
        c.set_source(g)
    else:
        src(c, "#151B28")
    rrect(c, x + 6, y + 8, w - 12, h - 16, 8); c.fill()


def pr_phonebox(c, x, y, s, t, o):
    """Open cardboard shipping box packed with rows of smartphones, seen from the front-top; y = ground (box bottom).
    o.ring: the phone in the middle lights up, shakes and sends ring arcs; o.foil: phones wrapped in silver foil;
    o.closed: taped shut; o.text: shipping label on the front (e.g. «HONG KONG»); o.n: rows of phones (default 3)."""
    c.save(); c.translate(x, y); c.scale(s, s)
    src(c, "#000000", 0.45); c.save(); c.scale(1, 0.14); c.arc(0, 0, 440, 0, 6.3); c.restore(); c.fill()
    src(c, "#7A5530"); c.rectangle(-360, -420, 720, 420); c.fill()                            # front face
    src(c, "#5E4024"); c.move_to(-360, -420); c.line_to(-300, -500); c.line_to(300, -500); c.line_to(360, -420); c.close_path(); c.fill()
    if o.get("closed"):
        src(c, "#9A7042"); c.move_to(-360, -420); c.line_to(-300, -500); c.line_to(300, -500); c.line_to(360, -420)
        c.close_path(); c.fill()
        src(c, "#C9A56E"); c.rectangle(-30, -500, 60, 500); c.fill()
    else:
        rnd = random.Random(7)
        c.save(); c.move_to(-340, -420); c.line_to(-292, -488); c.line_to(292, -488); c.line_to(340, -420); c.close_path(); c.clip()
        src(c, "#2A1C10"); c.paint()
        c.restore()
        rows = o.get("n", 3)
        for r in range(rows):                                                               # phones standing in rows
            yy = -640 + r * 44; xx0 = -300 + r * 6
            for k in range(11):
                xx = xx0 + k * 54
                mid = (k == 5)
                if mid and o.get("ring"):
                    continue
                _mini_phone(c, xx, yy, 46, 150, lit=False, foil=o.get("foil"), rnd=rnd)
        if o.get("ring"):
            sh = 7 * math.sin(t * 50)
            px, py = -300 + (rows - 1) * 6 + 5 * 54 - 20 + sh, -760
            glow(c, px + 43, py + 110, 360, "#7FB2FF", 0.6)
            _mini_phone(c, px, py, 86, 190, lit=True)
            c.set_line_width(9); src(c, C["yel"])
            for k, rr in enumerate((130, 185, 240)):
                if (t * 2 + k * 0.3) % 1 < 0.75:
                    c.arc(px + 43, py + 90, rr, -2.5, -0.65); c.stroke()
        src(c, "#7A5530"); c.rectangle(-360, -420, 720, 420); c.fill()                        # front face again
        src(c, "#9A7042"); c.move_to(-360, -420); c.line_to(-430, -560); c.line_to(-330, -560); c.line_to(-300, -500)
        c.close_path(); c.fill()                                                              # open flaps
        c.move_to(360, -420); c.line_to(430, -560); c.line_to(330, -560); c.line_to(300, -500); c.close_path(); c.fill()
    src(c, "#5E4024", 0.6); c.set_line_width(4); c.rectangle(-360, -420, 720, 420); c.stroke()
    src(c, "#C9A56E", 0.8); c.rectangle(-360, -250, 720, 26); c.fill()                         # tape band
    if o.get("text"):
        src(c, "#F3EEE2"); rrect(c, -230, -200, 460, 150, 8); c.fill()
        src(c, C["ink"]); c.rectangle(-200, -170, 8, 90); c.fill()
        for k in range(10):
            c.rectangle(-180 + k * 14, -170, 4 + (k % 3) * 3, 90); c.fill()
        label(c, o["text"], 80, -110, 50, C["ink"], HEADF, shadow=False)
    c.restore()


def pr_findmy(c, x, y, s, t, o):
    """Smartphone held upright showing a «find my phone» map: streets, a pulsing blue dot at the target and a pin;
    y = centre; o.text: label of the place on the screen (e.g. «СКЛАД · ХИТРОУ»); o.cap: caption under the phone."""
    c.save(); c.translate(x, y); c.scale(s, s)
    glow(c, 0, 0, 440, C["cool"], 0.22)
    src(c, "#0B0E14"); rrect(c, -190, -380, 380, 760, 50); c.fill()
    c.set_line_width(5); src(c, "#3A4250"); rrect(c, -190, -380, 380, 760, 50); c.stroke()
    c.save(); rrect(c, -170, -350, 340, 700, 32); c.clip()
    src(c, "#E8E4DA"); c.paint()
    src(c, "#BFD8F2"); c.move_to(-170, 200); c.curve_to(-60, 160, 40, 260, 170, 210); c.line_to(170, 280)
    c.curve_to(40, 330, -60, 230, -170, 270); c.close_path(); c.fill()                         # river
    src(c, "#C9E3B8"); c.rectangle(-150, -300, 110, 90); c.fill(); c.rectangle(40, -40, 120, 100); c.fill()
    c.set_line_width(14); src(c, "#FFFFFF")
    for a, b in (((-170, -150), (170, -120)), ((-170, 60), (170, 110)), ((-60, -350), (-20, 350)), ((90, -350), (60, 350))):
        c.move_to(*a); c.line_to(*b); c.stroke()
    c.set_line_width(8); src(c, "#F2C14E"); c.move_to(-170, -20); c.line_to(170, -60); c.stroke()
    ph = (t * 1.1) % 1
    src(c, "#2F7BFF", 0.35 * (1 - ph)); c.arc(40, -10, 30 + ph * 110, 0, 6.3); c.fill()
    src(c, "#FFFFFF"); c.arc(40, -10, 26, 0, 6.3); c.fill()
    src(c, "#2F7BFF"); c.arc(40, -10, 19, 0, 6.3); c.fill()
    if o.get("text"):
        src(c, "#FFFFFF"); rrect(c, -150, -300 + 0, 300, 64, 14); c.fill()
        label(c, o["text"], 0, -258, 32, C["ink"], HEADF, shadow=False)
    c.restore()
    src(c, "#05070D"); rrect(c, -50, -368, 100, 22, 11); c.fill()
    if o.get("cap"):
        label(c, o["cap"], 0, 470, 56, C["yel"], HEADF)
    c.restore()


PROPS.update(phonebox=pr_phonebox, findmy=pr_findmy)


# ============================================================ YouTube 2026-12-22: gold tea bowl (Takashimaya, Tokyo 2024)
# and a cardboard painting panel with a shipping-label strip (fake paintings, Orlando 2022)

def pr_chawan(c, x, y, s, t, o):
    """Pure-gold tea bowl (chawan), y = bottom; o.glow (default True), o.box: hexagonal acrylic case around it."""
    c.save(); c.translate(x, y); c.scale(s, s)
    if o.get("glow", True):
        glow(c, 0, -110, 260, C["yel"], 0.20 + 0.05 * math.sin(t * 3))
    g = cairo.LinearGradient(-150, 0, 150, 0)
    g.add_color_stop_rgb(0, *hexc("#8A6420")[:3]); g.add_color_stop_rgb(0.35, *hexc("#F7D774")[:3])
    g.add_color_stop_rgb(0.55, *hexc("#FFF1B8")[:3]); g.add_color_stop_rgb(1, *hexc("#9C7224")[:3])
    src(c, "#6E4E18"); c.rectangle(-55, -24, 110, 24); c.fill()                       # foot ring
    c.set_source(g); c.move_to(-150, -190); c.curve_to(-150, -60, -90, -24, 0, -24)
    c.curve_to(90, -24, 150, -60, 150, -190); c.close_path(); c.fill()               # body
    src(c, "#B8862B"); c.save(); c.translate(0, -190); c.scale(1, 0.22); c.arc(0, 0, 150, 0, 6.3); c.restore(); c.fill()
    src(c, "#6E4E18"); c.save(); c.translate(0, -188); c.scale(1, 0.18); c.arc(0, 0, 132, 0, 6.3); c.restore(); c.fill()
    src(c, "#FFFFFF", 0.55); c.move_to(-110, -165); c.curve_to(-112, -110, -90, -70, -60, -52); c.set_line_width(10); c.stroke()
    sp = (math.sin(t * 4) + 1) / 2
    src(c, "#FFFFFF", 0.4 + 0.5 * sp); c.arc(70, -120, 8 + 4 * sp, 0, 6.3); c.fill()
    if o.get("box"):
        src(c, "#BFE3FF", 0.10); c.rectangle(-200, -330, 400, 330); c.fill()
        src(c, "#DFF2FF", 0.6); c.set_line_width(4); c.rectangle(-200, -330, 400, 330); c.stroke()
        c.move_to(-200, -330); c.line_to(-140, -380); c.line_to(140, -380); c.line_to(200, -330); c.stroke()
        if o.get("box") == "open":
            src(c, "#DFF2FF", 0.6); c.move_to(140, -380); c.line_to(260, -470); c.stroke()
        src(c, "#FFFFFF", 0.25); c.move_to(-180, -310); c.line_to(-140, -310); c.line_to(-190, -200); c.close_path(); c.fill()
    c.restore()


def pr_panel(c, x, y, s, t, o):
    """Rough cardboard panel painted with bright abstract scribbles, y = centre; o.label: shipping-label strip text
    (shown highlighted), o.fake: red X over it."""
    c.save(); c.translate(x, y); c.rotate(math.radians(o.get("r", -2))); c.scale(s, s)
    src(c, "#000000", 0.35); c.rectangle(-210, -250, 440, 520); c.fill()
    src(c, "#B98E5A"); c.rectangle(-220, -260, 440, 520); c.fill()
    src(c, "#A27A4A"); c.set_line_width(3)
    for yy in range(-240, 260, 26):
        c.move_to(-220, yy); c.line_to(220, yy); c.stroke()
    rnd = random.Random(o.get("seed", 5))
    cols = ["#E8402E", "#F2C230", "#2F7DE1", "#111111", "#FFFFFF", "#38B26B"]
    for k in range(14):
        src(c, cols[k % len(cols)], 0.9); c.set_line_width(rnd.uniform(8, 22))
        x0, y0 = rnd.uniform(-180, 180), rnd.uniform(-220, 120)
        c.move_to(x0, y0)
        for j in range(3):
            c.line_to(x0 + rnd.uniform(-120, 120), y0 + rnd.uniform(-90, 90))
        c.stroke()
    src(c, "#111111"); c.set_line_width(10)                                          # faceless head shape
    c.arc(0, -40, 70, 0, 6.3); c.stroke()
    if o.get("label"):
        a = 0.6 + 0.4 * (math.sin(t * 6) > 0) if o.get("blink", True) else 1
        src(c, "#FFFFFF"); c.rectangle(-200, 150, 400, 80); c.fill()
        label(c, o["label"], 0, 205, 34, C["ink"], HEADF, shadow=False)
        src(c, C["red"], a); c.set_line_width(8); c.rectangle(-212, 140, 424, 100); c.stroke()
    if o.get("fake"):
        src(c, C["red"], 0.9); c.set_line_width(26)
        c.move_to(-190, -230); c.line_to(190, 230); c.move_to(190, -230); c.line_to(-190, 230); c.stroke()
    c.restore()


PROPS.update(chawan=pr_chawan, panel=pr_panel)


# ============================================================ YouTube 2026-12-22 (batch B): jewellery store interior and a
# jewelled egg pendant (Fabergé «Octopussy» egg, Auckland 2025)

def bg_jeweller(ctx, t, cam, sc):
    """Upmarket jewellery store at dusk: dark panelled walls with warm spotlights, wall vitrines with sparkles, a long
    glass counter at the front (ground 1660). sc.alarm -> red flashing light over the counter."""
    with Layer(ctx, cam, 0.15) as c:
        src(c, "#141A2C"); c.rectangle(-400, -400, W + 800, H + 800); c.fill()
        src(c, "#1B2338")
        for k in range(-2, 10):
            c.rectangle(k * 160 + 8, 380, 144, 700); c.fill()
        src(c, "#0C1120"); c.rectangle(-400, -400, W + 800, 360); c.fill()
        for i, lx in enumerate((160, 540, 920)):                                        # ceiling spots
            src(c, "#2A3550"); c.rectangle(lx - 40, -40, 80, 30); c.fill()
            g = cairo.LinearGradient(0, 0, 0, 900)
            g.add_color_stop_rgba(0, *rgb(C["warm"], 0.20)); g.add_color_stop_rgba(1, *rgb(C["warm"], 0.0))
            c.set_source(g); c.move_to(lx - 30, -10); c.line_to(lx + 30, -10); c.line_to(lx + 170, 900); c.line_to(lx - 170, 900)
            c.close_path(); c.fill()
        rnd = random.Random(4)
        for vx in (90, 450, 810):                                                       # wall vitrines
            src(c, "#0A0F1C"); c.rectangle(vx, 520, 180, 360); c.fill()
            glow(c, vx + 90, 700, 200, C["warm"], 0.18)
            for sh in range(3):
                yy = 620 + sh * 110
                src(c, "#3A2E22"); c.rectangle(vx, yy, 180, 8); c.fill()
                for j in range(3):
                    xx = vx + 30 + j * 60; sp = (math.sin(t * 5 + rnd.random() * 6) + 1) / 2
                    src(c, rnd.choice(("#FFE7A0", "#CFE3FF", "#FFFFFF")), 0.5 + 0.5 * sp)
                    c.arc(xx, yy - 14, 6 + 3 * sp, 0, 6.3); c.fill()
            src(c, "#DFF2FF", 0.35); c.set_line_width(3); c.rectangle(vx, 520, 180, 360); c.stroke()
        src(c, "#2A2219"); c.rectangle(-400, 1080, W + 800, 20); c.fill()
        label(c, "JEWELLERS", 540, 300, 56, "#D9B25A", HEADF, shadow=False, spacing=8)
    with Layer(ctx, cam, 0.45) as c:
        src(c, "#0B1426"); c.rectangle(-400, 1660, W + 800, 600); c.fill()
        src(c, "#2A1F16"); c.rectangle(-200, 1380, W + 400, 280); c.fill()               # counter
        src(c, "#3A2C1F"); c.rectangle(-200, 1380, W + 400, 18); c.fill()
        src(c, "#BFE3FF", 0.10); c.rectangle(-200, 1160, W + 400, 220); c.fill()
        src(c, "#DFF2FF", 0.5); c.set_line_width(4); c.move_to(-200, 1160); c.line_to(W + 200, 1160); c.stroke()
        glow(c, 540, 1300, 520, C["warm"], 0.10)
        if sc.get("alarm"):
            on = (t * 2.5) % 1 < 0.5
            glow(c, 540, 420, 700, C["red"], 0.30 if on else 0.08)


def pr_fegg(c, x, y, s, t, o):
    """Jewelled golden egg pendant on a chain, y = centre (egg ≈ 360 px tall at s = 1). Blue sapphires and diamond
    sparkles. o.open: the egg opens (hinged lid lifts) and a small gold octopus with black eyes peeks out;
    o.tag: price-tag text on a string; o.xray: drawn inside a faceless body outline as on an X-ray screen;
    o.chain (default True)."""
    c.save(); c.translate(x, y); c.scale(s, s)
    if o.get("xray"):
        src(c, "#0E2A3A"); rrect(c, -330, -560, 660, 1120, 60); c.fill()
        c.set_line_width(10); src(c, "#7FE3FF", 0.75)
        c.arc(0, -420, 95, 0, 6.3); c.stroke()                                         # head outline
        c.move_to(-60, -325); c.line_to(-60, -290); c.curve_to(-250, -270, -260, -200, -250, 200)
        c.move_to(60, -325); c.line_to(60, -290); c.curve_to(250, -270, 260, -200, 250, 200); c.stroke()
        src(c, "#7FE3FF", 0.25); c.set_line_width(6)
        for k in range(5):                                                              # ribs
            yy = -220 + k * 50
            c.move_to(-180, yy + 20); c.curve_to(-90, yy - 10, 90, yy - 10, 180, yy + 20); c.stroke()
        scan = -540 + ((t * 420) % 1080)
        src(c, "#7FE3FF", 0.18); c.rectangle(-330, scan, 660, 30); c.fill()
        c.translate(0, 80); c.scale(0.42, 0.42)
    glow(c, 0, 0, 380, C["yel"], 0.20 + 0.05 * math.sin(t * 3))
    if o.get("chain", True) and not o.get("xray"):
        src(c, "#E9C766"); c.set_line_width(6)
        for k in range(14):
            c.arc(0, -210 - k * 26, 11, 0, 6.3); c.stroke()
        src(c, "#E9C766"); c.arc(0, -196, 18, 0, 6.3); c.fill()
    lift = 0.0
    if o.get("open"):
        lift = min(1.0, max(0.0, (t - 0.25) / 0.6))
    def egg_path(cc):
        cc.move_to(0, -180); cc.curve_to(120, -180, 150, 40, 150, 60); cc.curve_to(150, 160, 85, 200, 0, 200)
        cc.curve_to(-85, 200, -150, 160, -150, 60); cc.curve_to(-150, 40, -120, -180, 0, -180); cc.close_path()
    g = cairo.LinearGradient(-150, 0, 150, 0)
    g.add_color_stop_rgb(0, *hexc("#8A6420")[:3]); g.add_color_stop_rgb(0.35, *hexc("#F7D774")[:3])
    g.add_color_stop_rgb(0.55, *hexc("#FFF1B8")[:3]); g.add_color_stop_rgb(1, *hexc("#9C7224")[:3])
    # bottom half
    c.save(); c.rectangle(-200, 10, 400, 260); c.clip(); egg_path(c); c.set_source(g); c.fill(); c.restore()
    if lift > 0:                                                                        # octopus peeking out
        oy = 10 - 70 * lift
        src(c, "#2A1A08"); c.save(); c.translate(0, 12); c.scale(1, 0.22); c.arc(0, 0, 140, 0, 6.3); c.restore(); c.fill()
        src(c, "#F2C94C")
        for k in range(6):
            a = math.pi + (k + 0.5) * math.pi / 6
            c.set_line_width(16); c.move_to(0, oy); c.curve_to(60 * math.cos(a), oy + 40 * math.sin(a) - 20,
                                                              120 * math.cos(a), oy + 10, 130 * math.cos(a), 20); c.stroke()
        c.save(); c.translate(0, oy - 30); c.scale(1, 1.15); c.arc(0, 0, 62, 0, 6.3); c.restore(); c.fill()
        src(c, "#FFF1B8", 0.6); c.arc(-20, oy - 60, 16, 0, 6.3); c.fill()
        src(c, "#05070D"); c.arc(-24, oy - 22, 11, 0, 6.3); c.fill(); c.arc(24, oy - 22, 11, 0, 6.3); c.fill()
        src(c, "#FFFFFF"); c.arc(-20, oy - 26, 4, 0, 6.3); c.fill(); c.arc(28, oy - 26, 4, 0, 6.3); c.fill()
    # top half (lid), lifted and rotated around the back hinge
    c.save()
    if lift > 0:
        c.translate(150, 10); c.rotate(-1.0 * lift); c.translate(-150, -10 - 30 * lift)
    c.save(); c.rectangle(-200, -260, 400, 270); c.clip(); egg_path(c); c.set_source(g); c.fill(); c.restore()
    src(c, "#2F6BE0"); c.set_line_width(14); c.move_to(-145, -10); c.curve_to(-60, -40, 60, -40, 145, -10); c.stroke()
    for k in range(5):
        xx = -100 + k * 50; yy = -95 - 30 * math.cos((xx / 100.0) * 1.2)
        src(c, "#1F4FC4"); c.arc(xx, yy, 13, 0, 6.3); c.fill()
        src(c, "#9CC2FF"); c.arc(xx - 4, yy - 4, 4, 0, 6.3); c.fill()
    c.restore()
    src(c, "#2F6BE0"); c.set_line_width(14); c.move_to(-148, 30); c.curve_to(-60, 60, 60, 60, 148, 30); c.stroke()
    rnd = random.Random(21)
    for k in range(18):                                                                 # diamond sparkles
        xx = rnd.uniform(-120, 120); yy = rnd.uniform(-150, 180)
        if lift > 0 and yy < 10:
            continue
        sp = (math.sin(t * 6 + k) + 1) / 2
        src(c, "#FFFFFF", 0.35 + 0.65 * sp); r = 4 + 6 * sp
        c.move_to(xx, yy - r * 2); c.line_to(xx + r * 0.5, yy); c.line_to(xx, yy + r * 2); c.line_to(xx - r * 0.5, yy)
        c.close_path(); c.fill(); c.move_to(xx - r * 2, yy); c.line_to(xx, yy + r * 0.5); c.line_to(xx + r * 2, yy)
        c.line_to(xx, yy - r * 0.5); c.close_path(); c.fill()
    if o.get("tag"):
        src(c, "#DDDDDD"); c.set_line_width(3); c.move_to(110, 120); c.curve_to(180, 160, 190, 220, 210, 250); c.stroke()
        c.save(); c.translate(230, 300); c.rotate(-0.25)
        src(c, C["paper"]); c.move_to(-70, -40); c.line_to(90, -40); c.line_to(90, 40); c.line_to(-70, 40); c.line_to(-100, 0)
        c.close_path(); c.fill()
        src(c, "#555555"); c.arc(-70, 0, 7, 0, 6.3); c.fill()
        label(c, o["tag"], 15, 14, 34, C["ink"], HEADF, shadow=False)
        c.restore()
    c.restore()


PROPS.update(fegg=pr_fegg)
BGS.update(jeweller=bg_jeweller)


# ============================================================ crime17 2026-12-22 (Louvre crown jewels heist, 2025):
# a palace facade on the river quay with a balcony window, a truck-mounted furniture lift, a jewel vitrine item

def bg_louvre(ctx, t, cam, sc):
    """Palace facade on a river quay, early morning (ground 1660): mansard roof with dormers, a row of tall arched
    windows, a stone balcony at x≈560–900 (y≈1010) under the target window (x≈640–820, y≈700–990); road with traffic
    cones. sc.broken -> the target window is smashed open (dark, glass shards); sc.cones (default True)."""
    with Layer(ctx, cam, 0.0) as c:
        sky(c, "#25344F", "#7C8FB0")
        glow(c, 160, 420, 520, "#FFD9A0", 0.20)
    with Layer(ctx, cam, 0.25) as c:
        # facade
        src(c, "#4A4F63"); c.rectangle(-400, 520, W + 800, 1200); c.fill()
        src(c, "#3A3F52"); c.rectangle(-400, 1010, W + 800, 22); c.fill()
        # mansard roof + dormers
        src(c, "#2B3446"); c.move_to(-400, 520); c.line_to(-400, 330); c.line_to(W + 400, 330); c.line_to(W + 400, 520); c.close_path(); c.fill()
        for dx in range(-300, W + 300, 260):
            src(c, "#59607A"); c.move_to(dx, 520); c.line_to(dx, 400); c.line_to(dx + 50, 360); c.line_to(dx + 100, 400); c.line_to(dx + 100, 520); c.close_path(); c.fill()
            src(c, "#1A2033"); rrect(c, dx + 25, 410, 50, 80, 20); c.fill()
        src(c, "#6A7090"); c.rectangle(-400, 505, W + 800, 18); c.fill()
        # pilasters and windows
        broken = sc.get("broken", False)
        for k, wx in enumerate(range(-220, W + 300, 230)):
            src(c, "#555B72"); c.rectangle(wx - 30, 520, 26, 1140); c.fill()
            target = (640 <= wx + 100 <= 820)
            for (y0, h) in ((620, 330), (1110, 380)):
                x0 = wx + 30
                if target and y0 == 620:
                    x0, y0, h = 650, 680, 310
                if broken and target and y0 == 680:
                    src(c, "#06080E"); c.move_to(x0, y0 + h); c.line_to(x0, y0 + 60); c.arc(x0 + 80, y0 + 60, 80, math.pi, 0); c.line_to(x0 + 160, y0 + h); c.close_path(); c.fill()
                    src(c, "#DFF2FF", 0.8); c.set_line_width(3); rnd = random.Random(4)
                    for q in range(9):
                        a = q * 0.7; r = rnd.uniform(40, 120)
                        c.move_to(x0 + 80, y0 + 150); c.line_to(x0 + 80 + r * math.cos(a), y0 + 150 + r * math.sin(a)); c.stroke()
                    continue
                g = cairo.LinearGradient(0, y0, 0, y0 + h)
                g.add_color_stop_rgb(0, *hexc("#9DB3D6")[:3]); g.add_color_stop_rgb(1, *hexc("#3E5378")[:3])
                c.set_source(g); c.move_to(x0, y0 + h); c.line_to(x0, y0 + 60); c.arc(x0 + 80, y0 + 60, 80, math.pi, 0); c.line_to(x0 + 160, y0 + h); c.close_path(); c.fill()
                src(c, "#2B3044"); c.set_line_width(6); c.move_to(x0 + 80, y0); c.line_to(x0 + 80, y0 + h); c.stroke()
                c.move_to(x0, y0 + h * 0.55); c.line_to(x0 + 160, y0 + h * 0.55); c.stroke()
        # balcony under the target window
        src(c, "#6A7090"); c.rectangle(560, 990, 340, 26); c.fill()
        src(c, "#5A6080")
        for bx in range(572, 900, 30):
            c.rectangle(bx, 1016, 14, 70); c.fill()
        c.rectangle(560, 1084, 340, 16); c.fill()
        # base / quay wall
        src(c, "#333849"); c.rectangle(-400, 1540, W + 800, 130); c.fill()
    with Layer(ctx, cam, 0.5) as c:
        ground(c, 1660, "#151A26", "#2A3040")
        src(c, "#E8E2CF", 0.5)
        for xx in range(-300, W + 300, 160):
            c.rectangle(xx, 1760, 80, 10); c.fill()
        if sc.get("cones", True):
            for cx in (170, 950):
                src(c, C["ora"]); c.move_to(cx - 26, 1662); c.line_to(cx, 1580); c.line_to(cx + 26, 1662); c.close_path(); c.fill()
                src(c, "#FFFFFF"); c.rectangle(cx - 14, 1612, 28, 12); c.fill()


def pr_lift(c, x, y, s, t, o):
    """Truck with a furniture lift (inclined ladder boom with a platform at the top), y = ground; o.riders = 0..2 faceless
    figures in yellow vests on the platform. The top of the boom
    goes to the screen point (o.tx, o.ty) (0..1, default 0.66, 0.53); o.rise: the boom extends over 1 s from o.at;
    o.fire: flames and smoke on the truck bed; o.dir = -1 puts the cab on the left."""
    d = o.get("dir", 1)
    tx, ty = o.get("tx", 0.66) * W, o.get("ty", 0.53) * H
    k = sm(p(t, o.get("at", 0.0), 1.0)) if o.get("rise") else 1.0
    # truck body (in local scaled coords)
    c.save(); c.translate(x, y); c.scale(s * d, s)
    src(c, "#C9CED8"); rrect(c, -260, -150, 330, 90, 10); c.fill()                     # flat bed / base
    src(c, "#E5E9F0"); rrect(c, 70, -230, 170, 170, 18); c.fill()                     # cab
    src(c, "#2E4A74"); rrect(c, 140, -215, 85, 70, 10); c.fill()                      # windscreen
    src(c, C["ora"]); c.rectangle(-260, -100, 500, 16); c.fill()
    for wx in (-180, 170):
        src(c, "#000000"); c.arc(wx, -50, 50, 0, 6.3); c.fill(); src(c, "#555E75"); c.arc(wx, -50, 18, 0, 6.3); c.fill()
    src(c, C["yel"]); c.arc(150, -240, 10 + 3 * math.sin(t * 9), 0, 6.3); c.fill()
    c.restore()
    # boom from the bed pivot to the target
    px, py = x - 200 * s * d, y - 150 * s
    ex, ey = px + (tx - px) * k, py + (ty - py) * k
    ang = math.atan2(ey - py, ex - px)
    L = math.hypot(ex - px, ey - py)
    c.save(); c.translate(px, py); c.rotate(ang)
    src(c, "#B7BECC"); c.rectangle(0, -14, L, 28); c.fill()
    src(c, "#7D8597"); c.set_line_width(4)
    for q in range(0, int(L), 40):
        c.move_to(q, -14); c.line_to(q + 20, 14); c.stroke()
    c.restore()
    src(c, "#2B3044"); c.arc(px, py, 18, 0, 6.3); c.fill()
    # platform at the top
    if k > 0.6:
        src(c, "#E5E9F0"); c.rectangle(ex - 70, ey - 8, 140, 16); c.fill()
        src(c, C["ora"]); c.set_line_width(5); c.rectangle(ex - 70, ey - 60, 140, 52); c.stroke()
        for q in range(int(o.get("riders", 0))):                                # faceless workers in yellow vests
            rx = ex - 32 + q * 64; c.save(); c.translate(rx, ey - 8)
            src(c, "#05080F"); c.arc(0, -150, 22, 0, 6.3); c.fill(); rrect(c, -26, -126, 52, 80, 14); c.fill()
            c.rectangle(-20, -50, 16, 42); c.fill(); c.rectangle(4, -50, 16, 42); c.fill()
            src(c, "#E8F53A"); rrect(c, -24, -120, 48, 56, 10); c.fill()
            src(c, "#C9D3E3"); c.rectangle(-24, -96, 48, 7); c.fill()
            c.restore()
    if o.get("fire"):
        fx_, fy_ = x - 90 * s * d, y - 150 * s
        for q in range(7):
            h = (90 + 40 * math.sin(t * 13 + q * 1.7)) * s
            xx = fx_ + (q - 3) * 34 * s
            src(c, C["ora"], 0.9); c.move_to(xx - 22 * s, fy_); c.curve_to(xx - 20 * s, fy_ - h * 0.6, xx, fy_ - h * 0.7, xx, fy_ - h)
            c.curve_to(xx, fy_ - h * 0.7, xx + 20 * s, fy_ - h * 0.6, xx + 22 * s, fy_); c.close_path(); c.fill()
            src(c, C["yel"], 0.9); c.arc(xx, fy_ - 20 * s, 14 * s, 0, 6.3); c.fill()
        for q in range(5):
            r = (60 + q * 30) * s; yy = fy_ - 160 * s - q * 70 * s - (t * 40) % 60
            src(c, "#555B6B", 0.35); c.arc(fx_ + math.sin(t + q) * 30, yy, r, 0, 6.3); c.fill()


def _tiara(c, x, y, s, t):
    """Small jewelled tiara (bottom-centre at x, y)."""
    c.save(); c.translate(x, y); c.scale(s, s)
    glow(c, 0, -60, 190, C["cool"], 0.25)
    src(c, "#E8EDF5"); c.set_line_width(12); c.move_to(-130, 0); c.curve_to(-60, -40, 60, -40, 130, 0); c.stroke()
    for q in range(9):
        a = -1.0 + q * 0.25; xx = 120 * math.sin(a); hh = 60 + 50 * math.cos(a * 1.4)
        src(c, "#E8EDF5"); c.move_to(xx - 10, -20 - 8 * math.cos(a)); c.line_to(xx, -20 - hh); c.line_to(xx + 10, -20 - 8 * math.cos(a)); c.close_path(); c.fill()
        src(c, "#2F6BE0" if q % 2 else "#38C27B"); c.arc(xx, -24 - hh, 11, 0, 6.3); c.fill()
        sp = (math.sin(t * 6 + q) + 1) / 2
        src(c, "#FFFFFF", 0.4 + 0.6 * sp); c.arc(xx - 3, -27 - hh, 3 + 2 * sp, 0, 6.3); c.fill()
    c.restore()


def _necklace(c, x, y, s, t):
    """Necklace with big sapphires laid on a cushion; y = centre."""
    c.save(); c.translate(x, y); c.scale(s, s)
    src(c, "#E8C766"); c.set_line_width(6); c.move_to(-120, -60); c.curve_to(-110, 60, 110, 60, 120, -60); c.stroke()
    for q in range(7):
        a = -1.1 + q * (2.2 / 6); xx = 115 * math.sin(a); yy = -60 + 90 * math.cos(a) - 10
        src(c, "#1F4FC4"); c.arc(xx, yy, 18 if q == 3 else 12, 0, 6.3); c.fill()
        src(c, "#9CC2FF"); c.arc(xx - 4, yy - 4, 4, 0, 6.3); c.fill()
    c.restore()


_vitrine_orig = pr_vitrine


def pr_vitrine2(c, x, y, s, t, o):
    """pr_vitrine + o.item = tiara | necklace | jewels (tiara and necklace) | empty (velvet stands, nothing on them)."""
    it = o.get("item", "helmet")
    if it not in ("tiara", "necklace", "jewels", "empty"):
        return _vitrine_orig(c, x, y, s, t, o)
    _vitrine_orig(c, x, y, s, t, dict(o, item="none"))
    c.save(); c.translate(x, y); c.scale(s, s)
    src(c, "#4A1020"); c.move_to(-120, -360); c.line_to(-90, -440); c.line_to(90, -440); c.line_to(120, -360); c.close_path(); c.fill()
    if it in ("tiara", "jewels"):
        _tiara(c, -40 if it == "jewels" else 0, -450, 0.75, t)
    if it in ("necklace", "jewels"):
        _necklace(c, 70 if it == "jewels" else 0, -560 if it == "jewels" else -520, 0.6 if it == "jewels" else 0.9, t)
    c.restore()


_crown_orig = pr_crown


def pr_crown2(c, x, y, s, t, o):
    """pr_crown + o.rot (degrees) and o.fall: drops from 400 px above and bounces at o.at; o.cracks: damage marks."""
    yy = y
    if o.get("fall"):
        k = p(t, o.get("at", 0.0), 0.45)
        yy = y - 400 * (1 - k * k)
        if k >= 1:
            yy = y - 30 * abs(math.sin((t - o.get("at", 0.0) - 0.45) * 9)) * max(0, 1 - (t - o.get("at", 0.0) - 0.45) * 2)
    c.save(); c.translate(x, yy); c.rotate(math.radians(o.get("rot", 0))); c.translate(-x, -yy)
    _crown_orig(c, x, yy, s, t, o)
    if o.get("cracks"):
        c.save(); c.translate(x, yy); c.scale(s, s)
        src(c, "#2A1A08"); c.set_line_width(5)
        c.move_to(-60, -150); c.line_to(-40, -100); c.line_to(-70, -60); c.stroke()
        c.move_to(70, -120); c.line_to(50, -80); c.line_to(80, -40); c.stroke()
        c.restore()
    c.restore()


PROPS.update(lift=pr_lift, vitrine=pr_vitrine2, crown=pr_crown2)
BGS.update(louvre=bg_louvre)
GROUND.update(louvre=1660)


# ============================================================ YouTube 2026-12-23 (batch A): AI chips, royal chair, cash suitcases


def pr_gpu(c, x, y, s, t, o):
    """AI accelerator chip close-up: green circuit board with gold traces, a big dark die with a glowing core and o.text
    (default «AI»), memory chips around it, pulsing light running along the traces; y = centre. o.n > 1: a row of n
    small boards instead (y = centre of the row)."""
    n = int(o.get("n", 1))
    if n > 1:
        for i in range(n):
            pr_gpu(c, x + (i - (n - 1) / 2) * 230 * s, y, s * 0.42, t + i * 0.3, dict(o, n=1))
        return
    c.save(); c.translate(x, y); c.scale(s, s)
    glow(c, 0, 0, 380, "#5CFFB0", 0.10 + 0.04 * math.sin(t * 3))
    src(c, "#000000", 0.4); rrect(c, -255, -215, 520, 440, 22); c.fill()
    src(c, "#0F5A3A"); rrect(c, -260, -220, 520, 440, 22); c.fill()
    src(c, "#1B7A50"); c.set_line_width(3); rrect(c, -248, -208, 496, 416, 18); c.stroke()
    src(c, "#D9A93A", 0.85); c.set_line_width(4)
    for k in range(-6, 7):
        c.move_to(k * 34, -200); c.line_to(k * 34, -150); c.line_to(k * 30, -120); c.stroke()
        c.move_to(k * 34, 200); c.line_to(k * 34, 150); c.line_to(k * 30, 120); c.stroke()
    for k in range(-4, 5):
        c.move_to(-245, k * 38); c.line_to(-190, k * 38); c.stroke()
        c.move_to(245, k * 38); c.line_to(190, k * 38); c.stroke()
    ph = (t * 1.4) % 1.0                                                          # light running along the traces
    src(c, "#9CFFD0", 0.9); c.arc(-200 + 400 * ph, -175, 7, 0, 6.3); c.fill()
    c.arc(200 - 400 * ph, 175, 7, 0, 6.3); c.fill()
    for mx, my in ((-175, -70), (-175, 70), (175, -70), (175, 70)):              # memory stacks
        src(c, "#1A1D24"); rrect(c, mx - 32, my - 50, 64, 100, 6); c.fill()
        src(c, "#3A404C"); c.set_line_width(2); rrect(c, mx - 32, my - 50, 64, 100, 6); c.stroke()
    src(c, "#B8BEC8"); rrect(c, -135, -125, 270, 250, 14); c.fill()                # heat spreader
    g = cairo.LinearGradient(-120, -110, 120, 110)
    g.add_color_stop_rgb(0, 0.10, 0.11, 0.14); g.add_color_stop_rgb(1, 0.20, 0.22, 0.27)
    c.set_source(g); rrect(c, -118, -108, 236, 216, 10); c.fill()
    glow(c, 0, 0, 120, "#5CFFB0", 0.20 + 0.10 * math.sin(t * 5))
    label(c, o.get("text", "AI"), 0, 22, 74, "#9CFFD0", HEADF, shadow=False)
    src(c, "#FFFFFF", 0.25); c.move_to(-110, -100); c.line_to(-40, -100); c.line_to(-110, -30); c.close_path(); c.fill()
    c.restore()


def pr_rchair(c, x, y, s, t, o):
    """18th-century French royal armchair (Louis XV style) in front view: carved gilded frame with a crown-like crest,
    oval padded back and seat in o.col fabric (default pale blue silk with a flower pattern), curved cabriole legs;
    y = floor. o.tag: a price tag on a string (text); o.fake: a red diagonal «X» flashes over it from o.at s;
    o.glint (default True)."""
    c.save(); c.translate(x, y); c.scale(s, s)
    gold = cairo.LinearGradient(-200, 0, 200, 0)
    for st, hx in ((0, "#8A6420"), (0.3, "#F2CF6A"), (0.5, "#FFF0B0"), (0.7, "#E0B34A"), (1, "#7E5A1C")):
        gold.add_color_stop_rgb(st, *hexc(hx)[:3])
    fab = o.get("col", "#9FC3E6")
    src(c, "#000000", 0.35); c.save(); c.scale(1, 0.1); c.arc(0, 0, 230, 0, 6.3); c.fill(); c.restore()
    c.set_source(gold); c.set_line_width(22); c.set_line_cap(cairo.LINE_CAP_ROUND)
    for sx in (-1, 1):                                                            # cabriole legs
        c.move_to(sx * 150, -250); c.curve_to(sx * 185, -170, sx * 120, -90, sx * 165, -8); c.stroke()
        c.move_to(sx * 95, -250); c.curve_to(sx * 110, -160, sx * 70, -90, sx * 95, -8); c.stroke()
    c.set_source(gold); rrect(c, -205, -300, 410, 62, 26); c.fill()               # seat rail
    src(c, fab); rrect(c, -185, -322, 370, 50, 24); c.fill()                       # seat cushion
    c.set_source(gold); c.set_line_width(20)                                      # arms
    for sx in (-1, 1):
        c.move_to(sx * 200, -300); c.curve_to(sx * 240, -380, sx * 235, -430, sx * 170, -470); c.stroke()
    c.save(); c.translate(0, -560); c.scale(1, 1.22)                               # oval back frame + padding
    c.set_source(gold); c.arc(0, 0, 175, 0, 6.3); c.fill()
    src(c, fab); c.arc(0, 0, 145, 0, 6.3); c.fill()
    c.restore()
    src(c, "#FFFFFF", 0.35)                                                       # small flower pattern on the silk
    for fx, fy in ((-60, -640), (50, -600), (-30, -520), (70, -500), (0, -700), (-80, -560), (20, -440)):
        for a in range(5):
            c.arc(fx + 9 * math.cos(a * 1.257), fy + 9 * math.sin(a * 1.257), 5, 0, 6.3); c.fill()
    c.set_source(gold)                                                            # carved crest on top
    c.move_to(-70, -760); c.curve_to(-50, -830, -15, -840, 0, -800); c.curve_to(15, -840, 50, -830, 70, -760)
    c.close_path(); c.fill()
    c.arc(0, -835, 16, 0, 6.3); c.fill()
    if o.get("glint", True):
        sp = (math.sin(t * 3.5) + 1) / 2
        src(c, "#FFFFFF", 0.35 + 0.55 * sp); c.arc(-120, -720, 6 + 6 * sp, 0, 6.3); c.fill()
        c.arc(150, -290, 4 + 5 * (1 - sp), 0, 6.3); c.fill()
    if o.get("tag"):
        src(c, "#E8E2D0"); c.set_line_width(3); c.move_to(170, -470); c.line_to(255, -420); c.stroke()
        c.save(); c.translate(255, -420); c.rotate(0.25)
        src(c, C["paper"]); rrect(c, 0, -34, 230, 68, 10); c.fill()
        src(c, "#7A6A48"); c.arc(18, 0, 8, 0, 6.3); c.fill()
        label(c, o["tag"], 125, 14, 34, C["ink"], HEADF, shadow=False)
        c.restore()
    if o.get("fake") and t >= o.get("at", 0.3):
        src(c, C["red"], 0.92); c.set_line_width(30); c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.move_to(-220, -820); c.line_to(220, -20); c.move_to(220, -820); c.line_to(-220, -20); c.stroke()
    c.restore()


def pr_suitcase(c, x, y, s, t, o):
    """Hard-shell rolling suitcase(s) with a pulled-out handle; y = ground. o.n = count side by side (default 1);
    o.col (default dark grey); o.open: the front one lies open showing stacks of banknotes (o.cash text on a paper band,
    default «¥»); o.empty with o.open: open and empty; o.tag: text on a luggage tag."""
    n = int(o.get("n", 1))
    if n > 1 and not o.get("open"):
        for i in range(n):
            pr_suitcase(c, x + (i - (n - 1) / 2) * 190 * s, y, s * (0.92 + 0.08 * (i % 2)), t, dict(o, n=1))
        return
    c.save(); c.translate(x, y); c.scale(s, s)
    col = o.get("col", "#8693A8")
    src(c, "#000000", 0.4); c.save(); c.scale(1, 0.12); c.arc(0, 0, 170 if not o.get("open") else 300, 0, 6.3); c.fill(); c.restore()
    if o.get("open"):
        src(c, mix(col, "#000000", 0.3)); rrect(c, -290, -60, 580, 60, 12); c.fill()        # bottom shell
        src(c, mix(col, "#000000", 0.55)); rrect(c, -270, -52, 540, 44, 8); c.fill()
        src(c, col); c.move_to(-290, -60); c.line_to(-250, -420); c.line_to(250, -420); c.line_to(290, -60); c.close_path(); c.fill()  # lid
        src(c, mix(col, "#000000", 0.45)); c.move_to(-262, -80); c.line_to(-230, -398); c.line_to(230, -398); c.line_to(262, -80); c.close_path(); c.fill()
        if not o.get("empty"):
            for r in range(2):
                for k in range(5):
                    bx, by = -230 + k * 94, -70 - r * 26
                    src(c, "#E9E2CC"); rrect(c, bx, by - 24, 84, 26, 3); c.fill()
                    src(c, "#C9BE9A"); c.set_line_width(1.5); rrect(c, bx, by - 24, 84, 26, 3); c.stroke()
                    src(c, C["red"] if o.get("cash", "¥") == "¥" else C["yel"]); c.rectangle(bx + 34, by - 24, 14, 26); c.fill()
            label(c, o.get("cash", "¥"), 0, -250, 120, C["yel"], HEADF)
        c.restore(); return
    src(c, "#9AA3B2"); c.set_line_width(9)                                         # handle
    c.move_to(-40, -330); c.line_to(-40, -470); c.line_to(40, -470); c.line_to(40, -330); c.stroke()
    src(c, col); rrect(c, -120, -340, 240, 320, 26); c.fill()
    src(c, mix(col, "#FFFFFF", 0.12)); c.set_line_width(5)
    for k in (-60, 0, 60):
        c.move_to(k, -320); c.line_to(k, -40); c.stroke()
    src(c, "#FFFFFF", 0.12); rrect(c, -105, -325, 50, 260, 20); c.fill()
    src(c, "#111111")
    for wx in (-85, 85):
        c.arc(wx, -12, 16, 0, 6.3); c.fill()
    if o.get("tag"):
        src(c, C["paper"]); c.save(); c.translate(60, -300); c.rotate(0.3); rrect(c, 0, 0, 120, 60, 8); c.fill()
        label(c, o["tag"], 60, 42, 30, C["ink"], HEADF, shadow=False); c.restore()
    c.restore()


PROPS.update(gpu=pr_gpu, rchair=pr_rchair, suitcase=pr_suitcase)


def _onion_one(c, r, cut=False, fake=False):
    """One onion centred at 0,0 with radius r (body), sprout up, roots down."""
    # body: rounded bulb narrowing to a neck on top
    def body():
        c.new_path()
        c.move_to(0, -r * 1.55)
        c.curve_to(r * 0.25, -r * 1.2, r * 1.05, -r * 0.75, r * 1.0, 0)
        c.curve_to(r * 0.95, r * 0.75, r * 0.45, r * 0.98, 0, r * 0.98)
        c.curve_to(-r * 0.45, r * 0.98, -r * 0.95, r * 0.75, -r * 1.0, 0)
        c.curve_to(-r * 1.05, -r * 0.75, -r * 0.25, -r * 1.2, 0, -r * 1.55)
        c.close_path()
    g = cairo.RadialGradient(-r * 0.35, -r * 0.4, r * 0.1, 0, 0, r * 1.4)
    if fake:
        g.add_color_stop_rgba(0, *rgb("#F7E2B5")); g.add_color_stop_rgba(0.5, *rgb("#D9A25A"))
        g.add_color_stop_rgba(1, *rgb("#8A5A24"))
    else:
        g.add_color_stop_rgba(0, *rgb("#F5D7A0")); g.add_color_stop_rgba(0.45, *rgb("#C9853A"))
        g.add_color_stop_rgba(1, *rgb("#6E3E14"))
    if cut:
        # lower half only, with a white powder core
        c.save()
        c.rectangle(-r * 1.3, -r * 0.05, r * 2.6, r * 1.2); c.clip()
        body(); c.set_source(g); c.fill_preserve(); src(c, "#4A2A0C", 0.7); c.set_line_width(3); c.stroke()
        c.restore()
        c.save(); c.translate(0, 0); c.scale(1, 0.32)
        c.arc(0, 0, r * 1.0, 0, 6.2832); src(c, "#E9C48A", 1); c.fill()
        c.arc(0, 0, r * 0.82, 0, 6.2832); src(c, "#FFFFFF", 1); c.fill()
        c.restore()
        rnd = random.Random(5)
        for i in range(22):
            px = rnd.uniform(-r * 0.6, r * 0.6); py = rnd.uniform(-r * 0.5, -r * 0.05)
            c.arc(px, py, rnd.uniform(3, 8), 0, 6.2832); src(c, "#FFFFFF", 0.95); c.fill()
        # top half lifted off to the side
        c.save(); c.translate(r * 1.25, -r * 0.9); c.rotate(0.6)
        c.rectangle(-r * 1.3, -r * 1.7, r * 2.6, r * 1.68); c.clip()
        body(); c.set_source(g); c.fill_preserve(); src(c, "#4A2A0C", 0.7); c.set_line_width(3); c.stroke()
        c.restore()
        return
    body(); c.set_source(g); c.fill_preserve(); src(c, "#4A2A0C", 0.7); c.set_line_width(3); c.stroke()
    # skin lines
    src(c, "#5A3210", 0.45); c.set_line_width(2.5)
    for k in (-0.55, -0.2, 0.2, 0.55):
        c.move_to(0, -r * 1.45); c.curve_to(r * k * 1.6, -r * 0.6, r * k * 1.7, r * 0.5, 0, r * 0.95); c.stroke()
    # sprout and roots
    src(c, "#B8874A", 1); c.set_line_width(5)
    c.move_to(0, -r * 1.5); c.line_to(r * 0.08, -r * 1.85); c.stroke()
    src(c, "#E8D5B0", 0.9); c.set_line_width(2.5)
    for k in (-0.25, -0.1, 0.05, 0.2):
        c.move_to(r * k * 0.5, r * 0.95); c.line_to(r * k, r * 1.15); c.stroke()
    if fake:
        label(c, "?", r * 0.05, -r * 0.2, r * 0.9, C["red"], HEADF, shadow=False)


def pr_onion(c, x, y, s, t, o):
    """Onions (yellow-brown bulbs); y = bottom. o.n = count in a pile (default 1);
    o.cut -> one big onion cut open with white powder inside; o.fake -> one bulb in the pile marked with a red «?»."""
    c.save(); c.translate(x, y); c.scale(s, s)
    n = int(o.get("n", 1))
    if o.get("cut"):
        glow(c, 0, -110, 260, "#FFFFFF", 0.12)
        _onion_one(c, 130, cut=True)
        c.restore(); return
    glow(c, 0, -80, 200 + 30 * n, C["yel"], 0.10)
    rnd = random.Random(int(o.get("seed", 11)))
    if n == 1:
        c.save(); c.translate(0, -125); _onion_one(c, 120); c.restore()
    else:
        rows = []
        per = max(1, int(round(n ** 0.5 + 1)))
        i = 0; row = 0
        while i < n:
            k = min(per - row, n - i) if per - row > 0 else 1
            for j in range(k):
                rows.append((row, j, k)); i += 1
            row += 1
        fake_i = int(o.get("fake_i", len(rows) // 2)) if o.get("fake") else -1
        for idx, (row, j, k) in enumerate(rows):
            cx = (j - (k - 1) / 2) * 130 + rnd.uniform(-8, 8)
            cy = -70 - row * 105
            c.save(); c.translate(cx, cy); _onion_one(c, 62, fake=(idx == fake_i)); c.restore()
    c.restore()


PROPS.update(onion=pr_onion)


# ============================================================ paper cut-out prints, canvas tote, CCTV monitor (crime17 2026-12-23)

_CUT_PAL = [("#1F4FBF", ["#F2C230", "#E8E2D0", "#D8342C", "#111111"]),
            ("#D8342C", ["#F2C230", "#1F4FBF", "#E8E2D0", "#111111"]),
            ("#F2C230", ["#1F4FBF", "#D8342C", "#2E8B57", "#111111"]),
            ("#111111", ["#F2C230", "#D8342C", "#E8E2D0", "#1F4FBF"]),
            ("#2E8B57", ["#F2C230", "#E8E2D0", "#D8342C", "#1F4FBF"])]


def _blob(c, rnd, cx, cy, r):
    n = rnd.randint(5, 8); pts = []
    for i in range(n):
        a = 2 * math.pi * i / n + rnd.uniform(-0.25, 0.25)
        rr = r * rnd.uniform(0.55, 1.15); pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    c.move_to((pts[-1][0] + pts[0][0]) / 2, (pts[-1][1] + pts[0][1]) / 2)
    for i in range(n):
        p, q = pts[i], pts[(i + 1) % n]
        c.curve_to(p[0], p[1], p[0], p[1], (p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
    c.close_path()


def pr_cutout(c, x, y, s, t, o):
    """Generic modernist paper cut-out print (bright flat background, abstract stars, waves and leaf blobs) in a thin
    white mat and black frame; y = centre. o.n: palette/seed index 0..; o.frame=False: loose sheet (no frame);
    o.empty: only the empty mat with a dust outline; o.glow: warm glow; o.r: tilt in degrees."""
    c.save(); c.translate(x, y + 6 * math.sin(t * 1.6 + o.get("n", 0))); c.rotate(math.radians(o.get("r", 0))); c.scale(s, s)
    if o.get("glow", True):
        glow(c, 0, 0, 320, C["yel"], 0.16)
    if o.get("frame", True):
        src(c, "#0C0C10"); c.rectangle(-190, -240, 380, 480); c.fill()
        src(c, "#EFEAE0"); c.rectangle(-170, -220, 340, 440); c.fill()
    else:
        src(c, "#000000", 0.35); c.rectangle(-142, -182, 300, 380); c.fill()
    if o.get("empty"):
        c.set_line_width(4); c.set_dash([14, 10]); src(c, "#9A9488"); c.rectangle(-130, -170, 260, 340); c.stroke(); c.set_dash([])
        c.restore(); return
    k = int(o.get("n", 0)); bgc, cols = _CUT_PAL[k % len(_CUT_PAL)]
    rnd = random.Random(100 + k)
    src(c, bgc); c.rectangle(-130, -170, 260, 340); c.fill()
    c.save(); c.rectangle(-130, -170, 260, 340); c.clip()
    src(c, cols[2]); c.rectangle(-130, rnd.uniform(-40, 60), 260, 26); c.fill()        # paper band
    for i in range(3):                                                                     # leaf blobs
        src(c, cols[(i + 1) % 4]); _blob(c, rnd, rnd.uniform(-90, 90), rnd.uniform(-120, 120), rnd.uniform(34, 60)); c.fill()
    for i in range(rnd.randint(3, 5)):                                                     # little stars
        sx, sy, sr = rnd.uniform(-110, 110), rnd.uniform(-150, 150), rnd.uniform(12, 22)
        src(c, cols[0]); c.move_to(sx, sy - sr)
        for j in range(1, 10):
            a = -math.pi / 2 + j * math.pi / 5; rr = sr if j % 2 == 0 else sr * 0.45
            c.line_to(sx + rr * math.cos(a), sy + rr * math.sin(a))
        c.close_path(); c.fill()
    src(c, cols[3]); c.move_to(-130, 150)                                                  # wave strip
    for i in range(9):
        c.line_to(-130 + i * 33, 150 + (14 if i % 2 else -10))
    c.line_to(130, 170); c.line_to(-130, 170); c.close_path(); c.fill()
    c.restore()
    c.restore()


def pr_tote(c, x, y, s, t, o):
    """Plain beige canvas tote bag with two handles; y = bottom. o.full: corners of colourful prints stick out of the
    top; o.swing: swings slightly (carried); o.dir."""
    c.save(); c.translate(x, y)
    if o.get("swing", True):
        c.rotate(0.05 * math.sin(t * 3))
    c.scale(s * o.get("dir", 1), s)
    glow(c, 0, -170, 240, C["warm"], 0.12)
    if o.get("full", True):
        for i, (dx, r, col) in enumerate(((-60, -0.18, "#1F4FBF"), (10, 0.06, "#D8342C"), (70, 0.2, "#F2C230"))):
            c.save(); c.translate(dx, -300); c.rotate(r)
            src(c, "#EFEAE0"); c.rectangle(-55, -70, 110, 140); c.fill()
            src(c, col); c.rectangle(-45, -60, 90, 120); c.fill(); c.restore()
    c.set_line_width(16); src(c, "#B9A47E")
    c.move_to(-90, -300); c.curve_to(-90, -430, 90, -430, 90, -300); c.stroke()
    g = cairo.LinearGradient(-150, 0, 150, 0)
    g.add_color_stop_rgb(0, *hexc("#B5A27E")[:3]); g.add_color_stop_rgb(0.5, *hexc("#D9C9A3")[:3]); g.add_color_stop_rgb(1, *hexc("#A8946E")[:3])
    c.set_source(g); c.move_to(-150, -310); c.line_to(150, -310); c.line_to(165, 0); c.line_to(-165, 0); c.close_path(); c.fill()
    src(c, "#8C7A58", 0.6); c.set_line_width(4); c.move_to(-150, -292); c.line_to(150, -292); c.stroke()
    c.restore()


def _cctv_man(c, x, y, h, ph, t):
    s = math.sin(t * 6 + ph)
    src(c, "#DDE8DD", 0.85)
    c.arc(x, y - h * 0.9, h * 0.09, 0, 2 * math.pi); c.fill()
    c.set_line_width(h * 0.12); c.move_to(x, y - h * 0.8); c.line_to(x, y - h * 0.45); c.stroke()
    c.set_line_width(h * 0.08)
    c.move_to(x, y - h * 0.45); c.line_to(x + h * 0.14 * s, y); c.stroke()
    c.move_to(x, y - h * 0.45); c.line_to(x - h * 0.14 * s, y); c.stroke()
    c.move_to(x, y - h * 0.75); c.line_to(x + h * 0.12 * s, y - h * 0.45); c.stroke()


def pr_cctv(c, x, y, s, t, o):
    """Security-camera monitor: grainy green-grey footage of two faceless figures walking past an entrance, one with a
    bag, «REC» dot and timestamp o.time (default «07.12.2025»); y = centre. o.zoom: a red box locks onto the left figure;
    o.text: caption strip at the bottom (e.g. «РАСПОЗНАВАНИЕ»)."""
    c.save(); c.translate(x, y); c.scale(s, s)
    glow(c, 0, 0, 420, "#7FD18B", 0.10)
    src(c, "#15181E"); rrect(c, -300, -220, 600, 440, 22); c.fill()
    src(c, "#0E1A12"); c.rectangle(-270, -190, 540, 380); c.fill()
    c.save(); c.rectangle(-270, -190, 540, 380); c.clip()
    src(c, "#26382A"); c.rectangle(-270, 90, 540, 100); c.fill()                        # floor
    src(c, "#1C2B20"); c.rectangle(-60, -150, 150, 240); c.fill()                       # doorway
    src(c, "#33503A"); c.set_line_width(6); c.rectangle(-60, -150, 150, 240); c.stroke()
    off = ((t * 40) % 120) - 60
    _cctv_man(c, -140 + off, 150, 190, 0, t)
    _cctv_man(c, 0 + off, 150, 200, 1.3, t)
    src(c, "#C9C2A8", 0.8); c.rectangle(30 + off, 50, 46, 50); c.fill()                # bag
    rnd = random.Random(int(t * 12))
    for i in range(70):                                                                  # grain
        src(c, "#FFFFFF", rnd.uniform(0.03, 0.12)); c.rectangle(rnd.uniform(-270, 270), rnd.uniform(-190, 190), 3, 3); c.fill()
    for i in range(0, 380, 8):                                                           # scanlines
        src(c, "#000000", 0.18); c.rectangle(-270, -190 + i, 540, 3); c.fill()
    if o.get("zoom"):
        on = (t * 2.4) % 1 < 0.65
        c.set_line_width(7); src(c, C["red"], 1 if on else 0.55)
        c.rectangle(-140 + off - 55, -55, 110, 215); c.stroke()
    c.restore()
    if (t * 1.5) % 1 < 0.6:
        src(c, C["red"]); c.arc(-230, -160, 12, 0, 2 * math.pi); c.fill()
    label(c, "REC", -175, -148, 26, "#FFFFFF", HEADF, shadow=False)
    label(c, o.get("time", "07.12.2025"), 170, -148, 24, "#DDE8DD", HEADF, shadow=False)
    if o.get("text"):
        src(c, C["red"], 0.9); c.rectangle(-270, 140, 540, 50); c.fill()
        label(c, o["text"], 0, 176, 30, "#FFFFFF", HEADF, shadow=False)
    c.restore()


PROPS.update(cutout=pr_cutout, tote=pr_tote, cctv=pr_cctv)


def pr_call(c, x, y, s, t, o):
    """Smartphone with an incoming / active call screen; y = centre. o.name: caller line (e.g. «МИНИСТР»),
    o.num: number line (e.g. «+39 06 ••• ••»), o.mode: incoming (green/red buttons, ringing) | active (timer o.time)
    | fake (red «ФЕЙК» bar over the caller), o.wave: animated voice waveform on screen; o.text: caption under the phone."""
    mode = o.get("mode", "incoming")
    ring = mode == "incoming"
    c.save(); c.translate(x + (4 * math.sin(t * 45) if ring and (t % 1.2) < 0.6 else 0), y); c.scale(s, s)
    glow(c, 0, 0, 430, C["red"] if mode == "fake" else "#38E07B" if ring else C["cool"], 0.20)
    src(c, "#0B0E14"); rrect(c, -190, -380, 380, 760, 50); c.fill()
    c.set_line_width(5); src(c, "#3A4250"); rrect(c, -190, -380, 380, 760, 50); c.stroke()
    c.save(); rrect(c, -170, -350, 340, 700, 32); c.clip()
    g = cairo.LinearGradient(0, -350, 0, 350); g.add_color_stop_rgb(0, *rgb("#16243F")[:3]); g.add_color_stop_rgb(1, *rgb("#0A1222")[:3])
    c.set_source(g); c.paint()
    if ring:                                                                              # pulsing rings round avatar
        for i in range(3):
            ph = ((t * 0.9) + i / 3) % 1
            src(c, "#FFFFFF", 0.25 * (1 - ph)); c.set_line_width(4); c.arc(0, -170, 70 + ph * 90, 0, 6.3); c.stroke()
    src(c, "#2C3D5E"); c.arc(0, -170, 70, 0, 6.3); c.fill()                              # faceless avatar
    src(c, "#9FB0CF"); c.arc(0, -192, 24, 0, 6.3); c.fill()
    c.move_to(-42, -118); c.curve_to(-40, -160, 40, -160, 42, -118); c.close_path(); c.fill()
    label(c, o.get("name", "МИНИСТР"), 0, -48, 40, "#FFFFFF", HEADF, shadow=False)
    label(c, o.get("num", "+39 06 ••• ••••"), 0, -2, 28, "#AFC0DD", HEADF, shadow=False)
    if o.get("wave") or mode in ("active", "fake"):
        for i in range(17):
            hgt = 10 + 60 * abs(math.sin(t * 7 + i * 0.9)) * (0.5 + 0.5 * math.sin(i * 0.5 + t * 2))
            src(c, C["red"] if mode == "fake" else C["yel"], 0.9); rrect(c, -136 + i * 16, 90 - hgt / 2, 9, hgt, 4); c.fill()
    if mode == "active":
        sec = int(o.get("start", 12) + t)
        label(c, "%02d:%02d" % (sec // 60, sec % 60), 0, 40, 30, "#38E07B", HEADF, shadow=False)
    if ring:
        src(c, "#D8342C"); c.arc(-85, 260, 44, 0, 6.3); c.fill()
        src(c, "#38E07B"); c.arc(85, 260 - 6 * abs(math.sin(t * 6)), 44, 0, 6.3); c.fill()
        for bx in (-85, 85):
            src(c, "#FFFFFF"); c.set_line_width(9); c.arc(bx, 266 if bx < 0 else 260, 20, 3.5, 5.9); c.stroke()
    else:
        src(c, "#D8342C"); c.arc(0, 260, 44, 0, 6.3); c.fill()
        src(c, "#FFFFFF"); c.set_line_width(9); c.arc(0, 266, 20, 3.5, 5.9); c.stroke()
    if mode == "fake":
        c.save(); c.translate(0, -110); c.rotate(-0.18)
        src(c, C["red"], 0.92); c.rectangle(-240, -40, 480, 80); c.fill()
        label(c, o.get("stamp", "ФЕЙК"), 0, 16, 50, "#FFFFFF", HEADF, shadow=False)
        c.restore()
    c.restore()
    src(c, "#05070D"); rrect(c, -50, -368, 100, 22, 11); c.fill()
    if o.get("text"):
        label(c, o["text"], 0, 470, 56, C["yel"], HEADF)
    c.restore()


PROPS.update(call=pr_call)


# ---------------------------------------------------------------- 2026-12-24 (YouTube y11/y13/y15)

def pr_parcel(c, x, y, s, t, o):
    """Cardboard express-mail parcel; y = bottom. o.text: label on the side (default «EXPRESS»); o.open: flaps open
    and banknote bundles stick out of the top; o.n: several parcels in a row (default 1)."""
    n = int(o.get("n", 1))
    for i in range(n):
        dx = (i - (n - 1) / 2) * 300 * s
        c.save(); c.translate(x + dx, y); c.scale(s, s)
        src(c, "#B98A52"); c.rectangle(-140, -230, 280, 230); c.fill()
        src(c, "#9C7142"); c.rectangle(-140, -230, 280, 26); c.fill()
        src(c, "#D9C9A3", 0.85); c.rectangle(-22, -230, 44, 230); c.fill()          # tape
        src(c, "#FFFFFF"); c.rectangle(-110, -150, 150, 90); c.fill()
        label(c, o.get("text", "EXPRESS"), -35, -112, 26, C["red"], HEADF, shadow=False)
        src(c, "#15171D"); 
        for k in range(3):
            c.rectangle(-100, -95 + k * 12, 120 - k * 25, 5); c.fill()
        if o.get("open"):
            for j in range(4):
                bx = -100 + j * 55; by = -230 - 40 - 10 * math.sin(t * 3 + j)
                src(c, C["money"]); c.save(); c.translate(bx + 20, by + 30); c.rotate(-0.2 + j * 0.12)
                c.rectangle(-24, -50, 48, 100); c.fill(); src(c, "#7E9A5A"); c.rectangle(-24, -8, 48, 16); c.fill(); c.restore()
            src(c, "#8A6236"); c.move_to(-140, -230); c.line_to(-200, -300); c.line_to(-150, -310); c.line_to(-100, -230); c.fill()
            c.move_to(140, -230); c.line_to(200, -300); c.line_to(150, -310); c.line_to(100, -230); c.fill()
        c.restore()


def pr_coffin(c, x, y, s, t, o):
    """Funeral scene: closed dark-wood coffin on a stand, side view, with a wreath of white flowers on top and two tall
    candles with flickering flames; y = ground. o.candles = False hides the candles."""
    c.save(); c.translate(x, y); c.scale(s, s)
    glow(c, 0, -300, 520, C["warm"], 0.18)
    src(c, "#1C1410"); c.rectangle(-300, -170, 30, 170); c.fill(); c.rectangle(270, -170, 30, 170); c.fill()
    src(c, "#4A2E1C"); c.move_to(-360, -170); c.line_to(360, -170); c.line_to(330, -330); c.line_to(-330, -330); c.close_path(); c.fill()
    src(c, "#5E3B24"); c.move_to(-340, -330); c.line_to(340, -330); c.line_to(300, -380); c.line_to(-300, -380); c.close_path(); c.fill()
    src(c, "#C9A060"); c.set_line_width(5)
    for hx in (-200, 0, 200):
        c.move_to(hx - 40, -250); c.line_to(hx + 40, -250); c.stroke()
    for i in range(9):                                                                   # flowers
        fx = -120 + i * 30; fy = -395 - 18 * math.sin(i / 8 * math.pi)
        src(c, "#2F5A33"); c.arc(fx, fy + 10, 16, 0, 6.3); c.fill()
        src(c, "#F4F1E8"); c.arc(fx, fy, 15, 0, 6.3); c.fill()
        src(c, "#E9D36A"); c.arc(fx, fy, 5, 0, 6.3); c.fill()
    if o.get("candles", True):
        for cx in (-450, 450):
            src(c, "#2A2018"); c.rectangle(cx - 30, -30, 60, 30); c.fill()
            src(c, "#EFE6D2"); c.rectangle(cx - 14, -420, 28, 390); c.fill()
            fl = 1 + 0.15 * math.sin(t * 17 + cx)
            glow(c, cx, -450, 120, C["warm"], 0.45)
            src(c, "#FFD36B"); c.save(); c.translate(cx, -450); c.scale(1, 1.8 * fl); c.arc(0, 0, 12, 0, 6.3); c.restore(); c.fill()
    c.restore()


def pr_syndics(c, x, y, s, t, o):
    """Dutch Golden-Age group portrait (generic, not a copy): six faceless men in black clothes, white collars and tall
    black hats behind a table with a red oriental carpet, warm brown ground, in a heavy gold frame; y = centre
    (≈ 860 × 600 px at s = 1). o.fake: red «КОПИЯ» band; o.price: yellow price tag text; o.glow."""
    c.save(); c.translate(x, y); c.scale(s, s)
    if o.get("glow", True):
        glow(c, 0, 0, 640, C["warm"], 0.16)
    src(c, "#6B4E1A"); c.rectangle(-470, -340, 940, 680); c.fill()
    src(c, "#C99A3A"); c.rectangle(-450, -320, 900, 640); c.fill()
    src(c, "#8A6424"); c.rectangle(-420, -290, 840, 580); c.fill()
    g = cairo.LinearGradient(-400, -270, 400, 270)
    g.add_color_stop_rgb(0, *rgb("#5A3A1C")[:3]); g.add_color_stop_rgb(1, *rgb("#21140A")[:3])
    c.set_source(g); c.rectangle(-400, -270, 800, 540); c.fill()
    for i in range(6):
        px = -320 + i * 128; py = -40 + (40 if i == 3 else 0) - (10 if i % 2 else 0)
        src(c, "#0E0A07"); c.move_to(px - 58, 160); c.curve_to(px - 60, py + 20, px + 60, py + 20, px + 58, 160); c.fill()
        src(c, "#EFE7D6"); c.save(); c.translate(px, py + 18); c.scale(1.6, 0.6); c.arc(0, 0, 26, 0, 6.3); c.restore(); c.fill()
        src(c, "#C8996E"); c.arc(px, py - 22, 30, 0, 6.3); c.fill()                     # faceless head
        if i != 3:
            src(c, "#0B0806"); c.save(); c.translate(px, py - 52); c.scale(1.9, 0.35); c.arc(0, 0, 30, 0, 6.3); c.restore(); c.fill()
            c.rectangle(px - 26, py - 112, 52, 60); c.fill()
    src(c, "#8E1F17"); c.rectangle(-400, 120, 800, 150); c.fill()                       # carpet table
    src(c, "#C9802F", 0.8)
    for k in range(9):
        c.rectangle(-380 + k * 90, 170, 50, 12); c.fill(); c.rectangle(-360 + k * 90, 215, 20, 30); c.fill()
    if o.get("fake"):
        c.save(); c.rotate(-0.25); src(c, C["red"], 0.92); c.rectangle(-560, -60, 1120, 120); c.fill()
        label(c, o.get("stamp", "КОПИЯ"), 0, 26, 80, "#FFFFFF", HEADF, shadow=False, spacing=10); c.restore()
    if o.get("price"):
        src(c, C["yel"]); rrect(c, -190, 290, 380, 110, 16); c.fill()
        label(c, o["price"], 0, 362, 50, "#15171D", HEADF, shadow=False)
    c.restore()


def pr_lion(c, x, y, s, t, o):
    """Chinese lion-dance costume (red and gold head with big eyes and fur fringe, long red-gold cloth body, two pairs of
    legs in yellow trousers underneath), bobbing; y = ground. o.dir; o.pounce: lunges forward and the front dancer
    jumps out from under the head; o.dance (default True): head bobs and the mouth flaps."""
    d = o.get("dir", 1)
    c.save(); c.translate(x, y); c.scale(s * d, s)
    pounce = o.get("pounce")
    k = eo(p(t, 0.3, 0.4)) if pounce else 0
    bob = 18 * math.sin(t * 6) if o.get("dance", True) else 0
    for lx in (-260, -170, 60, 150):                                                     # legs
        ph = math.sin(t * 6 + lx)
        src(c, "#E8B320"); c.rectangle(lx - 22 + 10 * ph, -230, 44, 200); c.fill()
        src(c, "#151515"); c.rectangle(lx - 30 + 10 * ph, -40, 64, 40); c.fill()
    src(c, "#C0201C"); c.move_to(-360, -220); c.curve_to(-340, -420 + bob, 0, -470 + bob, 120, -420 + bob)
    c.line_to(120, -220); c.close_path(); c.fill()                                       # cloth body
    src(c, "#F2C230")
    for i in range(7):
        c.arc(-320 + i * 60, -232, 20, 0, 3.14); c.fill()
    for i in range(10):
        src(c, "#FFFFFF", 0.85); c.arc(-330 + i * 45, -400 + bob + 20 * math.sin(i), 9, 0, 6.3); c.fill()
    hx = 210 + 200 * k; hy = -380 + bob - 120 * k
    c.save(); c.translate(hx, hy); c.rotate(0.12 * math.sin(t * 5) - 0.3 * k)
    src(c, "#F4F1E8"); c.arc(-20, 10, 190, 0, 6.3); c.fill()                             # fur
    src(c, "#D8261F"); c.arc(0, 0, 165, 0, 6.3); c.fill()
    src(c, "#F2C230"); c.move_to(-150, -40); c.curve_to(-60, -200, 60, -200, 150, -40); c.line_to(120, -30)
    c.curve_to(60, -150, -60, -150, -120, -30); c.close_path(); c.fill()
    src(c, "#2A7F3B"); c.arc(0, -150, 30, 0, 6.3); c.fill()                              # horn mirror
    src(c, "#BFE3FF"); c.arc(0, -150, 16, 0, 6.3); c.fill()
    for ex in (-60, 60):
        src(c, "#FFFFFF"); c.arc(ex, -40, 42, 0, 6.3); c.fill()
        src(c, "#111111"); c.arc(ex + 6, -36, 20, 0, 6.3); c.fill()
        src(c, "#F2C230"); c.set_line_width(8); c.arc(ex, -40, 44, 3.4, 6.0); c.stroke()
    mo = 26 + 20 * abs(math.sin(t * 7)) if o.get("dance", True) else 26
    src(c, "#7A0E0B"); c.move_to(-90, 60); c.curve_to(-60, 60 + mo * 2, 60, 60 + mo * 2, 90, 60); c.close_path(); c.fill()
    src(c, "#FFFFFF")
    for tx in range(-70, 80, 28):
        c.move_to(tx, 60); c.line_to(tx + 12, 80); c.line_to(tx + 24, 60); c.fill()
    src(c, "#F2C230"); c.rectangle(-100, 40, 200, 18); c.fill()
    c.restore()
    c.restore()
    if pounce and k > 0.05:
        draw_person(c, x + d * (120 + 260 * k) * s, y, 600 * s, pose="run", t=t, dir=d, kind="man", rim="red", a=min(1, k * 2))


def pr_amulets(c, x, y, s, t, o):
    """Pile of small Buddhist amulets: gold and bronze framed pendants (rounded rectangles with a domed seated-figure
    silhouette inside) on red cloth, sparkling; y = centre. o.n (default 9); o.tag: price tag text."""
    c.save(); c.translate(x, y); c.scale(s, s)
    glow(c, 0, 0, 420, C["warm"], 0.22)
    src(c, "#7E1414"); c.save(); c.scale(1.6, 0.55); c.arc(0, 60, 260, 0, 6.3); c.restore(); c.fill()
    rnd = random.Random(5)
    n = int(o.get("n", 9))
    for i in range(n):
        ax = -300 + (i % 5) * 150 + rnd.randint(-20, 20); ay = -60 + (i // 5) * 120 + rnd.randint(-15, 15)
        c.save(); c.translate(ax, ay); c.rotate(rnd.uniform(-0.4, 0.4))
        src(c, rnd.choice(("#D9A93A", "#B9822F", "#E8C35A"))); rrect(c, -50, -70, 100, 140, 24); c.fill()
        src(c, "#3A2A12"); rrect(c, -36, -54, 72, 108, 16); c.fill()
        src(c, "#C9A060"); c.arc(0, -16, 12, 0, 6.3); c.fill()
        c.move_to(-26, 36); c.curve_to(-26, -6, 26, -6, 26, 36); c.close_path(); c.fill()
        src(c, "#FFF6D8", 0.6 + 0.4 * math.sin(t * 4 + i)); c.arc(30, -50, 5, 0, 6.3); c.fill()
        src(c, "#D9C27A"); c.set_line_width(3); c.arc(0, -82, 12, 0, 6.3); c.stroke()
        c.restore()
    if o.get("tag"):
        src(c, C["yel"]); rrect(c, -180, 190, 360, 90, 14); c.fill()
        label(c, o["tag"], 0, 250, 44, "#15171D", HEADF, shadow=False)
    c.restore()


def bg_temple(ctx, t, cam, sc):
    """Thai temple fair at night: a temple with tiered, steep gold-trimmed roofs and curled finials in the middle,
    strings of coloured bulbs, a Ferris-wheel glow and fair stalls with warm lights; ground 1660."""
    with Layer(ctx, cam, 0.0) as c:
        sky(c, "#0A0C24", "#3A2450"); stars(c, t, 60, 700)
    with Layer(ctx, cam, 0.15) as c:
        wx, wy = 880, 980
        c.set_line_width(6); src(c, "#2A2F55")
        c.arc(wx, wy, 300, 0, 6.3); c.stroke()
        for i in range(12):
            a_ = i / 12 * 6.283 + t * 0.15
            c.move_to(wx, wy); c.line_to(wx + 300 * math.cos(a_), wy + 300 * math.sin(a_)); c.stroke()
            src(c, ("#FF5A7A", "#FFD24D", "#5AD1FF")[i % 3], 0.8); c.arc(wx + 300 * math.cos(a_), wy + 300 * math.sin(a_), 10, 0, 6.3); c.fill()
            src(c, "#2A2F55")
    with Layer(ctx, cam, 0.35) as c:
        cx, base = 430, 1500
        src(c, "#2A1B14"); c.rectangle(cx - 300, base - 300, 600, 300); c.fill()
        for k in range(4):
            src(c, "#F2C46B", 0.8); c.rectangle(cx - 230 + k * 130, base - 230, 60, 150); c.fill()
        for tier in range(3):                                                             # stacked roofs
            ww = 420 - tier * 90; yy = base - 300 - tier * 150
            src(c, "#7A1E1E" if tier % 2 == 0 else "#1F4A7A")
            c.move_to(cx - ww, yy); c.line_to(cx, yy - 230); c.line_to(cx + ww, yy); c.close_path(); c.fill()
            src(c, "#E7B84A"); c.set_line_width(10)
            c.move_to(cx - ww, yy); c.line_to(cx, yy - 230); c.line_to(cx + ww, yy); c.stroke()
            for sgn in (-1, 1):
                c.move_to(cx + sgn * ww, yy); c.curve_to(cx + sgn * (ww + 30), yy - 10, cx + sgn * (ww + 40), yy - 50, cx + sgn * (ww + 20), yy - 70); c.stroke()
        src(c, "#E7B84A"); c.move_to(cx - 14, base - 300 - 2 * 150 - 230); c.line_to(cx, base - 300 - 2 * 150 - 360); c.line_to(cx + 14, base - 300 - 2 * 150 - 230); c.fill()
        glow(c, cx, base - 400, 500, C["warm"], 0.12)
    with Layer(ctx, cam, 0.6) as c:
        for i, sx in enumerate((-60, 760)):
            src(c, "#1A1426"); c.rectangle(sx, 1380, 380, 280); c.fill()
            src(c, ("#E5262A", "#2A8F5A")[i]); c.move_to(sx - 20, 1390); c.line_to(sx + 190, 1300); c.line_to(sx + 400, 1390); c.close_path(); c.fill()
            glow(c, sx + 190, 1480, 220, C["warm"], 0.35)
            src(c, "#FFD98A", 0.85); c.rectangle(sx + 30, 1440, 320, 90); c.fill()
    with Layer(ctx, cam, 0.85) as c:
        ground(c, 1660, "#0B0A16")
        for row, y0 in enumerate((1150, 1260)):
            src(c, "#05070D"); c.set_line_width(3); c.move_to(-50, y0); c.curve_to(300, y0 + 70, 780, y0 + 70, W + 50, y0); c.stroke()
            for i in range(16):
                lx = -20 + i * 72; u = (lx + 50) / (W + 100)
                ly = y0 + 4 * 52 * u * (1 - u) + 6
                on = 0.55 + 0.45 * math.sin(t * 4 + i * 1.3 + row)
                col = ("#FF5A7A", "#FFD24D", "#5AD1FF", "#7CFF8A")[(i + row) % 4]
                glow(c, lx, ly, 34, col, 0.35 * on); src(c, col, on); c.arc(lx, ly, 9, 0, 6.3); c.fill()


PROPS.update(parcel=pr_parcel, coffin=pr_coffin, syndics=pr_syndics, lion=pr_lion, amulets=pr_amulets)


def pr_tchair(c, x, y, s, t, o):
    """Stack of metal café-terrace chairs (bistro style, side view) as left outside a bar at night; y = ground.
    o.n: chairs in a stack (default 6); o.stacks: number of stacks side by side (default 1); o.chain: a chain with a
    padlock wrapped round the stack (o.cut: the chain is broken and hangs open); o.col: chair colour; o.empty: only the
    chain lying on the ground, no chairs (the stack is gone); o.lift: the top chairs float up and away (being taken)."""
    n = int(o.get("n", 6)); ns = int(o.get("stacks", 1)); col = o.get("col", "#B9C2CC")
    for j in range(ns):
        dx = (j - (ns - 1) / 2) * 330 * s
        c.save(); c.translate(x + dx, y); c.scale(s, s)
        src(c, "#000000", 0.4); c.save(); c.scale(1, 0.12); c.arc(0, 0, 200, 0, 6.3); c.restore(); c.fill()
        if not o.get("empty"):
            for i in range(n):
                lift = 0
                if o.get("lift") and i >= n - 2:
                    lift = 260 * eo(p(t, 0.3 + 0.25 * (i - n + 2), 0.8))
                oy = -i * 26 - lift; ox = i * 4
                c.save(); c.translate(ox, oy)
                src(c, col); c.set_line_width(12); c.set_line_cap(1)
                c.move_to(-110, 0); c.line_to(-90, -190); c.stroke()            # back leg
                c.move_to(110, 0); c.line_to(95, -190); c.stroke()              # front leg
                c.move_to(-90, -190); c.line_to(-120, -400); c.stroke()         # back post
                src(c, "#8E97A2"); rrect(c, -105, -205, 215, 24, 8); c.fill()   # seat
                src(c, col); c.set_line_width(9)
                for k in range(3):
                    c.move_to(-95 - k * 7, -250 - k * 45); c.line_to(-40 - k * 4, -255 - k * 45); c.stroke()
                c.restore()
        if o.get("chain") or o.get("empty"):
            src(c, "#D8D8D0"); c.set_line_width(7)
            if o.get("cut") or o.get("empty"):
                for k in range(9):
                    c.arc(-120 + k * 30, -10 - 6 * math.sin(k), 14, 0, 6.3); c.stroke()
                src(c, "#E0B33A"); rrect(c, 150, -60, 56, 50, 8); c.fill()
                src(c, "#D8D8D0"); c.set_line_width(8); c.arc(178, -60, 20, 3.14, 6.28); c.stroke()
            else:
                for k in range(10):
                    c.arc(-120 + k * 26, -150 + 8 * math.sin(k * 1.3), 13, 0, 6.3); c.stroke()
                src(c, "#E0B33A"); rrect(c, 120, -140, 60, 54, 8); c.fill()
                src(c, "#D8D8D0"); c.set_line_width(8); c.arc(150, -140, 22, 3.14, 6.28); c.stroke()
        c.restore()


PROPS.update(tchair=pr_tchair)


def pr_bulb(c, x, y, s, t, o):
    """Classic light bulb with a screw base, glowing warm; y = centre. o.off: dark glass, no glow; o.flicker: the glow flickers."""
    c.save(); c.translate(x, y); c.scale(s, s)
    on = not o.get("off"); a = 1.0
    if o.get("flicker"):
        a = 0.55 + 0.45 * abs(math.sin(t * 9) * math.sin(t * 3.3))
    if on:
        glow(c, 0, -40, 320, C["warm"], 0.35 * a)
    src(c, "#FFE7A0" if on else "#3A4356", 0.95 if on else 0.9); c.arc(0, -60, 120, 0, 6.3); c.fill()
    c.move_to(-70, 30); c.line_to(70, 30); c.line_to(55, 110); c.line_to(-55, 110); c.close_path(); c.fill()
    src(c, "#C77A1A" if on else "#222833"); c.set_line_width(6)
    c.move_to(-30, 60); c.line_to(-20, -60); c.line_to(0, -30); c.line_to(20, -60); c.line_to(30, 60); c.stroke()
    src(c, "#9AA3AE")
    for k in range(4):
        rrect(c, -58 + k * 3, 110 + k * 22, 116 - k * 6, 18, 6); c.fill()
    src(c, "#3A3F47"); c.arc(0, 205, 20, 0, 6.3); c.fill()
    c.restore()


def pr_blindbox(c, x, y, s, t, o):
    """Rows of small pastel collectible «blind boxes» with a big question mark on each (no character shown); y = bottom.
    o.n: boxes per row (default 5); o.rows: rows (default 2); o.fake: a red diagonal «X» over every box; o.pop: boxes pop in one by one."""
    n = int(o.get("n", 5)); rows = int(o.get("rows", 2))
    cols = ("#F4B6C2", "#B8E0D2", "#FFE5A5", "#C9C3F2", "#A8D8F0")
    c.save(); c.translate(x, y); c.scale(s, s)
    w = 150; h = 170; gap = 18
    for r in range(rows):
        for i in range(n):
            k = r * n + i
            sc = 1.0
            if o.get("pop"):
                sc = E.eob(p(t, 0.05 + 0.06 * k, 0.25))
                if sc <= 0: continue
            bx = (i - (n - 1) / 2) * (w + gap) + (r % 2) * 40; by = -h - r * (h - 40)
            c.save(); c.translate(bx, by + h / 2); c.scale(sc, sc); c.translate(0, -h / 2)
            src(c, "#000000", 0.35); rrect(c, -w / 2 + 8, 8, w, h, 10); c.fill()
            src(c, cols[k % len(cols)]); rrect(c, -w / 2, 0, w, h, 10); c.fill()
            src(c, "#FFFFFF", 0.5); c.rectangle(-w / 2, 22, w, 10); c.fill()
            label(c, "?", 0, h / 2 + 30, 96, "#2A2F45", HEADF, shadow=False)
            if o.get("fake"):
                src(c, C["red"]); c.set_line_width(12)
                c.move_to(-w / 2 + 14, 14); c.line_to(w / 2 - 14, h - 14); c.stroke()
                c.move_to(w / 2 - 14, 14); c.line_to(-w / 2 + 14, h - 14); c.stroke()
            c.restore()
    c.restore()


PROPS.update(bulb=pr_bulb, blindbox=pr_blindbox)
BGS.update(temple=bg_temple)
GROUND.update(temple=1660)


def pr_kayak(c, x, y, s, t, o):
    """Sit-on kayak side view on water, y = water line; bobs gently. o.flip: capsized (hull up, no paddler);
    o.rider: faceless paddler with a double paddle; o.dir: 1|-1; o.col: hull colour (default orange)."""
    d = o.get("dir", 1); flip = o.get("flip", False); col = o.get("col", C["ora"])
    bob = 6 * math.sin(t * 2.2); rot = 0.03 * math.sin(t * 1.7)
    c.save(); c.translate(x, y + bob); c.rotate(rot); c.scale(s * d, s)
    # ripples
    c.set_line_width(4)
    for k in range(3):
        rr = 260 + k * 70 + (t * 40) % 70
        src(c, "#9DB8E8", max(0, 0.35 - k * 0.1)); c.save(); c.scale(1, 0.12); c.arc(0, 40, rr, 0, 6.3); c.stroke(); c.restore()
    if flip:
        src(c, col); c.move_to(-300, 10); c.curve_to(-200, -70, 200, -70, 300, 10); c.close_path(); c.fill()
        src(c, "#000000", 0.25); c.move_to(-300, 10); c.curve_to(-150, -20, 150, -20, 300, 10); c.close_path(); c.fill()
        c.set_line_width(6); src(c, "#FFFFFF", 0.5); c.move_to(-220, -26); c.curve_to(-80, -58, 80, -58, 220, -26); c.stroke()
    else:
        src(c, col); c.move_to(-300, -20); c.curve_to(-200, 50, 200, 50, 300, -20); c.line_to(300, -26); c.line_to(-300, -26); c.close_path(); c.fill()
        src(c, "#111827"); rrect(c, -70, -40, 140, 22, 10); c.fill()
        if o.get("rider"):
            sil = "#0B1020"; src(c, sil); c.set_line_width(46); c.set_line_cap(1)
            c.move_to(-10, -40); c.line_to(10, -190); c.stroke()
            c.arc(18, -250, 44, 0, 6.3); c.fill()
            a = math.sin(t * 3) * 0.5
            c.set_line_width(10); src(c, "#C9D2E3")
            c.move_to(-170 * math.cos(a), -150 - 170 * math.sin(a)); c.line_to(170 * math.cos(a), -150 + 170 * math.sin(a)); c.stroke()
            c.set_line_width(26); src(c, sil); c.move_to(10, -170); c.line_to(60, -150); c.stroke()
            c.set_line_cap(0)
    # water cover in front of the hull bottom
    src(c, "#1C3154", 0.85); c.rectangle(-360, 22, 720, 30); c.fill()
    c.restore()


def pr_raft(c, x, y, s, t, o):
    """Small inflatable child-size boat (yellow tube) on water, y = water line. o.rider: faceless man crouched in it
    paddling; o.dir; motion via `move`."""
    d = o.get("dir", 1)
    c.save(); c.translate(x, y + 5 * math.sin(t * 2.6)); c.scale(s * d, s)
    src(c, "#9DB8E8", 0.3); c.save(); c.scale(1, 0.12); c.arc(0, 40, 200, 0, 6.3); c.stroke(); c.restore()
    if o.get("rider"):
        sil = "#0B1020"; src(c, sil); c.set_line_width(48); c.set_line_cap(1)
        c.move_to(-10, -40); c.line_to(20, -160); c.stroke(); c.arc(40, -215, 42, 0, 6.3); c.fill()
        a = math.sin(t * 4) * 0.6
        c.set_line_width(9); src(c, "#C9D2E3"); c.move_to(40, -140); c.line_to(40 + 150 * math.cos(a + 1.2), -140 + 150 * math.sin(a + 1.2)); c.stroke()
        c.set_line_cap(0)
    src(c, "#E9B526"); rrect(c, -150, -50, 300, 70, 35); c.fill()
    src(c, "#FFE08A", 0.8); rrect(c, -130, -44, 200, 14, 7); c.fill()
    src(c, "#B5841A"); c.set_line_width(4)
    for k in (-60, 60):
        c.move_to(k, -48); c.line_to(k, 18); c.stroke()
    src(c, "#1C3154", 0.85); c.rectangle(-200, 18, 400, 26); c.fill()
    c.restore()


def pr_lifevest(c, x, y, s, t, o):
    """Orange life jacket floating, y = centre; drifts slightly. o.float: bob on water."""
    c.save(); c.translate(x, y + (5 * math.sin(t * 2) if o.get("float", True) else 0)); c.rotate(0.15 * math.sin(t)); c.scale(s, s)
    src(c, C["ora"]); rrect(c, -110, -130, 95, 250, 30); c.fill(); rrect(c, 15, -130, 95, 250, 30); c.fill()
    src(c, "#C9D2E3"); c.set_line_width(10)
    for yy in (-40, 50):
        c.move_to(-110, yy); c.line_to(110, yy); c.stroke()
    src(c, "#FFFFFF", 0.8)
    for xx in (-62, 62):
        rrect(c, xx - 30, -110, 60, 12, 5); c.fill()
    c.restore()


def pr_bus(c, x, y, s, t, o):
    """Intercity coach side view at night, lit windows, y = ground; o.dir; motion via `move`; o.text: destination board."""
    d = o.get("dir", 1)
    c.save(); c.translate(x, y); c.scale(s * d, s)
    src(c, "#000000", 0.4); c.save(); c.scale(1, 0.1); c.arc(0, 0, 420, 0, 6.3); c.fill(); c.restore()
    src(c, "#C9D2E3"); rrect(c, -400, -330, 800, 290, 34); c.fill()
    src(c, "#2B4677"); c.rectangle(-400, -120, 800, 30); c.fill()
    for i in range(7):
        src(c, C["win"], 0.9); rrect(c, -370 + i * 100, -290, 80, 110, 8); c.fill()
    src(c, "#7FA6E8", 0.9); rrect(c, 310, -300, 80, 170, 10); c.fill()
    if o.get("text"):
        label(c, o["text"], -50, -305, 26, C["ora"], LABF, shadow=False)
    for wx in (-260, 250):
        src(c, "#111827"); c.arc(wx, -40, 58, 0, 6.3); c.fill()
        src(c, "#9AA6BD"); c.arc(wx, -40, 22, 0, 6.3); c.fill()
    glow(c, 400, -80, 120, C["warm"], 0.45)
    c.restore()


PROPS.update(kayak=pr_kayak, raft=pr_raft, lifevest=pr_lifevest, bus=pr_bus)


def pr_cashvan(c, x, y, s, t, o):
    """Armoured cash-in-transit van (boxy, light grey with a blue stripe), side view, front to the right; y = ground;
    o.dir; o.text: word on the side (default «CASH»); o.open: rear doors swung open showing the cash boxes
    (o.empty: the hold is empty); o.drive: wheels turn and the body bobs; o.lights: hazard lights blink."""
    c.save(); c.translate(x, y); c.scale(s * o.get("dir", 1), s)
    drive = o.get("drive", False)
    bob = 3 * math.sin(t * 14) if drive else 0
    src(c, "#000000", 0.45); c.save(); c.scale(1, 0.12); c.arc(0, 0, 440, 0, 6.3); c.restore(); c.fill()
    c.translate(0, bob)
    body = "#C9CFD8"; dark = "#7D8796"
    src(c, body); rrect(c, -400, -470, 560, 400, 22); c.fill()                       # cargo box
    src(c, "#B5BCC7"); c.move_to(160, -380); c.line_to(300, -380); c.line_to(400, -250); c.line_to(400, -70)
    c.line_to(160, -70); c.close_path(); c.fill()                                     # cab
    src(c, "#1F3159"); c.move_to(190, -355); c.line_to(290, -355); c.line_to(370, -255); c.line_to(190, -255); c.close_path(); c.fill()
    src(c, "#8FB3E8", 0.35); c.move_to(205, -345); c.line_to(240, -345); c.line_to(215, -265); c.line_to(205, -265); c.close_path(); c.fill()
    src(c, "#2E5FB8"); c.rectangle(-400, -230, 800, 34); c.fill()                     # stripe
    src(c, dark); c.rectangle(-400, -100, 800, 30); c.fill()
    for vx in range(-370, 140, 60):                                                   # rivets
        src(c, "#9AA3B1"); c.arc(vx, -450, 5, 0, 6.3); c.fill(); c.arc(vx, -120, 5, 0, 6.3); c.fill()
    src(c, "#3B4454"); rrect(c, -140, -400, 120, 46, 8); c.fill()                     # small armoured window
    label(c, o.get("text", "CASH"), -120, -290, 74, "#2E5FB8", HEADF, shadow=False)
    glow(c, 395, -120, 40, "#FFF3C4", 0.9)
    on = (t * 3) % 1 < 0.5
    if o.get("lights") and on:
        glow(c, 395, -170, 70, C["ora"], 0.9); glow(c, -398, -170, 70, C["ora"], 0.9)
    glow(c, -398, -120, 30, C["red"], 0.8)
    for wx in (-260, 250):
        src(c, "#000000"); c.arc(wx, -60, 64, 0, 6.3); c.fill(); src(c, "#3A4766"); c.arc(wx, -60, 26, 0, 6.3); c.fill()
        if drive:
            a = t * 9; src(c, "#111827"); c.set_line_width(6)
            c.move_to(wx + 24 * math.cos(a), -60 + 24 * math.sin(a)); c.line_to(wx - 24 * math.cos(a), -60 - 24 * math.sin(a)); c.stroke()
    if o.get("open"):
        src(c, "#05080F"); c.rectangle(-400, -440, 40, 350); c.fill()
        src(c, "#0B1426"); c.rectangle(-560, -440, 160, 360); c.fill()               # hold seen through the doors
        if not o.get("empty"):
            for k in range(3):
                src(c, "#6E7786"); rrect(c, -545, -190 - k * 85, 130, 75, 6); c.fill()
                src(c, C["yel"]); c.rectangle(-490, -170 - k * 85, 20, 20); c.fill()
        src(c, "#AEB5C1"); c.move_to(-400, -450); c.line_to(-560, -500); c.line_to(-560, -60); c.line_to(-400, -80); c.close_path(); c.fill()
        src(c, "#000000", 0.25); c.move_to(-400, -450); c.line_to(-560, -500); c.line_to(-560, -60); c.line_to(-400, -80); c.close_path(); c.fill()
    c.restore()


def pr_cashbox(c, x, y, s, t, o):
    """Stack of steel cash cassettes / boxes with yellow seals; y = bottom; o.n = count (default 3); o.open: the top box
    is open and shows banknote bricks; o.empty: the open box is empty."""
    c.save(); c.translate(x, y); c.scale(s, s)
    n = int(o.get("n", 3))
    src(c, "#000000", 0.4); c.save(); c.scale(1, 0.15); c.arc(0, 0, 230, 0, 6.3); c.restore(); c.fill()
    for k in range(n):
        yy = -110 * (k + 1)
        src(c, "#7C8594"); rrect(c, -190, yy, 380, 104, 10); c.fill()
        src(c, "#9BA4B2"); c.rectangle(-190, yy, 380, 16); c.fill()
        src(c, "#4A5260"); rrect(c, -40, yy + 40, 80, 30, 6); c.fill()
        src(c, C["yel"]); c.rectangle(110, yy + 30, 34, 50); c.fill()
    if o.get("open"):
        yy = -110 * n
        src(c, "#0B1426"); c.rectangle(-175, yy - 6, 350, 30); c.fill()
        if not o.get("empty"):
            for i in range(5):
                src(c, C["money"]); rrect(c, -160 + i * 66, yy - 46, 58, 44, 4); c.fill()
                src(c, C["yel"]); c.rectangle(-140 + i * 66, yy - 46, 14, 44); c.fill()
            glow(c, 0, yy - 40, 260, C["yel"], 0.25)
        src(c, "#9BA4B2"); c.move_to(-190, yy); c.line_to(-150, yy - 150); c.line_to(230, yy - 150); c.line_to(190, yy); c.close_path(); c.fill()
    c.restore()


def pr_idcard(c, x, y, s, t, o):
    """Official-looking ID card held out (slight tilt): faceless silhouette photo, o.text (big line, default
    «ПРОВЕРКА»), o.sub (small line), a round seal; o.fake: a red diagonal «ФАЛЬШИВКА» band after 0.4 s."""
    c.save(); c.translate(x, y); c.rotate(math.radians(-5 + 2 * math.sin(t * 1.5))); c.scale(s, s)
    src(c, "#000000", 0.35); rrect(c, -265, -155, 540, 330, 24); c.fill()
    src(c, C["paper"]); rrect(c, -270, -170, 540, 330, 24); c.fill()
    src(c, "#2E5FB8"); c.rectangle(-270, -170, 540, 64); rrect(c, -270, -170, 540, 64, 24); c.fill()
    label(c, o.get("sub", "ОФИЦИАЛЬНО"), 0, -126, 30, "#FFFFFF", HEADF, shadow=False)
    src(c, "#C9CFD8"); rrect(c, -240, -80, 170, 210, 10); c.fill()
    src(c, "#4A5260"); c.arc(-155, -10, 44, 0, 6.3); c.fill(); c.move_to(-225, 120); c.curve_to(-215, 40, -95, 40, -85, 120); c.fill()
    txt_ = o.get("text", "ПРОВЕРКА"); fs = 52
    while fs > 22 and tw(c, txt_, HEADF, fs) > 290:
        fs -= 1
    label(c, txt_, 105, -20, fs, C["ink"], HEADF, shadow=False)
    for k in range(3):
        src(c, "#7C8594", 0.8); c.rectangle(-40, 20 + k * 30, 260 - k * 50, 10); c.fill()
    c.set_line_width(6); src(c, "#2E5FB8", 0.7); c.arc(190, 90, 48, 0, 6.3); c.stroke(); c.arc(190, 90, 30, 0, 6.3); c.stroke()
    if o.get("fake") and t > 0.4:
        c.save(); c.rotate(math.radians(-18)); src(c, C["red"], 0.9); c.rectangle(-330, -36, 660, 72); c.fill()
        label(c, "ФАЛЬШИВКА", 0, 18, 50, "#FFFFFF", HEADF, shadow=False); c.restore()
    c.restore()


PROPS.update(cashvan=pr_cashvan, cashbox=pr_cashbox, idcard=pr_idcard)


# ---- small songbird, taped plastic tube with a bird, underwear pouch (YouTube y21 2026-12-25, Miami bird smuggling)

def pr_bird(c, x, y, s, t, o):
    """Small songbird side view (finch/grosbeak); y = feet; o.color body colour (default olive), o.face accent
    (e.g. yellow face), o.dir 1|-1, o.flap -> wings flapping, o.hop -> little hops."""
    body = o.get("color", "#6E7F3A"); face = o.get("face"); d = o.get("dir", 1)
    hop = abs(math.sin(t * 5 + x)) * 16 if o.get("hop") else 0
    c.save(); c.translate(x, y - hop * s); c.scale(s * d, s)
    # legs
    src(c, "#C89B6A"); c.set_line_width(5); c.set_line_cap(cairo.LINE_CAP_ROUND)
    for lx in (-8, 10):
        c.move_to(lx, -30); c.line_to(lx, 0); c.stroke(); c.move_to(lx - 8, 0); c.line_to(lx + 10, 0); c.stroke()
    # tail
    src(c, _shade(body, -0.35)); c.move_to(-50, -70); c.line_to(-120, -100); c.line_to(-112, -78); c.line_to(-46, -52); c.close_path(); c.fill()
    # body
    g = cairo.RadialGradient(10, -90, 4, 0, -70, 80)
    g.add_color_stop_rgba(0, *rgb(_shade(body, 0.35))); g.add_color_stop_rgba(1, *rgb(body))
    c.save(); c.translate(0, -68); c.scale(1.0, 0.72); c.arc(0, 0, 62, 0, 6.3); c.restore(); c.set_source(g); c.fill()
    # head
    src(c, body); c.arc(46, -112, 34, 0, 6.3); c.fill()
    if face:
        src(c, face); c.save(); c.translate(58, -104); c.scale(1, 0.8); c.arc(0, 0, 20, 0, 6.3); c.restore(); c.fill()
    # beak (thick finch beak)
    src(c, "#3A3A40"); c.move_to(74, -122); c.line_to(104, -110); c.line_to(74, -98); c.close_path(); c.fill()
    # eye
    src(c, "#FFFFFF"); c.arc(56, -120, 7, 0, 6.3); c.fill(); src(c, "#0B0B10"); c.arc(58, -120, 4.5, 0, 6.3); c.fill()
    # wing
    a = 0.6 * math.sin(t * 22) if o.get("flap") else 0
    c.save(); c.translate(-6, -84); c.rotate(-0.25 - a)
    src(c, _shade(body, -0.25)); c.save(); c.scale(1.0, 0.45); c.arc(-14, 0, 52, 0, 6.3); c.restore(); c.fill()
    src(c, _shade(body, -0.45), 0.8); c.set_line_width(3)
    for k in range(3):
        c.move_to(-50 + k * 12, 4); c.line_to(-10 + k * 12, 14); c.stroke()
    c.restore()
    c.restore()


def _shade(h, f):
    r, g, b = [int(h[i:i + 2], 16) for i in (1, 3, 5)]
    if f >= 0:
        r, g, b = [int(v + (255 - v) * f) for v in (r, g, b)]
    else:
        r, g, b = [int(v * (1 + f)) for v in (r, g, b)]
    return "#%02X%02X%02X" % (r, g, b)


def pr_birdtube(c, x, y, s, t, o):
    """Row of clear plastic tubes wrapped in tape and black mesh, a small bird inside each; y = bottom;
    o.n -> number of tubes (default 6), o.colors list of bird colours."""
    n = int(o.get("n", 6)); cols = o.get("colors", ["#6E7F3A", "#6E7F3A", "#2E4FA8", "#6E7F3A", "#6E7F3A", "#2E4FA8"])
    c.save(); c.translate(x, y); c.scale(s, s)
    w = n * 110
    for i in range(n):
        tx = -w / 2 + 55 + i * 110
        c.save(); c.translate(tx, -150); c.rotate(0.05 * math.sin(t * 2 + i))
        src(c, "#DDEEFF", 0.16); rrect(c, -40, -140, 80, 280, 36); c.fill()
        bc = cols[i % len(cols)]
        pr_bird(c, 4, 70 + 6 * math.sin(t * 3 + i), 0.55, t + i, {"color": bc, "face": "#F2C230" if bc == "#6E7F3A" else None})
        # black mesh
        c.save(); rrect(c, -40, -140, 80, 280, 36); c.clip()
        src(c, "#0A0A0E", 0.55); c.set_line_width(2.5)
        for k in range(-6, 8):
            c.move_to(-40, -140 + k * 40); c.line_to(40, -100 + k * 40); c.stroke()
            c.move_to(40, -140 + k * 40); c.line_to(-40, -100 + k * 40); c.stroke()
        c.restore()
        src(c, "#DDEEFF", 0.75); c.set_line_width(4); rrect(c, -40, -140, 80, 280, 36); c.stroke()
        # tape bands
        for ty in (-110, 0, 100):
            src(c, "#C9B98A", 0.92); c.rectangle(-44, ty - 12, 88, 24); c.fill()
        c.restore()
    c.restore()


PROPS.update(bird=pr_bird, birdtube=pr_birdtube)


# ---- Dubai villa at night, single big pink diamond, mini fridge (Instagram crime17 2026-12-25, Dubai pink diamond)

def _palm(c, x, base, h, col, t, k=0):
    sway = 0.04 * math.sin(t * 1.3 + k)
    c.save(); c.translate(x, base)
    src(c, col); c.set_line_width(16); c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.move_to(0, 0); c.curve_to(10, -h * 0.4, -10, -h * 0.7, 18, -h); c.stroke()
    c.translate(18, -h); c.rotate(sway)
    for a in (-2.7, -2.2, -1.7, -1.2, -0.6, -0.1, 0.4):
        c.save(); c.rotate(a)
        c.move_to(0, 0); c.curve_to(60, -26, 120, -14, 170, 34); c.curve_to(120, 6, 60, 0, 0, 10); c.close_path(); c.fill()
        c.restore()
    c.restore()


def bg_villa(ctx, t, cam, sc):
    """Dubai at night: warm hazy sky, glittering skyline with one needle-like supertall tower, a modern white villa with
    big lit glass windows, palm trees (ground 1660). sc.alarm -> red/blue flashes on the villa."""
    with Layer(ctx, cam, 0.12) as c:
        sky(c, "#0B0F2A", "#3A2A4A"); stars(c, t, 40, 600)
        glow(c, 540, 1200, 900, "#F2A65A", 0.16)
    with Layer(ctx, cam, 0.22) as c:
        skyline(c, t, 31, 1300, 180, 480, "#1A1A36", win_p=0.35, win_a=0.75)
        # needle supertall
        src(c, "#20223F"); c.move_to(700, 1300); c.line_to(748, 600); c.line_to(758, 330); c.line_to(762, 200)
        c.line_to(766, 330); c.line_to(776, 600); c.line_to(830, 1300); c.close_path(); c.fill()
        for yy in range(420, 1280, 46):
            src(c, C["win"], 0.55 + 0.3 * math.sin(t * 2 + yy)); c.rectangle(752 - (yy - 420) * 0.04, yy, 20 + (yy - 420) * 0.08, 8); c.fill()
        c.arc(762, 205, 5, 0, 6.3); src(c, C["red"], 0.5 + 0.5 * math.sin(t * 3)); c.fill()
    with Layer(ctx, cam, 0.4) as c:
        src(c, "#0E1226"); c.rectangle(-400, 1300, W + 800, 400); c.fill()
        # villa: two white cubes
        src(c, "#C9CED9"); c.rectangle(120, 1060, 560, 600); c.fill()
        src(c, "#B3B9C7"); c.rectangle(560, 1220, 420, 440); c.fill()
        src(c, "#E4E8F0"); c.rectangle(100, 1040, 600, 26); c.fill(); c.rectangle(540, 1200, 460, 22); c.fill()
        for wx, wy, ww, wh in ((160, 1110, 220, 200), (420, 1110, 220, 200), (160, 1360, 480, 230), (610, 1270, 320, 300)):
            src(c, "#F7C979", 0.88); c.rectangle(wx, wy, ww, wh); c.fill()
            src(c, "#FFE8B8", 0.35); c.rectangle(wx, wy, ww, wh * 0.3); c.fill()
            src(c, "#8A8F9C"); c.set_line_width(6); c.rectangle(wx, wy, ww, wh); c.stroke()
            c.move_to(wx + ww / 2, wy); c.line_to(wx + ww / 2, wy + wh); c.stroke()
        glow(c, 420, 1400, 520, C["warm"], 0.14)
        if sc.get("alarm"):
            on = (t * 2.5) % 1 < 0.5
            glow(c, 300, 1250, 600, C["red"] if on else "#3A7BFF", 0.28)
    with Layer(ctx, cam, 0.55) as c:
        _palm(c, 40, 1680, 560, "#0A0E1C", t, 0); _palm(c, 1010, 1680, 620, "#0A0E1C", t, 2)
        ground(c, 1660, "#0A0F1E", "#151B30")
        src(c, "#2A3A6A", 0.5); c.rectangle(-400, 1660, W + 800, 6); c.fill()


def pr_pinkgem(c, x, y, s, t, o):
    """One big pink cut diamond (≈ 300 px wide at s = 1), slowly turning and sparkling; y = centre.
    o.cushion -> on a dark velvet cushion; o.box -> in an open black jewel case; o.text -> tag under it;
    o.fake -> grey and dull (a missing stone outline)."""
    c.save(); c.translate(x, y + 8 * math.sin(t * 1.5)); c.scale(s, s)
    fake = o.get("fake")
    if o.get("box"):
        src(c, "#0B0B12"); rrect(c, -260, 40, 520, 170, 20); c.fill()                     # base
        src(c, "#2A0F1E"); rrect(c, -230, 56, 460, 110, 14); c.fill()                     # velvet
        src(c, "#14141E"); c.move_to(-260, 40); c.line_to(-230, -200); c.line_to(230, -200); c.line_to(260, 40); c.close_path(); c.fill()
        src(c, "#2A0F1E"); c.move_to(-226, 20); c.line_to(-204, -176); c.line_to(204, -176); c.line_to(226, 20); c.close_path(); c.fill()
        c.translate(0, 30)
    if o.get("cushion"):
        src(c, "#000000", 0.4); c.save(); c.scale(1, 0.2); c.arc(0, 760, 300, 0, 6.3); c.fill(); c.restore()
        g = cairo.RadialGradient(-40, 120, 10, 0, 150, 300)
        g.add_color_stop_rgb(0, *rgb("#3A1530")[:3]); g.add_color_stop_rgb(1, *rgb("#16081A")[:3])
        c.save(); c.translate(0, 150); c.scale(1, 0.32); c.arc(0, 0, 280, 0, 6.3); c.restore(); c.set_source(g); c.fill()
    if not fake:
        glow(c, 0, 0, 380, "#FF6FB5", 0.32 + 0.06 * math.sin(t * 3))
    k = 0.85 + 0.15 * math.cos(t * 1.2)                                                    # slow turn
    r = 150
    top, mid, bot = -r * 0.55, 0, r * 1.0
    if fake:
        src(c, "#9AA3B5", 0.6); c.set_line_width(8); c.set_dash([18, 14])
        c.move_to(-r * k, mid); c.line_to(-r * 0.6 * k, top); c.line_to(r * 0.6 * k, top); c.line_to(r * k, mid)
        c.line_to(0, bot); c.close_path(); c.stroke(); c.set_dash([])
    else:
        cols = ("#FFB3D6", "#FF7FB8", "#E2508F", "#FF99C8", "#C93A7A")
        n = 6
        for i in range(n):                                                                  # crown facets
            a0 = -r * 0.6 * k + 1.2 * r * k * i / n; a1 = -r * 0.6 * k + 1.2 * r * k * (i + 1) / n
            b0 = -r * k + 2 * r * k * i / n; b1 = -r * k + 2 * r * k * (i + 1) / n
            src(c, cols[(i + int(t * 2)) % len(cols)]); c.move_to(a0, top); c.line_to(a1, top); c.line_to(b1, mid); c.line_to(b0, mid); c.close_path(); c.fill()
        for i in range(n):                                                                  # pavilion facets
            b0 = -r * k + 2 * r * k * i / n; b1 = -r * k + 2 * r * k * (i + 1) / n
            src(c, cols[(i + 2 + int(t * 2)) % len(cols)]); c.move_to(b0, mid); c.line_to(b1, mid); c.line_to(0, bot); c.close_path(); c.fill()
        src(c, "#FFE0EF"); c.move_to(-r * 0.6 * k, top); c.line_to(r * 0.6 * k, top); c.line_to(r * 0.45 * k, top + 14); c.line_to(-r * 0.45 * k, top + 14); c.close_path(); c.fill()
        src(c, "#FFFFFF", 0.7); c.set_line_width(3)
        c.move_to(-r * k, mid); c.line_to(r * k, mid); c.stroke()
        src(c, "#FFFFFF", 0.85); c.move_to(-r * 0.5 * k, top + 4); c.line_to(-r * 0.15 * k, mid - 4); c.line_to(-r * 0.75 * k, mid - 4); c.close_path(); c.fill()
        for j in range(4):                                                                  # twinkles
            ph = (t * 1.7 + j * 0.37) % 1.0
            if ph < 0.35:
                sx, sy = (-90, -70, 80, 30)[j], (-60, 40, -40, 90)[j]; rr = 30 * math.sin(ph / 0.35 * math.pi)
                src(c, "#FFFFFF", 0.95); c.set_line_width(4)
                c.move_to(sx - rr, sy); c.line_to(sx + rr, sy); c.move_to(sx, sy - rr); c.line_to(sx, sy + rr); c.stroke()
    if o.get("text"):
        label(c, o["text"], 0, 260 if not o.get("box") else 230, 54, "#FFFFFF", HEADF)
    c.restore()


def pr_fridge(c, x, y, s, t, o):
    """Small white mini-fridge (≈ 300×420 px at s = 1); y = ground. o.open -> door swung open, glowing inside,
    with a pink diamond on the shelf; o.tag -> shipping label text on the side (e.g. «ЭКСПОРТ»)."""
    c.save(); c.translate(x, y); c.scale(s, s)
    src(c, "#000000", 0.4); c.save(); c.scale(1, 0.12); c.arc(0, 0, 220, 0, 6.3); c.fill(); c.restore()
    src(c, "#D9DEE8"); rrect(c, -150, -440, 300, 430, 24); c.fill()
    src(c, "#AEB5C4"); c.rectangle(-150, -30, 300, 20); c.fill()
    if o.get("open"):
        src(c, "#EAF4FF"); rrect(c, -130, -420, 260, 380, 14); c.fill()
        glow(c, 0, -230, 300, "#DDF0FF", 0.4)
        src(c, "#B8C6D8"); c.rectangle(-130, -300, 260, 8); c.fill(); c.rectangle(-130, -170, 260, 8); c.fill()
        pr_pinkgem(c, 0, -225, 0.3, t, {})
        src(c, "#C9CFDB"); c.move_to(150, -440); c.line_to(300, -400); c.line_to(300, -40); c.line_to(150, -10); c.close_path(); c.fill()
        src(c, "#9EA6B6"); c.set_line_width(4); c.move_to(150, -440); c.line_to(300, -400); c.line_to(300, -40); c.line_to(150, -10); c.stroke()
    else:
        src(c, "#8A92A3"); rrect(c, 104, -360, 16, 120, 8); c.fill()
        src(c, "#FFFFFF", 0.35); rrect(c, -130, -420, 40, 360, 12); c.fill()
    if o.get("tag"):
        c.save(); c.translate(-20, -150); c.rotate(-0.06)
        src(c, "#F2E2B8"); c.rectangle(-110, -50, 220, 100); c.fill()
        src(c, "#7A6A4A"); c.set_line_width(3); c.rectangle(-110, -50, 220, 100); c.stroke()
        label(c, o["tag"], 0, 0, 40, "#B5121B", HEADF, shadow=False)
        c.restore()
    c.restore()


PROPS.update(pinkgem=pr_pinkgem, fridge=pr_fridge)
BGS.update(villa=bg_villa)


# ---- crime21 2026-12-25 (fake Brad Pitt romance scam): chat phone, hospital bed, bank transfer, TV set

def _wrap(c, s, fam, size, maxw):
    words, lines, cur = str(s).split(), [], ""
    for w in words:
        test = (cur + " " + w).strip()
        if cur and tw(c, test, fam, size) > maxw:
            lines.append(cur); cur = w
        else:
            cur = test
    if cur:
        lines.append(cur)
    return lines


def pr_chat(c, x, y, s, t, o):
    """Smartphone with a messenger chat; y = centre. o.name: contact name in the header; o.msgs: list of
    [text, side] (side "in" = left grey bubble from the contact, "out" = right blue bubble), popping in one by one
    (o.every s apart, default 0.45); o.typing: animated «…» bubble at the end; o.photo: "hospital" | "selfie" — a photo
    bubble (faceless man in a hospital bed / a faceless man in sunglasses); o.fake: red «ФЕЙК» bar; o.heart: hearts float
    up; o.text: caption under the phone."""
    c.save(); c.translate(x, y); c.scale(s, s)
    glow(c, 0, 0, 440, C["red"] if o.get("fake") else C["cool"], 0.20)
    src(c, "#0B0E14"); rrect(c, -200, -390, 400, 780, 50); c.fill()
    c.set_line_width(5); src(c, "#3A4250"); rrect(c, -200, -390, 400, 780, 50); c.stroke()
    c.save(); rrect(c, -180, -360, 360, 720, 32); c.clip()
    src(c, "#0E1626"); c.paint()
    src(c, "#1A2740"); c.rectangle(-180, -360, 360, 110); c.fill()
    src(c, "#2C3D5E"); c.arc(-120, -300, 30, 0, 6.3); c.fill()
    src(c, "#9FB0CF"); c.arc(-120, -310, 11, 0, 6.3); c.fill()
    c.move_to(-138, -282); c.curve_to(-136, -300, -104, -300, -102, -282); c.close_path(); c.fill()
    nm = o.get("name", "БРЭД")
    fs = 34
    while tw(c, nm, HEADF, fs) > 230 and fs > 20:
        fs -= 2
    label(c, nm, -76, -296, fs, "#FFFFFF", HEADF, align="l", shadow=False)
    label(c, "в сети", -76, -262, 22, "#5FD48A", LABF, align="l", shadow=False)
    yy = -225
    every = o.get("every", 0.45)
    items = list(o.get("msgs", []))
    if o.get("photo"):
        items.append(["__photo__", "in"])
    for i, (txt, side) in enumerate(items):
        k = sm(p(t, 0.15 + i * every, 0.25))
        if k <= 0:
            break
        if txt == "__photo__":
            bw, bh = 250, 250
            bx = -160
            c.save(); c.translate(0, (1 - k) * 30)
            src(c, "#24324D", k); rrect(c, bx, yy, bw, bh, 18); c.fill()
            src(c, "#DCE6F2", k); rrect(c, bx + 12, yy + 12, bw - 24, bh - 24, 10); c.fill()
            if o["photo"] == "hospital":
                src(c, "#8FA8C8", k); rrect(c, bx + 30, yy + 150, 190, 22, 6); c.fill()          # bed
                src(c, "#FFFFFF", k); rrect(c, bx + 34, yy + 128, 60, 28, 10); c.fill()          # pillow
                src(c, "#1B2233", k); c.arc(bx + 66, yy + 118, 22, 0, 6.3); c.fill()             # head
                src(c, "#6E8FB8", k); rrect(c, bx + 84, yy + 120, 130, 34, 14); c.fill()         # blanket
                src(c, "#55606F", k); c.set_line_width(4); c.move_to(bx + 205, yy + 150); c.line_to(bx + 205, yy + 40); c.stroke()
                src(c, "#9CD3F0", k); rrect(c, bx + 190, yy + 40, 30, 44, 8); c.fill()           # IV bag
                src(c, C["red"], k); c.set_line_width(3)
                c.move_to(bx + 30, yy + 60)
                for j in range(8):
                    c.line_to(bx + 40 + j * 16, yy + 60 + (-24 if j % 3 == 1 else 10 if j % 3 == 2 else 0))
                c.stroke()
            else:
                draw_person(c, bx + bw / 2, yy + bh - 12, 260, "stand", t, 1, ("tie",), "man", col="#1B2233", rim="none")
                src(c, "#000000", k); rrect(c, bx + bw / 2 - 26, yy + 50, 52, 12, 5); c.fill()
            c.restore()
            yy += bh + 18
            continue
        fsz = 34
        lines = _wrap(c, txt, LABF, fsz, 268)
        bw = max(tw(c, ln, LABF, fsz) for ln in lines) + 40
        bh = len(lines) * 44 + 26
        bx = -160 if side == "in" else 160 - bw
        c.save(); c.translate(0, (1 - k) * 30)
        src(c, "#2A3550" if side == "in" else "#2F7BFF", k); rrect(c, bx, yy, bw, bh, 20); c.fill()
        for j, ln in enumerate(lines):
            label(c, ln, bx + 20, yy + 50 + j * 44, fsz, "#FFFFFF", LABF, a=k, align="l", shadow=False)
        c.restore()
        yy += bh + 16
    if o.get("typing") and p(t, 0.15 + len(items) * every, 0.2) > 0:
        src(c, "#2A3550"); rrect(c, -160, yy, 110, 56, 22); c.fill()
        for j in range(3):
            a = 0.4 + 0.6 * abs(math.sin(t * 5 + j * 0.8))
            src(c, "#FFFFFF", a); c.arc(-128 + j * 24, yy + 28, 8, 0, 6.3); c.fill()
    if o.get("fake"):
        c.save(); c.translate(0, 40); c.rotate(-0.2)
        src(c, C["red"], 0.92); c.rectangle(-260, -45, 520, 90); c.fill()
        label(c, o.get("stamp", "ФЕЙК"), 0, 18, 56, "#FFFFFF", HEADF, shadow=False)
        c.restore()
    c.restore()
    src(c, "#05070D"); rrect(c, -50, -378, 100, 22, 11); c.fill()
    if o.get("heart"):
        for j in range(5):
            ph = (t * 0.5 + j / 5) % 1
            hx = 230 + 40 * math.sin(j * 2.1 + t)
            hy = 300 - ph * 600
            src(c, C["red"], 0.9 * (1 - ph))
            c.save(); c.translate(hx if j % 2 else -hx, hy); c.scale(0.6 + 0.4 * (j % 3) / 2, 0.6 + 0.4 * (j % 3) / 2)
            c.move_to(0, 30); c.curve_to(-60, -10, -30, -50, 0, -20); c.curve_to(30, -50, 60, -10, 0, 30); c.fill()
            c.restore()
    if o.get("text"):
        label(c, o["text"], 0, 480, 56, C["yel"], HEADF)
    c.restore()


def pr_hospital(c, x, y, s, t, o):
    """Hospital bed with a faceless patient under a blanket, IV drip and a heart monitor with a moving line;
    y = floor line; o.fake: the whole scene is drawn as a glitching 'generated picture' with a red «ИИ» tag."""
    c.save(); c.translate(x, y); c.scale(s, s)
    glitch = o.get("fake")
    if glitch and (t * 6) % 1 < 0.15:
        c.translate(8 * math.sin(t * 50), 0)
    src(c, "#5A6578"); c.set_line_width(10)
    for lx in (-300, 300):
        c.move_to(lx, 0); c.line_to(lx, -150); c.stroke()
    src(c, "#AFC2DA"); rrect(c, -320, -190, 640, 50, 12); c.fill()
    src(c, "#E9F0F8"); rrect(c, -300, -250, 160, 70, 26); c.fill()
    src(c, C["sil"]); c.arc(-210, -265, 52, 0, 6.3); c.fill()
    src(c, "#6E8FB8"); c.move_to(-170, -190); c.curve_to(-120, -290, 260, -270, 310, -190); c.close_path(); c.fill()
    src(c, "#5A79A3"); c.set_line_width(5)
    for k in range(3):
        c.move_to(-60 + k * 110, -260); c.curve_to(-40 + k * 110, -230, -40 + k * 110, -215, -60 + k * 110, -192); c.stroke()
    src(c, "#7A8698"); c.set_line_width(8); c.move_to(390, 0); c.line_to(390, -520); c.stroke()
    c.move_to(350, -520); c.line_to(430, -520); c.stroke()
    src(c, "#9CD3F0", 0.85); rrect(c, 365, -510, 50, 80, 12); c.fill()
    src(c, "#C8E6F5"); c.set_line_width(3); c.move_to(390, -430); c.curve_to(390, -330, 200, -330, 120, -250); c.stroke()
    mx, my = -420, -560
    src(c, "#11151F"); rrect(c, mx, my, 280, 180, 16); c.fill()
    src(c, "#06140C"); rrect(c, mx + 14, my + 14, 252, 152, 8); c.fill()
    src(c, "#38E07B"); c.set_line_width(4)
    c.save(); rrect(c, mx + 14, my + 14, 252, 152, 8); c.clip()
    off = (t * 160) % 120
    c.move_to(mx + 14, my + 90)
    for j in range(0, 300, 6):
        xx = mx + 14 + j
        ph = (j + off) % 120
        dy = -55 if 50 < ph < 56 else 35 if 56 <= ph < 62 else 0
        c.line_to(xx, my + 90 + dy)
    c.stroke(); c.restore()
    label(c, o.get("bpm", "92"), mx + 230, my + 50, 30, "#38E07B", HEADF, shadow=False)
    if glitch:
        for k in range(4):
            yy = -560 + ((t * 300 + k * 157) % 620)
            src(c, "#86B6FF", 0.18); c.rectangle(-460, yy, 920, 10); c.fill()
        c.save(); c.translate(240, -470); c.rotate(-0.12)
        src(c, C["red"], 0.95); rrect(c, -90, -44, 180, 88, 14); c.fill()
        label(c, o.get("tag", "ИИ"), 0, 18, 54, "#FFFFFF", HEADF, shadow=False)
        c.restore()
    if o.get("text"):
        label(c, o["text"], 0, 90, 56, C["yel"], HEADF)
    c.restore()


def pr_transfer(c, x, y, s, t, o):
    """Phone with a bank-transfer screen; y = centre. o.amount: e.g. «9 000 €» (or o.to / o.from for a counting
    number with o.suf), o.dest: destination line (e.g. «СЧЁТ В ТУРЦИИ»), o.status: line under the green check
    (default «ОТПРАВЛЕНО»), o.text: caption under the phone."""
    c.save(); c.translate(x, y); c.scale(s, s)
    glow(c, 0, 0, 430, "#38E07B", 0.16)
    src(c, "#0B0E14"); rrect(c, -190, -380, 380, 760, 50); c.fill()
    c.set_line_width(5); src(c, "#3A4250"); rrect(c, -190, -380, 380, 760, 50); c.stroke()
    c.save(); rrect(c, -170, -350, 340, 700, 32); c.clip()
    src(c, "#0F1B2E"); c.paint()
    label(c, "ПЕРЕВОД", 0, -270, 36, "#AFC0DD", HEADF, shadow=False)
    if "to" in o:
        k = sm(p(t, 0.1, 1.0))
        v = int(o.get("from", 0) + (o["to"] - o.get("from", 0)) * k)
        amt = "{:,}".format(v).replace(",", " ") + o.get("suf", " €")
    else:
        amt = o.get("amount", "9 000 €")
    fs = 64
    while tw(c, amt, HEADF, fs) > 300 and fs > 30:
        fs -= 2
    label(c, amt, 0, -160, fs, "#FFFFFF", HEADF, shadow=False)
    src(c, "#1F2C45"); rrect(c, -140, -110, 280, 70, 16); c.fill()
    d = o.get("dest", "ПОЛУЧАТЕЛЬ")
    ds = 26
    while tw(c, d, LABF, ds) > 260 and ds > 16:
        ds -= 1
    label(c, d, 0, -66, ds, "#FFC83D", LABF, shadow=False)
    k = sm(p(t, 0.5, 0.4))
    src(c, "#38E07B", k); c.arc(0, 90, 80 * (0.6 + 0.4 * k), 0, 6.3); c.fill()
    if k > 0:
        src(c, "#FFFFFF", k); c.set_line_width(16); c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.move_to(-36, 90); c.line_to(-8, 118); c.line_to(42, 62); c.stroke()
    label(c, o.get("status", "ОТПРАВЛЕНО"), 0, 220, 32, "#38E07B", HEADF, a=k, shadow=False)
    c.restore()
    src(c, "#05070D"); rrect(c, -50, -368, 100, 22, 11); c.fill()
    if o.get("text"):
        label(c, o["text"], 0, 470, 56, C["yel"], HEADF)
    c.restore()


def pr_tv(c, x, y, s, t, o):
    """Flat TV on a stand; y = bottom. Screen: a faceless woman silhouette in a studio with a red «ЭФИР» tag and a
    news ticker o.ticker; o.laugh: laughing «ХА-ХА» bubbles and emoji pop around it; o.off: the screen goes dark
    with «УДАЛЕНО» (removed)."""
    c.save(); c.translate(x, y); c.scale(s, s)
    glow(c, 0, -330, 520, C["cool"], 0.22)
    src(c, "#2A2F3A"); c.move_to(-140, 0); c.line_to(140, 0); c.line_to(40, -60); c.line_to(-40, -60); c.close_path(); c.fill()
    src(c, "#0A0C12"); rrect(c, -420, -620, 840, 520, 20); c.fill()
    c.save(); rrect(c, -395, -595, 790, 470, 8); c.clip()
    if o.get("off"):
        src(c, "#05060A"); c.paint()
        label(c, o.get("offtext", "УДАЛЕНО"), 0, -340, 70, C["red"], HEADF, shadow=False)
    else:
        g = cairo.LinearGradient(0, -595, 0, -125); g.add_color_stop_rgb(0, *rgb("#2B4A7A")[:3]); g.add_color_stop_rgb(1, *rgb("#122038")[:3])
        c.set_source(g); c.paint()
        for k in range(6):
            src(c, "#86B6FF", 0.08); c.rectangle(-395 + k * 140, -595, 60, 470); c.fill()
        draw_person(c, 0, -125, 400, "sit", t, 1, (), "woman", col="#0B101C", rim="warm")
        src(c, C["red"]); rrect(c, -370, -570, 130, 50, 8); c.fill()
        label(c, "ЭФИР", -305, -533, 30, "#FFFFFF", HEADF, shadow=False)
        src(c, "#E5262A"); c.rectangle(-395, -190, 790, 65); c.fill()
        tk = o.get("ticker", "СЕНСАЦИЯ")
        tx = 400 - ((t * 220) % (tw(c, tk, HEADF, 34) + 800))
        label(c, tk, tx, -145, 34, "#FFFFFF", HEADF, align="l", shadow=False)
    c.restore()
    if o.get("laugh"):
        for j, (lx, ly, txt) in enumerate(((-470, -660, "ХА-ХА"), (330, -700, "😂"), (430, -380, "ЛОЛ"), (-500, -300, "😂"), (0, -760, "ХА-ХА"))):
            k = pop(t, 0.2 + j * 0.25)
            if k <= 0:
                continue
            c.save(); c.translate(lx, ly + 8 * math.sin(t * 3 + j)); c.scale(k, k)
            if txt == "😂":
                src(c, "#FFC83D"); c.arc(0, 0, 60, 0, 6.3); c.fill()
                src(c, "#3A2A10"); c.set_line_width(7)
                c.move_to(-34, -14); c.line_to(-14, -6); c.stroke(); c.move_to(34, -14); c.line_to(14, -6); c.stroke()
                src(c, "#3A2A10"); c.move_to(-34, 12); c.curve_to(-20, 50, 20, 50, 34, 12); c.close_path(); c.fill()
                src(c, "#5FB8FF"); c.arc(-46, 6, 10, 0, 6.3); c.fill(); c.arc(46, 6, 10, 0, 6.3); c.fill()
            else:
                w = tw(c, txt, HEADF, 44) + 50
                src(c, "#FFFFFF"); rrect(c, -w / 2, -40, w, 80, 30); c.fill()
                label(c, txt, 0, 16, 44, C["ink"], HEADF, shadow=False)
            c.restore()
    c.restore()


PROPS.update(chat=pr_chat, hospital=pr_hospital, transfer=pr_transfer, tv=pr_tv)


def _slipper(c, x, y, s, t, col, ph):
    """One sequined pump in side view (≈ 260 px long at s = 1), toe to the right, sole at y."""
    c.save(); c.translate(x, y); c.scale(s, s)
    src(c, "#000000", 0.35); c.save(); c.scale(1, 0.18); c.arc(0, 0, 150, 0, 6.3); c.fill(); c.restore()
    src(c, "#3A0608")                                                         # heel
    c.move_to(-120, -20); c.line_to(-95, -20); c.line_to(-100, 0); c.line_to(-112, 0); c.close_path(); c.fill()
    src(c, col)                                                               # body
    c.move_to(-130, -110); c.curve_to(-150, -60, -140, -25, -110, -22)
    c.curve_to(-40, -30, 40, -6, 120, -4); c.curve_to(150, -4, 150, -40, 120, -52)
    c.curve_to(60, -70, 20, -80, -20, -92); c.curve_to(-60, -70, -100, -80, -130, -110); c.close_path(); c.fill()
    src(c, "#2A0306"); c.move_to(-118, -98); c.curve_to(-80, -74, -50, -70, -22, -86); c.curve_to(-60, -60, -100, -66, -118, -98); c.fill()
    for i in range(46):                                                       # sequins sparkle
        a = i * 2.39996
        sx = -110 + (i * 53) % 240; sy = -20 - (i * 37) % 60
        if sx > 100 and sy < -45:
            continue
        b = 0.5 + 0.5 * math.sin(t * 5 + a + ph)
        src(c, "#FF9A8A", 0.25 + 0.6 * b); c.arc(sx, sy, 4, 0, 6.3); c.fill()
    src(c, "#B0101C")                                                         # bow
    c.move_to(-20, -88); c.line_to(-60, -118); c.line_to(-56, -70); c.close_path(); c.fill()
    c.move_to(-20, -88); c.line_to(22, -120); c.line_to(18, -70); c.close_path(); c.fill()
    src(c, "#FF4050"); c.arc(-20, -90, 14, 0, 6.3); c.fill()
    c.restore()


def pr_slippers(c, x, y, s, t, o):
    """A pair of red sequined slippers (≈ 520 px wide at s = 1), y = floor line; sparkle and glow.
    o.glass -> a white 'СТЕКЛО' tag and dull colour; o.gone -> only one red sequin left on the floor."""
    c.save(); c.translate(x, y); c.scale(s, s)
    if o.get("gone"):
        b = 0.5 + 0.5 * math.sin(t * 4)
        glow(c, 0, -10, 60, "#FF3040", 0.4 * b)
        src(c, "#E0182A"); c.arc(0, -8, 9, 0, 6.3); c.fill()
        c.restore(); return
    dull = o.get("glass")
    if not dull:
        glow(c, 0, -80, 330, "#FF2A3A", 0.28 + 0.06 * math.sin(t * 3))
    col = "#8A3A40" if dull else "#D4101E"
    _slipper(c, -110, 10, 1.0, t, col, 0.0)
    _slipper(c, 120, 0, 1.0, t, col, 1.7)
    if dull:
        k = pop(t, o.get("at", 0.3))
        if k > 0:
            c.save(); c.translate(0, -200); c.scale(k, k); c.rotate(-0.08)
            src(c, "#FFFFFF"); rrect(c, -150, -45, 300, 90, 12); c.fill()
            label(c, "СТЕКЛО", 0, 18, 52, C["red"], HEADF, shadow=False)
            c.restore()
    c.restore()


PROPS.update(slippers=pr_slippers)


# ============================================================ graded card slab, glass-eel bag (YouTube 2026-12-27)

def _slab_one(c, t, col, grade, ph):
    src(c, "#000000", 0.35); rrect(c, -98, -298, 204, 308, 16); c.fill()
    src(c, "#DDE6F2", 0.92); rrect(c, -100, -300, 200, 300, 16); c.fill()                 # clear plastic case
    src(c, "#FFFFFF"); rrect(c, -86, -288, 172, 56, 6); c.fill()                            # grade label
    src(c, C["red"]); c.rectangle(-86, -288, 172, 10); c.fill()
    label(c, "GEM MINT", -20, -250, 18, "#15171D", HEADF, shadow=False)
    label(c, str(grade), 58, -246, 34, C["red"], HEADF, shadow=False)
    src(c, col); rrect(c, -76, -220, 152, 206, 8); c.fill()                                 # the card
    src(c, "#FFFFFF", 0.85); rrect(c, -64, -208, 128, 110, 6); c.fill()
    src(c, mix(col, "#FFFFFF", 0.35)); c.move_to(0, -198)                                   # generic star emblem
    for j in range(1, 10):
        r = 44 if j % 2 == 0 else 18; a = -math.pi / 2 + j * math.pi / 5
        c.line_to(r * math.cos(a), -153 + r * math.sin(a))
    c.close_path(); c.fill()
    src(c, "#FFFFFF", 0.8)
    for k in range(3):
        c.rectangle(-60, -86 + k * 18, 120 - k * 30, 7); c.fill()
    sh = (t * 0.6 + ph) % 1.6 - 0.3                                                          # moving shine
    src(c, "#FFFFFF", 0.35); c.move_to(-100 + sh * 200, -300); c.line_to(-60 + sh * 200, -300)
    c.line_to(-140 + sh * 200, 0); c.line_to(-180 + sh * 200, 0); c.close_path(); c.fill()


def pr_slab(c, x, y, s, t, o):
    """Graded collectible card(s) sealed in clear plastic cases with a grade label (generic, no brand); y = bottom.
    o.n = number of slabs fanned out (default 1); o.grade (default 10); o.gone -> empty dashed outlines with «?»."""
    n = int(o.get("n", 1)); cols = ["#E8B630", "#3A7BD5", "#D8342C", "#2E8B57", "#8E44AD"]
    c.save(); c.translate(x, y); c.scale(s, s)
    glow(c, 0, -150, 260 + 40 * n, C["yel"], 0.12)
    for i in range(n):
        a = (i - (n - 1) / 2) * 0.22
        c.save(); c.translate((i - (n - 1) / 2) * 70, 0); c.rotate(a)
        if o.get("gone"):
            c.set_dash([18, 12]); src(c, "#FFFFFF", 0.7); c.set_line_width(6)
            rrect(c, -100, -300, 200, 300, 16); c.stroke(); c.set_dash([])
            label(c, "?", 0, -120, 90, C["yel"], HEADF, shadow=False)
        else:
            _slab_one(c, t, cols[i % len(cols)], o.get("grade", 10), i * 0.4)
        c.restore()
    c.restore()


def pr_eels(c, x, y, s, t, o):
    """Clear plastic bag(s) of water, tied at the top, full of tiny see-through glass eels wriggling; y = bottom.
    o.n = number of bags (default 1); o.ice -> bags lie on ice cubes; o.count = eels per bag (default 26)."""
    n = int(o.get("n", 1)); per = int(o.get("count", 26))
    c.save(); c.translate(x, y); c.scale(s, s)
    glow(c, 0, -160, 300 + 60 * n, C["cool"], 0.16)
    if o.get("ice"):
        rnd = random.Random(5)
        for k in range(10 + 6 * n):
            ix = rnd.uniform(-170 * n, 170 * n); iy = rnd.uniform(-30, 0)
            src(c, "#CFE8F5", 0.85); rrect(c, ix - 26, iy - 26, 52, 46, 8); c.fill()
    for b in range(n):
        bx = (b - (n - 1) / 2) * 260
        c.save(); c.translate(bx, -10)
        src(c, "#BFE3F2", 0.30)                                                              # bag body
        c.move_to(-110, 0); c.curve_to(-140, -120, -120, -260, -30, -300); c.line_to(30, -300)
        c.curve_to(120, -260, 140, -120, 110, 0); c.close_path(); c.fill()
        src(c, "#FFFFFF", 0.55); c.set_line_width(4)
        c.move_to(-110, 0); c.curve_to(-140, -120, -120, -260, -30, -300); c.stroke()
        src(c, "#4FA3C7", 0.35); c.rectangle(-118, -190, 236, 190); c.fill()                # water
        src(c, "#E8E2D0"); c.move_to(-30, -300); c.line_to(-14, -340); c.line_to(14, -340); c.line_to(30, -300); c.fill()
        rnd = random.Random(31 + b)
        for k in range(per):                                                                # glass eels
            ex = rnd.uniform(-85, 85); ey = rnd.uniform(-175, -20); ph = rnd.uniform(0, 6.3)
            L = rnd.uniform(34, 52); d = 1 if rnd.random() < 0.5 else -1
            src(c, "#F4FBFF", 0.75); c.set_line_width(3.2)
            c.move_to(ex - d * L / 2, ey)
            for j in range(1, 7):
                px = ex - d * L / 2 + d * L * j / 6
                py = ey + 6 * math.sin(t * 9 + ph + j * 1.1)
                c.line_to(px, py)
            c.stroke()
            src(c, "#15171D"); c.arc(ex + d * L / 2, ey + 6 * math.sin(t * 9 + ph + 6.6), 2.6, 0, 6.3); c.fill()
        c.restore()
    c.restore()


PROPS.update(slab=pr_slab, eels=pr_eels)


# --- crime21 2026-12-27: «Покер с мафией» (rigged Mafia poker games with NBA figures, New York, 2019–2025) ---------
def bg_pokerroom(ctx, t, cam, sc):
    """Private high-stakes poker room at night: dark wood panelling, a tall window with a Manhattan skyline, a bar shelf
    with bottles, a hanging green-shaded lamp throwing a cone of warm light down onto the middle (ground 1660). Put a
    `pokertable` prop (front: true) in the middle and seated figures behind it."""
    with Layer(ctx, cam, 0.1) as c:
        src(c, "#140F14"); c.rectangle(-400, -400, W + 800, H + 800); c.fill()
        for k in range(-3, 12):                                                      # wood panels
            src(c, "#1E1519" if k % 2 else "#191216"); c.rectangle(k * 130, 300, 130, 1360); c.fill()
            src(c, "#2A1D20"); c.rectangle(k * 130, 300, 6, 1360); c.fill()
        src(c, "#2B1F18"); c.rectangle(-400, 1180, W + 800, 20); c.fill()
        src(c, "#070B16"); c.rectangle(90, 420, 330, 620); c.fill()                     # window with skyline
        g = cairo.LinearGradient(0, 420, 0, 1040)
        g.add_color_stop_rgb(0, *hexc("#0B1530")[:3]); g.add_color_stop_rgb(1, *hexc("#24345E")[:3])
        c.set_source(g); c.rectangle(100, 430, 310, 600); c.fill()
        rnd = random.Random(5)
        bx = 100
        while bx < 410:
            bw = rnd.choice((30, 40, 55)); bh = rnd.randint(160, 480)
            src(c, "#0A1022"); c.rectangle(bx, 1030 - bh, bw, bh); c.fill()
            for wy in range(int(1030 - bh) + 14, 1020, 26):
                for wx in range(int(bx) + 6, int(bx + bw) - 6, 12):
                    if rnd.random() < 0.35:
                        src(c, C["win"], 0.8); c.rectangle(wx, wy, 5, 9); c.fill()
            bx += bw + 4
        c.set_line_width(14); src(c, "#3A2A1C"); c.rectangle(93, 423, 324, 614); c.stroke()
        c.set_line_width(8); c.move_to(255, 423); c.line_to(255, 1037); c.stroke(); c.move_to(93, 730); c.line_to(417, 730); c.stroke()
        src(c, "#2B1F18"); c.rectangle(660, 700, 330, 16); c.fill(); c.rectangle(660, 900, 330, 16); c.fill()   # bar shelf
        for i in range(7):
            col = ("#3D6B4A", "#7A3A22", "#C9A56E", "#3A4F7A")[i % 4]
            for sy in (700, 900):
                bxx = 680 + i * 44
                src(c, col, 0.85); rrect(c, bxx, sy - 110, 30, 110, 8); c.fill(); c.rectangle(bxx + 10, sy - 140, 10, 34); c.fill()
                src(c, "#FFFFFF", 0.18); c.rectangle(bxx + 5, sy - 100, 5, 80); c.fill()
        glow(c, 825, 820, 260, C["warm"], 0.08)
    with Layer(ctx, cam, 0.5) as c:
        lx = 540                                                                        # hanging lamp + light cone
        src(c, "#0A0A0A"); c.rectangle(lx - 3, 0, 6, 560); c.fill()
        g = cairo.LinearGradient(0, 600, 0, 1560)
        g.add_color_stop_rgba(0, *rgb("#FFE3A8", 0.30)); g.add_color_stop_rgba(1, *rgb("#FFE3A8", 0.0))
        c.set_source(g); c.move_to(lx - 150, 610); c.line_to(lx + 150, 610); c.line_to(lx + 470, 1560); c.line_to(lx - 470, 1560)
        c.close_path(); c.fill()
        src(c, "#1F5A3A"); c.move_to(lx - 170, 620); c.curve_to(lx - 150, 540, lx + 150, 540, lx + 170, 620); c.close_path(); c.fill()
        src(c, "#2F7A52"); c.move_to(lx - 150, 600); c.curve_to(lx - 120, 560, lx + 120, 560, lx + 150, 600); c.stroke()
        src(c, "#FFF3C4"); c.save(); c.scale(1, 0.25); c.arc(lx, 620 * 4, 120, 0, 6.3); c.restore(); c.fill()
        glow(c, lx, 640, 300, C["warm"], 0.25)
        rnd = random.Random(9)                                                          # cigar smoke
        for k in range(6):
            ph = (t * 0.08 + k / 6) % 1
            src(c, "#C9CFD8", 0.05 * (1 - ph)); c.arc(lx - 200 + rnd.random() * 400, 1200 - ph * 500, 80 + ph * 90, 0, 6.3); c.fill()
    with Layer(ctx, cam, 0.8) as c:
        src(c, "#0C0809"); c.rectangle(-400, 1660, W + 800, 600); c.fill()
        src(c, "#5A1E22", 0.6); c.rectangle(-400, 1660, W + 800, 10); c.fill()


def _pcard(c, x, y, w, rank, suit, back=False, mark=False, t=0.0, rot=0.0):
    """One playing card centred at x, y, width w (height 1.4 w)."""
    h = w * 1.4
    c.save(); c.translate(x, y); c.rotate(math.radians(rot))
    src(c, "#000000", 0.3); rrect(c, -w / 2 + 5, -h / 2 + 7, w, h, w * 0.09); c.fill()
    if back:
        src(c, "#F3EEE2"); rrect(c, -w / 2, -h / 2, w, h, w * 0.09); c.fill()
        src(c, "#A3262A"); rrect(c, -w / 2 + w * 0.07, -h / 2 + w * 0.07, w * 0.86, h - w * 0.14, w * 0.06); c.fill()
        c.set_line_width(max(1, w * 0.02)); src(c, "#F3EEE2", 0.5)
        for k in range(-6, 7):
            c.move_to(-w / 2 + w * 0.07 + k * w * 0.14, -h / 2 + w * 0.07); c.line_to(-w / 2 + w * 0.07 + k * w * 0.14 + w * 0.6, h / 2 - w * 0.07); c.stroke()
        if mark:
            a = 0.55 + 0.45 * math.sin(t * 6)
            glow(c, w * 0.22, -h * 0.3, w * 0.35, "#39FF8C", 0.7 * a)
            label(c, rank + suit, w * 0.22, -h * 0.3 + w * 0.09, w * 0.24, "#7CFFB4", HEADF, a=a, shadow=False)
    else:
        src(c, "#FBF8F0"); rrect(c, -w / 2, -h / 2, w, h, w * 0.09); c.fill()
        col = C["red"] if suit in ("♥", "♦") else C["ink"]
        label(c, rank, -w * 0.3, -h / 2 + w * 0.3, w * 0.26, col, HEADF, shadow=False)
        label(c, suit, -w * 0.3, -h / 2 + w * 0.52, w * 0.2, col, "DejaVu Sans", shadow=False)
        label(c, suit, 0, w * 0.22, w * 0.62, col, "DejaVu Sans", shadow=False)
    c.restore()


def _chipstack(c, x, y, r, n, col):
    for k in range(n):
        yy = y - k * r * 0.22
        src(c, "#000000", 0.35); c.save(); c.translate(x, yy + r * 0.05); c.scale(1, 0.35); c.arc(0, 0, r, 0, 6.3); c.restore(); c.fill()
        src(c, col); c.save(); c.translate(x, yy); c.scale(1, 0.35); c.arc(0, 0, r, 0, 6.3); c.restore(); c.fill()
        src(c, "#FFFFFF", 0.8); c.set_line_width(r * 0.12); c.save(); c.translate(x, yy); c.scale(1, 0.35)
        c.set_dash([r * 0.3, r * 0.3]); c.arc(0, 0, r * 0.94, 0, 6.3); c.restore(); c.stroke(); c.set_dash([])


def pr_pokertable(c, x, y, s, t, o):
    """Oval green-felt poker table seen from the front and slightly above, with a wooden rail, chip stacks and five
    community cards; y = level of the felt centre. Use "front": true to put it in front of seated figures.
    o.cards: list of five «A♠»-style strings (default A♠ K♥ 7♣ 7♦ 2♠); o.hide: number of cards still face down;
    o.xray: a cyan scan band sweeps under the felt and shows glowing card outlines and a hidden sensor;
    o.cam: a blinking red hidden-camera dot in the chip tray; o.pot: big pile of chips in the middle."""
    c.save(); c.translate(x, y); c.scale(s, s)
    src(c, "#000000", 0.45); c.save(); c.translate(0, 230); c.scale(1, 0.18); c.arc(0, 0, 560, 0, 6.3); c.restore(); c.fill()
    src(c, "#1A0F0A"); c.rectangle(-330, 60, 40, 200); c.fill(); c.rectangle(290, 60, 40, 200); c.fill()   # legs
    src(c, "#3A2418"); c.save(); c.scale(1, 0.34); c.arc(0, 0, 560, 0, 6.3); c.restore(); c.fill()           # rail
    src(c, "#2A180F"); c.save(); c.translate(0, 34); c.scale(1, 0.34); c.arc(0, 0, 560, 0, math.pi); c.restore(); c.fill()
    src(c, "#3A2418"); c.save(); c.scale(1, 0.34); c.arc(0, 0, 560, 0, math.pi); c.restore(); c.fill()
    src(c, "#0F6B3E"); c.save(); c.scale(1, 0.34); c.arc(0, 0, 500, 0, 6.3); c.restore(); c.fill()           # felt
    g = cairo.RadialGradient(0, -20, 0, 0, -20, 480)
    g.add_color_stop_rgba(0, *rgb("#3FBF7A", 0.45)); g.add_color_stop_rgba(1, *rgb("#3FBF7A", 0.0))
    c.save(); c.scale(1, 0.34); c.set_source(g); c.arc(0, 0, 500, 0, 6.3); c.restore(); c.fill()
    c.set_line_width(4); src(c, "#E8D9A0", 0.5); c.save(); c.scale(1, 0.34); c.arc(0, 0, 380, 0, 6.3); c.restore(); c.stroke()
    cards = o.get("cards") or ["A♠", "K♥", "7♣", "7♦", "2♠"]
    hide = int(o.get("hide", 0))
    if o.get("xray"):
        ph = (t * 0.6) % 1
        bx = -500 + ph * 1000
        c.save(); c.scale(1, 0.34); c.arc(0, 0, 500, 0, 6.3); c.restore(); c.clip()
        src(c, "#0A2A3A", 0.75); c.rectangle(-520, -200, 1040, 400); c.fill()
        c.set_line_width(3); src(c, "#5FE3FF", 0.5)
        for gx in range(-480, 500, 60):
            c.move_to(gx, -200); c.line_to(gx, 200); c.stroke()
        src(c, "#5FE3FF", 0.25); c.rectangle(bx - 60, -200, 120, 400); c.fill()
        src(c, "#5FE3FF"); c.rectangle(bx - 3, -200, 6, 400); c.fill()
        src(c, "#9BF0FF", 0.9); rrect(c, -60, 70, 120, 40, 8); c.fill()            # hidden sensor
        glow(c, 0, 90, 90, "#5FE3FF", 0.6 * (0.5 + 0.5 * math.sin(t * 8)))
        c.reset_clip()
    for i, cd in enumerate(cards[:5]):
        rank, suit = cd[:-1], cd[-1]
        _pcard(c, -210 + i * 105, -40, 88, rank, suit, back=(i >= 5 - hide), t=t)
        if o.get("xray"):
            c.set_line_width(4); src(c, "#5FE3FF", 0.9); rrect(c, -210 + i * 105 - 44, -40 - 62, 88, 124, 8); c.stroke()
    _chipstack(c, -380, 40, 34, 6, C["red"]); _chipstack(c, -320, 70, 34, 4, "#1D1D1D"); _chipstack(c, 360, 50, 34, 7, "#2E5FB8")
    _chipstack(c, 410, 80, 34, 3, C["yel"])
    if o.get("pot"):
        for k, (px, py, col, n) in enumerate(((-70, 70, C["red"], 5), (0, 85, "#1D1D1D", 7), (70, 70, C["yel"], 6), (-30, 110, "#2E5FB8", 4), (40, 112, C["red"], 3))):
            _chipstack(c, px, py, 30, n, col)
        glow(c, 0, 80, 200, C["yel"], 0.2)
    if o.get("cam"):
        src(c, "#111111"); rrect(c, -110, 50, 220, 50, 8); c.fill()                   # chip tray at the dealer
        for k in range(6):
            src(c, (C["red"], "#1D1D1D", C["yel"])[k % 3]); c.rectangle(-100 + k * 28, 57, 22, 36); c.fill()
        on = (t * 2) % 1 < 0.5
        src(c, "#2A2E38"); c.arc(84, 75, 18, 0, 6.3); c.fill()
        glow(c, 84, 75, 80 if on else 30, C["red"], 0.95 if on else 0.4)
        src(c, C["red"]); c.arc(84, 75, 9, 0, 6.3); c.fill()
    c.restore()


def pr_shuffler(c, x, y, s, t, o):
    """Automatic card-shuffling machine: black box with a chrome lid, a card slot where a deck slides in, a green status
    LED; y = bottom. o.spy: a small red LED blinks and radio waves fly up-right out of it (the machine secretly reports
    the order of the cards); o.xray: the casing turns see-through and shows a hidden circuit board with a camera eye;
    o.text: label on the front (default «AUTO SHUFFLE»)."""
    c.save(); c.translate(x, y); c.scale(s, s)
    src(c, "#000000", 0.4); c.save(); c.scale(1, 0.12); c.arc(0, 0, 300, 0, 6.3); c.restore(); c.fill()
    src(c, "#15171D"); rrect(c, -260, -300, 520, 300, 30); c.fill()
    src(c, "#2A2E38"); rrect(c, -260, -300, 520, 70, 30); c.fill()
    src(c, "#9BA4B2"); rrect(c, -230, -330, 460, 50, 20); c.fill()
    src(c, "#C9CFD8"); rrect(c, -230, -330, 460, 18, 10); c.fill()
    src(c, "#05060A"); rrect(c, -120, -318, 240, 22, 6); c.fill()                       # slot
    k = (t * 0.7) % 1                                                                    # deck sliding in
    for i in range(6):
        src(c, "#F3EEE2" if i % 2 else "#E6DFCF"); rrect(c, -100, -330 - 90 * (1 - k) - i * 4, 200, 14, 3); c.fill()
    src(c, "#A3262A"); rrect(c, -100, -334 - 90 * (1 - k) - 24, 200, 12, 3); c.fill()
    label(c, o.get("text", "AUTO SHUFFLE"), 0, -130, 40, "#C9CFD8", HEADF, shadow=False)
    src(c, "#39FF8C"); c.arc(-200, -60, 10, 0, 6.3); c.fill(); glow(c, -200, -60, 30, "#39FF8C", 0.6)
    if o.get("xray"):
        src(c, "#0A2A3A", 0.85); rrect(c, -240, -280, 480, 260, 24); c.fill()
        src(c, "#1F6B3A"); rrect(c, -170, -240, 340, 170, 10); c.fill()
        c.set_line_width(4); src(c, C["yel"], 0.8)
        for i in range(6):
            c.move_to(-150, -220 + i * 26); c.line_to(-40, -220 + i * 26); c.line_to(-20, -200 + i * 20); c.stroke()
        src(c, "#111111"); c.arc(90, -160, 46, 0, 6.3); c.fill()
        src(c, "#3A5FA8"); c.arc(90, -160, 28, 0, 6.3); c.fill(); src(c, "#FFFFFF", 0.8); c.arc(80, -170, 8, 0, 6.3); c.fill()
        glow(c, 90, -160, 120, "#5FE3FF", 0.35 + 0.2 * math.sin(t * 6))
        c.set_line_width(5); src(c, "#5FE3FF", 0.9); rrect(c, -240, -280, 480, 260, 24); c.stroke()
    if o.get("spy") or o.get("xray"):
        on = (t * 3) % 1 < 0.5
        src(c, C["red"] if on else "#5A1010"); c.arc(200, -60, 10, 0, 6.3); c.fill()
        if on:
            glow(c, 200, -60, 40, C["red"], 0.8)
        for i in range(3):
            ph = (t * 1.2 + i / 3) % 1
            c.set_line_width(10 * (1 - ph) + 2); src(c, C["red"], 0.9 * (1 - ph))
            c.arc(230, -340, 60 + ph * 260, math.radians(-80), math.radians(10)); c.stroke()
    c.restore()


def pr_pcards(c, x, y, s, t, o):
    """Fan of big playing cards held up; y = centre. o.cards: list of «A♠»-style strings (default A♠ A♥);
    o.back: show the backs; o.marked: backs carry glowing hidden marks (rank+suit), as seen through special lenses."""
    cards = o.get("cards") or ["A♠", "A♥"]
    n = len(cards)
    c.save(); c.translate(x, y); c.scale(s, s)
    for i, cd in enumerate(cards):
        rot = (i - (n - 1) / 2) * 12
        dx = (i - (n - 1) / 2) * 120
        _pcard(c, dx, abs(i - (n - 1) / 2) * 18, 220, cd[:-1], cd[-1], back=bool(o.get("back") or o.get("marked")),
               mark=bool(o.get("marked")), t=t + i * 0.3, rot=rot)
    c.restore()


def pr_chips(c, x, y, s, t, o):
    """Stacks of poker chips; y = bottom. o.n: number of stacks (default 5); o.glow: warm money glow."""
    c.save(); c.translate(x, y); c.scale(s, s)
    n = int(o.get("n", 5))
    cols = (C["red"], "#1D1D1D", C["yel"], "#2E5FB8", "#F3EEE2")
    if o.get("glow"):
        glow(c, 0, -80, 380, C["yel"], 0.3)
    for i in range(n):
        dx = (i - (n - 1) / 2) * 95
        _chipstack(c, dx, -(i % 2) * 20, 44, 6 + (i * 3) % 7, cols[i % 5])
    c.restore()


def pr_eye(c, x, y, s, t, o):
    """Stylised close-up of an eye (no face) behind a glowing contact lens that sees hidden marks; y = centre.
    o.lens: show the green glowing lens ring and a scanning shimmer."""
    c.save(); c.translate(x, y); c.scale(s, s)
    src(c, "#2A1E22"); c.save(); c.scale(1, 0.55); c.arc(0, 0, 300, 0, 6.3); c.restore(); c.fill()
    src(c, "#F3EEE2"); c.move_to(-260, 0); c.curve_to(-120, -150, 120, -150, 260, 0); c.curve_to(120, 150, -120, 150, -260, 0)
    c.close_path(); c.fill()
    c.save(); c.move_to(-260, 0); c.curve_to(-120, -150, 120, -150, 260, 0); c.curve_to(120, 150, -120, 150, -260, 0); c.clip()
    dx = 30 * math.sin(t * 1.3)
    src(c, "#3A5F7A"); c.arc(dx, 0, 100, 0, 6.3); c.fill()
    src(c, "#0A0F1A"); c.arc(dx, 0, 44, 0, 6.3); c.fill()
    src(c, "#FFFFFF", 0.85); c.arc(dx - 30, -30, 16, 0, 6.3); c.fill()
    if o.get("lens"):
        a = 0.6 + 0.4 * math.sin(t * 5)
        c.set_line_width(14); src(c, "#39FF8C", 0.8 * a); c.arc(dx, 0, 112, 0, 6.3); c.stroke()
        glow(c, dx, 0, 180, "#39FF8C", 0.35 * a)
        ph = (t * 0.8) % 1
        src(c, "#7CFFB4", 0.35); c.rectangle(-260 + ph * 520, -150, 30, 300); c.fill()
    c.restore()
    c.set_line_width(10); src(c, "#0A0607")
    c.move_to(-260, 0); c.curve_to(-120, -150, 120, -150, 260, 0); c.stroke()
    for k in range(7):                                                                   # lashes
        a = math.pi * (0.15 + k * 0.7 / 6)
        bx, by = -math.cos(a) * 200, -95 - math.sin(a) * 15
        c.move_to(bx, by); c.line_to(bx * 1.15, by - 50); c.stroke()
    c.restore()


def pr_ball(c, x, y, s, t, o):
    """Orange basketball with seams, slowly spinning; y = centre. o.bounce: bounces up and down."""
    yy = y - (abs(math.sin(t * 4)) * 120 * s if o.get("bounce") else 0)
    c.save(); c.translate(x, yy); c.scale(s, s)
    src(c, "#000000", 0.3); c.save(); c.translate(0, 170 + (y - yy) / max(s, 0.01)); c.scale(1, 0.15); c.arc(0, 0, 130, 0, 6.3); c.restore(); c.fill()
    c.rotate(t * 0.8)
    src(c, "#E0772A"); c.arc(0, 0, 150, 0, 6.3); c.fill()
    g = cairo.RadialGradient(-50, -50, 10, 0, 0, 160)
    g.add_color_stop_rgba(0, 1, 1, 1, 0.25); g.add_color_stop_rgba(1, 0, 0, 0, 0.35)
    c.set_source(g); c.arc(0, 0, 150, 0, 6.3); c.fill()
    c.set_line_width(9); src(c, "#2A1408")
    c.move_to(-150, 0); c.line_to(150, 0); c.stroke(); c.move_to(0, -150); c.line_to(0, 150); c.stroke()
    c.arc(-210, 0, 150, -0.78, 0.78); c.stroke(); c.arc(210, 0, 150, math.pi - 0.78, math.pi + 0.78); c.stroke()
    c.restore()


def pr_gavel(c, x, y, s, t, o):
    """Judge's gavel on a round sound block; y = bottom of the block. o.hit: the gavel strikes repeatedly."""
    c.save(); c.translate(x, y); c.scale(s, s)
    src(c, "#000000", 0.4); c.save(); c.scale(1, 0.15); c.arc(0, 0, 220, 0, 6.3); c.restore(); c.fill()
    src(c, "#3A2418"); c.save(); c.translate(0, -40); c.scale(1, 0.3); c.arc(0, 0, 170, 0, 6.3); c.restore(); c.fill()
    src(c, "#2A180F"); c.rectangle(-170, -40, 340, 40); c.fill()
    src(c, "#5A3A24"); c.save(); c.translate(0, -40); c.scale(1, 0.3); c.arc(0, 0, 150, 0, 6.3); c.restore(); c.fill()
    ang = -35
    if o.get("hit"):
        ph = (t * 1.4) % 1
        ang = -35 + 30 * (math.sin(ph * math.pi) if ph < 0.8 else 0)
    c.save(); c.translate(260, -60); c.rotate(math.radians(ang))
    src(c, "#6A4428"); rrect(c, -330, -16, 300, 32, 12); c.fill()
    src(c, "#7A5030"); rrect(c, -420, -60, 120, 120, 18); c.fill()
    src(c, C["yel"], 0.8); c.rectangle(-400, -60, 14, 120); c.fill(); c.rectangle(-334, -60, 14, 120); c.fill()
    c.restore()
    c.restore()


BGS.update(pokerroom=bg_pokerroom)
GROUND.update(pokerroom=1660)
PROPS.update(pokertable=pr_pokertable, shuffler=pr_shuffler, pcards=pr_pcards, chips=pr_chips, eye=pr_eye, ball=pr_ball,
             gavel=pr_gavel)


# ---- 2026-12-28 y17: toy store / toy brick box / pasta / refund receipt ----
BRICK_COLS = ("#D93A2B", "#F2C230", "#2F6FD1", "#3AA655", "#F28A2E", "#EDEDED")


def _brick(c, x, y, w, h, col, studs=2):
    """Generic toy building brick seen from the side (with studs on top); x, y = top-left."""
    src(c, col); rrect(c, x, y, w, h, 5); c.fill()
    src(c, "#000000", 0.18); c.rectangle(x, y + h * 0.72, w, h * 0.28); c.fill()
    sw = w / studs
    for k in range(studs):
        sx = x + sw * k + sw * 0.18
        src(c, col); rrect(c, sx, y - h * 0.22, sw * 0.64, h * 0.26, 3); c.fill()
        src(c, "#FFFFFF", 0.25); c.rectangle(sx + 3, y - h * 0.2, sw * 0.14, h * 0.2); c.fill()


def _pasta(c, x, y, sz, ang):
    """One fusilli-like pasta piece."""
    c.save(); c.translate(x, y); c.rotate(ang)
    src(c, "#E9C46A"); rrect(c, -sz * 0.9, -sz * 0.28, sz * 1.8, sz * 0.56, sz * 0.25); c.fill()
    src(c, "#C99A3A"); c.set_line_width(max(2, sz * 0.09))
    for k in range(-2, 3):
        c.move_to(k * sz * 0.34 - sz * 0.12, -sz * 0.26); c.line_to(k * sz * 0.34 + sz * 0.12, sz * 0.26); c.stroke()
    c.restore()


def bg_store(ctx, t, cam, sc):
    """Big-box store toy aisle at night-time lighting: shelves full of colourful boxes on both sides, ceiling lights,
    a red sign band (sc 'sign', default «ИГРУШКИ»)."""
    rnd = random.Random(sc.get("seed", 5))
    with Layer(ctx, cam, 0.3) as c:
        src(c, "#121A2C"); c.rectangle(-400, -400, W + 800, H + 800); c.fill()
        for k in range(4):
            lx = 140 + k * 270
            src(c, "#E8F0FF", 0.85); c.rectangle(lx - 90, 120, 180, 16); c.fill()
            glow(c, lx, 140, 260, "#CFE0FF", 0.14)
        src(c, "#B3261E"); c.rectangle(-400, 230, W + 800, 110); c.fill()
        label(c, sc.get("sign", "ИГРУШКИ"), W / 2, 312, 78, "#FFFFFF", HEADF)
    with Layer(ctx, cam, 0.55) as c:
        for side in (0, 1):
            x0 = -60 if side == 0 else W - 360
            src(c, "#2A3247"); c.rectangle(x0, 380, 420, 1300); c.fill()
            for row in range(6):
                sy = 420 + row * 210
                src(c, "#59627A"); c.rectangle(x0, sy + 180, 420, 16); c.fill()
                bx = x0 + 10
                while bx < x0 + 400:
                    bw = rnd.choice((70, 90, 110, 130)); bh = rnd.choice((110, 140, 170))
                    col = rnd.choice(BRICK_COLS[:5] + ("#7A4FD1", "#1FA3A3"))
                    src(c, col); c.rectangle(bx, sy + 180 - bh, bw - 6, bh); c.fill()
                    src(c, "#FFFFFF", 0.35); c.rectangle(bx + 8, sy + 180 - bh + 12, bw - 22, 14); c.fill()
                    bx += bw
        src(c, "#1A2134"); c.move_to(360, 1680); c.line_to(W - 360, 1680); c.line_to(W / 2 + 60, 700); c.line_to(W / 2 - 60, 700); c.close_path(); c.fill()
    with Layer(ctx, cam, 0.9) as c:
        src(c, "#0B101C"); c.rectangle(-400, 1660, W + 800, 600); c.fill()
        src(c, "#FFFFFF", 0.05); c.rectangle(-400, 1660, W + 800, 6); c.fill()


def pr_toybox(c, x, y, s, t, o):
    """Big toy brick-set box (generic, no brand) with a picture of a brick tower on the front; y = bottom.
    o.text: big title on the box (default «КОНСТРУКТОР»); o.price: price tag (e.g. «$500»); o.open: lid tilts up and the
    contents show — o.fill = "bricks" (default) or "pasta"; o.n: several boxes in a row; o.tape: «ВОЗВРАТ» sticker."""
    n = int(o.get("n", 1))
    for i in range(n):
        dx = (i - (n - 1) / 2) * 470 * s
        c.save(); c.translate(x + dx, y); c.scale(s, s)
        glow(c, 0, -230, 380, C["warm"], 0.14)
        src(c, "#000000", 0.4); c.save(); c.scale(1, 0.12); c.arc(0, 0, 260, 0, 6.3); c.restore(); c.fill()
        src(c, "#1F5FBF"); c.rectangle(-210, -420, 420, 420); c.fill()
        src(c, "#174A96"); c.rectangle(-210, -420, 420, 40); c.fill()
        src(c, "#F2C230"); c.rectangle(-210, -380, 420, 70); c.fill()
        label(c, o.get("text", "КОНСТРУКТОР"), 0, -330, 44, "#1F2A44", HEADF, shadow=False)
        # picture: a little brick tower
        src(c, "#7FB2F0"); c.rectangle(-170, -290, 340, 250); c.fill()
        cols = BRICK_COLS
        for r in range(4):
            for k in range(3 - (r % 2)):
                bx = -120 + k * 80 + (r % 2) * 40
                _brick(c, bx, -90 - r * 48, 76, 40, cols[(r * 3 + k) % len(cols)])
        if o.get("price"):
            src(c, "#FFFFFF"); c.save(); c.translate(150, -60); c.rotate(-0.25); rrect(c, -70, -32, 140, 64, 10); c.fill()
            label(c, o["price"], 0, 16, 40, C["red"], HEADF, shadow=False); c.restore()
        if o.get("open"):
            k = sm((t - 0.2) / 0.5) if t >= 0 else 1
            # interior
            src(c, "#0E1626"); c.move_to(-210, -420); c.line_to(210, -420); c.line_to(170, -480); c.line_to(-170, -480); c.close_path(); c.fill()
            rnd = random.Random(7 + i)
            if o.get("fill", "bricks") == "pasta":
                for j in range(26):
                    _pasta(c, rnd.uniform(-170, 170), -440 - rnd.uniform(0, 40) - 30 * k, rnd.uniform(26, 34), rnd.uniform(-1.4, 1.4))
            else:
                for j in range(12):
                    _brick(c, rnd.uniform(-180, 120), -470 - rnd.uniform(0, 50) - 30 * k, 60, 32, rnd.choice(cols))
            # open flaps
            src(c, "#2A6FD6"); c.move_to(-210, -420); c.line_to(-280, -520 * k - 420 * (1 - k) + 0); c.line_to(-230, -530 * k - 420 * (1 - k)); c.line_to(-150, -420); c.close_path(); c.fill()
            c.move_to(210, -420); c.line_to(280, -520 * k - 420 * (1 - k)); c.line_to(230, -530 * k - 420 * (1 - k)); c.line_to(150, -420); c.close_path(); c.fill()
        if o.get("tape"):
            c.save(); c.rotate(-0.18)
            src(c, C["red"]); c.rectangle(-240, -250, 480, 80); c.fill()
            label(c, o["tape"], 0, -190, 50, "#FFFFFF", HEADF, shadow=False); c.restore()
        c.restore()


def pr_pastabag(c, x, y, s, t, o):
    """Clear plastic bag of dry spiral pasta with a plain label (o.text, default «ПАСТА»); y = bottom."""
    c.save(); c.translate(x, y); c.rotate(0.05 * math.sin(t * 2)); c.scale(s, s)
    glow(c, 0, -200, 300, C["yel"], 0.14)
    src(c, "#DCE6F0", 0.35); c.move_to(-170, 0); c.line_to(170, 0); c.line_to(150, -400); c.line_to(-150, -400); c.close_path(); c.fill()
    rnd = random.Random(3)
    for j in range(40):
        _pasta(c, rnd.uniform(-130, 130), rnd.uniform(-330, -25), rnd.uniform(24, 30), rnd.uniform(-1.5, 1.5))
    src(c, "#DCE6F0", 0.6); c.rectangle(-150, -430, 300, 40); c.fill()
    src(c, "#FFFFFF"); rrect(c, -110, -230, 220, 90, 10); c.fill()
    label(c, o.get("text", "ПАСТА"), 0, -170, 42, "#2B3A5A", HEADF, shadow=False)
    c.restore()


def pr_receipt(c, x, y, s, t, o):
    """Long paper store receipt with dotted lines; o.text = headline (default «ВОЗВРАТ»), o.sum = total line
    (e.g. «+$499,99»); y = centre."""
    c.save(); c.translate(x, y); c.rotate(o.get("r", 0.06)); c.scale(s, s)
    glow(c, 0, 0, 340, C["warm"], 0.15)
    src(c, "#F4F1E8"); c.move_to(-160, -320)
    for k in range(9):
        c.line_to(-160 + k * 40 + 20, -335); c.line_to(-160 + (k + 1) * 40, -320)
    c.line_to(160, 320)
    for k in range(9):
        c.line_to(160 - k * 40 - 20, 335); c.line_to(160 - (k + 1) * 40, 320)
    c.close_path(); c.fill()
    label(c, o.get("text", "ВОЗВРАТ"), 0, -240, 52, "#1F2A44", HEADF, shadow=False)
    src(c, "#8A8F9C")
    for k in range(6):
        c.rectangle(-120, -170 + k * 50, 160 - (k % 3) * 30, 10); c.fill()
        c.rectangle(70, -170 + k * 50, 50, 10); c.fill()
    src(c, "#1F2A44"); c.rectangle(-130, 150, 260, 4); c.fill()
    label(c, o.get("sum", "+$499"), 0, 240, 64, "#2E8B57", HEADF, shadow=False)
    c.restore()


BGS.update(store=bg_store)
GROUND.update(store=1660)
PROPS.update(toybox=pr_toybox, pastabag=pr_pastabag, receipt=pr_receipt)


# ---- 2026-12-28 y19: e-scooter with rider, diamond necklace on a velvet bust ----
def pr_escooter(c, x, y, s, t, o):
    """Electric kick scooter seen from the side, y = ground; o.rider: faceless standing rider silhouette in a jacket and
    cap; o.dir: 1|-1; o.rim: rim-light colour key (warm|cool|red); motion via `move`."""
    d = o.get("dir", 1)
    c.save(); c.translate(x, y); c.scale(s * d, s)
    src(c, "#000000", 0.4); c.save(); c.scale(1, 0.1); c.arc(0, 0, 230, 0, 6.3); c.restore(); c.fill()
    for wx in (-150, 150):
        src(c, "#05070C"); c.arc(wx, -45, 45, 0, 6.3); c.fill()
        src(c, "#3A4766"); c.arc(wx, -45, 16, 0, 6.3); c.fill()
    src(c, "#1B2235"); rrect(c, -170, -82, 300, 26, 10); c.fill()                       # deck
    c.set_line_width(16); src(c, "#252E46"); c.move_to(150, -45); c.line_to(120, -330); c.stroke()  # stem
    c.move_to(80, -330); c.line_to(170, -330); c.stroke()                              # handlebar
    src(c, "#9FD8FF"); c.arc(132, -300, 8, 0, 6.3); c.fill()
    glow(c, 140, -300, 60, "#9FD8FF", 0.35)
    if o.get("rider"):
        rim = C.get(o.get("rim", "cool"), C["cool"])
        lean = 0.12
        c.save(); c.translate(-20, -82); c.rotate(lean)
        src(c, rim, 0.9)
        rrect(c, -48, -330, 96, 210, 30); c.fill()
        src(c, C["sil"])
        rrect(c, -42, -324, 84, 200, 26); c.fill()                                     # torso
        rrect(c, -34, -130, 28, 130, 10); c.fill(); rrect(c, 6, -130, 28, 130, 10); c.fill()   # legs
        c.arc(0, -378, 46, 0, 6.3); c.fill()                                            # head
        rrect(c, -50, -430, 100, 30, 10); c.fill(); rrect(c, 0, -418, 80, 14, 6); c.fill()   # cap + visor
        c.set_line_width(24); c.move_to(20, -300); c.line_to(140, -250); c.stroke()     # arm to bar
        c.restore()
    c.restore()


def pr_necklace(c, x, y, s, t, o):
    """Dark velvet display bust with a sparkling diamond necklace and a big yellow centre stone; y = bottom.
    o.missing: the necklace is gone (only a faint outline); o.text: tag under it."""
    c.save(); c.translate(x, y); c.scale(s, s)
    glow(c, 0, -260, 380, C["warm"], 0.2)
    src(c, "#6A2848"); c.move_to(-210, 0); c.curve_to(-210, -150, -120, -200, -70, -240); c.line_to(-70, -420)
    c.curve_to(-70, -470, 70, -470, 70, -420); c.line_to(70, -240); c.curve_to(120, -200, 210, -150, 210, 0); c.close_path(); c.fill()
    src(c, "#3A1426"); c.rectangle(-240, -10, 480, 30); c.fill()
    if o.get("missing"):
        c.set_line_width(3); c.set_dash([10, 10]); src(c, "#FFFFFF", 0.35)
        c.arc(0, -300, 120, 0.25 * math.pi, 0.75 * math.pi); c.stroke(); c.set_dash([])
    else:
        for k in range(15):
            a = 0.2 * math.pi + k * (0.6 * math.pi / 14)
            gx, gy = 120 * math.cos(a), -300 + 120 * math.sin(a)
            tw_ = 0.5 + 0.5 * math.sin(t * 6 + k)
            src(c, "#EAF4FF"); c.arc(gx, gy, 11, 0, 6.3); c.fill()
            glow(c, gx, gy, 26, "#FFFFFF", 0.35 * tw_)
        src(c, "#F5C842"); c.move_to(0, -150); c.line_to(-30, -185); c.line_to(0, -215); c.line_to(30, -185); c.close_path(); c.fill()
        glow(c, 0, -185, 90, "#F5C842", 0.4 + 0.2 * math.sin(t * 4))
        src(c, "#FFF3B0"); c.move_to(0, -205); c.line_to(-12, -185); c.line_to(0, -170); c.close_path(); c.fill()
    if o.get("text"):
        src(c, C["paper"]); rrect(c, -130, 40, 260, 60, 8); c.fill()
        label(c, o["text"], 0, 82, 30, "#1F2A44", HEADF, shadow=False)
    c.restore()


PROPS.update(escooter=pr_escooter, necklace=pr_necklace)


# ---- 2026-12-28 y21: colour printer pushing out banknote sheets, a single banknote ----
def _note(c, w, h, col="#E9B35A", text="50 000"):
    src(c, col); rrect(c, -w / 2, -h / 2, w, h, 6); c.fill()
    src(c, "#000000", 0.18); c.set_line_width(4); rrect(c, -w / 2 + 8, -h / 2 + 8, w - 16, h - 16, 4); c.stroke()
    src(c, "#FFFFFF", 0.35); c.arc(-w * 0.26, 0, h * 0.28, 0, 6.3); c.fill()
    label(c, text, w * 0.12, h * 0.14, h * 0.34, "#5A3A10", HEADF, shadow=False)


def pr_printer(c, x, y, s, t, o):
    """Office colour printer on a desk pushing out sheets of orange banknotes; y = bottom (desk top).
    o.text: banknote value text (default «50 000»)."""
    c.save(); c.translate(x, y); c.scale(s, s)
    glow(c, 0, -200, 380, C["warm"], 0.16)
    src(c, "#000000", 0.4); c.save(); c.scale(1, 0.1); c.arc(0, 0, 320, 0, 6.3); c.restore(); c.fill()
    src(c, "#D6DAE2"); rrect(c, -260, -230, 520, 230, 24); c.fill()
    src(c, "#B5BAC6"); c.rectangle(-260, -120, 520, 18); c.fill()
    src(c, "#2A3045"); c.rectangle(-200, -150, 400, 22); c.fill()                       # output slot
    for k, col in enumerate(("#29C4E8", "#E83D8F", "#F2D230", "#222222")):
        src(c, col); c.arc(150 + k * 24, -190, 8, 0, 6.3); c.fill()
    src(c, "#5BE37A"); c.arc(-210, -190, 9, 0, 6.3); c.fill()
    # sheet coming out
    ph = (t * 0.7) % 1
    c.save(); c.translate(0, -140 + 150 * ph)
    src(c, "#F4EFE3"); c.rectangle(-170, 0, 340, 170); c.fill()
    for r in range(2):
        for k in range(2):
            c.save(); c.translate(-80 + k * 160, 45 + r * 80); _note(c, 150, 70, text=o.get("text", "50 000")); c.restore()
    c.restore()
    src(c, "#C4C8D2"); c.rectangle(-220, -160, 440, 20); c.fill()
    # stack on the desk
    for j in range(5):
        c.save(); c.translate(330, -20 - j * 14); _note(c, 220, 100, text=o.get("text", "50 000")); c.restore()
    c.restore()


def pr_banknote(c, x, y, s, t, o):
    """One big orange banknote (generic, no real design), o.text value (default «50 000»), o.fake: a red «FAKE» band
    and smudged colours; y = centre."""
    c.save(); c.translate(x, y); c.rotate(math.radians(o.get("r", -6)) + 0.03 * math.sin(t * 2)); c.scale(s, s)
    glow(c, 0, 0, 380, C["yel"], 0.18)
    _note(c, 640, 300, "#C9B08A" if o.get("fake") else "#E9B35A", o.get("text", "50 000"))
    if o.get("fake"):
        src(c, "#6B5A40", 0.35)
        for k in range(6):
            c.arc(-250 + k * 100, -60 + 40 * math.sin(k), 40, 0, 6.3); c.fill()
    c.restore()


PROPS.update(printer=pr_printer, banknote=pr_banknote)


# ---- 2026-12-28 crime21: fake embassy — waving flag, diplomatic number plate, brass nameplate, doctored photo ----
def pr_flag(c, x, y, s, t, o):
    """Flagpole with a waving flag; y = bottom of the pole. o.cols: list of 2–3 stripe colours (invented flag, default
    blue/white/blue with a star), o.h: pole height in px at s=1 (default 700)."""
    c.save(); c.translate(x, y); c.scale(s, s)
    H = o.get("h", 700)
    src(c, "#C9D0DC"); c.rectangle(-7, -H, 14, H); c.fill()
    src(c, C["yel"]); c.arc(0, -H - 8, 14, 0, 6.3); c.fill()
    cols = o.get("cols", ["#2E5BD8", "#F3EEE2", "#2E5BD8"])
    fw, fh = 330, 210
    n = len(cols)
    for k, col in enumerate(cols):
        src(c, col)
        y0 = -H + 10 + k * fh / n
        c.move_to(7, y0)
        steps = 14
        for i in range(steps + 1):
            u = i / steps
            c.line_to(7 + u * fw, y0 + 16 * u * math.sin(u * 5 - t * 5))
        for i in range(steps, -1, -1):
            u = i / steps
            c.line_to(7 + u * fw, y0 + fh / n + 16 * u * math.sin(u * 5 - t * 5) + 0.5)
        c.close_path(); c.fill()
    src(c, C["yel"]); u = 0.3
    sx, sy = 7 + u * fw, -H + 10 + fh / 2 + 16 * u * math.sin(u * 5 - t * 5)
    c.move_to(sx, sy - 34)
    for i in range(1, 10):
        a = -math.pi / 2 + i * math.pi / 5
        r = 34 if i % 2 == 0 else 14
        c.line_to(sx + r * math.cos(a), sy + r * math.sin(a))
    c.close_path(); c.fill()
    c.restore()


def pr_dplate(c, x, y, s, t, o):
    """Big blue diplomatic number plate with white letters (o.text, default «CD 31 001»), o.fake: a red diagonal
    «ФАЛЬШИВКА» band; y = centre."""
    c.save(); c.translate(x, y); c.rotate(math.radians(o.get("r", -4)) + 0.02 * math.sin(t * 2)); c.scale(s, s)
    glow(c, 0, 0, 420, "#2E6BFF", 0.2)
    src(c, "#000000", 0.4); rrect(c, -330, -95, 670, 210, 22); c.fill()
    src(c, "#F3EEE2"); rrect(c, -340, -110, 680, 220, 22); c.fill()
    src(c, "#1F49B8"); rrect(c, -326, -96, 652, 192, 16); c.fill()
    label(c, o.get("text", "CD 31 001"), 0, 40, 112, "#FFFFFF", HEADF, shadow=False)
    if o.get("fake"):
        c.save(); c.rotate(-0.22)
        src(c, C["red"], 0.9); c.rectangle(-380, -36, 760, 72); c.fill()
        label(c, "ФАЛЬШИВКА", 0, 22, 54, "#FFFFFF", HEADF, shadow=False)
        c.restore()
    c.restore()


def pr_plaque(c, x, y, s, t, o):
    """Polished brass nameplate on a wall; o.text: lines split by «|» (first line large); y = centre."""
    c.save(); c.translate(x, y); c.scale(s, s)
    glow(c, 0, 0, 480, C["warm"], 0.22)
    src(c, "#000000", 0.45); rrect(c, -350, -170, 712, 352, 20); c.fill()
    g = cairo.LinearGradient(-360, -180, 360, 180)
    g.add_color_stop_rgb(0, *hexc("#F7D27A")[:3]); g.add_color_stop_rgb(0.5, *hexc("#B8862E")[:3]); g.add_color_stop_rgb(1, *hexc("#E8BE5E")[:3])
    c.set_source(g); rrect(c, -360, -180, 720, 360, 20); c.fill()
    src(c, "#5A3E10", 0.8); c.set_line_width(6); rrect(c, -336, -156, 672, 312, 12); c.stroke()
    for sx, sy in ((-320, -140), (320, -140), (-320, 140), (320, 140)):
        src(c, "#6B4A14"); c.arc(sx, sy, 9, 0, 6.3); c.fill()
    # shine sweep
    ph = (t * 0.5) % 1.6
    c.save(); rrect(c, -360, -180, 720, 360, 20); c.clip()
    src(c, "#FFFFFF", 0.25); c.move_to(-500 + ph * 800, -200); c.line_to(-430 + ph * 800, -200); c.line_to(-530 + ph * 800, 200); c.line_to(-600 + ph * 800, 200); c.close_path(); c.fill()
    c.restore()
    lines = o.get("text", "ЕГО ПРЕВОСХОДИТЕЛЬСТВО|ПОСОЛ").split("|")
    yy = -70 + (3 - len(lines)) * 35
    for i, ln in enumerate(lines):
        sz = min(54 if i == 0 else 40, 740 / max(1, len(ln)))
        label(c, ln, 0, yy + 18, sz, "#3A2608", HEADF, shadow=False)
        yy += 82
    c.restore()


def pr_dphoto(c, x, y, s, t, o):
    """Framed 'official' photo: two faceless men in suits shaking hands in front of flags; o.fake: the photo splits
    along a jagged seam after 0.4 s (a doctored montage); o.text: caption; y = centre."""
    c.save(); c.translate(x, y); c.rotate(math.radians(o.get("r", 3))); c.scale(s, s)
    src(c, "#000000", 0.4); c.rectangle(-300, -230, 610, 480); c.fill()
    src(c, "#3A2A1C"); c.rectangle(-310, -240, 620, 480); c.fill()
    src(c, "#EFE7D6"); c.rectangle(-285, -215, 570, 430); c.fill()
    split = 26 * sm(p(t, 0.4, 0.9)) if o.get("fake") else 0
    for side in (-1, 1):
        c.save(); c.translate(side * split, 0)
        c.rectangle(-265 if side < 0 else 0, -195, 265, 330); c.clip()
        g = cairo.LinearGradient(0, -195, 0, 135)
        g.add_color_stop_rgb(0, *hexc("#4A5A7A" if side < 0 else "#6A5A48")[:3]); g.add_color_stop_rgb(1, *hexc("#1E2638" if side < 0 else "#2E261E")[:3])
        c.set_source(g); c.rectangle(-265, -195, 530, 330); c.fill()
        fc = ("#2E5BD8", "#F3EEE2") if side < 0 else ("#E5262A", "#F3EEE2")
        for k in range(2):
            src(c, fc[k]); c.rectangle(side * 180 - 40, -170 + k * 40, 80, 40); c.fill()
        draw_person(c, side * 90, 360, 460, "stand", 0.0, -side, ("tie",), "man", col="#0E0F14", rim="none")
        c.restore()
    if o.get("fake") and split > 1:
        src(c, C["red"], 0.9); c.set_line_width(6)
        c.move_to(0, -200)
        for i in range(1, 9):
            c.line_to((-14 if i % 2 else 14), -200 + i * 42)
        c.stroke()
    src(c, "#EFE7D6"); c.rectangle(-285, 135, 570, 80); c.fill()
    if o.get("text"):
        label(c, o["text"], 0, 190, 34, C["ink"], HEADF, shadow=False)
    c.restore()


PROPS.update(flag=pr_flag, dplate=pr_dplate, plaque=pr_plaque, dphoto=pr_dphoto)


# ---- 2026-12-29 y13: cow (real or «ghost» outline), night ranch with feedlot pens ----
def _cow_path(c):
    """Side-view stylised cow outline (facing right), feet at y = 0, about 520 wide x 330 tall."""
    c.move_to(-230, -250)                       # rump top
    c.curve_to(-120, -275, 80, -270, 150, -255)  # back
    c.line_to(190, -280); c.line_to(205, -310); c.line_to(215, -282)   # ear/horn
    c.curve_to(250, -280, 275, -250, 285, -215)  # forehead
    c.curve_to(295, -185, 290, -160, 265, -155)  # muzzle
    c.curve_to(235, -150, 215, -170, 200, -190)  # jaw
    c.curve_to(185, -165, 170, -150, 160, -140)  # neck/dewlap
    c.line_to(160, -10); c.line_to(160, 0); c.line_to(128, 0); c.line_to(125, -110)   # front leg
    c.line_to(95, -110); c.line_to(92, 0); c.line_to(62, 0); c.line_to(60, -118)        # 2nd front leg
    c.curve_to(0, -112, -90, -112, -140, -118)   # belly
    c.line_to(-142, 0); c.line_to(-172, 0); c.line_to(-175, -120)                      # hind leg
    c.line_to(-198, -125); c.line_to(-200, 0); c.line_to(-230, 0); c.line_to(-232, -140)  # 2nd hind leg
    c.curve_to(-250, -170, -252, -220, -230, -250)
    c.close_path()


def pr_cow(c, x, y, s, t, o):
    """Faceless side-view cow, y = ground. o.n = herd in a row (default 1, spaced, slightly smaller towards the back);
    o.ghost: translucent pale-blue «ghost cattle» with a dashed outline that gently bobs and flickers;
    o.dir: 1|-1; o.tag: draw a yellow ear tag; o.spots (default True for real cows)."""
    n = int(o.get("n", 1)); d = o.get("dir", 1); ghost = o.get("ghost")
    gap = 560
    for i in range(n):
        cx = (i - (n - 1) / 2) * gap
        c.save(); c.translate(x + cx * s, y); sc = s * (1 - 0.06 * abs(i - (n - 1) / 2)); c.scale(sc * d, sc)
        if ghost:
            bob = 10 * math.sin(t * 2.2 + i * 1.3)
            a = 0.62 + 0.12 * math.sin(t * 3.1 + i)
            c.translate(0, -18 + bob)
            glow(c, 20, -170, 320, "#9FD8FF", 0.22)
            _cow_path(c); src(c, "#CFEFFF", a * 0.7); c.fill_preserve()
            c.set_dash([18, 12], t * 40); c.set_line_width(7); src(c, "#E8F6FF", a + 0.3); c.stroke(); c.set_dash([])
        else:
            src(c, "#000000", 0.4); c.save(); c.scale(1, 0.08); c.arc(0, 0, 260, 0, 6.3); c.restore(); c.fill()
            _cow_path(c); src(c, "#E9E4DA"); c.fill_preserve(); c.set_line_width(5); src(c, "#1A1C24"); c.stroke()
            if o.get("spots", True):
                src(c, "#1A1C24")
                for (sx, sy, rx, ry) in ((-150, -200, 60, 40), (-20, -225, 75, 35), (70, -170, 50, 38), (-100, -150, 35, 22)):
                    c.save(); c.translate(sx, sy); c.scale(rx, ry); c.arc(0, 0, 1, 0, 6.3); c.restore(); c.fill()
            src(c, "#E8A0A0"); c.save(); c.translate(272, -168); c.scale(20, 14); c.arc(0, 0, 1, 0, 6.3); c.restore(); c.fill()
            src(c, "#1A1C24"); c.set_line_width(8); c.move_to(-238, -235); c.curve_to(-270, -200, -268, -140, -262, -110); c.stroke()
        if o.get("tag"):
            src(c, "#F2C14E"); rrect(c, 206, -292, 26, 30, 5); c.fill()
        c.restore()


def bg_ranch(ctx, t, cam, sc):
    """Night cattle ranch: starry sky with moon, distant hills, a red barn with a lit window and a feed silo,
    wooden feedlot fences across the ground (sc 'pens': False to hide the near fence)."""
    with Layer(ctx, cam, 0.15) as c:
        g = cairo.LinearGradient(0, 0, 0, 1500)
        g.add_color_stop_rgb(0, *rgb("#070B18")[:3]); g.add_color_stop_rgb(1, *rgb("#1C2742")[:3])
        c.set_source(g); c.rectangle(-400, -400, W + 800, H + 800); c.fill()
        stars(c, t, 90, 900, seed=11)
        moon(c, W - 230, 300, 70)
    with Layer(ctx, cam, 0.35) as c:
        src(c, "#141C30")
        c.move_to(-400, 1350); c.curve_to(200, 1150, 500, 1250, 760, 1200); c.curve_to(980, 1160, 1200, 1260, W + 400, 1220)
        c.line_to(W + 400, H + 400); c.line_to(-400, H + 400); c.close_path(); c.fill()
    with Layer(ctx, cam, 0.55) as c:
        bx, by = 170, 1420
        src(c, "#6E1E1E"); c.move_to(bx, by); c.line_to(bx, by - 260); c.line_to(bx + 170, by - 380); c.line_to(bx + 340, by - 260)
        c.line_to(bx + 340, by); c.close_path(); c.fill()
        src(c, "#3E1010"); c.move_to(bx - 20, by - 250); c.line_to(bx + 170, by - 400); c.line_to(bx + 360, by - 250); c.line_to(bx + 340, by - 250)
        c.line_to(bx + 170, by - 375); c.line_to(bx, by - 250); c.close_path(); c.fill()
        src(c, "#E9E4DA", 0.85); c.set_line_width(8)
        c.rectangle(bx + 110, by - 170, 120, 170); c.stroke(); c.move_to(bx + 110, by - 170); c.line_to(bx + 230, by); c.stroke()
        c.move_to(bx + 230, by - 170); c.line_to(bx + 110, by); c.stroke()
        src(c, "#FFD27A"); c.rectangle(bx + 140, by - 300, 60, 50); c.fill(); glow(c, bx + 170, by - 275, 120, C["warm"], 0.25)
        src(c, "#5A6478"); c.rectangle(bx + 380, by - 420, 110, 420); c.fill()
        c.save(); c.translate(bx + 435, by - 420); c.scale(55, 40); c.arc(0, 0, 1, math.pi, 0); c.restore(); src(c, "#6C778C"); c.fill()
        src(c, "#2A3245"); c.rectangle(-400, by, W + 800, 40); c.fill()
    with Layer(ctx, cam, 0.9) as c:
        src(c, "#0D1220"); c.rectangle(-400, 1660, W + 800, 600); c.fill()
        if sc.get("pens", True):
            src(c, "#4A3A2A")
            for k in range(-1, 9):
                px = k * 150
                c.rectangle(px, 1500, 18, 170); c.fill()
            for yy in (1530, 1590):
                c.rectangle(-400, yy, W + 800, 14); c.fill()


BGS.update(ranch=bg_ranch)
GROUND.update(ranch=1660)
PROPS.update(cow=pr_cow)


def pr_oiltank(c, x, y, s, t, o):
    """Tall stainless-steel storage tank of an olive-oil mill, with a sight glass showing the golden oil level;
    y = ground. o.text: plate on the tank (e.g. «AOVE»); o.level 0..1 (default 0.85); o.drain: the level falls to
    ~0.05 over 2 s; o.hose: a black hose runs from the bottom valve off to the right."""
    c.save(); c.translate(x, y); c.scale(s, s)
    src(c, "#000000", 0.4); c.save(); c.scale(1, 0.12); c.arc(0, 0, 230, 0, 6.3); c.fill(); c.restore()
    W, H = 300, 760
    g = cairo.LinearGradient(-W / 2, 0, W / 2, 0)
    for st_, col in ((0, "#5E6878"), (0.3, "#C9D2DE"), (0.45, "#F2F5F9"), (0.7, "#9AA5B5"), (1, "#4A5363")):
        g.add_color_stop_rgb(st_, *rgb(col)[:3])
    c.set_source(g); c.rectangle(-W / 2, -H - 60, W, H); c.fill()
    c.save(); c.scale(1, 0.25); c.arc(0, (-H - 60) / 0.25, W / 2, 3.1416, 6.2832); c.restore(); c.set_source(g); c.fill()
    src(c, "#2C3646")
    for lx in (-W / 2 + 20, W / 2 - 40):
        c.rectangle(lx, -62, 20, 62); c.fill()
    src(c, "#000000", 0.18)
    for k in range(1, 4):
        c.rectangle(-W / 2, -H - 60 + k * H / 4, W, 4); c.fill()
    lev = float(o.get("level", 0.85))
    if o.get("drain"):
        lev = lev + (0.05 - lev) * min(1.0, max(0.0, (t - 0.3) / 2.0))
    gx, gy0, gh = W / 2 - 70, -H - 20, H - 80
    src(c, "#10151F"); rrect(c, gx, gy0, 34, gh, 14); c.fill()
    src(c, "#E0B12E"); rrect(c, gx + 5, gy0 + gh * (1 - lev), 24, gh * lev - 4, 10); c.fill()
    glow(c, gx + 17, gy0 + gh * (1 - lev), 40, "#FFD34D", 0.35)
    if o.get("text"):
        src(c, "#1E2A3E"); rrect(c, -110, -H / 2 - 110, 170, 80, 10); c.fill()
        label(c, o["text"], -25, -H / 2 - 70, 44, "#FFD34D", HEADF, shadow=False)
    src(c, "#3A4352"); c.rectangle(-20, -95, 40, 40); c.fill()
    if o.get("hose"):
        src(c, "#0B0E14"); c.set_line_width(26)
        c.move_to(20, -75); c.curve_to(200, -60, 260, -10, 600, -20); c.stroke()
    c.restore()


def pr_tanker(c, x, y, s, t, o):
    """Night tanker truck (cylindrical steel tank + cab), side view; y = ground; o.dir; o.text on the tank;
    o.drive: wheels turn and the truck bobs; o.lights: headlight glow."""
    c.save(); c.translate(x, y + (3 * math.sin(t * 18) if o.get("drive") else 0)); c.scale(s * o.get("dir", 1), s)
    src(c, "#000000", 0.45); c.save(); c.scale(1, 0.12); c.arc(0, 0, 560, 0, 6.3); c.fill(); c.restore()
    L, R = -480, 220
    src(c, "#2C3646"); c.rectangle(L, -110, R - L + 40, 24); c.fill()
    g = cairo.LinearGradient(0, -420, 0, -110)
    for st_, col in ((0, "#6F7A8C"), (0.3, "#DDE3EC"), (0.55, "#A6B0BF"), (1, "#4A5363")):
        g.add_color_stop_rgb(st_, *rgb(col)[:3])
    c.set_source(g); rrect(c, L, -420, R - L, 300, 150); c.fill()
    src(c, "#000000", 0.15)
    for k in (L + 180, L + 360, L + 540):
        c.rectangle(k, -420, 6, 300); c.fill()
    src(c, "#3A4352"); c.rectangle(L + 120, -446, 420, 24); c.fill()
    if o.get("text"):
        label(c, o["text"], (L + R) / 2, -262, 58, "#2A3446", HEADF, shadow=False)
    src(c, "#2A4E8C"); rrect(c, R + 30, -340, 210, 270, 20); c.fill()
    src(c, "#14223F"); c.rectangle(R + 115, -315, 105, 95); c.fill()
    src(c, "#1B3566"); c.rectangle(R + 30, -110, 230, 40); c.fill()
    for wx in (L + 80, L + 200, R - 20, R + 90, R + 200):
        src(c, "#000000"); c.arc(wx, -44, 46, 0, 6.3); c.fill()
        src(c, "#3A4766"); c.arc(wx, -44, 17, 0, 6.3); c.fill()
        if o.get("drive"):
            src(c, "#7A869E"); a = t * 9
            c.rectangle(wx + 30 * math.cos(a) - 4, -44 + 30 * math.sin(a) - 4, 8, 8); c.fill()
    if o.get("lights", True):
        glow(c, R + 250, -125, 70, "#FFF3C4", 0.8)
    glow(c, L - 2, -130, 26, C["red"], 0.85)
    c.restore()


def pr_oilbottle(c, x, y, s, t, o):
    """Glass bottle of golden olive oil with an olive sprig on the label; y = bottom. o.n: a row of n bottles;
    o.tag: a red plastic anti-theft collar on the neck; o.text: label text (default «AOVE»)."""
    n = int(o.get("n", 1))
    for i in range(n):
        bx = x + (i - (n - 1) / 2) * 190 * s
        c.save(); c.translate(bx, y); c.scale(s, s)
        glow(c, 0, -260, 220, "#FFC83D", 0.18)
        g = cairo.LinearGradient(-80, 0, 80, 0)
        for st_, col in ((0, "#6B4E07"), (0.35, "#E0B12E"), (0.5, "#FFE07A"), (1, "#7A5A0A")):
            g.add_color_stop_rgb(st_, *rgb(col)[:3])
        c.set_source(g); rrect(c, -75, -400, 150, 400, 26); c.fill()
        c.move_to(-75, -390); c.curve_to(-75, -470, -26, -480, -26, -540); c.line_to(26, -540)
        c.curve_to(26, -480, 75, -470, 75, -390); c.close_path(); c.set_source(g); c.fill()
        src(c, "#1F3A22"); c.rectangle(-30, -600, 60, 64); c.fill()
        src(c, "#F4EEDC"); rrect(c, -64, -300, 128, 170, 10); c.fill()
        src(c, "#4E7A2E")
        for k in range(4):
            c.save(); c.translate(-20 + k * 14, -250 + k * 8); c.rotate(-0.6); c.scale(1, 0.4); c.arc(0, 0, 22, 0, 6.3); c.restore(); c.fill()
        src(c, "#2B3A17"); c.arc(26, -228, 10, 0, 6.3); c.fill()
        label(c, o.get("text", "AOVE"), 0, -160, 34, "#2A3446", HEADF, shadow=False)
        if o.get("tag"):
            src(c, "#D8332B"); rrect(c, -44, -520, 88, 50, 12); c.fill()
            src(c, "#FFFFFF", 0.8); c.arc(0, -495, 8, 0, 6.3); c.fill()
        c.restore()


PROPS.update(oiltank=pr_oiltank, tanker=pr_tanker, oilbottle=pr_oilbottle)


# ============================================================ crime21 2026-12-30 (escape from Milan's Opera prison, 2025):
# knotted bedsheet rope, taped broom-handle pole, file + hacksaw, a bush with a modern pistol thrown into it

def pr_sheets(c, x, y, s, t, o):
    """Rope of knotted white bedsheets hanging from (x, y) straight down, o.len px (default 900), knots every ~150 px,
    gently swaying; o.drop: it unrolls downward over the first 0.8 s."""
    c.save(); c.translate(x, y); c.scale(s, s)
    L = o.get("len", 900) * (sm(p(t, 0.0, 0.8)) if o.get("drop") else 1.0)
    sway = 14 * math.sin(t * 1.6)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    pts = []
    n = 24
    for i in range(n + 1):
        yy = L * i / n
        pts.append((sway * (yy / max(L, 1)) ** 1.5 + 6 * math.sin(i * 1.3), yy))
    for w, col, a in ((34, "#000000", 0.35), (28, "#E9EEF6", 1.0), (8, "#B8C3D6", 0.7)):
        c.set_line_width(w); src(c, col, a)
        c.move_to(*pts[0])
        for q in pts[1:]:
            c.line_to(*q)
        c.stroke()
    k = 150
    yy = 60
    while yy < L - 20:
        i = int(yy / L * n); px = pts[min(i, n)][0]
        src(c, "#DCE3EE"); c.arc(px, yy, 26, 0, 6.3); c.fill()
        src(c, "#9AA7BD"); c.arc(px + 4, yy + 4, 12, 0, 6.3); c.fill()
        src(c, "#E9EEF6"); c.move_to(px - 10, yy + 18); c.line_to(px - 40, yy + 70); c.line_to(px - 18, yy + 70)
        c.close_path(); c.fill()
        yy += k
    c.restore()


def pr_pole(c, x, y, s, t, o):
    """Long pole of three broom handles joined with silver tape, a bent hook at the top; (x, y) = bottom end;
    o.angle in degrees from vertical (default 12, leaning right); o.len (default 1100); o.hook (default True)."""
    c.save(); c.translate(x, y); c.scale(s, s); c.rotate(math.radians(o.get("angle", 12)))
    L = o.get("len", 1100)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    for i, col in enumerate(("#B5793A", "#C98B45", "#A86D33")):
        y0, y1 = -L * i / 3, -L * (i + 1) / 3
        c.set_line_width(20); src(c, col); c.move_to(0, y0 - 4); c.line_to(0, y1 + 4); c.stroke()
        c.set_line_width(6); src(c, "#E7B57A", 0.5); c.move_to(-5, y0 - 10); c.line_to(-5, y1 + 10); c.stroke()
    for i in (1, 2):
        yy = -L * i / 3
        src(c, "#C9CFD8"); rrect(c, -18, yy - 30, 36, 60, 6); c.fill()
        src(c, "#8C95A3"); c.rectangle(-18, yy - 10, 36, 4); c.fill(); c.rectangle(-18, yy + 8, 36, 4); c.fill()
    if o.get("hook", True):
        c.set_line_width(12); src(c, "#7E8796")
        c.move_to(0, -L); c.line_to(0, -L - 50); c.curve_to(0, -L - 110, 70, -L - 110, 70, -L - 50); c.stroke()
    c.restore()


def pr_saw(c, x, y, s, t, o):
    """A hacksaw and a flat file crossed, lying on a dark cloth; metal dust glitters; y = centre."""
    c.save(); c.translate(x, y); c.scale(s, s)
    src(c, "#1B2233"); rrect(c, -300, -150, 600, 300, 30); c.fill()
    c.save(); c.rotate(-0.25)
    c.set_line_width(12); src(c, "#5A6374"); c.move_to(-230, -40); c.line_to(-230, -110); c.line_to(200, -110)
    c.line_to(200, -40); c.stroke()
    src(c, "#C9D2DE"); c.rectangle(-230, -50, 430, 18); c.fill()
    src(c, "#9AA4B4")
    for i in range(30):
        xx = -226 + i * 14; c.move_to(xx, -32); c.line_to(xx + 7, -22); c.line_to(xx + 14, -32); c.close_path(); c.fill()
    src(c, C["red"]); rrect(c, 180, -90, 70, 110, 18); c.fill()
    c.restore()
    c.save(); c.rotate(0.35)
    src(c, "#8E98A8"); rrect(c, -200, 30, 330, 34, 6); c.fill()
    src(c, "#6C7686")
    for i in range(22):
        c.rectangle(-195 + i * 15, 30, 3, 34); c.fill()
    src(c, "#3A2A1C"); rrect(c, 130, 22, 120, 50, 14); c.fill()
    c.restore()
    rnd = random.Random(3)
    for _ in range(26):
        a = 0.3 + 0.7 * abs(math.sin(t * 3 + rnd.random() * 6))
        src(c, "#E8EEF8", a * 0.8); c.arc(rnd.uniform(-260, 260), rnd.uniform(60, 130), rnd.uniform(2, 5), 0, 6.3); c.fill()
    c.restore()


def pr_bushgun(c, x, y, s, t, o):
    """Dark roadside bush (y = ground) with a modern black pistol lying half-hidden in it; o.flash: a torch beam
    sweeps over it and the pistol gets a red outline after 0.4 s."""
    c.save(); c.translate(x, y); c.scale(s, s)
    rnd = random.Random(5)
    for i in range(16):
        bx = rnd.uniform(-300, 300); by = -rnd.uniform(40, 260); r = rnd.uniform(90, 150)
        c.set_source_rgb(*mix("#17321F", "#0B1C12", rnd.random())[:3]); c.arc(bx, by, r, 0, 6.3); c.fill()
    for i in range(40):
        bx = rnd.uniform(-330, 330); by = -rnd.uniform(20, 360)
        src(c, "#2D5A37", 0.7); c.save(); c.translate(bx, by); c.rotate(rnd.uniform(0, 6.3))
        c.scale(1, 0.45); c.arc(0, 0, 22, 0, 6.3); c.fill(); c.restore()
    # pistol
    c.save(); c.translate(-20, -120); c.rotate(-0.2)
    src(c, "#05070B"); rrect(c, -110, -40, 220, 50, 10); c.fill()
    c.move_to(30, 0); c.line_to(90, 0); c.line_to(110, 110); c.line_to(50, 110); c.close_path(); c.fill()
    c.set_line_width(6); c.arc(20, 18, 22, 0.2, 2.8); c.stroke()
    src(c, "#3A4250"); c.rectangle(-100, -34, 190, 6); c.fill()
    if o.get("flash") and t > 0.4:
        c.set_line_width(5); src(c, C["red"], 0.9)
        rrect(c, -130, -60, 260, 190, 20); c.stroke()
    c.restore()
    if o.get("flash"):
        k = sm(p(t, 0.0, 0.8))
        g = cairo.RadialGradient(-20 + (1 - k) * 200, -140, 0, -20 + (1 - k) * 200, -140, 260)
        g.add_color_stop_rgba(0, 1, 1, 0.85, 0.35); g.add_color_stop_rgba(1, 1, 1, 0.85, 0)
        c.set_source(g); c.arc(-20 + (1 - k) * 200, -140, 260, 0, 6.3); c.fill()
    c.restore()


PROPS.update(sheets=pr_sheets, pole=pr_pole, saw=pr_saw, bushgun=pr_bushgun)


def pr_narcosub(c, x, y, s, t, o):
    """Low homemade drug-smuggling semi-submersible ("narco sub") in side view: a long grey-green fibreglass hull that
    barely rises above the waves, a small cockpit hump with a slit window, an exhaust pipe and an antenna; y = water line.
    o.dir: 1|-1; o.xray: the hull turns see-through and shows stacked bales inside (yellow glow); o.sink: from 0.2 s the
    hull tilts nose-down and slides under the water line over ~1.6 s (only the part above the water is drawn);
    o.wake: white foam trail behind it (default True)."""
    d = o.get("dir", 1)
    k = sm(p(t, 0.2, 1.8)) if o.get("sink") else 0.0
    c.save(); c.translate(x, y + 5 * math.sin(t * 1.6)); c.scale(s * d, s)
    # clip to above the water line
    c.save(); c.rectangle(-900, -600, 1800, 600 - 4); c.clip()
    c.translate(0, 150 * k); c.rotate(0.22 * k)
    hull = "#3E5048"
    src(c, hull)
    c.move_to(-470, 0); c.curve_to(-470, -40, -420, -62, -340, -66); c.line_to(300, -66)
    c.curve_to(400, -64, 470, -40, 520, 0); c.close_path(); c.fill()
    # cockpit hump
    c.move_to(-120, -64); c.curve_to(-100, -130, 40, -132, 70, -64); c.close_path(); c.fill()
    src(c, "#0B0F12"); rrect(c, -60, -112, 90, 16, 6); c.fill()
    glow(c, -15, -104, 40, C["warm"], 0.35 + 0.1 * math.sin(t * 5))
    # exhaust pipe + antenna
    src(c, "#1A211E"); c.rectangle(-330, -120, 16, 58); c.fill()
    c.set_line_width(4); c.move_to(160, -66); c.line_to(160, -170); c.stroke()
    glow(c, 160, -172, 18, C["red"], 0.7 if (t * 1.4) % 1 < 0.5 else 0.15)
    # seams
    c.set_line_width(3); src(c, "#4E5E57")
    c.move_to(-440, -30); c.line_to(490, -30); c.stroke()
    for xx in (-250, -60, 130, 300):
        c.move_to(xx, -64); c.line_to(xx, -4); c.stroke()
    if o.get("xray"):
        a = sm(p(t, 0.15, 0.6))
        src(c, "#000000", 0.55 * a); c.rectangle(-400, -62, 820, 60); c.fill()
        for i in range(12):
            bx = -380 + i * 66
            src(c, "#E9DFC4", a); rrect(c, bx, -56, 58, 48, 8); c.fill()
            src(c, "#B08A3E", a); c.rectangle(bx + 25, -56, 8, 48); c.fill()
        glow(c, 0, -32, 360, C["yel"], 0.25 * a)
    c.restore()
    # smoke from exhaust
    if not o.get("sink"):
        for i in range(4):
            ph = (t * 0.6 + i * 0.25) % 1
            src(c, "#9AA7C0", 0.25 * (1 - ph)); c.arc(-322 - 80 * ph, -130 - 90 * ph, 16 + 30 * ph, 0, 6.3); c.fill()
    # foam / wake at the water line
    if o.get("wake", True):
        src(c, "#E9F0FA", 0.55 * (1 - k))
        for i in range(10):
            xx = -560 + i * 115 + 20 * math.sin(t * 3 + i)
            c.save(); c.translate(xx, -2); c.scale(1, 0.28); c.arc(0, 0, 30 + 10 * math.sin(t * 4 + i), 0, 6.3); c.restore(); c.fill()
    if k > 0:
        src(c, "#E9F0FA", 0.5 * k)
        for i in range(6):
            c.save(); c.translate(-200 + i * 90, -4); c.scale(1, 0.3); c.arc(0, 0, 40 + 30 * k, 0, 6.3); c.restore(); c.fill()
    c.restore()


def pr_bales(c, x, y, s, t, o):
    """Pyramid of tightly wrapped drug bales (cream plastic, brown tape crosses); y = bottom. o.n: bales in the bottom
    row (default 4); o.rows: rows (default 3); o.text: a tag on the front (e.g. «300»); o.wet: dark water sheen."""
    n = int(o.get("n", 4)); rows = int(o.get("rows", 3))
    c.save(); c.translate(x, y); c.scale(s, s)
    src(c, "#000000", 0.4); c.save(); c.scale(1, 0.12); c.arc(0, 0, n * 80, 0, 6.3); c.fill(); c.restore()
    bw, bh = 150, 100
    for r in range(rows):
        m = n - r
        if m <= 0:
            break
        for i in range(m):
            bx = -m * bw / 2 + i * bw + 4; by = -(r + 1) * bh
            src(c, "#D9CFB4"); rrect(c, bx, by + 4, bw - 8, bh - 6, 16); c.fill()
            src(c, "#FFFFFF", 0.25); rrect(c, bx + 10, by + 10, bw - 40, 18, 8); c.fill()
            src(c, "#8A6630"); c.rectangle(bx + bw / 2 - 12, by + 4, 16, bh - 6); c.fill()
            c.rectangle(bx, by + bh / 2 - 6, bw - 8, 12); c.fill()
            if o.get("wet"):
                src(c, "#3D6B9A", 0.25); rrect(c, bx, by + bh * 0.55, bw - 8, bh * 0.4, 14); c.fill()
    if o.get("text"):
        tw = 190
        src(c, C["red"]); rrect(c, -tw / 2, -rows * bh - 90, tw, 70, 10); c.fill()
        label(c, o["text"], 0, -rows * bh - 55, 46, "#FFFFFF", LABF, shadow=False)
    c.restore()


PROPS.update(narcosub=pr_narcosub, bales=pr_bales)


# --- crime17 2026-12-31: «Шедевр над диваном» (Nazi-looted portrait in a Mar del Plata real-estate ad) -----------
def pr_listing(c, x, y, s, t, o):
    """Smartphone showing a real-estate ad: «ПРОДАЁТСЯ ДОМ» bar, a living-room photo with a gold-framed portrait over a
    green sofa, text lines and a button; y = centre. o.tapestry: a tapestry hangs instead of the portrait;
    o.zoom: a pulsing red circle around the portrait; o.removed: «ОБЪЯВЛЕНИЕ УДАЛЕНО» covers the screen (fades in
    after o.removed_at s, default 0.3); o.text: caption under the phone."""
    c.save(); c.translate(x, y); c.scale(s, s)
    glow(c, 0, 0, 440, C["yel"], 0.16)
    src(c, "#0B0E14"); rrect(c, -200, -390, 400, 780, 50); c.fill()
    c.set_line_width(5); src(c, "#3A4250"); rrect(c, -200, -390, 400, 780, 50); c.stroke()
    c.save(); rrect(c, -180, -360, 360, 720, 32); c.clip()
    src(c, "#F2EEE6"); c.paint()
    src(c, "#1F6E5A"); c.rectangle(-180, -360, 360, 90); c.fill()
    label(c, "ПРОДАЁТСЯ ДОМ", 0, -312, 38, "#FFFFFF", HEADF, shadow=False)
    # photo of the living room
    c.save(); c.rectangle(-165, -255, 330, 300); c.clip()
    g = cairo.LinearGradient(0, -255, 0, 45); g.add_color_stop_rgb(0, *hexc("#D8C29A")[:3]); g.add_color_stop_rgb(1, *hexc("#B79E74")[:3])
    c.set_source(g); c.paint()
    src(c, "#8C6E4A"); c.rectangle(-165, 0, 330, 45); c.fill()
    pr_portrait(c, 0, -150, 0.3, t, {"glow": False, "tapestry": o.get("tapestry")})
    pr_sofa(c, 0, 30, 0.42, t, {})
    if o.get("zoom") and not o.get("tapestry"):
        k = 0.5 + 0.5 * math.sin(t * 6)
        src(c, C["red"], 0.6 + 0.4 * k); c.set_line_width(7); c.arc(0, -150, 105 + 6 * k, 0, 6.3); c.stroke()
    c.restore()
    for i, w_ in enumerate((300, 240, 280, 180)):
        src(c, "#B9B2A6"); rrect(c, -150, 75 + i * 42, w_, 18, 9); c.fill()
    src(c, "#1F6E5A"); rrect(c, -150, 255, 300, 64, 18); c.fill()
    label(c, "ПОДРОБНЕЕ", 0, 288, 30, "#FFFFFF", HEADF, shadow=False)
    if o.get("removed"):
        a = sm(p(t, float(o.get("removed_at", 0.3)), 0.35))
        src(c, "#14080A", 0.93 * a); c.paint()
        if a > 0.05:
            src(c, C["red"], a); c.arc(0, -60, 70, 0, 6.3); c.set_line_width(12); c.stroke()
            c.move_to(-48, -108); c.line_to(48, -12); c.stroke()
            label(c, "ОБЪЯВЛЕНИЕ", 0, 60, 40, "#FFFFFF", HEADF, a=a, shadow=False)
            label(c, "УДАЛЕНО", 0, 110, 46, C["red"], HEADF, a=a, shadow=False)
    c.restore()
    src(c, "#05070D"); rrect(c, -50, -378, 100, 22, 11); c.fill()
    if o.get("text"):
        label(c, o["text"], 0, 480, 56, C["yel"], HEADF)
    c.restore()


PROPS.update(listing=pr_listing)


# ============================================================ walk-through metal detector, x-ray body with gold (crime21 2026-12-31)
def pr_detector(c, x, y, s, t, o):
    """Airport walk-through metal detector arch (grey frame, light bar on top); y = floor.
    o.alarm -> from o.at s (default 0.3) the lamp turns red and blinks with a red glow; otherwise the lamp is green.
    o.text: sign above (e.g. «ЗЕЛЁНЫЙ КОРИДОР»)."""
    c.save(); c.translate(x, y); c.scale(s, s)
    w, h = 300, 620
    al = bool(o.get("alarm")) and t >= float(o.get("at", 0.3))
    blink = (t * 4) % 1 < 0.55
    if al:
        glow(c, 0, -h / 2, 420, C["red"], 0.35 if blink else 0.12)
    for sx in (-1, 1):
        g = cairo.LinearGradient(sx * w / 2 - 30, 0, sx * w / 2 + 30, 0)
        g.add_color_stop_rgb(0, *hexc("#7C8799")[:3]); g.add_color_stop_rgb(0.5, *hexc("#C9D1DD")[:3]); g.add_color_stop_rgb(1, *hexc("#5E6878")[:3])
        c.set_source(g); rrect(c, sx * w / 2 - 30, -h, 60, h, 10); c.fill()
        for i in range(6):
            src(c, "#3A4352", 0.6); c.rectangle(sx * w / 2 - 18, -h + 60 + i * 90, 36, 6); c.fill()
    src(c, "#B7C0CE"); rrect(c, -w / 2 - 40, -h - 70, w + 80, 80, 14); c.fill()
    lamp = C["red"] if al else "#33D17A"
    a = (1.0 if blink else 0.35) if al else 0.9
    src(c, lamp, a); rrect(c, -90, -h - 52, 180, 34, 12); c.fill()
    glow(c, 0, -h - 35, 120, lamp, 0.5 * a)
    if o.get("text"):
        label(c, o["text"], 0, -h - 130, 40, "#33D17A" if not al else C["red"], HEADF)
    c.restore()


def pr_xray(c, x, y, s, t, o):
    """X-ray scanner view of a standing faceless body (glowing blue outline) with gold bars strapped around the waist
    and both calves, glinting; a scan line sweeps down; y = feet. o.bars: False -> no gold (empty body).
    o.shoes: also small bars in the shoes. o.text: label under the figure."""
    c.save(); c.translate(x, y); c.scale(s, s)
    src(c, "#06142A", 0.85); rrect(c, -260, -1010, 520, 1040, 26); c.fill()
    src(c, "#2E7DFF", 0.5); c.set_line_width(4); rrect(c, -260, -1010, 520, 1040, 26); c.stroke()
    # grid
    src(c, "#2E7DFF", 0.12); c.set_line_width(2)
    for i in range(1, 10):
        c.move_to(-260, -1010 + i * 104); c.line_to(260, -1010 + i * 104); c.stroke()
    # body
    body = "#7FB8FF"
    c.set_line_width(10)
    src(c, body, 0.25)
    c.arc(0, -880, 62, 0, 6.3); c.fill()
    c.move_to(-120, -780); c.line_to(120, -780); c.line_to(100, -420); c.line_to(-100, -420); c.close_path(); c.fill()
    for sx in (-1, 1):
        c.move_to(sx * 120, -780); c.line_to(sx * 165, -480); c.line_to(sx * 135, -470); c.line_to(sx * 100, -700); c.close_path(); c.fill()
        c.move_to(sx * 15, -420); c.line_to(sx * 100, -420); c.line_to(sx * 85, -20); c.line_to(sx * 25, -20); c.close_path(); c.fill()
    src(c, body, 0.9); c.set_line_width(5)
    c.arc(0, -880, 62, 0, 6.3); c.stroke()
    c.move_to(-120, -780); c.line_to(120, -780); c.line_to(100, -420); c.line_to(-100, -420); c.close_path(); c.stroke()
    for sx in (-1, 1):
        c.move_to(sx * 120, -780); c.line_to(sx * 165, -480); c.line_to(sx * 135, -470); c.line_to(sx * 100, -700); c.close_path(); c.stroke()
        c.move_to(sx * 15, -420); c.line_to(sx * 100, -420); c.line_to(sx * 85, -20); c.line_to(sx * 25, -20); c.close_path(); c.stroke()
    if o.get("bars", True):
        def bar(bx, by, bw, bh):
            g = cairo.LinearGradient(0, by, 0, by + bh)
            g.add_color_stop_rgb(0, *hexc("#FFE38A")[:3]); g.add_color_stop_rgb(0.5, *hexc("#E7B53A")[:3]); g.add_color_stop_rgb(1, *hexc("#9C6E14")[:3])
            c.set_source(g); rrect(c, bx, by, bw, bh, 5); c.fill()
        k = 0.6 + 0.4 * math.sin(t * 5)
        glow(c, 0, -500, 220, C["yel"], 0.25 * k)
        src(c, "#F3EEE2", 0.55); c.rectangle(-125, -545, 250, 90); c.fill()      # bandage belt
        for i in range(5):
            bar(-115 + i * 47, -535, 40, 70)
        for sx in (-1, 1):
            glow(c, sx * 58, -190, 90, C["yel"], 0.22 * k)
            src(c, "#F3EEE2", 0.55); c.rectangle(sx * 58 - 48, -250, 96, 120); c.fill()
            bar(sx * 58 - 38, -240, 34, 100); bar(sx * 58 + 4, -240, 34, 100)
        if o.get("shoes"):
            for sx in (-1, 1):
                bar(sx * 55 - 25, -40, 50, 22)
    # scan line
    sy = -1000 + ((t * 0.55) % 1) * 1020
    g = cairo.LinearGradient(0, sy - 40, 0, sy + 4)
    g.add_color_stop_rgba(0, 0.18, 0.49, 1, 0); g.add_color_stop_rgba(1, 0.5, 0.8, 1, 0.55)
    c.set_source(g); c.rectangle(-258, sy - 40, 516, 44); c.fill()
    if o.get("text"):
        label(c, o["text"], 0, 80, 50, C["yel"], HEADF)
    c.restore()


PROPS.update(detector=pr_detector, xray=pr_xray)


# --- YouTube y17 2027-01-01: «24 тонны монет» (5.8 m Kenyan coins stolen from a yard in Avonmouth, 2019) ----------
def pr_crates(c, x, y, s, t, o):
    """Stack of wooden shipping crates with stencilled text; y = bottom. o.n: crates in the bottom row (default 4);
    o.rows: rows (default 3); o.stencil: text stencilled on each crate (default «KENYA»); o.seal: a red wax-seal dot on
    each crate; o.text: a red tag above the stack (e.g. «400+»); o.open: the top-middle crate is open, full of coins."""
    n = int(o.get("n", 4)); rows = int(o.get("rows", 3))
    st = o.get("stencil", "KENYA")
    c.save(); c.translate(x, y); c.scale(s, s)
    src(c, "#000000", 0.45); c.save(); c.scale(1, 0.12); c.arc(0, 0, n * 90, 0, 6.3); c.fill(); c.restore()
    bw, bh = 170, 130
    for r in range(rows):
        m = n - r
        if m <= 0:
            break
        for i in range(m):
            bx = -m * bw / 2 + i * bw + 4; by = -(r + 1) * bh
            src(c, "#9A6B3A"); c.rectangle(bx, by + 4, bw - 8, bh - 6); c.fill()
            src(c, "#7A5028")
            for k in range(1, 4):
                c.rectangle(bx, by + 4 + k * (bh - 6) / 4 - 2, bw - 8, 3); c.fill()
            c.set_line_width(10); src(c, "#6A4420")
            c.rectangle(bx + 5, by + 9, bw - 18, bh - 16); c.stroke()
            c.set_line_width(8); c.move_to(bx + 8, by + bh - 8); c.line_to(bx + bw - 16, by + 12); c.stroke()
            label(c, st, bx + (bw - 8) / 2, by + bh / 2 + 10, 30 if len(st) <= 6 else 22, "#2A1A0C", HEADF, a=0.85,
                  shadow=False)
            if o.get("seal"):
                src(c, "#B0231E"); c.arc(bx + bw - 34, by + 30, 14, 0, 6.3); c.fill()
                src(c, "#E0524A", 0.6); c.arc(bx + bw - 38, by + 26, 5, 0, 6.3); c.fill()
            if o.get("open") and r == rows - 1 and i == m // 2:
                glow(c, bx + bw / 2, by, 160, C["yel"], 0.35 + 0.1 * math.sin(t * 4))
                for q in range(9):
                    cx = bx + 24 + (q % 5) * 28 + (q // 5) * 14; cy = by + 6 - (q // 5) * 14
                    src(c, "#C8962E"); c.save(); c.translate(cx, cy); c.scale(1, 0.45); c.arc(0, 0, 18, 0, 6.3); c.restore(); c.fill()
                    src(c, "#FFE28A"); c.save(); c.translate(cx, cy - 3); c.scale(1, 0.45); c.arc(0, 0, 15, 0, 6.3); c.restore(); c.fill()
    if o.get("text"):
        tw = 220
        top = -min(rows, n) * bh
        src(c, C["red"]); rrect(c, -tw / 2, top - 100, tw, 72, 10); c.fill()
        label(c, o["text"], 0, top - 64, 46, "#FFFFFF", LABF, shadow=False)
    c.restore()


PROPS.update(crates=pr_crates)


def pr_furnace(c, x, y, s, t, o):
    """Small workshop smelting furnace (brick, open glowing mouth with flames) and a crucible of molten gold in front;
    y = bottom; o.bracelet -> the Egyptian gold band hangs in tongs over the crucible (o.drop 0..1 lowers it in);
    o.melt -> only a bright pool of molten gold, no bracelet."""
    c.save(); c.translate(x, y); c.scale(s, s)
    # brick body
    src(c, "#3A1E18"); rrect(c, -260, -520, 360, 520, 18); c.fill()
    src(c, "#1E0F0C", 0.7); c.set_line_width(4)
    for r in range(13):
        yy = -520 + r * 40
        c.move_to(-260, yy); c.line_to(100, yy); c.stroke()
        off = 0 if r % 2 else 45
        for bx in range(-260 + off, 100, 90):
            c.move_to(bx, yy); c.line_to(bx, yy + 40); c.stroke()
    # chimney
    src(c, "#2A1612"); c.rectangle(-160, -760, 120, 250); c.fill()
    fl = 0.5 + 0.5 * math.sin(t * 9)
    # mouth
    glow(c, -80, -300, 260, "#FF8A1E", 0.35 + 0.1 * fl)
    src(c, "#120604"); c.arc(-80, -300, 110, math.pi, 0); c.rectangle(-190, -300, 220, 90); c.fill()
    for i in range(6):
        ph = t * 7 + i * 1.3
        fx = -160 + i * 32; fh = 90 + 45 * math.sin(ph)
        c.move_to(fx - 22, -212); c.curve_to(fx - 20, -212 - fh * 0.6, fx + 8, -212 - fh * 0.8, fx + 4, -212 - fh)
        c.curve_to(fx + 14, -212 - fh * 0.6, fx + 26, -240, fx + 22, -212); c.close_path()
        src(c, ("#FFD23A", "#FF8A1E", "#FF4A14")[i % 3], 0.9); c.fill()
    # crucible in front
    cx, cy = 230, 0
    src(c, "#4A4F5C"); c.move_to(cx - 120, cy - 200); c.line_to(cx + 120, cy - 200); c.line_to(cx + 85, cy); c.line_to(cx - 85, cy)
    c.close_path(); c.fill()
    src(c, "#2E323C"); c.rectangle(cx - 130, cy - 214, 260, 22); c.fill()
    glow(c, cx, cy - 210, 190, "#FFB21E", 0.45 + 0.15 * fl)
    c.save(); c.translate(cx, cy - 204); c.scale(1, 0.28); c.arc(0, 0, 118, 0, 6.3); c.restore()
    g = cairo.RadialGradient(cx, cy - 204, 10, cx, cy - 204, 120)
    g.add_color_stop_rgba(0, *rgb("#FFF6C8")); g.add_color_stop_rgba(0.5, *rgb("#FFC83A")); g.add_color_stop_rgba(1, *rgb("#E07A10"))
    c.set_source(g); c.fill()
    for i in range(4):
        bx = cx - 70 + i * 45 + 8 * math.sin(t * 3 + i); by = cy - 206 + 4 * math.sin(t * 5 + i)
        src(c, "#FFFFFF", 0.6); c.arc(bx, by, 6, 0, 6.3); c.fill()
    if o.get("bracelet") and not o.get("melt"):
        d = float(o.get("drop", 0))
        by = cy - 420 + 150 * d
        c.save(); c.rectangle(-2000, -2000, 4000, 2000 + cy - 206); c.clip()
        pr_bracelet(c, cx, by, 0.55, t, {"style": "band"})
        c.restore()
        src(c, "#8A8F9C"); c.set_line_width(12)
        c.move_to(cx + 40, by - 80); c.line_to(cx + 260, by - 330); c.stroke()
        c.move_to(cx - 40, by - 80); c.line_to(cx + 220, by - 350); c.stroke()
    c.restore()


def pr_scales(c, x, y, s, t, o):
    """Jeweller's digital scale on a counter with a small heap of scrap gold on the pan; y = bottom;
    o.text = display text (e.g. "37.25 g"); o.bracelet -> the Egyptian gold band lies on the pan instead."""
    c.save(); c.translate(x, y); c.scale(s, s)
    src(c, "#2A3350"); rrect(c, -230, -120, 460, 120, 16); c.fill()
    src(c, "#1A2038"); rrect(c, -200, -95, 170, 70, 10); c.fill()
    txt = str(o.get("text", "37.25 g"))
    label(c, txt, -115, -50, 34, "#7CFF9A", HEADF, shadow=False)
    src(c, "#5A6380"); c.rectangle(40, -150, 160, 30); c.fill()
    src(c, "#C9CFDD"); c.save(); c.translate(120, -158); c.scale(1, 0.25); c.arc(0, 0, 130, 0, 6.3); c.restore(); c.fill()
    if o.get("bracelet"):
        pr_bracelet(c, 120, -150, 0.45, t, {"style": "band"})
    else:
        for i, (gx, gy, r) in enumerate(((80, -175, 26), (120, -182, 30), (160, -172, 24), (104, -200, 22), (140, -205, 20))):
            g = _goldgrad(gx - r, gx + r); c.set_source(g); c.arc(gx, gy, r, 0, 6.3); c.fill()
    c.restore()


PROPS.update(furnace=pr_furnace, scales=pr_scales)


# ---- USB hardware (cold) wallet with a tiny balance screen (Instagram crime21 2027-01-01, Gwangju seized bitcoin)

def pr_usbwallet(c, x, y, s, t, o):
    """Row of o.n (default 1, max 5) USB hardware crypto wallets lying side by side; y = centre. Each has a
    small OLED screen with o.bal (default «64 ₿»); o.empty: screens turn red and show «0 ₿» (after o.at s,
    default 0); o.text: caption label under the row; o.tag: paper evidence tag text on the first wallet."""
    c.save(); c.translate(x, y); c.scale(s, s)
    n = max(1, min(5, int(o.get("n", 1))))
    gap = 170 if n > 1 else 0
    empty = o.get("empty") and t >= o.get("at", 0)
    glow(c, 0, 0, 200 + 90 * n, C["red"] if empty else C["cool"], 0.22)
    for i in range(n):
        cx = (i - (n - 1) / 2) * gap
        c.save(); c.translate(cx, 6 * math.sin(t * 2 + i)); c.rotate(math.radians(-8 + 4 * (i % 2)))
        # metal USB plug
        src(c, "#9AA3B2"); c.rectangle(-34, -250, 68, 70); c.fill()
        src(c, "#5C6472"); c.rectangle(-20, -236, 14, 14); c.rectangle(6, -236, 14, 14); c.fill()
        # body
        src(c, "#000000", 0.4); rrect(c, -62, -176, 132, 330, 26); c.fill()
        src(c, "#20242C"); rrect(c, -66, -184, 132, 330, 26); c.fill()
        src(c, "#2F3540"); rrect(c, -58, -176, 116, 314, 20); c.fill()
        # screen
        scr = C["red"] if empty else "#38E07B"
        src(c, "#05070A"); rrect(c, -46, -150, 92, 120, 10); c.fill()
        glow(c, 0, -90, 80, scr, 0.25)
        label(c, "0 ₿" if empty else o.get("bal", "64 ₿"), 0, -90, 30, scr, HEADF, shadow=False)
        # buttons
        src(c, "#4A5260"); c.arc(-24, 40, 16, 0, 6.3); c.fill(); c.arc(24, 40, 16, 0, 6.3); c.fill()
        label(c, "₿", 0, 100, 40, C["yel"], HEADF, shadow=False)
        if o.get("tag") and i == 0:
            c.save(); c.translate(56, 90); c.rotate(0.35)
            src(c, C["paper"]); rrect(c, 0, -26, 150, 52, 8); c.fill()
            label(c, o["tag"], 75, 0, 22, C["ink"], HEADF, shadow=False)
            c.restore()
        c.restore()
    if o.get("text"):
        label(c, o["text"], 0, 250, 42, C["red"] if empty else "#FFFFFF", HEADF)
    c.restore()


PROPS.update(usbwallet=pr_usbwallet)


# ---- generic bank card (with clones) and a street ATM (YouTube y17 2027-01-02, Commerzbank / Operation Klonen)

def _bankcard(c, w, h, col, num, sub):
    src(c, "#000000", 0.35); rrect(c, -w / 2 + 8, -h / 2 + 12, w, h, 26); c.fill()
    g = cairo.LinearGradient(-w / 2, -h / 2, w / 2, h / 2)
    g.add_color_stop_rgba(0, *rgb(col)); g.add_color_stop_rgba(1, *rgb(_shade(col, -0.45)))
    c.set_source(g); rrect(c, -w / 2, -h / 2, w, h, 26); c.fill()
    src(c, "#FFFFFF", 0.10); c.move_to(-w / 2 + 26, -h / 2); c.line_to(w * 0.1, -h / 2); c.line_to(-w * 0.2, h / 2); c.line_to(-w / 2, h / 2); c.close_path(); c.fill()
    src(c, "#E8C56A"); rrect(c, -w / 2 + 50, -h * 0.18, 86, 66, 10); c.fill()          # chip
    src(c, "#B0903E"); c.set_line_width(3)
    for k in range(3):
        c.move_to(-w / 2 + 50, -h * 0.18 + 16 + k * 17); c.line_to(-w / 2 + 136, -h * 0.18 + 16 + k * 17); c.stroke()
    label(c, num, 0, h * 0.24, 40, "#FFFFFF", HEADF, shadow=False, spacing=2)
    label(c, sub, -w / 2 + 40, h * 0.40, 24, "#FFFFFF", HEADF, a=0.8, align="l", shadow=False)
    src(c, "#FFFFFF", 0.35); c.arc(w / 2 - 95, -h / 2 + 60, 26, 0, 6.3); c.fill(); c.arc(w / 2 - 60, -h / 2 + 60, 26, 0, 6.3); c.fill()


def pr_bankcard(c, x, y, s, t, o):
    """Generic bank card (no brand), y = centre. o.n: number of copies that slide out behind it one by one
    (the «cloned cards»); o.col card colour; o.num number line (default «•••• 2023»); o.sub small line;
    o.clone: copies are red-tinted with a «КОПИЯ» tag."""
    n = int(o.get("n", 1)); col = o.get("col", "#2E5FB8"); w, h = 520, 330
    c.save(); c.translate(x, y); c.scale(s, s)
    glow(c, 0, 0, 420, C["cool"], 0.16)
    for i in range(n - 1, 0, -1):
        k = sm(p(t, 0.15 + i * 0.12, 0.35))
        if k <= 0:
            continue
        c.save(); c.translate(i * 46 * k, -i * 38 * k); c.rotate(math.radians(-4 + i * 3 * k))
        _bankcard(c, w, h, C["red"] if o.get("clone") else _shade(col, -0.1 * i), o.get("num", "•••• 2023"), "КОПИЯ" if o.get("clone") else o.get("sub", ""))
        c.restore()
    c.save(); c.rotate(math.radians(-6 + 1.5 * math.sin(t * 1.6)))
    _bankcard(c, w, h, col, o.get("num", "•••• 2023"), o.get("sub", ""))
    c.restore()
    c.restore()


def pr_atm(c, x, y, s, t, o):
    """Street cash machine (generic), y = floor. o.text screen line (default «ВЫДАЧА»), o.cash: banknotes slide out
    of the slot after 0.3 s; o.alert: red blinking screen; o.loop: the cash keeps coming out again and again."""
    c.save(); c.translate(x, y); c.scale(s, s)
    alert = o.get("alert")
    glow(c, 0, -420, 360, C["red"] if alert else C["cool"], 0.22)
    src(c, "#000000", 0.4); c.save(); c.scale(1, 0.12); c.arc(0, 0, 260, 0, 6.3); c.restore(); c.fill()
    src(c, "#3B475E"); rrect(c, -200, -760, 400, 760, 18); c.fill()
    src(c, "#2A3448"); rrect(c, -200, -760, 400, 90, 18); c.fill()
    label(c, o.get("head", "ATM · 24/7"), 0, -702, 36, C["yel"], HEADF, shadow=False)
    scol = C["red"] if (alert and int(t * 4) % 2 == 0) else "#1F6FB8"
    src(c, "#0B0E14"); rrect(c, -150, -640, 300, 210, 12); c.fill()
    src(c, scol); rrect(c, -136, -626, 272, 182, 8); c.fill()
    label(c, o.get("text", "ВЫДАЧА"), 0, -520, 40, "#FFFFFF", HEADF, shadow=False)
    src(c, "#1A2130"); rrect(c, -130, -400, 260, 150, 10); c.fill()                     # keypad
    for r_ in range(3):
        for k in range(3):
            src(c, "#8C97AC"); rrect(c, -110 + k * 80, -388 + r_ * 46, 60, 34, 6); c.fill()
    src(c, "#0B0E14"); rrect(c, -140, -210, 280, 26, 8); c.fill()                       # cash slot
    if o.get("cash"):
        tt = (t % 1.2) if o.get("loop") else t
        k = sm(p(tt, 0.3, 0.5))
        for i in range(3):
            c.save(); c.translate(-10 + i * 10, -197 + k * (80 + i * 10)); c.rotate(math.radians(-3 + i * 3))
            src(c, "#000000", 0.3); c.rectangle(-118, -8, 236, 100); c.fill()
            src(c, C["money"]); c.rectangle(-120, -12, 240, 100); c.fill()
            src(c, _shade(C["money"], -0.3)); c.set_line_width(4); c.rectangle(-108, 0, 216, 76); c.stroke()
            label(c, "€", 0, 52, 44, _shade(C["money"], -0.5), HEADF, shadow=False)
            c.restore()
    c.restore()


PROPS.update(bankcard=pr_bankcard, atm=pr_atm)


# ---- 2027-01-02 crime17: freight-train cargo thefts (Southern California)

_FCOLS = ["#B4472B", "#2E5BBA", "#2F7A4A", "#6C778C", "#C98A2E", "#7A2E5A", "#3A8C9A", "#8C3A2A"]


def bg_freight(ctx, t, cam, sc):
    """Night freight line on a city edge: sky glow, distant warehouses and a port crane, a long double-stack container
    train on the tracks (ground 1660). sc.moving: the train rolls (default False = stopped); sc.brake: sparks and a red
    glow at the wheels (emergency stop); sc.open: index 0..3 of a visible container standing open with shoe boxes
    inside (None = all closed); sc.crane: False hides the port crane."""
    rnd = random.Random(sc.get("seed", 7))
    with Layer(ctx, cam, 0.1) as c:
        sky(c, "#060A16", "#24304E"); stars(c, t, 50, 800, seed=5)
        glow(c, W * 0.7, 1250, 700, "#E08A3A", 0.12)
    with Layer(ctx, cam, 0.3) as c:
        src(c, "#121A2E")
        x = -400
        while x < W + 400:
            w = rnd.randint(160, 300); h = rnd.randint(90, 200)
            c.rectangle(x, 1230 - h, w, h + 200); c.fill()
            x += w + rnd.randint(10, 40)
        if sc.get("crane", True):
            src(c, "#1B2742"); c.set_line_width(16)
            cx = W * 0.78
            c.move_to(cx - 90, 1230); c.line_to(cx - 90, 760); c.move_to(cx + 90, 1230); c.line_to(cx + 90, 760)
            c.move_to(cx - 330, 770); c.line_to(cx + 250, 770); c.move_to(cx - 90, 880); c.line_to(cx + 90, 880); c.stroke()
            src(c, C["red"], 0.6 + 0.4 * math.sin(t * 3)); c.arc(cx + 240, 760, 9, 0, 6.3); c.fill()
    with Layer(ctx, cam, 0.55) as c:
        src(c, "#0B1122"); c.rectangle(-400, 1290, W + 800, 400); c.fill()
        for k in range(-2, 8):                                                  # catenary-style poles / lamps
            px = k * 300 + 60
            src(c, "#1A2236"); c.rectangle(px, 980, 10, 330); c.fill()
            src(c, "#FFD27A"); c.arc(px + 5, 985, 10, 0, 6.3); c.fill(); glow(c, px + 5, 985, 90, C["warm"], 0.18)
    with Layer(ctx, cam, 0.8) as c:
        off = (t * 420) % 760 if sc.get("moving") else 0
        if sc.get("brake"):
            off = 0
        base = 1545
        opened = sc.get("open")
        for i in range(-2, 5):
            x = i * 760 - off - 120
            # well car
            src(c, "#1B2030"); c.rectangle(x, base - 70, 730, 60); c.fill()
            src(c, "#2A3145"); c.rectangle(x, base - 70, 730, 10); c.fill()
            for wx in (x + 70, x + 150, x + 580, x + 660):
                src(c, "#05070C"); c.arc(wx, base - 6, 34, 0, 6.3); c.fill()
                src(c, "#3A4560"); c.arc(wx, base - 6, 12, 0, 6.3); c.fill()
                if sc.get("brake"):
                    glow(c, wx, base + 10, 70, C["red"], 0.35 + 0.2 * math.sin(t * 20 + wx))
            # two stacked containers
            for lvl in range(2):
                col = _FCOLS[(i * 3 + lvl * 5 + 17) % len(_FCOLS)]
                cy = base - 70 - (lvl + 1) * 190
                src(c, col); c.rectangle(x + 15, cy, 700, 186); c.fill()
                src(c, "#000000", 0.22)
                for kk in range(27):
                    c.rectangle(x + 35 + kk * 26, cy + 10, 6, 166); c.fill()
                src(c, "#000000", 0.35); c.rectangle(x + 15, cy, 700, 12); c.fill()
                idx = i
                if opened is not None and lvl == 0 and idx == opened:
                    # open side: dark inside with shoe boxes
                    src(c, "#07090F"); c.rectangle(x + 200, cy + 14, 330, 166); c.fill()
                    for r in range(3):
                        for k in range(5):
                            bx = x + 212 + k * 63; by = cy + 124 - r * 52
                            src(c, "#E0642A"); c.rectangle(bx, by, 58, 48); c.fill()
                            src(c, "#FFFFFF", 0.85); c.rectangle(bx, by + 8, 58, 5); c.fill()
                    glow(c, x + 365, cy + 100, 200, C["warm"], 0.25)
                    src(c, mix(col, "#000000", 0.3)); c.rectangle(x + 530, cy + 8, 90, 178); c.fill()
        if sc.get("brake"):
            for q in range(26):
                sx = (q * 137 + int(t * 60) * 53) % (W + 200) - 100
                ang = -0.3 - (q % 5) * 0.12
                ln = 30 + (q * 29 + int(t * 30)) % 60
                src(c, "#FFD27A", 0.9); c.set_line_width(4)
                c.move_to(sx, base + 10); c.line_to(sx + math.cos(ang) * ln, base + 10 + math.sin(ang) * ln); c.stroke()
    with Layer(ctx, cam, 0.9) as c:
        src(c, "#05080F"); c.rectangle(-400, 1550, W + 800, 700); c.fill()
        src(c, "#4A5570"); c.rectangle(-400, 1552, W + 800, 7); c.fill(); c.rectangle(-400, 1585, W + 800, 7); c.fill()
        src(c, "#2A2118")
        for k in range(-20, 40):
            c.rectangle(k * 60 - (0 if not sc.get("moving") or sc.get("brake") else (t * 420) % 60), 1562, 30, 22); c.fill()
        src(c, "#0A0F1A"); c.rectangle(-400, 1600, W + 800, 700); c.fill()


def pr_shoebox(c, x, y, s, t, o):
    """Stack of orange sneaker boxes (generic, no logo; a white sneaker pictogram); y = bottom. o.n: boxes in the
    bottom row (default 4); o.rows (default 3); o.fall: the top boxes tumble down in a loop; o.text: red tag above."""
    n = int(o.get("n", 4)); rows = int(o.get("rows", 3))
    c.save(); c.translate(x, y); c.scale(s, s)
    src(c, "#000000", 0.45); c.save(); c.scale(1, 0.12); c.arc(0, 0, n * 95, 0, 6.3); c.fill(); c.restore()
    bw, bh = 180, 100

    def box(bx, by, rot=0.0):
        c.save(); c.translate(bx + bw / 2, by + bh / 2); c.rotate(rot)
        src(c, "#E0642A"); c.rectangle(-bw / 2 + 3, -bh / 2, bw - 6, bh - 4); c.fill()
        src(c, "#B84A1A"); c.rectangle(-bw / 2 + 3, -bh / 2, bw - 6, 22); c.fill()
        src(c, "#FFFFFF", 0.92)
        c.move_to(-40, 20); c.line_to(-40, -2); c.curve_to(-20, -2, -8, 6, 0, 12); c.line_to(40, 14); c.curve_to(48, 16, 48, 26, 40, 26)
        c.line_to(-40, 26); c.close_path(); c.fill()
        c.restore()
    for r in range(rows):
        m = n - (r % 2)
        for i in range(m):
            bx = -m * bw / 2 + i * bw; by = -(r + 1) * bh
            if o.get("fall") and r == rows - 1:
                k = (t * 0.9 + i * 0.3) % 1.0
                box(bx + k * 60 * (1 if i % 2 else -1), by + k * k * (rows - 1) * bh, k * 1.2 * (1 if i % 2 else -1))
            else:
                box(bx, by)
    if o.get("text"):
        tw = 260; top = -rows * bh
        src(c, C["red"]); rrect(c, -tw / 2, top - 100, tw, 72, 10); c.fill()
        label(c, o["text"], 0, top - 64, 44, "#FFFFFF", LABF, shadow=False)
    c.restore()


BGS.update(freight=bg_freight)
GROUND.update(freight=1660)
PROPS.update(shoebox=pr_shoebox)


# ---- 2027-01-02 crime21: fake helicopter rescues near Everest (Nepal)

def bg_himalaya(ctx, t, cam, sc):
    """Night Himalaya: moonlit snowy peaks, a big pyramid peak in the middle, prayer flags and a few glowing tents of a
    trekking camp on a snowy plateau (ground 1660). sc.tents: False hides the camp; sc.wind: blowing snow streaks."""
    with Layer(ctx, cam, 0.05) as c:
        sky(c, "#040816", "#1E3260"); stars(c, t, 120, 1000, seed=11); moon(c, 820, 360, 70)
    with Layer(ctx, cam, 0.2) as c:
        # far range
        src(c, "#22345E")
        c.move_to(-400, 1250)
        pts = [(-300, 980), (-120, 1090), (60, 900), (220, 1040), (420, 860), (640, 1020), (860, 880), (1060, 1000), (1300, 900), (1500, 1250)]
        for x, y in pts:
            c.line_to(x, y)
        c.close_path(); c.fill()
        src(c, "#DCE6F8", 0.55)
        for (x, y) in pts[1:-1]:
            c.move_to(x - 55, y + 60); c.line_to(x, y); c.line_to(x + 55, y + 60); c.close_path(); c.fill()
    with Layer(ctx, cam, 0.35) as c:
        # main pyramid peak with snow and a plume
        src(c, "#2B3F6B")
        c.move_to(40, 1400); c.line_to(540, 640); c.line_to(1040, 1400); c.close_path(); c.fill()
        src(c, "#1B2A4C"); c.move_to(540, 640); c.line_to(1040, 1400); c.line_to(640, 1400); c.close_path(); c.fill()
        src(c, "#EEF3FF")
        c.move_to(540, 640); c.line_to(430, 810); c.line_to(480, 790); c.line_to(520, 840); c.line_to(560, 790); c.line_to(610, 830)
        c.line_to(650, 810); c.close_path(); c.fill()
        for k in range(7):
            u = ((t * 0.15 + k / 7.0) % 1.0)
            src(c, "#EEF3FF", 0.14 * (1 - u)); c.arc(560 + u * 360, 650 - u * 40, 30 + u * 60, 0, 6.3); c.fill()
    with Layer(ctx, cam, 0.6) as c:
        src(c, "#C9D6EE"); c.move_to(-400, 1500); c.curve_to(200, 1380, 700, 1440, W + 400, 1390); c.line_to(W + 400, 2400)
        c.line_to(-400, 2400); c.close_path(); c.fill()
        src(c, "#8FA3C8", 0.5); c.move_to(-400, 1560); c.curve_to(300, 1500, 800, 1560, W + 400, 1500); c.line_to(W + 400, 2400)
        c.line_to(-400, 2400); c.close_path(); c.fill()
        # prayer flags
        cols = ["#2E6BFF", "#FFFFFF", "#E0342A", "#2FA84F", "#F2C230"]
        src(c, "#3A4766"); c.set_line_width(3); c.move_to(-60, 1330); c.curve_to(300, 1420, 700, 1420, W + 60, 1300); c.stroke()
        for k in range(18):
            u = k / 17.0
            x = -60 + u * (W + 120); y = 1330 + math.sin(u * math.pi) * 85 - u * 30
            sw = 6 * math.sin(t * 4 + k)
            src(c, cols[k % 5], 0.9); c.move_to(x, y); c.line_to(x + 34, y + sw * 0.3); c.line_to(x + 30 + sw, y + 44); c.line_to(x - 4 + sw, y + 42)
            c.close_path(); c.fill()
        if sc.get("tents", True):
            for tx, tc in ((180, "#E07A2A"), (430, "#F2C230"), (820, "#E0342A")):
                src(c, tc); c.move_to(tx - 90, 1520); c.line_to(tx, 1420); c.line_to(tx + 90, 1520); c.close_path(); c.fill()
                src(c, "#000000", 0.35); c.move_to(tx, 1420); c.line_to(tx + 90, 1520); c.line_to(tx + 10, 1520); c.close_path(); c.fill()
                glow(c, tx, 1490, 110, C["warm"], 0.22)
    if sc.get("wind") or "snow" in sc.get("fx", []):
        with Layer(ctx, cam, 0.95) as c:
            src(c, "#FFFFFF", 0.35); c.set_line_width(3)
            for q in range(40):
                x = (q * 97 - t * 500) % (W + 400) - 200; y = (q * 181) % 1700 + 100
                c.move_to(x, y); c.line_to(x + 60, y + 8); c.stroke()


def pr_heli(c, x, y, s, t, o):
    """Rescue helicopter, side view, spinning rotor and blinking lights; y = skid line. o.dir: 1 faces right; o.fly: px/s
    horizontal drift (loops); o.light: searchlight cone down; o.cross: red cross on the tail boom (default True);
    o.text: label on the cabin."""
    d = o.get("dir", 1)
    if o.get("fly"):
        x = ((x + o["fly"] * t * d) + 450) % (W + 900) - 450
    bob = 10 * math.sin(t * 2.2)
    c.save(); c.translate(x, y + bob); c.scale(s * d, s)
    if o.get("light"):
        g = cairo.LinearGradient(0, 0, 0, 900)
        g.add_color_stop_rgba(0, *rgb("#FFF3C4", 0.45)); g.add_color_stop_rgba(1, *rgb("#FFF3C4", 0))
        c.move_to(60, -40); c.line_to(-220, 900); c.line_to(420, 900); c.line_to(120, -40); c.close_path(); c.set_source(g); c.fill()
    # skids
    src(c, "#1A2236"); c.set_line_width(12)
    c.move_to(-170, 0); c.line_to(190, 0); c.stroke()
    c.move_to(-110, 0); c.line_to(-90, -50); c.move_to(110, 0); c.line_to(90, -50); c.stroke()
    # tail boom
    src(c, "#E8ECF4"); c.move_to(-120, -140); c.line_to(-470, -170); c.line_to(-470, -150); c.line_to(-120, -95); c.close_path(); c.fill()
    src(c, "#C8342A"); c.move_to(-470, -170); c.line_to(-520, -260); c.line_to(-480, -260); c.line_to(-440, -165); c.close_path(); c.fill()
    # tail rotor
    c.save(); c.translate(-490, -215); c.rotate(t * 30); src(c, "#CCD6EA", 0.7); c.rectangle(-5, -55, 10, 110); c.fill(); c.restore()
    # cabin
    src(c, "#C8342A"); c.move_to(-160, -60); c.curve_to(-180, -190, -60, -230, 60, -225); c.curve_to(190, -220, 250, -150, 240, -80)
    c.curve_to(235, -55, 200, -50, 160, -50); c.line_to(-140, -50); c.close_path(); c.fill()
    src(c, "#FFFFFF"); c.rectangle(-150, -105, 380, 14); c.fill()
    src(c, "#1F3766"); c.move_to(110, -200); c.curve_to(190, -195, 235, -145, 232, -100); c.line_to(110, -100); c.close_path(); c.fill()
    src(c, "#2C4A80"); rrect(c, -60, -190, 120, 80, 10); c.fill()
    if o.get("cross", True):
        src(c, "#FFFFFF"); c.arc(-300, -158, 26, 0, 6.3); c.fill()
        src(c, "#C8342A"); c.rectangle(-306, -176, 12, 36); c.fill(); c.rectangle(-318, -164, 36, 12); c.fill()
    # mast + main rotor (blurred disc)
    src(c, "#1A2236"); c.rectangle(-10, -260, 24, 40); c.fill()
    c.save(); c.translate(2, -262); c.scale(1, 0.09)
    src(c, "#DDE6F8", 0.18); c.arc(0, 0, 420, 0, 6.3); c.fill()
    ang = t * 22
    for k in range(2):
        c.save(); c.rotate(ang + k * math.pi / 2); src(c, "#DDE6F8", 0.55); c.rectangle(-420, -14, 840, 28); c.fill(); c.restore()
    c.restore()
    on = (t * 2) % 1 < 0.3
    glow(c, -520, -262, 40, C["red"], 0.9 if on else 0.2); glow(c, 0, -40, 30, "#7FD6FF", 0.5 if not on else 0.1)
    if o.get("text"):
        label(c, o["text"], 40, -60, 34, "#FFFFFF", LABF, shadow=False)
    c.restore()


def pr_invoice(c, x, y, s, t, o):
    """A paper bill: title line, a few item lines and a big total; y = bottom. o.text: big total (e.g. "$12 000");
    o.sub: header (default «СЧЁТ»); o.n: how many identical bills fanned out (1–5); o.fake: red «ФАЛЬШИВКА»-style
    stripe with that text."""
    n = max(1, min(5, int(o.get("n", 1))))
    c.save(); c.translate(x, y); c.scale(s, s)
    for i in range(n):
        k = i - (n - 1) / 2.0
        c.save(); c.translate(k * 120, 0); c.rotate(k * 0.12 + 0.02 * math.sin(t * 1.5 + i))
        src(c, "#000000", 0.35); rrect(c, -150 + 10, -460 + 12, 300, 460, 10); c.fill()
        src(c, "#F4EFE2"); rrect(c, -150, -460, 300, 460, 10); c.fill()
        src(c, "#C8342A"); c.rectangle(-150, -460, 300, 70); c.fill()
        label(c, o.get("sub", "СЧЁТ"), 0, -412, 34, "#FFFFFF", LABF, shadow=False)
        src(c, "#9AA3B5")
        for r in range(5):
            c.rectangle(-115, -350 + r * 44, 150 + (r * 37) % 80, 12); c.fill()
        src(c, "#1B2A47"); c.rectangle(-120, -120, 240, 4); c.fill()
        label(c, o.get("text", "$"), 0, -60, 52, "#1B2A47", LABF, shadow=False)
        c.restore()
    if o.get("fake"):
        c.save(); c.rotate(-0.18); src(c, C["red"], 0.92); c.rectangle(-330, -300, 660, 90); c.fill()
        label(c, o["fake"], 0, -240, 56, "#FFFFFF", LABF, shadow=False); c.restore()
    c.restore()


BGS.update(himalaya=bg_himalaya)
GROUND.update(himalaya=1660)
PROPS.update(heli=pr_heli, invoice=pr_invoice)
