---
name: velocity-edit-master
description: Aksiyon tepesini müzik vurgusuna oturtan hız rampaları, Bezier, freeze, reverse ve stutter için kullan.
---

- Önce kaynakta zirveyi ve hedef vuruş karesini işaretle. `render.validate` sonucundaki `offset` ve `curve` geçiş paylarını içerir. Zirvenin kaynak aralığındaki oranını eğri üzerinde ara; `reverse` için oranı 1'den çıkar. Hata bir kareyi geçiyorsa giriş/çıkış veya eğriyi düzelt.
- `speed_bezier` örneği: `[[0,1.6,[0.35,0,0.7,1]],[0.55,0.7,[0.2,0,0.8,1]],[1,1.25]]`. Kontroller çıkış segmentine aittir. Hızlar göreli; mutlak oran `diff(curve) × kaynak_süresi × fps`. İkinci `speed` eğrisi bırakma.
- `freeze:[a,b]` yerel karelerde saat durdurur, kalan süre hızlanır. `stutter` 1–12 kare görüntü tutar, sesi kesmez. `echo` 0–0.5; belirgin kenarlarda azalt. Konuşmayı varispeed kanalından ayır.
- Başlangıç, çukur ve çıkışta ±2 kareyi aç. Kaynak yeterliyse `nearest`; eksikse önce daha kısa yavaşlama, gerekirse `optical-flow-specialist`.

Uyarlama: Vidmoat speed-ramps, lisans/atıf `library/references/README.md`.
