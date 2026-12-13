# Yörünge · editör gözlemleri

Bu notlar kullanıcı tercihi değildir.

- `ORBIT_TITLE_v001`, 00:00.20–00:03.10: XML metni doğru, ancak ortalı başlık sol kenara bağlı genişlikle gereksiz küçülüyordu. Merkez ankora ayrı genişlik limiti verildi. `ORBIT_v001` kare 21 ve 62'de Ö ile Ü işaretleri görünür, ana satır daha geniş.
- `ORBIT_v001` → `v002`, f26 ve f62: üst yazı küçüktü. `NASA / ISS 61` olarak kısaltıp 0,035'ten 0,055'e çıkardım. Ana satırı biraz yukarı aldım. Şehir ışığıyla çakışma azaldı. `v002` örneklerinde iki katmanın birleşik opak çekirdek kontrastı p10 ≥9,35. Bu ölçü tek başına okunurluk onayı değildir.
- f125: kıyı başlangıcını kaynak 12 yerine 21. kareye alarak sonraki parlak kümeyi merkeze yaklaştırdım.
- f202–205: 10 karelik erimede iki ayrı ufuk oluştu. f203'te düz kesme ile artık aynı anda tek ufuk görünüyor. Karşılaştırma: `previews/ORBIT_v002/compare_001.jpg`. İlk iki sürüm yalnızca ilk 311 kareyi kapsar.
- `proposal_004.json`: dördüncü çekim yeşil kutup ışığı. 311'de bas girişi, 414'te ikinci vurgu. Kısa yaklaşma dışında ek parıltı yok. Müzik ve efekt zamanları sinyal analizinden; işitsel değerlendirme yapılmadı.
- `v003` final: `previews/ORBIT_v003/{title,critical_1,critical_2,Shorts}.png` incelendi. Küçük satır için otomatik uyarı korunuyor; 50. karede her iki noktalı harf ve üst satır ayrışıyor, taşma yok. Opak bölgelerin birleşik p10 kontrastı örneklerde en az 10,64. 125/203/311 kesmeleri, hız eğrisi ve 414 yaklaşmasında örneklenen kenarlarda çift ufuk veya lastikleşme görülmedi.
- `ORBIT_v003.mp4` ilk çıktısında primaries/transfer etiketleri eksikti. `_master.mp4` kayıpsız yeniden paketleme sonrası dokuz eş karede piksel farkı sıfır. `_Shorts.mp4` daha düşük bit hızında, ince yıldız dokusunda yumuşama var. İki teslimde de 492 kare, eksiksiz Rec.709, aynı çözülmüş ses, faststart ve gömülü kaynak bilgisi doğrulandı. `music_sync.json` içindeki yedi pencerede en yüksek korelasyon sıfır örnek kaymasında. Görsel ve sinyal ölçümleri gerçek cihazda dinleme testi değildir.
