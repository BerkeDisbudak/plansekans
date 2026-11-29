import asyncio
import json
import subprocess

import pytest

import qa
import store
from helpers import needs_ffmpeg, scenes, wait_job

pytestmark = needs_ffmpeg


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, args)], check=True)


@pytest.fixture
def short_project(data):
    p = store.create("QA yapımı", "Shorts", prefs={"target": 6, "tolerance": 1})
    return store.get(p["id"])


@pytest.fixture
def good_movie(tmp_path):
    out = tmp_path / "good.mp4"
    ffmpeg("-f", "lavfi", "-i", "testsrc2=size=1080x1920:rate=24:duration=6",
           "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=6",
           "-af", "volume=7.5dB", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-shortest", out)
    return out


@pytest.fixture
def bad_movie(tmp_path):
    """Wrong size/fps, 2 s black opening, 6 s frozen picture, too long, no audio."""
    out = tmp_path / "bad.mp4"
    ffmpeg("-f", "lavfi", "-i", "color=c=black:size=720x1280:rate=30:duration=2",
           "-f", "lavfi", "-i", "color=c=0x336699:size=720x1280:rate=30:duration=8",
           "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0", "-c:v", "libx264", "-preset", "ultrafast",
           "-pix_fmt", "yuv420p", out)
    return out


def by_id(report):
    return {c["id"]: c for c in report["checks"]}


def test_good_render_passes_every_check(short_project, good_movie):
    report = qa.check(good_movie, short_project, "master")
    checks = by_id(report)
    assert report["passed"], report
    assert set(checks) == {"duration", "black", "freeze", "resolution", "fps", "audio", "loudness"}
    assert -16 <= float(checks["loudness"]["detail"].split()[0]) <= -13


def test_bad_render_is_caught_on_each_axis(short_project, bad_movie):
    checks = by_id(qa.check(bad_movie, short_project, "master"))
    for key in ("duration", "black", "freeze", "resolution", "fps", "audio"):
        assert not checks[key]["ok"], (key, checks[key])
    assert "0.0–2.0" in checks["black"]["detail"]
    assert "1080×1920" in checks["resolution"]["detail"]


def test_quiet_audio_fails_loudness(short_project, tmp_path):
    out = tmp_path / "quiet.mp4"
    ffmpeg("-f", "lavfi", "-i", "testsrc2=size=1080x1920:rate=24:duration=6",
           "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=6",
           "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", out)
    check = by_id(qa.check(out, short_project, "master"))["loudness"]
    assert not check["ok"] and "LUFS" in check["detail"]


def test_preview_render_expects_preview_size(short_project):
    assert qa.expected_video(short_project, "render") == {"width": 432, "height": 768, "fps": 12}
    assert qa.expected_video(short_project | {"format": "Belgesel"}, "remotion") == {"width": 1920, "height": 1080, "fps": 24}


def test_render_opens_qa_review_assignment_end_to_end(data):
    import jobs
    import mcp_server
    p = store.create("Uçtan uca QA", "Shorts", prefs={"target": 6, "tolerance": 1})
    store.update(p["id"], 1, {"script": "Bir. İki. Üç.", "scenes": scenes(["Bir", "İki", "Üç"])})
    jid = jobs.start(p["id"], 2, "render")
    state, _, events = wait_job(jid, settle="Görsel QA ataması")
    assert state == "done"
    assert any(e.startswith("QA kapısı:") for e in events)
    assert any("QA · Ses akışı var" in e for e in events)  # preview render is silent
    assert any(e.startswith("Görsel QA ataması açıldı (claude") for e in events)
    report = json.loads((data / (jid + ".qa.json")).read_text(encoding="utf-8"))
    assert len(report["frames"]) == 6

    assigned = [a for a in jobs.assignments("claude") if a["kind"] == "qa_review"]
    assert len(assigned) == 1 and assigned[0]["qa_report"]["checks"] and assigned[0]["frames"] == 6
    review = assigned[0]["id"]
    tool = asyncio.run(mcp_server.mcp.call_tool("qa_frames", {"job_id": review}))
    images = [c for c in (tool[0] if isinstance(tool, tuple) else tool) if getattr(c, "type", "") == "image"]
    assert len(images) == 6 and all(i.mimeType == "image/jpeg" for i in images)

    asyncio.run(mcp_server.mcp.call_tool("return_draft", {"job_id": review, "output": "Sonuç: geçti. Bulgular: yok."}))
    history = {j["id"]: j for j in jobs.listing(p["id"])}
    assert history[review]["state"] == "done" and history[review]["kind"] == "qa_review"
    assert "Sonuç: geçti" in history[review]["output"]
    assert any("Görsel QA raporu teslim edildi" in e["label"] for e in json.loads(history[jid]["events"]))
