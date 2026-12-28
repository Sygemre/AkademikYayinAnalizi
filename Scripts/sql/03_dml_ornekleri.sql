/* ============================================================================
   BÖLÜM 3 - VERİ EKLEME, GÜNCELLEME VE SİLME (INSERT / UPDATE / DELETE)
   ----------------------------------------------------------------------------
   Bu bölümdeki komutlar, web uygulamasının yönetim ekranlarında yapılan
   işlemlerin SQL karşılığıdır (uygulamadaki parametreli halleri "SQL Sorgu
   Paneli > Veri İşleme Komutları" ekranında listelenir).

   Komutlar bir senaryo izler: örnek bir yayıncı, dergi, kurum, iki yazar ve
   bir yayın eklenir (INSERT), bu kayıtlar güncellenir (UPDATE) ve en sonunda
   tamamı silinir (DELETE). Böylece betik veritabanındaki gerçek verileri
   değiştirmez ve istenildiği kadar tekrar çalıştırılabilir.

   Örnek kayıtlar OpenAlexID alanındaki 'ORNEK-' ön ekiyle işaretlenmiştir.
   Tüm bölüm tek bir işlem (transaction) içindedir; herhangi bir komut hata
   verirse XACT_ABORT sayesinde yapılanların tamamı geri alınır.
   ============================================================================ */
USE AkademikYayinDB;
GO
SET ANSI_NULLS, QUOTED_IDENTIFIER, ANSI_PADDING, ANSI_WARNINGS, ARITHABORT, CONCAT_NULL_YIELDS_NULL ON;
SET NUMERIC_ROUNDABORT OFF;
SET XACT_ABORT ON;
SET NOCOUNT ON;
GO

BEGIN TRANSACTION;

DECLARE @YayinID INT;       -- eklenecek örnek yayının kimliği

/* ----------------------------------------------------------------------------
   3.1  INSERT KOMUTLARI
   ---------------------------------------------------------------------------- */

-- I01 - Yeni yayıncı ekleme
-- Amaç: Sistemde olmayan bir yayınevini tanımlamak (Yönetim > Yayıncılar > Yeni Yayıncı).
INSERT INTO dbo.Yayinci (OpenAlexID, YayinciAdi)
VALUES ('ORNEK-P1', N'Örnek Üniversite Yayınevi');

-- I02 - Yeni dergi ekleme (yayıncısı alt sorgu ile bulunur)
-- Amaç: Yayınların bağlanacağı dergiyi tanımlamak. KaynakTuru yazılmadığı için
--       DEFAULT kısıtı devreye girer ve 'Dergi' değeri atanır.
INSERT INTO dbo.Dergi (OpenAlexID, DergiAdi, ISSN, AcikErisimMi, YayinciID)
VALUES ('ORNEK-S1', N'Örnek Veri Bilimi Dergisi', '9999-9994', 0,
        (SELECT YayinciID FROM dbo.Yayinci WHERE OpenAlexID = 'ORNEK-P1'));

-- I03 - Yeni ülke ekleme
-- Amaç: Kurumların bağlanacağı ülke kaydını oluşturmak (kod iki büyük harf olmalıdır).
INSERT INTO dbo.Ulke (UlkeKodu, UlkeAdi, BolgeID, GelirGrubu)
VALUES ('XX', N'Örnek Ülke', NULL, N'Üst-orta');

-- I04 - Ülkenin Ar-Ge göstergelerini ekleme (tek komutla birden çok satır)
-- Amaç: Ülkenin yıllara göre Ar-Ge harcamasının GSYH'ye oranını kaydetmek.
INSERT INTO dbo.UlkeArGeGostergesi (UlkeKodu, Yil, ArGeHarcamaOrani)
VALUES ('XX', 2022, 1.10),
       ('XX', 2023, 1.25);

-- I05 - Yeni kurum ekleme
-- Amaç: Yazarların çalıştığı kurumu tanımlamak (Yönetim > Kurumlar > Yeni Kurum).
INSERT INTO dbo.Kurum (OpenAlexID, KurumAdi, KurumTuruID, UlkeKodu, Sehir)
VALUES ('ORNEK-K1', N'Örnek Teknik Üniversitesi',
        (SELECT KurumTuruID FROM dbo.KurumTuru WHERE TurAdi = N'Üniversite'), 'XX', N'Örnekkent');

-- I06 - Yeni yazar ekleme (iki yazar)
-- Amaç: Yayınlara bağlanacak araştırmacıları kaydetmek. ORCID biçimi CHECK ile denetlenir.
INSERT INTO dbo.Yazar (OpenAlexID, AdSoyad, ORCID)
VALUES ('ORNEK-A1', N'Deniz Örnek',  '0009-9999-9999-9991'),
       ('ORNEK-A2', N'Umut Deneme',  NULL);

