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


def graded(key, blur=0, dark=1.0, focus=0.5):
    """Cover-cropped (with 25% margin for panning), desaturated, darkened, cold-tinted picture as a cairo surface.
    focus: 0 = keep the left part of a wide picture, 1 = the right part."""
    ck = (key, blur, dark, focus)
    if ck in _S:
        return _S[ck]
    from PIL import Image, ImageEnhance, ImageFilter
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
    im = ImageEnhance.Color(im).enhance(0.3)
    im = ImageEnhance.Contrast(im).enhance(1.25)
    im = ImageEnhance.Brightness(im).enhance(0.6 * dark)
    tint = Image.new("RGB", im.size, (10, 26, 36))
    im = Image.blend(im, tint, 0.22)
    if blur:
        im = im.filter(ImageFilter.GaussianBlur(blur))
    buf = io.BytesIO(); im.save(buf, "PNG"); buf.seek(0)
    _S[ck] = cairo.ImageSurface.create_from_png(buf)
    return _S[ck]


def grain_surfaces():
    if "grain" not in _S:
        rnd = np.random.default_rng(7); out = []
        for _ in range(4):
            n = rnd.integers(0, 255, (480, 270), dtype=np.uint8)
            a = np.full((480, 270), 34, np.uint8)
            arr = np.dstack([n, n, n, a]).astype(np.uint16)
            arr[..., :3] = arr[..., :3] * arr[..., 3:4] // 255  # premultiply
            arr = arr.astype(np.uint8)[..., [2, 1, 0, 3]].copy()
            s = cairo.ImageSurface.create_for_data(memoryview(arr), cairo.FORMAT_ARGB32, 270, 480)
            out.append((s, arr))
        _S["grain"] = out
    return _S["grain"]


def overlay(ctx, t, T, tg):
    # fog
    for i, (y, sp, r) in enumerate([(700, 18, 520), (1250, -14, 600), (300, 10, 420)]):
        x = (200 + i * 350 + tg * sp) % 1600 - 260
        rg = cairo.RadialGradient(x, y, 0, x, y, r)
        rg.add_color_stop_rgba(0, 0.8, 0.85, 0.9, 0.07); rg.add_color_stop_rgba(1, 0, 0, 0, 0)
        ctx.set_source(rg); ctx.paint()
    # vignette
    vg = cairo.RadialGradient(540, 900, 300, 540, 900, 1150)
    vg.add_color_stop_rgba(0, 0, 0, 0, 0); vg.add_color_stop_rgba(1, 0, 0, 0, 0.88)
    ctx.set_source(vg); ctx.paint()
    # grain
    g, _ = grain_surfaces()[int(tg * 24) % 4]
    ctx.save(); ctx.scale(4, 4); ctx.set_source(cairo.SurfacePattern(g)); ctx.get_source().set_filter(cairo.FILTER_NEAREST)
    ctx.paint(); ctx.restore()
    # flicker (deterministic)
    f = 0.06 * (0.5 + 0.5 * math.sin(tg * 13.7) * math.sin(tg * 5.3))
    if (int(tg * 10) % 53) == 0:
        f += 0.35
    ctx.set_source_rgba(0, 0, 0, f); ctx.paint()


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


def story_tag(ctx, a):
    ep = E.CURRENT_EP
    s = f"{ep.get('title', '').upper()}  ·  ЧАСТЬ {ep.get('part', 1)}/{ep.get('parts_total', 3)}"
    old = E.FONT; E.FONT = SERIF
    size = fit(ctx, s, 28, 900)
    text(ctx, s, 540, 262, size, "#D4D4D4", "c", True, 0.85 * a, spacing=2)
    E.FONT = old


def h_title(ctx, t, c):
    sc = c.sc; a = c.out(t); ep = E.CURRENT_EP
    tg = t
    key = sc.get("image")
    if key:
        picture(ctx, key, t, c.T + 1.0, "in", blur=6, dark=0.7)
    overlay(ctx, t, c.T, tg)
    old = E.FONT; E.FONT = SERIF
    title = ep.get("title", "")
    lines = wrap(ctx, title.upper(), 96, 940, True, True)[:3]
    size = min(fit(ctx, max(lines, key=len), 96, 960), 96)
    y0 = 860 - (len(lines) - 1) * size * 0.6
    fl = 1.0 if t > 0.9 else (0.0 if int(t * 22) % 3 == 0 else 1.0)
    for i, l in enumerate(lines):
        q = eo(p(t, 0.15 + 0.12 * i, 0.5)) * fl
        text(ctx, l, 540 + (1 - q) * 6 * math.sin(t * 50), y0 + i * size * 1.15, size, "#F5F5F5", "c", True, q * a)
    yl = y0 + (len(lines) - 1) * size * 1.15 + 70
    w = 340 * eo(p(t, 0.5, 0.6))
    ctx.rectangle(540 - w / 2, yl, w, 4); ctx.set_source_rgba(*hexc(RED)[:3], a); ctx.fill()
    if sc.get("subtitle"):
        sub = sc["subtitle"]
        text(ctx, sub, 540, y0 - size - 30, fit(ctx, sub, 34, 940, False), "#C8C8C8", "c", False, eo(p(t, 0.05, 0.5)) * a, spacing=1)
    pt = f"ЧАСТЬ {ep.get('part', 1)} ИЗ {ep.get('parts_total', 3)}"
    text(ctx, pt, 543, yl + 93, 52, "#000000", "c", True, 0.8 * eo(p(t, 0.7, 0.4)) * a, spacing=6)
    text(ctx, pt, 540, yl + 90, 52, RED, "c", True, eo(p(t, 0.7, 0.4)) * a, spacing=6)
    E.FONT = old


