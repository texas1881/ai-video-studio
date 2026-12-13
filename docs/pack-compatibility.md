# PACK_ALL_İN_ONE — teknik uyumluluk haritası

Bu belge, `vendor/collections/PACK_ALL_İN_ONE` envanterindeki **kapalı eklenti zincirlerini** (envanterde `unsupported`) teknik olarak nereye denk geldiğini gösterir. Amaç: presetleri kopyalamak değil, herkese açık görsel tekniklerin özgün ve parametrik karşılıklarını sunmak. Eklenti algoritmaları, ticari preset değerleri ve dosya durumları kopyalanmaz; lisans aşımı yapılmaz. Envanter: `downloads/staging/editors/inventory.json` (yerel). İlke ve süreç: [resources.md](resources.md).

## Efekt ailesi eşlemesi

| Paketteki teknik (örnek adlar) | Motor karşılığı | Durum / kayıp |
|---|---|---|
| Sapphire `S_BlurMoCurves` shake/preshake (Cazully X/Y, modernnat x/y) | `camera.shake` + `motion_samples`/`shutter` (kayıtlı sayısal değerler `adapted` satırlarda: `mn_recoil_x/y`) | **adapted** — gürültü/evrim bileşeni yok |
| `Twixtor` / `Velocity No Twixtor` / `Timewarp` | `speed_bezier` (Cazully eğrisi 30-100-20 adapted) + `interpolation: rife/flow` | **adapted** — AE motion estimation kopyalanmadı |
| Deep Glow / `Glo2` / Fast Film Glow | `neon` (harf alfa maskesine bağlı glow), `bloom`, `halation` | **adapted** (metin) / parametrik (görüntü) |
| Magic Bullet Looks, `MB LookSuite3` | `engine/color.py` zinciri + normalize LUT (`library/looks`) | **reference-only** — Looks iç ayarları okunamaz |
| `S_FilmDamage` / Film Grain / dust | `film_grain`, `dust`, `vhs` overlay | özgün karşılık |
| BCC lens blur / radial blur | `zoom_blur`, `directional`, `blur_morph` geçişi | özgün karşılık |
| `Twitch` / Glitchify / One Frame Glitch | `glitch_lines`, `glitch` geçişi, `impacts` | özgün karşılık |
| Halftone / Omino Squares | `halftone` (parametrik hücre) | özgün karşılık |
| `S_MathOps` / renk matematiği | `color.rgb` eğrileri, `select` (HSL), `gradient` | kısmi |
| `ADBE Timewarp`, `ADBE CurvesCustom`, `ADBE Brightness & Contrast 2`, `ADBE Vibrance`, `ADBE Exposure2` | doğrudan `color` alanları (exposure/contrast/vibrance/saturation/rgb) | **adapted/adapt edilebilir** — RIFX'ten sayısal okunur |
| `ADBE Drop Shadow` (metin) | `shade_passes` + `shadow3d` (lc_light adapted) | **adapted** |
| `ADBE Text Animator` seçici/opacity | `selector_windows`, `units` kanalları (lc_selector adapted) | **adapted** — çok adımlı selector'lar yaklaşık |
| Swipes / panning / warp geçişleri | `left/right/up/down`, `whip`, `mask_reveal`, `zoom_punch`, `slipstream` | özgün karşılık |
| Minimax, `BCC3Unsharp`, `FC NITRATE`, `CSSnowfall`, `Mettle SkyBox`, `Videocopilot Twitch`, `DGE Instant 4K` | karşılık yok | **unsupported** — kapalı/özgün algoritma; yeniden üretim yerine yeni özgün efekt geliştirilebilir |
| Hotspots / optical flares / lensblur in-out | `light_leak`, `halation`, `bloom`, `edge_glow` | kısmi |
| `S_Flicker` | `pump`/`flash` impulsları (flaş güvenlik sınırıyla) | kısıtlı — fotosensitivite kapıları geçerli |

## Kullanım kuralları

1. `adapted` satırlar `engine/packs.py adapt()` çıktılarıdır; `loss` alanları kopyalanmayan davranışları listeler. Render kanıtı `resources evidence pack-all-in-one` ile görülür.
2. Bir zincir birden çok kapalı eklenti kullanıyorsa (ör. Dark Mist: Looks + Sapphire FilmDamage + MathOps) yalnız okunabilen parametreler alınır; geri kalan için tabloda **özgün karşılık** önerilir ve sonuç ayrı render'la doğrulanır.
3. Aynı aileden yüzlerce varyant üretmek yerine parametre aralığı verilir (titreşim genliği/frekans/damping vb.). Kalite tek başına katalog sayısıyla ölçülmez.
4. Yeni paket eklendiğinde bu tablo değil, `resources ingest` kaydı güncellenir; eşleme ihtiyaçları envanter `loss` alanlarından okunur.
