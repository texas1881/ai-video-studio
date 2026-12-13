# Teslim eşiği

Otomatik testten geçen çıktı önce inceleme kopyasıdır. Her iş için sürüm, zaman kodu, bulgu ve karar kaydet. Aşağıdaki kapılar **teknik** doğrulamadır; anlatı, ritim anlamı ve görsel dil yargısı [docs/creative-review.md](../docs/creative-review.md) incelemesindedir.

| Alan | Kabul ölçütü |
|---|---|
| Ritim | Hedef vurgular için ölçülen sapma en fazla bir çıktı karesi. Bilinçli önden girişler ve gecikmeler not edilir. Tempo tahmini tek başına kanıt değildir. |
| Hareket | Ramp başlangıcı, yavaş nokta ve toparlanma ±2 kare incelenir. Jant, yüz, yazı, HUD, yakın kenarlarda çift görüntü ve esneme yok. Takip kaybı varsa maske yeniden konumlandırılır. |
| Renk | Planlar arasında istemsiz sıcaklık veya pozlama sıçraması yok. Neon kanalları düzleşmiyor, gölgede doku korunuyor, uç kanal kırpılması sınırlı. HDR için ayrı dönüşüm doğrulanmadan SDR master üretilmez. |
| Tipografi | Türkçe glifler, taşma, katman sınırı/glow izi ve telefon boyutunda okunurluk kontrol edilir. Yatayda kenarlardan en az %5, dikeyde %10 ve platform butonlarından pay. Okuma için yaklaşık `max(1.5, kelime × 0.35 + 0.5)` saniye. |
| Ses | Çevrim içi varsayılan −14 ±1 LUFS, true peak ≤ −1.5 dBTP. Sesli teslimde sessizlik, patlama, clipping, geçiş kopması ve diyalog anlaşılabilirliği ayrıca incelenir. |
| Teknik | Düzenleme tanımındaki FPS, kare sayısı, çözünürlük, süre ve akışlar doğrulanır. Tam decode, beklenmeyen siyah/donmuş kareler ve `qa.json.review` incelenir. SHA-256 dosya kimliği olup estetik kanıt değildir. |

## Otomatik tipografi QA (`qa.json.typography`)

Her başlık için nesnel ölçütler hesaplanır; bunlar algısal hüküm değildir, yalnız riskli başlıkları insan incelemesine yönlendirir:

