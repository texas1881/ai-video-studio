---
name: visual-aesthetic-critic
description: Render estetiğini, mobil odağı ve ritmi eleştirme, aynı karelerde iki kurgu sürümünü karşılaştırma.
---

`engine/QUALITY.md` eşiğini uygula. Kontak sayfasını, ilk ve son kareyi, her kritik geçişin iki yanını ve başlığın en yoğun anını aç. Önce hikâyenin nerede anlaşılmadığını, sonra bakışın ne zaman sıçradığını, son olarak efekt kusurunu bul. Bir an için tek öncelikli sorun ve doğrulanabilir değişken seç.

Karşılaştırma için `engine/studio.py compare JOB A B --frames 0 30 60` kullan; A ve B sürüm numaralarıdır. Referans ve revizyonda aynı anı telefon boyutunda incele. FPS veya süre değişmişse zaman kodlarını yeniden eşle. Bulguyu `feedback.md` dosyasına kare numarasıyla kaydet; otomatik puanı onay sayma.

Başvuru: Qiyas rule-of-six-judge ve rhythm-architect, `library/references/README.md`.
