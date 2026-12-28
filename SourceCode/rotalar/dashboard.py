"""
rotalar/dashboard.py - Ana yönetim paneli (Dashboard).

    GET /                 panel sayfası (filtre çubuğu + KPI kartları + grafikler)
    GET /api/dashboard    seçili filtrelere göre TÜM gösterge ve grafik verileri (JSON)
    GET /api/ara/<tur>    formlardaki "yazarak ara" alanları için kayıt arama

Hiçbir istatistik sabit değildir: her KPI ve her grafik, aşağıdaki SQL
sorgularının o anki sonucudur. Filtre değerleri @parametre olarak tanımlanır
ve veritabanına parametre (?) ile gönderilir.
"""
import json

from flask import Blueprint, Response, render_template, request

import db
from ortak import tam_sayi

bp = Blueprint("dashboard", __name__)

# Bütün dashboard sorgularının başına eklenen parametre bildirimi
FILTRE_BILDIRIMI = """DECLARE @BasYil SMALLINT = ?, @BitYil SMALLINT = ?, @AnaAlanID TINYINT = ?,
        @Erisim NVARCHAR(10) = ?, @YayinTuru NVARCHAR(40) = ?;
"""

# Filtrelenmiş yayın kümesi (F). Boş bırakılan filtre NULL gelir ve koşul devre dışı kalır.
FILTRE_CTE = """WITH F AS (
    SELECT v.YayinID, v.YayinYili, v.AlanID, v.AlanAdi, v.DergiID, v.AtifSayisi,
           v.AcikErisimMi, v.ErisimTuru
    FROM dbo.vw_YayinDetay AS v
    WHERE v.YayinYili BETWEEN @BasYil AND @BitYil
      AND (@AnaAlanID IS NULL OR v.AnaAlanID = @AnaAlanID)
      AND (@Erisim IS NULL OR v.ErisimTuru = @Erisim OR (@Erisim = N'Açık' AND v.AcikErisimMi = 1))
      AND (@YayinTuru IS NULL OR v.YayinTuru = @YayinTuru)
)
"""

