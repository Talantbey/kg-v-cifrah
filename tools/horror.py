"""Horror theme (episode "theme": "horror") for night.mare.share: one story told in 3 parts.

Episode (one part) fields: "title", "part" (1..3), "parts_total" (3), "audio": "horror", "speed".
Scenes:
  htitle — story title card over a dark blurred picture: {"image": "horror/<key>"}
  hstory — full-screen picture with slow Ken Burns, grain, vignette, fog, flicker:
           {"image": "horror/<key>", "pan": "in|out|left|right|up|down"}
  hend   — black card: {"text": "Продолжение — в части 2" | "Конец"}; photo credits at the bottom.
Pictures live in assets/photos/horror/<key>/full.jpg (see tools/photos.py ... --full).
"""
import os, io, math, json, random
import numpy as np
import cairo
import engine as E
from engine import p, eo, eob, hexc, text, wrap, fit, tw

PHOTO_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "photos")
RED = "#E11D2A"
SERIF = "Lora"

E.THEMES["horror"] = dict(BG1="#000000", BG2="#000000", CARD="#111111", GOLD=RED, DARK="#FFFFFF", MUTED="#A3A3A3",
                          TEXT="#F1F1F1", PAL={"gold": RED, "teal": "#6B7280", "red": RED, "grey": "#4B5563",
                                                "blue": "#1F2937", "violet": "#4C1D95", "green": "#14532D",
                                                "orange": "#9A3412", "white": "#F1F1F1", "muted": "#A3A3A3"})
E.NO_HEADER.update({"htitle", "hstory", "hend"})
_S = {}


def img_path(key):
    p_ = os.path.join(PHOTO_DIR, key, "full.jpg")
    return p_ if os.path.exists(p_) else None


TITLE_FONT = "Oswald"
SUB_FONT = "Inter Black"
UI_FONT = "Inter"
UI_B = "Inter Bold"
YEL1, YEL2 = "#FFE066", "#FF9F1C"   # yellow -> orange gradient used for titles


def graded(key, blur=0, dark=1.0, focus=0.5):
    """Cover-cropped (25% margin for panning) cinematic grade: slightly muted colours, S-curve contrast,
    teal shadows / warm highlights. focus: 0 = keep the left part of a wide picture, 1 = the right part."""
    ck = (key, blur, dark, focus)
    if ck in _S:
        return _S[ck]
    from PIL import Image, ImageFilter
    path = img_path(key)
    if not path:
        _S[ck] = None
        return None
    im = Image.open(path).convert("RGB")
    W2, H2 = int(E.W * 1.25), int(E.H * 1.25)
    sc = max(W2 / im.width, H2 / im.height)
    im = im.resize((max(W2, int(im.width * sc)), max(H2, int(im.height * sc))), Image.LANCZOS)
    l, t = int((im.width - W2) * focus), (im.height - H2) // 2
    im = im.crop((l, t, l + W2, t + H2))
    if blur:
        im = im.filter(ImageFilter.GaussianBlur(blur))
    a = np.asarray(im).astype(np.float32) / 255
    lum = a @ np.array([0.299, 0.587, 0.114], np.float32)
    # lift very dark pictures a little so something is visible
    m = float(lum.mean())
    if m < 0.28:
        g = np.log(0.30) / np.log(max(m, 0.03))
        a = a ** min(g, 1.0) if g < 1 else a
        a = np.clip(a ** 0.85, 0, 1) if m < 0.12 else a
        lum = a @ np.array([0.299, 0.587, 0.114], np.float32)
    a = lum[..., None] + (a - lum[..., None]) * 0.85
    a = np.clip((a - 0.5) * 1.15 + 0.5, 0, 1)
    sh, hi = ((1 - lum) ** 2)[..., None], (lum ** 2)[..., None]
    a = a + sh * np.array([-0.03, 0.025, 0.05], np.float32) + hi * np.array([0.09, 0.035, -0.05], np.float32)
    a = np.clip(a * 0.95 * dark, 0, 1)
    im = Image.fromarray((a * 255).astype(np.uint8))
    buf = io.BytesIO(); im.save(buf, "PNG"); buf.seek(0)
    _S[ck] = cairo.ImageSurface.create_from_png(buf)
    return _S[ck]


