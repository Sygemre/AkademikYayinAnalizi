"""
rotalar/raporlar.py - Hazır raporlar (yazdırılabilir).

    GET /raporlar            rapor seçim sayfası
    GET /raporlar/kurum      Kurum Karnesi          (kurum + yıl aralığı)
    GET /raporlar/donem      Dönem Karşılaştırma    (iki yıl aralığı)
    GET /raporlar/alan       Alan Raporu            (alan + yıl aralığı)

Raporlardaki bütün tablo ve grafikler, seçilen kriterlerle (parametreli)
çalıştırılan SQL sorgularının güncel sonucudur.
"""
from flask import Blueprint, render_template, request

import db
from ortak import tam_sayi

bp = Blueprint("rapor", __name__, url_prefix="/raporlar")


def _yil_araligi(bas_adi="bas", bit_adi="bit", vars_bas=None, vars_bit=None) -> tuple[int, int]:
    sinir = db.tek_satir("SELECT MIN(YayinYili) AS EnAz, MAX(YayinYili) AS EnCok FROM dbo.Yayin;")
    bas = tam_sayi(request.args.get(bas_adi), vars_bas or sinir["EnAz"] or 1900, 1900, 2100)
    bit = tam_sayi(request.args.get(bit_adi), vars_bit or sinir["EnCok"] or 2100, 1900, 2100)
    return (bas, bit) if bas <= bit else (bit, bas)


@bp.route("")
def index():
    return render_template("rapor_index.html")


# ===========================================================================
# 1) KURUM KARNESİ
# ===========================================================================
KURUM_BILDIRIM = "DECLARE @KurumID INT = ?, @BasYil SMALLINT = ?, @BitYil SMALLINT = ?;\n"

# Kurumun seçilen dönemdeki yayınları (KY)
KURUM_CTE = """WITH KY AS (
    SELECT y.YayinID, y.Baslik, y.YayinYili, y.AtifSayisi,
           CASE WHEN ae.YayinID IS NULL THEN 0 ELSE 1 END AS Acik,
           CASE WHEN EXISTS (SELECT 1
                             FROM dbo.vw_KurumYayin AS k2
                             INNER JOIN dbo.Kurum AS kk ON kk.KurumID = k2.KurumID
                             WHERE k2.YayinID = y.YayinID AND kk.UlkeKodu <> 'TR')
                THEN 1 ELSE 0 END AS Uluslararasi
    FROM dbo.vw_KurumYayin AS ky
    INNER JOIN dbo.Yayin AS y ON y.YayinID = ky.YayinID
    LEFT  JOIN dbo.AcikErisimBilgisi AS ae ON ae.YayinID = y.YayinID
    WHERE ky.KurumID = @KurumID
      AND y.YayinYili BETWEEN @BasYil AND @BitYil
)
"""

