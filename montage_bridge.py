"""Run OpenMontage in its own installation and export a local Backlot snapshot."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import threading
import time
from urllib.request import urlopen

import store
from runtime_paths import WORK, venv_python

ROOT=Path(os.environ.get("ATOLYE_OPENMONTAGE",WORK/"OpenMontage"))
VENV=ROOT/".venv"
PY=venv_python(VENV)
PORT=8750
URL=f"http://127.0.0.1:{PORT}"
LOCK=threading.Lock()

def ready():
    if not PY.is_file() or not (ROOT/"backlot"/"__main__.py").is_file():
        return False
    return (VENV/"Lib"/"site-packages"/"fastapi").is_dir() or any((VENV/"lib").glob("python*/site-packages/fastapi"))

def healthy():
    try:
        with urlopen(URL+"/api/health",timeout=1) as res:
            return res.status==200 and isinstance(json.load(res),dict)
    except (OSError,ValueError):
        return False

def ensure_backlot():
    if not ready():
        raise ValueError("OpenMontage yerel kurulumu henüz hazır değil.")
    if healthy():
        return
    flags=getattr(subprocess,"CREATE_NO_WINDOW",0)
    with (store.DATA/"backlot.log").open("ab") as log:
        proc=subprocess.Popen([str(PY),"-m","backlot","serve","--port",str(PORT)],cwd=ROOT,stdin=subprocess.DEVNULL,stdout=log,stderr=log,creationflags=flags)
    for _ in range(32):
        if healthy():
            return
        if proc.poll() is not None:
            break
        time.sleep(.25)
    raise ValueError("OpenMontage Backlot başlatılamadı.")

def put(path,value):
    tmp=path.with_suffix(".pending")
    tmp.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding="utf-8")
    os.replace(tmp,path)

def snapshot(project,records):
    from visual import still
    with LOCK:
        ensure_backlot()
        slug="plansekans-"+project["id"]
        directory=ROOT/"projects"/slug
        for location in ("artifacts","assets/images","renders"):
            (directory/location).mkdir(parents=True,exist_ok=True)
        put(directory/"project.json",{"project_id":slug,"title":project["title"],"pipeline_type":"animated-explainer",
                                      "style_playbook":"clean-professional","origin":"Plansekans","revision":project["rev"]})
        sections,scenes,assets=[],[],[]
        total=0
        for i,scene in enumerate(project["scenes"]):
            sid=f"sc{i+1}"
            end=total+scene["seconds"]
            sections.append({"id":sid,"label":scene["title"],"text":scene.get("voice",""),"start_seconds":total,"end_seconds":end})
            scenes.append({"id":sid,"type":"generated","description":scene["title"],"start_seconds":total,"end_seconds":end,"script_section_id":sid})
            image=f"assets/images/{sid}.jpg"
            still(scene,640,360,.5).save(directory/image,quality=85)
            assets.append({"id":"img_"+sid,"type":"image","path":image,"scene_id":sid,"source_tool":"plansekans","cost_usd":0})
            total=end
        put(directory/"artifacts"/"script.json",{"version":"1.0","title":project["title"],"total_duration_seconds":total,"sections":sections})
        put(directory/"artifacts"/"scene_plan.json",{"version":"1.0","scenes":scenes})
        put(directory/"artifacts"/"asset_manifest.json",{"version":"1.0","assets":assets,"total_cost_usd":0})
        put(directory/"artifacts"/"plansekans.json",project)
        for stage,present in (("research",project["research"]),("script",project["script"]),("scene_plan",scenes),("assets",assets)):
            if present:
                put(directory/f"checkpoint_{stage}.json",{"stage":stage,"status":"completed","updated_at":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime())})
        last=next((j for j in records if j["state"]=="done" and j["kind"] in ("master","remotion","hyperframes","montage","render")),None)
        if last:
            file=store.DATA/(last["id"]+".mp4")
            output=directory/"renders"/"plansekans.mp4"
            if file.is_file():
                shutil.copyfile(file,output)
                put(directory/"checkpoint_compose.json",{"stage":"compose","status":"completed","updated_at":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime())})
    return {"url":URL+"/p/"+slug,"project":slug}

def encode(source,output):
    if not ready():
        raise ValueError("OpenMontage yerel kurulumu henüz hazır değil.")
    script='''import json,sys
from tools.video.video_compose import VideoCompose
r=VideoCompose().execute(json.load(sys.stdin))
if not r.success:
    raise RuntimeError(r.error)
'''
    result=subprocess.run([str(PY),"-c",script],cwd=ROOT,text=True,encoding="utf-8",errors="replace",timeout=900,
        capture_output=True,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0),
        input=json.dumps({"operation":"encode","input_path":str(source),"output_path":str(output),"codec":"h264","preset":"fast","crf":20}))
    if result.returncode or not output.is_file():
        raise ValueError("OpenMontage teslim kodlaması tamamlanamadı. "+result.stderr.strip().splitlines()[-1][:250] if result.stderr.strip() else "OpenMontage teslim kodlaması tamamlanamadı.")
