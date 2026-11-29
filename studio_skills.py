"""Reviewed, pinned project skills. Installation copies documented skill packages only."""
import hashlib
import json
from functools import lru_cache
import os
from pathlib import Path
import re
import shutil
import tempfile
import threading

ROOT=Path(__file__).resolve().parent
DEST=ROOT/".agents"/"skills"
SCREEN="https://github.com/jtydhr88/screenwriting-skills"
REV="81110874ee98d4415f86efb8310e06b0e778e2d9"
YOUTUBE_AGENT="https://github.com/jakeschincariol/youtube-agent-skill"
YOUTUBE_AGENT_REV="a2feb2104981a375ffd4f87ee04f4f5344ac43c6"
YOUTUBE_METHODS={
    "yt-script":("YouTube senaryosu ve açılış","Açılış seçenekleri, ritim ve anlatım",("script","hooks","outline","video-url")),
    "yt-package":("Başlık ve kapak uyumu","Başlık ve kapağı birlikte incele",("thumb","search","video-url")),
    "yt-edit":("Kurgu karar listesi","Transkriptte zaman kodlu düzenleme önerileri",("review","video-url")),
    "yt-comment":("YouTube yorumları","İzleyici soruları ve yorum taslakları",("audience",)),
    "yt-plan":("YouTube içerik planı","Üretim kapasitesine uygun yayın planı",("research",)),
    "yt-viral":("Rakip video kıyası","Kanal medyanına göre karşılaştırma",("competitor",)),
    "yt-retention":("İzleyici tutma analizi","Eğri düşüşlerini metin ve sahnelere bağla",("analysis",)),
    "yt-shorts":("Shorts adayları","Uzun anlatımdan bağımsız kısa bölümler çıkar",("shorts",)),
    "yt-seo":("YouTube SEO","Arama niyeti ve açıklama metni",("search","metadata")),
    "yt-chapters":("YouTube bölüm zamanları","Bölüm işaretlerini zaman koduna bağla",("metadata",)),
    "yt-audit":("YouTube kanal incelemesi","Kanalın öncelikli deneyini belirle",("analysis",)),
}
TOPICS={
    "sw-story-structure":("Senaryo yapısı","Açılış, anlatı dönüşü ve sonuç",("outline","script","hooks")),
    "sw-scene-craft":("Sahne dramaturjisi","Her sahnede eylem ve bir bilgi değişimi",("outline","scenes","review")),
    "sw-dialogue":("Diyalog ve doğal anlatım","Okunabilir, konuşma diline yakın ses metni",("script","voiceplan")),
    "sw-workflow":("Senaryo çalışma akışı","Taslak, inceleme ve revizyon",("script","review","outline")),
    "sw-genre-anatomy":("Janraya göre senaryo","Janranın vaadi ve anlatı beklentileri",("outline","script")),
    "sw-character-conflict":("Karakter ve çatışma","Karakter kararları ile gerilim ve dönüş kurma",("outline","script")),
    "sw-format-adaptation":("Format uyarlama","Uzun anlatıyı kısa video yapısına dönüştürme",("shorts","outline")),
}
CUSTOM={
    "what-if-mechanism":("Zack D. Films · 3B what-if","Soruyu hareketle aç, kesitle mekanizmayı göster ve sonucu bağla",
        "https://github.com/artemnovitckii/claude-animation-skills/tree/86f70106c9aeae1334184467da5776c533ada3bc/skills/zach-d-films",("scenes","outline","hooks")),
    "editorial-evidence":("Vox tipi görsel açıklama","Bir kaynak, bir vurgu ve bir sonuç. Harita ve veri anlatımı.",
        "https://www.vox.com/videos",("scenes","outline","source")),
    "flat-explainer":("2D görsel açıklama","Az renk, büyük şekiller ve kısa etiketlerle aşamaları göster.",
        "https://motioncanvas.io/docs/",("scenes","outline")),
}
LOCK=threading.Lock()
HOST_SKILLS=(Path.home()/".codex"/"skills",Path.home()/".agents"/"skills",Path.home()/".claude"/"skills")
ENGINE_GUIDES={
    "native":("Plansekans sahne sözleşmesi","Plansekans","Sahne stilini brief’e göre seç. Şekil, hareket ve ses metni üret. "
              "Z ekseni yukarı, başlangıç ve bitiş konumları dünya koordinatıdır. Sahne sürelerini açıkça belirt."),
    "remotion":("Remotion sahne sözleşmesi","Plansekans → Remotion","İş `engines/remotion` uyarlamasına giden sahne JSON'u üretir. "
                "Zamanlamayı saniye, kamera ölçeğini zoomFrom/zoomTo, geçişi fade, oyuncu hareketini position/end ile tarif et. "
                "Çıktıya React veya TSX ekleme. Animasyon kompozisyonu motor tarafından oluşturulur."),
    "hyperframes":("HyperFrames sahne sözleşmesi","Plansekans → HyperFrames","Uygulama sahne JSON'undan HyperFrames HTML kompozisyonu üretir. "
                   "Sahne süresini, nesne başlangıç/bitiş durumunu, kamera yakınlaşmasını ve varsa kaplamayı açıkça tanımla. "
                   "Çıktıya HTML veya terminal komutu ekleme.")}