def grain_surfaces():
    if "grain" not in _S:
        rnd = np.random.default_rng(7); out = []
        for _ in range(4):
            n = rnd.integers(0, 255, (480, 270), dtype=np.uint8)
            a = np.full((480, 270), 16, np.uint8)
            arr = np.dstack([n, n, n, a]).astype(np.uint16)
            arr[..., :3] = arr[..., :3] * arr[..., 3:4] // 255  # premultiply
            arr = arr.astype(np.uint8)[..., [2, 1, 0, 3]].copy()
            s = cairo.ImageSurface.create_for_data(memoryview(arr), cairo.FORMAT_ARGB32, 270, 480)
            out.append((s, arr))
        _S["grain"] = out
    return _S["grain"]


def vgrad(ctx, y0, y1, a0, a1):
    g = cairo.LinearGradient(0, y0, 0, y1)
    g.add_color_stop_rgba(0, 0, 0, 0, a0); g.add_color_stop_rgba(1, 0, 0, 0, a1)
    ctx.rectangle(0, min(y0, y1), E.W, abs(y1 - y0)); ctx.set_source(g); ctx.fill()


def overlay(ctx, t, T, tg, top=0.55, bottom=0.6):
    # round "lens" vignette like cinematic true-crime covers
    vg = cairo.RadialGradient(540, 930, 430, 540, 930, 1080)
    vg.add_color_stop_rgba(0, 0, 0, 0, 0); vg.add_color_stop_rgba(0.6, 0, 0, 0, 0.35); vg.add_color_stop_rgba(1, 0, 0, 0, 0.92)
    ctx.set_source(vg); ctx.paint()
    if top:
        vgrad(ctx, 0, 520, top, 0)
    if bottom:
        vgrad(ctx, 1150, 1920, 0, bottom)
    g, _ = grain_surfaces()[int(tg * 24) % 4]
    ctx.save(); ctx.scale(4, 4); ctx.set_source(cairo.SurfacePattern(g)); ctx.get_source().set_filter(cairo.FILTER_NEAREST)
    ctx.paint(); ctx.restore()


def picture(ctx, key, t, T, pan="in", blur=0, dark=1.0, a=1.0, focus=0.5):
    s = graded(key, blur, dark, focus)
    if s is None:
        return False
    k = p(t, 0, max(T, 0.1))
    w, h = s.get_width(), s.get_height()
    z0, z1, dx, dy = 1.0, 1.0, 0.0, 0.0
    if pan == "in":
        z0, z1 = 0.82, 0.94
    elif pan == "out":
        z0, z1 = 0.94, 0.82
    else:
        z0 = z1 = 0.86
        m = 0.06
        dx = {"left": m, "right": -m}.get(pan, 0) * (k - 0.5) * 2
        dy = {"up": m, "down": -m}.get(pan, 0) * (k - 0.5) * 2
    z = z0 + (z1 - z0) * k
    ctx.save(); ctx.translate(540 + dx * E.W, 960 + dy * E.H); ctx.scale(z, z); ctx.translate(-w / 2, -h / 2)
    ctx.set_source_surface(s, 0, 0); ctx.get_source().set_filter(cairo.FILTER_GOOD); ctx.paint_with_alpha(a)
    ctx.restore()
    return True


# ---------------- typography ----------------

