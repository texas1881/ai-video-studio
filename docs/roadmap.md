# Yol haritası — henüz uygulanmamış fikirler

Bu belge **değerlendirme aşamasındaki** fikirleri listeler. Buradaki hiçbir madde mevcut yetenek olarak sunulmaz; mimari dokümanlarda özellik gibi geçmez. Öncelikler gerçek ihtiyaç, kanıt ve maliyetle yeniden değerlendirilir.

> **Durum notu (2026-12):** Medya zekâsı katmanı artık **sınırlı biçimde uygulandı** — `engine/insight.py` (kanıt damgalı, sorgulanabilir zaman kodlu temsil) + `inspect-media`/`media-query`. Karşılaştırmalı test kanıtı `docs/evidence/umil-comparative-2026-12.json`. Aşağıdaki UMIL maddesindeki ileri fikirler (Video-RAG, scene graph, QA-VPA) hâlâ değerlendirilmektedir.

## Mimari fikirler

- **Universal Timeline IR**: farklı kaynak plan formatlarını (JSON plan, FCP XML, EDL, OTIO benzeri) ortak bir ara temsile indirgeme. Değerlendirme: OpenTimelineIO'nun veri modeli incelemesi; ancak mevcut plan şeması tek gerçek olduğundan ekleme maliyeti ölçülmeli.
- **Node tabanlı render graph**: efekt zincirinin bağımlılık grafiği olarak planlanması (önbellek/paralellik için). Şu an doğrusal akış yeterli.
- **Universal Backend Registry / donanım soyutlama**: backend seçimini tek merkezden yönetme. Kısmi karşılığı `registry.py` (kaynaklar) ve `lens/prism/rife` fallback kayıtlarıdır.
- **Universal Media Intelligence Layer (UMIL)**: video/ses desteği olmayan modeller için zaman kodlu anlamsal medya temsilleri (Video RAG, scene graph, OCR, uzman modeller). Henüz mimarisi belirlenmedi; gerçek model yetenekleri ve maliyet ölçülecek.

## Teknik boşluklar

- SAM 2 / gelişmiş video segmentasyonu (PyTorch bağımlılığı yok; ONNX benzeri hafif alternatifler araştırılabilir).
- Geometrik derinlik tahmini (mevcut `TemporalMatte` ve sınıf maskesi derinlik değildir).
- Pratik-RIFE Python paketi, gelişmiş vektör tabanlı motion blur (RSMB benzeri).
- Cross-platform doğrulama (mevcut hedef Windows; kod yolları taşınabilir ama test edilmedi).
- Alight Motion tam uyumluluğu, kapalı AE eklenti zincirlerinin görsel eşdeğeri (birebir kopyalama lisans nedeniyle yapılmaz).
- Profesyonel estetik otomatik değerlendirmesi (yaratıcı kalite hâlâ insan incelemesi).

## Araştırma adayları (bağımlılık değil)

MLT, Kdenlive, OpenTimelineIO, libopenshot, GStreamer, Natron, Blender, AbsentMotion, GL Transitions, Remotion efekt modelleri ve agentic video editing projeleri. Bunlar referanstır; körü körüne kopyalanmaz.

## Araştırma kayıt yerleri

Kalıcı araştırma çıktıları `library/references/` (lisanslı metinler) ve `library/skill-sources.json` (kaynak kimlikleri). Geçici denemeler `cache/` veya `docs/journal/` özetidir; tamamlanmış özellik izlenimi verilmez.