def h_story(ctx, t, c):
    sc = c.sc; a = c.out(t)
    tg = c.T * 0 + t + 100 * (hash(sc.get("image", "")) % 7)
    if not picture(ctx, sc.get("image", ""), t, c.T, sc.get("pan", "in"), focus=float(sc.get("focus", 0.5))):
        ctx.set_source_rgb(0.02, 0.02, 0.03); ctx.paint()
    overlay(ctx, t, c.T, tg)
    story_tag(ctx, eo(p(t, 0.1, 0.4)) * a)
    # fade to black at the end of each picture
    ctx.set_source_rgba(0, 0, 0, p(t, c.T - 0.3, 0.3)); ctx.paint()


def h_end(ctx, t, c):
    sc = c.sc; a = c.out(t)
    ctx.set_source_rgb(0, 0, 0); ctx.paint()
    overlay(ctx, t, c.T, t)
    old = E.FONT; E.FONT = SERIF
    s = sc.get("text", "Продолжение следует…")
    fl = 0.0 if (0.4 < t < 0.5 or 0.62 < t < 0.68) else 1.0
    lines = wrap(ctx, s, 72, 920, True, True)[:3]
    for i, l in enumerate(lines):
        text(ctx, l, 540, 900 + i * 86 - (len(lines) - 1) * 43, fit(ctx, l, 72, 960), "#EDEDED", "c", True, eo(p(t, 0.2, 0.6)) * fl * a)
    E.FONT = old
    cr = credits(E.CURRENT_EP)
    if cr:
        ls = wrap(ctx, "Фото: " + "; ".join(cr), 22, 980, False, False)
        if len(ls) > 3:
            ls = ["Фото: Wikimedia Commons (CC0, Public domain, CC BY)", "авторы и лицензии — в описании"]
        for j, l in enumerate(ls):
            text(ctx, l, 540, 1330 + j * 28, 22, "#8A8A8A", "c", False, 0.9 * eo(p(t, 0.6, 0.4)) * a)


def h_source(ctx, t, c):
    """Silent closing card for the last part: sources + photo credits (no «продолжение»)."""
    sc = c.sc; a = c.out(t)
    ctx.set_source_rgb(0, 0, 0); ctx.paint()
    overlay(ctx, t, c.T, t)
    old = E.FONT; E.FONT = SERIF
    q = eo(p(t, 0.1, 0.5)) * a
    text(ctx, sc.get("heading", "Источники"), 540, 700, 52, "#EDEDED", "c", True, q, spacing=3)
    ctx.rectangle(440, 735, 200, 3); ctx.set_source_rgba(*hexc(RED)[:3], q); ctx.fill()
    E.FONT = old
    y = 820
    for s in sc.get("sources", [])[:5]:
        for l in wrap(ctx, s, 34, 900, False, False)[:2]:
            text(ctx, l, 540, y, 34, "#BDBDBD", "c", False, q); y += 44
        y += 14
    cr = credits(E.CURRENT_EP)
    if cr:
        ls = wrap(ctx, "Фото: " + "; ".join(cr), 22, 980, False, False)
        if len(ls) > 3:
            ls = ["Фото: Wikimedia Commons (CC0, Public domain, CC BY)", "авторы и лицензии — в описании"]
        for j, l in enumerate(ls):
            text(ctx, l, 540, max(y + 40, 1240) + j * 28, 22, "#8A8A8A", "c", False, 0.9 * q)


E.SCENES.update(htitle=h_title, hstory=h_story, hend=h_end, hsource=h_source)
E.NO_HEADER.add("hsource")


def credits(ep):
    out = []
    for sc in ep.get("scenes", []):
        k = sc.get("image")
        if not k:
            continue
        m = os.path.join(PHOTO_DIR, k, "meta.json")
        if os.path.exists(m):
            c = json.load(open(m))["credit"]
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
        boom = np.sin(2 * np.pi * (48 - 10 * tt) * tt) * np.exp(-tt * 2.2) * 0.55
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
