"""
er_diyagrami_uret.py - ER diyagramını veritabanının kendisinden üretir.

Tablo, kolon, birincil anahtar ve yabancı anahtar bilgileri SQL Server sistem
kataloğundan (sys.tables, sys.columns, sys.foreign_keys ...) okunur; yani
diyagram her zaman gerçek şema ile aynıdır. Yalnızca kutuların sayfadaki
yerleri bu dosyada elle belirlenmiştir.

Çıktılar (proje kök klasörüne):
    ER_Diagram.svg   vektörel diyagram
    ER_Diagram.pdf   A3 yatay sayfa (Microsoft Edge veya Chrome ile yazdırılır)

Kullanım:
    python er_diyagrami_uret.py
"""
import html
import sys
from pathlib import Path

import pyodbc

import ayarlar
from tarayici import pdf_yazdir

KOK = Path(__file__).resolve().parent.parent
# --- Sayfa düzeni: her tablonun (sütun no, y) konumu ve türü ------------------
G = 270                      # kutu genişliği
SUTUN = lambda i: 40 + 350 * i   # noqa: E731  sütunun x konumu
KONUM = {
    "Bolge": (0, 90), "Ulke": (0, 210), "UlkeArGeGostergesi": (0, 370),
    "AnaAlan": (0, 590), "Alan": (0, 720),
    "KurumTuru": (1, 90), "Kurum": (1, 210), "YayinYazarKurum": (1, 480), "AltAlan": (1, 720),
    "Yazar": (2, 60), "YayinYazar": (2, 240), "YayinKonu": (2, 560), "Konu": (2, 720),
    "YayinYillikAtif": (3, 90), "Yayin": (3, 230), "AcikErisimBilgisi": (3, 560),
    "Dergi": (4, 50), "YayinTuru": (4, 230), "Dil": (4, 314), "VeriKaynagi": (4, 398),
    "YayinAnahtarKelime": (4, 600),
    "Yayinci": (5, 84), "VeriAktarimKaydi": (5, 340), "AnahtarKelime": (5, 608),
}
BAGLANTI_TABLOLARI = {"YayinYazar", "YayinYazarKurum", "YayinKonu", "YayinAnahtarKelime"}
SOZLUK_TABLOLARI = {"Bolge", "KurumTuru", "YayinTuru", "Dil", "VeriKaynagi", "AnaAlan"}
RENK = {"varlik": "#0f2540", "baglanti": "#1f6fd0", "sozluk": "#5b6472"}
BASLIK_Y, SATIR_Y = 26, 17

# Düz çizilemeyen ilişkiler için elle verilen güzergâhlar: (çocuk, ebeveyn) -> nokta listesi üreten işlev
# Noktalar çocuk tablodan ebeveyn tabloya doğru sıralanır.
def ozel_guzergah(cocuk, ebeveyn, k):
    c, e = k[cocuk], k[ebeveyn]
    if (cocuk, ebeveyn) == ("Yayin", "Dergi"):
        kanal = c["x"] + G + 45
        return [(c["x"] + G, c["y"] + 14), (kanal, c["y"] + 14), (kanal, e["oy"]), (e["x"], e["oy"])]
    if (cocuk, ebeveyn) == ("YayinAnahtarKelime", "Yayin"):
        kanal = e["x"] + G + 45
        return [(c["x"], c["oy"]), (kanal, c["oy"]), (kanal, e["y"] + e["h"] - 14), (e["x"] + G, e["y"] + e["h"] - 14)]
    if (cocuk, ebeveyn) == ("YayinKonu", "Yayin"):
        x = c["x"] + G - 60
        return [(x, c["y"]), (x, e["y"] + e["h"] - 28), (e["x"], e["y"] + e["h"] - 28)]
    if (cocuk, ebeveyn) == ("YayinYazarKurum", "YayinYazar"):
        x = e["x"] + 60
        return [(c["x"] + G, c["oy"]), (x, c["oy"]), (x, e["y"] + e["h"])]
    return None


