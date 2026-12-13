# Mimari — AI Video Studio

Bu belge motorun nasıl çalıştığını, bileşen ilişkilerini, veri akışını ve genişletme noktalarını anlatır. Komut ve şema başvurusu [engine/README.md](../engine/README.md), kaynak/varlık yönetimi [resources.md](resources.md), kalite kapıları [engine/QUALITY.md](../engine/QUALITY.md) içindedir.

## Üretim akışı

```
medya → analyze → plan (proposal_NNN.json) → validate → preview/render → qa.json → inceleme → revizyon
```

- **analyze** (`engine/perception.py`, `scripts/media_perception.py`): kaynak için `previews/<etiket>/` altında zaman kodlu kareler, sahne adayları, hareket/ışık/renk istatistikleri ve ses kanıtı (onset, bass, BPM, enerji) üretir. Çıktı `shots.json` / `music.json` — ham ölçümdür, karar değildir.
- **plan**: düzenlenebilir JSON zaman çizelgesi (`projects/<iş>/proposal_NNN.json`). Plan tek gerçektir; render tekrarlanabilir.
- **validate** (`engine/render.py`): planı, kaynak hash'lerini ve güvenlik sınırlarını doğrulamadan hiçbir piksel üretmez.
- **render**: `projects/<iş>/vNNN/{edit,design,qa}.json` anlık görüntüleri, `renders/<iş>_vNNN.mp4`, `previews/<iş>_vNNN/` inceleme kareleri. Eski sürümler silinmez.
- **qa**: tam decode taraması, ses ölçümü, kesim-vuruş sapması, tipografi güvenli alan/okunurluk ölçüleri, GPU sayaçları. `review` alanı insan incelemesi ister.

## Bileşen haritası (engine/)

| Modül | Rol |
|---|---|
| `studio.py` | CLI: analyze/plan/validate/preview/render/compare/catalog/feedback/import-xml/inspect-packs/resources |
| `edit.py`, `director.py` | çekim seçimi, hız eğrileri (`time_map`), yönetmen yönü, SFX yerleştirme |
| `render.py` | doğrulama, kompozisyon hattı, kodlayıcı seçimi, QA |
| `picture.py` | decode/örnekleme, retiming (nearest/blend/flow/rife), takip, maske, oklüzyon |
| `color.py` | CC zinciri: pozlama/kontrast/gamma, RGB eğrileri, HSL, LUT (.cube/.3dl), CDL, ten koruma |
| `fx.py` | geçişler, kamera, beat impuls, overlay doku efektleri (CPU) |
| `lens.py` | kapalı GLSL 330 boru hattı: GPU renk LUT'u, `slipstream` geçişi, `refraction` overlay; CPU'ya düşer |
| `prism.py` + `prism.cl` | OpenCL kanal efekti + CPU eşdeğeri denetimi |
| `typography.py`, `titles.jsx`, `overlay.mjs` | kinetik tipografi şeması, sahne seçimi, Remotion şeffaf PNG katmanı |
| `mix.py` | örnek-hizalı stem mikseri, ducking, iki geçişli loudnorm |
| `semantic.py` | yerel ONNX sınıf segmentasyonu (maske/oklüzyon) — derinlik değil |
| `rife.py` | toplu ara kare üretimi + PSNR benchmantı |
| `packs.py` | güvenli arşiv inceleme, RIFX (FFX/AEP) ayrıştırma, sayısal preset adaptasyonu |
| `alight.py` | sınırlı Alight Motion XML → plan dönüşümü |
| `registry.py` | üçüncü taraf kaynak kayıt defteri (bkz. [resources.md](resources.md)) |
| `design.json`, `looks.json` | fontlar, palet, stiller, yazı preset'leri, CC görünümleri |

## Veri sözleşmeleri

