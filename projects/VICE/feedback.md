# VICE Â· editÃ¶r gÃ¶zlemleri

Bu notlar kullanÄ±cÄ± tercihi deÄŸildir.

## v001 Ã¶nizleme (540Ã—960) â†’ v002 final dÃ¼zeltmeleri

- `previews/VICE_v001/inspect_1.png`: CHALLENGE baÅŸlÄ±ÄŸÄ± far patlamasÄ± Ã¼zerinde (f6â€“36) ve duvar Ã¼stÃ¼nde (f54â€“84) dÃ¼ÅŸÃ¼k birleÅŸik kontrast bÄ±rakÄ±yordu (p10 1,02â€“3,95). GerekÃ§e: yarÄ± saydam aÃ§Ä±k gradyan + aÃ§Ä±k pembe kontur, gri beton ve parlak far Ã¼zerinde ayrÄ±ÅŸmÄ±yor. Ã‡Ã¶zÃ¼m: kontur koyu mor `#2A1440` 1,8 px, dolgu saydamlÄ±ÄŸÄ± 0,72â†’0,80, gÃ¶lge yumuÅŸaklÄ±ÄŸÄ± 300â†’90, far klibinde pozlama âˆ’0,15 EV ve highlight_recovery 0,70.
- GÃ¼venli alan: baÅŸlÄ±klar taÅŸma uyarÄ±sÄ± Ã¼retti (f6â€“89 ve f302â€“376). `CHALLENGE` 0,176â†’0,138, `VICE CITY` 0,115â†’0,098; `width_factor` 0,55/0,60 ile glif + glow geniÅŸliÄŸi %10/%89 sÃ¼tunlarÄ±na giriyor.
- `previews/VICE_v001/inspect_2.png` f378â€“386: Ä±ÅŸÄ±k sÄ±zÄ±ntÄ±sÄ± geÃ§iÅŸi karenin %30'unu 250+ kanalda sÄ±nÄ±yordu. `fx._light_leak` kazancÄ± 210â†’150; sÄ±zÄ±ntÄ± renk katmanÄ± olarak kalÄ±yor, ekranÄ± beyaza boÄŸmuyor.
- f177â€“217 gÃ¶sterge ibresi seÃ§ilen aralÄ±kta dÃ¼ÅŸÃ¼yordu (5,2â€“7,6 sn). 3,6â€“6,0 sn aralÄ±ÄŸÄ±na alÄ±ndÄ±; ibre yÃ¼kselirken kesiliyor.
- Semantik oklÃ¼zyon (DeepLabV3-MobileNet, `car`) f52â€“93'te yazÄ±yÄ± otomobilin arkasÄ±na koydu; iki karede gÃ¼ven 0,37'ye dÃ¼ÅŸtÃ¼ (maske titremesi) â€” gÃ¼Ã§ 0,85â†’0,78 ile yumuÅŸatÄ±ldÄ±. Bu kareler gÃ¶rsel olarak incelendi; derinlik deÄŸil, sÄ±nÄ±f maskesidir.
- 63 gÃ¶vde panosundaki vibrance 0,50â†’0,40 (kÄ±rmÄ±zÄ± kanal baskÄ±sÄ±).

## KullanÄ±lan gerÃ§ek preset verileri

`downloads/staging/editors/inventory.json` iÃ§indeki 8 adapted kaydÄ±n tamamÄ± bu kurguda: `lc_velocity` (f301â€“342 hÄ±z eÄŸrisi 30â€“100â€“20), `lc_release` (f218â€“259 zoom 1,15â†’1,0 + 3Â°), `mn_recoil_x` (f94 giriÅŸi), `mn_recoil_y` (f342 giriÅŸi), `mn_willow` (f52â€“94 renk tabanÄ±), `mn_sulani` (f94â€“135 renk tabanÄ±), `lc_selector` (CHALLENGE giriÅŸ maskesi), `lc_light` (Ã§ift gÃ¶lge + glow). Solo.aeppp paketinden `fire whoosh 2.wav` f383 Ä±ÅŸÄ±k sÄ±zÄ±ntÄ±sÄ± kesiminde (atÄ±f `@solo.aep`).

## v002 final doÄŸrulama

