---
name: edit-craft-rules
description: Kurgu zanaat kuralları — motif taşıma, match cut, aksiyon vuruşu zamanlaması, loop dikişi, velocity ritmi ve telefon boyutunda inceleme. Kaynak: Astra Edits Kit (kullanıcı sağladı, referans) + stüdyo üretim kayıtları.
---

# Edit Craft Rules

Bu kurallar motor bağımsızdır; her projede sahne amacına göre yorumlanır. Kaynak: `vendor/collections/astra-edits-kit` (Mau Baron) craft notları — kod kopyalanmadı, ilkeler uyarlandı; stüdyonun ROSES/VICE/ORBIT üretimlerinde doğrulandı.

## Motif ve yapı

- **Tek motif seç, ölçek değiştirsin.** Açılışta izleyicinin nereye bakacağı yarım saniyede belli olsun. Kapanışta motife dön; loop isteniyorsa son kare ilk kareye görsel olarak bağlanmalı (ROSES: bokeh açılış/kapanış, araba "geliyor/ayrılıyor").
- **Reveal (en geniş/kontrastlı plan) drop'a veya sona saklanır.** Açılışta bütün gücü harcama.

## Match cut

- Kesimde çıkan ve giren özne merkezlerini ekran uzayında karşılaştır. **Kare genişliğinin %3'ünden büyük kayma** yüz/mücevher gibi detayda hemen fark edilir.
- Dönen kamerada bir kareyi sabit referans tut; yeni özneye okumak için zaman ver, başlangıç zoomunu yavaşça bırak.

## Aksiyon vuruşu zamanlaması

- Hızlı vuruş: **3–5 kare hızlanma, 2–4 kare nerede durma, ardından yavaş salınım.** Hareket yönünde blur; tutulan karede göz/yazı keskin kalsın.
- Hareket eğrilerinde zoom **logaritmik** interpolasyonla akar (lineer değil). Kamera hareketi duruş boyunca devam edebilir.
- Kesimlerde çıkan ve giren hızları eşleştir; göz noktasını kaçırma.

## Velocity ritmi (ölçüyle)

- Hız eğrisini müzik vuruşlarına bağla; sürekli vuruşa kesmek yerine **flash + hold** dengesi kullan (18-19 karelik flaşlar + 74 karelik tutuşlar vb.).
- Flaş/güvenlik: hızlı parlaklık değişimlerini render QA'nın yoğun taramasıyla ölç; örneklenmiş kare incelemesi alt-saniyeli flaşları göstermez (ROSES/VICE ölçümleri).

## Teslim kontrolü

- Önizlemeyi telefon boyutunda, önce sessiz sonra sesli izle. Küçük detay, yazı, en hızlı hareket odak noktası, siyah kareler ve son-ilk dikiş.
- ffprobe ile süre/akışları doğrula; önceki dışa aktarımı koru. Kaynak haklarını teslim notuna yaz.
