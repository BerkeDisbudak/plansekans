"""YouTube measurements imported from Studio or read from the official APIs."""
import csv
import io
import json
import math
import os
import re
import shutil
import statistics
import subprocess
import sys
import importlib.util
import time
import unicodedata
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib import error, parse, request as http

from flask import Blueprint, g, jsonify, request
import store
from local_credentials import read_credentials

bp = Blueprint("performance", __name__, url_prefix="/api/performance")
TOKEN = Path(os.getenv("ATOLYE_YOUTUBE_TOKEN_PATH", Path.home() / ".openclaw" / "skills-config" / "youtube" / "token.json"))
YT = "YouTube Analytics API"
CSV = "YouTube Studio CSV"
FORMATS = ("Shorts", "Video", "Canlı")
ID = re.compile(r"[A-Za-z0-9_-]{11}")
SCHEMA = """
CREATE TABLE IF NOT EXISTS yt_reports (
  id INTEGER PRIMARY KEY, source TEXT, channel TEXT, start TEXT, end TEXT, scope TEXT,
  captured TEXT, payload TEXT, UNIQUE(source,channel,start,end,scope)
);
CREATE TABLE IF NOT EXISTS yt_channels (url TEXT PRIMARY KEY, captured TEXT, payload TEXT);
CREATE TABLE IF NOT EXISTS yt_watched (
  id TEXT PRIMARY KEY, channel TEXT, title TEXT, format TEXT, published TEXT
);
CREATE TABLE IF NOT EXISTS yt_snapshots (
  video TEXT, captured TEXT, source TEXT, views INTEGER, likes INTEGER, comments INTEGER,
  PRIMARY KEY(video,captured,source)
);
"""
@bp.record_once
def setup(state):
    with store.db() as conn:
        conn.executescript(SCHEMA)

def utcnow():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

def valid_id(value):
    value = str(value or "").strip()
    if not ID.fullmatch(value):
        u = parse.urlsplit(value)
        if u.hostname == "youtu.be":
            value = u.path.strip("/")
        elif u.hostname in ("www.youtube.com", "youtube.com", "m.youtube.com"):
            value = u.path.split("/")[-1] if u.path.startswith(("/shorts/","/live/","/embed/")) else parse.parse_qs(u.query).get("v",[""])[0]
    if not ID.fullmatch(value):
        raise ValueError("YouTube video bağlantısı veya 11 karakterli video kimliği girin.")
    return value

def date_field(value):
    try:
        return date.fromisoformat(str(value)).isoformat()
    except ValueError:
        try:
            return datetime.strptime(str(value), "%d.%m.%Y").date().isoformat()
        except ValueError:
            raise ValueError("Tarih YYYY-AA-GG veya GG.AA.YYYY biçiminde olmalı.") from None

def period(body):
    first, last = date_field(body.get("start")), date_field(body.get("end"))
    if first > last:
        raise ValueError("Rapor başlangıcı bitişten sonra olamaz.")
    return first, last

def small(value, default, limit=160):
    value = str(value or default).strip()
    if not value or len(value) > limit:
        raise ValueError("Adı ve metin uzunluğunu kontrol edin.")
    return value

def normalized(raw):
    raw = unicodedata.normalize("NFKD",str(raw).lower().replace("ı","i"))
    return re.sub(r"[^a-z0-9]", "", "".join(ch for ch in raw if not unicodedata.combining(ch)))

ALIASES = {
    "views": ("views","view count","görüntüleme","görüntülemeler","izlenme sayısı","görüntüleme sayısı"),
    "hours": ("watch time (hours)","izlenme süresi (saat)","izleme süresi (saat)"),
    "impressions": ("impressions","gösterimler","gösterim sayısı"),
    "ctr": ("impressions click-through rate (%)","impressions click-through rate","gösterim tıklama oranı (%)","gösterimlerin tıklama oranı (%)"),
    "avg_seconds": ("average view duration","ortalama görüntüleme süresi","ortalama izlenme süresi","ortalama izleme süresi"),
    "avg_percent": ("average percentage viewed (%)","average percentage viewed","ortalama görüntüleme yüzdesi (%)","ortalama izlenme yüzdesi (%)"),
    "day": ("date","day","tarih","gün"),
    "video": ("content","video","video id","içerik","video kimliği"),
    "title": ("video title","title","video başlığı","başlık"),
}
FIELDS = ("views","hours","impressions","ctr","avg_seconds","avg_percent")
HEADER = {normalized(v):k for k, group in ALIASES.items() for v in group}

