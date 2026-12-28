/* ============================================================================
   BÖLÜM 2 - GÖRÜNÜMLER (VIEW)
   Sık kullanılan birleştirme ve özetleri tek yerde toplar; hem web uygulaması
   hem de analiz sorguları bu görünümleri kullanır.
   ============================================================================ */
USE AkademikYayinDB;
GO

-- V01: vw_YayinDetay
-- Amaç : Bir yayının tüm tanımlayıcı bilgilerini (tür, dil, dergi, yayıncı,
--        birincil konu ve alan hiyerarşisi, açık erişim durumu, yazar sayısı)
--        tek satırda sunmak.
CREATE OR ALTER VIEW dbo.vw_YayinDetay
AS
SELECT  y.YayinID,
        y.Baslik,
        y.DOI,
        y.YayinTarihi,
        y.YayinYili,
        yt.TurAdi                                   AS YayinTuru,
        dl.DilAdi                                   AS Dil,
        d.DergiID,
        d.DergiAdi,
        yc.YayinciAdi,
        k.KonuAdi,
        aa.AltAlanAdi,
        a.AlanID,
        a.AlanAdi,
        an.AnaAlanID,
        an.AnaAlanAdi,
        y.AtifSayisi,
        y.ReferansSayisi,
        CONVERT(BIT, CASE WHEN ae.YayinID IS NULL THEN 0 ELSE 1 END) AS AcikErisimMi,
        ISNULL(ae.ErisimTuru, N'Kapalı')            AS ErisimTuru,
        (SELECT COUNT(*) FROM dbo.YayinYazar AS yy
          WHERE yy.YayinID = y.YayinID)             AS YazarSayisi,
        vk.KaynakAdi                                AS VeriKaynagi,
        y.KayitTarihi,
        y.GuncellemeTarihi
FROM dbo.Yayin AS y
INNER JOIN dbo.YayinTuru   AS yt ON yt.YayinTuruID = y.YayinTuruID
INNER JOIN dbo.VeriKaynagi AS vk ON vk.VeriKaynagiID = y.VeriKaynagiID
LEFT  JOIN dbo.Dil         AS dl ON dl.DilKodu = y.DilKodu
LEFT  JOIN dbo.Dergi       AS d  ON d.DergiID = y.DergiID
LEFT  JOIN dbo.Yayinci     AS yc ON yc.YayinciID = d.YayinciID
LEFT  JOIN dbo.YayinKonu   AS yk ON yk.YayinID = y.YayinID AND yk.BirincilMi = 1
LEFT  JOIN dbo.Konu        AS k  ON k.KonuID = yk.KonuID
LEFT  JOIN dbo.AltAlan     AS aa ON aa.AltAlanID = k.AltAlanID
LEFT  JOIN dbo.Alan        AS a  ON a.AlanID = aa.AlanID
LEFT  JOIN dbo.AnaAlan     AS an ON an.AnaAlanID = a.AnaAlanID
LEFT  JOIN dbo.AcikErisimBilgisi AS ae ON ae.YayinID = y.YayinID;
GO

-- V02: vw_KurumYayin
-- Amaç : Bir kurumun katkı verdiği yayınları TEKİL olarak listelemek.
--        (Aynı kurumdan birden çok yazar olsa da yayın bir kez sayılır.)
CREATE OR ALTER VIEW dbo.vw_KurumYayin
AS
SELECT DISTINCT yyk.KurumID, yyk.YayinID
FROM dbo.YayinYazarKurum AS yyk;
GO

-- V03: vw_KurumPerformans
-- Amaç : Kurum bazında yayın sayısı, atıf istatistikleri ve açık erişim oranı.
CREATE OR ALTER VIEW dbo.vw_KurumPerformans
AS
SELECT  k.KurumID,
        k.KurumAdi,
        kt.TurAdi                                         AS KurumTuru,
        k.UlkeKodu,
        u.UlkeAdi,
        k.Sehir,
        COUNT(y.YayinID)                                  AS YayinSayisi,
        ISNULL(SUM(y.AtifSayisi), 0)                      AS ToplamAtif,
        CONVERT(DECIMAL(10,2), ISNULL(AVG(CONVERT(DECIMAL(12,4), y.AtifSayisi)), 0)) AS OrtalamaAtif,
        ISNULL(MAX(y.AtifSayisi), 0)                      AS EnYuksekAtif,
        COUNT(ae.YayinID)                                 AS AcikErisimSayisi,
        CONVERT(DECIMAL(5,1),
                CASE WHEN COUNT(y.YayinID) = 0 THEN 0
                     ELSE 100.0 * COUNT(ae.YayinID) / COUNT(y.YayinID) END) AS AcikErisimOrani
FROM dbo.Kurum AS k
INNER JOIN dbo.KurumTuru AS kt ON kt.KurumTuruID = k.KurumTuruID
LEFT  JOIN dbo.Ulke      AS u  ON u.UlkeKodu = k.UlkeKodu
LEFT  JOIN dbo.vw_KurumYayin AS ky ON ky.KurumID = k.KurumID
LEFT  JOIN dbo.Yayin     AS y  ON y.YayinID = ky.YayinID
LEFT  JOIN dbo.AcikErisimBilgisi AS ae ON ae.YayinID = y.YayinID
GROUP BY k.KurumID, k.KurumAdi, kt.TurAdi, k.UlkeKodu, u.UlkeAdi, k.Sehir;
GO

