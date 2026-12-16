"""Build a video from an episode folder.

  python3 tools/make.py episodes/2026-11-13            # full render -> episodes/<d>/video.mp4
  python3 tools/make.py episodes/2026-11-13 --stills   # only key frames -> episodes/<d>/stills/*.png + sheet.png

episode.json: {"header": "...", "speed": 0.84, "caption": "...", "scenes": [{"type": ..., "parts": [[tts, sub], ...], ...}]}
"""
import json, os, sys, wave, subprocess
from multiprocessing import Pool
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine as E
import tech  # noqa: F401  (registers tech scenes)
import fruits  # noqa: F401  (registers fresh/fruit scenes)
import splash  # noqa: F401  (registers the light «splash» theme)
import horror  # noqa: F401  (registers the horror story theme)
import toon  # noqa: F401  (registers the 2D animated true-crime theme)
import crimeskin  # noqa: F401  (police-tape / case-file skin over toon, default on)

_VD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "voice")
VOICE = os.environ.get("KG_VOICE") or next((os.path.join(_VD, f) for f in ("ru_RU-ruslan-medium.onnx", "ru-irinia-medium.onnx")
                                            if os.path.exists(os.path.join(_VD, f)) and os.path.getsize(os.path.join(_VD, f)) > 1_000_000), "")


