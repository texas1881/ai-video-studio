# CONTINUE.md — ortak çalışma defteri

> Bu dosya **güncel çalışma durumunu** taşır. Kalıcı ilkeler [AGENTS.md](AGENTS.md), mimari [docs/architecture.md](docs/architecture.md), kaynak yönetimi [docs/resources.md](docs/resources.md), yaratıcı inceleme [docs/creative-review.md](docs/creative-review.md), paket eşlemesi [docs/pack-compatibility.md](docs/pack-compatibility.md), geçmişi [docs/journal/](docs/journal/). Yeni oturum önce "Aktif görevler" ve "Son değişiklikler"i okusun.

## Depo ve CI

- 14 Aralık: `5324ab3` yerelde 48 test, Actions 49158112856 başarılı. `main-guard` 29429164 ve `main-review` 29433168 etkin: silme/force-push yasağı, PR, güncel dal, iki zorunlu Actions testi ve çözümlenmiş konuşmalar. Tek katılımcı; zorunlu bağımsız onay yok.
- Güvenlik: önceki Git geçmişi özel MP3 dahil 49 ses/font/LUT dosyası içeriyor. 49158176292 tüm ağacı `v0.1.0` taslağına paketledi; **yayımlama**. Eski release workflow durduruldu. Geçmiş temizliği ve taslak silme kullanıcı onayı bekliyor.

- **Repo:** `https://github.com/texas1881/ai-video-studio` (private) — `main` dalı. Yerel `git status` ile başla; push öncesi `python scripts/audit_repo.py --staged` çalışmalı.
- **CI:** `.github/workflows/ci.yml` — audit/sözdizimi/belge-bağlantısı + testler. Son bilinen koşu: **yeşil** (bkz. `gh run list`). Mock değil: gerçek GitHub Actions çalıştırmaları, üç gerçek başarısızlık sonrası düzeltildi.
- **Kurulum:** `python scripts/bootstrap.py verify`; özel kaynaklar ve yerel manifestler ayrı yedek gerektirir.

## Aktif görevler

1. VICE_v005 tamamlandı. Kırpılma 0,1587, başlık kontrastı ve 5 düşük güvenli maske karesi inceleme bekliyor. Algı profil notları bağımsız model deneyi değildir. Render grafı ve daha geniş VFR örneklemi açık.
2. **Yeni paket/model eklendiğinde:** `docs/resources.md` adımları (ingest → registry → doğrulama). Elle envanter düzenlenmez.
3. **Kullanıcı teslimatı beklemede:** gerçek GTA VI üretimi için ham klipler + müzik + açık talimat gerekiyor.

## Son değişiklikler (2026-12-13 akşamı)

- Git/CI/bootstrap/audit altyapısı kuruldu (detay: `docs/journal/2026-12.md`).
- `registry.py`: `verified-items` yalnız yerel çıktı özeti ve eşleşen klip yürütme sayaçlarıyla; `resources evidence <id>`. `--accept` otomatik değişimi reddeder.
- `engine/insight.py` + `inspect-media`/`media-query` (UMIL); kanıt: `docs/evidence/umil-comparative-2026-12.json`.
- `engine/diagnostics.py` (`doctor`/`benchmark`), `engine/fixtures.py` (CI-safe test fixture), `crop_y`, light-leak kazancı.
- Astra analizi → `.opencode/skills/edit-craft-rules/SKILL.md` + `docs/pack-compatibility.md`.
- Üretümler: ROSES_v004 (final), ASPECT_v001 (1:1 genellik), VICE_v004 (flaş 4→2).

## Doğrulanmış sonuçlar

- PR #1 (`c1abafa` + takip): eski ortalama FPS sınırı 3 saniyelik pencerede 3,667 s örneğini alıyordu. Ardışık PTS taraması 10→30 fps sentetik videoda 4 saniyede 8 taban örneği aldı; iki geçiş FFprobe ile karşılaştırıldı. Geçersiz zaman damgalarında tahmini kare sayısı raporlanır.

- `fix/source-boundaries`: yerelde 50 motor testi, temiz indeks + PATH'te FFmpeg ile 41 geçti/9 atlandı; ayrıca 3 Git/paket sözleşmesi. Geçici registry, sentetik ses ve gerçek OCR okuma testi. OCR `--ocr-every N` ile açılır; metin görsel teyit bekler.
- CI: yeşil koşu (56 sn) — media bağımlı sözleşmeler runner'da dürüstçe skip; GL testi GL'siz ortamda skip.
- `doctor` gerçek yetenek raporu; `benchmark` ölçüleri: CPU grade 508 ms/kare → GL 42 ms (12×), semantik 901 ms/kare.

## Bir sonraki oturum için

1. VICE_v005 QA'sını tamamla (yukarıdaki madde 1).
2. İstenirse: packs için aile bazlı özgün efekt geliştirmeleri (`docs/pack-compatibility.md` tablosu), timeline v2 (nested/multi-track) tasarımı, Premiere adapter mock derinleştirme.
3. Yeni üretim/revizyonlarda `feedback.md` formatını ve `resources evidence`'ı kullan.
