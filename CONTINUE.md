# CONTINUE.md — ortak çalışma defteri

> Bu dosya **güncel çalışma durumunu** taşır: aktif görev, son değişiklikler, kararlar, doğrulanmış sonuçlar, açık sorular ve bir sonraki oturumun nereden devam edeceği. Kalıcı ilkeler [AGENTS.md](AGENTS.md), mimari [docs/architecture.md](docs/architecture.md), kaynak yönetimi [docs/resources.md](docs/resources.md), yaratıcı inceleme [docs/creative-review.md](docs/creative-review.md), geçmiş [docs/journal/](docs/journal/) içindedir. Bu dosyaya kalıcı tanım veya teknik referans kopyalama; her önemli işte güncelle, eski tamamlanmış maddeleri dergiye taşı.

## Aktif görevler

0. **ROSES editi (TAMAMLANDI — v004 final teslim).** `renders/ROSES_v004.mp4` (28 sn). "Daha iyi klip + ritim" turu: havuz 12→27 Mixkit klipi (lisans kayıtlı; 9 Restricted yalnız kişisel kullanım), 14 planlı flash+hold ritmi, 13/13 kesim ölçülen vuruşta, flaş taraması 4/sn→3/sn (kaynak: zaman atlamalı farlar → sıfır flaşlı bokeh dokusu; pre-break'te flaşlı POV → sakin Mustang), başlık maskelenen araç üstünden koyu zeminli karakter planına taşındı. Sürümler v001–v004 + karşılaştırmalar: `projects/ROSES/feedback.md`, `previews/ROSES_v004/compare_001.jpg`. Kalan danışman not: tünel geçişindeki doğal ışık kırpılması (0,037).

1. **VICE_v003 yaratıcı karşılaştırması ve v004 revizyonu (açık).** v003 render'ı alındı (`renders/VICE_v003.mp4`, 528 kare, 12 kesim-hedef sapması 0, −14,1 LUFS / −3,2 dBTP, güvenli alan temiz). QA uyarıları: **sn⁻¹ 4 luma salınımı (eşik 3)**, kırpılmış highlight 0,223, semantik güven 13 karede <0,5, tipografi sahne doğrulaması. Bekleyen iş: v002↔v003 gerçek kare/tipografi/hareket eğrisi/renk dağılımı/ses zamanlaması karşılaştırması (`projects/VICE/feedback.md`), flaş aralığı + highlight + maske stabilitesi düzeltmesi, v004 üretimi. Plan: `projects/VICE/proposal_004.json` (loop: ilk kare = son kare kaynağı 1,60 sn).
2. **Astra Edits Kit incelemesi (açık).** `vendor/collections/astra-edits-kit` kaydı alındı, içerik analizi/entegrasyon değerlendirmesi yapılmadı.
3. **Adobe entegrasyonu (koşullu beklemede).** `docs/integration-adobe.md`; kullanıcı onaylı sistem müdahalesi gerektirir.

## Son değişiklikler (2026-12-13 oturumu)

- Çalışma alanı organizasyonu: `vendor/collections/` (PACK_ALL_İN_ONE, astra-edits-kit), `vendor/repos/video-editing-skills`, `downloads/staging/{editors,alight,UVG}` taşımaları; `downloads/pack01` hash-doğrulanmış kopya olduğu için silindi; boş `agents/`/`skills/` kaldırıldı; `projects/_imports/` (AEP/XML/plan artıkları).
- `engine/registry.py` + `studio.py resources {status,scan,ingest,verify}`: kaynak yaşam döngüsü takibi; `production-verified` proje planlarından otomatik türetilir. `packs.inspect(source, folder)` genelleştirildi; envanter `staged` alanı artık kendi klasörüne göreli (taşınma envanteri bozmaz).
- `opencode.json`: mutlak kullanıcı yolları kaldırıldı (PATH'teki `node`, göreli `scripts/premiere.mjs`, geçici dizin `cache/premiere-mcp`).
- Belge mimarisi: `docs/{architecture,resources,creative-review,integration-adobe,roadmap}.md` + `docs/journal/2026-12.md`. `engine/README.md` ve `engine/QUALITY.md` tek amaçlı hale getirildi; CONTINUE.md defter formatına dönüştürüldü.
- VICE tipografi kök nedenleri düzeltildi (scrim geometrisi, grup opaklığı, geniş italikte kontur) — doğrulama: izole stiller + temiz plaka kompozitler (`cache/title_probe/`).

## Doğrulanmış sonuçlar

- 37/37 test geçiyor (motor + packs/lens/semantic/rife/alight sözleşmeleri). Taşımalar sonrası iki staged yol hatası kök nedeniyle (konum bağımsız envanter) giderildi.
- `resources status`: 17 grup izli; `resources scan` temiz; `resources verify pack-all-in-one` taşınmış koleksiyon için manifest kaydetti (45 dosya). `inspect-packs` yeni imzayla taşınmış kaynak üzerinde uçtan uca doğrulandı (deneme çıktısı silindi); envanterde 323 üye / 8 adapted ve `adapt()` konum bağımsız `staged` yoluyla çalışıyor.
- `catalog "shake"`, `validate VICE proposal_004` (13 segment/528 kare) ve `validate ORBIT proposal_004` (4 segment/492 kare) çalışıyor. ORBIT_v003 ve VICE_v002 teslim hash'leri `projects/*/vNNN/qa*.json` ile eşleşiyor.

## Bir sonraki oturum için

1. VICE_v003'ü `studio.py compare` + tam çözünürlük kesitlerle incele; flaş salınımı kaynağını (hook mikro-kesim + zoom impuls + refraction) tespit edip v004 planında düzelt.
2. Gerekirse `resources ingest vendor/collections/astra-edits-kit --kind creative-kit` sonrası kit içeriğini (src/, decode.mjs/remix.mjs/render.mjs, SKILL.md) incele ve uygun olanı motora özgü yöntemlerle değerlendir.
3. Yeni paket/model/skill ekleme akışı için `docs/resources.md`'deki adımları kullan; elden envanter düzenleme.

## Notlar

- `cache/title_probe/` geçici teşhis görselleridir; silinebilir.
- Geri dönüş: `backups/pre_reorg_20261213_*.zip` (organizasyon öncesi kod+belge anlık görüntüsü) ve önceki `backups/studio_*`, `pre_challenge_*` arşivleri.