def number(value, key, turkish=False):
    if value is None or str(value).strip() in ("","—","-","--","N/A"):
        return None
    raw = str(value).strip().replace("%","").replace(" ","").replace("\u00a0","")
    if key == "avg_seconds" and ":" in raw:
        parts = [float(x) for x in raw.split(":")]
        if len(parts) not in (2,3) or any(x<0 or x>=60 for x in parts[1:]):
            raise ValueError("Ortalama izlenme süresini kontrol edin.")
        val = sum(x*60**i for i,x in enumerate(reversed(parts)))
    else:
        if "," in raw and "." in raw:
            raw = raw.replace(".","").replace(",",".") if raw.rfind(",")>raw.rfind(".") else raw.replace(",","")
        elif "," in raw:
            raw = raw.replace(",","") if not turkish and re.fullmatch(r"\d{1,3}(,\d{3})+", raw) else raw.replace(",",".")
        elif turkish and key in ("views","likes","comments","impressions") and re.fullmatch(r"\d{1,3}(\.\d{3})+",raw):
            raw = raw.replace(".","")
        val = float(raw)
    if not math.isfinite(val) or val<0 or val>1e16 or (key=="ctr" and val>100):
        raise ValueError("Metrik geçerli bir sayı olmalı.")
    if key in ("views","likes","comments","impressions"):
        if not val.is_integer():
            raise ValueError("Sayaç değerleri tam sayı olmalı.")
        return int(val)
    return val

def parse_studio(text, first, last):
    if not isinstance(text,str) or not text.strip() or len(text)>470000:
        raise ValueError("Boş olmayan, 450 KB altında bir Studio CSV seçin.")
    lines = text.lstrip("\ufeff").splitlines()
    for idx,line in enumerate(lines[:20]):
        for sep in (",",";","\t"):
            cols = next(csv.reader([line],delimiter=sep))
            keys = [HEADER.get(normalized(c)) for c in cols]
            if set(keys).intersection(FIELDS) and set(keys).intersection(("video","title","day")):
                break
        else:
            continue
        break
    else:
        raise ValueError("Video veya Tarih sütununu ve Görüntüleme, İzlenme süresi, Gösterimler ya da CTR sütunlarından birini içeren Studio CSV seçin.")
    tr = bool(set(normalized(x) for x in cols).intersection({"icerik","tarih","gun","goruntuleme","goruntulemeler","videobasligi","gosterimler"}))
    videos, days, total = [], [], None
    daily_detail = False
    for i,values in enumerate(csv.reader(io.StringIO("\n".join(lines[idx+1:])), delimiter=sep), idx+2):
        if not any(values):
            continue
        row = {k:v.strip() for k,v in zip(keys,values) if k}
        try:
            metrics = {k:number(row.get(k),k,tr) for k in FIELDS}
        except ValueError as exc:
            raise ValueError(f"{i}. satırda metrik okunamadı. {exc}") from None
        if all(v is None for v in metrics.values()):
            continue
        if any(normalized(row.get(key,"")) in ("total","totals","toplam") for key in ("day","video","title")):
            # A filtered chart may contain one total per video/date. Only the unqualified total is channel-wide.
            if not any(row.get(key) and normalized(row[key]) not in ("total","totals","toplam") for key in ("day","video","title")):
                total = metrics
            continue
        if row.get("day"):
            when = date_field(row["day"])
            if not first<=when<=last:
                raise ValueError(f"{when} seçilen rapor döneminin dışında.")
            if row.get("video") or row.get("title"):
                daily_detail = True
            days.append(dict(day=when,video=row.get("video",""),title=row.get("title",""),**metrics))
        elif row.get("video") or row.get("title"):
            videos.append(dict(video=row.get("video",""),title=row.get("title") or row["video"],**metrics))
    if not videos and not days and not total:
        raise ValueError("Raporun veri satırı bulunamadı.")
    if len(days)+len(videos)>5000:
        raise ValueError("En fazla 5000 satırlık bir dönem seçin.")
    scope = "video-day" if daily_detail else "days" if days else "videos"
    return dict(videos=videos,days=days,total=total,scope=scope)

def save_report(source,channel,first,last,report):
    captured = utcnow()
    with store.db(True) as conn:
        record = conn.execute("""INSERT INTO yt_reports(source,channel,start,end,scope,captured,payload)
          VALUES(?,?,?,?,?,?,?) ON CONFLICT(source,channel,start,end,scope)
          DO UPDATE SET captured=excluded.captured,payload=excluded.payload RETURNING id""",
          (source,channel,first,last,report["scope"],captured,json.dumps(report,ensure_ascii=False))).fetchone()
    return record[0]

