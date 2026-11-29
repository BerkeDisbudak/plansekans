# Plansekans

YouTube üretim stüdyosu. Araştırma, yapım brifi, senaryo, ses yönetimi, 3B önizleme, kurgu ve ajan akışları tek uygulamada çalışır.

## Windows’ta başlat

Python 3.11, [uv](https://docs.astral.sh/uv/), FFmpeg ve isteğe bağlı Remotion/HyperFrames render’ı için Node.js 22+ gerekir. Klonlanan deponun kökünde çalıştır.

```powershell
python launch.py
```

[Yerel stüdyoyu aç](http://127.0.0.1:8741/). İlk çalıştırma uygulama ortamını kurar. Remotion ve HyperFrames bağımlılıkları ilgili motor ilk kez çalıştırıldığında yüklenir. Yeni klonlarda ortak erişim için `python launch.py --share` kullan. GitHub deposu kaynak kodunu paylaşır. Stüdyoya tarayıcıyla uzaktan erişim ayrı bir hizmettir.

## Geliştirme

- `app.py` web API’sini, `static/` kullanıcı arayüzünü içerir.
- `editorial.py`, `jobs.py` ve `voice_direction.py` görevleri ve yazım akışını yönetir.
- `mcp_server.py` ajan istemcilerine görev aktarır. Başlatıcı bu makineye uygun yerel MCP ayarlarını üretir.
- `engines/` Remotion ve HyperFrames şablonları ile kilit dosyalarını içerir.
- [Kullanım kılavuzu](Kullanim.md) düzenleme, ses ve yayın hazırlığını anlatır.

Yeni klon, çalışma verilerini `.plansekans/` içine yazar. SQLite veritabanı, medya, geçici davetler, model ağırlıkları ve makineye özel ayarlar yerelde kalır. Mevcut bir kuruluma bağlanmak için `ATOLYE_WORK_HOME` ve gerektiğinde `ATOLYE_DATA` kullanılabilir.

Codex ile ajan görevleri için oturum gerekir. Yerel model ağırlıkları, OpenMontage, YouTube Studio OAuth, Azure ve ElevenLabs kendi kurulumlarını veya hesap bağlantılarını kullanır. Yapılandırma ayrıntıları kullanım kılavuzunda yer alır.