-- I07 - Yeni yayın ekleme
-- Amaç: Yayın formundan girilen yayını kaydetmek (Yayınlar > Yeni Yayın). AtifSayisi,
--       VeriKaynagiID (3 = Manuel Giriş) ve KayitTarihi DEFAULT kısıtlarından gelir.
INSERT INTO dbo.Yayin (OpenAlexID, DOI, Baslik, YayinTarihi, YayinTuruID, DilKodu, DergiID, ReferansSayisi)
VALUES ('ORNEK-W1', '10.99999/ornek.2024.001',
        N'Açık Veri Kaynaklarıyla Akademik Yayın Analizi: Örnek Bir Çalışma', '2024-05-20',
        (SELECT YayinTuruID FROM dbo.YayinTuru WHERE TurAdi = N'Makale'), 'tr',
        (SELECT DergiID FROM dbo.Dergi WHERE OpenAlexID = 'ORNEK-S1'), 32);

SET @YayinID = SCOPE_IDENTITY();

-- I08 - Yayına yazar bağlama (çoka çok ilişki, INSERT ... SELECT)
-- Amaç: Yazarları sıra numarasıyla yayına bağlamak (Yayın Ayrıntısı > Yazar Ekle).
INSERT INTO dbo.YayinYazar (YayinID, YazarID, YazarSirasi, SorumluYazarMi)
SELECT @YayinID, z.YazarID,
       CASE z.OpenAlexID WHEN 'ORNEK-A1' THEN 1 ELSE 2 END,
       CASE z.OpenAlexID WHEN 'ORNEK-A1' THEN 1 ELSE 0 END
FROM dbo.Yazar AS z
WHERE z.OpenAlexID IN ('ORNEK-A1', 'ORNEK-A2');

-- I09 - Yazarların o yayındaki kurumunu bağlama (INSERT ... SELECT ve JOIN)
-- Amaç: Yayındaki her yazarın kurum (adres) bilgisini kaydetmek.
INSERT INTO dbo.YayinYazarKurum (YayinID, YazarID, KurumID)
SELECT yy.YayinID, yy.YazarID, k.KurumID
FROM dbo.YayinYazar AS yy
CROSS JOIN dbo.Kurum AS k
WHERE yy.YayinID = @YayinID
  AND k.OpenAlexID = 'ORNEK-K1';

-- I10 - Açık erişim bilgisi ekleme (bire bir ilişki)
-- Amaç: Yayının açık erişim türünü ve bağlantısını kaydetmek (yayın başına en çok bir kayıt).
INSERT INTO dbo.AcikErisimBilgisi (YayinID, ErisimTuru, ErisimURL, Lisans, MakaleIslemUcretiUSD)
VALUES (@YayinID, N'Yeşil', N'https://ornek.edu/yayin/2024-001', 'cc-by', NULL);

-- I11 - Anahtar kelime ekleme (yalnızca sözlükte yoksa)
-- Amaç: Aynı kelimenin ikinci kez eklenmesini önleyerek kelime sözlüğünü büyütmek.
INSERT INTO dbo.AnahtarKelime (Kelime)
SELECT v.Kelime
FROM (VALUES (N'örnek anahtar kelime')) AS v (Kelime)
WHERE NOT EXISTS (SELECT 1 FROM dbo.AnahtarKelime AS a WHERE a.Kelime = v.Kelime);

-- I12 - Yayına anahtar kelime bağlama (çoka çok ilişki)
-- Amaç: Yayını anahtar kelimeyle ilişkilendirmek (Yayın Ayrıntısı > Anahtar Kelime Ekle).
INSERT INTO dbo.YayinAnahtarKelime (YayinID, AnahtarKelimeID, Skor)
SELECT @YayinID, a.AnahtarKelimeID, 0.9000
FROM dbo.AnahtarKelime AS a
WHERE a.Kelime = N'örnek anahtar kelime';

-- I13 - Yıllık atıf kayıtlarını ekleme (zaman serisi)
-- Amaç: Yayının yıllara göre aldığı atıf sayılarını kaydetmek.
INSERT INTO dbo.YayinYillikAtif (YayinID, Yil, AtifSayisi)
VALUES (@YayinID, 2024, 3),
       (@YayinID, 2025, 7),
       (@YayinID, 2026, 2);

/* ----------------------------------------------------------------------------
   3.2  UPDATE KOMUTLARI
   ---------------------------------------------------------------------------- */

-- U01 - Yayının başlık ve referans bilgisini güncelleme
-- Amaç: Hatalı girilen yayın bilgilerini düzeltmek (Yayın Ayrıntısı > Düzenle).
--       TR_Yayin_GuncellemeTarihi tetikleyicisi GuncellemeTarihi alanını kendiliğinden yazar.
UPDATE dbo.Yayin
   SET Baslik = N'Açık Veri Kaynaklarıyla Akademik Yayın Analizi: Türkiye Örneği',
       ReferansSayisi = 35
 WHERE YayinID = @YayinID;

