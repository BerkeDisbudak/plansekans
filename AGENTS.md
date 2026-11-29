# Plansekans — ajan rehberi

Windows'ta çalışan, Flask + waitress tabanlı YouTube üretim stüdyosu. Bu dosya kodla çalışan
ajanlar (Claude Code, Codex, Gemini, OpenCode) içindir; kullanıcı kılavuzu `Kullanim.md`'dir.

## Mimari haritası

- `launch.py` — giriş noktası: `uv` ile `.plansekans/runtime` ortamını kurar, `app.py`'yi gizli süreçte başlatır, MCP istemci ayarlarını yazar; `--share` ile sabitlenmiş ve SHA256'sı doğrulanmış cloudflared tünelini açar.
- `app.py` — web API. İki uygulama: Kurucu `127.0.0.1:8741` (yalnızca localhost Host), davetli Ortak `127.0.0.1:8742` (tünelin arkası). Host/Origin/JSON/cookie kontrolleri `before_request` içinde.
- `store.py` — SQLite şeması ve proje belgesi (`projects.doc` JSON), revizyon/çakışma, doğrulama. `runtime_paths.py` veri yollarını belirler.
- `jobs.py` — ajan görevleri, iş akışları ve render işleri (thread); `editorial.py` görev kataloğu; `studio_skills.py` beceri paketleri.
- `mcp_server.py` — stdio MCP köprüsü (`pending_assignments`, `return_draft`, `production_brief`, `read_project`…).
- `visual.py` (Pillow+ffmpeg yerleşik render), `engines.py` + `engines/` (Remotion/HyperFrames), `narration.py` + `voice_engines.py` (Windows SAPI/Piper/Kokoro/Azure/ElevenLabs), `postproduction.py`.
- `originality.py` — render öncesi/sonrası son 5 tamamlanmış projeyle benzerlik uyarısı (engellemez). Eşikler: `ATOLYE_SIMILARITY_TEXT` (0.35), `_STRUCTURE` (0.90), `_VISUAL` (0.92); gerekçeler modül başında.
- `qa.py` — render sonrası QA kapısı (süre, siyah/donmuş kare, ses + −16…−13 LUFS, çözünürlük/fps) ve 6 anahtar kare; ardından MCP'de `qa_review` ataması (`qa_frames` aracı, sağlayıcı `ATOLYE_QA_PROVIDER`, varsayılan claude). MP4'ü engellemez.
- `playbook.py` — retention ↔ sahne eşleşmesi sonrası `postmortem` ataması; ajan en fazla 3 kural önerir, kurallar `playbook_rules` tablosunda bekler, Kurucu Video analizi sayfasında onaylar; onaylılar `production.report()` → `production_brief` içinde `playbook`. İlk 15 analizli videoda "veri az" uyarısı.
- `youtube.py`, `performance.py` — YouTube referans/analitik; `production.py` yapım brifi; `static/` arayüz.
- Veri: `.plansekans/` (git dışı). `atolye-data/studio.sqlite3` veritabanı; aynı klasörde medya, render çıktıları (`<iş>.mp4/.srt/.timeline.json`), loglar. `ATOLYE_WORK_HOME` / `ATOLYE_DATA` ile taşınabilir.

## Çalıştırma

Gereken: Python 3.11, `uv`, FFmpeg; Remotion/HyperFrames için Node.js 22+.

```
python launch.py                 # Windows (Studyoyu Baslat.cmd de bunu çağırır)
python3 launch.py --no-browser   # Linux/macOS; çıktı: http://127.0.0.1:8741
```

## Test

```
uv venv --python 3.11 .venv
uv pip install -r requirements-dev.txt
uv run --no-sync --python .venv python -m pytest -q
```

Testler ağ, model ağırlığı ve ücretli API istemez; her test geçici bir SQLite kullanır
(`tests/conftest.py`). CI: `.github/workflows/test.yml` (windows-latest + ubuntu-latest).

## Kurallar

- Bitmiş > mükemmel. Küçük, geri alınabilir değişiklik yap; çalışan akışı bozma.
- Değişiklikten sonra `pytest -q` yeşil olmadan "bitti" deme; komutu ve çıktısını göster.
- `.env`, token, OAuth dosyalarını (ör. YouTube `token.json`), `ATOLYE_*_KEY` değerlerini okuma, yazdırma, loglama.
- Testlerde ücretli API (Azure Speech, ElevenLabs) ya da ağ çağırma; gerekiyorsa sahtele.
- `.plansekans/` içeriğine (kullanıcı verisi) dokunma, silme, taşıma: önce sor.
- Yeni bağımlılık eklemeden önce sor. Windows davranışı (`python launch.py`, `Studyoyu Baslat.cmd`) değişmemeli.
- Skill eklerken `skill_provenance.json`'a kaydet: `revision` (commit SHA), o commit'e sabitlenmiş `url`
  (`.../blob/<sha>/...`), dosyanın `sha256`'sı ve `kind`. Dal adı ya da "latest" kullanma.
- cloudflared sürümünü yükseltirken `launch.py`'deki sürüm ve iki SHA256 değerini resmi release notlarından al.

## Lisans notları

- Remotion: bireyler ve en fazla 3 kişilik ekipler için ücretsiz; daha büyük kurumsal kullanım Remotion Company License ister.
- OpenMontage AGPL lisanslıdır: yalnızca ayrı süreç olarak çağrılır (`montage_bridge.py`), kodu bu repoya kopyalanmaz.
- Diğer kaynakların lisansları `repos.json` içinde.
