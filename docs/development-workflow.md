# Geliştirme çalışma akışı — kapılar, dallar, çok-ajan

Bu belge agentic geliştirme disiplinini tanımlar. Amaç yaratıcı özgürlüğü kısıtlamak değil; hatalı değişiklik, regresyon ve kontrolsüz davranışı önlemektir. İlkeler [AGENTS.md](../AGENTS.md); teknik detaylar [architecture.md](architecture.md).

## Risk tabanlı onay kapıları

| Seviye | Örnekler | Kapı |
|---|---|---|
| **Otonom** | proje içi kod/efekt, plan revizyonu, test ekleme, docs, yerel render | sürekli doğrulama: `audit_repo.py --staged` + ilgili testler + gerçek çıktı kanıtı (QA/compare). Değişiklik geri alınabilir olmalı. |
| **Ek kontrol** | geniş refactor, veri şeması uyumsuzluğu, bağımlılık değişimi, yeni model ağırlığı | önce mimari karar kaydı (`docs/journal`), karşılaştırmalı ölçüm, sonra uygulama; kritikse kullanıcıdan onay. |
| **Kullanıcı onayı** | sistem müdahalesi (Adobe onarımı vb.), ücretli işlem, özel veri aktarımı, yayınlama/release, Git geçmişinin yeniden yazılması, kullanıcı verisi silme | açık onay şart. Ajanın kendi kalite kapısı bunun yerine geçmez. |

**Kural:** başarısız testi silerek, eşikleri gerekçesiz gevşeterek veya korumayı aşarak ilerleme yok. Bir değişiklik "çalışıyor" iddiası için: çalışan komut + ölçülen çıktı + kalan uyarılar yazılır.

## Kalite kapıları (otomatik)

1. `python scripts/audit_repo.py --staged` — sır/taşınabilirlik/yük denetimi (CI'da da koşar).
2. `python -m unittest discover -s engine` — sentetik sözleşmeler ve mevcutsa yerel prodüksiyon testleri.
3. `python engine/studio.py doctor|benchmark` — yeni backend eklerken önce/sonra ölçüm.
4. Render sonrası `qa.json` + `compare` — teknik kapı [engine/QUALITY.md](../engine/QUALITY.md), yaratıcı kapı [creative-review.md](creative-review.md).
5. GitHub Actions `ci.yml` — audit + testler; runner'da GPU/Adobe yoktur, ilgili testler dürüstçe skip edilir ve bu raporlanır.

## Dallar ve commit

- `main` doğrulanmamış bozulma kabul etmez: CI yeşil olmadan merge yok.
- Anlamlı işler ayrı branch/PR ile; tek commit'te ilgisiz büyük değişiklik birleştirme. Commit mesajı *neyi ve nedeni* yazsın.
- Force push / kontrolsüz reset / kullanıcı değişikliğinin üzerine yazma yok. Gerekiyorsa `git revert`.
- `main-review` PR, çözülen konuşmalar ve güncel dalda `audit & syntax` ile `unit & contract tests` sonuçlarını zorunlu tutar. Tek katılımcılı depoda zorunlu incelemeci sayısı 0. `CODEOWNERS` inceleme sahipliğini tanımlar.
- `python scripts/install_hooks.py` ile yerel pre-push kurulur. Yeni dalda origin/main sonrası tüm commit ağaçları kontrol edilir. Bu yerel yardımcı sunucu denetiminin veya kullanıcı onayının yerini tutmaz.
- Geçiş: eski klonlarda dal değiştirmeden veya merge etmeden önce `projects/`, `assets/`, `library/`, `opencode.json` ve yerel skill betiklerini çalışma ağacı dışında yedekle. Bu değişiklik eski Git nesnelerini temizlemez.

## Release

`prepare-source` yalnız `main` üzerinden elle çalışır. Test sonrası denetlenen commit'in `engine/` ve `scripts/` kaynaklarını ve `REVISION` kaydını sabit zamanlı ZIP'e yazar, baytları ve SHA-256'yı doğrular. Yedi günlük Actions artefaktıdır. Etiket, GitHub Release ve yayın oluşturmaz. Eski workflow devre dışı; yeni tanım main'e alındıktan sonra etkinleştirilmeli.

## Çok-ajan çalışması

- Görev sahipliği: çalışan ajan işi `CONTINUE.md` "Aktif görevler"e yazar; başka ajan o satırı devraldığında devir notu ekler.
- İzolasyon: aynı anda büyük işler yapan ajanlar ayrı branch/worktree kullanır; `renders/`, `previews/`, `cache/` yazışları iş adıyla ayrılır (`render` sürümleri çakışmaz).
- Çakışma: ortak dosya (`CONTINUE.md`, registry, docs) değişikliklerinde son yazan değil, son doğrulayan kazanır — önce `git pull --rebase`, sonra test.
- Ajanlar yalnız işe yarar teknik sonuç ve karar gerekçesi kaydeder; özel muhakeme dökümü veya gizli veri repoya girmez.

## Bağlam verimliliği

Yeni model/katılımcı sırasıyla: `CONTINUE.md` (durum) → görev dokümanı (`docs/` altından ilgili olan) → yalnız ilgili kaynak kodu. Büyük çıktılar (analiz JSON'ları, manifest'ler) dosya referansı olarak okunur; `media-query`/`resources` gibi sınırlı sorgular bağlamı şişirmeden derinleşmeyi sağlar. Üçüncü taraf ağaçlar (`vendor/`, `mcp/`) bağlama yüklenmez; yalnız kayıt ve gerekli dosya parçaları okunur.
