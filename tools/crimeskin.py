"""«Crime» skin for the 2D toon theme (user's choice 2026-12-16, Instagram AND YouTube).

On top of toon.py it adds:
  - cover as a CASE FILE: manila folder «ДЕЛО № YYYY-MMDD», a polaroid with the cover illustration, typed lines,
    a red status stamp (cover "status", default «РАССЛЕДУЕТСЯ»), big hook headline and a police tape;
  - on every shot: a yellow «ОПАСНО · НЕ ПЕРЕСЕКАТЬ» police tape in the top-right corner, a small typed case line
    top-left, chapter stickers become evidence tags («ЭПИЗОД / №1 · БИЛЕТ»), red/blue police lights on mood "danger";
  - the silent «ЧАСТЬ 2 →» end card gets the tape too.
Subtitles stay Montserrat Black. Set "skin": "plain" in an episode to switch it off.
Typewriter font: PT Mono (tools/fonts/PTM55FT.ttf, OFL, has Cyrillic).
"""
import math, random, re
import cairo
import engine as E
import toon as T
from engine import p, eo

W, H = 1080, 1920
MONO = "PT Mono"
_orig = {"shot": T.s_shot, "cover": T.s_cover, "next": T.s_next}


def on():
    ep = E.CURRENT_EP or {}
    return ep.get("skin", "crime") == "crime"


def tape(c, x0, y0, ang, t=0.0, text="ОПАСНО · НЕ ПЕРЕСЕКАТЬ · ", L=2300, h=84, a=1.0):
    c.save(); c.translate(x0, y0); c.rotate(math.radians(ang)); c.translate(0, 4 * math.sin(t * 3))
    c.set_source_rgba(0, 0, 0, 0.35 * a); c.rectangle(-L / 2 + 8, -h / 2 + 12, L, h); c.fill()
    T.src(c, "#F7C600", a); c.rectangle(-L / 2, -h / 2, L, h); c.fill()
    T.src(c, "#111111", a); c.rectangle(-L / 2, -h / 2, L, 7); c.fill(); c.rectangle(-L / 2, h / 2 - 7, L, 7); c.fill()
    T.face(c, "Montserrat Black", 38); w = c.text_extents(text).x_advance
    x = -L / 2 - (t * 60) % w
    while x < L / 2:
        c.move_to(x, 14); c.text_path(text); x += w
    T.src(c, "#111111", a); c.fill()
    c.restore()


def tag(c, x, y, text, head="ЭПИЗОД", rot=-6, t=0.0, s=1.0, t0=0.0):
    k = T.pop(t, t0, 0.3)
    if k < 0.01 or not text:
        return
    T.face(c, "Montserrat Black", 44)
    w = max(330, c.text_extents(text).x_advance + 120); h = 120
    c.save(); c.translate(x, y); c.rotate(math.radians(rot + 2 * math.sin(t * 1.4))); c.scale(k * s, k * s)
    c.set_source_rgba(0, 0, 0, 0.35)
    c.move_to(-w / 2 + 46, -h / 2 + 10); c.line_to(w / 2 + 6, -h / 2 + 10); c.line_to(w / 2 + 6, h / 2 + 10)
    c.line_to(-w / 2 + 46, h / 2 + 10); c.line_to(-w / 2 + 6, 10); c.close_path(); c.fill()
    T.src(c, "#E9D9A6")
    c.move_to(-w / 2 + 40, -h / 2); c.line_to(w / 2, -h / 2); c.line_to(w / 2, h / 2); c.line_to(-w / 2 + 40, h / 2)
    c.line_to(-w / 2, 0); c.close_path(); c.fill()
    T.src(c, "#B08D3C"); c.arc(-w / 2 + 38, 0, 12, 0, 6.3); c.fill(); T.src(c, "#2A2118"); c.arc(-w / 2 + 38, 0, 6, 0, 6.3); c.fill()
    c.set_line_width(3); T.src(c, "#C9B98A"); c.move_to(-w / 2 + 38, 0)
    c.curve_to(-w / 2 - 30, -40, -w / 2 - 60, 30, -w / 2 - 120, -10); c.stroke()
    T.src(c, "#B3261E"); c.rectangle(-w / 2 + 70, -h / 2 + 14, w - 90, 6); c.fill()
    T.label(c, head, 30, -12, 30, "#6B5A2E", MONO, shadow=False)
    T.label(c, text, 30, 36, 44, "#1A1410", "Montserrat Black", shadow=False)
    c.restore()


