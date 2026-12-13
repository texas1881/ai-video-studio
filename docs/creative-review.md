# Yaratıcı kalite incelemesi

Teknik doğrulama ile yaratıcı kalite ayrı şeylerdir. Otomatik QA (bkz. [engine/QUALITY.md](../engine/QUALITY.md)) ölçülebilir riskleri işaretler; bir videonun profesyonel göründüğünü **kanıtlamaz**. Bu belge yaratıcı yargının nasıl yapılacağını tanımlar.

## İlke

Geçen test ≠ iyi kurgu. 492 karenin kusursuz decode edilmesi, kesimlerin vuruşa sıfır sapmayla oturması veya LUFS hedefinin tutması; kompozisyonun, ritmin ve renk dilinin profesyonel olduğunu göstermez. Yaratıcı kararlar gerekçelendirilir, tek bir an için tek öncelikli sorun seçilir ve doğrulanabilir bir değişkenle düzeltilir.

## İnceleme akışı

1. **Aynı karelerde karşılaştır.** `studio.py compare JOB A B --frames ...` çıktısını ve tam çözünürlük kesitleri aç. Sürümler yalnız karşılaştırılarak ilerler.
2. **Anlam → ritim → efekt sırası.** Önce hikâyenin nerede anlaşılmadığını, sonra bakışın/hareketin ne zaman dağıldığını, en son efekt kusurunu bul. Efekt yığını sorunun yerine geçmez.
3. **Telefon boyutunda oku.** Tipografi %100 zoom yerine gerçek kullanım boyutunda; metin gövdesi, kontur, glow ve gölge ayrı ayrı tartışılmaz — bütün olarak okunur mu?
4. **Hareketi zamanla gör.** Ramp başlangıcı/yavaş nokta/toparlanma ±2 kare; geçişlerin iki yanı; kesim öncesi hareket yönü. Donmuş kare incelemesi hareketi kanıtlamaz.
5. **Sesi dinle/dinletemezsen ölç.** Sinyal ölçümleri zamanlama ve seviye kanıtıdır; müzikal uyumun yerine geçmez. Dinlemediysen "işitsel inceleme yapılmadı" yaz.
6. **Bulgu + gerekçe + değişken + yeni sürüm.** `feedback.md` formatı: `vNNN · zaman/kare · gözlem · gerekçe · değiştirilen parametre · yeni sürüm · karşılaştırma · kullanıcı kararı`.

## Yaratıcı ölçütler (yargı alanları)

| Alan | Soru |
|---|---|
| Anlatı | İlk saniyelerde odak anlaşılıyor mu? Her kesmenin olay/hareket/ses gerekçesi var mı? Final bir fikri kapatıyor mu (veya bilinçli bir loop kuruyor mu)? |
| Ritim | Vurgular müzikle aynı anda mı? Sürekli vuruşa kesmek yerine nefes var mı? Hız eğrilerinin karakteri müziğin karakteriyle uyumlu mu? |
| Görsel dil | Sahneler arası renk ailesi tutarlı mı, tek renkli neon yığınına mı dönüşmüş? Işık doğal mı, highlight/shadow ayrımı korunuyor mu? |
| Hareket | Kamera/velocity kararları çekimin hareketini takip ediyor mu? Geçişler hareket yönüyle eşleşiyor mu? Tekrarlayan formül var mı? |
| Tipografi | Harf bozulması/katman sınırı/glow lekesi var mı? Yarı saydam metin sahneyle bütünleşiyor mu? |
| Ses | Efektler müziği bastırıyor mu? Her kese bir whoosh konmuş mu? |

Bu alanlar sabit estetik reçete değildir; projenin diline göre yorumlanır.

## Yaygın kök nedenler (geçmişten)

- Görünen dikdörtgen katman → scrim gradyanının kutu sınırında sıfırlanmaması (çözüm: `farthest-side`).
- Harf içi kama izleri → yarı saydam gliflerin üst üste binen italik mürekkep bölgelerinde iki kez kompozitlenmesi; geniş italik fontlarda komşu glif konturunun harfi kesmesi (çözüm: grup opaklığı; geniş fontlarda kontursuz ayrım).
- "Stok montaj" hissi → düz hız eğrileri ve tek tip kesim ritmi; müzik vurgularına göre şekillenmeyen hareket.
- Parlaklık taşması → ışık sızıntısı/geçiş kazançlarının ekranı beyaza boğması (kazanç sınırı).

## Kayıtlar

- Proje içi gözlemler: `projects/<iş>/feedback.md` (sürüm bazlı, gözlem kanıtı).
- Açık kullanıcı tercihleri: `studio.py feedback` ile `preferences.jsonl` (yalnız açık istekle; varsayılanları kalıcı tercihe çevirme).
- Oturum geçmişi: `docs/journal/` (özet); güncel çalışma durumu: [CONTINUE.md](../CONTINUE.md).