def tts(ep, outdir):
    from piper import PiperVoice
    from piper.config import SynthesisConfig
    voice = PiperVoice.load(VOICE)
    print("voice:", os.path.basename(VOICE))
    cfg = SynthesisConfig(length_scale=float(ep.get("speed", 0.9)), noise_scale=0.6, noise_w_scale=0.7)
    sr = voice.config.sample_rate
    timing = []
    for i, sc in enumerate(ep["scenes"]):
        text = " ".join(pt[0] for pt in sc["parts"]).strip()
        pcs = []
        if text:
            for ch in voice.synthesize(text, syn_config=cfg):
                pcs.append(np.frombuffer(ch.audio_int16_bytes, dtype=np.int16))
                pcs.append(np.zeros(int(sr * 0.14), np.int16))
        if not pcs:  # silent scene (e.g. a source card): hold for "hold" seconds
            pcs.append(np.zeros(int(sr * float(sc.get("hold", 3.0))), np.int16))
        audio = np.concatenate(pcs)
        with wave.open(os.path.join(outdir, f"scene{i:02d}.wav"), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(audio.tobytes())
        dur = len(audio) / sr
        lens = [max(1, len(pt[0])) for pt in sc["parts"]]; tot = sum(lens); t = 0; parts = []
        for pt, L in zip(sc["parts"], lens):
            d = dur * L / tot; parts.append([round(t, 3), round(t + d, 3), pt[1] if len(pt) > 1 else pt[0]]); t += d
        timing.append({"dur": round(dur, 3), "parts": parts, "sr": sr})
    json.dump(timing, open(os.path.join(outdir, "timing.json"), "w"), ensure_ascii=False, indent=1)
    return timing


def offsets(ep, timing):
    offs, acc = [], 0.0
    for sc, tm in zip(ep["scenes"], timing):
        offs.append(acc); acc += E.scene_dur(sc, tm)
    return offs, acc


def _job(args):
    ep, i, timing, offs, outdir = args
    E.apply_theme(ep)
    E.render_scene(ep, i, timing, offs, outdir)
    return i


def _tc(x):
    ms = int(round(x * 1000)); h, ms = divmod(ms, 3600000); mi, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
    return f"{h:02d}:{mi:02d}:{s:02d},{ms:03d}"


def write_caption(ep, epdir):
    """caption.txt = episode caption + photo credits (publish THIS text)."""
    cap = ep.get("caption", "")
    # true crime: the description is only about the video (no sources, no photo credits; CC BY credits are on the end card)
    cr = [] if ep.get("theme") in ("horror", "toon") else fruits.photo_credits(ep)
    if cr:
        line = "Фото: " + "; ".join(cr)
        if line not in cap:
            parts = cap.rsplit("\n\n", 1)
            cap = (parts[0] + "\n" + line + "\n\n" + parts[1]) if len(parts) == 2 and parts[1].lstrip().startswith("#") else cap + "\n\n" + line
    open(os.path.join(epdir, "caption.txt"), "w").write(cap)
    print("caption ->", os.path.join(epdir, "caption.txt"), "| photo credits:", "; ".join(cr) or "none")
    return cap


def write_package(ep, timing, epdir):
    """package.md (title, hook, voiceover, scenes + AI prompts, subtitles, caption) and subtitles.srt."""
    offs, total = offsets(ep, timing)
    pk = ep.get("package", {})
    L = [f"# {pk.get('title', ep.get('header', ''))}", ""]
    for key, name in [("hook", "Хук (первые 2 секунды)"), ("problem", "Проблема"), ("solution", "Решение"),
                      ("compatibility", "Совместимость"), ("source", "Источник")]:
        if pk.get(key):
            L += [f"**{name}:** {pk[key]}", ""]
    if pk.get("steps"):
        L += ["**Пошаговая инструкция:**", ""] + [f"{i + 1}. {s}" for i, s in enumerate(pk["steps"])] + [""]
    L += [f"**Длительность:** {total:.1f} с", "", "## Полный текст озвучки", ""]
    L += [" ".join(pt[0] for sc in ep["scenes"] for pt in sc["parts"]), "", "## Сцены и промпты для AI-видео", ""]
    for i, (sc, o) in enumerate(zip(ep["scenes"], offs)):
        d = E.scene_dur(sc, timing[i])
        L += [f"### Сцена {i + 1} · {o:.1f}–{o + d:.1f} с · {sc['type']}", ""]
        if sc.get("desc"):
            L += [sc["desc"], ""]
        if sc.get("prompt"):
            L += ["```", sc["prompt"], "```", ""]
    srt, n = [], 1
    for i, (sc, o) in enumerate(zip(ep["scenes"], offs)):
        parts = timing[i]["parts"]
        for j, (s0, e0, sub) in enumerate(parts):
            e1 = parts[j + 1][0] if j + 1 < len(parts) else e0
            srt += [str(n), f"{_tc(o + E.LEAD + s0)} --> {_tc(o + E.LEAD + e1)}", sub, ""]; n += 1
    open(os.path.join(epdir, "subtitles.srt"), "w").write("\n".join(srt))
    L += ["## Субтитры", "", "```", "\n".join(srt), "```", "", "## Описание для Instagram", "", write_caption(ep, epdir), ""]
    open(os.path.join(epdir, "package.md"), "w").write("\n".join(L))
    print("package ->", os.path.join(epdir, "package.md"))


def main():
    epdir = sys.argv[1]; stills = "--stills" in sys.argv; reuse = "--reuse-audio" in sys.argv
    ep = json.load(open(os.path.join(epdir, "episode.json")))
    if ep.get("theme") == "horror":
        keep = []
        for sc in ep["scenes"]:
            if sc["type"] == "hsource":
                sc["credits"] = horror.series_credits(epdir)
                if not sc["credits"]:
                    continue  # nothing needs attribution -> no end card
            keep.append(sc)
        ep["scenes"] = keep
    if ep.get("theme") == "toon":
        toon.prepare(ep, epdir)
    E.apply_theme(ep)
    work = os.path.join(epdir, "build"); os.makedirs(work, exist_ok=True)
    tpath = os.path.join(work, "timing.json")
    timing = json.load(open(tpath)) if (reuse and os.path.exists(tpath)) else tts(ep, work)
    offs, total = offsets(ep, timing)
    print("scene durations:", [round(E.scene_dur(s, t), 2) for s, t in zip(ep["scenes"], timing)], "total", round(total, 2))
    if stills:
        sd = os.path.join(epdir, "stills"); os.makedirs(sd, exist_ok=True)
        from PIL import Image
        ims = []
        for i, (sc, tm) in enumerate(zip(ep["scenes"], timing)):
            T = E.scene_dur(sc, tm); t = max(0.0, T - 0.6)
            f = os.path.join(sd, f"scene{i:02d}.png")
            E.draw(ep, i, t, timing, offs).write_to_png(f); ims.append(Image.open(f).convert("RGB"))
        cols = 4 if len(ims) <= 16 else 6; cw = 540 if cols == 4 else 360; ch = cw * 16 // 9
        rows = (len(ims) + cols - 1) // cols
        sheet = Image.new("RGB", (cw * cols, ch * rows), "black")
        for k, im in enumerate(ims):
            sheet.paste(im.resize((cw, ch)), ((k % cols) * cw, (k // cols) * ch))
        sheet.save(os.path.join(sd, "sheet.png")); print("stills ->", sd)
        return
    n = len(ep["scenes"])
    with Pool(min(4, os.cpu_count() or 2)) as pool:
        for i in pool.imap_unordered(_job, [(ep, i, timing, offs, work) for i in range(n)]):
            print("scene", i, "ok", flush=True)
    # narration track aligned to scene frame boundaries
    sr = timing[0]["sr"]; chunks = []
    for i, (sc, tm) in enumerate(zip(ep["scenes"], timing)):
        nfr = round(E.scene_dur(sc, tm) * E.FPS); total_s = int(round(nfr / E.FPS * sr))
        with wave.open(os.path.join(work, f"scene{i:02d}.wav")) as w:
            a = np.frombuffer(w.readframes(w.getnframes()), np.int16)
        buf = np.zeros(total_s, np.int16); st = int(E.LEAD * sr); L = min(len(a), total_s - st); buf[st:st + L] = a[:L]
        chunks.append(buf)
    with wave.open(os.path.join(work, "voice.wav"), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(np.concatenate(chunks).tobytes())
    with open(os.path.join(work, "list.txt"), "w") as f:
        for i in range(n):
            f.write(f"file 'scene{i:02d}.mp4'\n")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", os.path.join(work, "list.txt"),
                    "-c", "copy", os.path.join(work, "video_only.mp4")], check=True)
    tmp = os.path.join(epdir, "video.tmp.mp4")
    if ep.get("audio") == "toon":
        # slow, weighty narrator (warm low end, clear presence) over continuous dark-ambient music + sound effects
        bed = os.path.join(work, "bed.wav")
        toon.make_bed(bed, total + 0.5, toon.events_for(ep, offs, timing), seed=int(ep.get("part", 1)) + len(ep.get("title", "")))
        fc = ("[1:a]aresample=48000,highpass=f=70,equalizer=f=140:t=q:w=1:g=2,equalizer=f=320:t=q:w=1:g=-2,"
              "equalizer=f=3200:t=q:w=1.2:g=3.5,acompressor=threshold=-20dB:ratio=3:attack=5:release=80,asplit=2[v][k];"
              "[2:a]aresample=48000,volume=0.42[b0];[b0][k]sidechaincompress=threshold=0.03:ratio=6:attack=15:release=350[b];"
              "[v][b]amix=inputs=2:normalize=0:duration=first,"
              "loudnorm=I=-14:TP=-1.5:LRA=9,aresample=48000[a]")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", os.path.join(work, "video_only.mp4"), "-i", os.path.join(work, "voice.wav"),
                        "-i", bed, "-filter_complex", fc, "-map", "0:v", "-map", "[a]", "-c:v", "copy",
                        "-ac", "2", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-shortest", tmp], check=True)
    elif ep.get("audio") == "horror":
        # narrator over a synthesized drone/wind bed with soft hits on picture changes
        starts = [o + 0.0 for o in offs]
        hb = offs[-1] if ep["scenes"][-1]["type"] == "hend" else None
        amb = os.path.join(work, "ambient.wav")
        horror.make_ambient(amb, total + 0.5, starts, heartbeat_from=hb, seed=int(ep.get("part", 1)) + len(ep.get("title", "")))
        # clear, natural narrator (no pitch shift, no echo) with presence EQ; the ambient bed is quiet and ducks under the voice
        fc = ("[1:a]aresample=48000,highpass=f=80,equalizer=f=220:t=q:w=1:g=-2,equalizer=f=3200:t=q:w=1.2:g=3.5,"
              "acompressor=threshold=-20dB:ratio=3:attack=5:release=80,asplit=2[v][k];"
              "[2:a]aresample=48000,volume=0.32[b0];[b0][k]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=450[b];"
              "[v][b]amix=inputs=2:normalize=0:duration=first,"
              "loudnorm=I=-14:TP=-1.5:LRA=9,aresample=48000[a]")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", os.path.join(work, "video_only.mp4"), "-i", os.path.join(work, "voice.wav"),
                        "-i", amb, "-filter_complex", fc, "-map", "0:v", "-map", "[a]", "-c:v", "copy",
                        "-ac", "2", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-shortest", tmp], check=True)
    else:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", os.path.join(work, "video_only.mp4"), "-i", os.path.join(work, "voice.wav"),
                        "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                        "-af", "highpass=f=70,acompressor=threshold=-18dB:ratio=3:attack=5:release=80,loudnorm=I=-14:TP=-1.5:LRA=9,aresample=48000",
                        "-ac", "2", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-shortest", tmp], check=True)
    os.replace(tmp, os.path.join(epdir, "video.mp4"))
    write_caption(ep, epdir)
    write_package(ep, timing, epdir)
    print("video ->", os.path.join(epdir, "video.mp4"), round(total, 2), "s")


if __name__ == "__main__":
    main()
