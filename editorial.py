"""Editorial job contracts and the locally available research adapters."""
from pathlib import Path
import os
import importlib.util
import re
import subprocess
import sys
from youtube import video_id

ROOT=Path(__file__).resolve().parent
GENRES=["Bilim ve mühendislik","Tarih ve kültür","Ticaret ve lojistik","Doğa","Sanat ve tasarım","Teknoloji","Gündelik hayat","Kurgu"]
TYPES=["Mekanizma anlatımı","Mikro belgesel","Uzun belgesel","Ne olurdu?","Vaka analizi","Eğitim / rehber","Karşılaştırma","Portre","Görsel hikâye","Veri anlatısı"]
ENGINES={"native":"Plansekans · yerel","remotion":"Remotion · React","hyperframes":"HyperFrames · HTML"}
LOOKS={"diorama":"3B diorama","engraving":"Gravür","miniature":"Minyatür","flat":"2D düz çizim","vox":"Editoryal / Vox tipi","whatif":"3B what-if"}
LANGUAGES=["Türkçe","İngilizce","Almanca","İspanyolca","Fransızca"]
PROVIDERS={"codex":"Codex","claude":"Claude Code","opencode":"OpenCode","gemini":"Gemini CLI","kimi":"Kimi Code"}
def task(name,group,inputs,output,field,prompt,guide="",web=False,tool=""):
    return dict(name=name,group=group,inputs=inputs,output=output,field=field,prompt=prompt,guide=guide,web=web,tool=tool)

