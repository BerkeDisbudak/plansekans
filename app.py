import hashlib
import io
import json
import os
import re
import secrets
import shutil
import threading
import time
from urllib.parse import urlsplit

from flask import Flask, Response, abort, g, jsonify, request, send_file, send_from_directory
from waitress import serve
from werkzeug.exceptions import HTTPException
import jobs
import store
import youtube
import voice_direction
import showcase
import editorial
import studio_skills
import montage_bridge
import production

OWNER_PORT=int(os.getenv("ATOLYE_PORT","8741"))
SHARED_PORT=int(os.getenv("ATOLYE_SHARED_PORT","8742"))
NAMES={"owner":"Kurucu","partner":"Ortak"}

def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()

def application(local):
    app=Flask(__name__,static_folder=None)
    app.config["MAX_CONTENT_LENGTH"]=512*1024
    from performance import bp as performance_bp
    from audio_editor import bp as audio_bp
    app.register_blueprint(performance_bp)
    app.register_blueprint(audio_bp)

    @app.before_request
    def check():
        if local and request.host.split(":")[0] not in ("127.0.0.1","localhost"):
            abort(403)
        if request.method=="POST":
            origin=request.headers.get("Origin")
            if (origin and urlsplit(origin).netloc!=request.host) or not request.is_json:
                abort(403)
        if request.path.startswith("/api/") and request.path not in ("/api/session","/api/join"):
            with store.db() as c:
                r=c.execute("SELECT seat FROM sessions WHERE digest=? AND expires>?",(digest(request.cookies.get("atolye","")),time.time())).fetchone()
            if not r:
                abort(401)
            g.seat=r[0]

    @app.after_request
    def headers(response):
        response.headers.update({"X-Content-Type-Options":"nosniff","Referrer-Policy":"no-referrer",
            "X-Frame-Options":"DENY","Cache-Control":"no-store",
            "Content-Security-Policy":"default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; media-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"})
        return response

    @app.errorhandler(Exception)
    def errors(e):
        status=e.code if isinstance(e,HTTPException) else 409 if isinstance(e,store.Conflict) else 404 if isinstance(e,KeyError) else 400 if isinstance(e,(ValueError,TypeError)) else 500
        if status==500:
            app.logger.exception("Request failed")
        msg=str(e) if status<500 else "İşlem tamamlanamadı."
        return jsonify(error=msg),status

    @app.get("/")
    def page():
        return send_from_directory(store.ROOT/"static","studio.html")

    @app.get("/static/<name>")
    def static_asset(name):
        return send_from_directory(store.ROOT/"static",name)

    def signed_in(seat,c):
        token=secrets.token_urlsafe(36)
        c.execute("DELETE FROM sessions WHERE expires<?",(time.time(),))
        c.execute("INSERT INTO sessions VALUES (?,?,?)",(digest(token),seat,time.time()+30*86400))
        response=jsonify(seat=seat,name=NAMES[seat])
        response.set_cookie("atolye",token,httponly=True,secure=not local,samesite="Strict",max_age=30*86400)
        return response

    @app.post("/api/session")
    def session():
        with store.db(True) as c:
            r=c.execute("SELECT seat FROM sessions WHERE digest=? AND expires>?",(digest(request.cookies.get("atolye","")),time.time())).fetchone()
            if r:
                return jsonify(seat=r[0],name=NAMES[r[0]])
            if local:
                return signed_in("owner",c)
            abort(401)

    @app.post("/api/join")
    def join():
        token=str(request.json.get("token",""))
        with store.db(True) as c:
            if c.execute("DELETE FROM invites WHERE digest=? AND expires>?",(digest(token),time.time())).rowcount!=1:
                raise ValueError("Davet kullanılmış veya süresi dolmuş. Yeni davet isteyin.")
            c.execute("DELETE FROM sessions WHERE seat='partner'")
            return signed_in("partner",c)

    @app.post("/api/invite")
    def invite():
        if g.seat!="owner" or not local:
            abort(403)
        address=store.DATA/"remote.txt"
        remote=address.read_text().strip() if address.exists() else ""
        if not re.fullmatch(r"https://[a-z0-9-]+\.trycloudflare\.com",remote):
            raise ValueError("Uzak bağlantı hazır değil. Stüdyoyu Başlat dosyasını açın.")
        tok=secrets.token_urlsafe(32)
        with store.db(True) as c:
            c.execute("DELETE FROM invites")
            c.execute("INSERT INTO invites VALUES (?,?)",(digest(tok),time.time()+86400))
        return jsonify(url=remote+"/#davet="+tok)

    @app.post("/api/revoke")
    def revoke():
        if g.seat!="owner" or not local:
            abort(403)
        with store.db(True) as c:
            c.execute("DELETE FROM invites")
            c.execute("DELETE FROM sessions WHERE seat='partner'")
        return jsonify(ok=True)

    @app.get("/api/home")
    def home():
        from voice_engines import azure_ready,eleven_ready,kokoro_ready,piper_ready
        resources={"Remotion":"Render bağlı","HyperFrames":"Render bağlı","claude-youtube":"Panelde kullanılıyor",
                   "YouTube Agent Skill":"Proje becerileri · 11",
                   "Screenwriting Skills":"Proje becerileri","Piper":"Kurulu" if piper_ready("tr_TR-dfki-medium") else "Kurulum gerekli",
                   "Kokoro ONNX":"Kurulu" if kokoro_ready() else "Kurulum gerekli",
                   "Azure Neural":"Anahtar tanımlı" if azure_ready() else "Hesap bağlantısı gerekli",
                   "ElevenLabs":"Anahtar tanımlı" if eleven_ready() else "Hesap bağlantısı gerekli",
                   "OpenMontage":"Backlot ve teslim kodlaması bağlı" if montage_bridge.ready() else "Kurulum gerekli",
                   "Faster Whisper":"Yerel konuşma altyazısı",
                   "Blender":"Yerel komut bulundu" if shutil.which("blender") else "GLB aktarımı · yerel Blender aranıyor",
                   "whisper.cpp":"Makine komutu bulundu" if shutil.which("whisper-cli") else "Stüdyoya bağlı değil"}
        return jsonify(projects=store.projects(),repos=json.loads((store.ROOT/"repos.json").read_text(encoding="utf-8-sig")),
                       tasks=editorial.public_catalog(),flows=editorial.FLOWS,genres=editorial.GENRES,types=editorial.TYPES,
                       engines=editorial.ENGINES,providers=editorial.PROVIDERS,languages=editorial.LANGUAGES,resources=resources,
                       montage=montage_bridge.ready(),quality=production.QUALITY,tones=production.TONES,
                       styles=showcase.catalogue(),creatorStudies=showcase.STUDIES,
                       agents={name:bool(shutil.which(name)) for name in ("codex","claude","gemini","opencode","kimi")})

    @app.post("/api/projects")
    def create():
        return jsonify(store.create(request.json["title"],request.json["format"],request.json.get("profile"),request.json.get("brief","")))

    @app.get("/api/skills")
    def skills():
        return jsonify(studio_skills.entries())

    @app.get("/api/style-sample/<style>.<extension>")
    def style_sample(style,extension):
        data,mimetype=showcase.preview(style,extension)
        return Response(data,mimetype=mimetype)

    @app.post("/api/skills/install")
    def install_skill():
        if not local or g.seat!="owner":
            abort(403)
        return jsonify(studio_skills.install(request.json["id"]))

    @app.get("/api/p/<key>")
    def project(key):
        return jsonify(store.get(key))

    @app.get("/api/p/<key>/brief")
    def production_brief(key):
        project=store.get(key)
        report=production.report(project)
        for record in jobs.listing(key):
            if record["state"]=="done" and record["kind"] in ("master","hyperframes","remotion","montage"):
                timeline=store.DATA/(record["id"]+".timeline.json")
                if timeline.is_file():
                    measured=json.loads(timeline.read_text(encoding="utf-8"))
                    report["lastRender"]={"rev":record["rev"],"seconds":round(sum(s["seconds"] for s in measured),2),"jobId":record["id"]}
                    break
        return jsonify(report)

    @app.get("/api/playbook")
    def playbook_rules():
        import playbook
        return jsonify(playbook.listing())

    @app.post("/api/playbook/decide")
    def playbook_decide():
        if g.seat!="owner" or not local:
            abort(403)
        import playbook
        return jsonify(playbook.decide(request.json.get("id"),request.json.get("approve"),NAMES[g.seat]))

    @app.get("/api/p/<key>/originality")
    def originality_report(key):
        import originality
        project=store.get(key)
        with store.db() as c:
            own=c.execute("SELECT id FROM jobs WHERE project=? AND state='done' AND kind IN ('render','master','remotion','hyperframes','montage') ORDER BY COALESCE(finished,created) DESC LIMIT 1",(key,)).fetchone()
        return jsonify(originality.check(project,originality.render_hashes(store.DATA,own[0]) if own else None))

    @app.get("/api/p/<key>/job-skills/<kind>")
    def job_skills(key,kind):
        if kind not in editorial.TASKS:
            abort(404)
        return jsonify(studio_skills.skill_trace(studio_skills.bundle(kind,store.get(key))))

    @app.post("/api/p/<key>/<action>")
    def act(key,action):
        b=request.json
        if action=="apply-voice-direction":
            p=store.get(key)
            plan=voice_direction.accepted_plan(p)
            if not plan:
                raise ValueError("Bu senaryo için güncel, onaylı bir tonlama planı gerekli.")
            return jsonify(store.update(key,b["rev"],{"scenes":voice_direction.apply_to_scenes(p["scenes"],plan,match_existing=True)}))
        if action=="inspect-video":
            store.get(key)
            req=jobs.clean_request(b)
            evidence=youtube.inspect(req.get("url",""),req.get("sample",""))
            return jsonify(youtube.inspection_summary(evidence))
        if action=="save":
            return jsonify(store.update(key,b["rev"],b["changes"],base=b.get("base")))
        if action=="note":
            return jsonify(store.note(key,b["rev"],NAMES[g.seat],b["text"]))
        if action=="approve":
            return jsonify(store.approve(key,b["rev"],NAMES[g.seat]))
        if action=="job":
            return jsonify(id=jobs.start(key,b["rev"],b["kind"],b.get("provider","codex"),b.get("request")))
        if action=="apply":
            return jsonify(jobs.apply_result(key,b["rev"],b["id"],b.get("overwrite") is True))
        if action=="flow":
            return jsonify(id=jobs.begin_flow(key,b["rev"],b["template"],b["provider"],b.get("focus","")))
        if action=="advance":
            return jsonify(id=jobs.advance(key,b["rev"],b["id"]))
        if action=="revise":
            return jsonify(id=jobs.advance(key,b["rev"],b["id"],(b["job"],b["text"])))
        if action=="cancel":
            return jsonify(jobs.cancel(key,b["id"]))
        if action=="backlot":
            if not local or g.seat!="owner":
                abort(403)
            from montage_bridge import snapshot
            return jsonify(snapshot(store.get(key),jobs.listing(key)))
        if action=="restore":
            with store.db() as c:
                old=c.execute("SELECT field,value FROM versions WHERE id=? AND project=?",(b["id"],key)).fetchone()
            if not old:
                abort(404)
            return jsonify(store.update(key,b["rev"],{old["field"]:json.loads(old["value"])}))
        if action=="reference":
            current=store.get(key)
            ref=youtube.reference(b["url"])
            return jsonify(store.update(key,b["rev"],{"research":(current["research"]+"\n\n"+ref).strip()}))
        if action=="retention":
            current=store.get(key)
            jid=str(b.get("render",""))
            timeline=current["scenes"]
            if jid:
                with store.db() as c:
                    match=c.execute("SELECT 1 FROM jobs WHERE id=? AND project=? AND state='done' AND kind IN ('render','master','remotion','hyperframes')",(jid,key)).fetchone()
                manifest=store.DATA/(jid+".timeline.json")
                if not match or not manifest.exists():
                    raise ValueError("Bu çıktının zaman çizelgesi bulunamadı.")
                timeline=json.loads(manifest.read_text(encoding="utf-8"))
            points=youtube.retention(str(b.get("csv","")),timeline)
            if points:
                import playbook
                playbook.queue_postmortem(key,jid,points,timeline)
            return jsonify(points)
        abort(404)

    @app.get("/api/p/<key>/jobs")
    def get_jobs(key):
        return jsonify(jobs.listing(key))

    @app.get("/api/p/<key>/workflows")
    def flow_list(key):
        return jsonify(jobs.runs(key))

    @app.get("/api/p/<key>/versions")
    def versions(key):
        with store.db() as c:
            return jsonify([dict(r) for r in c.execute("SELECT id,rev,field,created FROM versions WHERE project=? ORDER BY id DESC LIMIT 40",(key,))])

    @app.get("/api/p/<key>/still/<int:i>")
    def still(key,i):
        from visual import still
        scenes=store.get(key)["scenes"]
        if i>=len(scenes):
            abort(404)
        out=io.BytesIO()
        still(scenes[i],640,352,.55).convert("RGB").save(out,"JPEG",quality=87)
        out.seek(0)
        return send_file(out,mimetype="image/jpeg")

    @app.get("/api/render/<jid>")
    def render(jid):
        if not re.fullmatch("[0-9a-f]{32}",jid):
            abort(404)
        with store.db() as c:
            ready=c.execute("SELECT kind FROM jobs WHERE id=? AND kind IN ('render','master','remotion','hyperframes','montage') AND state='done'",(jid,)).fetchone()
        if not ready:
            abort(404)
        if request.args.get("captions")=="1":
            sidecar=store.DATA/(jid+".srt")
            timeline=store.DATA/(jid+".timeline.json")
            if not sidecar.exists() and timeline.exists():
                with store.db() as c:
                    fmt=c.execute("SELECT json_extract(p.doc,'$.format') FROM jobs j JOIN projects p ON p.id=j.project WHERE j.id=?",(jid,)).fetchone()
                scenes=json.loads(timeline.read_text(encoding="utf-8"))
                return send_file(io.BytesIO(jobs.subtitles(scenes,fmt and fmt[0]=="Shorts").encode("utf-8")),mimetype="application/x-subrip",as_attachment=True,download_name="altyazi.srt")
            return send_from_directory(store.DATA,sidecar.name,mimetype="application/x-subrip",as_attachment=True,download_name="altyazi.srt")
        if request.args.get("source")=="1" and ready[0] in ("remotion","hyperframes"):
            return send_from_directory(store.DATA,jid+".zip",as_attachment=True,download_name=ready[0]+"-proje.zip")
        return send_from_directory(store.DATA,jid+".mp4",mimetype="video/mp4",as_attachment=request.args.get("inline")!="1",download_name=ready[0]+".mp4")

    @app.get("/api/transcript/<jid>/<fmt>")
    def transcript(jid,fmt):
        if not re.fullmatch("[0-9a-f]{32}",jid) or fmt not in ("srt","json"):
            abort(404)
        with store.db() as c:
            found=c.execute("SELECT 1 FROM jobs WHERE id=? AND kind='transcribe' AND state='done'",(jid,)).fetchone()
        if not found:
            abort(404)
        suffix=".srt" if fmt=="srt" else ".words.json"
        return send_from_directory(store.DATA,jid+suffix,as_attachment=True,download_name="konusma"+suffix)

    @app.get("/api/p/<key>/model/<int:i>")
    def model(key,i):
        from mesh_export import scene_glb
        scenes=store.get(key)["scenes"]
        if i>=len(scenes):
            abort(404)
        if not scenes[i].get("objects"):
            raise ValueError("3B aktarım için sahneye bir nesne ekleyin.")
        browser_preview=request.args.get("preview")=="1"
        rendered=scene_glb(scenes[i],browser_preview=browser_preview)
        return send_file(io.BytesIO(rendered),mimetype="model/gltf-binary",as_attachment=not browser_preview,download_name=f"sahne-{i+1}.glb")
    return app

if __name__=="__main__":
    store.initialize()
    with store.db(True) as c:
        c.execute("UPDATE jobs SET state='error',output='Sunucu yeniden başlatıldı. Görevi yeniden başlatabilirsiniz.' WHERE state='running'")
        c.execute("UPDATE workflows SET state=CASE WHEN job IS NULL THEN 'ready' ELSE 'review' END WHERE state='starting'")
    threading.Thread(target=serve,args=(application(False),),kwargs=dict(host="127.0.0.1",port=SHARED_PORT,threads=5),daemon=True).start()
    serve(application(True),host="127.0.0.1",port=OWNER_PORT,threads=5)
