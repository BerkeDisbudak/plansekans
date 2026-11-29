# Demo provası — 2026-11-29 (Linux, temiz klon)

Ortam: Linux x86_64, Python 3.11, uv, FFmpeg, Node 22. Windows'ta yapılmadı.
Senaryo adımı ajan CLI'si yerine MCP yolundan geçirildi: `claude` sağlayıcısıyla görev
kuyruğa alındı, `pending_assignments` → `production_brief` → `return_draft` çağrıldı, taslak uygulandı.

| Adım | Süre | Durum |
|---|---|---|
| 1. `launch.py` (kurulum + sunucu; uv önbelleği sıcak) | ~1–6 sn | OK |
| 2. Oturum (Kurucu) | <0,1 sn | OK |
| 3. Yeni yapım (Shorts) | <0,1 sn | OK |
| 4. Senaryo (MCP ataması → return_draft → uygula) | 1,3 sn | OK |
| 5. Kurgu (3 sahne kaydet) | <0,1 sn | OK |
| 6a. Remotion render, anlatıcı "auto" | 10 sn | HATA (Linux'ta beklenen): Windows sesi yok, Piper/Kokoro modeli kurulu değil |
| 6b. Anlatıcı → Sessiz | <0,1 sn | OK |
| 6c. Remotion render (ilk deneme) | 2 sn | HATA: Chrome Headless Shell `remotion.media`'dan indirilemedi (sandbox proxy engeli) |
| 6d. Remotion render (yerel headless shell ile, yalnız prova kopyasında ayar) | 46 sn | OK |
| 7. MP4 + SRT indir | <0,1 sn | OK — 1080×1920, 24 fps, 13,0 sn; SRT 3 satır, zamanlar doğru |
| 8. Yedek: yerleşik render (Pillow/ffmpeg) | 4 sn | OK |

## Sunum için öneriler

- **Remotion'ı sunumdan önce bir kez render edin.** İlk render `npm ci` çalıştırır ve Chrome Headless
  Shell'i (yaklaşık 100 MB, `remotion.media`) indirir; sahnede ağ yavaş/kapalıysa burada takılır.
  Isındıktan sonra 13 sn'lik Shorts ~45 sn sürdü.
- Sunum makinesinde Windows sesi (SAPI) yoksa ya da Piper/Kokoro modeli kurulu değilse anlatıcıyı
  "Sessiz" yapın veya WAV yükleyin; "auto" seçimi sesi bulamazsa render hata verir.
- Remotion takılırsa yedek: yerleşik render (4 sn).
- Senaryo adımı canlı bir ajan (codex/claude CLI) çağırır; ağ/oturum riskini azaltmak için hazır taslağı
  önceden üretip "uygula" adımını gösterin.
- `--share` tüneli bu ortamda doğrulanamadı (trycloudflare DNS'i engelli); sunum ağında önceden deneyin.