- `previews/VICE_v002/{critical,compare_001}.png|jpg` ve tam Ã§Ã¶zÃ¼nÃ¼rlÃ¼kte `t1_full.png` (f52), `t2_full.png` (f340) incelendi. CHALLENGE yarÄ± saydam gradyan + koyu kontur + derinlik gÃ¶lgesi; VICE CITY yarÄ± saydam beyaz + glow. Ä°kisi de telefon boyutunda okunuyor, gÃ¼venli alan uyarÄ±sÄ± yok (`unsafe_title_frames: []`).
- Kesim-vuruÅŸ sapmasÄ± 11 kesimin tamamÄ±nda 0 kare. SFX plan saati: 3/4 tam isabet, f383 paket whoosh'unda 16 Ã¶rnek (0,33 ms) fark. Ã‡Ã¶zÃ¼lmÃ¼ÅŸ ses âˆ’13,9 LUFS / âˆ’3,1 dBTP. Siyah/tekrarlanan kare yok. Parlak kanal kÄ±rpÄ±lmasÄ± 0,146â†’0,068 (kalan pay Ä±ÅŸÄ±k sÄ±zÄ±ntÄ±sÄ± ve far); bÃ¼yÃ¼k luma sÄ±Ã§ramalarÄ± yalnÄ±z kesim anlarÄ± ve tek Ä±ÅŸÄ±k sÄ±zÄ±ntÄ±sÄ±, tekrarlayan flaÅŸ yok.
- `overlay_core_contrast` p10 hÃ¢lÃ¢ 1,03â€“2,85 aralÄ±ÄŸÄ±nda iÅŸaretleniyor: Ã¶lÃ§Ã¼m opak bÃ¶lgenin yumuÅŸak glow halesini de kapsÄ±yor; gÃ¶rsel incelemede baÅŸlÄ±klar ayrÄ±ÅŸÄ±yor (koyu kontur). Metrik uyarÄ±sÄ± dÃ¼ÅŸmedi, gÃ¶rsel inceleme geÃ§ti â€” ikisi ayrÄ± kaydedildi.
- `previews/VICE_v002/rife_benchmark.json` (UVG Jockey 120 FPS, CC BY-NC, yalnÄ±z Ã¶lÃ§Ã¼m): gizlenmiÅŸ ara kareleri yeniden Ã¼retimde RIFE 23,16/25,61 dB PSNR (30/60 FPS kaynak), blend 21,19/22,65, hold 19,16/20,74. **Engine'in FarnebÃ¤ck flow modu bu tutarlÄ± hareketli dizide daha yÃ¼ksek Ã§Ä±ktÄ±: 28,20/32,93 dB.** SonuÃ§: RIFE basit yÃ¶ntemleri geÃ§iyor ama her sahnede en iyi deÄŸil; kesim iÃ§i yavaÅŸ Ã§ekimde (f135â€“177, f301â€“342) RIFE kullanÄ±ldÄ±, gÃ¶rsel incelemede hayaletleÅŸme/deformasyon gÃ¶rÃ¼lmedi. YÃ¶nlÃ¼ seÃ§imi Ã¶lÃ§erek yap.

## SÄ±nÄ±rlar

- Alight shake2 dÃ¶nÃ¼ÅŸÃ¼mÃ¼ frekansÄ± 65 anahtarlÄ±k Ä±zgaraya kÄ±rpÄ±yor; AE'deki gÃ¼rÃ¼ltÃ¼/evrim bileÅŸenleri kopyalanmÄ±yor. RIFX okumasÄ± yalnÄ±z `ldat`/`cdat` sayÄ±sal kanallarÄ±nÄ± Ã§Ä±karÄ±r; ifade, renk paketleme ve katman baÄŸlantÄ±larÄ± yorumlanmaz.
- RIFE yalnÄ±z kesim iÃ§i enterpolasyon; geÃ§iÅŸlerde kullanÄ±lmadÄ±. Adobe After Effects preset zincirlerinin birebir gÃ¶rsel eÅŸdeÄŸeri hiÃ§bir ÅŸekilde doÄŸrulanmadÄ±; `adapted` kayÄ±tlar sayÄ±sal aktarÄ±mdÄ±r.
- GÃ¶rsel ve sinyal Ã¶lÃ§Ã¼mleri gerÃ§ek cihazda izleme/dinleme testi deÄŸildir. FlaÅŸ sertifikasyonu (Harding) yapÄ±lmadÄ±.

## v005 (final VICE revision)

- Fla? kayna?? v004'te giderilmi?ti (POV farlar? ? t?nel a?z?: 4?2 sal?n?m/sn). v005 ???k s?z?nt?s? kazanc?n? 150?95'e indirdi; k?rp?lm?? highlight **0,225 ? 0,159**.
- Kalan k?rp?lma tek b?lgede: f383?391 ???k s?z?nt?s? ge?i?i ?zeri g?n bat?m? g??? (en k?t? kare 386). Do?al parlak kaynak + kas?tl? s?cak y?kama; temas sayfas? incelemesinde beyazla?ma yok, s?cak reveal olarak okunuyor. E?ik uyar?s? s?r?yor; Harding sertifikas? yok.
- Tipografi kontrast medyan? 1,1 ? 3,4 (okl?zyon .7/s?n?m .8 ile yaz? daha g?r?n?r). Semantik maske 5 d???k g?ven karesi (h?zl? kesim b?lgeleri) ? dan??man not olarak kal?yor.
- S?r?mler: v001?v005 korunuyor. v004 ve v005 plan? `proposal_005.json`'dan t?retildi (motor kazanc? de?i?ikli?i).
