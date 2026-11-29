"""Shared project state for the web application and its local MCP server."""
import json
import math
import os
import re
import sqlite3
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
import editorial
import production
from runtime_paths import ROOT, DATA

DATA.mkdir(parents=True, exist_ok=True)
STYLES = tuple(editorial.LOOKS)
TEXT = ("title","brief","research","script","review","analysis","metrics","outline","hooks","shorts","voiceplan","packaging","metadata")
FIELDS = {*TEXT,"format","scenes","profile","beats","mix"}
SOURCE = "https://pancanal.com/en/design-of-the-locks/"

class Conflict(ValueError):
    pass

@contextmanager
def db(write=False):
    conn = sqlite3.connect(DATA / "studio.sqlite3", timeout=15)
    conn.row_factory = sqlite3.Row
    try:
        if write:
            conn.execute("BEGIN IMMEDIATE")
        yield conn
        conn.commit()
    finally:
        conn.close()

def blank(title, fmt):
    if not isinstance(title, str) or not title.strip() or len(title) > 180 or fmt not in ("Shorts", "Belgesel"):
        raise ValueError("Bir proje adı ve geçerli format seçin.")
    return dict.fromkeys(TEXT, "") | dict(title=title.strip(), format=fmt, scenes=[], beats=[],notes=[], approvals={},profile=editorial.profile({"format":fmt}))

def normalized(doc):
    p=dict.fromkeys(TEXT,"") | {"beats":[],"mix":{}} | json.loads(doc)
    p["profile"]=editorial.profile(p)
    return p

def insert(c, p):
    key = uuid.uuid4().hex[:16]
    c.execute("INSERT INTO projects VALUES (?,?,?,?)", (key, 1, time.time(), json.dumps(p, ensure_ascii=False)))
    return key

def initialize():
    with db() as c:
        c.execute("PRAGMA journal_mode=WAL")
        c.executescript("""
        CREATE TABLE IF NOT EXISTS projects(id TEXT PRIMARY KEY, rev INTEGER, updated REAL, doc TEXT);
        CREATE TABLE IF NOT EXISTS sessions(digest TEXT PRIMARY KEY, seat TEXT, expires REAL);
        CREATE TABLE IF NOT EXISTS invites(digest TEXT PRIMARY KEY, expires REAL);
        CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY, project TEXT, rev INTEGER, kind TEXT, state TEXT, output TEXT, created REAL);
        CREATE TABLE IF NOT EXISTS versions(id INTEGER PRIMARY KEY, project TEXT, rev INTEGER, field TEXT, value TEXT, created REAL);
        CREATE TABLE IF NOT EXISTS workflows(id TEXT PRIMARY KEY, project TEXT, template TEXT, provider TEXT, step INTEGER, job TEXT, state TEXT, created REAL);
        """)
    with db() as c:
        import playbook
        c.execute(playbook.SCHEMA)
    with db(True) as c:
        if "provider" not in {r["name"] for r in c.execute("PRAGMA table_info(jobs)")}:
            c.execute("ALTER TABLE jobs ADD COLUMN provider TEXT NOT NULL DEFAULT 'codex'")
        for field,definition in {"request":"TEXT DEFAULT '{}'","events":"TEXT DEFAULT '[]'","applied":"INTEGER","finished":"REAL","brief_snapshot":"TEXT","workflow":"TEXT","workflow_step":"INTEGER","skill_bundle":"TEXT","evidence_snapshot":"TEXT"}.items():
            if field not in {r["name"] for r in c.execute("PRAGMA table_info(jobs)")}:
                c.execute(f"ALTER TABLE jobs ADD COLUMN {field} {definition}")
        if "focus" not in {r["name"] for r in c.execute("PRAGMA table_info(workflows)")}:
            c.execute("ALTER TABLE workflows ADD COLUMN focus TEXT NOT NULL DEFAULT ''")
        c.execute("CREATE INDEX IF NOT EXISTS jobs_workflow_step ON jobs(workflow,workflow_step,created)")
        c.execute("""UPDATE jobs SET workflow=w.id,workflow_step=w.step FROM workflows w
                     WHERE jobs.id=w.job AND jobs.project=w.project AND jobs.workflow IS NULL""")
        if c.execute("SELECT 1 FROM projects LIMIT 1").fetchone():
            return
        p = blank("Panama’da bir gemi nasıl yükselir?", "Shorts")
        objects = [dict(shape="lock", position=[0,0,0], size=[8,4,1.2], color="#899989"),
                   dict(shape="ship", position=[0,0,.72], end=[0,0,1.2], size=[5,1.5,1.25], color="#b45c40")]
        p.update(brief="Bir konteyner gemisinin deniz seviyesinden Gatún Gölü’ne nasıl çıktığını, havuzun içine bakarak anlat.", research="Birincil kaynak · Panama Kanal İdaresi\n"+SOURCE+"\nOrijinal havuzlar yerçekimiyle dolar. Su, duvarlardaki kanallardan geçerek havuz tabanına dağılır.",
                 script="Bir gemi, dağın üzerinden nasıl geçer? Panama’da önce geminin altındaki su yükselir. Daha yüksekteki gölden gelen su, kanallardan geçerek havuzu doldurur. Gemi de suyla birlikte yükselir.",
                 scenes=[dict(title=t, voice=v, seconds=s, style=style, objects=objects) for t,v,s,style in [
                     ("Su merdiveni","Bir gemi, dağın üzerinden nasıl geçer?",4,"diorama"),
                     ("Duvarın içinden","Gölden gelen su, kanallar boyunca havuza dolar.",5,"engraving"),
                     ("Bir üst seviye","Gemi de suyla birlikte yükselir.",4,"miniature")]])
        insert(c,p)

