import json

import pytest

import jobs
import playbook
import production
import store
from helpers import scenes

CSV = "saniye,tutma_yuzdesi\n0,100\n1,92\n3,61\n5,58\n"
GOOD = json.dumps({"postmortem": "İkinci sahnede %31 düşüş var; açılış soruyu cevapladıktan sonra gerilim kalmıyor.",
                   "rules": [{"rule": "İlk cevabı 3. saniyeden önce verme.", "evidence": "Sahne 2, 1→3 sn: %92→%61"},
                             {"rule": "Her sahne yeni bir görsel eylemle başlasın.", "evidence": "Sahne 3 düz kaldı"}]},
                  ensure_ascii=False)


@pytest.fixture
def analysed(owner):
    created = owner.post("/api/projects", json={"title": "Analiz yapımı", "format": "Shorts"}).get_json()
    key = created["id"]
    store.update(key, created["rev"], {"scenes": scenes(["Açılış", "Cevap", "Kapanış"])})
    rev = store.get(key)["rev"]
    points = owner.post(f"/api/p/{key}/retention", json={"csv": CSV, "render": ""}).get_json()
    assert points and points[0]["scene"] == "Sahne 1"
    return owner, key, rev


def postmortems():
    return [a for a in jobs.assignments("claude") if a["kind"] == "postmortem"]


def test_retention_match_opens_one_postmortem(analysed):
    owner, key, _ = analysed
    [task] = postmortems()
    assert task["request"]["retention"][2]["percent"] == 61
    assert [s["title"] for s in task["request"]["scenes"]] == ["Sahne 1", "Sahne 2", "Sahne 3"]
    assert "Veri az" in task["data_note"] and "en fazla 3" in task["instruction"]
    owner.post(f"/api/p/{key}/retention", json={"csv": CSV, "render": ""})
    assert len(postmortems()) == 1  # no duplicate while one is open


def test_no_postmortem_without_matched_data(owner):
    key = owner.post("/api/projects", json={"title": "Boş", "format": "Shorts"}).get_json()["id"]
    assert owner.post(f"/api/p/{key}/retention", json={"csv": "a,b\n1,2", "render": ""}).get_json() == []
    assert postmortems() == []


def test_more_than_three_rules_or_bad_json_is_rejected(analysed):
    [task] = postmortems()
    four = json.dumps({"postmortem": "x", "rules": [{"rule": f"Kural {i}"} for i in range(4)]})
    for bad in (four, "serbest metin", json.dumps({"rules": []})):
        with pytest.raises(ValueError):
            jobs.deliver(task["id"], bad)
    assert len(postmortems()) == 1  # still open, nothing stored
    assert playbook.listing()["rules"] == []


def test_rules_wait_for_founder_then_enter_brief(analysed, make_app):
    owner, key, _ = analysed
    [task] = postmortems()
    jobs.deliver(task["id"], GOOD)
    done = {j["id"]: j for j in jobs.listing(key)}[task["id"]]
    assert done["state"] == "done" and "Kurucu onayı bekliyor" in done["output"] and "Veri az" in done["output"]

    listing = owner.get("/api/playbook").get_json()
    assert [r["state"] for r in listing["rules"]] == ["pending", "pending"]
    assert all(r["low_data"] == 1 for r in listing["rules"]) and listing["analyzed"] == 1
    assert production.report(store.get(key))["playbook"] == []  # pending rules are not in the brief

    first, second = (r["id"] for r in listing["rules"])
    assert owner.post("/api/playbook/decide", json={"id": first, "approve": True}).status_code == 200
    assert owner.post("/api/playbook/decide", json={"id": second, "approve": False}).status_code == 200
    assert owner.post("/api/playbook/decide", json={"id": first, "approve": False}).status_code == 400  # decided once

    brief = production.report(store.get(key))["playbook"]
    assert [r["rule"] for r in brief] == ["İlk cevabı 3. saniyeden önce verme."]
    other = store.create("Sonraki video", "Shorts")
    assert production.report(other)["playbook"] == brief  # applies to every production brief


def test_mcp_production_brief_carries_playbook(analysed):
    import asyncio
    import mcp_server
    owner, key, _ = analysed
    [task] = postmortems()
    jobs.deliver(task["id"], GOOD)
    rule = owner.get("/api/playbook").get_json()["rules"][0]
    owner.post("/api/playbook/decide", json={"id": rule["id"], "approve": True})
    result = asyncio.run(mcp_server.mcp.call_tool("production_brief", {"project_id": key}))
    text = json.dumps([c.text for c in (result[0] if isinstance(result, tuple) else result)], ensure_ascii=False)
    assert rule["rule"] in text


def test_only_local_founder_decides(analysed, make_app):
    owner, key, _ = analysed
    jobs.deliver(postmortems()[0]["id"], GOOD)
    rule_id = owner.get("/api/playbook").get_json()["rules"][0]["id"]
    with store.db(True) as c:  # give a partner a valid session on the shared app
        from app import digest
        c.execute("INSERT INTO sessions VALUES (?,?,?)", (digest("partner-token"), "partner", 4e9))
    partner = make_app(False).test_client()
    partner.set_cookie("atolye", "partner-token", domain="localhost")
    assert partner.get("/api/playbook").status_code == 200
    assert partner.post("/api/playbook/decide", json={"id": rule_id, "approve": True}).status_code == 403


def test_low_data_warning_disappears_after_15_videos(data):
    with store.db(True) as c:
        for i in range(15):
            c.execute("INSERT INTO jobs(id,project,rev,kind,state,output,created) VALUES (?,?,?,?,?,?,?)",
                      (f"{i:032x}", f"p{i}", 1, "postmortem", "done", "", 0))
        assert playbook.data_note(c) == ""
        c.execute("DELETE FROM jobs WHERE id=?", (f"{0:032x}",))
        assert "14 video" in playbook.data_note(c)