-- U02 - Derginin açık erişim durumunu güncelleme
-- Amaç: Açık erişime geçen bir derginin durumunu işlemek (Yönetim > Dergiler > Düzenle).
UPDATE dbo.Dergi
   SET AcikErisimMi = 1
 WHERE OpenAlexID = 'ORNEK-S1';

-- U03 - Kurumun şehir ve web sitesi bilgisini güncelleme
-- Amaç: Eksik kurum bilgilerini tamamlamak (Yönetim > Kurumlar > Düzenle).
UPDATE dbo.Kurum
   SET Sehir = N'Yeni Örnekkent',
       WebSitesi = N'https://www.ornek.edu'
 WHERE OpenAlexID = 'ORNEK-K1';

-- U04 - Sorumlu yazarı değiştirme (CASE ile koşullu güncelleme)
-- Amaç: Yayının sorumlu yazarını ikinci yazar yapmak; tek komutla eski işaret kaldırılır, yenisi konur.
UPDATE dbo.YayinYazar
   SET SorumluYazarMi = CASE WHEN YazarSirasi = 2 THEN 1 ELSE 0 END
 WHERE YayinID = @YayinID;

-- U05 - Açık erişim türünü ve makale işlem ücretini güncelleme
-- Amaç: Yayının erişim modeli değiştiğinde kaydı güncellemek (Yayın Ayrıntısı > Açık Erişim).
UPDATE dbo.AcikErisimBilgisi
   SET ErisimTuru = N'Altın',
       MakaleIslemUcretiUSD = 1200.00
 WHERE YayinID = @YayinID;

-- U06 - Son yılın atıf sayısını güncelleme (JOIN ile UPDATE)
-- Amaç: Örnek dergide yayımlanan yayınların 2026 yılı atıf kaydını yeni gelen bilgiyle artırmak.
UPDATE ya
   SET ya.AtifSayisi = ya.AtifSayisi + 4
  FROM dbo.YayinYillikAtif AS ya
  INNER JOIN dbo.Yayin AS y ON y.YayinID = ya.YayinID
  INNER JOIN dbo.Dergi AS d ON d.DergiID = y.DergiID
 WHERE d.OpenAlexID = 'ORNEK-S1'
   AND ya.Yil = 2026;

-- U07 - Toplam atıf sayısını yıllık kayıtlardan yeniden hesaplama (alt sorgu ile UPDATE)
-- Amaç: Yayının toplam atıf sayısını yıllık atıf kayıtlarının toplamıyla eşitlemek.
UPDATE dbo.Yayin
   SET AtifSayisi = (SELECT ISNULL(SUM(ya.AtifSayisi), 0)
                     FROM dbo.YayinYillikAtif AS ya
                     WHERE ya.YayinID = dbo.Yayin.YayinID)
 WHERE YayinID = @YayinID;

-- U08 - Yazarın ORCID bilgisini ekleme
-- Amaç: ORCID'i sonradan öğrenilen yazarın kaydını tamamlamak (Yönetim > Yazarlar > Düzenle).
UPDATE dbo.Yazar
   SET ORCID = '0009-9999-9999-9992'
 WHERE OpenAlexID = 'ORNEK-A2'
   AND ORCID IS NULL;

-- Ara kontrol: eklenen ve güncellenen örnek yayının son durumu
SELECT y.YayinID, y.Baslik, y.AtifSayisi, y.ReferansSayisi, y.GuncellemeTarihi,
       ae.ErisimTuru, ae.MakaleIslemUcretiUSD,
       (SELECT COUNT(*) FROM dbo.YayinYazar AS yy WHERE yy.YayinID = y.YayinID) AS YazarSayisi
FROM dbo.Yayin AS y
LEFT JOIN dbo.AcikErisimBilgisi AS ae ON ae.YayinID = y.YayinID
WHERE y.YayinID = @YayinID;

/* ----------------------------------------------------------------------------
   3.3  DELETE KOMUTLARI
   ---------------------------------------------------------------------------- */

-- D01 - Yayından anahtar kelime bağlantısını kaldırma
-- Amaç: Yanlış atanan anahtar kelimeyi yayından çıkarmak (sözlükteki kelime silinmez).
DELETE FROM dbo.YayinAnahtarKelime
 WHERE YayinID = @YayinID
   AND AnahtarKelimeID = (SELECT AnahtarKelimeID FROM dbo.AnahtarKelime
                          WHERE Kelime = N'örnek anahtar kelime');