def projects():
    with db() as c:
        return [dict(id=r["id"], rev=r["rev"], title=json.loads(r["doc"])["title"], format=json.loads(r["doc"])["format"]) for r in c.execute("SELECT * FROM projects ORDER BY updated DESC")]

def create(title, fmt, prefs=None, brief=""):
    p=blank(title,fmt)
    if not isinstance(brief,str) or len(brief)>42000:
        raise ValueError("Yapım notu çok uzun.")
    p["brief"]=brief
    if prefs is not None:
        validate_profile(prefs)
        if fmt=="Shorts" and prefs.get("target",45)>180:
            raise ValueError("Shorts için hedef en fazla 180 saniye olabilir.")
        p["profile"].update(prefs)
    with db(True) as c:
        key = insert(c,p)
    return get(key)

def get(key):
    with db() as c:
        r = c.execute("SELECT * FROM projects WHERE id=?", (key,)).fetchone()
        if not r:
            raise KeyError("Proje bulunamadı.")
        return normalized(r["doc"]) | dict(id=key, rev=r["rev"])

def mutate(key, rev, edit, side_effect=None, base=None):
    with db(True) as c:
        r=c.execute("SELECT * FROM projects WHERE id=?", (key,)).fetchone()
        if not r:
            raise KeyError("Proje bulunamadı.")
        p=normalized(r["doc"])
        if rev!=r["rev"] and (base is None or any(p[field]!=value for field,value in base.items())):
            raise Conflict("Proje başka bir oturumda değişti. Taslağınızı kopyalayıp güncel sürümü açın.")
        rev=r["rev"]
        edit(p)
        previous=normalized(r["doc"])
        for field in ("script","outline","hooks","beats","scenes"):
            if previous[field]!=p[field] and previous[field]:
                c.execute("INSERT INTO versions(project,rev,field,value,created) VALUES (?,?,?,?,?)",(key,rev,field,json.dumps(previous[field],ensure_ascii=False),time.time()))
        c.execute("UPDATE projects SET rev=rev+1,updated=?,doc=? WHERE id=?", (time.time(),json.dumps(p,ensure_ascii=False),key))
        if side_effect:
            side_effect(c,rev+1)
        return p | dict(id=key,rev=rev+1)

def vector(v, positive=False):
    return isinstance(v,list) and len(v)==3 and all(type(x) in (float,int) and math.isfinite(x) and (0<x<=100 if positive else abs(x)<=100) for x in v)

