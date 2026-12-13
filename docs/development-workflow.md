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
2. `python -m unittest discover -s engine` — 41 sözleşme (media bağımlı olanlar fixture yokken skip).
3. `python engine/studio.py doctor|benchmark` — yeni backend eklerken önce/sonra ölçüm.
4. Render sonrası `qa.json` + `compare` — teknik kapı [engine/QUALITY.md](../engine/QUALITY.md), yaratıcı kapı [creative-review.md](creative-review.md).
5. GitHub Actions `ci.yml` — audit + testler; runner'da GPU/Adobe yoktur, ilgili testler dürüstçe skip edilir ve bu raporlanır.

## Dallar ve commit

- `main` doğrulanmamış bozulma kabul etmez: CI yeşil olmadan merge yok.
- Anlamlı işler ayrı branch/PR ile; tek commit'te ilgisiz büyük değişiklik birleştirme. Commit mesajı *neyi ve nedeni* yazsın.
- Force push / kontrolsüz reset / kullanıcı değişikliğinin üzerine yazma yok. Gerekiyorsa `git revert`.
- `CODEOWNERS` inceleme sahipliğini tanımlar. (GitHub Free private planda branch protection sınırlı olabilir; yapılabildiğinde `main` için required status check önerilir.)

## Release

Her başarılı commit dağıtılmaz. Sürüm işareti (ör. `v0.1.0`) yalnız tamamlanmış, QA'lı bir üretim eşiğinde; checksum + changelog ile. Yayınlama kullanıcı yetkisiyle.

## Çok-ajan çalışması

- Görev sahipliği: çalışan ajan işi `CONTINUE.md` "Aktif görevler"e yazar; başka ajan o satırı devraldığında devir notu ekler.
- İzolasyon: aynı anda büyük işler yapan ajanlar ayrı branch/worktree kullanır; `renders/`, `previews/`, `cache/` yazışları iş adıyla ayrılır (`render` sürümleri çakışmaz).
- Çakışma: ortak dosya (`CONTINUE.md`, registry, docs) değişikliklerinde son yazan değil, son doğrulayan kazanır — önce `git pull --rebase`, sonra test.
- Ajanlar yalnız işe yarar teknik sonuç ve karar gerekçesi kaydeder; özel muhakeme dökümü veya gizli veri repoya girmez.

## Bağlam verimliliği

Yeni model/katılımcı sırasıyla: `CONTINUE.md` (durum) → görev dokümanı (`docs/` altından ilgili olan) → yalnız ilgili kaynak kodu. Büyük çıktılar (analiz JSON'ları, manifest'ler) dosya referansı olarak okunur; `media-query`/`resources` gibi sınırlı sorgular bağlamı şişirmeden derinleşmeyi sağlar. Üçüncü taraf ağaçlar (`vendor/`, `mcp/`) bağlama yüklenmez; yalnız kayıt ve gerekli dosya parçaları okunur.
