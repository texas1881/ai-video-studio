# ROSES · editör gözlemleri

Müzik: Saint Jhn - Roses (Imanbek Remix), slowed+reverb, kullanıcının kendi dosyası (`assets/audio/roses-imanbek-slowed-reverb.mp3`, 223,06 sn, 44,1 kHz stereo, gömülü albüm kapağı üretim için ayıklandı). Kişisel edit kullanımı; yayın/dağıtım yok. Telifli eser olduğu için `library/` kaynak listesine "yeniden kullanılabilir" olarak girmedi; yalnız plan hash'i ile izleniyor.

## Müzik analizi (previews/rosesMusic/music.json)

97,5 BPM; ölçülen yapı: koro 0–40 sn, break 42,3 sn, **drop 76,7 sn** (bas 1,10), koro 76–92, break 92,1, drop 111/170/185, çıkış 200+. Kurgu penceresi **68–96 sn** seçildi: sakin build (68–76,7) → drop (76,7 = kare 261) → koro (261–705) → break (705) üstünde kesmeden nefes alan uzun plan → yumuşak kapanış (840). Downbeat kareleri: 40, 114, 188, 261, 335, 409, 483, 557, 630, 705, 778.

## Kurgu kararları (proposal_001.json)

- 12 segment, 840 kare (28 sn). Build'de 3 uzun yavaş plan (0,58×/0,49×/0,51× — RIFE ile yumuşatıldı); koro bölümünde kasıtlı olarak düzensiz ritim: 37/74/37/74/37/73/74 karelik parçalar (yarı bar–tam bar karışımı), böylece formül hissi yok.
- Drop'ta (261) sert kesme + uyarlanmış `mn_recoil_x` + zoom impulsu + impact SFX; drop öncesi 2 sn'lik riser. Koro boyunca yalnız whip (motor planı, hareket yönüyle eşleşen) ve blur_morph (ışık çizgileri) + gün batımında mask_reveal; altı kesme düz. SFX toplam 3 (temiz kalsın diye).
- Velocity karakteri: adapt edilmiş No Twixtor eğrisi (30→100→20) yalnız ışık çizgisi planında; diğer yerlerde bilinçli yavaş çekim.
- CC: gül/mor aile — ortak `shadow_tint` [0,026,0,010,0,020], doygunluk ≤0,98, vibrance ≤0,15. Fların yeşil hayaleti seçici renkle (hue 60/95 desatürasyon) düşürüldü; gün batımında sarı `select` ile tutuldu. Neon itme yok; kontrollü halation 0,12 (261–778).
- Tipografi: tek ana başlık `ROSES` (f150–261, Outfit 550, 0,22em harf arası, yarı saydam, yumuşak glow; otomobilin geçişinde semantik `car` maskesiyle yazı öznenin arkasında) + kapanışta küçük `SAINT JHN / IMANBEK` (f782–840). İlk denemede `·` ayırıcı Montserrat'ta yoktu (`?` düştü) — `/` ile değiştirildi ve kredi çizgisi kapatıldı (`cache/title_probe/roses_type.png` doğrulaması).
- Açılış adayları: gece şehri bokeh (seçildi — drop'a yer bırakan sessiz giriş) vs kırmızı makro (drop punch'ını erken harcardı).

## Sınırlar

- Kullanılan tüm görseller Mixkit ücretsiz lisanlıdır; gerçek GTA VI görüntüsü yok.
- Müzik teliflidir (kullanıcı dosyası); çıktı kişisel kullanım içindir, otomatik yayın yok.
- İşitsel dinleme yapılmadı; zamanlama ölçüleri sinyal analizine dayanır.

## v001 doğrulama (tamamlandı)

