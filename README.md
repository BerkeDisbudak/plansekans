# Plansekans

YouTube üretim stüdyosu. Araştırma, yapım brifi, senaryo, ses yönetimi, 3B önizleme, kurgu ve ajan akışları tek uygulamada çalışır.

## Başlat

Python 3.11, [uv](https://docs.astral.sh/uv/), FFmpeg ve isteğe bağlı Remotion/HyperFrames render’ı için Node.js 22+ gerekir. Klonlanan deponun kökünde çalıştır.

```powershell
python launch.py
```

Linux veya macOS’ta `python3 launch.py --no-browser` kullanabilirsin. Ses için Piper, Kokoro veya yüklediğin WAV dosyası gerekir.

[Yerel stüdyoyu aç](http://127.0.0.1:8741/). İlk çalıştırma uygulama ortamını kurar. Remotion ve HyperFrames bağımlılıkları ilgili motor ilk kez çalıştırıldığında yüklenir. Yeni klonlarda ortak erişim için `python launch.py --share` kullan. GitHub deposu kaynak kodunu paylaşır. Stüdyoya tarayıcıyla uzaktan erişim ayrı bir hizmettir.

## Geliştirme

- `app.py` web API’sini, `static/` kullanıcı arayüzünü içerir.
- `editorial.py`, `jobs.py` ve `voice_direction.py` görevleri ve yazım akışını yönetir.
- `mcp_server.py` ajan istemcilerine görev aktarır. Başlatıcı bu makineye uygun yerel MCP ayarlarını üretir.
- `engines/` Remotion ve HyperFrames şablonları ile kilit dosyalarını içerir.
- [Kullanım kılavuzu](Kullanim.md) düzenleme, ses ve yayın hazırlığını anlatır.

Yeni klon, çalışma verilerini `.plansekans/` içine yazar. SQLite veritabanı, medya, geçici davetler, model ağırlıkları ve makineye özel ayarlar yerelde kalır. Mevcut bir kuruluma bağlanmak için `ATOLYE_WORK_HOME` ve gerektiğinde `ATOLYE_DATA` kullanılabilir.

## Ek bileşenleri kur

**Kurulumu Ac.cmd** Windows’ta kurulum menüsünü açar. Plansekans’ın **Kurulum** ekranı bileşenlerin durumunu ve komutlarını gösterir. Yerel ses modellerini, OpenMontage Backlot’u ve YouTube araştırma araçlarını tek komutla da kurabilirsin. Windows dışında komutları `python3` ile başlat.

```powershell
python setup_studio.py install --all
python setup_studio.py status
```

Yalnız ihtiyacın olanları seçmek için `--piper`, `--kokoro`, `--openmontage` ve `--youtube` seçenekleri var. Ses ağırlıkları kaynak dosyalarının SHA-256 özetleriyle doğrulanır. OpenMontage sabit bir Git sürümüne, ayrı bir Python ortamına kurulur. Mevcut çalışan OpenMontage kurulumu kullanılır. [Piper sesleri](https://huggingface.co/rhasspy/piper-voices) · [Kokoro ONNX](https://github.com/thewh1teagle/kokoro-onnx) · [OpenMontage](https://github.com/OpenMontageInc/OpenMontage)

## Hesapları bağla

Komutları stüdyonun çalıştığı Windows bilgisayarda aç. API anahtarları terminalde gizli girilir ve bağlantı doğrulandıktan sonra Windows kullanıcısına bağlı DPAPI korumasıyla yerel veri klasörüne kaydedilir.

| Bağlantı | Komut |
| --- | --- |
| Azure Neural | `python setup_studio.py connect azure` |
| ElevenLabs | `python setup_studio.py connect elevenlabs` |
| YouTube Data API | `python setup_studio.py connect youtube-data` |
| YouTube Studio | `python setup_studio.py connect youtube-studio` |

Azure için Speech kaynağının anahtarı ve bölgesi, ElevenLabs için sesleri listeleme ve seslendirme erişimi olan API anahtarı gerekli. YouTube Data API anahtarı açık sayaçlar ve yorumlar içindir. [Azure Speech REST](https://learn.microsoft.com/azure/ai-services/speech-service/rest-text-to-speech) · [ElevenLabs Voices API](https://elevenlabs.io/docs/api-reference/voices/search)

YouTube Studio için Google Cloud projende **YouTube Data API v3** ve **YouTube Analytics API**’yi etkinleştir. OAuth istemci türü olarak **Masaüstü uygulaması** seç ve indirilen JSON dosyasını komutun isteminde göster. Tarayıcıda kanalın hesabıyla salt okunur izni verdikten sonra Plansekans’ta **Kanal ve rakipler → YouTube hesabından getir** yolunu kullan. OAuth uygulaması test modundaysa Google Cloud’da hesabını test kullanıcılarına ekle. [Google masaüstü OAuth](https://developers.google.com/identity/protocols/oauth2/native-app) · [YouTube Analytics API](https://developers.google.com/youtube/analytics/reference/reports/query)

Codex ile ajan çalıştırmak için ana bilgisayarda oturum gerekir. Her platformda `ATOLYE_AZURE_SPEECH_KEY`, `ATOLYE_AZURE_SPEECH_REGION`, `ATOLYE_ELEVENLABS_KEY` ve `YOUTUBE_API_KEY` ortam değişkenleri kullanılabilir ve yerel kayıtlar üzerinde önceliklidir. Mevcut YouTube OAuth oturumunu dışarıdan bağlamak için `ATOLYE_YOUTUBE_TOKEN_PATH` değişkenini istemci ve yenileme bilgilerini içeren yerel dosyanın yoluna ayarla.
