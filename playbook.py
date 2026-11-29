"""Post-mortem → playbook learning loop.

When a video's retention curve has been matched to its scenes, a `postmortem`
assignment is queued for an agent. The agent returns a short post-mortem and at
most three proposed playbook rules. Rules wait as "pending" until the Kurucu
approves or rejects them; approved rules are part of every production brief.
"""
import json
import time

import store

MAX_RULES = 3
LOW_DATA_VIDEOS = 15
STATES = ("pending", "approved", "rejected")

SCHEMA = """CREATE TABLE IF NOT EXISTS playbook_rules(
  id INTEGER PRIMARY KEY, project TEXT, job TEXT, rule TEXT, evidence TEXT,
  state TEXT NOT NULL DEFAULT 'pending', low_data INTEGER NOT NULL DEFAULT 0,
  created REAL, decided REAL, decided_by TEXT)"""

PROMPT = ("Video post-mortem'i yaz. request.retention, izleyici tutma eğrisinin sahnelerle eşleşmesidir "
          "(second, percent, scene); request.scenes kurgu zaman çizelgesidir. Yalnız bu veriye dayan: en büyük "
          "düşüşleri ve tutunan bölümleri sahne adıyla ve saniyesiyle an, nedeni hipotez olarak yaz. "
          "Sonra gelecek videolar için en fazla 3 playbook kuralı öner: her kural tek cümlelik, uygulanabilir bir "
          "yapım talimatı olsun ve hangi gözleme dayandığını evidence alanında belirt. Mevcut playbook "
          "(brief_snapshot.playbook) ile çelişen ya da onu tekrarlayan kural önerme. data_note varsa kuralların "
          "kesinliğini buna göre yumuşat. Yalnız JSON nesnesi döndür: "
          '{"postmortem": "metin", "rules": [{"rule": "metin", "evidence": "metin"}]}')


def analyzed_videos(conn):
    return conn.execute("SELECT count(DISTINCT project) FROM jobs WHERE kind='postmortem' AND state='done'").fetchone()[0]


def data_note(conn):
    count = analyzed_videos(conn)
    if count >= LOW_DATA_VIDEOS:
        return ""
    return (f"Veri az: şimdiye kadar {count} video analiz edildi (ilk {LOW_DATA_VIDEOS} video boyunca öneriler "
            "tek videonun gürültüsünü taşıyabilir). Kuralları deneme olarak değerlendirin.")


def queue_postmortem(key, render_id, points, scenes):
    """Open one postmortem per project at a time; returns the job id or None if one is already open."""
    import jobs
    if not points:
        return None
    with store.db() as conn:
        if conn.execute("SELECT 1 FROM jobs WHERE project=? AND kind='postmortem' AND state IN ('queued','running')", (key,)).fetchone():
            return None
    timeline = [{"title": s.get("title", ""), "seconds": s.get("seconds"), "style": s.get("style"), "voice": s.get("voice", "")[:400]}
                for s in scenes]
    return jobs.queue_review(key, "postmortem", {"source": render_id or "", "retention": points[:400], "scenes": timeline})


def parse(output):
    text = output.strip()
    if text.startswith("```"):
        text = "\n".join(text.splitlines()[1:-1])
    try:
        body = json.loads(text)
    except ValueError:
        raise ValueError("Post-mortem JSON nesnesi olmalı: {postmortem, rules}.") from None
    if not isinstance(body, dict) or not isinstance(body.get("postmortem"), str) or not body["postmortem"].strip():
        raise ValueError("Post-mortem metni gerekli.")
    rules = body.get("rules", [])
    if not isinstance(rules, list) or len(rules) > MAX_RULES:
        raise ValueError(f"En fazla {MAX_RULES} playbook kuralı önerilebilir.")
    clean = []
    for r in rules:
        if not isinstance(r, dict) or not isinstance(r.get("rule"), str) or not 3 <= len(r["rule"].strip()) <= 300 \
                or not isinstance(r.get("evidence", ""), str) or len(r.get("evidence", "")) > 800:
            raise ValueError("Her kural 3–300 karakterlik 'rule' ve en fazla 800 karakterlik 'evidence' içermeli.")
        clean.append({"rule": r["rule"].strip(), "evidence": r.get("evidence", "").strip()})
    if len(body["postmortem"]) > 12000:
        raise ValueError("Post-mortem çok uzun.")
    return body["postmortem"].strip(), clean


def record(conn, jid, project, rules, note):
    now = time.time()
    for r in rules:
        conn.execute("INSERT INTO playbook_rules(project,job,rule,evidence,state,low_data,created) VALUES (?,?,?,?,?,?,?)",
                     (project, jid, r["rule"], r["evidence"], "pending", int(bool(note)), now))


def render_output(postmortem, rules, note):
    lines = [postmortem]
    if rules:
        lines += ["", "Önerilen playbook kuralları (Kurucu onayı bekliyor):"]
        lines += [f"{i}. {r['rule']}" + (f"\n   Dayanak: {r['evidence']}" if r["evidence"] else "") for i, r in enumerate(rules, 1)]
    if note:
        lines += ["", "⚠ " + note]
    return "\n".join(lines)


def listing():
    with store.db() as conn:
        rows = [dict(r) for r in conn.execute(
            "SELECT r.*, json_extract(p.doc,'$.title') AS title FROM playbook_rules r LEFT JOIN projects p ON p.id=r.project "
            "ORDER BY r.state!='pending', r.created DESC LIMIT 100")]
        note, count = data_note(conn), analyzed_videos(conn)
    return {"rules": rows, "dataNote": note, "analyzed": count, "lowDataUntil": LOW_DATA_VIDEOS}


def decide(rule_id, approve, actor):
    if type(rule_id) is not int or type(approve) is not bool:
        raise ValueError("Kural ve karar gerekli.")
    with store.db(True) as conn:
        if conn.execute("UPDATE playbook_rules SET state=?,decided=?,decided_by=? WHERE id=? AND state='pending'",
                        ("approved" if approve else "rejected", time.time(), actor, rule_id)).rowcount != 1:
            raise ValueError("Bekleyen kural bulunamadı.")
    return {"id": rule_id, "state": "approved" if approve else "rejected"}


def approved():
    try:
        with store.db() as conn:
            return [{"rule": r["rule"], "evidence": r["evidence"], "lowData": bool(r["low_data"])}
                    for r in conn.execute("SELECT rule,evidence,low_data FROM playbook_rules WHERE state='approved' ORDER BY decided")]
    except Exception:
        return []  # brief must never fail because of the playbook
