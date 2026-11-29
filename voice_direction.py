"""Turn approved narration direction into editable scene settings."""
import hashlib
import json

from production import TONES


def script_hash(script):
    return hashlib.sha256(script.strip().encode("utf-8")).hexdigest()


def validate_plan(plan, script_sha):
    if not isinstance(plan,dict) or set(plan)-{"summary","segments","scriptSha256"}:
        raise ValueError("Tonlama taslağında summary ve segments gerekli.")
    summary,segments=plan.get("summary"),plan.get("segments")
    if not isinstance(summary,str) or not summary.strip() or len(summary)>1800:
        raise ValueError("Tonlama yaklaşımını kısa bir özetle belirtin.")
    if not isinstance(segments,list) or not 1<=len(segments)<=32:
        raise ValueError("Tonlama planında 1–32 anlatım parçası olmalı.")
    required={"caption","spokenText","voiceTone","pauseMs","emphasis"}
    for segment in segments:
        if not isinstance(segment,dict) or not required<=segment.keys() or segment.keys()-required-{"rate","pitch"}:
            raise ValueError("Her anlatım parçasında altyazı, okuma metni, ton, durak ve vurgu gerekli.")
        for field in ("caption","spokenText"):
            if not isinstance(segment[field],str) or not segment[field].strip() or len(segment[field])>2000:
                raise ValueError("Her anlatım parçası için 1–2000 karakterlik metin yazın.")
        if segment["voiceTone"] not in TONES:
            raise ValueError("Geçersiz anlatım tonu.")
        for k,lo,hi in (("pauseMs",0,900),("emphasis",0,1),("rate",.65,1.5),("pitch",.75,1.35)):
            if k in segment and (type(segment[k]) not in (int,float) or not lo<=segment[k]<=hi):
                raise ValueError("Tonlama değeri aralık dışında.")
    return {"summary":summary,"segments":segments,"scriptSha256":script_sha}


def accepted_plan(project):
    try:
        value=json.loads(project.get("voiceplan") or "null")
        if isinstance(value,dict) and value.get("scriptSha256")==script_hash(project["script"]):
            return validate_plan(value,value["scriptSha256"])
    except (ValueError,TypeError,KeyError):
        pass
    return None


def for_task(kind, project):
    if kind=="voiceplan":
        return {"voiceScriptSha256":script_hash(project["script"])}
    if kind=="scenes":
        plan=accepted_plan(project)
        if plan:
            return {"voiceDirection":plan}
    return {}


def apply_to_scenes(scenes,plan,match_existing=False):
    if not isinstance(scenes,list) or len(scenes)!=len(plan["segments"]) or any(not isinstance(s,dict) for s in scenes):
        raise ValueError(f'Onaylı tonlama {len(plan["segments"])} parça içeriyor. Her parça için sırayla bir sahne gerekli.')
    if match_existing and any(" ".join(s["voice"].split())!=" ".join(seg["caption"].split()) for s,seg in zip(scenes,plan["segments"])):
        raise ValueError("Altyazılar onaylı planla eşleşmiyor. Kurgu yazarından planla uyumlu sahneler isteyin.")
    return [scene|{"voice":segment["caption"]}|{k:v for k,v in segment.items() if k!="caption"}
            for scene,segment in zip(scenes,plan["segments"])]
