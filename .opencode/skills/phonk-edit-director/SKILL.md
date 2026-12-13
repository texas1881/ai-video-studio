---
name: phonk-edit-director
description: Phonk, hardstyle ve AMV müzik kurgusunda drop, boşluk, bass vurgusu ve SFX zamanlaması.
---

1. `music.json` içinde en az iki cümlede onset aralıklarını karşılaştır. Yarım/çift tempo için aynı iki ölçüye iki grid oturt. `downbeat_candidates_4_4` ve `candidate:drop` yalnız hipotezdir; bas, perküsyon ve hareket tepesini kontrol et.
2. `--direction phonk` veya `hardstyle` ile seçki yap. Drop öncesi daha uzun planı tut, ilk güçlü darbeyi tek bir kamera tepkisine ayır. İkinci darbeyi kontrast için boş bırak. AMV'de çizgi kenarlarına flow verme.
3. `director.sfx(id,frame,fps,db)` ile temas anını hizala. Kuyruk bir sonraki cümleyi örterse kısalt. Müzik kırpıldıysa vuruşları `at-in` kadar taşı. `qa.json.cut_beat_offsets`, `flash_screen`, LUFS ve true peak'i incele.

Başvuru: `library/references/qiyascc/motion-sound-design.txt`, `library/references/vidmoat/music-video-editor.txt`. Atıf: `library/references/README.md`.