# ---------------------------------------------------------------------------
def katalog_oku(conn):
    """Tabloları, kolonları ve ilişkileri sistem kataloğundan okur."""
    tablolar = {}
    for r in conn.execute("""
        SELECT t.name AS Tablo, c.name AS Kolon, ty.name AS Tip, c.max_length, c.precision, c.scale,
               c.is_nullable, c.is_computed,
               CASE WHEN pk.column_id IS NULL THEN 0 ELSE 1 END AS PK,
               CASE WHEN fk.parent_column_id IS NULL THEN 0 ELSE 1 END AS FK
        FROM sys.tables AS t
        INNER JOIN sys.columns AS c ON c.object_id = t.object_id
        INNER JOIN sys.types   AS ty ON ty.user_type_id = c.user_type_id
        LEFT JOIN (SELECT ic.object_id, ic.column_id
                   FROM sys.indexes AS i
                   INNER JOIN sys.index_columns AS ic ON ic.object_id = i.object_id AND ic.index_id = i.index_id
                   WHERE i.is_primary_key = 1) AS pk ON pk.object_id = c.object_id AND pk.column_id = c.column_id
        LEFT JOIN (SELECT DISTINCT parent_object_id, parent_column_id
                   FROM sys.foreign_key_columns) AS fk
               ON fk.parent_object_id = c.object_id AND fk.parent_column_id = c.column_id
        ORDER BY t.name, c.column_id;"""):
        tip = r.Tip.upper()
        if tip in ("NVARCHAR", "NCHAR"):
            tip += f"({r.max_length // 2})"
        elif tip in ("VARCHAR", "CHAR"):
            tip += f"({r.max_length})"
        elif tip in ("DECIMAL", "NUMERIC"):
            tip += f"({r.precision},{r.scale})"
        if r.is_computed:
            tip += " (hesaplanan)"
        tablolar.setdefault(r.Tablo, []).append(
            {"ad": r.Kolon, "tip": tip, "bos": bool(r.is_nullable), "pk": bool(r.PK), "fk": bool(r.FK)})

    iliskiler = []
    for r in conn.execute("""
        SELECT fk.name AS Ad, OBJECT_NAME(fk.parent_object_id) AS Cocuk,
               OBJECT_NAME(fk.referenced_object_id) AS Ebeveyn,
               MAX(CONVERT(INT, c.is_nullable)) AS BosOlabilir,
               COUNT(*) AS KolonSayisi,
               -- çocuk taraftaki FK kolonları tablonun birincil anahtarının tamamıysa ilişki bire birdir
               CASE WHEN COUNT(*) = (SELECT COUNT(*) FROM sys.indexes AS i
                                     INNER JOIN sys.index_columns AS ic
                                        ON ic.object_id = i.object_id AND ic.index_id = i.index_id
                                     WHERE i.is_primary_key = 1 AND i.object_id = fk.parent_object_id)
                     AND COUNT(*) = SUM(CASE WHEN pkc.column_id IS NULL THEN 0 ELSE 1 END)
                    THEN 1 ELSE 0 END AS BireBir
        FROM sys.foreign_keys AS fk
        INNER JOIN sys.foreign_key_columns AS fkc ON fkc.constraint_object_id = fk.object_id
        INNER JOIN sys.columns AS c ON c.object_id = fkc.parent_object_id AND c.column_id = fkc.parent_column_id
        LEFT JOIN (SELECT ic.object_id, ic.column_id FROM sys.indexes AS i
                   INNER JOIN sys.index_columns AS ic ON ic.object_id = i.object_id AND ic.index_id = i.index_id
                   WHERE i.is_primary_key = 1) AS pkc
               ON pkc.object_id = fkc.parent_object_id AND pkc.column_id = fkc.parent_column_id
        GROUP BY fk.name, fk.parent_object_id, fk.referenced_object_id
        ORDER BY Cocuk, Ebeveyn;"""):
        iliskiler.append({"ad": r.Ad, "cocuk": r.Cocuk, "ebeveyn": r.Ebeveyn,
                          "bos": bool(r.BosOlabilir), "bire_bir": bool(r.BireBir)})
    return tablolar, iliskiler


def kutular(tablolar):
    k = {}
    for ad, kolonlar in tablolar.items():
        if ad not in KONUM:
            raise SystemExit(f"'{ad}' tablosunun diyagramdaki yeri tanımlı değil (KONUM sözlüğüne ekleyin).")
        sutun, y = KONUM[ad]
        h = BASLIK_Y + SATIR_Y * len(kolonlar) + 8
        k[ad] = {"x": SUTUN(sutun), "y": y, "h": h, "ox": SUTUN(sutun) + G / 2, "oy": y + h / 2}
    return k


def guzergah(cocuk, ebeveyn, k):
    """Çocuk tablodan ebeveyn tabloya giden kırık çizginin noktaları."""
    ozel = ozel_guzergah(cocuk, ebeveyn, k)
    if ozel:
        return ozel
    c, e = k[cocuk], k[ebeveyn]
    if c["x"] == e["x"]:                                   # aynı sütun: dikey düz çizgi
        if c["y"] > e["y"]:
            return [(c["ox"], c["y"]), (e["ox"], e["y"] + e["h"])]
        return [(c["ox"], c["y"] + c["h"]), (e["ox"], e["y"])]
    ust, alt = max(c["y"], e["y"]), min(c["y"] + c["h"], e["y"] + e["h"])
    if alt - ust >= 20:                                    # yan yana ve aynı hizada: yatay düz çizgi
        y = (ust + alt) / 2
        if c["x"] < e["x"]:
            return [(c["x"] + G, y), (e["x"], y)]
        return [(c["x"], y), (e["x"] + G, y)]
    raise SystemExit(f"{cocuk} -> {ebeveyn} ilişkisi için güzergâh tanımlayın (ozel_guzergah).")


