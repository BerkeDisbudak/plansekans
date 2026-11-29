"""Automatic post-render QA gate (ffmpeg only) and the visual review hand-off.

Checks never delete or block a finished render; they produce a report that is
written to the job history and handed to a vision-capable agent as `qa_review`.
"""
import json
import os
import re
import subprocess

import production

LOUDNESS = (-16.0, -13.0)          # integrated LUFS window for YouTube/Reels delivery
BLACK_SECONDS = .5                 # any black run at least this long is reported
FRAMES = 6


def freeze_seconds():
    try:
        return max(.5, float(os.environ.get("ATOLYE_QA_FREEZE_SECONDS", 3)))
    except ValueError:
        return 3.0


def _run(args, timeout=600):
    return subprocess.run([str(a) for a in args], capture_output=True, timeout=timeout,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def probe(movie):
    out = _run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", movie], 60)
    if out.returncode:
        raise ValueError("Render dosyası okunamadı.")
    return json.loads(out.stdout)


def expected_video(project, kind):
    """What the brief and engine promise: preview renders are 432p@12, the rest 1080p@24."""
    short, long, fps = (432, 768, 12) if kind == "render" else (1080, 1920, 24)
    width, height = (short, long) if project["format"] == "Shorts" else (long, short)
    return {"width": width, "height": height, "fps": fps}


def picture_events(movie):
    """One decode pass with blackdetect + freezedetect; returns (black runs, freeze runs)."""
    chain = f"blackdetect=d={BLACK_SECONDS}:pix_th=0.10,freezedetect=n=0.003:d={freeze_seconds()}"
    out = _run(["ffmpeg", "-v", "info", "-nostdin", "-i", movie, "-map", "0:v:0", "-vf", chain, "-an", "-f", "null", "-"])
    log = out.stderr.decode("utf8", "replace")
    black = [(float(a), float(b)) for a, b in re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", log)]
    starts = [float(x) for x in re.findall(r"freeze_start: ([\d.]+)", log)]
    ends = [float(x) for x in re.findall(r"freeze_end: ([\d.]+)", log)]
    freeze = [(start, ends[i] if i < len(ends) else None) for i, start in enumerate(starts)]
    return black, freeze


def loudness(movie):
    out = _run(["ffmpeg", "-v", "info", "-nostdin", "-i", movie, "-map", "0:a:0", "-af", "ebur128=framelog=quiet", "-f", "null", "-"])
    match = re.findall(r"I:\s+(-?[\d.]+|-inf) LUFS", out.stderr.decode("utf8", "replace"))
    if not match or match[-1] == "-inf":
        return None
    return float(match[-1])


def _fps(stream):
    num, _, den = str(stream.get("avg_frame_rate") or stream.get("r_frame_rate") or "0/1").partition("/")
    try:
        return float(num) / float(den or 1)
    except (ValueError, ZeroDivisionError):
        return 0.0


def check(movie, project, kind):
    info = probe(movie)
    video = next((s for s in info["streams"] if s.get("codec_type") == "video"), None)
    audio = next((s for s in info["streams"] if s.get("codec_type") == "audio"), None)
    length = float(info.get("format", {}).get("duration", 0) or 0)
    rule = production.limits(project["format"], project["profile"])
    want = expected_video(project, kind)
    checks = []

    def add(key, label, ok, detail):
        checks.append({"id": key, "label": label, "ok": bool(ok), "detail": detail})

    add("duration", "Süre hedef aralıkta", rule["min"] - .05 <= length <= rule["max"] + .05,
        f"{length:.1f} sn · hedef {rule['min']}–{rule['max']} sn")
    if video:
        black, freeze = picture_events(movie)
        add("black", "Siyah kare yok", not black,
            "yok" if not black else ", ".join(f"{a:.1f}–{b:.1f} sn" for a, b in black[:5]))
        add("freeze", "Donmuş kare yok", not freeze,
            "yok" if not freeze else ", ".join(f"{a:.1f} sn'den itibaren" if b is None else f"{a:.1f}–{b:.1f} sn" for a, b in freeze[:5]))
        size = (video.get("width"), video.get("height"))
        add("resolution", "Çözünürlük briften beklenenle aynı", size == (want["width"], want["height"]),
            f"{size[0]}×{size[1]} · beklenen {want['width']}×{want['height']}")
        fps = _fps(video)
        add("fps", "Kare hızı briften beklenenle aynı", abs(fps - want["fps"]) < .01,
            f"{fps:g} fps · beklenen {want['fps']}")
    else:
        add("video", "Görüntü akışı var", False, "görüntü akışı bulunamadı")
    add("audio", "Ses akışı var", audio is not None, "var" if audio else "ses akışı yok (sessiz render)")
    if audio:
        lufs = loudness(movie)
        add("loudness", "Entegre loudness −16…−13 LUFS", lufs is not None and LOUDNESS[0] <= lufs <= LOUDNESS[1],
            "ölçülemedi (sessiz)" if lufs is None else f"{lufs:.1f} LUFS")
    return {"duration": round(length, 2), "expected": want | {"min": rule["min"], "max": rule["max"]},
            "checks": checks, "passed": all(c["ok"] for c in checks)}


def save_frames(movie, data, jid):
    from originality import keyframes
    names = []
    for i, frame in enumerate(keyframes(movie, FRAMES, width=720)):
        name = f"{jid}.qa-{i}.jpg"
        frame.save(data / name, "JPEG", quality=86)
        names.append(name)
    return names


def summary(report):
    ok = sum(c["ok"] for c in report["checks"])
    failed = [f"{c['label']}: {c['detail']}" for c in report["checks"] if not c["ok"]]
    return f"QA kapısı: {ok}/{len(report['checks'])} kontrol geçti", failed


REVIEW_PROMPT = ("Görsel kalite kontrolü yap. qa_frames(job_id) ile render'dan alınan 6 anahtar kareyi aç ve ffmpeg "
                 "QA raporunu (qa_report) oku. Her kare için kontrol et: taşan ya da kesilen metin, küçük ekranda "
                 "okunabilirlik (kontrast, punto), Reels/Shorts güvenli alanı (dikey videoda üst %14 ve alt %20 ile "
                 "sağ %12 arayüz altında kalır; altyazı ve yazılar bu alanlara girmemeli). Yalnız gördüğünü yaz; "
                 "kareyi saniyesiyle an. Türkçe kısa bir QA raporu döndür: Sonuç (geçti/düzeltme gerekli), Bulgular "
                 "(kare · sorun · öneri), ffmpeg kontrollerinden kalanlar.")