SORGULAR = {
    # --- KPI kartları -------------------------------------------------------
    "kpi": """
SELECT COUNT(*)                                             AS YayinSayisi,
       ISNULL(SUM(F.AtifSayisi), 0)                         AS ToplamAtif,
       CONVERT(DECIMAL(10,2), ISNULL(AVG(CONVERT(DECIMAL(12,4), F.AtifSayisi)), 0)) AS OrtalamaAtif,
       COUNT(DISTINCT F.DergiID)                            AS DergiSayisi,
       CONVERT(DECIMAL(5,1), 100.0 * SUM(CASE WHEN F.AcikErisimMi = 1 THEN 1 ELSE 0 END)
                             / NULLIF(COUNT(*), 0))         AS AcikErisimOrani,
       (SELECT COUNT(DISTINCT yy.YazarID)
          FROM dbo.YayinYazar AS yy
          INNER JOIN F AS f2 ON f2.YayinID = yy.YayinID)    AS YazarSayisi,
       (SELECT COUNT(DISTINCT ky.KurumID)
          FROM dbo.vw_KurumYayin AS ky
          INNER JOIN F AS f3 ON f3.YayinID = ky.YayinID)    AS KurumSayisi,
       (SELECT COUNT(DISTINCT ky.YayinID)
          FROM dbo.vw_KurumYayin AS ky
          INNER JOIN dbo.Kurum AS k ON k.KurumID = ky.KurumID
          INNER JOIN F AS f4 ON f4.YayinID = ky.YayinID
         WHERE k.UlkeKodu <> 'TR')                          AS UluslararasiYayin,
       (SELECT TOP (1) f5.AlanAdi
          FROM F AS f5
         WHERE f5.AlanAdi IS NOT NULL
         GROUP BY f5.AlanAdi
         ORDER BY COUNT(*) DESC, f5.AlanAdi)                AS EnCokYayinYapilanAlan
FROM F;""",

    # --- Grafik 1: Yıllara göre yayın sayısı (sütun) --------------------------
    "yillik_yayin": """
SELECT F.YayinYili AS Yil, COUNT(*) AS YayinSayisi
FROM F
GROUP BY F.YayinYili
ORDER BY F.YayinYili;""",

    # --- Grafik 2: Yayınların yıllara göre aldığı atıflar (çizgi, zaman serisi)
    "yillik_atif": """
SELECT ya.Yil, SUM(ya.AtifSayisi) AS AlinanAtif
FROM dbo.YayinYillikAtif AS ya
INNER JOIN F ON F.YayinID = ya.YayinID
WHERE ya.Yil BETWEEN @BasYil AND YEAR(GETDATE()) - 1
GROUP BY ya.Yil
ORDER BY ya.Yil;""",

    # --- Grafik 3: Alanlara göre yayın sayısı (yatay çubuk) -------------------
    "alan_dagilimi": """
SELECT TOP (12) F.AlanAdi, COUNT(*) AS YayinSayisi,
       CONVERT(DECIMAL(10,2), AVG(CONVERT(DECIMAL(12,4), F.AtifSayisi))) AS OrtalamaAtif
FROM F
WHERE F.AlanAdi IS NOT NULL
GROUP BY F.AlanAdi
ORDER BY YayinSayisi DESC, F.AlanAdi;""",

    # --- Grafik 4: Erişim türlerinin dağılımı (bölümlü çubuk) -----------------
    "erisim_dagilimi": """
SELECT F.ErisimTuru, COUNT(*) AS YayinSayisi,
       CONVERT(DECIMAL(5,1), 100.0 * COUNT(*) / SUM(COUNT(*)) OVER ()) AS Yuzde
FROM F
GROUP BY F.ErisimTuru
ORDER BY YayinSayisi DESC;""",

    # --- Grafik 5: En çok yayın yapan 10 Türkiye kurumu (yatay çubuk) ---------
    "kurumlar": """
SELECT TOP (10) k.KurumAdi, COUNT(*) AS YayinSayisi,
       CONVERT(DECIMAL(10,2), AVG(CONVERT(DECIMAL(12,4), F.AtifSayisi))) AS OrtalamaAtif
FROM dbo.vw_KurumYayin AS ky
INNER JOIN dbo.Kurum AS k ON k.KurumID = ky.KurumID
INNER JOIN F ON F.YayinID = ky.YayinID
WHERE k.UlkeKodu = 'TR'
GROUP BY k.KurumID, k.KurumAdi
ORDER BY YayinSayisi DESC, k.KurumAdi;""",

    # --- Grafik 6: En çok iş birliği yapılan 10 ülke (yatay çubuk) ------------
    "ulkeler": """
SELECT TOP (10) u.UlkeAdi, COUNT(DISTINCT ky.YayinID) AS OrtakYayinSayisi
FROM dbo.vw_KurumYayin AS ky
INNER JOIN dbo.Kurum AS k ON k.KurumID = ky.KurumID
INNER JOIN dbo.Ulke  AS u ON u.UlkeKodu = k.UlkeKodu
INNER JOIN F ON F.YayinID = ky.YayinID
WHERE k.UlkeKodu <> 'TR'
GROUP BY u.UlkeKodu, u.UlkeAdi
ORDER BY OrtakYayinSayisi DESC, u.UlkeAdi;""",

    # --- Grafik 7: Yıllara göre açık / kapalı erişim (yığılmış sütun) ---------
    "yillik_erisim": """
SELECT F.YayinYili AS Yil,
       SUM(CASE WHEN F.AcikErisimMi = 1 THEN 1 ELSE 0 END) AS AcikErisim,
       SUM(CASE WHEN F.AcikErisimMi = 0 THEN 1 ELSE 0 END) AS KapaliErisim
FROM F
GROUP BY F.YayinYili
ORDER BY F.YayinYili;""",

    # --- Grafik 8: Atıf sayısı dağılımı (histogram) ---------------------------
    "atif_histogrami": """
SELECT s.Aralik, COUNT(*) AS YayinSayisi
FROM (SELECT CASE WHEN F.AtifSayisi = 0   THEN N'1|0'
                  WHEN F.AtifSayisi < 5   THEN N'2|1-4'
                  WHEN F.AtifSayisi < 10  THEN N'3|5-9'
                  WHEN F.AtifSayisi < 25  THEN N'4|10-24'
                  WHEN F.AtifSayisi < 50  THEN N'5|25-49'
                  WHEN F.AtifSayisi < 100 THEN N'6|50-99'
                  ELSE N'7|100+' END AS Aralik
      FROM F) AS s
GROUP BY s.Aralik
ORDER BY s.Aralik;""",

    # --- Grafik 9: Alan x Yıl ısı haritası ------------------------------------
    "isi_haritasi": """
SELECT F.AlanAdi, F.YayinYili AS Yil, COUNT(*) AS YayinSayisi
FROM F
WHERE F.AlanID IN (SELECT TOP (12) f2.AlanID FROM F AS f2
                   WHERE f2.AlanID IS NOT NULL
                   GROUP BY f2.AlanID ORDER BY COUNT(*) DESC)
GROUP BY F.AlanAdi, F.YayinYili
ORDER BY F.AlanAdi, F.YayinYili;""",

    # --- Grafik 10: Türkiye şehirlerinin coğrafi dağılımı (kabarcık) ----------
    "sehirler": """
SELECT s.Sehir,
       CONVERT(DECIMAL(9,4), AVG(s.Enlem))  AS Enlem,
       CONVERT(DECIMAL(9,4), AVG(s.Boylam)) AS Boylam,
       COUNT(DISTINCT s.YayinID)            AS YayinSayisi
FROM (SELECT DISTINCT k.Sehir, k.Enlem, k.Boylam, ky.YayinID
      FROM dbo.vw_KurumYayin AS ky
      INNER JOIN dbo.Kurum AS k ON k.KurumID = ky.KurumID
      INNER JOIN F ON F.YayinID = ky.YayinID
      WHERE k.UlkeKodu = 'TR' AND k.Sehir IS NOT NULL
        AND k.Enlem BETWEEN 35 AND 43 AND k.Boylam BETWEEN 25 AND 46) AS s
GROUP BY s.Sehir
ORDER BY YayinSayisi DESC;""",
}


