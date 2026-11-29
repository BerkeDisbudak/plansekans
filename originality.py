"""Similarity warning against the studio's own recent work (YouTube "inauthentic content" risk).

Never blocks a render. Three independent signals, each 0..1:
- text: word 3-gram Jaccard over script + scene titles/voices + beats.
- structure: scene style sequence (difflib ratio) averaged with the cut rhythm
  (where scene boundaries fall on 10 normalized time bins, 1 - L1/2), scaled
  down when the scene counts differ.
- visual: 64-bit dHash of evenly spaced keyframes; each frame is matched to its
  closest frame in the other film, similarities are averaged.

Default thresholds (override with ATOLYE_SIMILARITY_TEXT/_STRUCTURE/_VISUAL):
- text 0.35: two independently written scripts, even on the same topic, rarely
  share more than ~10% of their word 3-grams; above a third means re-spun or
  templated narration, which is what the policy targets.
- structure 0.90: a channel legitimately reuses its looks, so sequence similarity
  alone is common; only near-identical style order *and* pacing should warn.
- visual 0.92: frames share paper textures and palettes by design, so dHash
  similarity of 0.7–0.85 is normal; 0.92+ (≤5 differing bits per frame on average)
  means visually the same film.
"""
import difflib
import io
import json
import os
import re
import subprocess

DEFAULTS = {"text": .35, "structure": .90, "visual": .92}
LABELS = {"text": "metin", "structure": "yapı", "visual": "görsel"}
COMPARE_WITH = 5
FRAMES = 6
RENDER_KINDS = ("render", "master", "remotion", "hyperframes", "montage")


def thresholds():
    out = {}
    for key, default in DEFAULTS.items():
        try:
            value = float(os.environ.get("ATOLYE_SIMILARITY_" + key.upper(), default))
        except ValueError:
            value = default
        out[key] = value if 0 < value <= 1 else default
    return out


def words(text):
    return re.findall(r"\w+", text.casefold())


def shingles(text, n=3):
    tokens = words(text)
    if len(tokens) < n:
        return {tuple(tokens)} if tokens else set()
    return {tuple(tokens[i:i + n]) for i in range(len(tokens) - n + 1)}


def jaccard(a, b):
    return len(a & b) / len(a | b) if a and b else 0.0


def project_text(project):
    parts = [project.get("script", "")]
    for scene in project.get("scenes", []):
        parts += [scene.get("title", ""), scene.get("voice", "")]
    for beat in project.get("beats", []):
        parts += [beat.get("title", ""), beat.get("voice", ""), beat.get("visual", "")]
    return "\n".join(p for p in parts if p)


def text_similarity(a, b):
    return jaccard(shingles(project_text(a)), shingles(project_text(b)))


def duration_profile(scenes, bins=10):
    """Share of runtime spent in each scene, resampled onto fixed time bins."""
    total = sum(float(s.get("seconds", 0)) for s in scenes)
    if total <= 0:
        return [0.0] * bins
    edges, cursor = [], 0.0
    for s in scenes:
        cursor += float(s.get("seconds", 0)) / total
        edges.append(cursor)
    # Each bin records how many scene boundaries fall in it: a cut-rhythm fingerprint.
    profile = [0.0] * bins
    for edge in edges[:-1]:
        profile[min(bins - 1, int(edge * bins))] += 1
    count = sum(profile)
    return [x / count for x in profile] if count else [0.0] * bins


def structure_similarity(a, b):
    sa, sb = a.get("scenes", []), b.get("scenes", [])
    if not sa or not sb:
        return 0.0
    sequence = difflib.SequenceMatcher(None, [s.get("style") for s in sa], [s.get("style") for s in sb]).ratio()
    pa, pb = duration_profile(sa), duration_profile(sb)
    if not sum(pa) and not sum(pb):
        rhythm = 1.0  # both single-scene films
    else:
        rhythm = 1 - sum(abs(x - y) for x, y in zip(pa, pb)) / 2
    count = min(len(sa), len(sb)) / max(len(sa), len(sb))
    return (sequence + rhythm) / 2 * (.5 + .5 * count)


