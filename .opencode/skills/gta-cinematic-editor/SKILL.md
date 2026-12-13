---
name: gta-cinematic-editor
description: Ham GTA VI, oyun ve otomobil sekanslarında açılış, plan eşlemesi, bakış yönü ve aksiyon sürekliliği.
---

1. Kaynak, seçilen müzik ve başlama talimatını doğrula. `engine/studio.py analyze` çıktısındaki `timeline.jpg` ve iki adayın ilk/son karelerini aç. Menüleri ve yükleme ekranlarını ele.
2. Bir cümleyle beklenti kur. İlk adayın odak noktasını ve ikinci adayda varacağı yeri normalize xy ile kaydet. Hareketi benzer ama konuları kadrajın zıt uçlarında olan planları otomatik eşleme.
3. `plan … --direction cinematic` veya `automotive` önerisinde önce/sonra fazlarını aynı aksiyonun ortasında bağla. Ekran yönü ters dönüyorsa araya nötr detay al. Aksiyonu anlaşılmaz kılıyorsa geçişi kesmeye çevir.
4. `decision` alanına taşıyıcı görüntü ve ses ipucunu yaz. 9:16'da HUD, tekerlek ve bakış boşluğunu üç noktada incele. Sonuç: iki aday, seçim gerekçesi ve doğrulanmış JSON.

Eşleme notu: `library/references/qiyascc/match-cut-finder.txt` (kaynaklar ve lisanslar `library/references/README.md`).
