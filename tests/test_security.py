import time

import store
from app import digest


def test_local_app_rejects_foreign_host(make_app):
    client = make_app(True).test_client()
    assert client.get("/static/studio.html").status_code == 200
    assert client.get("/static/studio.html", headers={"Host": "evil.example"}).status_code == 403


def test_post_rejects_foreign_origin(owner):
    response = owner.post("/api/session", json={}, headers={"Origin": "https://evil.example"})
    assert response.status_code == 403
    assert owner.post("/api/session", json={}, headers={"Origin": "http://localhost"}).status_code == 200


def test_post_rejects_non_json_body(owner):
    response = owner.post("/api/session", data="title=x", content_type="application/x-www-form-urlencoded")
    assert response.status_code == 403


def test_api_requires_session_cookie(make_app):
    client = make_app(True).test_client()
    assert client.get("/api/home").status_code == 401
    client.post("/api/session", json={})
    assert client.get("/api/home").status_code == 200


def test_bogus_cookie_is_unauthorized(make_app):
    client = make_app(True).test_client()
    client.set_cookie("atolye", "not-a-real-token", domain="localhost")
    assert client.get("/api/home").status_code == 401


def test_shared_app_never_signs_in_without_invite(make_app):
    client = make_app(False).test_client()
    assert client.post("/api/session", json={}).status_code == 401


def _issue_invite(owner, data):
    (data / "remote.txt").write_text("https://demo-tunnel.trycloudflare.com", encoding="ascii")
    response = owner.post("/api/invite", json={})
    assert response.status_code == 200, response.get_json()
    return response.get_json()["url"].split("#davet=", 1)[1]


def test_invite_is_single_use(owner, make_app, data):
    token = _issue_invite(owner, data)
    shared = make_app(False)
    first = shared.test_client().post("/api/join", json={"token": token})
    assert first.status_code == 200
    assert first.get_json()["seat"] == "partner"
    second = shared.test_client().post("/api/join", json={"token": token})
    assert second.status_code == 400


def test_expired_invite_is_rejected(make_app):
    token = "expired-invite-token"
    with store.db(True) as c:
        c.execute("INSERT INTO invites VALUES (?,?)", (digest(token), time.time() - 1))
    response = make_app(False).test_client().post("/api/join", json={"token": token})
    assert response.status_code == 400
    with store.db() as c:
        assert c.execute("SELECT count(*) FROM sessions WHERE seat='partner'").fetchone()[0] == 0


def test_invite_only_from_local_owner(make_app, data):
    (data / "remote.txt").write_text("https://demo-tunnel.trycloudflare.com", encoding="ascii")
    shared = make_app(False).test_client()
    assert shared.post("/api/invite", json={}).status_code == 401