@lru_cache
def provenance_manifest():
    path=ROOT/"skill_provenance.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}

def provenance(key,path=None):
    row=provenance_manifest().get(key)
    if not row:
        return {"status":"local"} if key in CUSTOM or key.startswith("scene-contract/") else {"status":"unrecorded"}
    info={k:v for k,v in row.items() if k!="kind"}
    if row["kind"]=="adaptation":
        return info|{"status":"adaptation"}
    if not path or not path.is_file():
        return info|{"status":"missing"}
    digest=hashlib.sha256(path.read_text(encoding="utf-8-sig").encode()).hexdigest()
    return info|{"status":"verified" if digest==row["sha256"] else "changed"}

def entries():
    result=[dict(id=k,title=t,description=d,url=f"{SCREEN}/tree/{REV}/plugins/screenwriting/skills/{k}",
                 installed=(DEST/k/"SKILL.md").is_file(),scope="Proje becerisi",installable=(ROOT/"skill_sources"/k/"SKILL.md").is_file())
            for k,(t,d,_) in TOPICS.items()]
    result.extend(dict(id=k,title=t,description=d,url=u,installed=(DEST/k/"SKILL.md").is_file(),scope="Plansekans uyarlaması",
                       installable=True) for k,(t,d,u,_) in CUSTOM.items())
    result.extend(dict(id=k,title=t,description=d,url=f"{YOUTUBE_AGENT}/tree/{YOUTUBE_AGENT_REV}/skills/{k}",
                       installed=(DEST/k/"SKILL.md").is_file(),scope="youtube-agent-skill",installable=False)
                  for k,(t,d,_) in YOUTUBE_METHODS.items())
    result.append(dict(id="claude-youtube",title="claude-youtube",description="YouTube araştırma, açılış, senaryo ve paketleme yöntemleri",
      url="https://github.com/AgriciDaniel/claude-youtube",installed=(ROOT/"guides"/"claude-youtube"/"script.md").is_file(),
      scope="Panel rehberi",installable=False))
    for name,title in (("remotion-render","Remotion render"),("hyperframes","HyperFrames"),("youtube-research","YouTube Research")):
        installed=any((Path.home()/parent/name/"SKILL.md").is_file() for parent in (".codex/skills",".claude/skills",".agents/skills"))
        result.append(dict(id=name,title=title,description="Bilgisayardaki ajan becerisi",url="",installed=installed,scope="Makine",installable=False))
    for item in result:
        key=item["id"]
        path=DEST/key/"SKILL.md" if item["installed"] else ROOT/"skill_sources"/key/"SKILL.md"
        item["provenance"]=provenance(key,path)
    return result

