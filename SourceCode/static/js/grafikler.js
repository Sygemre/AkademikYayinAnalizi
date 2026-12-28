/* grafikler.js - Chart.js için ortak grafik yardımcıları.
   Bütün grafikler veritabanından gelen sorgu sonuçlarını çizer; burada sabit veri yoktur.
   Her grafik kartında "Grafik / Tablo" geçişi vardır (aynı verinin tablo görünümü). */
const AYA = (function () {
  "use strict";

  const RENK = {
    mavi: "#257de0", turuncu: "#f47230", yesil: "#00b894", sari: "#f2a600",
    mor: "#6a4ce2", gri: "#9aa3af", izgara: "#e9edf2", metin: "#5b6472", koyu: "#1f2733",
  };
  const ISI_ACIK = [204, 227, 253], ISI_KOYU = [14, 61, 126];   // tek renkli sıralı ölçek (açık -> koyu)

  const bicim = new Intl.NumberFormat("tr-TR", { maximumFractionDigits: 2 });
  const sayi = (n) => (n === null || n === undefined ? "–" : bicim.format(n));
  const kisalt = (m, n) => (m && m.length > n ? m.slice(0, n - 1) + "…" : m);

  if (window.Chart) {
    Chart.defaults.font.family = 'system-ui, -apple-system, "Segoe UI", Roboto, Arial, sans-serif';
    Chart.defaults.font.size = 12;
    Chart.defaults.color = RENK.metin;
    Chart.defaults.animation.duration = 250;
    Chart.defaults.plugins.legend.display = false;
    Chart.defaults.plugins.tooltip.backgroundColor = "#14233a";
    Chart.defaults.plugins.tooltip.padding = 10;
    Chart.defaults.plugins.tooltip.cornerRadius = 6;
    Chart.defaults.plugins.tooltip.displayColors = false;
  }

  const cizimler = {};
  function ciz(id, ayar) {
    if (cizimler[id]) cizimler[id].destroy();
    const tuval = document.getElementById(id);
    if (!tuval) return null;
    cizimler[id] = new Chart(tuval, ayar);
    return cizimler[id];
  }

  const eksen = (izgara, ek = {}) => Object.assign({
    grid: { display: izgara, color: RENK.izgara, drawTicks: false, lineWidth: 1 },
    border: { display: !izgara, color: "#cfd6e0" },
    ticks: { padding: 6, callback(v) { return typeof v === "number" ? sayi(v) : this.getLabelForValue(v); } },
  }, ek);

  /* Dikey sütun grafik (tek seri, tek renk) */
  function sutun(id, etiketler, degerler, ad, renk) {
    return ciz(id, {
      type: "bar",
      data: { labels: etiketler, datasets: [{ label: ad, data: degerler, backgroundColor: renk || RENK.mavi,
              borderRadius: 4, maxBarThickness: 24 }] },
      options: {
        maintainAspectRatio: false,
        scales: { x: eksen(false, { ticks: { padding: 6 } }), y: eksen(true, { beginAtZero: true }) },
        plugins: { tooltip: { callbacks: { label: (b) => `${ad}: ${sayi(b.parsed.y)}` } } },
      },
    });
  }

  /* Yatay sıralı çubuk grafik (tek seri) - kap yüksekliği satır sayısına göre ayarlanır */
  function yatay(id, etiketler, degerler, ad, ekSatir) {
    const tuval = document.getElementById(id);
    if (tuval) tuval.parentElement.style.height = Math.max(120, etiketler.length * 30 + 36) + "px";
    return ciz(id, {
      type: "bar",
      data: { labels: etiketler, datasets: [{ label: ad, data: degerler, backgroundColor: RENK.mavi,
              borderRadius: 4, maxBarThickness: 18 }] },
      options: {
        indexAxis: "y", maintainAspectRatio: false,
        scales: {
          x: eksen(true, { beginAtZero: true }),
          y: eksen(false, { ticks: { padding: 6, callback(v) { return kisalt(this.getLabelForValue(v), 34); } } }),
        },
        plugins: { tooltip: { callbacks: {
          title: (b) => b[0].label,
          label: (b) => `${ad}: ${sayi(b.parsed.x)}`,
          afterLabel: (b) => (ekSatir ? ekSatir(b.dataIndex) : ""),
        } } },
      },
    });
  }

  /* Çizgi grafik (zaman serisi, tek seri) */
  function cizgi(id, etiketler, degerler, ad) {
    return ciz(id, {
      type: "line",
      data: { labels: etiketler, datasets: [{ label: ad, data: degerler, borderColor: RENK.mavi, borderWidth: 2,
              backgroundColor: RENK.mavi, pointRadius: 4, pointHoverRadius: 6, pointBorderColor: "#fff",
              pointBorderWidth: 2, tension: 0.25 }] },
      options: {
        maintainAspectRatio: false, interaction: { mode: "index", intersect: false },
        scales: { x: eksen(false, { ticks: { padding: 6 } }), y: eksen(true, { beginAtZero: true }) },
        plugins: { tooltip: { callbacks: { label: (b) => `${ad}: ${sayi(b.parsed.y)}` } } },
      },
    });
  }

  /* Çok serili sütun grafik: yigin=true ise yığılmış, değilse yan yana.
     seriler: [{ad, veri, renk}] - açıklama (lejant) kartın içinde HTML olarak gösterilir */
  function cokSerili(id, etiketler, seriler, yigin) {
    return ciz(id, {
      type: "bar",
      data: { labels: etiketler, datasets: seriler.map((s, i) => ({
        label: s.ad, data: s.veri, backgroundColor: s.renk, maxBarThickness: yigin ? 24 : 16,
        borderRadius: yigin ? (i === seriler.length - 1 ? 4 : 0) : 4,
        borderColor: "#fff", borderWidth: yigin && i < seriler.length - 1 ? { top: 2 } : 0,
      })) },
      options: {
        maintainAspectRatio: false, interaction: { mode: "index", intersect: false },
        scales: { x: eksen(false, { stacked: !!yigin, ticks: { padding: 6,
                    callback(v) { return kisalt(this.getLabelForValue(v), 16); } } }),
                  y: eksen(true, { stacked: !!yigin, beginAtZero: true }) },
        plugins: { tooltip: { displayColors: true, boxWidth: 8, boxHeight: 8, callbacks: {
          label: (b) => ` ${b.dataset.label}: ${sayi(b.parsed.y)}`,
          footer: (b) => (yigin ? `Toplam: ${sayi(b.reduce((t, x) => t + x.parsed.y, 0))}` : ""),
        } } },
      },
    });
  }

  /* Isı haritası hücre rengi: 0..1 arası oran -> açık maviden koyu maviye */
  function isiRengi(oran) {
    const o = Math.max(0, Math.min(1, oran));
    const r = ISI_ACIK.map((a, i) => Math.round(a + (ISI_KOYU[i] - a) * o));
    return { zemin: `rgb(${r.join(",")})`, yazi: o > 0.5 ? "#fff" : RENK.koyu };
  }

  /* Bir grafik kartının tablo görünümünü doldurur */
  function tablo(kap, basliklar, satirlar) {
    kap.innerHTML = "";
    const t = document.createElement("table");
    t.className = "table table-sm";
    const bas = t.createTHead().insertRow();
    basliklar.forEach((b, i) => {
      const th = document.createElement("th");
      th.textContent = b;
      if (i > 0 && satirlar.length && typeof satirlar[0][i] === "number") th.className = "sayi";
      bas.appendChild(th);
    });
    const govde = t.createTBody();
    satirlar.forEach((s) => {
      const tr = govde.insertRow();
      s.forEach((d) => {
        const td = tr.insertCell();
        td.textContent = typeof d === "number" ? sayi(d) : (d ?? "–");
        if (typeof d === "number") td.className = "sayi";
      });
    });
    kap.appendChild(t);
  }

  /* Kart üzerindeki "Grafik / Tablo" düğmeleri */
  document.addEventListener("click", (olay) => {
    const dugme = olay.target.closest("[data-gorunum]");
    if (!dugme) return;
    const kart = dugme.closest(".grafik-karti");
    const tabloMu = dugme.dataset.gorunum === "tablo";
    kart.querySelectorAll("[data-gorunum]").forEach((d) => d.classList.toggle("active", d === dugme));
    kart.querySelector(".grafik-govde").classList.toggle("d-none", tabloMu);
    kart.querySelector(".tablo-alani").classList.toggle("d-none", !tabloMu);
  });

  return { RENK, sayi, kisalt, ciz, sutun, yatay, cizgi, cokSerili, isiRengi, tablo };
})();