KURUM_SORGULARI = {
    "ozet": """
SELECT COUNT(*)                                   AS YayinSayisi,
       ISNULL(SUM(KY.AtifSayisi), 0)              AS ToplamAtif,
       CONVERT(DECIMAL(10,2), ISNULL(AVG(CONVERT(DECIMAL(12,4), KY.AtifSayisi)), 0)) AS OrtalamaAtif,
       ISNULL(MAX(KY.AtifSayisi), 0)              AS EnYuksekAtif,
       CONVERT(DECIMAL(5,1), 100.0 * SUM(KY.Acik) / NULLIF(COUNT(*), 0))         AS AcikErisimOrani,
       CONVERT(DECIMAL(5,1), 100.0 * SUM(KY.Uluslararasi) / NULLIF(COUNT(*), 0)) AS UluslararasiOran,
       ISNULL((SELECT MAX(s.Sira)
                 FROM (SELECT k3.AtifSayisi,
                              ROW_NUMBER() OVER (ORDER BY k3.AtifSayisi DESC) AS Sira
                         FROM KY AS k3) AS s
                WHERE s.AtifSayisi >= s.Sira), 0) AS HIndeksi
FROM KY;""",
    "yillik": """
SELECT KY.YayinYili AS Yil, COUNT(*) AS YayinSayisi, SUM(KY.AtifSayisi) AS ToplamAtif
FROM KY
GROUP BY KY.YayinYili
ORDER BY KY.YayinYili;""",
    "alanlar": """
SELECT TOP (8) a.AlanAdi, COUNT(*) AS YayinSayisi,
       CONVERT(DECIMAL(10,2), AVG(CONVERT(DECIMAL(12,4), KY.AtifSayisi))) AS OrtalamaAtif
FROM KY
INNER JOIN dbo.YayinKonu AS yk ON yk.YayinID = KY.YayinID AND yk.BirincilMi = 1
INNER JOIN dbo.Konu      AS k  ON k.KonuID = yk.KonuID
INNER JOIN dbo.AltAlan   AS aa ON aa.AltAlanID = k.AltAlanID
INNER JOIN dbo.Alan      AS a  ON a.AlanID = aa.AlanID
GROUP BY a.AlanID, a.AlanAdi
ORDER BY YayinSayisi DESC, a.AlanAdi;""",
    "yayinlar": """
SELECT TOP (10) KY.YayinID, KY.Baslik, KY.YayinYili, KY.AtifSayisi
FROM KY
ORDER BY KY.AtifSayisi DESC, KY.YayinID;""",
    "ortaklar": """
SELECT TOP (10) k.KurumAdi, u.UlkeAdi, COUNT(*) AS OrtakYayinSayisi
FROM KY
INNER JOIN dbo.vw_KurumYayin AS ky2 ON ky2.YayinID = KY.YayinID AND ky2.KurumID <> @KurumID
INNER JOIN dbo.Kurum AS k ON k.KurumID = ky2.KurumID
LEFT  JOIN dbo.Ulke  AS u ON u.UlkeKodu = k.UlkeKodu
GROUP BY k.KurumID, k.KurumAdi, u.UlkeAdi
ORDER BY OrtakYayinSayisi DESC, k.KurumAdi;""",
}


@bp.route("/kurum")
def kurum():
    bas, bit = _yil_araligi()
    kurum_id = tam_sayi(request.args.get("kurum_id"))
    if kurum_id is None:        # varsayılan: en çok yayını olan Türkiye kurumu
        kurum_id = db.tek_deger("""
            SELECT TOP (1) KurumID FROM dbo.vw_KurumPerformans
            WHERE UlkeKodu = 'TR' ORDER BY YayinSayisi DESC, KurumID;""")
    kurum_bilgisi = db.tek_satir(
        "SELECT * FROM dbo.vw_KurumPerformans WHERE KurumID = ?;", [kurum_id])

    veri = {}
    if kurum_bilgisi:
        params = [kurum_id, bas, bit]
        for ad, sql in KURUM_SORGULARI.items():
            satirlar = db.sorgula(KURUM_BILDIRIM + KURUM_CTE + sql, params)
            veri[ad] = satirlar[0] if ad == "ozet" else satirlar
    return render_template("rapor_kurum.html", kurum=kurum_bilgisi, veri=veri, bas=bas, bit=bit)


# ===========================================================================
# 2) DÖNEM KARŞILAŞTIRMA
# ===========================================================================
DONEM_BILDIRIM = ("DECLARE @D1Bas SMALLINT = ?, @D1Bit SMALLINT = ?, "
                  "@D2Bas SMALLINT = ?, @D2Bit SMALLINT = ?;\n")