-- D02 - Hiçbir yayında kullanılmayan anahtar kelimeyi silme (NOT EXISTS)
-- Amaç: Bağlantısı kalmayan kelimeyi sözlükten temizlemek.
DELETE FROM dbo.AnahtarKelime
 WHERE Kelime = N'örnek anahtar kelime'
   AND NOT EXISTS (SELECT 1 FROM dbo.YayinAnahtarKelime AS yak
                   WHERE yak.AnahtarKelimeID = dbo.AnahtarKelime.AnahtarKelimeID);

-- D03 - Belirli bir yılın atıf kaydını silme
-- Amaç: Hatalı girilen yıllık atıf kaydını kaldırmak (Yayın Ayrıntısı > Yıllık Atıf).
DELETE FROM dbo.YayinYillikAtif
 WHERE YayinID = @YayinID
   AND Yil = 2024;

-- D04 - Yazarın yayındaki kurum bağlantısını silme
-- Amaç: Yanlış girilen kurum (adres) bilgisini kaldırmak.
DELETE FROM dbo.YayinYazarKurum
 WHERE YayinID = @YayinID
   AND YazarID = (SELECT YazarID FROM dbo.Yazar WHERE OpenAlexID = 'ORNEK-A2');

-- D05 - Yayından yazar bağlantısını kaldırma
-- Amaç: Yazarı yayından çıkarmak (yazar kaydı silinmez).
DELETE FROM dbo.YayinYazar
 WHERE YayinID = @YayinID
   AND YazarID = (SELECT YazarID FROM dbo.Yazar WHERE OpenAlexID = 'ORNEK-A2');

-- D06 - Yayını silme (basamaklı silme)
-- Amaç: Yayını kaldırmak. Kalan yazar ve kurum bağlantıları, açık erişim bilgisi ve
--       yıllık atıf kayıtları ON DELETE CASCADE sayesinde birlikte silinir.
DELETE FROM dbo.Yayin
 WHERE YayinID = @YayinID;

-- D07 - Hiç yayını kalmayan örnek yazarları silme (alt sorgu ile)
-- Amaç: Yayını bulunmayan yazar kayıtlarını temizlemek. Yayını olan bir yazar
--       yabancı anahtar kısıtı nedeniyle zaten silinemez.
DELETE FROM dbo.Yazar
 WHERE OpenAlexID LIKE 'ORNEK-%'
   AND YazarID NOT IN (SELECT yy.YazarID FROM dbo.YayinYazar AS yy);

-- D08 - Kurumu silme
-- Amaç: Bağlı yayını kalmayan kurumu kaldırmak (Yönetim > Kurumlar > Sil).
DELETE FROM dbo.Kurum
 WHERE OpenAlexID = 'ORNEK-K1';

-- D09 - Ülkenin Ar-Ge göstergelerini ve ülke kaydını silme
-- Amaç: Önce bağlı gösterge satırlarını, sonra ülke kaydını kaldırmak (yabancı anahtar sırası).
DELETE FROM dbo.UlkeArGeGostergesi
 WHERE UlkeKodu = 'XX';

DELETE FROM dbo.Ulke
 WHERE UlkeKodu = 'XX';

-- D10 - Dergiyi ve yayıncısını silme
-- Amaç: Yayını kalmayan dergiyi, ardından dergisi kalmayan yayıncıyı kaldırmak.
DELETE FROM dbo.Dergi
 WHERE OpenAlexID = 'ORNEK-S1';

DELETE FROM dbo.Yayinci
 WHERE OpenAlexID = 'ORNEK-P1'
   AND NOT EXISTS (SELECT 1 FROM dbo.Dergi AS d WHERE d.YayinciID = dbo.Yayinci.YayinciID);

-- Son kontrol: örnek kayıtlardan geriye bir şey kalmamış olmalı (tüm sayılar 0)
SELECT (SELECT COUNT(*) FROM dbo.Yayin   WHERE OpenAlexID LIKE 'ORNEK-%') AS KalanYayin,
       (SELECT COUNT(*) FROM dbo.Yazar   WHERE OpenAlexID LIKE 'ORNEK-%') AS KalanYazar,
       (SELECT COUNT(*) FROM dbo.Kurum   WHERE OpenAlexID LIKE 'ORNEK-%') AS KalanKurum,
       (SELECT COUNT(*) FROM dbo.Dergi   WHERE OpenAlexID LIKE 'ORNEK-%') AS KalanDergi,
       (SELECT COUNT(*) FROM dbo.Yayinci WHERE OpenAlexID LIKE 'ORNEK-%') AS KalanYayinci,
       (SELECT COUNT(*) FROM dbo.Ulke    WHERE UlkeKodu = 'XX')           AS KalanUlke;

COMMIT TRANSACTION;
GO
SET NOCOUNT OFF;
GO