def _filtre_parametreleri() -> list:
    """İstekteki filtreleri okur; boş olanlar None (SQL'de NULL) olur."""
    a = request.args
    sinir = db.tek_satir("SELECT MIN(YayinYili) AS EnAz, MAX(YayinYili) AS EnCok FROM dbo.Yayin;")
    en_az, en_cok = sinir["EnAz"] or 1900, sinir["EnCok"] or 2100
    bas = tam_sayi(a.get("bas"), en_az, 1900, 2100)
    bit = tam_sayi(a.get("bit"), en_cok, 1900, 2100)
    if bas > bit:
        bas, bit = bit, bas
    return [bas, bit,
            tam_sayi(a.get("ana_alan")),
            (a.get("erisim") or "").strip() or None,
            (a.get("tur") or "").strip() or None]


@bp.route("/")
def panel():
    yillar = db.tek_satir("SELECT MIN(YayinYili) AS EnAz, MAX(YayinYili) AS EnCok FROM dbo.Yayin;")
    secenekler = {
        "ana_alanlar": db.sorgula("SELECT AnaAlanID, AnaAlanAdi FROM dbo.AnaAlan ORDER BY AnaAlanAdi;"),
        "turler": db.sorgula("""
            SELECT t.TurAdi FROM dbo.YayinTuru AS t
            WHERE EXISTS (SELECT 1 FROM dbo.Yayin AS y WHERE y.YayinTuruID = t.YayinTuruID)
            ORDER BY t.YayinTuruID;"""),
        "erisimler": ["Açık", "Kapalı", "Elmas", "Altın", "Hibrit", "Yeşil", "Bronz"],
    }
    son_kayitlar = db.sorgula("""
        SELECT TOP (6) v.YayinID, v.Baslik, v.YayinYili, v.VeriKaynagi, v.KayitTarihi
        FROM dbo.vw_YayinDetay AS v
        ORDER BY v.KayitTarihi DESC, v.YayinID DESC;""")
    # Her grafiğin arkasındaki SQL, panelde "SQL" düğmesiyle gösterilir
    sql_kodlari = {ad: (FILTRE_BILDIRIMI + FILTRE_CTE + sql).strip() for ad, sql in SORGULAR.items()}
    return render_template("dashboard.html", yillar=yillar, secenekler=secenekler,
                           son_kayitlar=son_kayitlar, sql_kodlari=sql_kodlari)