def uc_isareti(p, q, tur, bos=False):
    """Çizginin p ucuna (q yönünden gelen) ilişki işareti çizer: 'cok' = kaz ayağı, 'bir' = tek çizgi."""
    (px, py), (qx, qy) = p, q
    uz = ((qx - px) ** 2 + (qy - py) ** 2) ** 0.5 or 1
    dx, dy = (qx - px) / uz, (qy - py) / uz               # kutudan dışarı doğru birim vektör
    nx, ny = -dy, dx                                       # dik vektör
    cizgi = lambda a, b: f'<line x1="{a[0]:.1f}" y1="{a[1]:.1f}" x2="{b[0]:.1f}" y2="{b[1]:.1f}"/>'  # noqa: E731
    parca = []
    if tur == "cok":
        uc = (px + dx * 13, py + dy * 13)
        for s in (-7, 0, 7):
            parca.append(cizgi(uc, (px + nx * s, py + ny * s)))
    else:
        m = (px + dx * 9, py + dy * 9)
        parca.append(cizgi((m[0] + nx * 7, m[1] + ny * 7), (m[0] - nx * 7, m[1] - ny * 7)))
        if bos:                                            # isteğe bağlı ilişki: küçük daire
            parca.append(f'<circle cx="{px + dx * 18:.1f}" cy="{py + dy * 18:.1f}" r="4.5" fill="#fff"/>')
    return "".join(parca)


def svg_uret(tablolar, iliskiler):
    k = kutular(tablolar)
    genislik = SUTUN(5) + G + 40
    yukseklik = max(b["y"] + b["h"] for b in k.values()) + 40
    p = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {genislik} {yukseklik}" '
         f'font-family="Segoe UI, Arial, sans-serif" font-size="11">',
         f'<rect width="{genislik}" height="{yukseklik}" fill="#ffffff"/>',
         '<text x="40" y="34" font-size="20" font-weight="700" fill="#0f2540">'
         'AkademikYayinDB - Varlık İlişki (ER) Diyagramı</text>']

    # --- İlişki çizgileri (kutuların altında kalsın diye önce çizilir) ---
    p.append('<g stroke="#44536a" stroke-width="1.3" fill="none">')
    for i in iliskiler:
        n = guzergah(i["cocuk"], i["ebeveyn"], k)
        p.append('<polyline points="' + " ".join(f"{x:.1f},{y:.1f}" for x, y in n) + '"/>')
        p.append(uc_isareti(n[0], n[1], "bir" if i["bire_bir"] else "cok"))
        p.append(uc_isareti(n[-1], n[-2], "bir", i["bos"]))
    p.append("</g>")

    # --- Tablo kutuları ---
    for ad, kolonlar in tablolar.items():
        b = k[ad]
        tur = "baglanti" if ad in BAGLANTI_TABLOLARI else ("sozluk" if ad in SOZLUK_TABLOLARI else "varlik")
        x, y, h = b["x"], b["y"], b["h"]
        p.append(f'<rect x="{x}" y="{y}" width="{G}" height="{h}" rx="5" fill="#ffffff" stroke="{RENK[tur]}" stroke-width="1.4"/>')
        p.append(f'<path d="M{x},{y + BASLIK_Y} v-{BASLIK_Y - 5} a5,5 0 0 1 5,-5 h{G - 10} a5,5 0 0 1 5,5 v{BASLIK_Y - 5} z" fill="{RENK[tur]}"/>')
        p.append(f'<text x="{x + 10}" y="{y + 18}" font-size="13" font-weight="700" fill="#ffffff">{ad}</text>')
        for s, kol in enumerate(kolonlar):
            sy = y + BASLIK_Y + SATIR_Y * s + 15
            isaret = ",".join(t for t, var in (("PK", kol["pk"]), ("FK", kol["fk"])) if var)
            if isaret:
                p.append(f'<text x="{x + 8}" y="{sy}" font-size="9" font-weight="700" fill="{RENK["baglanti"]}">{isaret}</text>')
            kalin = ' font-weight="700"' if kol["pk"] else ""
            renk = "#6b7686" if kol["bos"] else "#1f2733"
            p.append(f'<text x="{x + 44}" y="{sy}" fill="{renk}"{kalin}>{html.escape(kol["ad"])}</text>')
            p.append(f'<text x="{x + G - 8}" y="{sy}" text-anchor="end" font-size="9.5" fill="#6b7686">'
                     f'{html.escape(kol["tip"])}{" · NULL" if kol["bos"] else ""}</text>')
    p.append("</svg>")
    return "\n".join(p)


