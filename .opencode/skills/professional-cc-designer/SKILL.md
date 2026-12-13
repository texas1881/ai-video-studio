---
name: professional-cc-designer
description: SDR plan eşlemesi, renk düzeltme, LUT/ASC CDL, seçici renk, ten koruması ve clipping kontrolü.
---

- `shots.json.stream` üzerinden transfer, aralık ve primaries değerlerini ayır. Bilinmeyen profili Log varsayma. HDR için önce doğrulanmış SDR dönüşümü gerekir.
- Aynı sahneden nötr, gölge, parlak ve ten içeren kareleri seç. Önce `grade:0` ile `color` altındaki exposure, contrast, gamma ve highlight_recovery ayarlarını eşle. Ardından `engine/looks.json` içinden çekime uyan görünümü kopyala. LUT profilini ve `lut_sha256` değerini doğrula.
- `shadow_tint`/`highlight_tint` BGR; `.cube` satırları RGB. Neon veya ten varsa düşük `mix` ile başla, `skin_protection` maskesini kontrol et. Tek planı hem global hem klip katmanında iki kez derecelendirme.
- Önce/sonra aynı karede kanal yığılmalarını, siyah noktayı, sıcak ışığı ve kesmedeki parlaklık farkını incele. Geceyi gündüz referansına zorlamadan `decision` kaydet.

Yöntem kaynakları: Qiyas grade-critic, Vidmoat colourist; `library/references/README.md`.