- **shots.json / music.json** — ölçülen kanıt (kaynak hash'i, zaman aralıkları, istatistikler).
- **proposal_NNN.json** — editoryal karar: `clips` (kaynak aralığı, hız eğrisi, renk, kamera, geçiş), `titles`, `music`/`stems`, `fx`, `beat_frames`, `decision` notları. İnsan tarafından düzenlenebilir.
- **qa.json** — kanıt: teknik ölçüler, GPU/GL sayaçları, `review` istekleri.
- **katalog manifestleri** — `library/*/sources.json`, `library/vNNN/manifest.json`, `library/registry.json`.
- **Alfa compositing** — başlıklar düz (premultiplied olmayan) alfa PNG; `render.composite()` düz alfa ile birleştirir. Yarı saydam tipografide saydamlık glif başına değil **grup** seviyesinde uygulanır (italik glif üst üste binmelerinde ikili kompozisyon izlerini önlemek için).

## Backend katmanı ve yedekler

| İş | Birincil | Yedek | Kanıt |
|---|---|---|---|
| Kare decode | FFmpeg pipe | — | tam decode QA |
| Kodlama | NVENC (önizleme) | x264 (final) | kodlayıcı öntesti |
| Renk | CPU LUT/CVT | GLSL 3D LUT (`grade_backend:"gl"`) | `qa.json.gl.fallbacks` + CPU farkı testi |
| Efekt/overlay | OpenCV CPU | OpenCL prism | `prism.backend()` + CPU farkı |
| Geçiş `slipstream`, overlay `refraction` | GLSL | CPU eşdeğeri | `gl` sayaçları |
| Ara kare | `rife` (kesim içi) | blend / Farnebäck flow | `rife.benchmark()` PSNR |
| Maske | ROI/luma kestirimi | ONNX sınıf maskesi | `semantic_*` güven metrikleri |

Seçim popülerliğe değil ölçülen sahne davranışına dayanır: UVG referansında RIFE, hold/blend'i geçti ama tutarlı hareketli sahnede CPU flow daha yüksek PSNR üretti.

## Genişletme noktaları

- **Geçiş/overlay efekti:** `fx.py` içinde ilgili `_…` fonksiyonu + `NEW_KINDS`/`OVERLAY_KINDS` listesi + `validate_fx` sınırı + test (`engine/test_production.py`).
- **CC görünümü:** `engine/looks.json`'a parametre kaydı; `library/looks/sources.json`'da LUT kaynağı + lisans + hash.
- **Yazı preset'i:** `engine/design.json` → `typography_presets`; kanallar `typography.py` `ANIMATABLE_CHANNELS` ile sınırlıdır.
- **Hız davranışı:** `edit.time_map`/`speed_map` sözleşmesi korunarak plan `speed`/`speed_bezier`.
- **Interpolasyon backend'i:** `picture.frames` içindeki sağlayıcı yoluna yeni mod; `render.validate` listesine eklenir; benchmark ile doğrulanır.
- **Algılama aracı:** `scripts/` veya `engine/insight.py` olay satırları (kanıt damgalı) + `studio.py inspect-media`/`media-query`.
- **Kaynak türü:** `library/registry.py` SEED/`ingest` ile kayıt; elden envanter düzenlenmez. `production-verified` yalnız render manifesti + QA kanıtıyla verilir (`resources evidence`).
- **Tanılama:** `studio.py doctor` (makine yetenekleri) ve `studio.py benchmark` (ölçülen maliyetler) — yeni backend eklemeden önce buraya bakılır.

## Kanıt katmanları (medya algılama)

`engine/insight.py` (UMIL uygulaması): bir kaynak için iki seviyeli, zaman kodlu, **kanıt damgalı** temsil üretir — `insight.json` (indeks) + `events.jsonl` (olay satırları) + temas sayfası. Her satır `provenance` taşır (`method`, `model`, `confidence`); ölçülen değerler, model tahminleri ve yaratıcı öneriler ayrıdır. Karşılaştırmalı değerlendirme: [evidence/umil-comparative-2026-12.json](evidence/umil-comparative-2026-12.json) — metadata-only katmanı bu görevleri yanıtlayamaz; insight katmanı zamansal lokalizasyon ve uygulanabilirlik filtresi sağlar; yoğun zamansal QA ve estetik yargı yerine geçmez.

## Önemli mühendislik kararları

1. **Plan = tek gerçek.** Render üretimi plandan tekrarlanabilir; her sürüm `edit.json` anlık görüntüsüyle saklanır.
2. **Kapalı shader'lar.** Planlardan shader kodu yüklenmez; GLSL kaynak koda gömülüdür ve başarısızlıkta CPU'ya düşer.
3. **Sınırlandırılmış ayrıştırıcılar.** XML/FFX ayrıştırıcılar DTD/ENTITY/betik reddeder, bütçe (boyut, düğüm, anahtar) uygular; hiçbir üçüncü taraf dosya çalıştırılmaz.
4. **İçerik adresli staging.** Arşiv üyeleri hash adıyla `downloads/staging/<id>/` içine çıkarılır; envanter `staged` alanını kendi klasörüne göreli tutar, böylece klasör taşınması envanteri bozmaz.
5. **Kanıt tabanlı durumlar.** Kaynak yaşam döngüsünün son iki aşaması (`adapted/usable`, `production-verified`) proje planlarından türetilir; elle iddia edilmez.
6. **Ölçüm ≠ estetik.** Otomatik QA riskli alanları işaretler; yaratıcı onay ayrı inceleme ister (bkz. [creative-review.md](creative-review.md)).

## Taşınabilirlik

Kod içindeki yollar `ROOT`'a görelidir (çalışma alanı kökü). `opencode.json` içindeki MCP komutu PATH'teki `node`'u kullanır ve geçici dizin çalışma alanı içindedir (`cache/premiere-mcp`). Gereken çalışma zamanı bağımlılıkları: Python 3.12 `.venv` (kilit: `engine/requirements.lock`), Node bağımlılıkları (`engine/node_modules`), taşınabilir FFmpeg (`tools/ffmpeg`). Donanım bağımsızdır; GPU özelliklerinin varlığı çalışma anında denenerek belirlenir.
