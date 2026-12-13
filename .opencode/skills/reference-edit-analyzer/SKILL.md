---
name: reference-edit-analyzer
description: İzinli stil referanslarını zaman kodlu gözlemle inceleyip özgün kurguya genel ilkeler çıkarma.
---

Kullanıcıdan gelen referansı yalnız gözlem için incele. Bitmiş editi, sesini, grafiğini veya kesme listesini üretime, şablona veya eğitime aktarma. `scripts/media_perception.py` çıktısını ayrı inceleme klasöründe tut.

Bir cümlede üç izi yan yana işaretle: görüntüdeki odak/hareket, sesteki olay ve yazının okunur kaldığı aralık. Gözlem, sinyal tahmini ve yorumu ayrı yaz. Tek bir kesme yerine cümle boyu ritim değişimini değerlendir. Özgün kaynakta uygulanabilir bir genel kural çıkar; örneğin “hızlanmadan önce bakışı sabitle”. Kuralı iki farklı açılışta dene.

Yöntem kaynağı: gitethanwoo analyze-video-editing, `library/references/README.md`.
