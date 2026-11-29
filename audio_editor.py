"""Authenticated storyboard frames, local speech auditions and per-scene WAV takes."""
import asyncio
import base64
import hashlib
import io
import json
import os
import re
import secrets
import tempfile
import time
import wave
from array import array
from threading import Lock

from flask import Blueprint, abort, jsonify, request, send_file

import narration
import store
from visual import still

bp=Blueprint("film_editor",__name__)
upload_lock=Lock()
MAX_BYTES=12*1024*1024

def folder(name):
    p=store.DATA/name
    p.mkdir(exist_ok=True)
    return p

def clean_old(directory,hours):
    cutoff=time.time()-3600*hours
    for item in directory.iterdir():
        if item.is_file() and item.stat().st_mtime<cutoff:
            try:
                item.unlink()
            except (PermissionError,FileNotFoundError):
                pass

def wave_info(path):
    with wave.open(str(path)) as src:
        data=array("h",src.readframes(src.getnframes()))
        duration=len(data)/src.getframerate()
    step=max(1,len(data)//80)
    peaks=[round(max(abs(v) for v in data[i:i+step])/32768,3) for i in range(0,len(data),step)]
    return {"duration":round(duration,3),"peaks":peaks[:80]}

@bp.get("/api/editor/voices")
def voices():
    return jsonify(narration.list_voices())

@bp.get("/api/editor/voice-catalog")
def voice_catalog():
    from voice_engines import catalog
    return jsonify(catalog(narration.list_voices()))

@bp.get("/api/editor/elevenlabs")
def elevenlabs():
    from voice_engines import eleven_voices
    return jsonify(eleven_voices())

@bp.post("/api/editor/media")
def upload_media():
    from postproduction import prepare_media
    data=request.json
    kind=data.get("kind")
    if kind not in ("clips","music"):
        raise ValueError("Klip veya müzik seçin.")
    token=data.get("id") or secrets.token_hex(16)
    if not re.fullmatch("[a-f0-9]{32}",str(token)):
        raise ValueError("Yükleme oturumu geçersiz.")
    payload=base64.b64decode(data["chunk"],validate=True)
    if not payload or len(payload)>260*1024:
        raise ValueError("Geçersiz yükleme parçası.")
    directory=folder("media-parts")
    part=directory/(kind+"-"+token+".part")
    with upload_lock:
        if not data.get("id"):
            clean_old(directory,3)
        offset=part.stat().st_size if part.exists() else 0
        if offset!=data.get("offset") or offset+len(payload)>96*1024*1024:
            raise ValueError("Yükleme yarıda kaldı veya 96 MB sınırını aştı.")
        with part.open("ab") as stream:
            stream.write(payload)
        if not data.get("last"):
            return jsonify(id=token)
        staged=part.with_suffix(".ready")
        os.replace(part,staged)
    try:
        with staged.open("rb") as stream:
            key=hashlib.file_digest(stream,"sha256").hexdigest()
        dest=folder(kind)/(key+(".mp4" if kind=="clips" else ".wav"))
        with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
            from pathlib import Path
            converted=Path(tmp)/dest.name
            duration=prepare_media(kind,staged,converted)
            os.replace(converted,dest)
        return jsonify(mediaId=key,duration=duration)
    finally:
        staged.unlink(missing_ok=True)

@bp.get("/api/editor/media/<kind>/<media_id>")
def media(kind,media_id):
    from postproduction import path_for
    path=path_for(kind,media_id)
    if not path:
        abort(404)
    return send_file(path,conditional=True)

@bp.post("/api/editor/image")
def upload_image():
    from PIL import Image,ImageOps
    raw=base64.b64decode(request.json["image"],validate=True)
    if not raw or len(raw)>350000:
        raise ValueError("Görseli 350 KB altında sıkıştırın.")
    try:
        with Image.open(io.BytesIO(raw),formats=["JPEG","PNG","WEBP"]) as source:
            if source.width*source.height>4_000_000:
                raise ValueError("Görsel boyutu çok büyük.")
            picture=ImageOps.exif_transpose(source).convert("RGB")
            picture.thumbnail((1920,1920))
            frame=io.BytesIO()
            picture.save(frame,format="JPEG",quality=88)
    except OSError:
        raise ValueError("Geçerli bir JPEG, PNG veya WebP dosyası seçin.") from None
    result=frame.getvalue()
    token=hashlib.sha256(result).hexdigest()
    directory=folder("images")
    path=directory/(token+".jpg")
    if not path.exists():
        with tempfile.TemporaryDirectory(dir=directory) as tmp:
            from pathlib import Path
            pending=Path(tmp)/"image.jpg"
            pending.write_bytes(result)
            os.replace(pending,path)
    return jsonify(id=token)

@bp.post("/api/editor/frame")
def frame():
    scene=request.json["scene"]
    store.validate_scenes([scene])
    t=narration.numeric(request.json,"t",.5,0,1)
    vertical=request.json.get("format")=="Shorts"
    dimensions=(324,576) if vertical else (640,360)
    image=still(scene,*dimensions,t)
    out=io.BytesIO()
    image.convert("RGB").save(out,"JPEG",quality=83)
    return jsonify(src="data:image/jpeg;base64,"+base64.b64encode(out.getvalue()).decode("ascii"))

@bp.post("/api/editor/audition")
def audition():
    scene=request.json["scene"]
    store.validate_scenes([scene])
    keys=("voice","spokenText","voiceEngine","voiceLanguage","voiceName","audioId","audioStart","audioEnd","pitch","rate","volume","voiceTone","emphasis","pauseMs")
    settings={k:scene[k] for k in keys if k in scene}
    token=hashlib.sha256(json.dumps(settings,ensure_ascii=False,sort_keys=True).encode()).hexdigest()
    cache=folder("auditions")
    output=cache/(token+".wav")
    if not output.exists():
        clean_old(cache,24)
        with tempfile.TemporaryDirectory(dir=cache) as temp:
            from pathlib import Path
            result=asyncio.run(narration.speech_files([scene],Path(temp)))[0]
            if not result:
                raise ValueError("Dinlemek için anlatım metni yazın veya ses kaydı bağlayın.")
            os.replace(result,output)
    return jsonify(url=f"/api/editor/audition/{token}",**wave_info(output))

@bp.get("/api/editor/audition/<token>")
def get_audition(token):
    if not re.fullmatch("[0-9a-f]{64}",token):
        abort(404)
    file=folder("auditions")/(token+".wav")
    if not file.is_file():
        abort(404)
    return send_file(file,mimetype="audio/wav",conditional=True)

@bp.post("/api/editor/upload")
def upload():
    """Accept locally recorded PCM WAV in request-sized chunks, normalize once at completion."""
    data=request.json
    chunkdir=folder("audio-parts")
    token=data.get("id")
    if token and not re.fullmatch("[a-f0-9]{32}",str(token)):
        raise ValueError("Yükleme oturumu geçersiz.")
    payload=base64.b64decode(data["chunk"],validate=True)
    if not payload or len(payload)>220*1024:
        raise ValueError("Geçersiz ses dosyası parçası.")
    with upload_lock:
        if not token:
            clean_old(chunkdir,2)
            token=secrets.token_hex(16)
        part=chunkdir/(token+".part")
        offset=part.stat().st_size if part.exists() else 0
        if data.get("offset")!=offset:
            raise ValueError("Ses yüklemesi kesildi. Dosyayı yeniden seçin.")
        if offset+len(payload)>MAX_BYTES:
            part.unlink(missing_ok=True)
            raise ValueError("WAV dosyası en fazla 12 MB olabilir.")
        with part.open("ab") as f:
            f.write(payload)
        if not data.get("last"):
            return jsonify(id=token,offset=offset+len(payload))
        try:
            try:
                with wave.open(str(part)) as src:
                    valid=(src.getcomptype()=="NONE" and 1<=src.getnchannels()<=2 and
                           8000<=src.getframerate()<=96000 and 0<src.getnframes()/src.getframerate()<=180)
            except (wave.Error, EOFError, OSError):
                valid=False
            if not valid:
                raise ValueError("1–2 kanallı PCM WAV kullanın. Kayıt en fazla 3 dakika ve 96 kHz olabilir.")
            key=hashlib.sha256(part.read_bytes()).hexdigest()
            out=folder("audio")/(key+".wav")
            if not out.exists():
                spool=chunkdir/(token+".wav")
                try:
                    narration.normalize(part,spool)
                    os.replace(spool,out)
                finally:
                    spool.unlink(missing_ok=True)
            return jsonify(audioId=key,**wave_info(out))
        finally:
            part.unlink(missing_ok=True)
