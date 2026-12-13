---
name: subject-compositing
description: Özne arkası yazı, bölgesel renk, ROI takibi ve zamansal maske stabilitesi.
---

Kırpılmış ilk karede dokulu, sabit boyutlu bölgeyi `roi:[x,y,w,h]` olarak normalize et. İzlemeden sonra kamera dönüşümü gerekecekse önce kadrajı sabitle. Tek ROI'yi farklı planlara taşırma.

`mask:subject` veya `background` renk için; başlıkta `occlusion.mode:roi_foreground` veya `combined_subject` kullan. `strength` ve `feather` ile kenarı ayarla. Yarı saydam alan, ince saç ve hızlı dönüşte matı önce açık/koyu zemin üzerinde incele. `held_source_frames` ve düşük güvenli kareleri tek tek aç. Gerekirse yeniden başlat veya yazıyı ayır. ROI ve luma, semantik segmentasyon değildir.
