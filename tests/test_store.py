import store


def test_clean_database_gets_schema(data):
    with store.db() as c:
        tables = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"projects", "sessions", "invites", "jobs", "versions", "workflows"} <= tables
    with store.db() as c:
        columns = {r["name"] for r in c.execute("PRAGMA table_info(jobs)")}
    assert {"provider", "request", "events", "workflow", "skill_bundle"} <= columns


def test_initialize_is_idempotent(data):
    store.initialize()
    store.initialize()
    assert len(store.projects()) == 1  # the seeded sample, only once


def test_create_and_read_project(data):
    created = store.create("Deneme yapımı", "Belgesel", brief="Kısa not")
    fetched = store.get(created["id"])
    assert fetched["title"] == "Deneme yapımı"
    assert fetched["format"] == "Belgesel"
    assert fetched["brief"] == "Kısa not"
    assert fetched["rev"] == 1
    assert any(p["id"] == created["id"] for p in store.projects())


def test_create_project_over_http(owner):
    response = owner.post("/api/projects", json={"title": "HTTP yapımı", "format": "Shorts"})
    assert response.status_code == 200
    key = response.get_json()["id"]
    assert owner.get(f"/api/p/{key}").get_json()["title"] == "HTTP yapımı"
