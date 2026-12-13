---
name: gpu-render-optimization
description: Yerel NVENC önizlemesi, OpenCL efektleri, CPU yedeği ve render performans ölçümü.
---

Önce `preview` çalıştır. `qa.json.encoder`, `prism.gpu_frames`, `cpu_frames`, `elapsed_s` ve kare sayısını oku. Ölçümün ölçeğini ve ses/QA maliyetini yaz. Donanım dekodu, OpenCL, NVENC ve Remotion farklı aşamalardır.

Sadece yerel, sabit `engine/prism.cl` kullanılabilir. `prism.backend()` eşdeğer CPU örneğini kontrol eder; CPU farkını ve aygıtı ölç. Kodlayıcı ön testi başarısızsa x264 kullanılır. Kritik görsel kararı farklı çözünürlükteki süre farkına dayandırma. Final `render` sonucunda tam decode, renk etiketleri ve ses piklerini incele.

Kavram başvurusu: iart-ai shader-glsl (GLSL çalıştırılmaz), `library/references/README.md`.
