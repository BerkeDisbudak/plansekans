import originality
import store
from PIL import Image, ImageDraw

from helpers import needs_ffmpeg, scenes, wait_job

SCRIPT = ("Bir gemi dağın üzerinden nasıl geçer? Panama’da önce geminin altındaki su yükselir. "
          "Daha yüksekteki gölden gelen su kanallardan geçerek havuzu doldurur. Gemi de suyla birlikte yükselir.")
OTHER = ("Arılar kovanın sıcaklığını kanat çırparak düzenler. Yazın su taşıyıp buharlaştırırlar, "
         "kışın ise kümelenip titreyerek ısı üretirler. Kraliçe her zaman merkezde kalır.")


def project(script, sc):
    return {"id": "x", "script": script, "scenes": sc, "beats": []}


def test_text_similarity_separates_respun_from_unrelated():
    a = project(SCRIPT, [])
    respun = project(SCRIPT.replace("nasıl geçer", "nasıl aşar"), [])
    assert originality.text_similarity(a, a) == 1
    assert originality.text_similarity(a, respun) > originality.DEFAULTS["text"]
    assert originality.text_similarity(a, project(OTHER, [])) < .05


def test_structure_similarity_uses_styles_and_rhythm():
    base = scenes(["a", "b", "c", "d"], seconds=3)
    same = scenes(["w", "x", "y", "z"], seconds=3)
    other_styles = [dict(s, style=st) for s, st in zip(same, ["vox", "flat", "whatif", "engraving"])]
    other_rhythm = [dict(s, seconds=sec) for s, sec in zip(same, [1, 1, 1, 20])]
    assert originality.structure_similarity(project("", base), project("", same)) == 1
    assert originality.structure_similarity(project("", base), project("", other_styles)) < originality.DEFAULTS["structure"]
    assert originality.structure_similarity(project("", base), project("", other_rhythm)) < originality.DEFAULTS["structure"]


def test_dhash_tracks_visual_change():
    img = Image.new("RGB", (320, 180), "white")
    ImageDraw.Draw(img).rectangle((20, 20, 150, 160), fill="black")
    shifted = Image.new("RGB", (320, 180), "white")
    ImageDraw.Draw(shifted).rectangle((170, 20, 300, 160), fill="black")
    h = originality.dhash(img)
    assert originality.hash_similarity(h, originality.dhash(img.resize((640, 360)))) > .95
    assert originality.hash_similarity(h, originality.dhash(shifted)) < .8


def test_thresholds_are_configurable(monkeypatch):
    monkeypatch.setenv("ATOLYE_SIMILARITY_TEXT", "0.5")
    monkeypatch.setenv("ATOLYE_SIMILARITY_VISUAL", "nonsense")
    t = originality.thresholds()
    assert t["text"] == .5 and t["visual"] == originality.DEFAULTS["visual"]


@needs_ffmpeg
def test_render_warns_but_does_not_block(data):
    import jobs
    first = store.create("İlk yapım", "Shorts")
    store.update(first["id"], first["rev"], {"script": SCRIPT, "scenes": scenes(SCRIPT.split(". ")[:3])})
    jid = jobs.start(first["id"], 2, "render")
    state, _, events = wait_job(jid, settle="QA")
    assert state == "done"
    assert any("eşik aşılmadı" in e for e in events)  # nothing finished before it
    assert (data / (jid + ".keyframes.json")).is_file()

    copy = store.create("Kopya yapım", "Shorts")
    store.update(copy["id"], copy["rev"], {"script": SCRIPT, "scenes": scenes(SCRIPT.split(". ")[:3])})
    jid2 = jobs.start(copy["id"], 2, "render")
    state, output, events = wait_job(jid2, settle="QA")
    assert state == "done" and output == "MP4"  # warning only, render still delivered
    warnings = [e for e in events if e.startswith("Benzerlik uyarısı")]
    assert warnings and "İlk yapım" in warnings[-1] and "görsel" in warnings[-1] and "metin" in warnings[-1]
    report = __import__("json").loads((data / (jid2 + ".originality.json")).read_text(encoding="utf-8"))
    row = report["compared"][0]
    assert row["title"] == "İlk yapım" and row["text"] == 1 and row["visual"] > .95


@needs_ffmpeg
def test_originality_endpoint(owner, data):
    created = owner.post("/api/projects", json={"title": "Uç nokta", "format": "Shorts"}).get_json()
    body = owner.get(f"/api/p/{created['id']}/originality").get_json()
    assert set(body) == {"thresholds", "compared", "warnings"}
