# Plansekans

[Yapım masasını aç](http://127.0.0.1:8741/). Windows’ta yeniden açmak için yanındaki **Studyoyu Baslat.cmd** dosyasını çalıştır.

Bir makinede ilk kurulum için **Kurulumu Ac.cmd** yerel sesleri ve OpenMontage’ı kurar, hesap bağlantılarını açar. [Komutlar ve hesap önkoşulları](README.md#ek-bileşenleri-kur)

## İlk yapım

1. **Yeni yapım** ekranında formatı, janrayı, video tipini, görsel stili, render motorunu ve anlatıcıyı seç. **Video uzunluğu** bölümünde bir süre hazır ayarı ya da saniye gir. Yapım masasındaki **Yapım brifi** hedefi, tahmini senaryo uzunluğunu, planlanan kurguyu ve varsa son filmin ölçülen süresini gösterir.
2. **Araştırma** ekranında bir görev seç ve araştırma sorunu yaz. Transkript veya yorum taraması için video adresi, zaman kodlu döküm ya da yorum örneklemi girebilirsin.
3. **Senaryo** ekranında açılışı, bölüm planını, kaynakları ve ses metnini düzenle. Metinden anlatı kartları oluşturabilir, kartları sahne planına aktarabilir ve önceki metin sürümlerine dönebilirsin.
4. **Kurgu** ekranında görüntü, konuşma ve altyazı şeritlerine bak. Sahneyi seç, imleçten böl veya sürükleyerek sırala. Sahne ayarlarında nesnenin bitiş konumunu ekleyebilir, kamera yakınlaşmasını, kararmayı, altyazı biçimini ve JPEG/PNG/WebP görsel katmanını düzenleyebilirsin. **Geri al** ve **Yinele** düzenleme oturumunda çalışır.
5. **Kurgu** ekranından render başlat. Remotion ve HyperFrames tamamlandığında görev geçmişinde MP4, SRT ve düzenlenebilir kaynak ZIP görünür. ZIP içindeki `OKU.txt`, ilgili motorun düzenleme komutlarını içerir. SRT, sahne sürelerinden ve metin parçalarından hesaplanır.

## Dil ve ses

**Kurgu → Kamera, geçiş ve altyazı** bölümünde bir sahneye MP4 yükle. Klibin kaynak girişini, sahne içindeki konumunu ve süresini ayarla. Sağ üst pencere veya geniş kesit görünümünü seçebilirsin. **Film müziği ve miksaj** bölümünde WAV/MP3 seç, seviyeyi ayarla ve konuşurken müziğin otomatik alçalmasını etkinleştir.

Bitmiş bir sesli filmde **Görev geçmişi → Sesten altyazı çıkar** seçeneği, yerel Faster Whisper ile kelime zamanlı SRT ve JSON üretir. Bu dosyalardaki yazım, ses tanıma çıktısıdır ve yayın öncesi düzenlenebilir.

**Seslendirme → Proje anlatıcısı** sahne eklenmeden dil, motor ve konuşmacı seçmeye izin verir. Örneği dinle ve doğal, belgesel, meraklı, enerjik veya samimi tonlardan birini seç. Hızı, perdeyi, vurguyu, cümle arası durağı ve ses seviyesini elle ayarlayabilirsin. Ajana ses yönetimi notu ekleyebilirsin. Bu not senaryo ve görev briefine gider.

**Sahne anlatıcısı** bölümünde proje sesini devralabilir veya sahneye özel dil, motor, konuşmacı ve A/B/C kanalı seçebilirsin. **Bu kanaldaki sahnelere uygula** ses seçimini o kanaldaki sahnelere taşır. Alternatif okuma alanında telaffuzu düzenleyip `[[kelime]]` ile vurguyu işaretleyebilirsin. Sahneye WAV bağlayıp giriş ve çıkış noktalarını da düzenleyebilirsin.

**Senaryo → Senaryo yazarı**, **Seslendirme → Tonlama yazarı** ve **Kurgu → Kurgu yazarı** üzerinden aynı **Yazım akışı** açılır. Önce senaryoyu onayla. Tonlama yazarı metni ses parçalarına böler. Kurgu yazarı her parça için bir sahne oluşturur. Onaylı okuma metni, ton, vurgu ve durak sahnenin ayarlarına aktarılır. Mevcut sahnelerin altyazısı parça parça eşleşiyorsa onaylı tonlamayı görüntüleri koruyarak uygulayabilirsin. Senaryo değişirse güncel senaryo üzerinden yeniden tonlama iste.

Piper yerel Türkçe, İngilizce, Almanca, İspanyolca ve Fransızca modelleri içerir. Fransızca SIWIS sesinin veri kaynağı CC BY 4.0 lisanslıdır. [SIWIS model kartı](https://huggingface.co/rhasspy/piper-voices/blob/0ca208a/fr/fr_FR/siwis/medium/MODEL_CARD)

Kokoro’da Amerikan ve Britanya İngilizcesi anlatıcıları var. Windows, makinede kurulu sesleri gösterir. Azure Neural için ana bilgisayarda `ATOLYE_AZURE_SPEECH_KEY` ile `ATOLYE_AZURE_SPEECH_REGION`, ElevenLabs için `ATOLYE_ELEVENLABS_KEY` tanımlanır. Bulut sağlayıcı çağrısında seçilen sahnenin okuma metni o sağlayıcıya gider.

## Ajanlar ve ortak çalışma

**Ajan masası → Geçmiş → Backlot’a aktar**, açık projenin sahnelerini, mevcut aşamalarını ve son filmini yerel OpenMontage Backlot panosuna gönderir. Kurucu paneli, Backlot’un yerel adresini açar. Kurgu çıktısındaki **OpenMontage ile kodla**, mevcut MP4’ü OpenMontage’ın VideoCompose aracıyla ayrı bir teslim dosyası olarak kodlar.

**Ajan masası → Akışlar** ekipteki ajanları devralma sırasıyla gösterir. Akış şablonunu ve model istemcisini seçip istersen ortak bir talimat ekle. Her adımda girdiyi, beklenen çıktıyı ve sonraki ajanı görürsün. **Onayla ve devam et** taslağı projeye alıp sıradaki ajanı başlatır. **Onayla ve beklet** taslağı kaydeder ve sonraki adımı elle başlatmaya bırakır. **Revizyon iste**, aynı ajana önceki taslağı ve düzeltme talebini gönderir. Tek bir iş için **Tekil görevler**, tüm çalışma kayıtları için **Geçmiş** sekmesi var.

**Yapım brifi** izleyiciyi, vaadi, açıyı, finalde gösterilecek cevabı, referansları, ses yönetimini ve kalite ölçütlerini bir araya getirir. Hedef süre Shorts’ta 3–180 saniye, Belgesel formatında 3–900 saniye seçilebilir. Kelime bütçesi seçili konuşma hızından tahmin edilir. **Süre aralığı zorunlu** seçildiğinde render, sahne sesleri eklendikten sonra hesaplanan toplamı hedef aralıkla karşılaştırır.

**Toplu taslak üret** kaynakları, açılışı, bölüm planını, senaryoyu, sahneleri, incelemeyi ve başlık/kapak önerisini tek taslakta toplar. Sonuçta bölümleri açıp kontrol ettikten sonra **Taslağı projeye al**. **Briften yayın paketine** akışı aynı işi adım adım gözden geçirmeyi sağlar.

Codex görevleri ana bilgisayardaki ChatGPT oturumuyla çalışır. Claude Code, Gemini CLI, OpenCode ve Kimi Code için Atolye klasörünü istemcide aç ve kendi hesabınla giriş yap. Kimi’yi `kimi --mcp-config-file .mcp.json` ile başlat. İstemci, Plansekans MCP’de `pending_assignments` ile atamayı, görevle kaydedilen brif sürümünü ve varsa önceki ajanın onaylı çıktısını alır. `production_brief` güncel brifi, `read_project` proje içeriğini getirir. İstemci taslağı `return_draft` ile teslim eder.

**Beceriler** ekranı proje, panel ve makine kapsamındaki durumu gösterir. Kurucu, katalogdaki kullanılabilir becerileri **Projeye kur** ile ekleyebilir. Senaryo yapısı, sahne dramaturjisi, diyalog ve yazım akışı proje içinde kurulu. 2D, Vox tipi açıklama ve 3B what-if için özgün Plansekans uyarlamaları kurulu. **Kütüphane** ekranından bu stillerle yeni yapım açılabilir.

**Görev becerileri** bölümü görev formunda, akış adımında ve görev geçmişinde bulunur. Eşleme görev türüne, görsel stile ve sahne görevlerinde render motoruna göre yapılır. Görev kaydı kullanılan beceri metnini ve özetini saklar. Codex’e metin model girdisiyle, diğer istemcilere MCP atamasındaki `method_guide` alanıyla gider. Dosya eksikse listede görünür.

**Kaynakla eşleşiyor** etiketi dosyanın, bağlantı verilen Git commit’indeki metinle eşleştiğini gösterir. **Kaynak referanslı uyarlama** etiketi Plansekans içinde yazılmış ve bir kaynakla ilişkilendirilmiş yöntemi gösterir.

**Kütüphane → Stil önizlemeleri** aynı özgün su kilidi sahnesini altı stilde gösterir. 3B what-if, diorama ve minyatür örnekleri döndürülebilir ve hareketleri oynatılabilir. Kurgu ekranında kaydedilmiş nesneli sahneyi **3B sahneyi aç** ile inceleyebilirsin.

**Üretici incelemeleri** Zack D. Films, Jared Owen, Branch Education ve Animagraffs örneklerini zaman kodlu altyazılara dayalı notlarla sunar. **Brife ekle** bağlantıyı ve projede denenebilecek yöntemi ajanların ortak girdisine taşır.

**Ekibim → Davet oluştur** tek kullanımlık bir uzak HTTPS bağlantısı üretir. Paylaşım, bu bilgisayar ve geçici tünel çalışırken sürer.

## YouTube verisi

**Kanal ve rakipler** ekranı açık kanal videosu seçimi, rakip ölçümü ve Studio CSV aktarımı içerir. Kendi kanalının özel metrikleri için Studio CSV aktar veya mevcut YouTube araştırma aracına salt okunur OAuth bağla. **Video analizi** ekranında göreli tutma ölçümlerini render çıktısının zaman çizelgesiyle eşleştirebilirsin. Rakip medyanı aynı kanalda, aynı formatta ve yakın yayın yaşındaki en az üç karşılaştırılabilir video ile hesaplanır.

**Video analizi → YouTube bağlantısından analiz** normal video, Shorts ve youtu.be bağlantılarını kabul eder. **Veri erişimini kontrol et** bağlantıdan alınan sayaçları, kaynaklarını ve transkript durumunu gösterir. **Ajanla analiz et** bu verileri görevle birlikte saklar. Açılış ve anlatı incelemesi için ulaşılabilen altyazıyı veya editörün eklediği transkripti kullanır. Görüntü ve ses bu yolla incelenmez. İzleyici tutma ve tıklama oranı için Studio verisi gerekir.

Araştırma ve editoryal görevler [claude-youtube rehberlerini](https://github.com/AgriciDaniel/claude-youtube/tree/84c3fa6805200632fadb4fe2795ef265511271c7) ve makinedeki YouTube araştırma aracını kullanır. Kütüphane kartlarında diğer görsel üretim araçlarının kaynakları yer alır.