def validate_profile(p):
    choices={"genre":editorial.GENRES,"videoType":editorial.TYPES,"look":STYLES,"engine":editorial.ENGINES,"language":editorial.LANGUAGES}
    if not isinstance(p,dict) or p.keys()-{*choices,"audience","target","tolerance","durationPolicy","wordsPerMinute","qualityChecks","narrator",*production.TEXT_FIELDS} or any(p[k] not in choice for k,choice in choices.items() if k in p):
        raise ValueError("Yapım ayarlarında geçersiz seçim.")
    for field,lo,hi in (("target",3,900),("tolerance",0,180),("wordsPerMinute",70,240)):
        if field in p and (type(p[field])!=int or not lo<=p[field]<=hi):
            raise ValueError("Hedef süre, tolerans veya okuma hızı aralık dışında.")
    for field in ("audience",*production.TEXT_FIELDS):
        if field in p and (not isinstance(p[field],str) or len(p[field])>2500):
            raise ValueError("Brif alanı en fazla 2500 karakter olabilir.")
    if p.get("durationPolicy","guide") not in ("guide","limit"):
        raise ValueError("Geçersiz süre politikası.")
    if "qualityChecks" in p and (not isinstance(p["qualityChecks"],list) or len(p["qualityChecks"])>len(production.QUALITY) or any(not isinstance(k,str) or k not in production.QUALITY for k in p["qualityChecks"])):
        raise ValueError("Geçersiz kalite ölçütü.")
    if "narrator" in p:
        production.validate_narrator(p["narrator"])

def validate_beats(beats):
    if not isinstance(beats,list) or len(beats)>32:
        raise ValueError("En fazla 32 anlatı bölümü eklenebilir.")
    for b in beats:
        if not isinstance(b,dict) or b.keys()-{"title","voice","visual","source","seconds"} or any(not isinstance(b.get(k,""),str) or len(b.get(k,""))>2000 for k in ("title","voice","visual","source")) or type(b.get("seconds")) not in (int,float) or not 1<=b["seconds"]<=60:
            raise ValueError("Bölüm metni ve süresini kontrol edin.")

def validate_scenes(scenes):
    if not isinstance(scenes,list) or len(scenes)>32:
        raise ValueError("En fazla 32 sahne eklenebilir.")
    total=0
    for s in scenes:
        if not isinstance(s,dict) or s.get("style") not in STYLES or not isinstance(s.get("title"),str) or not s["title"].strip() or len(s["title"])>180 or not isinstance(s.get("voice",""),str) or len(s.get("voice",""))>2000:
            raise ValueError("Sahne başlığını, anlatımı ve görsel dili kontrol edin.")
        if type(s.get("seconds")) not in (float,int) or not 1<=s["seconds"]<=60:
            raise ValueError("Her sahne 1–60 saniye olmalı.")
        total+=s["seconds"]
        for field,lo,hi in [("rate",.65,1.5),("pitch",.75,1.35),("volume",0,1),("audioStart",0,300),("audioEnd",0,300),("zoomFrom",.5,2.5),("zoomTo",.5,2.5),("mediaOpacity",.1,1)]:
            if field in s and (type(s[field]) not in (int,float) or not lo<=s[field]<=hi):
                raise ValueError("Geçersiz ses ayarı.")
        if s.get("audioId") and not re.fullmatch("[0-9a-f]{64}",str(s["audioId"])):
            raise ValueError("Geçersiz kayıt kimliği.")
        if s.get("mediaId") and not re.fullmatch("[0-9a-f]{64}",str(s["mediaId"])):
            raise ValueError("Geçersiz görsel kimliği.")
        if s.get("clipId") and not re.fullmatch("[0-9a-f]{64}",str(s["clipId"])):
            raise ValueError("Geçersiz klip kimliği.")
        if s.get("clipLayout","pip") not in ("pip","full"):
            raise ValueError("Geçersiz klip yerleşimi.")
        for k,lo,hi in (("clipIn",0,300),("clipAt",0,60),("clipLength",.1,60)):
            if k in s and (type(s[k]) not in (int,float) or not lo<=s[k]<=hi):
                raise ValueError("Klip zamanlaması geçersiz.")
        for field,limit in [("voiceName",512),("audioName",160),("spokenText",2000),("overlay",90),("mediaCredit",600)]:
            if field in s and (not isinstance(s[field],str) or len(s[field])>limit):
                raise ValueError("Geçersiz ses adı.")
        if s.get("voiceEngine","windows") not in ("windows","piper","kokoro","azure","elevenlabs","recording","silent"):
            raise ValueError("Geçersiz ses motoru.")
        if "voiceLanguage" in s and not re.fullmatch(r"[a-z]{2}-[A-Z]{2}",str(s["voiceLanguage"])):
            raise ValueError("Geçersiz ses dili.")
        if s.get("voiceTone","plain") not in production.TONES:
            raise ValueError("Geçersiz ses tonu.")
        for k,hi in (("emphasis",1),("pauseMs",900)):
            if k in s and (type(s[k]) not in (int,float) or not 0<=s[k]<=hi):
                raise ValueError("Geçersiz tonlama ayarı.")
        if s.get("captionMode","line") not in ("line","short","none"):
            raise ValueError("Geçersiz altyazı biçimi.")
        if s.get("audioRole","A") not in ("A","B","C"):
            raise ValueError("Geçersiz anlatıcı kanalı.")
        if s.get("fade","cut") not in ("cut","in","out","both"):
            raise ValueError("Geçersiz geçiş.")
        objs=s.get("objects",[])
        if not isinstance(objs,list) or len(objs)>32:
            raise ValueError("Bir sahnede en fazla 32 nesne kullanılabilir.")
        for obj in objs:
            if not isinstance(obj,dict) or obj.get("shape") not in ("box","sphere","cylinder","ship","lock") or not vector(obj.get("position")) or not vector(obj.get("size"),True) or ("end" in obj and not vector(obj["end"])) or not re.fullmatch(r"#[0-9a-fA-F]{6}",str(obj.get("color",""))):
                raise ValueError("Nesne biçimi, rengi veya koordinatları geçersiz.")
    if total>900:
        raise ValueError("Önizleme süresi toplam 15 dakikayı aşamaz.")

