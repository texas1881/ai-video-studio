# Adobe entegrasyonu — durum

Bu belge Adobe/Premiere tarafındaki mevcut durumu ve teknik kayıtları tutar. Bu bir kalıcı yasak değil; koşullar doğrulanınca entegrasyon geliştirilebilir. Sistem müdahaleleri (onarım, güncelleme, güvenlik ayarı) kullanıcı onayı gerektirir.

## Bileşenler

| Parça | Yer | Durum |
|---|---|---|
| Premiere MCP v1.32.0 ağacı | `mcp/premiere-pro/` | kaynak kodu mevcut (upstream deposunun tam kopyası, kendi belgeleriyle) |
| AE MCP ağacı | `mcp/after-effects/` | kaynak kodu mevcut |
| MCP başlatıcı | `scripts/premiere.mjs` | UXP token'ını DPAPI ile çözüp yerel sunucuyu başlatır; yetki profili sabit (`inspect,edit,export,filesystem`) |
| Doğrudan köprü denemeleri | `scripts/premiere-direct.py`, `scripts/premiere-qa.mjs` | geçmiş teşhis/QA araçları |
| Yapılandırma | `opencode.json`, `config/` | `premiere-uxp.dpapi` şifreli token; `.bak` dosyaları önceki profiller |
| Kurucu paketleri | `downloads/*.zxp`, `downloads/*.ccx` | ham indirme arşivleri |

## Bilinen engeller (son doğrulanmış denemeler)

- `Adobe Premiere Pro.exe` ve `Adobe Media Encoder.exe` Authenticode kontrolünde **HashMismatch**.
- CEP/UPIA hata kodları: `AdminPrivilegeFailed`, `-630` (exchangeLaunchElevateServer), `-642` (UPIA iletişim zaman aşımı).
- UXP token hiç aktifleşmedi.

Dosya bütünlüğü sorunu, lisans durumu ve MCP protokol sorunları birbirinden ayrı konulardır; birinin çözümü diğerini çözmez. Bütünlüğü doğrulanamayan çalıştırılabilir dosyalara kimlik bilgisi veya token gönderilmez.

## Doğrulanmış / doğrulanmamış

- **Doğrulanmadı:** canlı Premiere bağlantısı, native export, Adobe üzerinde FCP XML/EDL import.
- **Plan düzeyinde mevcut:** bağımsız motor JSON zaman çizelgesi, ayrı TXT katmanları (şeffaf PNG), CC varlıkları (LUT/.3dl/CDL), SFX stem'leri, ara codec çıktıları — Adobe tarafında açılabilirlik canlı test edilmedi.
- **Yerel üretim bağımsızdır:** FFmpeg/Python/Remotion hattı Adobe olmadan tam çalışır; ana render motorudur.

## Sonraki adımlar (koşullu)

1. Kullanıcı onayıyla çalıştırılabilir dosya bütünlüğünü güvenilir bir ortamda yeniden doğrula (Adobe onarımı/üncellemeden önce teşhis).
2. Bağlantı sağlarsa `verify_premiere_connection` → en küçük okuma araçlarıyla sınamayı sürdür.
3. Interchange'i önce tek yönlü (motor → FCP XML/PNG sekansı) test et; açılabilirliği kanıtlamadan "uyumlu" deme.
