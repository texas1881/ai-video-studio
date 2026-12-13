---
name: fan-edit-typography
description: Fan edit, söz veya vurgu başlığında karakter/kelime hareketi, kinetik tipografi ve mobil okunabilirlik.
---

1. Negatif alanı başlık boyunca izle. İlk/son görünür kare ve tam opak bekleme süresi için okuma bütçesi ayır. `anchor_center:true` ortalar; `curves.x/y` mutlak konum değil ofsettir.
2. `engine/design.json` içinden çekimin hareketine göre bir preset seç. `words` varsa `units` anahtarları kelime, yoksa karakter sırasıdır. Örnek: `"units":{"0":{"y":[[0,0.35,"ease_out"],[0.18,0,"linear"]],"wave":0.03}}`. Otomatik harf girişini devre dışı bırakmak için `stagger:false`.
3. Müzik gridini konuşma zamanlaması yerine kullanma. Başlık hareketi okuma sırasında sakinleşmeli. Türkçe harfleri, üst/alt işaretleri ve arayüz payını telefon boyutunda kontrol et. Büyük yazıda 3:1, küçükte 4.5:1 kontrastı hedefle; tahmini fonu kareden doğrula.
4. `unsafe_title_frames` ve `typography` notlarını aç. Konu yazıyı örtüyorsa önce konumu değiştir; gerekiyorsa `subject-compositing`.

Uyarlama: Vidmoat accessibility-lead, `library/references/README.md`.