def update(key,rev,changes,side_effect=None,base=None):
    if not isinstance(changes,dict) or not changes or changes.keys()-FIELDS:
        raise ValueError("Geçersiz düzenleme alanı.")
    for f,v in changes.items():
        if f=="scenes":
            validate_scenes(v)
        elif f=="profile":
            validate_profile(v)
        elif f=="beats":
            validate_beats(v)
        elif f=="mix":
            if not isinstance(v,dict) or v.keys()-{"musicId","musicName","musicVolume","musicDuck"}:
                raise ValueError("Geçersiz müzik ayarı.")
            if (v.get("musicId") and not re.fullmatch("[0-9a-f]{64}",str(v["musicId"]))) or type(v.get("musicDuck",True)) is not bool or type(v.get("musicVolume",.16)) not in (int,float) or not 0<=v.get("musicVolume",.16)<=.65 or not isinstance(v.get("musicName",""),str) or len(v.get("musicName",""))>180:
                raise ValueError("Geçersiz müzik kaydı veya seviyeleri.")
        elif f=="format" and v not in ("Shorts","Belgesel"):
            raise ValueError("Geçersiz format.")
        elif not isinstance(v,str) or len(v)>42000 or (f=="title" and (not v.strip() or len(v)>180)):
            raise ValueError("Metin uzunluğunu kontrol edin.")
    def edit(p):
        if changes.keys()-{"metrics","analysis"}:
            p["approvals"]={}
        for field,value in changes.items():
            p[field]=p[field]|value if field=="profile" else value
        if "profile" in changes and "target" in changes["profile"] and p["format"]=="Shorts" and p["profile"]["target"]>180:
            raise ValueError("Shorts için hedef en fazla 180 saniye olabilir.")
        if changes.keys() & {"scenes","format"}:
            production.validate_duration(p,p["scenes"])
    if base is not None and (not isinstance(base,dict) or base.keys()!=changes.keys()):
        raise ValueError("Düzenleme başlangıç sürümü geçersiz.")
    return mutate(key,rev,edit,side_effect,base)

def note(key,rev,actor,message):
    if not isinstance(message,str) or not message.strip() or len(message)>4000:
        raise ValueError("1–4000 karakterlik bir not yazın.")
    return mutate(key,rev,lambda p:p["notes"].append(dict(actor=actor,text=message.strip(),at=time.time())))

def approve(key,rev,actor):
    def edit(p):
        if not p["script"].strip() or not p["scenes"]:
            raise ValueError("Onay için senaryo ve en az bir sahne gerekli.")
        p["approvals"][actor]=time.time()
    return mutate(key,rev,edit)