@bp.route("/api/dashboard")
def api_dashboard():
    params = _filtre_parametreleri()
    sonuc = {"filtre": {"bas": params[0], "bit": params[1]}}
    for ad, sql in SORGULAR.items():
        satirlar = db.sorgula(FILTRE_BILDIRIMI + FILTRE_CTE + sql, params)
        sonuc[ad] = satirlar[0] if ad == "kpi" else satirlar
    return Response(json.dumps(sonuc, ensure_ascii=False, default=db.json_degeri),
                    mimetype="application/json")


# ---------------------------------------------------------------------------
# "Yazarak ara" alanları için kayıt arama (parametreli LIKE)
# ---------------------------------------------------------------------------
ARAMA_SORGULARI = {
    "yazar": """
SELECT TOP (15) z.YazarID AS id, z.AdSoyad AS metin,
       ISNULL(z.ORCID, N'') AS ek
FROM dbo.Yazar AS z
WHERE z.AdSoyad COLLATE Latin1_General_CI_AI LIKE ?
ORDER BY z.AdSoyad;""",
    "kurum": """
SELECT TOP (15) k.KurumID AS id, k.KurumAdi AS metin,
       ISNULL(k.Sehir + N', ', N'') + ISNULL(u.UlkeAdi, N'') AS ek
FROM dbo.Kurum AS k
LEFT JOIN dbo.Ulke AS u ON u.UlkeKodu = k.UlkeKodu
WHERE k.KurumAdi COLLATE Latin1_General_CI_AI LIKE ?
ORDER BY CASE WHEN k.UlkeKodu = 'TR' THEN 0 ELSE 1 END, k.KurumAdi;""",
    "dergi": """
SELECT TOP (15) d.DergiID AS id, d.DergiAdi AS metin, ISNULL(d.ISSN, N'') AS ek
FROM dbo.Dergi AS d
WHERE d.DergiAdi COLLATE Latin1_General_CI_AI LIKE ?
ORDER BY d.DergiAdi;""",
    "konu": """
SELECT TOP (15) k.KonuID AS id, k.KonuAdi AS metin,
       a.AlanAdi + N' > ' + aa.AltAlanAdi AS ek
FROM dbo.Konu AS k
INNER JOIN dbo.AltAlan AS aa ON aa.AltAlanID = k.AltAlanID
INNER JOIN dbo.Alan    AS a  ON a.AlanID = aa.AlanID
WHERE k.KonuAdi COLLATE Latin1_General_CI_AI LIKE ?
   OR aa.AltAlanAdi COLLATE Latin1_General_CI_AI LIKE ?
   OR a.AlanAdi COLLATE Latin1_General_CI_AI LIKE ?
ORDER BY k.KonuAdi;""",
}


@bp.route("/api/ara/<tur>")
def api_ara(tur):
    sql = ARAMA_SORGULARI.get(tur)
    q = request.args.get("q", "").strip()
    if not sql or len(q) < 2:
        return Response("[]", mimetype="application/json")
    params = [f"%{q}%"] * sql.count("?")
    return Response(json.dumps(db.sorgula(sql, params), ensure_ascii=False),
                    mimetype="application/json")