def _face(ctx, family, size):
    bold = family in (TITLE_FONT, UI_B)
    ctx.select_font_face(UI_FONT if family == UI_B else family, cairo.FONT_SLANT_NORMAL,
                         cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(size)


def twf(ctx, s, size, family, spacing=0):
    _face(ctx, family, size)
    return ctx.text_extents(s).x_advance + spacing * max(len(s) - 1, 0)


def fitf(ctx, s, size, maxw, family, minsize=20, spacing=0):
    while size > minsize and twf(ctx, s, size, family, spacing) > maxw:
        size -= 2
    return size


def wrapf(ctx, s, size, maxw, family):
    words, lines, cur = s.split(" "), [], ""
    for wd in words:
        trial = (cur + " " + wd).strip()
        if twf(ctx, trial, size, family) > maxw and cur:
            lines.append(cur); cur = wd
        else:
            cur = trial
    lines.append(cur)
    if len(lines) == 2:  # balance two lines
        best = None
        for k in range(1, len(words)):
            a_, b_ = " ".join(words[:k]), " ".join(words[k:])
            m = max(twf(ctx, a_, size, family), twf(ctx, b_, size, family))
            if m <= maxw and (best is None or m < best[0]):
                best = (m, [a_, b_])
        if best:
            lines = best[1]
    return lines


def _path(ctx, s, x0, y, spacing):
    if spacing:
        cx = x0
        for ch in s:
            ctx.move_to(cx, y); ctx.text_path(ch); cx += ctx.text_extents(ch).x_advance + spacing
    else:
        ctx.move_to(x0, y); ctx.text_path(s)


def ttext(ctx, s, x, y, size, color, family=TITLE_FONT, alpha=1.0, align="c", stroke=0, spacing=0, shadow=0.55, grad=None):
    """Text with soft drop shadow, optional black outline and optional vertical gradient fill (grad=(top, bottom))."""
    if alpha <= 0 or not s:
        return 0
    w = twf(ctx, s, size, family, spacing)
    x0 = x - w / 2 if align == "c" else (x - w if align == "r" else x)
    if shadow:
        for d, aa in ((size * 0.07, shadow * 0.5), (size * 0.035, shadow * 0.5)):
            _path(ctx, s, x0 + d * 0.3, y + d, spacing); ctx.set_source_rgba(0, 0, 0, aa * alpha); ctx.fill()
    _path(ctx, s, x0, y, spacing)
    if stroke:
        ctx.set_line_join(cairo.LINE_JOIN_ROUND); ctx.set_line_width(stroke)
        ctx.set_source_rgba(0, 0, 0, 0.9 * alpha); ctx.stroke_preserve()
    if grad:
        g = cairo.LinearGradient(0, y - size * 0.8, 0, y)
        r0, g0, b0, _ = hexc(grad[0]); r1, g1, b1, _ = hexc(grad[1])
        g.add_color_stop_rgba(0, r0, g0, b0, alpha); g.add_color_stop_rgba(1, r1, g1, b1, alpha)
        ctx.set_source(g)
    else:
        ctx.set_source_rgba(*hexc(color)[:3], alpha)
    ctx.fill()
    return w


def red_pill(ctx, s, cx, cy, a, size=34):
    if a <= 0:
        return
    w = twf(ctx, s, size, SUB_FONT, 3) + 44; h = size * 1.55
    E.rrect(ctx, cx - w / 2, cy - h / 2, w, h, 10); ctx.set_source_rgba(*hexc(RED)[:3], a); ctx.fill()
    ttext(ctx, s, cx, cy + size * 0.36, size, "#FFFFFF", SUB_FONT, a, spacing=3, shadow=0)


def part_label(ep):
    return f"ЧАСТЬ {ep.get('part', 1)}"


def story_tag(ctx, a):
    ep = E.CURRENT_EP
    s = ep.get("title", "").upper()
    ttext(ctx, s, 540, 200, fitf(ctx, s, 62, 940, TITLE_FONT), YEL1, TITLE_FONT, a, stroke=4, grad=(YEL1, YEL2), shadow=0.6)


def h_title(ctx, t, c):
    """Cover: «ОСНОВАНО НА РЕАЛЬНЫХ СОБЫТИЯХ», short red line, big hook headline (white + yellow),
    case title in yellow at the bottom. Everything is visible by 0.4 s (Instagram thumbnail)."""
    sc = c.sc; a = c.out(t); ep = E.CURRENT_EP
    key = sc.get("image")
    if not (key and picture(ctx, key, t, c.T + 1.0, "in", dark=0.95, focus=float(sc.get("focus", 0.5)))):
        ctx.set_source_rgb(0.03, 0.03, 0.04); ctx.paint()
    overlay(ctx, t, c.T, t, top=0.85, bottom=0.9)
    q = lambda d: eo(p(t, d, 0.25)) * a
    ttext(ctx, "ОСНОВАНО НА РЕАЛЬНЫХ СОБЫТИЯХ", 540, 150, 26, "#E6E6E6", UI_B, 0.9 * q(0), spacing=5, shadow=0.4)
    ctx.rectangle(470, 196, 140, 5); ctx.set_source_rgba(*hexc(RED)[:3], q(0.05)); ctx.fill()
    title = ep.get("title", "").upper()
    hook = sc.get("hook", "").upper()
    head = hook or title
    # "|" in the hook forces a line break
    lines = [l.strip() for l in head.split("|")] if "|" in head else wrapf(ctx, head, 150, 960, TITLE_FONT)
    lines = lines[:3]
    size = min(min(fitf(ctx, l, 170, 970, TITLE_FONT) for l in lines), 170)
    lh = size * 1.02
    y = 270 + size * 0.95
    for i, l in enumerate(lines):
        k = eo(p(t, 0.08 + 0.06 * i, 0.3))
        ctx.save(); ctx.translate(540, y - size * 0.4); s_ = 0.92 + 0.08 * k; ctx.scale(s_, s_); ctx.translate(-540, -(y - size * 0.4))
        if i == 0 and len(lines) > 1:
            ttext(ctx, l, 540, y, size, "#FFFFFF", TITLE_FONT, k * a, stroke=6, shadow=0.7)
        else:
            ttext(ctx, l, 540, y, size, YEL1, TITLE_FONT, k * a, stroke=6, shadow=0.7, grad=(YEL1, YEL2))
        ctx.restore()
        y += lh
    if hook:
        ts = fitf(ctx, title, 96, 960, TITLE_FONT)
        ttext(ctx, title, 540, 1700, ts, YEL1, TITLE_FONT, q(0.15), stroke=6, grad=(YEL1, YEL2), shadow=0.7)
        if sc.get("subtitle"):
            sub = sc["subtitle"]
            ttext(ctx, sub, 540, 1772, fitf(ctx, sub, 34, 940, UI_B), "#E0E0E0", UI_B, q(0.2), shadow=0.6)
    elif sc.get("subtitle"):
        sub = sc["subtitle"]
        ttext(ctx, sub, 540, y + 20, fitf(ctx, sub, 36, 940, UI_B), "#E0E0E0", UI_B, q(0.2), shadow=0.6)


def h_story(ctx, t, c):
    sc = c.sc; a = c.out(t)
    tg = t + 100 * (hash(sc.get("image", "")) % 7)
    if not picture(ctx, sc.get("image", ""), t, c.T, sc.get("pan", "in"), focus=float(sc.get("focus", 0.5))):
        ctx.set_source_rgb(0.02, 0.02, 0.03); ctx.paint()
    overlay(ctx, t, c.T, tg)
    story_tag(ctx, a)
    # short dip to black at the end of each picture
    ctx.set_source_rgba(0, 0, 0, 0.85 * p(t, c.T - 0.25, 0.25)); ctx.paint()


def h_end(ctx, t, c):
    sc = c.sc; a = c.out(t)
    ctx.set_source_rgb(0, 0, 0); ctx.paint()
    overlay(ctx, t, c.T, t, top=0, bottom=0)
    s = sc.get("text", "Конец").upper()
    for i, l in enumerate(wrapf(ctx, s, 110, 940, TITLE_FONT)[:3]):
        ttext(ctx, l, 540, 940 + i * 120, fitf(ctx, l, 110, 960, TITLE_FONT), YEL1, TITLE_FONT, eo(p(t, 0.1, 0.4)) * a, grad=(YEL1, YEL2))


def h_source(ctx, t, c):
    """Silent end card of the last part: only the photo credits that the CC BY licence requires (no sources, no part number).
    make.py fills sc["credits"] for the whole case and drops this card when no picture needs attribution."""
    sc = c.sc; a = c.out(t)
    ctx.set_source_rgb(0, 0, 0); ctx.paint()
    overlay(ctx, t, c.T, t, top=0, bottom=0)
    q = eo(p(t, 0.1, 0.4)) * a
    cr = sc.get("credits") or []
    ttext(ctx, "ФОТО", 540, 760, 64, "#9A9A9A", TITLE_FONT, q, spacing=6, shadow=0)
    y = 860
    for l in cr[:8]:
        for ln in wrapf(ctx, l, 30, 940, UI_B)[:2]:
            ttext(ctx, ln, 540, y, 30, "#B8B8B8", UI_B, q, shadow=0); y += 42
        y += 10


def subtitle(ctx, tm, t):
    """Bold white captions with a black outline; words with digits in yellow. No box."""
    ta = t - E.LEAD
    parts = tm["parts"]; cur = None
    for i, (s, e, sub) in enumerate(parts):
        end = parts[i + 1][0] if i + 1 < len(parts) else e + E.TAIL
        if s - 0.05 <= ta < end:
            cur = (s, sub)
    if cur is None or not cur[1]:
        return
    s, sub = cur
    a = eo(p(ta, s - 0.05, 0.12))
    size = 60
    lines = wrapf(ctx, sub, size, 930, SUB_FONT)
    if len(lines) > 3:
        size = 50; lines = wrapf(ctx, sub, size, 950, SUB_FONT)
    lh = size * 1.22
    y0 = 1430 - (len(lines) - 1) * lh / 2 + (1 - a) * 10
    _face(ctx, SUB_FONT, size)
    sp = ctx.text_extents(" ").x_advance
    for pass_ in ("shadow", "stroke", "fill"):
        for i, l in enumerate(lines):
            words = l.split(" ")
            ws = [twf(ctx, w_, size, SUB_FONT) for w_ in words]
            x = 540 - (sum(ws) + sp * (len(words) - 1)) / 2; y = y0 + i * lh
            for w_, wd in zip(words, ws):
                _face(ctx, SUB_FONT, size)
                if pass_ == "shadow":
                    ctx.move_to(x + 3, y + 6); ctx.text_path(w_); ctx.set_source_rgba(0, 0, 0, 0.45 * a); ctx.fill()
                elif pass_ == "stroke":
                    ctx.move_to(x, y); ctx.text_path(w_); ctx.set_line_join(cairo.LINE_JOIN_ROUND); ctx.set_line_width(9)
                    ctx.set_source_rgba(0, 0, 0, 0.92 * a); ctx.stroke()
                else:
                    core = w_.rstrip(",.!?:;»…"); tail_ = w_[len(core):]
                    hl = any(ch.isdigit() for ch in core) or core.lstrip("«").startswith("$")
                    ctx.move_to(x, y); ctx.text_path(core); ctx.set_source_rgba(*hexc("#FFD23F" if hl else "#FFFFFF")[:3], a); ctx.fill()
                    if tail_:
                        ctx.move_to(x + twf(ctx, core, size, SUB_FONT), y); ctx.text_path(tail_)
                        ctx.set_source_rgba(1, 1, 1, a); ctx.fill()
                x += wd + sp


E.SUB_HOOKS["horror"] = subtitle


E.SCENES.update(htitle=h_title, hstory=h_story, hend=h_end, hsource=h_source)
E.NO_HEADER.add("hsource")


def credits(ep, attrib_only=False):
    """Photo credits of the pictures in this part. attrib_only: only licences that require naming the author (CC BY)."""
    out = []
    for sc in ep.get("scenes", []):
        k = sc.get("image")
        if not k:
            continue
        m = os.path.join(PHOTO_DIR, k, "meta.json")
        if os.path.exists(m):
            c = json.load(open(m))["credit"]
            if attrib_only and "CC BY" not in c:
                continue
            if c not in out:
                out.append(c)
    return out


def series_credits(epdir):
    """CC BY credits of all parts of the same case (sibling part*/episode.json), for the end card of the last part."""
    import glob
    out = []
    for f in sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(epdir)), "part*", "episode.json"))):
        for c in credits(json.load(open(f)), attrib_only=True):
            if c not in out:
                out.append(c)
    return out


