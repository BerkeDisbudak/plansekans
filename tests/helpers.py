import json
import shutil
import time

import pytest

needs_ffmpeg = pytest.mark.skipif(not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="ffmpeg/ffprobe yok")

OBJECTS = [dict(shape="lock", position=[0, 0, 0], size=[8, 4, 1.2], color="#899989"),
           dict(shape="ship", position=[0, 0, .72], end=[0, 0, 1.2], size=[5, 1.5, 1.25], color="#b45c40")]


def scenes(texts, seconds=2, style="diorama"):
    return [dict(title=f"Sahne {i + 1}", voice=t, seconds=seconds, style=style, objects=OBJECTS) for i, t in enumerate(texts)]


def wait_job(jid, timeout=180):
    import store
    end = time.time() + timeout
    while time.time() < end:
        with store.db() as c:
            row = c.execute("SELECT state,output,events FROM jobs WHERE id=?", (jid,)).fetchone()
        if row["state"] not in ("running",):
            return row["state"], row["output"], [e["label"] for e in json.loads(row["events"] or "[]")]
        time.sleep(.2)
    raise AssertionError("iş zamanında bitmedi")
