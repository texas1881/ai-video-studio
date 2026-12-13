# Yerel kÃ¼tÃ¼phane

GeÃ§erli katalog [v002/manifest.json](v002/manifest.json). Renk ve FX (`v002/atlas.jpg`) (7 sÃ¼tun), 11 baÅŸlÄ±k (`v002/type.jpg`) (4 sÃ¼tun), 9 geÃ§iÅŸ (`v002/motion.mp4`) (3Ã—3, sÄ±ralama `motion.grid`). `tile` ve `title_tile` sÄ±fÄ±r tabanlÄ±dÄ±r. v001 erken deneme; flaÅŸ ÅŸiddeti ve geÃ§iÅŸler sonradan deÄŸiÅŸti.

`& .\.venv\Scripts\python.exe engine/studio.py catalog "brake"` ile ara. `parameters` alanÄ±nÄ± yeni bir Ã¶neriye al: CC â†’ klip `color`, TXT â†’ `titles[].preset` olarak adÄ±, SFX â†’ `director.sfx`, overlay ve shader â†’ `fx.overlays`, geÃ§iÅŸ ve kamera â†’ gelen klip. `trail` klip `echo` Ã¶zelliÄŸidir. Sabit fotoÄŸraf yalnÄ±z gÃ¶rÃ¼nÃ¼mÃ¼ kanÄ±tlar. `ghost_typography` ve `soft_transparent` karanlÄ±k Ã¶rnekte dÃ¼ÅŸÃ¼k kontrastlÄ±dÄ±r; bilgi veren tek metin olarak kullanma.

Harici Ã¶ÄŸelerin SHA-256 deÄŸeri dosya Ã¼zerinden; yerel parametrelerin deÄŸeri sÄ±ralÄ± JSON Ã¼zerinden alÄ±nÄ±r. `build` uygulanÄ±ÅŸÄ±n kimliÄŸidir. `scripts/asset_manifest.py` her Ã§alÄ±ÅŸmada ayrÄ± sÃ¼rÃ¼m Ã¼retir. FotoÄŸraf Ã¶rneÄŸi `iss/Delta.mkv` gerektirir. `compatibility: review only` LUT'lar otomatik seÃ§im dÄ±ÅŸÄ±ndadÄ±r.

## Kaynak ve atÄ±f

Kaynak yaÅŸam dÃ¶ngÃ¼sÃ¼, kayÄ±t defteri ve yeni paket ekleme adÄ±mlarÄ± [docs/resources.md](../docs/resources.md) iÃ§indedir; bu belge yalnÄ±z katalog iÃ§eriÄŸini ve atÄ±f kayÄ±tlarÄ±nÄ± listeler.

### EditÃ¶r paketi varlÄ±klarÄ± (`packs/`)

`packs/sources.json` kullanÄ±cÄ± indirdiÄŸi `PACK_ALL_Ä°N_ONE` iÃ§inden kullanÄ±m izni doÄŸrulanmÄ±ÅŸ 19 varlÄ±ÄŸÄ±n (8 overlay, 11 SFX) kaydÄ±dÄ±r; baytlar arÅŸivden deÄŸiÅŸmeden `assets/packs/` altÄ±na kopyalandÄ±. Durum `usable-with-credit`: Solo.aeppp Ã¼cretsiz edit paketi, editlerde kullanÄ±m serbest, atÄ±f `@solo.aep`, yeniden daÄŸÄ±tÄ±m hakkÄ± Ã§Ä±karÄ±lmaz. Paketin tam envanteri ve FFX ayrÄ±ÅŸtÄ±rma sonuÃ§larÄ± `downloads/staging/editors/inventory.json`; sayÄ±sal preset dÃ¶nÃ¼ÅŸÃ¼mleri `engine/packs.py adapt()` kayÄ±tlarÄ±dÄ±r. Lambo proje medyasÄ± (ÅŸarkÄ± + klipler) haklarÄ± doÄŸrulanmadÄ±ÄŸÄ± iÃ§in `blocked` ve hiÃ§bir teslimde kullanÄ±lmadÄ±.

### Yol gÃ¶rÃ¼ntÃ¼leri (`vice/`)

`vice/sources.json` 12 Mixkit klipsinin (URL, `Mixkit Stock Video Free License`, `https://mixkit.co/license/#videoFree`, SHA-256) kaydÄ±dÄ±r. YalnÄ±z `data-license="videoFree"` iÅŸaretli, Ã¼cretsiz 1080p indirilen sÃ¼rÃ¼mler alÄ±ndÄ±; Mixkit Restricted License iÃ§eren Miami Ã§ekimleri kullanÄ±lmadÄ±.

Image courtesy of the Earth Science and Remote Sensing Unit, NASA Johnson Space Center. https://eol.jsc.nasa.gov/ â€” ISS061-E, hÄ±zlandÄ±rÄ±lmÄ±ÅŸ, dikey kÄ±rpÄ±lmÄ±ÅŸ ve renklendirilmiÅŸ teknik Ã¶rnekler. [KullanÄ±m](https://eol.jsc.nasa.gov/FAQ/). `iss/*.json` dosyalarÄ± kaynak fotoÄŸraflarÄ±n kimliklerini ve hash'lerini tutar. `orbit/sources.json` iÃ§indeki MP4'ler yalnÄ±z araÅŸtÄ±rma iÃ§indir. Fupi â€“ [Elevate](https://opengameart.org/content/elevate-instrument-tracks), CC0.

LUTs by [slaycamera.com](https://github.com/slaycamera/luts) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), applied at 40% in the atlas. Clipabay ve DAEDAL LUT'larÄ± CC0; kaynaklar `looks/sources.json`. Wyzowl sfx-kit CC0: `assets/sfx/LICENSE`, `sounds.json`. Font lisanslarÄ± her font dizininde. [UzmanlÄ±k metinlerinin lisanslarÄ±](references/README.md).