- **Okunabilirlik:** WCAG kontrast oranı (`contrast_ratio`) ve opaklık düzeltilmiş etkin kontrast. Büyük metin için taban 3.0. `scrim` yoksa ve boyut küçükse "verify against busy backgrounds" notu düşer.
- **Ölçülen mi tahmin mi:** `scrim` motor tarafından boyandığı için yazının arkasındaki renk **bilinir**, kontrast bir ölçümdür. `scrim` yoksa arkadaki renk yalnız karenin ortalama ışığından türetilir; `contrast_is_estimate: true` işaretlenir ve oran bir **tarama tahmini**dir, karenin okunması değildir. `painted` alanı hangi rengin (aktif kelime accent'i, outline, gradient, dolgu) gerçekten boyandığını bildirir — `words` varken JSX `fill.mode`'u atlayabildiğinden bu ayrım gerekir.
- **Renk uyumu:** Dolgu/outline renklerinin sahne `accent`/`light`/`shadow` renklerine RGB uzaklığı; `scene_family` (aynı aile) veya `deliberate_contrast` (bilinçli zıtlık) ayrımı.
- **Eğri pürüzsüzlüğü:** `curve_smoothness` bir eğrinin örnek adımlarını normalize eder ve **tepe adımın kendi komşularıyla** (önceki/sonraki, büyüğü) karşılaştırır. Gerçek bir sıçrama (değer kesikliği) komşularından kat kat büyüktür; sürekli bir ease-out rampası komşularıyla aynı mertebededir. Eşik: `jump_ratio >= 4.0` **ve** `max_step > 0.12`. Yalnız sayısal süreklilik ölçülür, hareketin güzel olduğu hükmedilmez.
- **Ağırlık:** `ok` yalnızca objective sorunda (ölçülen kontrast tabanı altı, başlığın kendi şeffaflığının tabanı aşan kontrastı düşürmesi, gerçek eğri kesikliği) düşer. **Tahmini arka plan üzerindeki** bir eksiklik `ok`'u düşürmez; o yalnız "verify on scene" ister çünkü metric hiçbir zaman o kareyi örneklememiştir. `contrast` tabanı geçip `effective` geçemiyorsa sorumlu başlığın kendisidir (not bunu açıkça yazar). Bilgilendirici notlar (şeffaf dolgu, hızlı ama sürekli segment) kayda geçer ama onayı bloke etmez. `review` alanı şiddetleri ayrı mesajlarla iletir: `Review typography readability` (hata) ve `Verify typography on scene: <preset...>` (sahne doğrulaması).
- **Sınır:** Sayısal geçiş, okunurluk veya uyumun izleyici tarafından beğenildiğini kanıtlamaz. `review` boş olsa bile estetik onay ayrıca gereklidir; kısa sahne testlerinde gerçek kareler incelenir. Occlusion `TemporalMatte` derinlik tahmini değildir; parlaklık/ROI tabanlı öndekatman maskesidir.

Geri bildirim: `vNNN · zaman aralığı · gözlem · gerekçe · değiştirilen parametre · yeni sürüm · karşılaştırma · kullanıcı kararı`. Yeterli kanıt yoksa “inceleme gerekli” olarak bırak.

## Yaratıcı kalite

Bu belge yalnız teknik doğrulama içindir; yaratıcı inceleme yöntemi, ölçütler ve geri bildirim formatı [docs/creative-review.md](../docs/creative-review.md) içindedir. Otomatik QA riskli alanları işaretler; `review` boş olsa bile estetik onay ayrıca gereklidir.

## Üretim ölçümleri

- `overlay_core_contrast` kompozit öncesi ve sonrası aynı pikselde, alfa ≥210 olan bölgelerin yaklaşık 5 Hz örnekleridir. Yüzde 10 ve medyan değerleri birlikte yorumla. Katmanlar birleşiktir; scrim, gölge ve harfler birbirinden ayrılmaz. `unsafe_title_frames` dikeyde alfa >72 için x:[%10,%89], y:[%10,%80] denetimidir; glow ve yumuşak gölge de sınıra dahildir, başlık metriği buna göre küçültülür.
- `picture` her decode edilmiş kareyi 96×160 örnekleyerek siyah, tam kopya ve uç kanal oranlarını tarar. `flash_screen` klip ortalamasının hızlı yukarı geçişlerini sayar; bölgesel parıltı, kırmızı flaş veya sertifikalı Harding testi değildir. Kritik karelerde `compare` çıktısındaki tam çözünürlük istatistiklerini de denetle.
- `cut_beat_offsets` en yakın aday vuruşa farkı gösterir. Onset, bass ve müzik cümlesini ayrıca kontrol et. `sfx_sync` dosyanın nominal temas zamanını kullanır. `flow_fallbacks` alt örnek sayısıdır; kaybı doğrudan kare sayısı sanma.
- `gl` (engine/lens.py): GLSL boru hattının `renderer`, kare/saniye sayaçları ve `fallbacks` sayısı. Sıfır düşüş, GL çıktısının CPU ile ölçüldüğünü gösterir; estetik kanıt değildir. `grade` modu CPU renk zincirine göre ortalama kod farkı ile doğrulanır (test: `test_backends.LensShader`).
- `tracking` içindeki `semantic_*` alanları gerçek sınıf segmentasyonu (tools/deeplab ONNX) güvenir; `semantic_is_depth_estimation:false` kalıcıdır. `rife` alanı kaynak aralığına üretilen ara kare sayısını ve süresini taşır; kalite kanıtı `rife.benchmark()` PSNR karşılaştırmasıdır (gerçek 120 FPS referansta gizlenmiş kareler, hold/blend/flow ile eşzamanlı ölçüm).
- Paket envanteri durumları: `adapted` (sayısal dönüşüm uygulandı ve render'da kullanıldı), `usable-with-credit`, `reference-only`, `blocked`, `unsupported`. Katalog kaydı tek başına entegrasyon kanıtı değildir; `adapted` kayıtların karşılığı en az bir render'da doğrulanır.
