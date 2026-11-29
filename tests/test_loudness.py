import subprocess

import postproduction
import qa
from helpers import needs_ffmpeg

pytestmark = needs_ffmpeg


def make(path, gain_db):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=size=320x568:rate=24:duration=6",
                    "-f", "lavfi", "-i", "sine=frequency=330:sample_rate=48000:duration=6", "-af", f"volume={gain_db}dB",
                    "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", path], check=True)


def test_finish_normalises_quiet_and_loud_speech(tmp_path, data):
    for gain in (-6, 14):  # ≈ -28 LUFS and ≈ -8 LUFS before the pass
        movie = tmp_path / f"film{gain}.mp4"
        make(movie, gain)
        before = qa.loudness(movie)
        postproduction.finish(movie, [{"seconds": 6}], {}, tmp_path / "dialogue.wav")
        after = qa.loudness(movie)
        assert not -16 <= before <= -13
        assert -16 <= after <= -13, (gain, before, after)
        assert abs(qa.probe(movie)["format"]["duration"] and float(qa.probe(movie)["format"]["duration"]) - 6) < .2


def test_silent_render_is_left_alone(tmp_path, data):
    movie = tmp_path / "silent.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=size=320x568:rate=24:duration=3",
                    "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", movie], check=True)
    stamp = movie.stat().st_mtime_ns
    postproduction.finish(movie, [{"seconds": 3}], {}, tmp_path / "dialogue.wav")
    assert movie.stat().st_mtime_ns == stamp