def dhash(image):
    from PIL import Image
    small = image.convert("L").resize((9, 8), Image.Resampling.LANCZOS)
    px = list(small.tobytes())
    bits = 0
    for row in range(8):
        for col in range(8):
            bits = bits << 1 | (px[row * 9 + col] > px[row * 9 + col + 1])
    return bits


def hash_similarity(a, b):
    return 1 - bin(a ^ b).count("1") / 64


def visual_similarity(hashes_a, hashes_b):
    if not hashes_a or not hashes_b:
        return None
    best = [max(hash_similarity(x, y) for y in hashes_b) for x in hashes_a]
    return sum(best) / len(best)


def probe_duration(movie):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(movie)],
                         capture_output=True, timeout=30, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return float(json.loads(out.stdout or b"{}").get("format", {}).get("duration", 0) or 0)


def keyframes(movie, count=FRAMES, width=None):
    """Return `count` evenly spaced frames (PIL images) from a video."""
    from PIL import Image
    duration = probe_duration(movie)
    if duration <= 0:
        return []
    frames = []
    for i in range(count):
        at = duration * (i + .5) / count
        args = ["ffmpeg", "-v", "error", "-nostdin", "-ss", f"{at:.3f}", "-i", str(movie), "-frames:v", "1"]
        if width:
            args += ["-vf", f"scale={width}:-2"]
        args += ["-f", "image2pipe", "-vcodec", "png", "-"]
        out = subprocess.run(args, capture_output=True, timeout=60, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if out.returncode == 0 and out.stdout:
            frames.append(Image.open(io.BytesIO(out.stdout)).convert("RGB"))
    return frames


def render_hashes(data, jid, write=False):
    """dHashes for a finished render; cached beside the MP4 only when `write` (new renders)."""
    cache = data / (jid + ".keyframes.json")
    if cache.is_file():
        try:
            return json.loads(cache.read_text(encoding="utf-8"))["dhash"]
        except (ValueError, KeyError):
            pass
    movie = data / (jid + ".mp4")
    if not movie.is_file():
        return []
    hashes = [dhash(frame) for frame in keyframes(movie, width=256)]
    if write and hashes:
        cache.write_text(json.dumps({"dhash": hashes}), encoding="utf-8")
    return hashes


def recent_completed(conn, key, limit=COMPARE_WITH):
    """Other projects with a finished render, newest first, with their latest render id."""
    marks = ",".join("?" * len(RENDER_KINDS))
    rows = conn.execute(f"""SELECT j.project, j.id FROM jobs j
        WHERE j.state='done' AND j.kind IN ({marks}) AND j.project!=?
          AND COALESCE(j.finished,j.created)=(SELECT MAX(COALESCE(k.finished,k.created)) FROM jobs k
              WHERE k.project=j.project AND k.state='done' AND k.kind IN ({marks}))
        ORDER BY COALESCE(j.finished,j.created) DESC LIMIT ?""", (*RENDER_KINDS, key, *RENDER_KINDS, limit)).fetchall()
    return [(r[0], r[1]) for r in rows]


def check(project, hashes=None):
    """Compare a project with the last finished projects. `hashes` = this film's keyframe dHashes, if rendered."""
    import store
    limits = thresholds()
    with store.db() as conn:
        others = recent_completed(conn, project["id"])
    compared = []
    for other_key, other_render in others:
        try:
            other = store.get(other_key)
        except KeyError:
            continue
        row = {"project": other_key, "title": other["title"], "render": other_render,
               "text": round(text_similarity(project, other), 3),
               "structure": round(structure_similarity(project, other), 3)}
        if hashes:
            visual = visual_similarity(hashes, render_hashes(store.DATA, other_render))
            if visual is not None:
                row["visual"] = round(visual, 3)
        row["over"] = [k for k in LABELS if k in row and row[k] >= limits[k]]
        compared.append(row)
    warnings = [f"Benzerlik uyarısı: “{row['title']}” ile " +
                ", ".join(f"{LABELS[k]} %{round(row[k] * 100)}" for k in row["over"]) +
                " (eşik " + ", ".join(f"%{round(limits[k] * 100)}" for k in row["over"]) + ")"
                for row in compared if row["over"]]
    return {"thresholds": limits, "compared": compared, "warnings": warnings}
