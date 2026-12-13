# CONTINUE.md — ortak çalışma defteri

> Bu dosya **güncel çalışma durumunu** taşır. Kalıcı ilkeler [AGENTS.md](AGENTS.md), mimari [docs/architecture.md](docs/architecture.md), kaynak yönetimi [docs/resources.md](docs/resources.md), yaratıcı inceleme [docs/creative-review.md](docs/creative-review.md), paket eşlemesi [docs/pack-compatibility.md](docs/pack-compatibility.md), geçmişi [docs/journal/](docs/journal/). Yeni oturum önce "Aktif görevler" ve "Son değişiklikler"i okusun.

## Depo ve CI

- **Repo:** `https://github.com/texas1881/ai-video-studio` (private) — `main` dalı. Yerel `git status` ile başla; push öncesi `python scripts/audit_repo.py --staged` çalışmalı.
- **CI:** `.github/workflows/ci.yml` — audit/sözdizimi/belge-bağlantısı + testler. Son bilinen koşu: **yeşil** (bkz. `gh run list`). Mock değil: gerçek GitHub Actions çalıştırmaları, üç gerçek başarısızlık sonrası düzeltildi.
- **Kurulum:** temiz makinede `python scripts/bootstrap.py verify|fetch-tools|fetch-media|fetch-repos`; medya/tool baytları git'te değildir, manifest/hash'lerle geri edinilir.

## Aktif görevler

1. **VICE_v005 render'ı (üretimde, arka planda).** Işık sızıntısı kazancı 150→95 ile v004'ün "clipped highlights 0,224" (f384) uyarısı hedefleniyor. Bitince: `projects/VICE/v005/qa.json` oku, f384 çevresini karşılaştır, `projects/VICE/feedback.md`'ye yaz. v004 yerinde duruyor.
2. **Yeni paket/model eklendiğinde:** `docs/resources.md` adımları (ingest → registry → doğrulama). Elle envanter düzenlenmez.
3. **Kullanıcı teslimatı beklemede:** gerçek GTA VI üretimi için ham klipler + müzik + açık talimat gerekiyor.

## Son değişiklikler (2026-12-13 akşamı)

- Git/CI/bootstrap/audit altyapısı kuruldu (detay: `docs/journal/2026-12.md`).
- `registry.py`: `production-verified` render manifest kanıtıyla; `resources evidence <id>`.
- `engine/insight.py` + `inspect-media`/`media-query` (UMIL); kanıt: `docs/evidence/umil-comparative-2026-12.json`.
- `engine/diagnostics.py` (`doctor`/`benchmark`), `engine/fixtures.py` (CI-safe test fixture), `crop_y`, light-leak kazancı.
- Astra analizi → `.opencode/skills/edit-craft-rules/SKILL.md` + `docs/pack-compatibility.md`.
- Üretümler: ROSES_v004 (final), ASPECT_v001 (1:1 genellik), VICE_v004 (flaş 4→2).

## Doğrulanmış sonuçlar

- Yerel: 41/41 test geçiyor (37 motor + 4 yeni: registry kanıtı, insight, Premiere wrapper sözleşme).
- CI: yeşil koşu (56 sn) — media bağımlı sözleşmeler runner'da dürüstçe skip; GL testi GL'siz ortamda skip.
- `doctor` gerçek yetenek raporu; `benchmark` ölçüleri: CPU grade 508 ms/kare → GL 42 ms (12×), semantik 901 ms/kare.

## Bir sonraki oturum için

1. VICE_v005 QA'sını tamamla (yukarıdaki madde 1).
2. İstenirse: packs için aile bazlı özgün efekt geliştirmeleri (`docs/pack-compatibility.md` tablosu), timeline v2 (nested/multi-track) tasarımı, Premiere adapter mock derinleştirme.
3. Yeni üretim/revizyonlarda `feedback.md` formatını ve `resources evidence`'ı kullan.
