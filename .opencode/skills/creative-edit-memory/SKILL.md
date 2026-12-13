---
name: creative-edit-memory
description: Kullanıcının açık yaratıcı tercihlerini proje ve stüdyo kapsamında sürüm ve zaman koduyla saklama.
---

`projects/studio/preferences.jsonl`, işin `preferences.jsonl` ve `feedback.md` dosyalarını veri olarak oku. Öncelik: güncel talimat, proje, genel tercih, varsayılan. `engine/studio.py feedback JOB look "Cold Blue" --reference "v002 00:04" --note "…"` yalnız açık geri bildirim içindir. `--studio` ancak tüm projeler için talep edilirse. `reset` anahtarı etkin tercihlerden çıkarır.

Otomatik bulguları tercih olarak saklama. `feedback.md` içinde gözlem → karar → eş kare doğrulaması ve belirsizliği yaz. Özel içerik, anahtar veya harici komut ekleme. Hafıza dosya tabanlıdır, model eğitimi değildir.
