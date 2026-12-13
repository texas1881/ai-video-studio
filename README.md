# AI Video Studio

**Ham görüntüden düzenlenebilir kurguya, kurgudan ölçülmüş çıktıya.**

AI Video Studio, editörlerin ve yapay zekâ ajanlarının aynı kurgu üzerinde çalışmasını sağlayan yerel bir video işleme aracıdır. Python ve FFmpeg ile görüntüyü ve sesi analiz eder, kesme kararlarını okunabilir bir JSON dosyasına yazar ve render sonrasında üretilen videoyu yeniden inceleyerek kalite raporu çıkarır.

[Hızlı başlangıç](#hızlı-başlangıç) · [Kurgu örneği](#kurgu-örneği) · [Motor kılavuzu](engine/README.md) · [Mimari](docs/architecture.md) · [Yol haritası](docs/roadmap.md)

## Nasıl çalışır?

Bir editör “ikinci saniyede hareket artıyor mu?” diye sorduğunda, metinle çalışan bir ajan da ilgili aralıktaki ölçümleri sorgulayabilir. Editör aynı anı karelerden kontrol eder, kesme noktasını planda değiştirir ve iki sürümü aynı karelerde karşılaştırabilir.

```mermaid
flowchart LR
    A[Video ve müzik] --> B[Görüntü ve ses analizi]
    B --> C[JSON kurgu planı]
    C --> D[Ön izleme]
    D --> E[Render ve kalite raporu]
    D -->|Revizyon| C
    A --> F[Zaman kodlu olaylar]
    F -->|Editör veya ajan| C
```

| Aşama | Neler yapılabilir? |
| --- | --- |
| **Görüntüyü incele** | Parlaklık ve hareket değişimlerini sorgula, olası kesmeleri bul, isteğe bağlı OCR ile ekrandaki yazıları ara. |
| **Kurguyu tasarla** | Planları müzik vuruşlarına göre sırala; kaynak aralıklarını, hız eğrilerini, geçişleri ve başlıkları JSON üzerinden düzenle. |
| **Görüntüyü işle** | Renk eğrileri, LUT ve ASC CDL uygula; hareket takibi, maskeleme ve kare interpolasyonu kullan. |
| **Sesi ve çıktıyı kontrol et** | Müzik, konuşma ve efektleri miksle. Kare sayısı, ses yüksekliği, true peak, siyah kareler ve senkron sonuçlarını incele. |

Temel analiz için **Adobe, bulut API anahtarı veya yerel bir dil modeli gerekmez**. Donanım hızlandırma ve uzman modeller, kurulu oldukları ortamda kullanılabilir.

## Hızlı başlangıç

Gerekenler: **Python 3.12**, **Git**, `PATH` üzerinde **FFmpeg** ve **FFprobe**. Aşağıdaki komutlar PowerShell içindir. İlk örnek kendi test görüntüsünü üretir.

### 1. Ortamı kur

```powershell
git clone https://github.com/texas1881/ai-video-studio.git
cd ai-video-studio
py -3.12 -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install --only-binary=:all: -r engine/requirements.lock
& $py engine/studio.py doctor
```

`doctor` çıktısında `ffmpeg`, `ffprobe` ve `opencv` için `available: true` değerini kontrol et. RIFE veya semantik modelin bulunmaması bu örneği engellemez.

### 2. Dört saniyelik bir klibi incele

```powershell
New-Item -ItemType Directory -Force assets/videos | Out-Null
ffmpeg -v error -n -f lavfi -i "testsrc2=size=640x360:rate=30:duration=4" -c:v libx264 -pix_fmt yuv420p assets/videos/demo.mp4
& $py engine/studio.py inspect-media assets/videos/demo.mp4 cache/demo
& $py engine/studio.py media-query cache/demo --kind visual --at 2 --window 0.25
```

Son komut, **1,75–2,25 saniye** aralığıyla kesişen görsel ölçümleri döndürür. `value.luma` parlaklığı, `value.motion` ardışık örnekler arasındaki görüntü değişimini gösterir.

| Çıktı | İçerik |
| --- | --- |
| `cache/demo/insight.json` | Kaynağın SHA-256 özeti, süresi, örnekleme yöntemi ve olay sayıları |
| `cache/demo/events.jsonl` | Zaman aralığı, yöntem ve ölçüm veya tahmin içeren olaylar |
| `cache/demo/sheets/timeline.jpg` | Zaman kodlu örnek kareler |

Kendi videonu `assets/videos/` altına koyarak aynı komutları kullanabilirsin. Her yeni analiz için farklı bir çıktı klasörü seç. Yazı aramak istiyorsan `inspect-media` komutuna `--ocr-every 4` ekle. OCR sonuçlarını kaynak kareyle doğrula; dokular da harf olarak algılanabilir.

## Kurgu örneği

Kurgu motoru, `inspect-media` ile oluşturulan sorgu dizininden ayrı olarak `analyze` komutunun ürettiği sahne ve müzik analizlerini kullanır. Aşağıdaki örnekte iki ham klip ve bir müzik dosyasından sekiz saniyelik dikey bir kurgu hazırlanır. Dosya adlarını kendi kaynaklarınla değiştir.

```powershell
New-Item -ItemType Directory -Force -Path cache, previews, projects, renders | Out-Null
& $py engine/studio.py analyze assets/videos/shot01.mp4 shot01
& $py engine/studio.py analyze assets/videos/shot02.mp4 shot02
& $py engine/studio.py analyze assets/audio/music.wav score01

& $py engine/studio.py plan Film01 shot01 shot02 --music score01 --seconds 8 --fps 30 --width 1080 --height 1920
```

`plan` bir kurgu önerisi oluşturur. Konsolda yazan dosya yolunu kullanarak klip sırasını, kaynak giriş ve çıkışlarını, geçişleri ve ses seviyelerini gözden geçir.

```powershell
$plan = "projects/Film01/proposal_001.json"
& $py engine/studio.py validate Film01 $plan
& $py engine/studio.py preview Film01 $plan
& $py engine/studio.py render Film01 $plan
```

Render dosyaları `renders/` altında, sürüme ait kurgu ve `qa.json` raporu `projects/Film01/` altında tutulur. Önce [teknik teslim ölçütlerini](engine/QUALITY.md), ardından [yaratıcı inceleme rehberini](docs/creative-review.md) kullan. Doğru kare sayısı ve ses seviyesi, bir kesmenin ritim açısından doğru yerde olduğunu tek başına göstermez.

## İsteğe bağlı bileşenler

| Bileşen | Ne zaman gerekir? |
| --- | --- |
| Node.js ve Remotion | Hareketli grafikler ve tipografi için. Bağımlılıkları `npm ci --prefix engine` ile kur. |
| OpenGL, OpenCL ve NVENC | Desteklenen efektleri veya kodlamayı hızlandırmak için. `doctor` ile ortamı, `benchmark` ile çalışma süresini kontrol et. |
| DeepLab ve RIFE | Semantik maske veya model tabanlı ara kare üretimi için. Model dosyaları ayrı sağlanır. |
| Adobe Premiere Pro | İsteğe bağlı editör entegrasyonu için. [Bağlantı ve doğrulama durumu](docs/integration-adobe.md) |

**Zaman çizelgesi desteği:** [Timeline IR](engine/timeline.py) kesirli kare hızlarını, birden fazla izi, iç içe sekansları ve geri alınabilir değişiklikleri temsil eder. Mevcut render motoru ana video izini işler. Ek video izleri ve bazı yerleşimler için dönüşüm uyarılarını incele.

## Geliştirme ve test

```powershell
& $py -m unittest discover -s engine -v
& $py -m unittest discover -s scripts -p test_repository.py
& $py scripts/audit_repo.py --staged
```

Testler temel akışlar için sentetik medya üretir. Yerel çekim, model veya donanım gerektiren bazı testler ilgili kaynak yoksa atlanır. `main` dalına değişiklikler pull request üzerinden, `audit & syntax` ve `unit & contract tests` kontrolleri geçtikten sonra alınır.

Ham medya, özel proje kayıtları, fontlar, LUT’lar ve model ağırlıkları yerelde tutulur. **Depoyu klonlamak üretim projelerini geri yüklemez.** Bu dosyaları ayrı yedekle; kullanılan kaynakların lisans ve atıf koşullarını koru.

### Projede yolunu bul

- [CLI ve kurgu parametreleri](engine/README.md) — komutlar, efektler ve örnek planlar
- [Mimari](docs/architecture.md) — analiz, kurgu ve render bileşenleri
- [Kaynak yönetimi](docs/resources.md) — envanter, dosya bütünlüğü ve kullanım kanıtları
- [Geliştirme akışı](docs/development-workflow.md) — dallar, inceleme ve sürüm hazırlığı
- [Yol haritası](docs/roadmap.md) — geliştirme öncelikleri