- `renders/ROSES_v001.mp4`: 1080×1920, 30 FPS, 28,0 sn, 840 kare. 11 kesimin tamamında vuruş sapması **0 kare**; 3 SFX'in tamamı **0 örnek** hatayla; −13,8 LUFS / −3,4 dBTP; siyah/tekrarlanan kare yok; güvenli alan ihlali yok; flaş taraması en çok 3 salınım/sn (ışık çizgisi planındaki gerçek sokak lambası geçişlerinden, tekrarlayan flaş değil).
- Semantik oklüzyon (ROSES yazısı, otomobilin geçişi): ortalama güven **0,99**, en düşük 0,96, **0** düşük güvenli kare — yavaş plan kararlı maske sağladı.
- RIFE 7 planda kesim içi ara kare üretti (891 kare); kritik kare incelemesi (`previews/ROSES_v001/critical.png`, `title_full.png`, `end_full.png`) temiz: drop punch f261, whip f370–374, blur_morph f411, break üstü uzun gün batımı f667–778, kapanış kredisi okunur.
- Danışman uyarılar: (a) kırpılmış highlight 0,111 — kaynağı f450'deki gerçek sokak lambası patlaması (kaynak görüntünün doğal ışığı; kasıtlı olarak korundu); (b) tipografi kontrast notları — p10 düşük değerler yumuşak glow halesinden, medyan 8+; tam çözünürlük incelemede okunurluk doğrulandı.
- **Dürüst not:** v001'de renk zinciri **CPU yolundan** hesaplandı — `grade_backend` anahtarı planlarda `color` içinde kaldığı için GPU LUT yolu atlanmıştı (görsel sonuç CPU referansıyla aynıdır, renk doğruluğu etkilenmez). `engine/picture.py` ve `render.py` düzeltildi, 37/37 test geçti; sonraki render'lar GPU yolunu kullanacak. Bu nedenle görünmez bir hızlandırma farkı için v002 render'ı yapılmadı (kaynak bütçesi).

## v002 — daha iyi klip + ritim (kullanıcı isteği)

Yeni materyal araştırması: Mixkit'ten 15 klip daha (toplam 27). Lisans ayrımı kayıt altında: 6 yeni klip **Stock Video Free License**, 9 klip **Stock Video Restricted License** (yalnız kişisel/ticari olmayan kullanım — telifli müzikle kişisel edit koşuluna uygun; yayın/para kazanma durumunda bu 9 klip kullanılamaz). 100228 yalnız 360p sunulduğu için alınmadı.

Havuza eklenen türler: hareket halinde araç takibi (35223 Mustang alacakaranlıkta), yuvarlanan beyaz araba (35231), kırmızı tünel (47629), gece otoyol ışık çizgileri (10014), tünel ağzı POV (2026), ıslak gece bokeh (20447), **dikey 1080×1920 far bokeh** (44702), karakter planları (44544/44547), şafak yolu (52452), gün batımı cadde (40635), kumlu drift (46422/28779).

