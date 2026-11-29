"""Read public video references and align supplied Studio measurements."""
import csv
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
import io
import json
import re
import urllib.parse
import urllib.request

def video_id(url):
    value=str(url).strip()
    if re.fullmatch(r"[A-Za-z0-9_-]{11}",value):
        return value
    if "://" not in value:
        value="https://"+value
    u=urllib.parse.urlsplit(value)
    parts=u.path.strip("/").split("/")
    if u.scheme not in ("http","https") or u.username or u.password:
        key=""
    elif u.hostname=="youtu.be" and len(parts)==1:
        key=parts[0]
    elif u.hostname in ("www.youtube.com","m.youtube.com","youtube.com"):
        if u.path=="/watch":
            key=urllib.parse.parse_qs(u.query).get("v",[""])[0]
        else:
            key=parts[1] if len(parts)==2 and parts[0] in ("shorts","live","embed") else ""
    else:
        key=""
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}",key):
        raise ValueError("Geçerli bir YouTube video veya Shorts bağlantısı girin.")
    return key

def watch_url(key):
    return "https://www.youtube.com/watch?v="+key

def oembed(key):
    endpoint="https://www.youtube.com/oembed?"+urllib.parse.urlencode({"format":"json","url":watch_url(key)})
    try:
        with urllib.request.urlopen(endpoint,timeout=8) as r:
            meta=json.loads(r.read(64*1024))
        return {"title":str(meta["title"])[:300],"channel":str(meta["author_name"])[:240]}
    except (OSError,KeyError,ValueError):
        return {}

def reference(url):
    key=video_id(url)
    meta=oembed(key)
    canonical=watch_url(key)
    return f'{meta["title"]} · {meta["channel"]}\n{canonical}' if meta else f"{canonical}\nBaşlık ve kanal şu anda alınamadı."

def inspect(url,sample=""):
    import editorial
    from performance import public_data

    key=video_id(url)
    sample=sample.strip()

    def metadata():
        try:
            return public_data(key)
        except (ValueError,OSError):
            partial=oembed(key)
            return partial,{},("YouTube oEmbed" if partial else None)

    def transcript():
        if sample:
            return sample,"Editörün sağladığı metin"
        try:
            return editorial.evidence(editorial.TASKS["transcript"],{"url":watch_url(key)}),"YouTube altyazısı"
        except (ValueError,OSError):
            return "",None

    with ThreadPoolExecutor(max_workers=2) as pool:
        meta_future=pool.submit(metadata)
        text,transcript_source=pool.submit(transcript).result()
        meta,stats,metadata_source=meta_future.result()
    counts={name:int(value) for name,value in stats.items() if re.fullmatch(r"[0-9]{1,18}",str(value))}
    warnings=[]
    if not metadata_source:
        warnings.append("Başlık ve kanal bu bağlantıdan alınamadı.")
    if not counts:
        warnings.append("Açık sayaçlar alınamadı.")
    if not transcript_source:
        warnings.append("Altyazı alınamadı. İçerik ve açılış analizi için transkript ekleyebilirsin.")
    return {"id":key,"url":watch_url(key),"observedAt":datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "metadata":meta,"statistics":counts,"metadataSource":metadata_source,
            "transcript":{"source":transcript_source,"text":text},"warnings":warnings,"available":bool(meta or text)}

def inspection_summary(evidence):
    return evidence|{"transcript":{"source":evidence["transcript"]["source"],"characters":len(evidence["transcript"]["text"])}}

def retention(raw,scenes):
    """Recognize only explicitly named columns with known units."""
    if not raw.strip() or not scenes:
        return []
    data=raw.lstrip("\ufeff").splitlines()
    for idx,line in enumerate(data):
        delimiter=";" if ";" in line else "\t" if "\t" in line else ","
        keys=[x.strip().strip('"').lower() for x in line.split(delimiter)]
        tk=next((k for k in keys if k in ("saniye","seconds","elapsedvideotimeratio")),None)
        rk=next((k for k in keys if k in ("retention_pct","tutma_yuzdesi","audiencewatchratio")),None)
        if tk and rk:
            break
    else:
        return []
    total=sum(s["seconds"] for s in scenes)
    result=[]
    reader=csv.reader(io.StringIO("\n".join(data[idx+1:])),delimiter=delimiter)
    for row in reader:
        try:
            t=float(row[keys.index(tk)].strip().replace(",","."))
            v=float(row[keys.index(rk)].strip().rstrip("%").replace(",","."))
        except (IndexError,ValueError):
            continue
        if tk=="elapsedvideotimeratio":
            t*=total
        if rk=="audiencewatchratio":
            v*=100
        if not (0<=t<=total and 0<=v<=10000):
            continue
        cursor=0
        for index,s in enumerate(scenes):
            cursor+=s["seconds"]
            if t<cursor or index==len(scenes)-1:
                result.append({"second":round(t,2),"percent":round(v,2),"scene":s["title"]})
                break
    return sorted(result,key=lambda x:x["second"])