-- V04: vw_YazarPerformans
-- Amaç : Yazar bazında yayın sayısı, atıf toplamı/ortalaması ve etkin olduğu yıllar.
CREATE OR ALTER VIEW dbo.vw_YazarPerformans
AS
SELECT  z.YazarID,
        z.AdSoyad,
        z.ORCID,
        COUNT(y.YayinID)                 AS YayinSayisi,
        ISNULL(SUM(y.AtifSayisi), 0)     AS ToplamAtif,
        CONVERT(DECIMAL(10,2), ISNULL(AVG(CONVERT(DECIMAL(12,4), y.AtifSayisi)), 0)) AS OrtalamaAtif,
        MIN(y.YayinYili)                 AS IlkYayinYili,
        MAX(y.YayinYili)                 AS SonYayinYili,
        SUM(CASE WHEN yy.SorumluYazarMi = 1 THEN 1 ELSE 0 END) AS SorumluYazarlikSayisi
FROM dbo.Yazar AS z
LEFT JOIN dbo.YayinYazar AS yy ON yy.YazarID = z.YazarID
LEFT JOIN dbo.Yayin      AS y  ON y.YayinID = yy.YayinID
GROUP BY z.YazarID, z.AdSoyad, z.ORCID;
GO

-- V05: vw_AlanYilOzet
-- Amaç : Alan ve yıl kırılımında yayın sayısı, atıf ve açık erişim özeti
--        (dönem karşılaştırmaları ve ısı haritası için).
CREATE OR ALTER VIEW dbo.vw_AlanYilOzet
AS
SELECT  a.AlanID,
        a.AlanAdi,
        an.AnaAlanAdi,
        y.YayinYili,
        COUNT(*)                         AS YayinSayisi,
        SUM(y.AtifSayisi)                AS ToplamAtif,
        CONVERT(DECIMAL(10,2), AVG(CONVERT(DECIMAL(12,4), y.AtifSayisi))) AS OrtalamaAtif,
        COUNT(ae.YayinID)                AS AcikErisimSayisi
FROM dbo.Yayin AS y
INNER JOIN dbo.YayinKonu AS yk ON yk.YayinID = y.YayinID AND yk.BirincilMi = 1
INNER JOIN dbo.Konu      AS k  ON k.KonuID = yk.KonuID
INNER JOIN dbo.AltAlan   AS aa ON aa.AltAlanID = k.AltAlanID
INNER JOIN dbo.Alan      AS a  ON a.AlanID = aa.AlanID
INNER JOIN dbo.AnaAlan   AS an ON an.AnaAlanID = a.AnaAlanID
LEFT  JOIN dbo.AcikErisimBilgisi AS ae ON ae.YayinID = y.YayinID
GROUP BY a.AlanID, a.AlanAdi, an.AnaAlanAdi, y.YayinYili;
GO

-- V06: vw_UlkeIsBirligi
-- Amaç : Ülke bazında, o ülkeden en az bir kurumun katkı verdiği yayınların
--        sayısı ve atıf özeti (uluslararası iş birliği analizi için).
CREATE OR ALTER VIEW dbo.vw_UlkeIsBirligi
AS
SELECT  u.UlkeKodu,
        u.UlkeAdi,
        b.BolgeAdi,
        u.GelirGrubu,
        COUNT(DISTINCT ky.YayinID)       AS YayinSayisi,
        COUNT(DISTINCT k.KurumID)        AS KurumSayisi
FROM dbo.Ulke AS u
LEFT JOIN dbo.Bolge AS b ON b.BolgeID = u.BolgeID
LEFT JOIN dbo.Kurum AS k ON k.UlkeKodu = u.UlkeKodu
LEFT JOIN dbo.vw_KurumYayin AS ky ON ky.KurumID = k.KurumID
GROUP BY u.UlkeKodu, u.UlkeAdi, b.BolgeAdi, u.GelirGrubu;
GO

-- V07: vw_DergiOzet
-- Amaç : Dergi bazında yayıncı bilgisi, yayın sayısı ve atıf özeti
--        (dergi yönetim ekranı ve dergi raporları için).
CREATE OR ALTER VIEW dbo.vw_DergiOzet
AS
SELECT  d.DergiID,
        d.DergiAdi,
        d.ISSN,
        d.KaynakTuru,
        CASE WHEN d.AcikErisimMi = 1 THEN N'Evet' ELSE N'Hayır' END AS AcikErisim,
        d.YayinciID,
        yc.YayinciAdi,
        COUNT(y.YayinID)                 AS YayinSayisi,
        ISNULL(SUM(y.AtifSayisi), 0)     AS ToplamAtif,
        CONVERT(DECIMAL(10,2), ISNULL(AVG(CONVERT(DECIMAL(12,4), y.AtifSayisi)), 0)) AS OrtalamaAtif
FROM dbo.Dergi AS d
LEFT JOIN dbo.Yayinci AS yc ON yc.YayinciID = d.YayinciID
LEFT JOIN dbo.Yayin   AS y  ON y.DergiID = d.DergiID
GROUP BY d.DergiID, d.DergiAdi, d.ISSN, d.KaynakTuru, d.AcikErisimMi, d.YayinciID, yc.YayinciAdi;
GO