def fetch(url, params=None, token=None, form=None):
    if params:
        url += "?"+parse.urlencode(params)
    headers = {"Accept":"application/json"}
    if token:
        headers["Authorization"] = "Bearer "+token
    req = http.Request(url, data=parse.urlencode(form).encode() if form else None, headers=headers)
    try:
        with http.urlopen(req,timeout=15) as response:
            return json.load(response)
    except error.HTTPError as exc:
        raise ValueError(f"Google hizmeti isteği reddetti (HTTP {exc.code}). Hesap iznini ve kotayı kontrol edin.") from None
    except (OSError,ValueError):
        raise ValueError("Google hizmetine ulaşılamadı. Bağlantıyı kontrol edin veya Studio CSV aktarın.") from None

def youtube_connected():
    return bool(read_credentials("youtube-studio").get("refresh_token") or TOKEN.is_file())

def youtube_api_key():
    return os.getenv("YOUTUBE_API_KEY") or read_credentials("youtube-data").get("key","")

def analytics_token():
    try:
        data = read_credentials("youtube-studio")
        if not data and TOKEN.is_file():
            data = json.loads(TOKEN.read_text(encoding="utf-8"))
        if data.get("refresh_token"):
            return fetch("https://oauth2.googleapis.com/token", form={k:data[k] for k in ("refresh_token","client_id","client_secret")} | {"grant_type":"refresh_token"})["access_token"]
        return data["token"]
    except (OSError,KeyError,json.JSONDecodeError):
        raise ValueError("Yerel YouTube oturumu eksik. Studio CSV aktarabilirsiniz.") from None

def query_report(token, params):
    response = fetch("https://youtubeanalytics.googleapis.com/v2/reports", params, token)
    keys = [c["name"] for c in response.get("columnHeaders",[])]
    return [dict(zip(keys,row)) for row in response.get("rows",[])]

def measurements(row):
    minutes=row.get("estimatedMinutesWatched")
    return {"views":row.get("views"),"hours":minutes/60 if minutes is not None else None,
            "avg_seconds":row.get("averageViewDuration"), "avg_percent":row.get("averageViewPercentage")}

@bp.post("/import")
def import_report():
    body = request.get_json()
    first,last = period(body)
    report = parse_studio(body.get("csv",""), first,last)
    channel = small(body.get("channel"),"Kanalım")
    return jsonify(id=save_report(CSV,channel,first,last,report))

@bp.post("/sync")
def sync_report():
    if getattr(g,"seat","owner") != "owner":
        raise ValueError("Yerel hesap bağlantısını kurucu yenileyebilir.")
    body=request.get_json()
    first,last=period(body)
    token=analytics_token()
    channel=fetch("https://www.googleapis.com/youtube/v3/channels",{"part":"snippet","mine":"true"},token).get("items",[])
    if not channel:
        raise ValueError("Yetkilendirilmiş hesapta YouTube kanalı bulunamadı.")
    title=channel[0]["snippet"]["title"]+" · "+channel[0]["id"]
    params={"ids":"channel==MINE","metrics":"views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage","startDate":first,"endDate":last}
    selected = valid_id(body["video"]) if body.get("video") else ""
    if selected:
        params["filters"]="video=="+selected
    totals=query_report(token,params)
    daily=query_report(token,params | {"dimensions":"day","sort":"day"})
    top=query_report(token,params | {"dimensions":"video","sort":"-views","maxResults":50}) if not selected else []
    ids=[r["video"] for r in top] or ([selected] if selected else [])
    items=fetch("https://www.googleapis.com/youtube/v3/videos",{"part":"snippet","id":",".join(ids)},token).get("items",[]) if ids else []
    titles={i["id"]:i["snippet"]["title"] for i in items}
    if not (totals or daily or top):
        raise ValueError("Bu dönemde raporlanabilir veri yok.")
    report={"total":measurements(totals[0]) if totals else None, "days":[{"day":r["day"],**measurements(r)} for r in daily],
            "videos":[{"video":r["video"],"title":titles.get(r["video"],r["video"]),**measurements(r)} for r in top],
            "scope":"video:"+selected if selected else "channel", "label":titles.get(selected,selected) if selected else ""}
    return jsonify(id=save_report(YT,title,first,last,report))