def html_uret(svg, tablolar, iliskiler):
    bire_bir = [f'{i["ebeveyn"]} – {i["cocuk"]}' for i in iliskiler if i["bire_bir"]]
    return f"""<!doctype html><html lang="tr"><head><meta charset="utf-8"><title>ER Diyagramı - AkademikYayinDB</title>
<style>
  @page {{ size: A3 landscape; margin: 9mm; }}
  body {{ font-family: "Segoe UI", Arial, sans-serif; margin: 0; color: #1f2733; font-size: 10.5pt; }}
  svg {{ width: 100%; height: auto; display: block; }}
  .alt {{ display: grid; grid-template-columns: 1fr 1.25fr 1.5fr; gap: 9mm; margin-top: 4mm; }}
  h2 {{ font-size: 11pt; margin: 0 0 2mm; color: #0f2540; }}
  ul {{ margin: 0; padding-left: 5mm; }} li {{ margin-bottom: 1mm; }}
  .k {{ display: inline-block; width: 4mm; height: 3mm; border-radius: 1px; vertical-align: -0.3mm; margin-right: 1.5mm; }}
  code {{ font-family: Consolas, monospace; font-size: 9.5pt; }}
</style></head><body>
{svg}
<div class="alt">
  <div><h2>Gösterim</h2><ul>
    <li><span class="k" style="background:{RENK['varlik']}"></span>Varlık tablosu
        <span class="k" style="background:{RENK['baglanti']}; margin-left:3mm"></span>Bağlantı (çoka çok) tablosu
        <span class="k" style="background:{RENK['sozluk']}; margin-left:3mm"></span>Sözlük tablosu</li>
    <li><b>PK</b>: birincil anahtar · <b>FK</b>: yabancı anahtar · soluk yazı ve <code>NULL</code>: boş bırakılabilir kolon</li>
    <li>Çizginin <b>tek çizgili</b> ucu “bir”, <b>kaz ayaklı</b> ucu “çok” tarafıdır; küçük daire ilişkinin isteğe bağlı olduğunu gösterir.</li>
  </ul></div>
  <div><h2>İlişki türleri</h2><ul>
    <li><b>Bire bir (1:1):</b> {", ".join(bire_bir)} (çocuk tablonun birincil anahtarı aynı zamanda yabancı anahtardır)</li>
    <li><b>Bire çok (1:N):</b> {len(iliskiler) - len(bire_bir)} ilişki; örn. Yayinci – Dergi, Dergi – Yayin, Ulke – Kurum, AnaAlan – Alan – AltAlan – Konu</li>
    <li><b>Çoka çok (M:N):</b> Yayin – Yazar (<code>YayinYazar</code>), Yayin – Konu (<code>YayinKonu</code>),
        Yayin – AnahtarKelime (<code>YayinAnahtarKelime</code>), YayinYazar – Kurum (<code>YayinYazarKurum</code>)</li>
  </ul></div>
  <div><h2>Özet</h2><ul>
    <li>{len(tablolar)} tablo, {sum(len(v) for v in tablolar.values())} kolon, {len(iliskiler)} yabancı anahtar ilişkisi</li>
    <li>Veritabanı: Microsoft SQL Server, <code>AkademikYayinDB</code>. Tasarım 3. normal forma uygundur.</li>
    <li>Bu diyagram <code>Scripts/er_diyagrami_uret.py</code> ile veritabanının sistem kataloğundan üretilmiştir.</li>
  </ul></div>
</div></body></html>"""


if __name__ == "__main__":
    with pyodbc.connect(ayarlar.baglanti_metni()) as baglanti:
        tablolar, iliskiler = katalog_oku(baglanti)
    svg = svg_uret(tablolar, iliskiler)
    (KOK / "ER_Diagram.svg").write_text(svg, encoding="utf-8")
    gecici = KOK / "ER_Diagram.html"
    gecici.write_text(html_uret(svg, tablolar, iliskiler), encoding="utf-8")
    tamam = pdf_yazdir(gecici, KOK / "ER_Diagram.pdf")
    if tamam:
        gecici.unlink()
    print(f"{len(tablolar)} tablo, {len(iliskiler)} ilişki çizildi -> ER_Diagram.svg" + (", ER_Diagram.pdf" if tamam else ""))
    sys.exit(0 if tamam else 1)