Ritim v2 (14 plan, `proposal_002.json`): rüya açılış (dikey bokeh → karakter → Mustang 0,55×, ROSES başlığı arabanın arkasında semantik maskeyle) → **drop** (19 karelik kırmızı makro flaşı + recoil + zoom punch) → koro "flash + hold" düzeni (18-19 karelik vuruş flaşları + 74 karelik tutuşlar: yuvarlanan araba → kırmızı tünel whip → velocity zirvesi → karakter flaşı → tünel ağzı → gösterge flaşı → hero nefes → POV) → break üstünde kesmeyen şafak planı → açılışla uyumlu bokeh kapanışı. **13 kesimin tamamı ölçülen vuruşlara oturtuldu** (ilk taslakta 77 olması gereken kesim 74'tü; düzeltildi). SFX 3 (riser + impact drop'ta, whoosh whip'te). v001 bu süreçte değiştirilmedi.

## v002 QA → v003 düzeltmeleri

v002 güçlü: 13/13 kesim 0 sapma, 3/3 SFX tam, kırpılmış highlight **0,111 → 0,019**, GPU renk yolu ilk kez üretimde (774 kare Iris Xe, 0 düşüş), güvenli alan temiz. Üç sorun ölçüldü:

1. **Fotosensitivite 4/sn:** kök neden kare 436'daki 50 birimlik luma sıçraması — 10014 zaman atlamalı otoyol klibindeki geçen farlar. Nesnel tarama: klibin tamamı flaşlı (en sakin pencerede bile 13,8), **20447 ıslak cam bokeh'i ise sıfır flaş** (maks 0,5). Hız bölümü 20447 ile değiştirildi (motif olarak açılış/kapanış bokeh'iyle de uyumlu); ayrıca 47629 tüneli ve 42038 POV'un parlaklıkları düşürüldü, POV hız rampası yumuşatıldı.
2. **Başlık kontrastı (p10 1,1):** ROSES sarı bulut bandında yıkanıyordu; y .30 → .34 (bulut altı koyu gökyüzü bandı) + koyu mor kontur eklendi.
3. **Maske titremesi (5 düşük güven karesi):** semantik EMA sönümü .72 → .8.

v003 bu düzeltmelerle render edildi; karşılaştırma aşağıdadır.

## v003 QA → v004 düzeltmeleri

v003 ölçüleri flaş kaynağının 10014 olmadığını gösterdi: salınımlar **630–705 arası 42038 POV'unun geçen farlarında** yoğunlaşıyor (saniye 23'te 5 salınım). Ayrıca ROSES başlığı Mustang'in bu yakın çekim aralığında **arabanın üstünde** duruyormuş — semantik maske yazıyı tamamen sildiği için kontrast 1,01'e düşmüş (v002'de de aslında kısmen maskeleniyormuş). Nesnel tarama kararları:

- 0,55× hızda aday taraması: 35223 Mustang'in 8,5–11,0 sn aralığı **maks sıçrama 0,1 / 2 salınım**, 40635/46422/28779/47701 sıfır salınımlı ama anlatıya uymayanlar; 42038 POV'u 7 salınım (maks 12,9) — değiştirildi. Mustang artık "geliyor" (build) ve "ayrılıyor" (pre-break) — araba motifi kapanışı.
- ROSES başlığı karakter planına taşındı (koyu zemin, kontrast sorunu yok); semantik oklüzyon kaldırıldı (bu planda yazıyı yiyordu).
- Şafak göğü highlight_recovery .72 ile kontrol altına alındı.

v004 bu düzeltmelerle render edildi.

## v004 doğrulama (final)

`previews/ROSES_v004/{critical,title_full,compare_001}` incelendi. v002↔v004 karşılaştırması düzeltmeleri doğruluyor: f110'da başlık artık net okunuyor (koyu zemin), f190'daki hayalet "ROSES" izi yok, f420'de flaşlı zaman atlamalı ışıklar yerine sakin yağmur bokeh'i, f660'ta farlı POV yerine alacakaranlıkta sakin Mustang.

- QA: 13/13 kesim vuruşta 0 sapma, 3/3 SFX 0 örnek, −13,8 LUFS / −3,4 dBTP, flaş taraması **3/sn (eşikte, uyarı kalktı)**, güvenli alan temiz, siyah/tekrar kare yok, tipografi kontrast medyanı 5,6–7,0 (v003'te 1,1'di), GPU renk yolu 774 kare / 0 düşüş.
- Danışman kalan tek not: kırpılmış highlight 0,037 — en kötü kare 372, tünel geçişindeki gerçek ışık girişi (whip geçişi + tünel lambaları). Doğal ışık kaynağı; kasıtlı korundu. Harding flaş sertifikası yapılmadı.
- Sürümler: v001 (orijinal, CPU renk), v002 (yeni havuz + flash/hold ritmi), v003 (ölçü düzeltmeleri), v004 (final). Hepsi korunuyor; hiçbir dosyanın üzerine yazılmadı.