def parse_time(value):
    try:
        instant=datetime.fromisoformat(str(value).replace("Z","+00:00"))
        if instant.tzinfo is None:
            raise ValueError()
        instant=instant.astimezone(timezone.utc)
        if instant>datetime.now(timezone.utc)+timedelta(minutes=5):
            raise ValueError()
        return instant
    except (ValueError,TypeError,OverflowError):
        raise ValueError("Ölçüm için geçerli bir geçmiş tarih ve saat dilimi girin.") from None

def identity(body):
    key=valid_id(body.get("url") or body.get("video"))
    fmt=body.get("format")
    if fmt not in FORMATS:
        raise ValueError("Shorts, Video veya Canlı formatını seçin.")
    return key,fmt

def record_snapshot(key,fmt,meta,counts,source,captured):
    if not counts or counts.get("views") is None:
        raise ValueError("Kaynak görüntüleme sayısı sağlamadı. Ölçümü elle girebilirsiniz.")
    published=date_field(meta.get("published"))
    if published>captured.date().isoformat():
        raise ValueError("Ölçüm tarihi yayın tarihinden önce olamaz.")
    stamp=captured.astimezone(timezone.utc).isoformat(timespec="seconds")
    channel=small(meta.get("channel"),"")
    title=small(meta.get("title"),key,240)
    numbers=[number(counts.get(k),k) for k in ("views","likes","comments")]
    with store.db(True) as conn:
        conn.execute("""INSERT INTO yt_watched VALUES(?,?,?,?,?) ON CONFLICT(id)
        DO UPDATE SET channel=excluded.channel,title=excluded.title,format=excluded.format,published=excluded.published""",(key,channel,title,fmt,published))
        conn.execute("""INSERT INTO yt_snapshots VALUES(?,?,?,?,?,?) ON CONFLICT(video,captured,source)
        DO UPDATE SET views=excluded.views,likes=excluded.likes,comments=excluded.comments""",(key,stamp,source,*numbers))

def yt_dlp():
    if importlib.util.find_spec("yt_dlp"):
        return [sys.executable,"-m","yt_dlp"]
    executable=shutil.which("yt-dlp")
    return [executable] if executable else []

