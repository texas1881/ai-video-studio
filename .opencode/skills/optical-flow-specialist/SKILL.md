---
name: optical-flow-specialist
description: Yavaş çekimde optical flow gereksinimini belirleme, ghosting ve hareket telafisi kusurlarını inceleme.
---

- Gerçek FPS ve `diff(curve)*kaynak_kare_sayısı` ile gerektiği kadar örnekle. Her adım en az bir kare ise önce `nearest` kullan. Ara kare gereken aralıkta kesme varsa önce böl.
- Aynı kısa bölgede `nearest` ve `flow` çıktısını eş karelerle karşılaştır. `picture.tween` çift yönlü Farnebäck kullanır; sahne sıçraması ve tutarsız alanda yakın kareye döner. `tracking.flow_fallbacks` örnek sayısıdır.
- Jant, saç, HUD ve öndeki hızlı kenarlarda gerilme varsa rampayı daralt veya kaynak kadansına dön. `blend` çift konturu gizlemez. RIFE ağırlığı veya donanım desteği doğrulanmadan kullanıldığını yazma.