def chapter_text(s):
    """«1. БИЛЕТ» -> «№1 · БИЛЕТ»."""
    m = re.match(r"\s*(\d+)\s*[.)]\s*(.*)", s)
    return f"№{m.group(1)} · {m.group(2)}" if m else s


def police_lights(c, t, a=0.33):
    on_ = (t * 2.5) % 1 < 0.5
    for x, col in ((0, "#E5262A" if on_ else "#2E6BFF"), (W, "#2E6BFF" if on_ else "#E5262A")):
        g = cairo.RadialGradient(x, 300, 0, x, 300, 900)
        g.add_color_stop_rgba(0, *T.rgb(col, a)); g.add_color_stop_rgba(1, 0, 0, 0, 0)
        c.set_source(g); c.paint()


def case_no(ep):
    sub = ""
    for sc in ep.get("scenes", []):
        if sc.get("type") == "cover":
            sub = sc.get("subtitle", ""); break
    m = re.search(r"(\d{1,2})\.(\d{1,2})\.(\d{4})", sub)
    if m:
        return f"{m.group(3)}-{int(m.group(2)):02d}{int(m.group(1)):02d}"
    m = re.search(r"(19|20)\d\d", sub)
    n = sum(ord(ch) for ch in ep.get("title", "")) % 900 + 100
    return f"{m.group(0) if m else '2026'}-{n}"


def case_line(ep):
    return f"ДЕЛО № {case_no(ep)}"


# ---------------------------------------------------------------- scenes

def s_shot(ctx, t, c):
    if not on():
        return _orig["shot"](ctx, t, c)
    sc = c.sc; Tt = c.T; ep = E.CURRENT_EP
    T.draw_world(ctx, t, Tt, sc)
    if sc.get("mood") == "danger":
        police_lights(ctx, t)
    tape(ctx, 800, 190, 27, t)
    T.label(ctx, case_line(ep), 44, 104, 30, "#E9D9A6", MONO, align="l", stroke=5)
    T.draw_info(ctx, sc.get("info"), t, Tt, sc)
    if sc.get("sticker"):
        tag(ctx, 330, sc.get("sticker_y", 0.12) * H, chapter_text(sc["sticker"]), t=t)
    if sc.get("stamp"):
        T.stamp(ctx, sc["stamp"], t, sc.get("_stamp_t", 0.35), y=sc.get("stamp_y", 0.33) * H)
    if sc.get("sticker") and t < 0.08:
        ctx.set_source_rgba(1, 1, 1, 0.25 * (1 - t / 0.08)); ctx.paint()


