# Kaynak ve paket yönetimi

Üçüncü taraf girdilerin (editör paketleri, AE presetleri, Alight XML, shader, LUT, CC, TXT, SFX, overlay, font, model, skill, MCP sunucusu, render backend'i) nasıl ekleneceğini ve izleneceğini anlatır. İlkeler [AGENTS.md](../AGENTS.md) içinde; motor ayrıntısı [architecture.md](architecture.md) içindedir.

## Klasör rolleri

| Dizin | Rol | Değişmezlik |
|---|---|---|
| `vendor/collections/` | kullanıcının sağladığı ham koleksiyonlar (editör paketleri, kit'ler) | orijinal baytlar korunur |
| `vendor/repos/` | üçüncü taraf kaynak depoları (skill setleri vb.) | upstream hâliyle |
| `downloads/` | internetten inen ham arşivler (zip/rar/7z, kurucu paketleri) | indirildiği hâliyle |
| `downloads/staging/<id>/` | çıkarılmış/çözümlenmiş üyeler (`<sha256>.bin`) + `inventory.json` | içerik adresli, yeniden üretilebilir |
| `library/` | yönetilen katalog: üretim tarafı kayıtlar, `registry.json`, lisans/atıf | kayıtlı hash'lerle |
| `assets/` | planların doğrudan kullandığı üretim medyası | plan hash'i korur |
| `tools/` | taşınabilir araçlar + model ağırlıkları | sürümlü |
| `cache/` | yeniden üretilebilir geçici veriler | silinebilir |

## Kayıt defteri — `library/registry.py`

Her kaynak bir **grup**tur: kimlik, tür, yol, köken, hash'li dosya manifesti, lisans özeti, ham arşivleri, kullanım izleri ve yaşam döngüsü aşamaları.

Yaşam döngüsü (aşamalar kanıtla ilerler):

| Aşama | Kanıt |
|---|---|
| `received` | baytlar çalışma alanında ve hash'li |
| `analyzed` | envanter/inceleme çıktısı var (`downloads/staging/<id>/inventory.json` vb.) |
| `adapted` / `usable-with-credit` | türetilmiş ürün var (dönüştürülmüş parametre veya izinli varlık) |
| `production-verified` | proje planları/anlık görüntüleri o türetilmiş ürünü referans alıyor (otomatik taranır) |
| `blocked` | haklar veya güvenlik çözülmedi; üretimde kullanılmaz |

```powershell
& $py engine/studio.py resources status            # tüm gruplar + aşamalar
& $py engine/studio.py resources scan              # kayıtlı olmayan yeni kaynaklar
& $py engine/studio.py resources ingest <yol> [--kind ...] [--no-analyze]
& $py engine/studio.py resources verify <id>       # manifest hash sapması denetimi
```

## Yeni paket / koleksiyon ekleme

1. Ham dosyaları `vendor/collections/<ad>/` veya `downloads/` altına koy (orijinali değiştirme).
2. `resources scan` ile göründüğünü doğrula, sonra `resources ingest vendor/collections/<ad>`.
3. Koleksiyonlar için inceleme `engine/packs.py` üzerinden otomatik çalışır: güvenli arşiv açma (dizin gezintisi, rezerve ad, sembolik bağlantı, şifreli üye, aşırı sıkıştırma reddi), RIFX (FFX/AEP) ayrıştırma, sayısal parametre çıkarımı. Hiçbir dosya çalıştırılmaz.
4. `downloads/staging/<id>/inventory.json` her üye için durum üretir: `adapted` (sayısal dönüşüm uygulandı), `usable-with-credit` (atıfla üretimde kullanılabilir), `reference-only`, `blocked`, `unsupported`. Dönüşüm `loss` alanları neyin kopyalanmadığını yazar.
5. Üretimde kullanıldığında aşama otomatik yükselir; elden güncelleme gerekmez. Yeni bir paket motor veya belge düzenlemesi gerektirmez — gerekirse `packs.adapt()` için yeni bir dönüşüm kaydı eklenir (yalnız gerçek preset sözleşmesi doğrulandıysa).

## Diğer kaynak türleri

- **LUT/CC:** dosyayı `library/looks/` altına al, `library/looks/sources.json`'a URL/lisans/hash satırı ekle; `engine/color.py` format sınırlarını (`.cube` 2–65³, sınırlı `.3dl`, tek ASC CDL) karşılamalı. Karşılaştırmalı render ile doğrula.
- **SFX/overlay/font:** üretimde kullanılacaksa `assets/` altına (planların görebildiği tek yer), atıfı `library/*/sources.json`'a yaz. Ücretsiz indirme ≠ yeniden dağıtım hakkı.
- **Model:** ağırlıkları `tools/<ad>/` altına al + lisans dosyasını sakla; motor modülünde tek giriş noktası (`semantic.py`, `rife.py` örneğindeki gibi) + fallback + ölçüm kanıtı. `registry`'ye `kind:"model"` olarak kaydet.
- **Skill:** `.opencode/skills/<ad>/SKILL.md` (yüklenebilir uzmanlık). Kaynak depo izleri `library/skill-sources.json`'da kalır; lisansı belirsiz depolardan kopyalama.
- **Shader:** kapalı kaynak koddan derlenen modül (`lens.py`/`prism.cl` gibi). Planlardan shader kodu yükleme; CPU fallback ve fark ölçümü ekle.
- **Render backend'i:** `picture.frames`/`render.encoder` sözleşmesine uyan sağlayıcı + `validate` listesine giriş + benchmark/test.
- **MCP sunucusu:** `mcp/<ad>/` altına; `opencode.json` yalnız çalışma zamanı gerektiren sunucuları işaretler. Üçüncü taraf depo kendi AGENTS/CLAUDE dosyalarını taşıyabilir — bunlar yalnız o klasör için geçerlidir.

## Lisans kuralları (özet)

Kaynak kimliği, üretici, sürüm/hash, lisans metni ve kullanım hakkı **etkinleştirmeden önce** kaydedilir. İzinli kişisel/video üretimi kullanımı gereksiz engellenmez; yeniden dağıtım hakkı varsayılmaz. Hakları doğrulanamayanlar `blocked` kalır ve hiçbir teslimde kullanılmaz. Ham indirme arşivleri grupların `archives` alanında izlenir; içerik doğrulanmadan kopya silinmez.