# ---------------- ambient sound ----------------

def _lowpass_noise(n, sr, fc, rnd):
    x = rnd.standard_normal(n)
    X = np.fft.rfft(x); f = np.fft.rfftfreq(n, 1 / sr)
    X *= 1 / (1 + (f / fc) ** 4)
    y = np.fft.irfft(X, n)
    return y / (np.abs(y).max() + 1e-9)


def make_ambient(path, dur, scene_starts, sr=48000, heartbeat_from=None, seed=1):
    import wave
    n = int(dur * sr); t = np.arange(n) / sr; rnd = np.random.default_rng(seed)
    drone = (np.sin(2 * np.pi * 43.65 * t) + 0.7 * np.sin(2 * np.pi * 46.25 * t + 1) + 0.35 * np.sin(2 * np.pi * 65.4 * t + 2))
    drone *= 0.55 + 0.45 * np.sin(2 * np.pi * 0.05 * t) ** 2
    wind = _lowpass_noise(n, sr, 380, rnd) * (0.35 + 0.65 * (0.5 + 0.5 * np.sin(2 * np.pi * 0.07 * t + 0.5)))
    hiss = _lowpass_noise(n, sr, 3000, rnd) * 0.08
    y = 0.18 * drone / 2.05 + 0.32 * wind + hiss
    for st in scene_starts[1:]:
        i0 = int(st * sr); L = min(n - i0, int(2.5 * sr))
        if L <= 0:
            continue
        tt = np.arange(L) / sr
        boom = np.sin(2 * np.pi * (48 - 10 * tt) * tt) * np.exp(-tt * 2.2) * 0.4
        boom += _lowpass_noise(L, sr, 200, rnd) * np.exp(-tt * 5) * 0.25
        y[i0:i0 + L] += boom
    if heartbeat_from is not None:
        i = heartbeat_from
        while i < dur - 0.4:
            for off, amp in ((0.0, 0.5), (0.28, 0.35)):
                i0 = int((i + off) * sr); L = min(n - i0, int(0.25 * sr))
                if L > 0:
                    tt = np.arange(L) / sr
                    y[i0:i0 + L] += amp * np.sin(2 * np.pi * 55 * tt) * np.exp(-tt * 22)
            i += 0.95
    fade = np.minimum(1, np.minimum(t / 1.0, (dur - t) / 1.2))
    y *= np.clip(fade, 0, 1)
    y = y / (np.abs(y).max() + 1e-9) * 0.6
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes((y * 32767).astype(np.int16).tobytes())