def s_cover(ctx, t, c):
    if not on():
        return _orig["cover"](ctx, t, c)
    sc = c.sc; Tt = c.T; ep = E.CURRENT_EP
    # desk
    g = cairo.LinearGradient(0, 0, 0, H); g.add_color_stop_rgb(0, 0.10, 0.08, 0.06); g.add_color_stop_rgb(1, 0.04, 0.03, 0.02)
    ctx.set_source(g); ctx.paint()
    rnd = random.Random(3)
    for _ in range(220):
        T.src(ctx, "#2A2118", 0.6); ctx.rectangle(rnd.uniform(0, W), rnd.uniform(0, H), rnd.uniform(60, 300), 2); ctx.fill()
    T.glow(ctx, 760, 520, 900, "#FFB547", 0.22)
    # folder slides up
    k = eo(p(t, 0.0, 0.35)); dy = (1 - k) * 500
    ctx.save(); ctx.translate(540, 1180 + dy); ctx.rotate(math.radians(-3))
    T.src(ctx, "#000000", 0.4); T.rrect(ctx, -416, -542, 860, 1100, 18); ctx.fill()
    T.src(ctx, "#B8935A"); T.rrect(ctx, -430, -620, 330, 90, 14); ctx.fill()
    T.src(ctx, "#C9A86A"); T.rrect(ctx, -430, -560, 860, 1100, 18); ctx.fill()
    ctx.save(); ctx.rotate(math.radians(2)); T.src(ctx, "#E9E4D8"); ctx.rectangle(-360, -520, 720, 980); ctx.fill(); ctx.restore()
    T.label(ctx, case_line(ep), -405, -575, 38, "#3A2A12", MONO, align="l", shadow=False)
    place = (sc.get("subtitle", "").split("·")[0]).strip().upper()
    line = " · ".join(x for x in (ep.get("title", "").upper(), place) if x)
    fs = 30
    while fs > 18 and T.tw(ctx, line, MONO, fs) > 620:
        fs -= 1
    T.label(ctx, line, -300, 130, fs, "#2A2A2A", MONO, align="l", shadow=False)
    for i in range(9):
        T.src(ctx, "#59606E", 0.7); ctx.rectangle(-300, 170 + i * 34, 520 - (i % 3) * 90, 8); ctx.fill()
    # polaroid with the cover illustration
    kp = eo(p(t, 0.12, 0.35))
    if kp > 0.01:
        ps = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H); pc = cairo.Context(ps)
        T.draw_world(pc, t, Tt, sc)
        ctx.save(); ctx.translate(-60, -260 - (1 - kp) * 120); ctx.rotate(math.radians(4 + (1 - kp) * 10))
        T.src(ctx, "#000000", 0.35 * kp); ctx.rectangle(-240, -286, 500, 600); ctx.fill()
        T.src(ctx, "#F4F1EA", kp); ctx.rectangle(-250, -300, 500, 600); ctx.fill()
        ctx.save(); ctx.rectangle(-220, -270, 440, 460); ctx.clip(); ctx.translate(-220, -270); ctx.scale(440 / W, 440 / W)
        ctx.translate(0, -560); ctx.set_source_surface(ps, 0, 0); ctx.paint_with_alpha(kp); ctx.restore()
        T.label(ctx, "ВЕЩДОК № 1", 0, 250, 30, "#3A3A3A", MONO, kp, shadow=False)
        ctx.restore()
    ctx.set_line_width(10); T.src(ctx, "#9AA3B5"); ctx.move_to(-120, -575); ctx.line_to(-120, -470); ctx.stroke()
    ctx.restore()
    T.stamp(ctx, sc.get("status", "РАССЛЕДУЕТСЯ"), t, 0.6, x=700, y=1560, size=70, rot=-14)
    # headline
    q = lambda d: eo(p(t, d, 0.2))
    T.label(ctx, "ОСНОВАНО НА РЕАЛЬНЫХ СОБЫТИЯХ", 540, 120, 28, "#DDE3EE", T.LABF, q(0), spacing=5)
    lines = [l.strip() for l in sc.get("hook", ep.get("title", "")).upper().split("|")][:2]
    size = 150
    while size > 70 and max(T.tw(ctx, l, T.HEADF, size) for l in lines) > 980:
        size -= 4
    y = 160 + size * 0.95
    for i, l in enumerate(lines):
        s_ = T.pop(t, 0.04 + 0.06 * i, 0.28)
        if s_ >= 0.01:
            ctx.save(); ctx.translate(540, y - size * 0.35); ctx.scale(s_, s_); ctx.translate(-540, -(y - size * 0.35))
            T.label(ctx, l, 540, y, size, "#FFFFFF" if (i == 0 and len(lines) > 1) else T.C["yel"], T.HEADF, min(1, s_ * 2), stroke=10)
            ctx.restore()
        y += size
    tape(ctx, 540 - (1 - q(0.1)) * 1200, y - size * 0.35 + 60, -6, t)
    if sc.get("subtitle"):
        T.label(ctx, sc["subtitle"], 540, 1840, 34, "#E9D9A6", MONO, q(0.2), stroke=6)


def s_next(ctx, t, c):
    if not on():
        return _orig["next"](ctx, t, c)
    _orig["next"](ctx, t, c)
    tape(ctx, 540, 640, -8, t)
    tape(ctx, 540, 1180, 6, t + 3)


E.SCENES.update(shot=s_shot, cover=s_cover, next=s_next)

# cover stamp gets its thud
_events_for = T.events_for


def events_for(ep, offs, timing):
    ev = _events_for(ep, offs, timing)
    if ep.get("skin", "crime") == "crime":
        for sc, o in zip(ep["scenes"], offs):
            if sc["type"] == "cover":
                ev.append((o + 0.6, "stamp"))
    return ev


T.events_for = events_for
