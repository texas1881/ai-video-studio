# AI-Video-Studio · Yerel kurgu motoru

Windows, Python 3.12.10, Node.js 24.13.0. Motor Adobe, uzak sunucu, üretken model anahtarı veya haricî medya servisi gerektirmez. CLI kaynak analizi ve ilk seçkiyi kural tabanlı yapar; OpenCode editörü gerçek karelerden yaratıcı kararlar alır. [Kalite ölçütleri](QUALITY.md).

## Çalıştırma

PowerShell'de çalışma alanı kökünden. Dosya adları örnektir. Kullanıcının ham çekimlerini `assets/videos/`, müziğini `assets/audio/` altına koy. Her analiz için benzersiz bir etiket seç.

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py engine/studio.py analyze assets/videos/raw01.mp4 shot01
& $py engine/studio.py analyze assets/videos/raw02.mp4 shot02
& $py engine/studio.py analyze assets/audio/song.wav score01
& $py engine/studio.py plan Film01 shot01 shot02 --music score01 --seconds 8 --fps 30
& $py engine/studio.py plan Film01 shot01 shot02 --music score01 --seconds 8 --lyrics "VICE CITY NIGHTS" "FAST LANE DRIFT"
& $py engine/studio.py plan Film01 shot01 shot02 --music score01 --seconds 8 --presets velocity_impact ghost_typography
& $py engine/studio.py validate Film01 projects/Film01/proposal_001.json
& $py engine/studio.py render Film01 projects/Film01/proposal_001.json
```

`plan` yalnız JSON üretir. Dosya yolunu konsoldan al. Sahneler kısa gelirse daha çok kaynak ekle veya süreyi kısalt. Varsayılan 1920×1080, `--width 1080 --height 1920` ile dikey. Sayısal sıra `_001`'den başlar. `--presets` başlık preset'lerini sırayla döngüye alır; verilmezse sahne bağlamına göre otomatik seçim devreye girer. [lab.json](lab.json) yalnız mevcut teknik test medyası içindir, [lab_typography.json](lab_typography.json) yedi yeni preset'i ve occlusion'ı sınar. `& $py engine/test_engine.py -v` dosya üretmeden algoritmaları sınar.

## Kurgu tanımı

### Üretim araçları

```powershell
& $py engine/studio.py catalog "Neon"
& $py engine/studio.py plan Dikey shot01 shot02 --music score01 --seconds 5 --width 1080 --height 1920 --fps 30 --direction automotive
& $py engine/studio.py import-xml Dikey projects/Dikey/proposal_001.json projects/ORBIT/title.xml
& $py engine/studio.py validate Dikey projects/Dikey/proposal_002.json
& $py engine/studio.py preview Dikey projects/Dikey/proposal_002.json
& $py engine/studio.py render Dikey projects/Dikey/proposal_002.json
& $py engine/studio.py compare Dikey 1 2 --frames 10 45 75 105
& $py -m unittest discover -s engine -v
```

`preview` uzun kenarı en çok 960 piksel yapar; NVENC denemesinden sonra GPU veya x264 veryfast seçer. Final için özgün çözünürlükteki proposal'ı kullan. `compare` aynı FPS ve kare numaralarında doğrulanmış MP4'leri açar, yeni sürümün `previews/` dizinine JPEG ve kod değeri istatistikleri koyar. `qa.json` içinde `elapsed_s` doğrulama, grafikler, ses, encode ve decode dahil süredir. `build.json` motor dosyalarının kimliğidir; çalıştırılabilir arşiv değildir.

`--direction cinematic|aesthetic|automotive|velocity|phonk|hardstyle` süre hedefini, aydınlık/karanlık renk seçimini ve güçlü vuruş + hareket eşleşmesinde bir vurguyu belirler. Otomatik öneri bir kaba kurgudur. `opening_candidates` puanlarından önce görüntüyü incele. `feedback` ayrıca `direction`, `look`, `title` destekler. İsimleri `engine/director.py`, `looks.json`, `design.json` ile eşleştir.

- **CC:** `color` klip veya plan seviyesinde. Örnek `{"exposure":0.1,"gamma":1.08,"highlight_recovery":0.45,"saturation":1.05}`. `rgb` sıralı üç normalize XY eğrisi, `select` satırları `[merkez_derece,yarı_genişlik,hue_kayması,doygunluk_çarpanı,ışıklık_ofseti]`. `gradient` iki hex renk ve karışım oranı. `lut` + `mix` ile normalize `.cube` 2–65³, sınırlı mavi-hızlı `.3dl` veya tek ASC CDL düzeltmesi. Genel `.look` ikili verisi ve Log/HDR profilleri desteklenmez. `skin_protection` YCrCb kestirimidir. LUT kaynakları `library/looks/sources.json` ve lisanslı `assets/luts/` dosyalarıdır.
- **Hareket:** `speed_bezier:[[0,1.3,[0.3,0,0.7,1]],[1,0.8]]` aynı klipteki `speed` yerine kullanılır. Son nokta dışında üçüncü alan giden kübik segmenttir. Eksen tersi çözülür, kare başına sekiz örnek entegre edilir. `reverse:true` klip sesini de ters çevirir; `freeze:[8,13]` yerel saati durdurur ve oyun sesini bastırır. `echo:0.2`, `stutter:2` yalnız görüntüyü etkiler. `direction:-1` whip yönünü değiştirir.
- **Kamera/efekt:** klipte `camera:{"zoom":{"keys":[[0,1.06],[1,1]]},"pan_x":[[0,-0.02],[1,0]]}`; ayrıca `rotation` eğrisi, `motion_samples` (1–7) + `shutter` (0–1) örnekleme pencereli hareket bulanıklığı, `duration` (kamera hareketinin klibin bir bölümünde kalması). Plan seviyesinde `fx:{"overlays":[{"kind":"prism","amount":0.2,"start":20,"end":33,"keys":[[0,0],[0.5,1],[1,0]]}],"impacts":[{"kind":"zoom","frame":26,"duration":9,"amount":0.025}]}`. Overlay türleri `fx.py` başlığındadır; `refraction` GLSL'dir (`alpha`, `direction` ile). Listeler `fx.py` başında. `prism.cl` sabit OpenCL kodu; çalışma anında CPU eşdeğeri denetlenir. Diğer efektlerin çoğu CPU tabanlıdır.
- **Yazı:** `anchor_center:true`, `stagger:false`, `units:{"0":{"wave":0.08,"rotation":[[0,7],[1,0]]}}` ile ilk harf veya `words` varsa ilk kelimeyi kontrol et. Yerel `units.x/y` em, genel `curves.x/y` kadraj oranıdır.
- **Ses:** `director.sfx("impact-deep-hard",414,30,-12)` SHA-256 denetimiyle `sync.at` noktasını 414. kareye hizalar. `fade_in_s` ve `fade_out_s` toplam miks üzerindedir. `sfx_sync` plan saatini ölçer, işitsel onay değildir. Son dosyada AAC kodlama sonrası pik ve LUFS yeniden ölçülür.
- **XML:** yerel UTF-8 `<scene>` içinde normal, parentsız `<text>` ve `<content>`, `location`, `scale`, `rotation`, `opacity`, düz dolgu, iki duraklı doğrusal gradyan ve yer imi. Shake/oscillate → hareket eğrileri, glow → `neon`, rgbsep → `chromatic`, gaussian blur → `blur` eğrisi (yalnız metin katmanlarında; şekil katmanlarında `effect_parameters` + `suggested_clip_camera` önerisi). Yorumlara izin verilir. Katman ms, `kf.t` normalize, `cubicBezier` örneklenmiş. Font ve merkez çapa yaklaşık; desteklenmeyen efekt/katmanlar metadata/uyarıdır. Dış medya açılmaz. 1 MiB, 20000 düğüm, 8192 anahtar, 512 katman sınırı. DTD, entity bildirimi, betik ve shader reddedilir. Gerçek uygulama proje dosyasıyla bire bir uyumluluk bekleme.

### Temel alanlar

- Analiz: `previews/<etiket>/evidence.json`, `sample_*.jpg`, `shots.json`, varsa `rms.csv`, `music.json`. Salt ses kaynağında yalnız `music.json`. FFmpeg örnekleyicisi ilk 240 kareyle sınırlı; sahne dedektörü ayrı tarama yapar. OpenCV plan başına yaklaşık 12 örnekten hareket, ışık, sıcaklık ve detay çıkarır. Librosa vuruşları 256 örnek adımıyla tahmin eder. Adayları insan/editör görsel incelemesiyle doğrula.
- `clips`: sıralı planlar. `source_in` dahil, `source_out` hariç saniye; `frames` çıkış uzunluğu. Toplamı üst düzey `frames` olmalı. `sha256` varsa kaynak değişiminde çalışma durur. Yeni kaynak seçersen kimliği doğrulayıp hash'i güncelle. `decision` anlatı notu. `beat_frames` müzik referansı. Kesmenin çevresindeki geçiş süresi toplam kare sayısını değiştirmez: komşu kaynak aralıkları geçiş payı dahil yeniden zamanlanır.
- `speed`: `[normalize_zaman, göreli_hız]` noktaları. İlk zaman 0, son 1. Pozitif eğri parçalı kübik smoothstep ile entegre edilerek kaynak aralığına normalleştirilir; sabit mutlak hız için kaynak süresini hedef süreye oranla. `interpolation`: `nearest`, `blend`, `flow` (çift yönlü Farnebäck), `rife` (kesim içi toplu ara kare; `rife_factor` 2–8). `shutter` 0–360 derece, `samples` 1–8. Geçiş: `cut`, `dissolve`, `left`, `right`, `up`, `down` + `fx.py` başlığındaki yeni türler ve `slipstream` (GLSL); `transition_frames` gelen klipte. Kırpma `crop_x` (0–1, varsayılan .5) ile yatayda kaydırılabilir, ortalı ve görüntüyü doldurur. `grade_backend:"gl"` renk zincirini GPU 3D LUT'a pişirir (ten koruma varsa CPU'ya düşer). VFR için FPS dönüşümü kullanılır; hassas işlerde önceden hizalı CFR kopya tercih et.
- `roi: [x,y,w,h]` ilk çıktı karesindeki normalize kutudur. `mask: subject` veya `background` bölgesel renk, `blur` bölgesel bulanıklık; `semantic_subject`/`semantic_background` + `classes:["car","person",...]` ONNX sınıf maskesiyle renk/parlaklık ayırır. `feather` varsayılan .09. Sabit boyutlu elips Lucas–Kanade ile taşınır; takip belirsizse son konum korunur, `lost` raporlanır. ROI/luma maskesi nesne segmentasyonu değildir; `semantic_*` gerçek sınıf maskesidir ama derinlik değildir.
- `style`: `Night Neon`, `Sunset Heat`, `Clean Cinematic`. `grade` 0–1.5. `light`, `energy` 0–1. SDR Rec.709 hedefi; PQ/HLG doğrudan kabul edilmez.
- **Kinetic Typography Engine (`engine/typography.py`, `engine/titles.jsx`):** `titles` içinde `start`, `end` (hariç), `style`, `text`, isteğe bağlı `preset` (`vice_neon_impact`, `velocity_echo_italic`, `glass_hud_sub`, `hollow_street_marker`, `soft_transparent`, `ghost_typography`, `cinematic_minimal`, `velocity_impact`, `sunset_gradient`, `outline_typography`, `scene_perspective`), `font` (`display`, `accent`, `body`, `montserrat_black_italic`, `barlow_extrabold_italic`, `anton`, `marker`), `size`, `x`, `y`, `highlight`, `scrim`, `underline`.
  - **Otomatik Preset Seçimi:** `preset` açıkça verilmezse `auto_presets()` sahne bağlamına göre (`scene_context`: ışık, hareket, enerji, sıcaklık, BPM) adayları puanlar, elenen adayları silmez yalnız `score *= 0.45` ile düşürür ki seçenek çeşitliliği korunsun; font çeşitliliği sıkı zorlanır. Seçim gerekçesi `preset_reason` alanı olarak plana yazılır. Açıkça verilen preset asla ezilmez.
  - **Parametrik Efektler:** `fill` (`mode`: `solid` | `gradient` | `outline` | `semi_transparent` | `glass_fill`, `colors`, `angle`, `opacity`), `outline` (`width`, `color`, `opacity`), `neon` (`color`, `secondary`, `radius`, `intensity`, `pulse_on_beat`), `shadow3d` (`depth`, `angle`, `color`, `rim`), `inner_shadow` (`color`, `opacity`), `glass` (`enabled`, `tint`, `opacity`, `border_opacity`, `highlight`, `backdrop_blur`, `radius`), `echo` (`count`, `dx`, `dy`, `scale_step`, `decay`, `stroke_only`, `color`), `chromatic` (`offset`, `angle`, `pulse_on_beat`), `motion_blur` (`samples`, `angle`, `strength`), `perspective` (`rotate_x`, `rotate_y`, `rotate_z`, `skew_x`, `skew_y`, `distance`), `mask` (`type`: `wipe_right` | `wipe_left` | `wipe_up` | `wipe_down` | `center_split` | `diagonal_slash` | `iris`, `feather`). Adapt edilmiş paket kanalları: `shade_passes` (en fazla 2 yumuşak gölge: `opacity/angle/distance/softness`), `selector_windows` (çift eğimli giriş/çıkış maskesi), `width_factor` (glif genişlik katsayısı). Yarı saydam (`semi_transparent`/`glass_fill`) ve gradyan dolgular harf başına değil **grup** saydamlığıyla çizilir; italik glif üst üste binmelerinde ikili kompozisyon izi kalmaz. Geniş italik fontlarda ince kontur komşu glifi kesebilir.
  - **Zaman Kodlu Eğriler (`curves`):** `opacity`, `scale`, `rotation`, `x`, `y`, `tracking`, `stroke_width`, `shadow_depth`, `blur`, `gradient_angle`, `chromatic_offset`, `perspective_rx`, `perspective_ry`, `mask_progress` kanalları `[[norm_t, değer, easing], ...]` (`linear`, `smoothstep`, `ease_in`, `ease_out`, `ease_in_out`, `expo_out`, `back_out`, `elastic_out`) ile kontrol edilir. `x`/`y` eğrileri başlığın `x`/`y` çapasına **eklenen ofsettir**; preset konumu asla kullanıcı seçimini ezmez.
  - **Beat-Synced Lyrics & Word Timing:** `--lyrics "SÖZ 1" "SÖZ 2"` veya `words: [{"text", "start", "end"}]` ile kelime bazlı senkron yapılır. Kelime zamanlaması vuruş ızgarasından ayrıdır: okuma hızı (`wpm`, varsayılan ~165) ile kurulur, yalnız kelime başlangıcı bir vuruşa `BEAT_SNAP_FRAMES = 3` kare yakınsa vuruşa yapışır. Açıkça verilen `word_timing` harfiyen uygulanır. Kelime yolu dolgu modlarını da uygular: aktif kelime style `accent`'ini alır (char yolundaki `isHi` ile aynı kural), diğer kelimeler preset'in `gradient` / `outline` (içi boş + kontur) / `semi_transparent` tedavisini alır; echo `stroke` override'ı da korunur. `words` olmadığı durumda char yolu aynen çalışır.
  - **Derinlik/Occlusion:** `occlusion` (`mode`: `auto_luma_depth` | `roi_foreground` | `ellipse_subject` | `combined_subject` | `semantic_subject`, `roi`, `classes`, `strength`, `feather`) yazıyı ön plan öznesinin arkasına yerleştirir. `TemporalMatte` (EMA sönümleme + güven metriği) **derinlik tahmini değildir**; parlaklık/ROI tabanlı bir öndekatman maskesidir (`matte_is_depth_estimation: false`). `semantic_subject` ONNX sınıf maskesi kullanır (`semantic_is_depth_estimation: false`) — bu da derinlik değil, sınıf segmentasyonudur.
- `music` ve `stems` için `source`, `in`, `at`, `length` saniye, `db` desibel. `role: voice` otomatik ducking uygular. `game_db` null veya eksikse klip sesi alınmaz. Varispeed ses perdesini değiştirir. Kaynak ses ve video başlangıçlarının hizalı olduğu varsayılır. 48 kHz stereo, iki geçişli loudnorm, `lufs` varsayılan −14. Tamamen sessiz projede ses akışı üretilmez.
- Render: `projects/<iş>/vNNN/{edit,design,qa}.json`, `renders/<iş>_vNNN.mp4`, `previews/<iş>_vNNN/sheet.jpg`. Eski dosyalar korunur. Yeniden düzenlemek için edit.json kopyasında çalış. Etkin tasarım `engine/design.json` dosyasıdır. `review` boş olsa bile estetik onay ayrıca gereklidir.

## Tercih hafızası

Yalnız açık kullanıcı isteğinde: `& $py engine/studio.py feedback Film01 grade 0.7 --reference "v001 00:02" --note "Daha doğal tonlar"` . `style`, `grade`, `shot_seconds`, `shutter` sonraki planlara uygulanır. Değer `reset` ise tercih kaldırılır. `--studio` genel tercihtir; proje daha önceliklidir. Yeni tercihler yalnız sonraki önerileri etkiler. Notları otomatik komut olarak yürütme.

## Kaynaklar, paketler ve backend'ler

Paket/kaynak yaşam döngüsü, envanter alanları (`adapted`, `usable-with-credit`, `reference-only`, `blocked`, `unsupported`), lisans kuralları ve yeni kaynak ekleme adımları [docs/resources.md](../docs/resources.md) içindedir. Motor/backend mimarisi (GLSL, semantik maske, RIFE, fallback kanıtları) [docs/architecture.md](../docs/architecture.md) içindedir. Özet komutlar:

```powershell
& $py engine/studio.py inspect-packs vendor/collections/PACK_ALL_İN_ONE editors   # → downloads/staging/editors/
& $py engine/studio.py resources status            # kayıtlı kaynaklar + yaşam döngüsü
& $py engine/studio.py resources scan              # kayıtsız yeni kaynaklar
& $py engine/studio.py resources ingest <yol>      # envanter + kayıt
& $py engine/studio.py resources verify <id>       # hash sapma denetimi
```

`downloads/staging/<etiket>/inventory.json` konum bağımsızdır (`staged` alanı kendi klasörüne görelidir). RIFX ayrıştırma yalnız sayısal kanalları okur; hiçbir FFX/AEP/shader çalıştırılmaz, ifade ve eklenti blob'ları dışarı çıkarılmaz. Adaptasyonlar `packs.py adapt()` kayıtlarıdır ve `loss` alanları neyin kopyalanmadığını yazar.

## Yerel kurulum kaydı

Python paketleri `.venv` içinde. Yeniden kurulum için `python -m venv .venv`, sonra `.venv\Scripts\python.exe -m pip install --only-binary=:all: -r engine/requirements.lock`. Node bağımlılıkları `npm.cmd ci --prefix engine --ignore-scripts`. Sürüm kaynakları: [OpenCV](https://pypi.org/project/opencv-python/), [Librosa](https://pypi.org/project/librosa/), [PySceneDetect](https://pypi.org/project/scenedetect/), [Remotion](https://www.npmjs.com/package/remotion), [Remotion lisansı](https://www.remotion.dev/license).

Fontlar [Google Fonts 97b86ff](https://github.com/google/fonts/tree/97b86ff6f36da243cc5de16185f9e82eebec2970) sürümünden; dosyalar Git blob kimlikleriyle doğrulandı:
- `assets/fonts/{bebasneue,montserrat,outfit,barlowcondensed,anton}/OFL.txt` (SIL OFL 1.1): Bebas Neue Regular (400), Montserrat Variable (800), Montserrat Italic Variable (Black Italic 900), Outfit Variable (550), Barlow Condensed ExtraBold Italic (800), Anton Regular (400).
- `assets/fonts/permanentmarker/LICENSE.txt` (Apache License 2.0): Permanent Marker Regular (400; eksik Türkçe gliflerde `İ, Ş, ş, Ğ, ğ` otomatik olarak `accent` fontuna düşer). Fontlar sisteme kurulmaz.