def install(key):
    if key not in TOPICS and key not in CUSTOM:
        raise ValueError("Katalogdan kurulabilir bir beceri seçin.")
    source=ROOT/"skill_sources"/key
    if not (source/"SKILL.md").is_file():
        raise ValueError("Beceri paketi bulunamadı.")
    DEST.mkdir(parents=True,exist_ok=True)
    with LOCK:
        target=DEST/key
        if not target.exists():
            with tempfile.TemporaryDirectory(dir=DEST) as area:
                staged=Path(area)/"skill"
                shutil.copytree(source,staged,ignore=shutil.ignore_patterns("*.py","*.ps1","*.sh","*.exe","*.cmd","*.js"))
                os.replace(staged,target)
    return next(row for row in entries() if row["id"]==key)

def bundle(kind,project):
    """Freeze the exact text routed to Codex and to MCP clients."""
    import editorial

    profile=project.get("profile",{})
    look=profile.get("look")
    parts=(kind,"source","scenes","review","thumb") if kind=="production-draft" else (kind,)
    result=[]

    def add(key,title,origin,reason,guide,source=None):
        text=(guide or "").strip()
        result.append({"id":key,"title":title,"origin":origin,"reason":reason,"state":"included" if text else "missing",
                       "sha256":hashlib.sha256(text.encode("utf-8")).hexdigest() if text else None,"text":text,
                       "provenance":provenance(key,source)})

    def file_text(path):
        return path.read_text(encoding="utf-8-sig") if path and path.is_file() else ""

    method=editorial.TASKS[kind]["guide"]
    if method:
        source=ROOT/"guides"/"claude-youtube"/(method+".md")
        add("claude-youtube/"+method,"claude-youtube / "+method,"Panel rehberi",editorial.TASKS[kind]["name"],
            editorial.guide_text(method) if source.is_file() else "",source)
    for catalogue,origin in ((TOPICS,"Senaryo becerileri"),(YOUTUBE_METHODS,"youtube-agent-skill")):
        for key,(title,_,tasks) in catalogue.items():
            matches=[editorial.TASKS[part]["name"] for part in parts if part in tasks]
            if not matches:
                continue
            source=DEST/key/"SKILL.md"
            guide=file_text(source)
            if guide and catalogue is YOUTUBE_METHODS:
                guide=re.sub(r"(?ms)^\x60{3}[^\n]*\n.*?^\x60{3}[^\n]*","",guide)
                guide=("Yalnız editoryal yöntemi uygula. Araç erişimi ve ölçümler Plansekans’ın sağladığı verilere bağlıdır. "
                       "Açılış puanını izlenme tahmini veya ölçülen performans olarak kullanma.\n"+guide)
            add(key,title,origin,", ".join(matches),guide[:6200 if catalogue is YOUTUBE_METHODS else 4200],source)
    chosen={"whatif":"what-if-mechanism","vox":"editorial-evidence","flat":"flat-explainer"}.get(look)
    if chosen and any(part in CUSTOM[chosen][3] for part in parts):
        add(chosen,CUSTOM[chosen][0],"Plansekans uyarlaması",editorial.LOOKS[look],file_text(DEST/chosen/"SKILL.md")[:4200])
    if "scenes" in parts:
        engine=profile.get("engine","native")
        title,origin,text=ENGINE_GUIDES[engine]
        add("scene-contract/"+engine,title,origin,editorial.ENGINES[engine],text)
        if engine=="hyperframes":
            source=next((root/"hyperframes"/"SKILL.md" for root in HOST_SKILLS if (root/"hyperframes"/"SKILL.md").is_file()),None)
            contract=re.search(r"(?ms)^## Contract\s*\n(.+?)(?=^## |\Z)",file_text(source))
            guide="HyperFrames zamanlama sözleşmesinden sahne planına uyan kuralları kullan. Terminal komutları bu görevin parçası değildir.\n"
            if contract:
                guide+="\n".join(line for line in contract[1].splitlines() if re.match(r"^\d+\.",line))
            add("hyperframes","HyperFrames zamanlama sözleşmesi","Makine becerisi","HTML kompozisyonu için sahne planı",guide[:4200] if contract else "")
    return result

def skill_trace(bundle):
    return [{field:value for field,value in item.items() if field!="text"} for item in bundle]

def method_text(bundle):
    return "\n\n".join(f'{item["id"]}\n{item["text"]}' for item in bundle if item["state"]=="included")
