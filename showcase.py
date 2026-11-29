"""Original style specimens rendered with the same geometry as the editor."""
from functools import lru_cache
from io import BytesIO

from editorial import LOOKS

STYLES={
    "whatif":{"description":"Gizli mekanizmayı kısa bir kesit ve görünür sonuçla anlat.","model":True},
    "diorama":{"description":"Nesnenin çevresini ve ölçeğini maket gibi göster.","model":True},
    "miniature":{"description":"Küçük ölçekli mekânlar ve yumuşak çizgiler.","model":True},
    "engraving":{"description":"Çizgi ve tarama ile teknik levha görünümü.","model":False},
    "flat":{"description":"Büyük şekiller ve açık aşamalarla 2D anlatım.","model":False},
    "vox":{"description":"Ölçüyü, etiketi ve vurguyu bir araya getiren editoryal grafik.","model":False},
}

STUDIES=[
    {"id":"zack","creator":"Zack D. Films","video":"How An Etch A Sketch Works","url":"https://www.youtube.com/shorts/qOweqqb79KI",
     "source":"Otomatik altyazı","format":"3B Shorts",
     "observation":"0:00’da düğmenin hareketiyle başlıyor. 0:09’da ikinci ekseni ekliyor. 0:24’te silme hareketiyle aynı mekanizmanın ters sonucuna dönüyor.",
     "experiment":"Özgün bir gündelik nesnede önce hareketi göster. Kesitte her seferinde bir neden ekle ve finalde ilk görüntüye dön."},
    {"id":"jared","creator":"Jared Owen","video":"How does a Combination Lock work?","url":"https://www.youtube.com/watch?v=sftkP4CjjZs",
     "source":"Elle hazırlanmış altyazı ve video açıklaması","format":"3B mekanizma",
     "observation":"0:01’de üç rakamın kilidi nasıl açtığını vaat ediyor. 0:32’de araştırma ve sökümden söz ediyor. 0:49’dan itibaren kasayı ve parçaları tanıtıyor.",
     "experiment":"Karmaşık bir nesne için önce tek işlevi vaat et. Parçaları aynı referans yönünde adlandır, sonra birlikte nasıl çalıştıklarını göster."},
    {"id":"branch","creator":"Branch Education","video":"How do Graphics Cards Work?","url":"https://www.youtube.com/watch?v=h9Z4oGN89MU",
     "source":"Elle hazırlanmış altyazı ve stüdyonun 3B üretim açıklaması","format":"Uzun teknik anlatı",
     "observation":"0:00’da hesaplama ölçeğini soruyor. 0:43’te sayıyı somut bir karşılaştırmayla açıklıyor. 1:25’te kartın fiziksel yapısı ile işlem mimarisini iki bölüme ayırıyor.",
     "experiment":"Önce ölçeği tanıdık bir kıyasla kur. Sonra fiziksel parça ve soyut işleyiş için ayrı bölümler yaz.",
     "method":"https://www.branch.education/how"},
    {"id":"animagraffs","creator":"Animagraffs","video":"How a Car Engine Works","url":"https://www.youtube.com/watch?v=ZQvfHyfgBtA",
     "source":"Elle hazırlanmış altyazı","format":"3B kesit",
     "observation":"0:07’de tek pistondan başlıyor. 0:24’te dört zamanın sırasını açıklıyor. 1:23’te aynı hareketi birden fazla pistonun birlikte çalışmasına taşıyor.",
     "experiment":"Önce tek bir parçanın tekrar eden hareketini göster. İzleyici döngüyü anlayınca sistemin tamamına açıl.",
     "method":"https://animagraffs.com/how-a-car-engine-works/"},
]

def catalogue():
    return [{"id":key,"label":LOOKS[key],**spec} for key,spec in STYLES.items()]

def sample_scene(style):
    tint,water=("#bb5841","#367d83") if style=="whatif" else ("#b77f49","#4b8792")
    return {"title":"Su kilidi","voice":"","style":style,"seconds":5,"objects":[
        {"shape":"lock","position":[0,0,0],"size":[8,4.5,1.2],"color":"#819284"},
        {"shape":"box","position":[0,0,.35],"end":[0,0,.82],"size":[6.7,3.5,.23],"color":water},
        {"shape":"ship","position":[.3,-.15,.65],"end":[.3,-.15,1.12],"size":[4.4,1.5,1.05],"color":tint},
        {"shape":"cylinder","position":[3.2,1.95,1.1],"size":[.55,.55,1.4],"color":"#dab27d"},
    ]}

@lru_cache(maxsize=12)
def preview(style, extension):
    if style not in STYLES:
        raise KeyError("Görsel stil bulunamadı.")
    scene=sample_scene(style)
    if extension=="jpg":
        from visual import still
        output=BytesIO()
        still(scene,640,360,.62).convert("RGB").save(output,"JPEG",quality=88)
        return output.getvalue(),"image/jpeg"
    if extension=="glb" and STYLES[style]["model"]:
        from mesh_export import scene_glb
        return scene_glb(scene,browser_preview=True),"model/gltf-binary"
    raise KeyError("Bu stilin seçilen önizlemesi bulunamadı.")