DONEM_SORGULARI = {
    "genel": """
SELECT d.Donem,
       COUNT(*)                                     AS YayinSayisi,
       ISNULL(SUM(v.AtifSayisi), 0)                 AS ToplamAtif,
       CONVERT(DECIMAL(10,2), AVG(CONVERT(DECIMAL(12,4), v.AtifSayisi)))   AS OrtalamaAtif,
       CONVERT(DECIMAL(5,1), 100.0 * SUM(CASE WHEN v.AcikErisimMi = 1 THEN 1 ELSE 0 END) / COUNT(*)) AS AcikErisimOrani,
       CONVERT(DECIMAL(5,2), AVG(CONVERT(DECIMAL(12,4), v.YazarSayisi)))   AS OrtalamaYazarSayisi,
       COUNT(DISTINCT v.DergiID)                    AS DergiSayisi
FROM dbo.vw_YayinDetay AS v
CROSS APPLY (SELECT CASE WHEN v.YayinYili BETWEEN @D1Bas AND @D1Bit THEN 1
                         WHEN v.YayinYili BETWEEN @D2Bas AND @D2Bit THEN 2 END AS Donem) AS d
WHERE d.Donem IS NOT NULL
GROUP BY d.Donem
ORDER BY d.Donem;""",
    "alanlar": """
SELECT o.AlanAdi,
       SUM(CASE WHEN o.YayinYili BETWEEN @D1Bas AND @D1Bit THEN o.YayinSayisi ELSE 0 END) AS Donem1Yayin,
       SUM(CASE WHEN o.YayinYili BETWEEN @D2Bas AND @D2Bit THEN o.YayinSayisi ELSE 0 END) AS Donem2Yayin,
       CONVERT(DECIMAL(8,1),
           100.0 * (SUM(CASE WHEN o.YayinYili BETWEEN @D2Bas AND @D2Bit THEN o.YayinSayisi ELSE 0 END)
                  - SUM(CASE WHEN o.YayinYili BETWEEN @D1Bas AND @D1Bit THEN o.YayinSayisi ELSE 0 END))
           / NULLIF(SUM(CASE WHEN o.YayinYili BETWEEN @D1Bas AND @D1Bit THEN o.YayinSayisi ELSE 0 END), 0)
       ) AS DegisimYuzdesi,
       CONVERT(DECIMAL(10,2),
           1.0 * SUM(CASE WHEN o.YayinYili BETWEEN @D1Bas AND @D1Bit THEN o.ToplamAtif ELSE 0 END)
           / NULLIF(SUM(CASE WHEN o.YayinYili BETWEEN @D1Bas AND @D1Bit THEN o.YayinSayisi ELSE 0 END), 0)
       ) AS Donem1OrtalamaAtif,
       CONVERT(DECIMAL(10,2),
           1.0 * SUM(CASE WHEN o.YayinYili BETWEEN @D2Bas AND @D2Bit THEN o.ToplamAtif ELSE 0 END)
           / NULLIF(SUM(CASE WHEN o.YayinYili BETWEEN @D2Bas AND @D2Bit THEN o.YayinSayisi ELSE 0 END), 0)
       ) AS Donem2OrtalamaAtif
FROM dbo.vw_AlanYilOzet AS o
GROUP BY o.AlanID, o.AlanAdi
HAVING SUM(CASE WHEN o.YayinYili BETWEEN @D1Bas AND @D1Bit
                  OR o.YayinYili BETWEEN @D2Bas AND @D2Bit THEN o.YayinSayisi ELSE 0 END) > 0
ORDER BY Donem2Yayin DESC, o.AlanAdi;""",
}


@bp.route("/donem")
def donem():
    d1 = _yil_araligi("d1_bas", "d1_bit", 2016, 2020)
    d2 = _yil_araligi("d2_bas", "d2_bit", 2021, 2025)
    params = [d1[0], d1[1], d2[0], d2[1]]
    genel = {s["Donem"]: s for s in db.sorgula(DONEM_BILDIRIM + DONEM_SORGULARI["genel"], params)}
    alanlar = db.sorgula(DONEM_BILDIRIM + DONEM_SORGULARI["alanlar"], params)
    return render_template("rapor_donem.html", d1=d1, d2=d2, genel=genel, alanlar=alanlar)


# ===========================================================================
# 3) ALAN RAPORU
# ===========================================================================
ALAN_BILDIRIM = "DECLARE @AlanID SMALLINT = ?, @BasYil SMALLINT = ?, @BitYil SMALLINT = ?;\n"

ALAN_CTE = """WITH AY AS (
    SELECT v.YayinID, v.Baslik, v.YayinYili, v.AltAlanAdi, v.DergiID, v.DergiAdi,
           v.AtifSayisi, v.AcikErisimMi
    FROM dbo.vw_YayinDetay AS v
    WHERE v.AlanID = @AlanID
      AND v.YayinYili BETWEEN @BasYil AND @BitYil
)
"""