TASKS={
 "research":task("Konu keşfi","Araştırma","Janra, izleyici, konu sorusu","Kaynaklı üç konu ve özgün açı","research","3 konu öner. Her biri için kanıt, görsel vaadi ve hedef izleyiciyi belirt.","ideate",True),
 "competitor":task("Rakip ve içerik boşluğu","Araştırma","Referanslar, video formatı ve rakip ölçümleri","Benzer videolar ve eksik kalan sorular","research","Bağlantılı referansları kıyasla. Video isimleri ve URL'leri ver. Açık sayaçların gözlem tarihini ayır. Verisiz outlier ilan etme.","competitor",True),
 "transcript":task("Transkript ve açılış","Araştırma","Video bağlantısı veya zaman kodlu döküm","Zaman kodlu anlatı ve açılış çözümlemesi","research","Getirilen transkript üzerinden açılışı, ilk cevabı ve anlatı dönüşünü zaman damgasıyla incele. Kısa alıntı kullan, görüntü hakkında çıkarım yapma.","hook",False,"transcript"),
 "audience":task("Yorumlardan izleyici soruları","Araştırma","Video bağlantısı veya yorum örneklemi","Soru kümeleri ve yeni bölüm önerileri","research","Yalnız sağlanan yorumlardan yinelenen soruları çıkar. Kaç yorumun incelendiğini yaz. Etkileşimi nüfus genellemesi olarak kullanma.","",False,"comments"),
 "source":task("Kaynak ve iddia araştırması","Araştırma","Konu veya doğrulanacak iddia","İddia, birincil kaynak ve belirsizlik","research","En fazla 5 önemli iddiayı birincil kaynaklarla eşleştir. Tarih, bağlantı ve sınırlılığı ekle. Desteklenmeyen iddiayı boş bırak.","",True),
 "search":task("Arama niyeti ve başlıklar","Araştırma","Arama sorusu, dil, benzer videolar","Niyet grupları ve başlık önerileri","research","İzleyici sorularını arama niyetine göre ayır. Kaynak bağlantısı ver. Arama hacmi ölçülmediyse sayı verme.","seo",True),
 "outline":task("Dramaturji ve bölüm planı","Senaryo","Yapım notu ve araştırma","Açılış, gerilim, kanıt ve sonuç planı","outline","Bölümleri neden-sonuç sırasına koy. Her bölüm için soruyu, ortaya çıkan bilgiyi, görsel eylemi ve hedef süreyi yaz.","script"),
 "hooks":task("Açılış yazarı","Senaryo","Başlık vaadi, konu, video tipi","Üç farklı ilk cümle ve ilk kare","hooks","Üç açılış öner: somut soru, eylem içinden giriş, ters beklenti. Her birinde ilk kare ve açılışın cevabını göster.","hook"),
 "script":task("Senaryo yazarı","Senaryo","Bölüm planı, seçilen açılış, kaynaklar","Seslendirmeye hazır metin","script","Metni hedef süre ve dilde yaz. Sesli okunduğunda doğal olsun. Paketleme metnini seslendirmeye karıştırma. İddialar kaynaklarda kullanılan kesinliği korusun.","script"),
 "shorts":task("Shorts uyarlaması","Senaryo","Uzun senaryo ve tek ana iddia","Bağımsız kısa senaryo","shorts","Uzun içeriği bir sorusu ve cevabı olan bağımsız bir Short olarak yaz. İlk kare ve son cümlenin işlevini belirt.","shorts"),
 "voiceplan":task("Tonlama yazarı","Ses","Onaylı senaryo, anlatıcı ve ses yönetimi notları","Sahnelere uygulanabilir telaffuz, vurgu ve durak planı","voiceplan",
    "Yalnız JSON nesnesi döndür: summary (metin) ve segments (sıralı dizi). Her parça caption (senaryodan altyazı metni), spokenText "
    "(aynı içeriğin telaffuz uyarlaması; isteğe bağlı [[vurgu]]), voiceTone (plain, documentary, curious, energetic, warm), pauseMs (0–900), "
    "emphasis (0–1). İsteğe bağlı rate (.65–1.5) ve pitch (.75–1.35). 1–32 parça. Her parça bir sahne olacak. "
    "Senaryonun içeriğini, sırasını ve dilini koru. Hedef süreye ve anlatım brifine göre böl. Konuşmacı kimliği, motor veya yeni içerik seçme."),
 "scenes":task("Kurgu yazarı","Kurgu","Senaryo, görsel dil ve varsa onaylı tonlama","Düzenlenebilir zaman çizelgesi","scenes","Sadece JSON dizisi döndür. Her sahne title, voice, seconds (1-30), style (diorama|engraving|miniature), objects dizisi. Nesneler: {shape:box|sphere|cylinder|ship|lock,position:[x,y,z],size:[sx,sy,sz],color:'#RRGGBB',end?:[x,y,z]}. Z yukarı, ölçüler pozitif. En çok 8 sahne. Varsayılan stile uy."),
 "review":task("Bağımsız editör","İnceleme","Kaynaklar, başlık vaadi, senaryo ve sahneler","Cümleye ve sahneye bağlı düzeltmeler","review","İddia-kaynak uyumu, kurgu sürekliliği, ses-görüntü çelişkisi ve başlık vaadini incele. Hatanın yerini ve önerilen düzeltmeyi yaz."),
 "thumb":task("Kapak tasarım editörü","Paketleme","Soru, sahneler, başlık","Üç kapak kompozisyonu","packaging","3 farklı kapak kompozisyonu ve her birine karşılık gelen başlık yaz. Küçük ekranda okunurluğu açıkla.","thumbnail"),
 "metadata":task("Yayın editörü","Paketleme","Son senaryo ve sahne süreleri","Başlık, açıklama, zaman kodları","metadata","Başlık, açıklama, uygun bölüm zamanları ve etiketler hazırla. Kaynakları açıklamaya koy.","metadata"),
 "analysis":task("Performans analisti","Analiz","Kanal ölçümleri, izleyici tutma verisi ve sahneler","Gözlem, hipotez ve bir sonraki deney","analysis","Sadece sağlanan gerçek verilerden yararlan. Kanal ve video sonuçlarını ayrı tut. Gözlem → hipotez → bir deney öner. Veri yoksa bunu belirt.","analyze"),
 "video-url":task("YouTube bağlantı analisti","Analiz","YouTube bağlantısı, erişilebilen açık veriler ve varsa transkript",
    "Kaynaklı video incelemesi ve uygulanabilir editoryal öneriler","analysis",
    "Yalnız video_evidence içindeki hedef videoyu incele. Kaynakları ve erişim zamanını yaz. Başlık/kanal ve açık sayaçları ayrı ver. "
    "Transkript varsa açılış, anlatı dönüşü ve kapanışı incele. Kanıttaki gerçek zaman kodlarını kullan. "
    "Transkript yoksa yalnız başlık ve açık veriye dayalı gözlemler yaz. Görüntü, kapak ayrıntıları, ses tonu, tutma, CTR veya gösterim çıkarma. "
    "Video içeriğine ilişkin gözlem ile projede denenebilecek özgün önerileri ayrı başlıklarda sun."),
 "production-draft":task("Toplu yapım taslağı","Üretim","Onaylanacak yapım brifi, hedef süre, anlatıcı ve referanslar",
    "Bir bütün olarak kaynaklar, senaryo, sahneler ve kalite incelemesi","bundle",
    "Sadece geçerli bir JSON nesnesi döndür. Tam olarak şu alanlar gerekli: research (kaynaklı iddialar ve açık sorular), hooks (seçilen açılış ve gerekçesi), outline (zamanlı bölüm planı), script (okunacak metin), scenes (sahne dizisi), review (kontrol ölçütlerine göre sorunlar ve belirsizlikler), packaging (başlık ve kapak önerisi). Scenes dışındaki değerler metin olmalı. Senaryo ve sahne ses metinleri birbirini izlemeli, başlık açılışla aynı vaadi vermeli.","script",True),
}
FLOWS={
 "discovery":("Fikirden senaryoya",["research","source","hooks","outline","script","review"]),
 "production":("Senaryodan kurguya",["voiceplan","scenes","review","metadata"]),
 "reference":("Referanstan özgün fikre",["competitor","source","outline","hooks"]),
 "package":("Yayın ve öğrenme",["thumb","metadata","analysis"])}
