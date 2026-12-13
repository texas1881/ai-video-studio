# Yerel kütüphane

Geçerli katalog `v002/manifest.json` (yerel). Renk ve FX (`v002/atlas.jpg`) (7 sütun), 11 başlık (`v002/type.jpg`) (4 sütun), 9 geçiş (`v002/motion.mp4`) (3×3, sıralama `motion.grid`). `tile` ve `title_tile` sıfır tabanlıdır. v001 erken deneme; flaş şiddeti ve geçişler sonradan değişti.

`& .\.venv\Scripts\python.exe engine/studio.py catalog "brake"` ile ara. `parameters` alanını yeni bir öneriye al: CC → klip `color`, TXT → `titles[].preset` olarak adı, SFX → `director.sfx`, overlay ve shader → `fx.overlays`, geçiş ve kamera → gelen klip. `trail` klip `echo` özelliğidir. Sabit fotoğraf yalnız görünümü kanıtlar. `ghost_typography` ve `soft_transparent` karanlık örnekte düşük kontrastlıdır; bilgi veren tek metin olarak kullanma.

Harici öğelerin SHA-256 değeri dosya üzerinden; yerel parametrelerin değeri sıralı JSON üzerinden alınır. `build` uygulanışın kimliğidir. `scripts/asset_manifest.py` her çalışmada ayrı sürüm üretir. Fotoğraf örneği `iss/Delta.mkv` gerektirir. `compatibility: review only` LUT'lar otomatik seçim dışındadır.

## Kaynak ve atıf

Kaynak yaşam döngüsü, kayıt defteri ve yeni paket ekleme adımları [docs/resources.md](../docs/resources.md) içindedir; bu belge yalnız katalog içeriğini ve atıf kayıtlarını listeler.

### Editör paketi varlıkları (`packs/`)

`packs/sources.json` kullanıcı indirdiği `PACK_ALL_İN_ONE` içinden kullanım izni doğrulanmış 19 varlığın (8 overlay, 11 SFX) kaydıdır; baytlar arşivden değişmeden `assets/packs/` altına kopyalandı. Durum `usable-with-credit`: Solo.aeppp ücretsiz edit paketi, editlerde kullanım serbest, atıf `@solo.aep`, yeniden dağıtım hakkı çıkarılmaz. Paketin tam envanteri ve FFX ayrıştırma sonuçları `downloads/staging/editors/inventory.json`; sayısal preset dönüşümleri `engine/packs.py adapt()` kayıtlarıdır. Lambo proje medyası (şarkı + klipler) hakları doğrulanmadığı için `blocked` ve hiçbir teslimde kullanılmadı.

### Yol görüntüleri (`vice/`)

`vice/sources.json` 12 Mixkit klipsinin (URL, `Mixkit Stock Video Free License`, `https://mixkit.co/license/#videoFree`, SHA-256) kaydıdır. Yalnız `data-license="videoFree"` işaretli, ücretsiz 1080p indirilen sürümler alındı; Mixkit Restricted License içeren Miami çekimleri kullanılmadı.

Image courtesy of the Earth Science and Remote Sensing Unit, NASA Johnson Space Center. https://eol.jsc.nasa.gov/ — ISS061-E, hızlandırılmış, dikey kırpılmış ve renklendirilmiş teknik örnekler. [Kullanım](https://eol.jsc.nasa.gov/FAQ/). `iss/*.json` dosyaları kaynak fotoğrafların kimliklerini ve hash'lerini tutar. `orbit/sources.json` içindeki MP4'ler yalnız araştırma içindir. Fupi – [Elevate](https://opengameart.org/content/elevate-instrument-tracks), CC0.

LUTs by [slaycamera.com](https://github.com/slaycamera/luts) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), applied at 40% in the atlas. Clipabay ve DAEDAL LUT'ları CC0; kaynaklar `looks/sources.json`. Wyzowl sfx-kit CC0: `assets/sfx/LICENSE`, `sounds.json`. Font lisansları her font dizininde. Uzmanlık metinlerinin lisansları: `references/README.md` (yerel).
