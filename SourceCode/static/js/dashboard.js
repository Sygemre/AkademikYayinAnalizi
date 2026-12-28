/* dashboard.js - Dashboard'daki KPI ve grafikleri /api/dashboard yanıtından çizer.
   Sayfada sabit veri yoktur: filtre her değiştiğinde sunucu SQL sorgularını yeniden çalıştırır. */
(function () {
  "use strict";
  const form = document.getElementById("filtre");
  const pano = document.getElementById("pano");
  const grafikler = document.getElementById("grafikler");
  const hata = document.getElementById("hata");
  const bos = document.getElementById("bos");
  const ERISIM_RENK = JSON.parse(pano.dataset.erisimRenkleri);
  const ERISIM_SIRASI = ["Elmas", "Altın", "Hibrit", "Yeşil", "Bronz", "Kapalı"];
  const sayi = AYA.sayi;

  const tabloAlani = (id) => document.getElementById(id).closest(".grafik-karti").querySelector(".tablo-alani");
  const yuzde = (n) => (n === null || n === undefined ? "–" : "%" + sayi(n));

  let sonIstek = 0;
  function yukle() {
    const istek = ++sonIstek;          // arka arkaya filtre değişirse yalnızca son yanıt çizilir
    pano.classList.add("yukleniyor");
    hata.classList.add("d-none");
    const secim = new URLSearchParams(new FormData(form));
    // Seçili filtreler adrese de yazılır: sayfa yenilense ya da bağlantı paylaşılsa bile aynı görünüm açılır
    const dolu = new URLSearchParams([...secim].filter(([, deger]) => deger !== ""));
    history.replaceState(null, "", location.pathname + (dolu.toString() ? "?" + dolu : ""));
    fetch("/api/dashboard?" + secim)
      .then((y) => { if (!y.ok) throw new Error(y.status); return y.json(); })
      .then((v) => { if (istek === sonIstek) ciz(v); })
      .catch(() => { if (istek === sonIstek) hata.classList.remove("d-none"); })
      .finally(() => { if (istek === sonIstek) pano.classList.remove("yukleniyor"); });
  }

  function ciz(v) {
    const k = v.kpi;
    // ---- KPI kutuları ----
    const kpi = (ad, metin) => (pano.querySelector(`[data-kpi="${ad}"]`).textContent = metin);
    kpi("YayinSayisi", sayi(k.YayinSayisi));
    kpi("ToplamAtif", sayi(k.ToplamAtif));
    kpi("OrtalamaAtif", sayi(k.OrtalamaAtif));
    kpi("AcikErisimOrani", yuzde(k.AcikErisimOrani));
    kpi("UluslararasiYayin", sayi(k.UluslararasiYayin));
    kpi("YazarSayisi", sayi(k.YazarSayisi));
    kpi("KurumSayisi", sayi(k.KurumSayisi));
    kpi("DergiSayisi", sayi(k.DergiSayisi));
    kpi("EnCokYayinYapilanAlan", k.EnCokYayinYapilanAlan || "–");
    document.getElementById("kpi-donem").textContent = `${v.filtre.bas}–${v.filtre.bit} dönemi`;
    document.getElementById("kpi-uluslararasi").textContent = k.YayinSayisi
      ? `yayınların ${yuzde(Math.round(1000 * k.UluslararasiYayin / k.YayinSayisi) / 10)} kadarı` : " ";

    const veriYok = !k.YayinSayisi;
    bos.classList.toggle("d-none", !veriYok);
    grafikler.classList.toggle("d-none", veriYok);
    if (veriYok) return;

    // ---- 1) Yıllara göre yayın sayısı (sütun) ----
    AYA.sutun("g-yillik_yayin", v.yillik_yayin.map((s) => s.Yil), v.yillik_yayin.map((s) => s.YayinSayisi), "Yayın");
    AYA.tablo(tabloAlani("g-yillik_yayin"), ["Yıl", "Yayın sayısı"], v.yillik_yayin.map((s) => [String(s.Yil), s.YayinSayisi]));

    // ---- 2) Yıllara göre alınan atıf (çizgi) ----
    AYA.cizgi("g-yillik_atif", v.yillik_atif.map((s) => s.Yil), v.yillik_atif.map((s) => s.AlinanAtif), "Alınan atıf");
    AYA.tablo(tabloAlani("g-yillik_atif"), ["Yıl", "Alınan atıf"], v.yillik_atif.map((s) => [String(s.Yil), s.AlinanAtif]));

    // ---- 3) Alanlara göre yayın sayısı (yatay çubuk) ----
    AYA.yatay("g-alan_dagilimi", v.alan_dagilimi.map((s) => s.AlanAdi), v.alan_dagilimi.map((s) => s.YayinSayisi), "Yayın",
      (i) => `Ortalama atıf: ${sayi(v.alan_dagilimi[i].OrtalamaAtif)}`);
    AYA.tablo(tabloAlani("g-alan_dagilimi"), ["Alan", "Yayın sayısı", "Ortalama atıf"],
      v.alan_dagilimi.map((s) => [s.AlanAdi, s.YayinSayisi, s.OrtalamaAtif]));

    // ---- 4) Erişim türü dağılımı (bölümlü çubuk) ----
    erisimCiz(v.erisim_dagilimi);

    // ---- 5) En çok yayın yapan kurumlar (yatay çubuk) ----
    AYA.yatay("g-kurumlar", v.kurumlar.map((s) => s.KurumAdi), v.kurumlar.map((s) => s.YayinSayisi), "Yayın",
      (i) => `Ortalama atıf: ${sayi(v.kurumlar[i].OrtalamaAtif)}`);
    AYA.tablo(tabloAlani("g-kurumlar"), ["Kurum", "Yayın sayısı", "Ortalama atıf"],
      v.kurumlar.map((s) => [s.KurumAdi, s.YayinSayisi, s.OrtalamaAtif]));

    // ---- 6) İş birliği yapılan ülkeler (yatay çubuk) ----
    AYA.yatay("g-ulkeler", v.ulkeler.map((s) => s.UlkeAdi), v.ulkeler.map((s) => s.OrtakYayinSayisi), "Ortak yayın");
    AYA.tablo(tabloAlani("g-ulkeler"), ["Ülke", "Ortak yayın sayısı"], v.ulkeler.map((s) => [s.UlkeAdi, s.OrtakYayinSayisi]));

    // ---- 7) Yıllara göre açık / kapalı erişim (yığılmış sütun) ----
    AYA.cokSerili("g-yillik_erisim", v.yillik_erisim.map((s) => s.Yil), [
      { ad: "Açık erişim", veri: v.yillik_erisim.map((s) => s.AcikErisim), renk: AYA.RENK.mavi },
      { ad: "Kapalı erişim", veri: v.yillik_erisim.map((s) => s.KapaliErisim), renk: AYA.RENK.gri },
    ], true);
    AYA.tablo(tabloAlani("g-yillik_erisim"), ["Yıl", "Açık erişim", "Kapalı erişim"],
      v.yillik_erisim.map((s) => [String(s.Yil), s.AcikErisim, s.KapaliErisim]));

    // ---- 8) Atıf sayısı dağılımı (histogram) ----
    const araliklar = v.atif_histogrami.map((s) => s.Aralik.split("|")[1] + " atıf");
    AYA.sutun("g-atif_histogrami", araliklar, v.atif_histogrami.map((s) => s.YayinSayisi), "Yayın");
    AYA.tablo(tabloAlani("g-atif_histogrami"), ["Atıf aralığı", "Yayın sayısı"],
      v.atif_histogrami.map((s, i) => [araliklar[i], s.YayinSayisi]));

    // ---- 9) Alan x Yıl ısı haritası ----
    isiCiz(v.isi_haritasi, v.filtre);

    // ---- 10) Şehirlerin coğrafi dağılımı (kabarcık) ----
    sehirCiz(v.sehirler);
  }

  function erisimCiz(satirlar) {
    const kap = document.getElementById("g-erisim_dagilimi");
    const sirali = ERISIM_SIRASI.map((t) => satirlar.find((s) => s.ErisimTuru === t)).filter(Boolean);
    kap.innerHTML = "";
    const cubuk = document.createElement("div");
    cubuk.className = "bolumlu-cubuk";
    cubuk.setAttribute("role", "img");
    cubuk.setAttribute("aria-label", sirali.map((s) => `${s.ErisimTuru} %${sayi(s.Yuzde)}`).join(", "));
    const liste = document.createElement("div");
    liste.className = "bolum-listesi";
    sirali.forEach((s) => {
      const renk = ERISIM_RENK[s.ErisimTuru] || AYA.RENK.gri;
      const bolum = document.createElement("div");
      bolum.style.cssText = `flex: ${s.YayinSayisi} 1 0; background: ${renk}`;
      bolum.title = `${s.ErisimTuru}: ${sayi(s.YayinSayisi)} yayın (%${sayi(s.Yuzde)})`;
      cubuk.appendChild(bolum);
      const madde = document.createElement("div");
      madde.innerHTML = `<div class="ad"><i style="background:${renk}"></i></div><div class="deger"></div>`;
      madde.querySelector(".ad").append(s.ErisimTuru);
      madde.querySelector(".deger").innerHTML = `%${sayi(s.Yuzde)} <small>· ${sayi(s.YayinSayisi)} yayın</small>`;
      liste.appendChild(madde);
    });
    kap.append(cubuk, liste);
    const not = document.createElement("p");
    not.className = "small text-secondary mt-3 mb-0";
    not.textContent = "Elmas: ücretsiz açık dergi · Altın: ücretli açık dergi · Hibrit: abonelikli dergide açık makale · " +
      "Yeşil: açık arşiv kopyası · Bronz: lisanssız ücretsiz okuma";
    kap.appendChild(not);
    AYA.tablo(tabloAlani("g-erisim_dagilimi"), ["Erişim türü", "Yayın sayısı", "Pay (%)"],
      sirali.map((s) => [s.ErisimTuru, s.YayinSayisi, s.Yuzde]));
  }

  function isiCiz(satirlar, filtre) {
    const kap = document.getElementById("g-isi_haritasi");
    const yillar = [];
    for (let y = filtre.bas; y <= filtre.bit; y++) yillar.push(y);
    const alanlar = {};
    satirlar.forEach((s) => {
      (alanlar[s.AlanAdi] = alanlar[s.AlanAdi] || { toplam: 0 })[s.Yil] = s.YayinSayisi;
      alanlar[s.AlanAdi].toplam += s.YayinSayisi;
    });
    const adlar = Object.keys(alanlar).sort((a, b) => alanlar[b].toplam - alanlar[a].toplam);
    const enCok = Math.max(1, ...satirlar.map((s) => s.YayinSayisi));

    const t = document.createElement("table");
    t.className = "isi";
    const bas = t.createTHead().insertRow();
    bas.appendChild(document.createElement("th"));
    yillar.forEach((y) => { const th = document.createElement("th"); th.textContent = y; bas.appendChild(th); });
    const govde = t.createTBody();
    adlar.forEach((ad) => {
      const tr = govde.insertRow();
      const th = document.createElement("th");
      th.scope = "row"; th.textContent = ad; tr.appendChild(th);
      yillar.forEach((y) => {
        const n = alanlar[ad][y] || 0;
        const td = tr.insertCell();
        td.textContent = n || "·";
        td.title = `${ad}, ${y}: ${sayi(n)} yayın`;
        if (n) {
          const r = AYA.isiRengi(n / enCok);
          td.style.background = r.zemin; td.style.color = r.yazi;
        } else {
          td.style.background = "#f3f5f8"; td.style.color = "#9aa3af";
        }
      });
    });
    kap.innerHTML = "";
    kap.appendChild(t);
    const olcek = document.createElement("div");
    olcek.className = "isi-olcek";
    olcek.innerHTML = '1 yayın <span class="serit">' +
      [0, 0.25, 0.5, 0.75, 1].map((o) => `<i style="background:${AYA.isiRengi(o).zemin}"></i>`).join("") +
      `</span> ${sayi(enCok)} yayın`;
    kap.appendChild(olcek);
    AYA.tablo(tabloAlani("g-isi_haritasi"), ["Alan"].concat(yillar.map(String)),
      adlar.map((ad) => [ad].concat(yillar.map((y) => alanlar[ad][y] || 0))));
  }

  function sehirCiz(satirlar) {
    const enCok = Math.max(1, ...satirlar.map((s) => s.YayinSayisi));
    const noktalar = satirlar.map((s) => ({
      x: s.Boylam, y: s.Enlem, r: 4 + 24 * Math.sqrt(s.YayinSayisi / enCok), ad: s.Sehir, n: s.YayinSayisi,
    }));
    AYA.ciz("g-sehirler", {
      type: "bubble",
      data: { datasets: [{ label: "Şehir", data: noktalar, backgroundColor: "rgba(37,125,224,.55)",
              borderColor: "#fff", borderWidth: 2, hoverBackgroundColor: "rgba(37,125,224,.8)" }] },
      options: {
        maintainAspectRatio: false,
        scales: {
          x: { min: 25, max: 46, grid: { color: AYA.RENK.izgara, drawTicks: false }, border: { display: false },
               ticks: { stepSize: 3, padding: 6, callback: (d) => d + "° D" }, title: { display: true, text: "Boylam" } },
          y: { min: 35, max: 43, grid: { color: AYA.RENK.izgara, drawTicks: false }, border: { display: false },
               ticks: { stepSize: 2, padding: 6, callback: (d) => d + "° K" }, title: { display: true, text: "Enlem" } },
        },
        plugins: { tooltip: { callbacks: { label: (b) => `${b.raw.ad}: ${sayi(b.raw.n)} yayın` } } },
      },
      // En çok yayını olan şehirlerin adını dairenin yanına yazar (doğrudan etiket)
      plugins: [{
        id: "sehirEtiketi",
        afterDatasetsDraw(grafik) {
          const c = grafik.ctx, meta = grafik.getDatasetMeta(0);
          c.save();
          c.font = "600 11px system-ui, sans-serif"; c.fillStyle = AYA.RENK.koyu; c.textBaseline = "middle";
          noktalar.slice(0, 6).forEach((n, i) => {
            const e = meta.data[i];
            if (e) c.fillText(n.ad, e.x + n.r + 4, e.y);
          });
          c.restore();
        },
      }],
    });
    AYA.tablo(tabloAlani("g-sehirler"), ["Şehir", "Enlem", "Boylam", "Yayın sayısı"],
      satirlar.map((s) => [s.Sehir, s.Enlem, s.Boylam, s.YayinSayisi]));
  }

  // ---- Grafiğin SQL kodunu göster ----
  const sqlKodlari = JSON.parse(document.getElementById("sql-kodlari").textContent);
  const pencere = new bootstrap.Modal(document.getElementById("sql-penceresi"));
  document.addEventListener("click", (olay) => {
    const dugme = olay.target.closest("[data-sql]");
    if (!dugme) return;
    document.getElementById("sql-baslik").textContent = "SQL · " + dugme.dataset.sqlBaslik;
    document.getElementById("sql-kodu").textContent = sqlKodlari[dugme.dataset.sql];
    pencere.show();
  });

  // Adresteki filtre değerleri (örn. /?ana_alan=4&erisim=Altın) forma uygulanır; listede olmayan değer yok sayılır
  new URLSearchParams(location.search).forEach((deger, ad) => {
    const alan = form.elements[ad];
    if (alan && Array.from(alan.options || []).some((o) => o.value === deger)) alan.value = deger;
  });
  form.addEventListener("change", yukle);
  form.addEventListener("reset", () => setTimeout(yukle, 0));
  yukle();
})();