FLOWS["full-production"]=("Briften yayın paketine",["source","hooks","outline","script","voiceplan","scenes","review","thumb","metadata"])
FLOWS["writing"]=("Senaryo · Tonlama · Kurgu",["script","voiceplan","scenes","review"])

def public_catalog():
    return {k:{f:v for f,v in val.items() if f!="prompt"} for k,val in TASKS.items()}

TASKS["scenes"]["prompt"]=TASKS["scenes"]["prompt"].replace("diorama|engraving|miniature","diorama|engraving|miniature|flat|vox|whatif")+" İsteğe bağlı overlay (kısa ekran yazısı), zoomFrom ve zoomTo (0.5–2.5), captionMode ('line'|'short'|'none')."
TASKS["scenes"]["prompt"]=TASKS["scenes"]["prompt"].replace("seconds (1-30)","seconds (1–60)").replace("En çok 8 sahne.","Hedef süreye uyacak şekilde en çok 32 sahne.")
TASKS["scenes"]["prompt"]+=" Her sahnenin ekranda göstereceği eylemi ve geçişini düşün. Onaylı voiceDirection varsa her anlatım parçası için sırayla tam bir sahne oluştur. Metin ve ses ayarlarını Plansekans aktarır."
TASKS["production-draft"]["prompt"]+=" Sahne şeması: "+TASKS["scenes"]["prompt"].removeprefix("Sadece JSON dizisi döndür. ")

def profile(p):
    return {"genre":"Bilim ve mühendislik","videoType":"Mekanizma anlatımı","look":"diorama","engine":"native",
        "language":"Türkçe","audience":"","target":45 if p.get("format")=="Shorts" else 180} | p.get("profile",{})

def guide_text(name):
    if not name:
        return ""
    text=(ROOT/"guides"/"claude-youtube"/(name+".md")).read_text(encoding="utf-8")
    sections=re.findall(r"^## (Execution Steps|Quality Criteria)\s*\n(.*?)(?=^## |\Z)",text,re.M|re.S)
    return "\n".join(v[:2400] for _,v in sections)

SKILL=Path(os.getenv("ATOLYE_YT_SKILL",Path.home()/".codex"/"skills"/"youtube-research"/"scripts"/"yt_video.py"))
INTERPRETER=Path(os.getenv("ATOLYE_YT_PYTHON",Path.home()/"Documents/Codex/2026-11-08/rem/tools/youtube-skill/.venv/Scripts/python.exe"))

def evidence(spec,request):
    tool=spec["tool"]
    if not tool:
        return ""
    if request.get("sample","").strip():
        return "Editörün sağladığı örneklem:\n"+request["sample"]
    key=video_id(request.get("url",""))
    if tool=="transcript" and importlib.util.find_spec("youtube_transcript_api"):
        args=[sys.executable,str(ROOT/"transcript_worker.py"),key]
    elif tool=="comments":
        from performance import fetch,youtube_api_key
        api_key=youtube_api_key()
        if api_key:
            result=fetch("https://www.googleapis.com/youtube/v3/commentThreads",{
                "part":"snippet","videoId":key,"order":"relevance","maxResults":20,"textFormat":"plainText","key":api_key})
            comments=[item["snippet"]["topLevelComment"]["snippet"]["textDisplay"] for item in result.get("items",[])]
            return ("YouTube Data API · "+str(len(comments))+" yorum:\n"+"\n".join(comments))[:16000]
        args=None
    else:
        args=None
    if args is None and not (SKILL.exists() and INTERPRETER.exists()):
        raise ValueError("YouTube araştırma aracı bulunamadı. Dökümü veya yorum örneklemini görev formuna ekleyin.")
    args=args or [str(INTERPRETER),str(SKILL),tool,key]+(["--timed"] if tool=="transcript" else ["--max","20"])
    try:
        r=subprocess.run(args,capture_output=True,encoding="utf-8",errors="replace",timeout=23,
                         env=os.environ|{"PYTHONIOENCODING":"utf-8"},creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    except subprocess.TimeoutExpired:
        raise ValueError("YouTube verisi zamanında alınamadı. Metni veya yorum örneklemini ekleyin.") from None
    body=r.stdout.strip()
    expected="Transcript (" if tool=="transcript" else " comments:"
    if r.returncode or expected not in body:
        raise ValueError("Transkript alınamadı. Zaman kodlu metni ekleyerek yeniden çalıştırın." if tool=="transcript" else "Yorum örneklemi alınamadı. Salt okunur YouTube bağlantısı veya elle eklenmiş yorumlar gerekli.")
    return body[:16000]
