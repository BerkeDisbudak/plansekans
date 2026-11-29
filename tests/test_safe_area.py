"""Shorts/Reels UI covers the top 14%, bottom 20% and right 12% of a vertical frame."""
import re

from PIL import Image

import engines
import visual
from helpers import OBJECTS

LABEL = "%115 → ELEKTRİK KESİLİR, KİLİT"
DARK = {(0x17, 0x32, 0x34), (0x17, 0x31, 0x31)}


def dark_rows_cols(img):
    px = img.convert("RGB").load()
    w, h = img.size
    rows = [y for y in range(h) if any(px[x, y] in DARK for x in range(0, w, 2))]
    cols = [x for x in range(w) if any(px[x, y] in DARK for y in range(0, h, 2))]
    return rows, cols


def test_native_caption_and_overlay_stay_in_safe_area():
    w, h = 540, 960
    scene = {"title": "t", "voice": "x", "seconds": 3, "style": "whatif", "overlay": LABEL, "objects": []}
    frame = visual.still(scene, w, h, .5).convert("RGB")
    frame = visual._caption(frame, "Kabin normal hızının yüzde yüz on beşini geçtiği an regülatör önce elektriği keser")
    rows, cols = dark_rows_cols(frame)
    assert min(rows) >= .14 * h and max(rows) <= .80 * h, (min(rows) / h, max(rows) / h)
    assert max(cols) <= .88 * w, max(cols) / w


def test_native_landscape_layout_unchanged():
    w, h = 960, 540
    frame = visual._caption(Image.new("RGB", (w, h), "white"), "Kısa altyazı")
    rows, _ = dark_rows_cols(frame)
    assert max(rows) > .85 * h  # landscape captions stay near the bottom


def test_engine_overlay_and_captions_in_safe_area():
    w, h = 1080, 1920
    svg = engines._svg({"style": "whatif", "overlay": LABEL, "objects": OBJECTS, "title": "t"}, w, h, "k")
    x, y, span = (float(v) for v in re.search(r'<rect x="([\d.]+)" y="([\d.]+)" width="([\d.]+)"', svg).groups())
    assert y >= .14 * h and x + span <= .88 * w
    assert engines._caption_box(w, h) == "bottom:24%;left:14%;right:14%"
    assert engines._caption_box(h, w) == "bottom:8%;left:10%;right:10%"
    jsx = (engines.TEMPLATES / "remotion" / "src.jsx").read_text(encoding="utf-8")
    assert 'bottom:"24%"' in jsx and 'right:"14%"' in jsx
