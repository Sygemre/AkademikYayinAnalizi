/* uygulama.js - bütün sayfalarda kullanılan küçük davranışlar */
(function () {
  "use strict";

  // --- Küçük ekranda menüyü aç / kapat ---------------------------------
  const kenar = document.querySelector(".kenar");
  document.querySelectorAll("[data-menu]").forEach((dugme) =>
    dugme.addEventListener("click", () => kenar.classList.toggle("acik")));
  document.addEventListener("click", (olay) => {
    if (kenar && kenar.classList.contains("acik") &&
        !kenar.contains(olay.target) && !olay.target.closest("[data-menu]")) {
      kenar.classList.remove("acik");
    }
  });

  // --- Silme gibi geri alınamayan işlemlerde onay ------------------------
  document.addEventListener("submit", (olay) => {
    const mesaj = olay.target.dataset.onay;
    if (mesaj && !window.confirm(mesaj)) olay.preventDefault();
  });

  // --- SQL kodunu panoya kopyala -----------------------------------------
  document.addEventListener("click", (olay) => {
    const dugme = olay.target.closest(".kopyala");
    if (!dugme) return;
    const kod = dugme.closest(".sql-blok").querySelector("pre").innerText;
    navigator.clipboard.writeText(kod).then(() => {
      const eski = dugme.textContent;
      dugme.textContent = "Kopyalandı";
      setTimeout(() => (dugme.textContent = eski), 1500);
    });
  });

  // --- "Yazarak ara" bileşeni --------------------------------------------
  // <div class="ara" data-tur="yazar"> içinde gizli kimlik alanı + metin kutusu + sonuç listesi
  function araKur(kap) {
    const metin = kap.querySelector(".ara-metin");
    const deger = kap.querySelector(".ara-deger");
    const liste = kap.querySelector(".ara-liste");
    let zamanlayici = null, sonIstek = 0;
    if (deger.value) metin.classList.add("secildi");

    const kapat = () => { liste.classList.remove("acik"); liste.innerHTML = ""; };

    function goster(kayitlar) {
      liste.innerHTML = "";
      if (!kayitlar.length) {
        const bos = document.createElement("div");
        bos.className = "list-group-item text-secondary";
        bos.textContent = "Eşleşen kayıt bulunamadı";
        liste.appendChild(bos);
      }
      kayitlar.forEach((k) => {
        const satir = document.createElement("button");
        satir.type = "button";
        satir.className = "list-group-item list-group-item-action";
        satir.textContent = k.metin;
        if (k.ek) {
          const ek = document.createElement("small");
          ek.textContent = k.ek;
          satir.appendChild(ek);
        }
        satir.addEventListener("click", () => {
          deger.value = k.id;
          metin.value = k.metin;
          metin.classList.add("secildi");
          kapat();
        });
        liste.appendChild(satir);
      });
      liste.classList.add("acik");
    }

    metin.addEventListener("input", () => {
      deger.value = "";                       // yazı değişti: önceki seçim geçersiz
      metin.classList.remove("secildi");
      clearTimeout(zamanlayici);
      const q = metin.value.trim();
      if (q.length < 2) { kapat(); return; }
      zamanlayici = setTimeout(() => {
        const istek = ++sonIstek;
        fetch(`/api/ara/${kap.dataset.tur}?q=${encodeURIComponent(q)}`)
          .then((y) => y.json())
          .then((kayitlar) => { if (istek === sonIstek) goster(kayitlar); })
          .catch(kapat);
      }, 220);
    });
    metin.addEventListener("keydown", (olay) => { if (olay.key === "Escape") kapat(); });
    document.addEventListener("click", (olay) => { if (!kap.contains(olay.target)) kapat(); });
  }
  document.querySelectorAll(".ara").forEach(araKur);
})();