def public_data(key):
    api_key=youtube_api_key()
    if api_key:
        items=fetch("https://www.googleapis.com/youtube/v3/videos", {"part":"statistics,snippet","id":key,"key":api_key}).get("items",[])
        if not items:
            raise ValueError("Video bulunamadı veya herkese açık değil.")
        item=items[0]
        s=item["snippet"]
        stats=item.get("statistics",{})
        return (dict(channel=s["channelTitle"]+" · "+s["channelId"],title=s["title"],published=s["publishedAt"][:10]),
                dict(views=stats.get("viewCount"),likes=stats.get("likeCount"),comments=stats.get("commentCount")), "YouTube Data API")
    exe=yt_dlp()
    if not exe:
        raise ValueError("Açık video verisi için yt-dlp veya YOUTUBE_API_KEY gerekli. Ölçümü elle girebilirsiniz.")
    try:
        cmd=[*exe,"--ignore-config","--dump-single-json","--skip-download","--no-playlist","--no-warnings","--socket-timeout","6","--retries","0","--extractor-retries","0","--","https://www.youtube.com/watch?v="+key]
        res=subprocess.run(cmd,capture_output=True,encoding="utf-8",errors="replace",timeout=28,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        if res.returncode:
            raise ValueError()
        item=json.loads(res.stdout)
        day=datetime.strptime(item["upload_date"],"%Y%m%d").date().isoformat()
        channel=item.get("channel") or item.get("uploader")
        if channel and item.get("channel_id"):
            channel+=" · "+item["channel_id"]
        return dict(channel=channel,title=item["title"],published=day),dict(views=item.get("view_count"),likes=item.get("like_count"),comments=item.get("comment_count")),"YouTube · yt-dlp"
    except (OSError,KeyError,ValueError,subprocess.TimeoutExpired):
        raise ValueError("YouTube bu videonun açık verilerini yt-dlp üzerinden sağlamadı. Bağlantıyı kontrol edin veya gözlediğiniz sayacı tarih ve kaynağıyla elle ekleyin.") from None

@bp.post("/track")
@bp.post("/snapshot")
def observe_public():
    key,fmt=identity(request.get_json())
    meta,counts,source=public_data(key)
    record_snapshot(key,fmt,meta,counts,source,datetime.now(timezone.utc))
    return jsonify(video=key)

@bp.post("/manual")
def manual_snapshot():
    body=request.get_json()
    key,fmt=identity(body)
    at=parse_time(body.get("captured"))
    record_snapshot(key,fmt,body,body,"Elle · YouTube video sayfası",at)
    return jsonify(video=key)

def age_bucket(days):
    # Four early windows differ sharply in discovery conditions. After a week compare at most seven days apart.
    if days<=2:
        return days,days
    if days<=6:
        return 3,6
    return days//7*7,days//7*7+6

def watched(conn):
    meta={r["id"]:dict(r) for r in conn.execute("SELECT * FROM yt_watched ORDER BY title")}
    for item in meta.values():
        item["history"]=[]
    for r in conn.execute("SELECT * FROM yt_snapshots ORDER BY captured DESC"):
        obs=dict(r)
        item=meta[obs["video"]]
        obs["age"]=(date.fromisoformat(obs["captured"][:10])-date.fromisoformat(item["published"])).days
        item["history"].append(obs)
    for item in meta.values():
        if not item["history"]:
            continue
        latest=item["history"][0]
        lo,hi=age_bucket(latest["age"])
        peers=[]
        for other in meta.values():
            if other["id"]==item["id"] or other["format"]!=item["format"] or other["channel"].casefold()!=item["channel"].casefold():
                continue
            matches=[p for p in other["history"] if lo<=p["age"]<=hi]
            if matches:
                peers.append(min(matches,key=lambda p:abs(p["age"]-latest["age"]))["views"])
        baseline=statistics.median(peers) if len(peers)>=3 else None
        item["comparison"]={"n":len(peers),"low":lo,"high":hi,"median":baseline,
                            "ratio":round(latest["views"]/baseline,2) if baseline else None}
    return list(meta.values())

def suggestions(payload):
    items=payload.get("videos",[])
    ranked=sorted([x for x in items if x.get("views") is not None],key=lambda x:-x["views"])
    notes=[]
    if len(ranked)>=2:
        notes.append(f"Listelenen {len(ranked)} video içinde en çok izlenen “{ranked[0]['title']}” ({ranked[0]['views']:,} görüntüleme). Bu videonun başlık vaadini ve açılışını benzer formatta ikinci bir videoyla karşılaştırın.")
    if any(row.get("impressions") and row.get("ctr") is not None for row in items):
        notes.append("Gösterim ve tıklama oranını birlikte inceleyin. Paketleme deneyi için farklı trafik kaynaklarının etkisini Studio'da kontrol edin.")
    if payload.get("days") and not payload.get("videos"):
        notes.append("Günlük değişimin hangi videodan geldiğini görmek için aynı dönemin içerik tablosunu açın.")
    return notes

def reports_list(conn):
    return [dict(row) for row in conn.execute("""SELECT id,source,channel,start,end,scope,captured
    FROM yt_reports ORDER BY captured DESC,id DESC""")]

@bp.get("")
def status():
    with store.db() as conn:
        return jsonify(reports=reports_list(conn),competitors=watched(conn),channels=[json.loads(r["payload"]) | {"captured":r["captured"]} for r in conn.execute("SELECT * FROM yt_channels ORDER BY captured DESC")],oauth=youtube_connected(),
                       public_source="YouTube Data API" if youtube_api_key() else "yt-dlp" if yt_dlp() else "Elle giriş")

@bp.get("/report/<int:key>")
def report_detail(key):
    with store.db() as conn:
        result=conn.execute("SELECT * FROM yt_reports WHERE id=?",(key,)).fetchone()
    if not result:
        raise KeyError("Rapor bulunamadı.")
    data=dict(result)
    data["payload"]=json.loads(data["payload"])
    return jsonify(**data,suggestions=suggestions(data["payload"]))

def agent_context(project_id=None):
    """Return bounded, attributed channel-wide evidence without account credentials."""
    with store.db() as conn:
        conn.executescript(SCHEMA)
        rec=conn.execute("SELECT * FROM yt_reports ORDER BY captured DESC,id DESC LIMIT 1").fetchone()
        peers=watched(conn)
    context={"coverage":"Stüdyonun ortak kanal verileri. Projeyle eşleştirmek için video kimliğini doğrula.",
             "report":None,"competitors":[]}
    if rec:
        payload=json.loads(rec["payload"])
        shortrow=lambda row: {k:(str(v)[:110] if isinstance(v,str) else v) for k,v in row.items() if v is not None}
        vids=sorted(payload["videos"],key=lambda x:-(x.get("views") or 0))[:3]
        context["report"]={k:rec[k] for k in ("source","start","end","captured","channel","scope")} | {
            "total":payload.get("total"),"videos":list(map(shortrow,vids)),"recent_days":list(map(shortrow,payload["days"][-3:])),
            "hypotheses":[s[:350] for s in suggestions(payload)[:2]]}
    for item in sorted(peers,key=lambda r:r["history"][0]["captured"] if r["history"] else "",reverse=True)[:5]:
        if item["history"]:
            context["competitors"].append({"video":item["id"],"title":item["title"][:100],"format":item["format"],"source":item["history"][0]["source"],
              "captured":item["history"][0]["captured"],"views":item["history"][0]["views"],"comparison":item.get("comparison")})
    return context

def channel_url(raw):
    raw=str(raw or "").strip()
    if raw.startswith("UC") or raw.startswith("@"):
        path=raw if raw.startswith("@") else "channel/"+raw
    else:
        u=parse.urlsplit(raw if "://" in raw else "https://"+raw)
        if u.hostname not in ("youtube.com","www.youtube.com","m.youtube.com"):
            raise ValueError("YouTube kanal adresi, kanal kimliği veya @kanal girin.")
        path=parse.unquote(u.path).strip("/")
        for suffix in ("/videos","/shorts","/featured","/streams"):
            path=path.removesuffix(suffix)
    if re.fullmatch(r"channel/UC[A-Za-z0-9_-]{22}",path):
        return "https://www.youtube.com/"+path,{"id":path.split("/")[1]}
    if re.fullmatch(r"@[\w.\-·]{1,80}",path,re.UNICODE):
        return "https://www.youtube.com/"+parse.quote(path,safe="@-._"),{"forHandle":path}
    raise ValueError("Kanalın @kullanıcıadı veya /channel/UC… adresini kullanın.")

@bp.post("/channel")
def read_channel():
    canonical,selection=channel_url(request.get_json().get("url"))
    api_key=youtube_api_key()
    if api_key:
        channels=fetch("https://www.googleapis.com/youtube/v3/channels",selection|{"part":"snippet,statistics,contentDetails","key":api_key}).get("items",[])
        if not channels:
            raise ValueError("YouTube herkese açık kanal bulamadı.")
        chan=channels[0]
        stats=chan.get("statistics",{})
        items=fetch("https://www.googleapis.com/youtube/v3/playlistItems",{"part":"snippet","playlistId":chan["contentDetails"]["relatedPlaylists"]["uploads"],"maxResults":10,"key":api_key}).get("items",[])
        videos=[{"id":s["resourceId"]["videoId"],"title":s["title"]} for x in items if (s:=x.get("snippet")) and s.get("resourceId",{}).get("videoId")]
        entry={"title":chan["snippet"]["title"],"source":"YouTube Data API","videos":videos,"views":stats.get("viewCount"),
               "subscribers":None if stats.get("hiddenSubscriberCount") else stats.get("subscriberCount"),"video_count":stats.get("videoCount")}
    else:
        exe=yt_dlp()
        if not exe:
            raise ValueError("Kanal taraması için yt-dlp veya YOUTUBE_API_KEY gerekli.")
        try:
            res=subprocess.run([*exe,"--ignore-config","--flat-playlist","--dump-single-json","--playlist-end","10","--no-warnings",
                "--socket-timeout","6","--retries","0","--extractor-retries","0","--",canonical+"/videos"],
                capture_output=True,encoding="utf-8",errors="replace",timeout=25,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            if res.returncode:
                raise ValueError()
            data=json.loads(res.stdout)
            videos=[{"id":v["id"],"title":v.get("title") or v["id"]} for v in data.get("entries",[]) if v and ID.fullmatch(str(v.get("id","")))]
            entry={"title":data.get("channel") or data.get("uploader") or data.get("title") or canonical,
                   "source":"YouTube · yt-dlp /videos","videos":videos,"views":None,"video_count":None,"subscribers":data.get("channel_follower_count")}
        except (OSError,ValueError,subprocess.TimeoutExpired):
            raise ValueError("Kanalın açık video listesi alınamadı. Kanal adresini kontrol edin, bir video bağlantısıyla ilerleyin veya Studio CSV aktarın.") from None
    record=entry|{"url":canonical}
    with store.db(True) as conn:
        conn.execute("""INSERT INTO yt_channels VALUES(?,?,?) ON CONFLICT(url) DO UPDATE SET captured=excluded.captured,payload=excluded.payload""",(canonical,utcnow(),json.dumps(record,ensure_ascii=False)))
    return jsonify(url=canonical)