ALAN_SORGULARI = {
    "ozet": """
SELECT COUNT(*)                        AS YayinSayisi,
       ISNULL(SUM(AY.AtifSayisi), 0)   AS ToplamAtif,
       CONVERT(DECIMAL(10,2), ISNULL(AVG(CONVERT(DECIMAL(12,4), AY.AtifSayisi)), 0)) AS OrtalamaAtif,
       CONVERT(DECIMAL(5,1), 100.0 * SUM(CASE WHEN AY.AcikErisimMi = 1 THEN 1 ELSE 0 END)
                             / NULLIF(COUNT(*), 0)) AS AcikErisimOrani,
       CONVERT(DECIMAL(5,1), 100.0 * COUNT(*)
               / NULLIF((SELECT COUNT(*) FROM dbo.Yayin AS y
                          WHERE y.YayinYili BETWEEN @BasYil AND @BitYil), 0)) AS ToplamIcindekiPay,
       COUNT(DISTINCT AY.DergiID)      AS DergiSayisi
FROM AY;""",
    "yillik": """
SELECT AY.YayinYili AS Yil, COUNT(*) AS YayinSayisi
FROM AY
GROUP BY AY.YayinYili
ORDER BY AY.YayinYili;""",
    "alt_alanlar": """
SELECT TOP (10) AY.AltAlanAdi, COUNT(*) AS YayinSayisi,
       CONVERT(DECIMAL(10,2), AVG(CONVERT(DECIMAL(12,4), AY.AtifSayisi))) AS OrtalamaAtif
FROM AY
GROUP BY AY.AltAlanAdi
ORDER BY YayinSayisi DESC, AY.AltAlanAdi;""",
    "kurumlar": """
SELECT TOP (10) k.KurumAdi, k.Sehir, COUNT(*) AS YayinSayisi, SUM(AY.AtifSayisi) AS ToplamAtif
FROM AY
INNER JOIN dbo.vw_KurumYayin AS ky ON ky.YayinID = AY.YayinID
INNER JOIN dbo.Kurum AS k ON k.KurumID = ky.KurumID
WHERE k.UlkeKodu = 'TR'
GROUP BY k.KurumID, k.KurumAdi, k.Sehir
ORDER BY YayinSayisi DESC, ToplamAtif DESC;""",
    "dergiler": """
SELECT TOP (10) AY.DergiAdi, COUNT(*) AS YayinSayisi,
       CONVERT(DECIMAL(10,2), AVG(CONVERT(DECIMAL(12,4), AY.AtifSayisi))) AS OrtalamaAtif
FROM AY
WHERE AY.DergiAdi IS NOT NULL
GROUP BY AY.DergiID, AY.DergiAdi
ORDER BY YayinSayisi DESC, AY.DergiAdi;""",
    "yayinlar": """
SELECT TOP (10) AY.YayinID, AY.Baslik, AY.YayinYili, AY.AtifSayisi
FROM AY
ORDER BY AY.AtifSayisi DESC, AY.YayinID;""",
}


@bp.route("/alan")
def alan():
    bas, bit = _yil_araligi()
    alanlar = db.sorgula("SELECT AlanID, AlanAdi FROM dbo.Alan ORDER BY AlanAdi;")
    alan_id = tam_sayi(request.args.get("alan_id"))
    if alan_id is None:         # varsayılan: en çok yayını olan alan
        alan_id = db.tek_deger("""
            SELECT TOP (1) AlanID FROM dbo.vw_AlanYilOzet
            GROUP BY AlanID ORDER BY SUM(YayinSayisi) DESC;""")
    secili = db.tek_satir("""
        SELECT a.AlanID, a.AlanAdi, an.AnaAlanAdi
        FROM dbo.Alan AS a INNER JOIN dbo.AnaAlan AS an ON an.AnaAlanID = a.AnaAlanID
        WHERE a.AlanID = ?;""", [alan_id])

    veri = {}
    if secili:
        params = [alan_id, bas, bit]
        for ad, sql in ALAN_SORGULARI.items():
            satirlar = db.sorgula(ALAN_BILDIRIM + ALAN_CTE + sql, params)
            veri[ad] = satirlar[0] if ad == "ozet" else satirlar
    return render_template("rapor_alan.html", alanlar=alanlar, secili=secili, veri=veri,
                           bas=bas, bit=bit)
