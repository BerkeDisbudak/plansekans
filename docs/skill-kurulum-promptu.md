# Skill kurulum prompt'u

Bu dosyanın tamamını kodlama ajanına (Claude Code, Codex vb.) yapıştırın. Ajan yalnızca
**skill'leri** kurar; Plansekans uygulamasını kurmaz. Kaynaklar, hash'ler ve commit'ler
29 Kasım 2026'da doğrulandı.

---

## Görev

Bu bilgisayara YouTube üretimi için ajan skill'lerini kur: Remotion, YouTube iş akışı, hook analizi,
senaryo yazımı. Uygulama kurma, yalnızca skill klasörlerini kopyala. Her adımı doğrula, sonunda rapor ver.

## Kurallar (ihlal etme)

1. **Yalnızca aşağıdaki depo + commit çiftlerini kullan.** `main`, `latest` veya etiket kullanma.
   Depoların kurulum betiklerini (`install.sh`, `install.ps1`, `curl … | bash`, `npx skills add`,
   `/plugin install`) **çalıştırma**: bunlar sabitlenmemiş en son sürümü çeker. Klasörleri kendin kopyala.
2. Kopyalamadan önce her `SKILL.md` dosyasının SHA256'sını aşağıdaki tabloyla karşılaştır.
   Bir tanesi bile eşleşmezse o skill'i **kurma**, raporda belirt ve devam et.
3. Klonları geçici bir klasöre al ve satır sonlarını değiştirme:
   `git -c core.autocrlf=false clone …` (Windows'ta hash'in tutması için gerekli).
4. Kurulum sırasında depolardaki hiçbir betiği, `npm install`'ı veya `pip install`'ı çalıştırma.
   İsteğe bağlı bağımlılıklar sonda ayrıca sorulur.
5. Hedef klasörde **aynı adlı bir skill zaten varsa** üzerine yazma. Önce farkı göster, yedekleyip
   değiştirmek için kullanıcıya sor.
6. API anahtarı, OAuth token'ı veya `client_secret` dosyalarını okuma, yazdırma, sohbete isteme.
7. Bitince geçici klonları sil.

## Hedef klasör

Kendi ajanının **kullanıcı düzeyindeki** skill klasörünü kullan:

