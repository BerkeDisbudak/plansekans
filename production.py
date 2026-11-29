"""Shared production specification for the editor, voice engine and agents."""
import math
import re

TONES={
    "plain":{"name":"Doğal","direction":"Gündelik konuşma ritmi. Cümleleri sade ve açık tut.","pace":1.0,"pitch":1.0,"emphasis":.0,"pauseMs":0},
    "documentary":{"name":"Belgesel","direction":"Ölçülü, sakin ve güven veren anlatım. Kavramlardan sonra kısa dur.","pace":.94,"pitch":.97,"emphasis":.55,"pauseMs":170},
    "curious":{"name":"Meraklı","direction":"Açılış sorusunda yüksel, keşfi söylemeden önce dur, cevabı net bitir.","pace":1.02,"pitch":1.0,"emphasis":.85,"pauseMs":190},
    "energetic":{"name":"Enerjik","direction":"Kısa cümleler, canlı vurgu ve akıcı geçişler. Terimleri aceleye getirme.","pace":1.12,"pitch":1.03,"emphasis":.75,"pauseMs":65},
    "warm":{"name":"Samimi","direction":"Yakın ve konuşur gibi. Yumuşak vurgular ve duyulabilir kısa duraklar.","pace":.97,"pitch":1.01,"emphasis":.4,"pauseMs":125},
}
QUALITY={
    "promise":"Açılışta soru ya da vaat ve sonunda görünür cevap.",
    "sources":"Her önemli sayı veya olgu için doğrulanabilir kaynak. Belirsizliği belirt.",
    "visuals":"Her ana fikir kendi görsel kanıtı veya örneğiyle anlatılır.",
    "original":"Referansın tekniğinden yararlan. Özgün örnek, metin ve sahne üret.",
    "voice":"Metin yüksek sesle doğal okunur. İlk kare ve ses aynı beklentiyi kurar.",
    "runtime":"Sahne süreleri süre aralığına girer. Sesin taşması gözden geçirilir.",
}
LOCALES={"Türkçe":"tr-TR","İngilizce":"en-US","Almanca":"de-DE","İspanyolca":"es-ES","Fransızca":"fr-FR"}
VOICE_ENGINES=("auto","piper","kokoro","windows","azure","elevenlabs","silent")
VOICE_DEFAULT={"locale":"","engine":"auto","id":"","label":"","tone":"plain","pace":1,"pitch":1,"emphasis":0,
               "pauseMs":0,"level":1,"direction":""}
SCRIPT_FIELDS={"research","hooks","outline","script","scenes","review","packaging"}
TEXT_FIELDS=("angle","payoff","references","avoid")

def narrator(p):
    return VOICE_DEFAULT|p.get("narrator",{})

def validate_narrator(value):
    if not isinstance(value,dict) or value.keys()-VOICE_DEFAULT.keys():
        raise ValueError("Geçersiz anlatıcı ayarı.")
    for field,bounds in {"pace":(.65,1.5),"pitch":(.75,1.35),"emphasis":(0,1),"pauseMs":(0,900),"level":(0,1)}.items():
        if field in value and (type(value[field]) not in (int,float) or not bounds[0]<=value[field]<=bounds[1]):
            raise ValueError("Anlatıcı ayarı aralık dışında.")
    for field,max_length in {"id":512,"label":150,"direction":800,"locale":12}.items():
        if field in value and (not isinstance(value[field],str) or len(value[field])>max_length):
            raise ValueError("Anlatıcı metni çok uzun veya geçersiz.")
    if value.get("locale") and not re.fullmatch(r"[a-z]{2}-[A-Z]{2}",value["locale"]):
        raise ValueError("Geçersiz anlatıcı dili.")
    if value.get("engine","auto") not in VOICE_ENGINES or value.get("tone","plain") not in TONES:
        raise ValueError("Geçersiz motor veya anlatıcı tonu.")

def limits(fmt,profile):
    ceiling=180 if fmt=="Shorts" else 900
    target=min(ceiling,profile["target"])
    tolerance=profile.get("tolerance",max(3,round(target*.1)))
    return {"target":target,"min":max(1,target-tolerance),"max":min(ceiling,target+tolerance),
            "limit":ceiling,"policy":profile.get("durationPolicy","guide")}

def report(project, timeline=None):
    p=project["profile"]
    cfg=narrator(p)
    duration=limits(project["format"],p)
    scenes=project["scenes"] if timeline is None else timeline
    actual=round(sum(s["seconds"] for s in scenes),2)
    words=len(re.findall(r"\S+",project.get("script","")))
    pace=round(p.get("wordsPerMinute",140)*cfg["pace"])
    checks=p.get("qualityChecks",list(QUALITY))
    return {"project":project["title"],"revision":project["rev"],"format":project["format"],"videoType":p["videoType"],
            "genre":p["genre"],"look":p["look"],"engine":p["engine"],"scriptLanguage":p["language"],"audience":p["audience"],
            "promise":project["brief"],**{k:p.get(k,"") for k in TEXT_FIELDS},
            "duration":duration|{"timeline":actual,"scriptSeconds":round(words*60/pace),"scriptWords":words,
                                 "targetWords":round(duration["target"]*pace*.88/60),"effectiveWpm":pace},
            "narrator":cfg|{"locale":cfg["locale"] or LOCALES[p["language"]],"toneLabel":TONES[cfg["tone"]]["name"],
                            "presetDirection":TONES[cfg["tone"]]["direction"]},
            "quality":[{"id":k,"instruction":QUALITY[k]} for k in checks],
            "playbook":__import__("playbook").approved()}

def validate_duration(project,timeline,final=False):
    p=project["profile"]
    rule=limits(project["format"],p)
    actual=sum(s["seconds"] for s in timeline)
    if actual>rule["limit"]+.05:
        raise ValueError(f"{project['format']} için süre sınırı {rule['limit']} sn. Mevcut süre {actual:.1f} sn.")
    if final and rule["policy"]=="limit" and not rule["min"]-.05<=actual<=rule["max"]+.05:
        raise ValueError(f"Film {actual:.1f} sn. Brifte {rule['min']}–{rule['max']} sn zorunlu. Sahne sürelerini veya brifi düzenleyin.")

def check_agent_scenes(rule,scenes):
    total=sum(s["seconds"] for s in scenes)
    if not rule["min"]-.05<=total<=rule["max"]+.05:
        raise ValueError(f"Ajan sahneleri {total:.1f} sn sürüyor. Brif {rule['min']}–{rule['max']} sn istiyor. Sahne sürelerini düzelttirin.")

def unpack_draft(result):
    if not isinstance(result,dict) or result.keys()!=SCRIPT_FIELDS:
        raise ValueError("Toplu taslakta araştırma, açılış, bölüm planı, senaryo, sahneler, inceleme ve paketleme alanları gerekli.")
    for key in SCRIPT_FIELDS-{"scenes"}:
        if not isinstance(result[key],str) or not result[key].strip():
            raise ValueError("Toplu taslak metinleri eksik.")
    return result