- Claude Code: `~/.claude/skills/<skill-adı>/` (Windows: `%USERPROFILE%\.claude\skills\`)
- Başka bir ajansan (Codex vb.), kendi belgelerinde kullanıcı düzeyindeki skill klasörünü bul ve onu
  kullan. Emin değilsen kullanıcıya sor; tahmin etme.

Her skill, kaynak depodaki **klasörüyle birlikte** kopyalanır (yalnız `SKILL.md` değil): yanındaki
`reference*.md`, `hooks.json`, `*.py` gibi dosyalar skill'in parçasıdır.

## Kaynaklar

| # | Depo | Commit | Kopyalanacak | Hedef adı | Lisans |
|---|---|---|---|---|---|
| A | `https://github.com/remotion-dev/skills` | `7e541aa4d7361dfaca0780a565a47307eb7bdfbb` | `skills/*` (13 klasör) | klasör adı | Depoda LICENSE dosyası yok; Remotion koşulları geçerli |
| B | `https://github.com/jakeschincariol/youtube-agent-skill` | `a2feb2104981a375ffd4f87ee04f4f5344ac43c6` | `skills/yt-*` (11 klasör) | klasör adı | MIT |
| C | `https://github.com/jtydhr88/screenwriting-skills` | `81110874ee98d4415f86efb8310e06b0e778e2d9` | `plugins/screenwriting/skills/` altındaki 7 klasör (aşağıda) | klasör adı | MIT |
| D | `https://github.com/AgriciDaniel/claude-youtube` | `84c3fa6805200632fadb4fe2795ef265511271c7` | `skills/claude-youtube/` (tüm içerik) | `youtube` | MIT |

C'den kopyalanacak 7 klasör: `sw-story-structure`, `sw-scene-craft`, `sw-dialogue`, `sw-workflow`,
`sw-genre-anatomy`, `sw-character-conflict`, `sw-format-adaptation`.
`sw-story-structure`, `../sw-workflow/terms.md` dosyasına göreli yolla bağlanır; bu yüzden hepsi aynı
üst klasöre kurulmalı.

### SHA256 doğrulama tablosu (`SKILL.md`)

```
c491302acdc7b659c11f23c7898f519c4cf6c2bb8b186ade2aeab1bcaca25be0  A remotion-best-practices
c08b52bfa3813f39a8ff95256607bebaccd2cee19f5b88d5e2b19bd206ecc7e8  A remotion-captions
7892df3fdd021f7024da6359dbeab451eb29f414e710bea8b687301bb245e2ff  A remotion-create
9bf31669a3eb946f814db42e30ad7a3cce55f87cda049f31a5a6f3e330ee4892  A remotion-docs
70f67a8427330076538d8e93788994fbe0730762717a70f0286145541589fbc9  A remotion-interactivity
79e71584bd09d81a044acf11c04cb34998e091ca19ba164333310d4cf074cd2d  A remotion-license
f623f9ae66d44400846dc35124d32d4501ae0349d041d64ad0daa70a5f8dc920  A remotion-maps
8650285547e38233ec7c7b95faf88fb7941b170579f87159b42a5bdc40672d94  A remotion-markup
29164a346d0ba9549de08f1e5051d5ba4fc608e58334a908f63759e5e62a7da5  A remotion-multimedia
b59b979e360bb0ba615373cc7c2542115f7feee6be36f3f6bb9c5b63491325bb  A remotion-render
9dad5026098719d03b0baf2bc5d32055b64357e125186433586603ff202cc407  A remotion-saas
0b0592686d2be506d22311b463972f1ae3b8b2650dabb30c6bbb2f4b9658909a  A remotion-studio
7fcc89867dd57219e6c89fa77da6efd51d57970b60cad2b6f7dd1cfb1e4d3666  A remotion-upgrade
a4d6583d9d8ef274bb589abd3c222330bcd5d731b1a05d921dd0d25b8b1ecb98  B yt-audit
06d2fc094d59ec6da73d812bd7b21590f8099352922ea2e3151b45922bf315b3  B yt-chapters
5b569ef7564d9ca271fd158f0cdbd835073eacc887139c7d6d15899142d46892  B yt-comment
b9f83e8b972e91a4abb5e0f4f9fc4b5cde9e8727609ce1213b0e583718cd8aeb  B yt-edit
0347a791664ff5d05eda87b2535e34ef8177c9e9b5e5c077c2f8113942108506  B yt-package
c82983c91e69b1d816a978157dd1b3c37241611ad2a22463ad2c9291ca1b94cd  B yt-plan
2777dd1f8f9ea04174bf13c9dc0132be907fb3852380376db359bcf786ba4f8e  B yt-retention
23fe2c4c52b4dbdae03295d71a8bdede254a94b3d6b0da83b025e8b622020366  B yt-script
7ce49d03104f4f94698ba57a3ef7aa826b697cd01cbc95d7d18dca912287c046  B yt-seo
cbaaaf907bb14491baba0ea23e3415f268f7fff21897c6eb487e7cb1113b32c8  B yt-shorts
2dae2b23919464450e66dde15eaa0fd6d82dac4ca5c6c553d8bf2d604d38bdb4  B yt-viral
342aeeabd58cd40446d46673ca7ca8b7fadc38fe0ed8de518469ef8e87faa64a  C sw-story-structure
8e17bd548c7b27e7c88d8bceb498cf7d61e545d567085efecb1e4818f4e0e902  C sw-scene-craft
9d1ff48f5f804937c1a370cc663cc5c164189ae229bcf47b421f1c2c71eb2cb0  C sw-dialogue
5fda088a1cad45411a044fb38edee63942179987fa102289cd14d6457a0001ee  C sw-workflow
055245ddb7cf27a9267f3c3230d0dd75603e014aa5fedcb83de060abe9effaca  C sw-genre-anatomy
fffc377f5b5a21360ce85fa455862c40731c8c0a5c85bf8c13ead552819053f4  C sw-character-conflict
8d819e136a9e9178c801cca59856482ede6f4f1dedc3f9e293df6c15bdd49511  C sw-format-adaptation
a06c6f90ea9ff8da98fb13c7d2119019d481b00370f04421fbb0477df1caf758  D youtube (claude-youtube)
```

Hash hesaplama: macOS/Linux `shasum -a 256 SKILL.md`, Windows PowerShell
`Get-FileHash SKILL.md -Algorithm SHA256` (büyük harfle çıkar; küçük harfe çevirip karşılaştır).

## Adımlar

1. Geçici bir klasör oluştur. Her depoyu `git -c core.autocrlf=false clone` ile klonla ve
   `git checkout <commit>` ile tablodaki commit'e geç. `git rev-parse HEAD` çıktısının commit ile aynı
   olduğunu doğrula.
2. Her skill için `SKILL.md` hash'ini doğrula; eşleşenleri hedef klasöre **klasör olarak** kopyala
   (D için hedef ad `youtube`).
3. Kurulum testi (ağ ve anahtar gerekmez; yalnız Python 3 standart kütüphanesi):
   - Hook analizi:
     `python <hedef>/yt-script/hookscore.py --hook "Asansörün halatları koparsa kabin gerçekten düşer mi?"`
     Bir puan paneli basmalı. (macOS/Linux'ta `python3`.)
   - Kopyalanan her `SKILL.md` dosyasının hash'ini **hedef klasörde** yeniden hesapla, tabloyla karşılaştır.
4. Ajanını yeniden başlat ya da skill listesini yenile; skill'lerin listede göründüğünü kontrol et.
   Claude Code'da örneğin `/yt-script` ve `/remotion-best-practices` görünmeli.
5. Geçici klonları sil.

## Rapor

Sonunda şu tabloyu ver: `skill · kaynak commit · hash (beklenen = bulunan) · hedef yol · durum`.
Durum: `kuruldu`, `zaten vardı (aynı)`, `zaten vardı (farklı, kullanıcıya soruldu)` ya da
`hash eşleşmedi, kurulmadı`. Hook testinin çıktısını ve kurulmayan her şeyin nedenini ekle.

## İsteğe bağlı (yalnız kullanıcı onaylarsa)

Bunları otomatik yapma; her birini ayrıca sor.

- **claude-youtube veri betikleri** (`youtube/execution/*.py`): YouTube verisini çekmek için
  `pip install google-api-python-client google-auth-oauthlib` ister.
  - Herkese açık veri için `YOUTUBE_API_KEY` ortam değişkenini kullanıcı kendisi tanımlar.
  - Kendi kanalının analitiği için kullanıcı Google Cloud'da **Desktop app** türünde bir OAuth istemcisi
    oluşturur ve indirdiği dosyayı `~/.claude/youtube_client_secrets.json` olarak kaydeder. İlk
    çalıştırmada tarayıcıda salt okunur giriş açılır (`yt-analytics.readonly`, `youtube.readonly`).
    Token `~/.claude/.tmp/youtube_oauth_token.json` dosyasına yazılır.
  - Anahtarı ya da dosya içeriğini sen girme, okuma, yazdırma.
- **yt-dlp**: Bazı betikler transkript için yedek olarak kullanır. Paket yöneticisiyle kurulabilir.
- **3B what-if animasyon skill'leri** (`artemnovitckii/claude-animation-skills`, commit
  `86f70106c9aeae1334184467da5776c533ada3bc`, MIT): `skills/zach-d-films` (SHA256
  `eeda3e4a59e4f8cd5e873465303a84bd04ff8c6c3aef3aa5be16af94feee5744`) ve `skills/zach-3d-films`
  (SHA256 `ea52d0bf0dc3db7720d67d073e8359f42c113f8f201b9b43c918f98f737ea217`).
  - Bunlar three.js tabanlı ayrı bir "kit" ister. Kitin `setup.sh` betiği npm paketleri ve yaklaşık 1 GB
    ses modeli indirir.
  - Belirli bir YouTube kanalının tarzını taklit eder. Özgün içerik üretilmeli: YouTube'un
    "inauthentic content" politikası.
  - Kurmadan önce kullanıcıya bu iki noktayı söyle ve onay al.

## Lisans notları

- Remotion: bireyler ve en fazla 3 kişilik ekipler için ücretsiz; daha büyük kurumsal kullanım
  Remotion Company License ister. `remotion-license` skill'i ayrıntıları gösterir.
- Diğer kaynaklar MIT. Telif bildirimleri kaynak depolardaki LICENSE dosyalarındadır.
