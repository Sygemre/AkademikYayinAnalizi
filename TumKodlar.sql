/* ############################################################################
   TumKodlar.sql
   Proje        : Akademik Yayın Analizi
   Ders         : Veritabanı Yönetim Sistemleri - Dönem Projesi
   VTYS         : Microsoft SQL Server (T-SQL)
   Veritabanı   : AkademikYayinDB
   Üretim tarihi: 12.12.2026

   İÇİNDEKİLER
     Bölüm 1 - Veritabanı, tablolar, kısıtlar, indeksler ve tetikleyici
     Bölüm 2 - Görünümler (VIEW)
     Bölüm 3 - INSERT / UPDATE / DELETE komutları
     Bölüm 4 - SELECT ve analiz sorguları (53 sorgu)

   ÇALIŞTIRMA
     Dosya baştan sona tekrar tekrar çalıştırılabilir: tablolar yalnızca yoksa
     oluşturulur, 3. bölümdeki örnek kayıtlar bölümün sonunda silinir.
     Gerçek veriler (yaklaşık 3.000 yayın) Scripts/kurulum.py betiğiyle
     ya da Database.bak yedeği geri yüklenerek gelir; veri yüklenmeden
     çalıştırıldığında 4. bölümdeki sorgular boş sonuç döndürür.
     sqlcmd ile:  sqlcmd -S localhost\SQLEXPRESS -E -I -f 65001 -i TumKodlar.sql
   ############################################################################ */

/* ============================================================================
   BÖLÜM 1 - VERİTABANI VE TABLOLARIN OLUŞTURULMASI
   ----------------------------------------------------------------------------
   Betik tekrar çalıştırılabilir (idempotent) yazılmıştır: veritabanı / tablo
   zaten varsa yeniden oluşturulmaz, mevcut veriler korunur.
   ============================================================================ */

IF DB_ID(N'AkademikYayinDB') IS NULL
    CREATE DATABASE AkademikYayinDB COLLATE Turkish_CI_AS;
GO

USE AkademikYayinDB;
GO

-- Filtreli indeksler ve hesaplanmış sütunlar için gerekli oturum ayarları
SET ANSI_NULLS ON;
SET QUOTED_IDENTIFIER ON;
SET ANSI_PADDING ON;
SET ANSI_WARNINGS ON;
SET ARITHABORT ON;
SET CONCAT_NULL_YIELDS_NULL ON;
SET NUMERIC_ROUNDABORT OFF;
GO

/* ----------------------------------------------------------------------------
   1.1  REFERANS (LOOKUP) TABLOLARI
   ---------------------------------------------------------------------------- */

-- T01: Dünya Bankası coğrafi bölgeleri (Avrupa ve Orta Asya, Doğu Asya ...)
IF OBJECT_ID(N'dbo.Bolge', N'U') IS NULL
CREATE TABLE dbo.Bolge (
    BolgeID   INT IDENTITY(1,1) NOT NULL,
    BolgeAdi  NVARCHAR(60)      NOT NULL,
    CONSTRAINT PK_Bolge PRIMARY KEY (BolgeID),
    CONSTRAINT UQ_Bolge_BolgeAdi UNIQUE (BolgeAdi)
);
GO

-- T02: Ülkeler (ISO 3166-1 alpha-2 kodu doğal anahtar olarak kullanılır)
IF OBJECT_ID(N'dbo.Ulke', N'U') IS NULL
CREATE TABLE dbo.Ulke (
    UlkeKodu    CHAR(2)       NOT NULL,
    UlkeAdi     NVARCHAR(80)  NOT NULL,
    BolgeID     INT           NULL,
    GelirGrubu  NVARCHAR(20)  NULL,
    CONSTRAINT PK_Ulke PRIMARY KEY (UlkeKodu),
    CONSTRAINT UQ_Ulke_UlkeAdi UNIQUE (UlkeAdi),
    CONSTRAINT FK_Ulke_Bolge FOREIGN KEY (BolgeID) REFERENCES dbo.Bolge (BolgeID),
    -- Ülke kodu iki BÜYÜK harften oluşmalıdır (ikili karşılaştırma ile kontrol)
    CONSTRAINT CK_Ulke_UlkeKodu CHECK (UlkeKodu COLLATE Latin1_General_BIN LIKE '[A-Z][A-Z]'),
    CONSTRAINT CK_Ulke_GelirGrubu CHECK (GelirGrubu IN (N'Yüksek', N'Üst-orta', N'Alt-orta', N'Düşük'))
);
GO

-- T03: Ülkelerin yıllık Ar-Ge harcaması (% GSYH) - Dünya Bankası göstergesi
IF OBJECT_ID(N'dbo.UlkeArGeGostergesi', N'U') IS NULL
CREATE TABLE dbo.UlkeArGeGostergesi (
    UlkeKodu          CHAR(2)       NOT NULL,
    Yil               SMALLINT      NOT NULL,
    ArGeHarcamaOrani  DECIMAL(5,2)  NOT NULL,
    CONSTRAINT PK_UlkeArGeGostergesi PRIMARY KEY (UlkeKodu, Yil),
    CONSTRAINT FK_UlkeArGe_Ulke FOREIGN KEY (UlkeKodu) REFERENCES dbo.Ulke (UlkeKodu),
    CONSTRAINT CK_UlkeArGe_Yil CHECK (Yil BETWEEN 1990 AND 2100),
    CONSTRAINT CK_UlkeArGe_Oran CHECK (ArGeHarcamaOrani BETWEEN 0 AND 100)
);
GO

-- T04: Kurum türleri (Üniversite, Sağlık Kuruluşu, Şirket ...)
IF OBJECT_ID(N'dbo.KurumTuru', N'U') IS NULL
CREATE TABLE dbo.KurumTuru (
    KurumTuruID  TINYINT IDENTITY(1,1) NOT NULL,
    TurAdi       NVARCHAR(40)          NOT NULL,
    CONSTRAINT PK_KurumTuru PRIMARY KEY (KurumTuruID),
    CONSTRAINT UQ_KurumTuru_TurAdi UNIQUE (TurAdi)
);
GO

-- T05: Yayın türleri (Makale, Derleme ...)
IF OBJECT_ID(N'dbo.YayinTuru', N'U') IS NULL
CREATE TABLE dbo.YayinTuru (
    YayinTuruID  TINYINT IDENTITY(1,1) NOT NULL,
    TurAdi       NVARCHAR(40)          NOT NULL,
    CONSTRAINT PK_YayinTuru PRIMARY KEY (YayinTuruID),
    CONSTRAINT UQ_YayinTuru_TurAdi UNIQUE (TurAdi)
);
GO

-- T06: Yayın dilleri (ISO 639-1 kodu)
IF OBJECT_ID(N'dbo.Dil', N'U') IS NULL
CREATE TABLE dbo.Dil (
    DilKodu  CHAR(2)       NOT NULL,
    DilAdi   NVARCHAR(40)  NOT NULL,
    CONSTRAINT PK_Dil PRIMARY KEY (DilKodu),
    CONSTRAINT UQ_Dil_DilAdi UNIQUE (DilAdi)
);
GO

-- T07: Veri kaynakları (kayıtların nereden geldiği ve lisansı)
IF OBJECT_ID(N'dbo.VeriKaynagi', N'U') IS NULL
CREATE TABLE dbo.VeriKaynagi (
    VeriKaynagiID  TINYINT        NOT NULL,
    KaynakAdi      NVARCHAR(60)   NOT NULL,
    KaynakURL      NVARCHAR(200)  NULL,
    Lisans         NVARCHAR(60)   NULL,
    CONSTRAINT PK_VeriKaynagi PRIMARY KEY (VeriKaynagiID),
    CONSTRAINT UQ_VeriKaynagi_KaynakAdi UNIQUE (KaynakAdi)
);
GO

/* ----------------------------------------------------------------------------
   1.2  BİLİM ALANI HİYERARŞİSİ  (Ana Alan > Alan > Alt Alan > Konu)
   ---------------------------------------------------------------------------- */

-- T08: Ana alanlar (Sağlık Bilimleri, Sosyal Bilimler ...)
IF OBJECT_ID(N'dbo.AnaAlan', N'U') IS NULL
CREATE TABLE dbo.AnaAlan (
    AnaAlanID   TINYINT       NOT NULL,
    AnaAlanAdi  NVARCHAR(60)  NOT NULL,
    CONSTRAINT PK_AnaAlan PRIMARY KEY (AnaAlanID),
    CONSTRAINT UQ_AnaAlan_AnaAlanAdi UNIQUE (AnaAlanAdi)
);
GO

-- T09: Alanlar (Tıp, Mühendislik, Bilgisayar Bilimleri ...)
IF OBJECT_ID(N'dbo.Alan', N'U') IS NULL
CREATE TABLE dbo.Alan (
    AlanID     SMALLINT       NOT NULL,
    AlanAdi    NVARCHAR(100)  NOT NULL,
    AnaAlanID  TINYINT        NOT NULL,
    CONSTRAINT PK_Alan PRIMARY KEY (AlanID),
    CONSTRAINT UQ_Alan_AlanAdi UNIQUE (AlanAdi),
    CONSTRAINT FK_Alan_AnaAlan FOREIGN KEY (AnaAlanID) REFERENCES dbo.AnaAlan (AnaAlanID)
);
GO

-- T10: Alt alanlar (Yapay Zekâ, Onkoloji ...)
IF OBJECT_ID(N'dbo.AltAlan', N'U') IS NULL
CREATE TABLE dbo.AltAlan (
    AltAlanID   SMALLINT       NOT NULL,
    AltAlanAdi  NVARCHAR(150)  NOT NULL,
    AlanID      SMALLINT       NOT NULL,
    CONSTRAINT PK_AltAlan PRIMARY KEY (AltAlanID),
    CONSTRAINT UQ_AltAlan_Ad_Alan UNIQUE (AltAlanAdi, AlanID),
    CONSTRAINT FK_AltAlan_Alan FOREIGN KEY (AlanID) REFERENCES dbo.Alan (AlanID)
);
GO

-- T11: Konular (en ayrıntılı sınıflandırma düzeyi)
IF OBJECT_ID(N'dbo.Konu', N'U') IS NULL
CREATE TABLE dbo.Konu (
    KonuID     INT            NOT NULL,
    KonuAdi    NVARCHAR(200)  NOT NULL,
    AltAlanID  SMALLINT       NOT NULL,
    CONSTRAINT PK_Konu PRIMARY KEY (KonuID),
    CONSTRAINT FK_Konu_AltAlan FOREIGN KEY (AltAlanID) REFERENCES dbo.AltAlan (AltAlanID)
);
GO

/* ----------------------------------------------------------------------------
   1.3  ANA VARLIK TABLOLARI
   ---------------------------------------------------------------------------- */

-- T12: Kurumlar (üniversiteler, hastaneler, araştırma merkezleri, şirketler)
IF OBJECT_ID(N'dbo.Kurum', N'U') IS NULL
CREATE TABLE dbo.Kurum (
    KurumID      INT IDENTITY(1,1) NOT NULL,
    OpenAlexID   VARCHAR(20)       NULL,      -- kaynak sistemdeki kimlik (tekrar kontrolü)
    KurumAdi     NVARCHAR(200)     NOT NULL,
    KurumTuruID  TINYINT           NOT NULL,
    UlkeKodu     CHAR(2)           NULL,
    Sehir        NVARCHAR(100)     NULL,
    Enlem        DECIMAL(9,6)      NULL,
    Boylam       DECIMAL(9,6)      NULL,
    RorID        VARCHAR(30)       NULL,
    WebSitesi    NVARCHAR(300)     NULL,
    KayitTarihi  DATETIME2(0)      NOT NULL CONSTRAINT DF_Kurum_KayitTarihi DEFAULT (SYSDATETIME()),
    CONSTRAINT PK_Kurum PRIMARY KEY (KurumID),
    CONSTRAINT UQ_Kurum_Ad_Ulke UNIQUE (KurumAdi, UlkeKodu),   -- aynı ülkede aynı adlı kurum olamaz
    CONSTRAINT FK_Kurum_KurumTuru FOREIGN KEY (KurumTuruID) REFERENCES dbo.KurumTuru (KurumTuruID),
    CONSTRAINT FK_Kurum_Ulke FOREIGN KEY (UlkeKodu) REFERENCES dbo.Ulke (UlkeKodu),
    CONSTRAINT CK_Kurum_KurumAdi CHECK (LEN(LTRIM(RTRIM(KurumAdi))) >= 2),
    CONSTRAINT CK_Kurum_Enlem CHECK (Enlem BETWEEN -90 AND 90),
    CONSTRAINT CK_Kurum_Boylam CHECK (Boylam BETWEEN -180 AND 180)
);
GO

-- T13: Yayıncılar (Elsevier, Springer, TÜBİTAK ...)
IF OBJECT_ID(N'dbo.Yayinci', N'U') IS NULL
CREATE TABLE dbo.Yayinci (
    YayinciID   INT IDENTITY(1,1) NOT NULL,
    OpenAlexID  VARCHAR(20)       NULL,
    YayinciAdi  NVARCHAR(200)     NOT NULL,
    CONSTRAINT PK_Yayinci PRIMARY KEY (YayinciID),
    CONSTRAINT UQ_Yayinci_YayinciAdi UNIQUE (YayinciAdi),
    CONSTRAINT CK_Yayinci_YayinciAdi CHECK (LEN(LTRIM(RTRIM(YayinciAdi))) >= 2)
);
GO

-- T14: Dergiler / yayın kaynakları
IF OBJECT_ID(N'dbo.Dergi', N'U') IS NULL
CREATE TABLE dbo.Dergi (
    DergiID       INT IDENTITY(1,1) NOT NULL,
    OpenAlexID    VARCHAR(20)       NULL,
    DergiAdi      NVARCHAR(300)     NOT NULL,
    ISSN          CHAR(9)           NULL,
    KaynakTuru    NVARCHAR(20)      NOT NULL CONSTRAINT DF_Dergi_KaynakTuru DEFAULT (N'Dergi'),
    AcikErisimMi  BIT               NOT NULL CONSTRAINT DF_Dergi_AcikErisimMi DEFAULT (0),
    YayinciID     INT               NULL,
    CONSTRAINT PK_Dergi PRIMARY KEY (DergiID),
    CONSTRAINT FK_Dergi_Yayinci FOREIGN KEY (YayinciID) REFERENCES dbo.Yayinci (YayinciID),
    CONSTRAINT CK_Dergi_DergiAdi CHECK (LEN(LTRIM(RTRIM(DergiAdi))) >= 2),
    CONSTRAINT CK_Dergi_ISSN CHECK (ISSN LIKE '[0-9][0-9][0-9][0-9]-[0-9][0-9][0-9][0-9X]'),
    CONSTRAINT CK_Dergi_KaynakTuru CHECK (KaynakTuru IN (N'Dergi', N'Konferans', N'Kitap Serisi', N'Depo', N'Diğer'))
);
GO

-- T15: Yazarlar (araştırmacılar)
IF OBJECT_ID(N'dbo.Yazar', N'U') IS NULL
CREATE TABLE dbo.Yazar (
    YazarID      INT IDENTITY(1,1) NOT NULL,
    OpenAlexID   VARCHAR(20)       NULL,
    AdSoyad      NVARCHAR(150)     NOT NULL,
    ORCID        CHAR(19)          NULL,
    KayitTarihi  DATETIME2(0)      NOT NULL CONSTRAINT DF_Yazar_KayitTarihi DEFAULT (SYSDATETIME()),
    CONSTRAINT PK_Yazar PRIMARY KEY (YazarID),
    CONSTRAINT CK_Yazar_AdSoyad CHECK (LEN(LTRIM(RTRIM(AdSoyad))) >= 3),
    CONSTRAINT CK_Yazar_ORCID CHECK (ORCID LIKE '[0-9][0-9][0-9][0-9]-[0-9][0-9][0-9][0-9]-[0-9][0-9][0-9][0-9]-[0-9][0-9][0-9][0-9X]')
);
GO

-- T16: Yayınlar (sistemin merkez tablosu)
IF OBJECT_ID(N'dbo.Yayin', N'U') IS NULL
CREATE TABLE dbo.Yayin (
    YayinID           INT IDENTITY(1,1) NOT NULL,
    OpenAlexID        VARCHAR(20)       NULL,
    DOI               VARCHAR(200)      NULL,
    Baslik            NVARCHAR(500)     NOT NULL,
    YayinTarihi       DATE              NOT NULL,
    -- Yıl, tarihten türetilir; ayrı girilmez (tutarsızlık olamaz, 3NF korunur)
    YayinYili         AS (CONVERT(SMALLINT, DATEPART(YEAR, YayinTarihi))) PERSISTED,
    YayinTuruID       TINYINT           NOT NULL,
    DilKodu           CHAR(2)           NULL,
    DergiID           INT               NULL,
    AtifSayisi        INT               NOT NULL CONSTRAINT DF_Yayin_AtifSayisi DEFAULT (0),
    ReferansSayisi    INT               NOT NULL CONSTRAINT DF_Yayin_ReferansSayisi DEFAULT (0),
    VeriKaynagiID     TINYINT           NOT NULL CONSTRAINT DF_Yayin_VeriKaynagi DEFAULT (3),  -- 3 = Manuel Giriş
    KayitTarihi       DATETIME2(0)      NOT NULL CONSTRAINT DF_Yayin_KayitTarihi DEFAULT (SYSDATETIME()),
    GuncellemeTarihi  DATETIME2(0)      NULL,
    CONSTRAINT PK_Yayin PRIMARY KEY (YayinID),
    CONSTRAINT FK_Yayin_YayinTuru FOREIGN KEY (YayinTuruID) REFERENCES dbo.YayinTuru (YayinTuruID),
    CONSTRAINT FK_Yayin_Dil FOREIGN KEY (DilKodu) REFERENCES dbo.Dil (DilKodu),
    CONSTRAINT FK_Yayin_Dergi FOREIGN KEY (DergiID) REFERENCES dbo.Dergi (DergiID),
    CONSTRAINT FK_Yayin_VeriKaynagi FOREIGN KEY (VeriKaynagiID) REFERENCES dbo.VeriKaynagi (VeriKaynagiID),
    CONSTRAINT CK_Yayin_Baslik CHECK (LEN(LTRIM(RTRIM(Baslik))) >= 5),
    CONSTRAINT CK_Yayin_DOI CHECK (DOI LIKE '10.%/%'),
    CONSTRAINT CK_Yayin_YayinTarihi CHECK (YayinTarihi >= '1900-01-01' AND YayinTarihi <= CONVERT(DATE, SYSDATETIME())),
    CONSTRAINT CK_Yayin_AtifSayisi CHECK (AtifSayisi >= 0),
    CONSTRAINT CK_Yayin_ReferansSayisi CHECK (ReferansSayisi >= 0)
);
GO

-- T17: Açık erişim bilgisi  (Yayin ile BİRE BİR ilişki: PK aynı zamanda FK)
IF OBJECT_ID(N'dbo.AcikErisimBilgisi', N'U') IS NULL
CREATE TABLE dbo.AcikErisimBilgisi (
    YayinID               INT            NOT NULL,
    ErisimTuru            NVARCHAR(10)   NOT NULL,
    ErisimURL             NVARCHAR(500)  NULL,
    Lisans                VARCHAR(30)    NULL,
    MakaleIslemUcretiUSD  DECIMAL(10,2)  NULL,
    CONSTRAINT PK_AcikErisimBilgisi PRIMARY KEY (YayinID),
    CONSTRAINT FK_AcikErisim_Yayin FOREIGN KEY (YayinID) REFERENCES dbo.Yayin (YayinID) ON DELETE CASCADE,
    CONSTRAINT CK_AcikErisim_ErisimTuru CHECK (ErisimTuru IN (N'Altın', N'Yeşil', N'Hibrit', N'Bronz', N'Elmas')),
    CONSTRAINT CK_AcikErisim_Ucret CHECK (MakaleIslemUcretiUSD >= 0)
);
GO

/* ----------------------------------------------------------------------------
   1.4  İLİŞKİ (ÇOKA ÇOK) VE ZAMAN SERİSİ TABLOLARI
   ---------------------------------------------------------------------------- */

-- T18: Yayın - Yazar (çoka çok). Bir yazar bir yayında yalnızca bir kez yer alır.
IF OBJECT_ID(N'dbo.YayinYazar', N'U') IS NULL
CREATE TABLE dbo.YayinYazar (
    YayinID         INT       NOT NULL,
    YazarID         INT       NOT NULL,
    YazarSirasi     SMALLINT  NOT NULL,
    SorumluYazarMi  BIT       NOT NULL CONSTRAINT DF_YayinYazar_Sorumlu DEFAULT (0),
    CONSTRAINT PK_YayinYazar PRIMARY KEY (YayinID, YazarID),
    CONSTRAINT UQ_YayinYazar_Sira UNIQUE (YayinID, YazarSirasi),   -- aynı sırada iki yazar olamaz
    CONSTRAINT FK_YayinYazar_Yayin FOREIGN KEY (YayinID) REFERENCES dbo.Yayin (YayinID) ON DELETE CASCADE,
    CONSTRAINT FK_YayinYazar_Yazar FOREIGN KEY (YazarID) REFERENCES dbo.Yazar (YazarID),
    CONSTRAINT CK_YayinYazar_Sira CHECK (YazarSirasi > 0)
);
GO

-- T19: Yazarın o yayındaki kurum bağlantıları (YayinYazar - Kurum, çoka çok)
IF OBJECT_ID(N'dbo.YayinYazarKurum', N'U') IS NULL
CREATE TABLE dbo.YayinYazarKurum (
    YayinID  INT NOT NULL,
    YazarID  INT NOT NULL,
    KurumID  INT NOT NULL,
    CONSTRAINT PK_YayinYazarKurum PRIMARY KEY (YayinID, YazarID, KurumID),
    CONSTRAINT FK_YYK_YayinYazar FOREIGN KEY (YayinID, YazarID)
        REFERENCES dbo.YayinYazar (YayinID, YazarID) ON DELETE CASCADE,
    CONSTRAINT FK_YYK_Kurum FOREIGN KEY (KurumID) REFERENCES dbo.Kurum (KurumID)
);
GO

-- T20: Yayın - Konu (çoka çok). Her yayının en fazla bir "birincil" konusu vardır.
IF OBJECT_ID(N'dbo.YayinKonu', N'U') IS NULL
CREATE TABLE dbo.YayinKonu (
    YayinID     INT           NOT NULL,
    KonuID      INT           NOT NULL,
    Skor        DECIMAL(5,4)  NOT NULL CONSTRAINT DF_YayinKonu_Skor DEFAULT (1),
    BirincilMi  BIT           NOT NULL CONSTRAINT DF_YayinKonu_Birincil DEFAULT (0),
    CONSTRAINT PK_YayinKonu PRIMARY KEY (YayinID, KonuID),
    CONSTRAINT FK_YayinKonu_Yayin FOREIGN KEY (YayinID) REFERENCES dbo.Yayin (YayinID) ON DELETE CASCADE,
    CONSTRAINT FK_YayinKonu_Konu FOREIGN KEY (KonuID) REFERENCES dbo.Konu (KonuID),
    CONSTRAINT CK_YayinKonu_Skor CHECK (Skor BETWEEN 0 AND 1)
);
GO

-- T21: Anahtar kelimeler
IF OBJECT_ID(N'dbo.AnahtarKelime', N'U') IS NULL
CREATE TABLE dbo.AnahtarKelime (
    AnahtarKelimeID  INT IDENTITY(1,1) NOT NULL,
    Kelime           NVARCHAR(100)     NOT NULL,
    CONSTRAINT PK_AnahtarKelime PRIMARY KEY (AnahtarKelimeID),
    CONSTRAINT UQ_AnahtarKelime_Kelime UNIQUE (Kelime),
    CONSTRAINT CK_AnahtarKelime_Kelime CHECK (LEN(LTRIM(RTRIM(Kelime))) >= 2)
);
GO

-- T22: Yayın - Anahtar kelime (çoka çok)
IF OBJECT_ID(N'dbo.YayinAnahtarKelime', N'U') IS NULL
CREATE TABLE dbo.YayinAnahtarKelime (
    YayinID          INT           NOT NULL,
    AnahtarKelimeID  INT           NOT NULL,
    Skor             DECIMAL(5,4)  NULL,
    CONSTRAINT PK_YayinAnahtarKelime PRIMARY KEY (YayinID, AnahtarKelimeID),
    CONSTRAINT FK_YAK_Yayin FOREIGN KEY (YayinID) REFERENCES dbo.Yayin (YayinID) ON DELETE CASCADE,
    CONSTRAINT FK_YAK_AnahtarKelime FOREIGN KEY (AnahtarKelimeID) REFERENCES dbo.AnahtarKelime (AnahtarKelimeID),
    CONSTRAINT CK_YAK_Skor CHECK (Skor BETWEEN 0 AND 1)
);
GO

-- T23: Yayının yıllara göre aldığı atıf sayısı (zaman serisi)
IF OBJECT_ID(N'dbo.YayinYillikAtif', N'U') IS NULL
CREATE TABLE dbo.YayinYillikAtif (
    YayinID     INT       NOT NULL,
    Yil         SMALLINT  NOT NULL,
    AtifSayisi  INT       NOT NULL,
    CONSTRAINT PK_YayinYillikAtif PRIMARY KEY (YayinID, Yil),
    CONSTRAINT FK_YillikAtif_Yayin FOREIGN KEY (YayinID) REFERENCES dbo.Yayin (YayinID) ON DELETE CASCADE,
    CONSTRAINT CK_YillikAtif_Yil CHECK (Yil BETWEEN 1900 AND 2100),
    CONSTRAINT CK_YillikAtif_AtifSayisi CHECK (AtifSayisi >= 0)
);
GO

-- T24: Otomatik veri aktarımı günlüğü (her aktarımın kaynağı, zamanı ve sonucu)
IF OBJECT_ID(N'dbo.VeriAktarimKaydi', N'U') IS NULL
CREATE TABLE dbo.VeriAktarimKaydi (
    AktarimID         INT IDENTITY(1,1) NOT NULL,
    VeriKaynagiID     TINYINT           NOT NULL,
    BaslangicZamani   DATETIME2(0)      NOT NULL CONSTRAINT DF_Aktarim_Baslangic DEFAULT (SYSDATETIME()),
    BitisZamani       DATETIME2(0)      NULL,
    CekilenKayit      INT               NOT NULL CONSTRAINT DF_Aktarim_Cekilen DEFAULT (0),
    EklenenKayit      INT               NOT NULL CONSTRAINT DF_Aktarim_Eklenen DEFAULT (0),
    GuncellenenKayit  INT               NOT NULL CONSTRAINT DF_Aktarim_Guncellenen DEFAULT (0),
    AtlananTekrar     INT               NOT NULL CONSTRAINT DF_Aktarim_Atlanan DEFAULT (0),
    HataliKayit       INT               NOT NULL CONSTRAINT DF_Aktarim_Hatali DEFAULT (0),
    Durum             NVARCHAR(15)      NOT NULL CONSTRAINT DF_Aktarim_Durum DEFAULT (N'Devam Ediyor'),
    Aciklama          NVARCHAR(500)     NULL,
    CONSTRAINT PK_VeriAktarimKaydi PRIMARY KEY (AktarimID),
    CONSTRAINT FK_Aktarim_VeriKaynagi FOREIGN KEY (VeriKaynagiID) REFERENCES dbo.VeriKaynagi (VeriKaynagiID),
    CONSTRAINT CK_Aktarim_Durum CHECK (Durum IN (N'Devam Ediyor', N'Başarılı', N'Hatalı')),
    CONSTRAINT CK_Aktarim_Zaman CHECK (BitisZamani IS NULL OR BitisZamani >= BaslangicZamani),
    CONSTRAINT CK_Aktarim_Sayilar CHECK (CekilenKayit >= 0 AND EklenenKayit >= 0 AND GuncellenenKayit >= 0
                                         AND AtlananTekrar >= 0 AND HataliKayit >= 0)
);
GO

/* ----------------------------------------------------------------------------
   1.5  İNDEKSLER
   - Filtreli UNIQUE indeksler: "değer girilmişse tekrar edemez" kuralı
     (NULL değerler serbest; aynı DOI / ORCID / ISSN / kaynak kimliği ikinci
     kez eklenemez -> tekrarlanan kayıtların engellenmesi)
   - Diğer indeksler: yabancı anahtarlar ve sık kullanılan filtre sütunları
   ---------------------------------------------------------------------------- */
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'UX_Yayin_DOI')
    CREATE UNIQUE INDEX UX_Yayin_DOI ON dbo.Yayin (DOI) WHERE DOI IS NOT NULL;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'UX_Yayin_OpenAlexID')
    CREATE UNIQUE INDEX UX_Yayin_OpenAlexID ON dbo.Yayin (OpenAlexID) WHERE OpenAlexID IS NOT NULL;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'UX_Yazar_ORCID')
    CREATE UNIQUE INDEX UX_Yazar_ORCID ON dbo.Yazar (ORCID) WHERE ORCID IS NOT NULL;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'UX_Yazar_OpenAlexID')
    CREATE UNIQUE INDEX UX_Yazar_OpenAlexID ON dbo.Yazar (OpenAlexID) WHERE OpenAlexID IS NOT NULL;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'UX_Kurum_OpenAlexID')
    CREATE UNIQUE INDEX UX_Kurum_OpenAlexID ON dbo.Kurum (OpenAlexID) WHERE OpenAlexID IS NOT NULL;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'UX_Dergi_OpenAlexID')
    CREATE UNIQUE INDEX UX_Dergi_OpenAlexID ON dbo.Dergi (OpenAlexID) WHERE OpenAlexID IS NOT NULL;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'UX_Dergi_ISSN')
    CREATE UNIQUE INDEX UX_Dergi_ISSN ON dbo.Dergi (ISSN) WHERE ISSN IS NOT NULL;
-- Bir yayının yalnızca bir birincil konusu olabilir
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'UX_YayinKonu_Birincil')
    CREATE UNIQUE INDEX UX_YayinKonu_Birincil ON dbo.YayinKonu (YayinID) WHERE BirincilMi = 1;

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_Yayin_YayinYili')
    CREATE INDEX IX_Yayin_YayinYili ON dbo.Yayin (YayinYili) INCLUDE (AtifSayisi);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_Yayin_DergiID')
    CREATE INDEX IX_Yayin_DergiID ON dbo.Yayin (DergiID);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_YayinYazar_YazarID')
    CREATE INDEX IX_YayinYazar_YazarID ON dbo.YayinYazar (YazarID);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_YYK_KurumID')
    CREATE INDEX IX_YYK_KurumID ON dbo.YayinYazarKurum (KurumID, YayinID);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_YayinKonu_KonuID')
    CREATE INDEX IX_YayinKonu_KonuID ON dbo.YayinKonu (KonuID);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_YAK_AnahtarKelimeID')
    CREATE INDEX IX_YAK_AnahtarKelimeID ON dbo.YayinAnahtarKelime (AnahtarKelimeID);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_Kurum_UlkeKodu')
    CREATE INDEX IX_Kurum_UlkeKodu ON dbo.Kurum (UlkeKodu);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_Dergi_YayinciID')
    CREATE INDEX IX_Dergi_YayinciID ON dbo.Dergi (YayinciID);
GO

/* ----------------------------------------------------------------------------
   1.6  TETİKLEYİCİ (TRIGGER)
   Bir yayın güncellendiğinde GuncellemeTarihi otomatik olarak yazılır.
   (İş kuralı: kaynak ve güncelleme tarihlerinin saklanması)
   ---------------------------------------------------------------------------- */
CREATE OR ALTER TRIGGER dbo.TR_Yayin_GuncellemeTarihi
ON dbo.Yayin
AFTER UPDATE
AS
BEGIN
    SET NOCOUNT ON;
    IF UPDATE(GuncellemeTarihi) RETURN;     -- kendi güncellemesinde tekrar çalışmasın
    UPDATE y
       SET GuncellemeTarihi = SYSDATETIME()
      FROM dbo.Yayin AS y
      INNER JOIN inserted AS i ON i.YayinID = y.YayinID;
END;
GO

/* ----------------------------------------------------------------------------
   1.7  REFERANS VERİLERİ (sabit değer listeleri)
   ---------------------------------------------------------------------------- */
INSERT INTO dbo.VeriKaynagi (VeriKaynagiID, KaynakAdi, KaynakURL, Lisans)
SELECT v.VeriKaynagiID, v.KaynakAdi, v.KaynakURL, v.Lisans
FROM (VALUES
        (1, N'OpenAlex',       N'https://api.openalex.org',     N'CC0 1.0'),
        (2, N'Dünya Bankası',  N'https://api.worldbank.org/v2', N'CC BY 4.0'),
        (3, N'Manuel Giriş',   NULL,                            NULL)
     ) AS v (VeriKaynagiID, KaynakAdi, KaynakURL, Lisans)
WHERE NOT EXISTS (SELECT 1 FROM dbo.VeriKaynagi AS k WHERE k.VeriKaynagiID = v.VeriKaynagiID);

INSERT INTO dbo.YayinTuru (TurAdi)
SELECT v.TurAdi
FROM (VALUES (N'Makale'), (N'Derleme'), (N'Bildiri'), (N'Kitap Bölümü'), (N'Diğer')) AS v (TurAdi)
WHERE NOT EXISTS (SELECT 1 FROM dbo.YayinTuru AS t WHERE t.TurAdi = v.TurAdi);

INSERT INTO dbo.KurumTuru (TurAdi)
SELECT v.TurAdi
FROM (VALUES (N'Üniversite'), (N'Sağlık Kuruluşu'), (N'Şirket'), (N'Kamu Kurumu'),
             (N'Araştırma Tesisi'), (N'Sivil Toplum Kuruluşu'), (N'Fon Sağlayıcı'),
             (N'Arşiv'), (N'Diğer')) AS v (TurAdi)
WHERE NOT EXISTS (SELECT 1 FROM dbo.KurumTuru AS t WHERE t.TurAdi = v.TurAdi);

INSERT INTO dbo.Dil (DilKodu, DilAdi)
SELECT v.DilKodu, v.DilAdi
FROM (VALUES ('en', N'İngilizce'), ('tr', N'Türkçe'), ('de', N'Almanca'), ('fr', N'Fransızca'),
             ('es', N'İspanyolca'), ('ru', N'Rusça'), ('ar', N'Arapça'), ('pt', N'Portekizce'),
             ('it', N'İtalyanca'), ('zh', N'Çince')) AS v (DilKodu, DilAdi)
WHERE NOT EXISTS (SELECT 1 FROM dbo.Dil AS d WHERE d.DilKodu = v.DilKodu);
GO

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

/* ============================================================================
   BÖLÜM 4 - SELECT VE ANALİZ SORGULARI
   ----------------------------------------------------------------------------
   Aşağıdaki sorgular web uygulamasındaki "SQL Sorgu ve Raporlama Paneli"nde
   aynı numaralarla listelenir ve "Çalıştır" düğmesiyle çalıştırılır.
   Kullanıcının girdiği filtre değerleri sorguya @Parametre olarak bağlanır
   (parametreli SQL); bu dosyada her parametre varsayılan değeriyle DECLARE
   edilmiştir, değerleri değiştirerek sorguyu yeniden çalıştırabilirsiniz.

   Asgari sorgu sayılarının karşılandığı sorgular:
     WHERE                              en az  5 | 21 sorgu: 01, 02, 03, 04, 05, 06, 07, 08, 09, 12, 18, 19 ...
     ORDER BY                           en az  3 | 24 sorgu: 01, 02, 03, 04, 05, 07, 08, 09, 10, 11, 12, 17 ...
     DISTINCT                           en az  3 |  8 sorgu: 04, 05, 06, 10, 16, 41, 42, 47
     LIKE / BETWEEN / IN                en az  5 | 11 sorgu: 01, 02, 03, 07, 08, 09, 12, 19, 21, 29, 33
     INNER JOIN                         en az  5 | 21 sorgu: 01, 03, 04, 05, 06, 07, 08, 11, 13, 14, 15, 16 ...
     LEFT JOIN                          en az  3 | 13 sorgu: 02, 05, 06, 09, 10, 11, 17, 28, 35, 42, 45, 46 ...
     3 veya daha fazla tablo ile JOIN   en az  3 |  8 sorgu: 06, 07, 08, 11, 13, 16, 38, 41
     GROUP BY                           en az  5 | 27 sorgu: 10, 12, 13, 14, 15, 16, 17, 20, 22, 26, 27, 28 ...
     HAVING                             en az  3 |  8 sorgu: 14, 15, 16, 22, 42, 44, 45, 50
     COUNT                              en az  1 | 17 sorgu: 10, 12, 13, 14, 15, 16, 17, 20, 22, 24, 26, 27 ...
     SUM                                en az  1 |  7 sorgu: 12, 13, 14, 28, 33, 39, 48
     AVG                                en az  1 | 12 sorgu: 13, 15, 17, 18, 24, 27, 33, 37, 41, 42, 46, 48
     MIN                                en az  1 |  2 sorgu: 13, 37
     MAX                                en az  1 |  5 sorgu: 13, 15, 23, 37, 52
     Subquery (alt sorgu)               en az  5 | 12 sorgu: 18, 19, 20, 21, 22, 25, 26, 27, 35, 40, 41, 44
     Correlated Subquery                en az  2 |  6 sorgu: 23, 24, 25, 35, 37, 40
     CASE WHEN                          en az  3 |  7 sorgu: 26, 27, 28, 39, 43, 48, 51
     VIEW kullanan sorgu                en az  3 | 14 sorgu: 14, 21, 29, 30, 31, 32, 33, 34, 37, 39, 49, 51 ...
     INSERT / UPDATE / DELETE           en az  5 | 13 / 8 / 10 komut (Bölüm 3)
     VIEW tanımı                        en az  3 |  7 görünüm (Bölüm 2)
     İleri düzey analiz problemi        en az 10 | 21 sorgu: 33 - 53
   ============================================================================ */
USE AkademikYayinDB;
GO

/* ----------------------------------------------------------------------------
   4.1  TEMEL SORGULAR  (Sorgu 01 - 06)
   ---------------------------------------------------------------------------- */

-- ============================================================================
-- SORGU 01 - Dönemin en çok atıf alan yayınları
-- Amaç      : Seçilen yıl aralığında yayımlanmış ve en çok atıf almış yayınları listeler; dönemin
--             en etkili çalışmalarını bulmak için kullanılır.
-- Teknikler : WHERE, BETWEEN, INNER JOIN, ORDER BY, TOP
-- Parametre : @BasYil = 2016  (Başlangıç yılı)
-- Parametre : @BitYil = 2025  (Bitiş yılı)
-- Parametre : @Adet = 20  (Gösterilecek kayıt sayısı)
-- ============================================================================
DECLARE @BasYil SMALLINT = 2016, @BitYil SMALLINT = 2025, @Adet INT = 20;
SELECT TOP (@Adet)
       y.YayinID, y.Baslik, y.YayinYili, t.TurAdi AS YayinTuru, y.AtifSayisi
FROM dbo.Yayin AS y
INNER JOIN dbo.YayinTuru AS t ON t.YayinTuruID = y.YayinTuruID
WHERE y.YayinYili BETWEEN @BasYil AND @BitYil
ORDER BY y.AtifSayisi DESC, y.YayinTarihi DESC;
GO

-- ============================================================================
-- SORGU 02 - Başlığında anahtar kelime geçen yayınlar
-- Amaç      : Başlığında aranan ifade geçen yayınları bulur (büyük/küçük harf ve Türkçe karakter
--             farkı gözetmez). Konu taraması yapmak için kullanılır.
-- Teknikler : WHERE, LIKE, LEFT JOIN, ORDER BY
-- Parametre : @Kelime = covid  (Aranacak ifade)
-- ============================================================================
DECLARE @Kelime NVARCHAR(100) = N'covid';
SELECT y.YayinID, y.Baslik, y.YayinYili, d.DergiAdi, y.AtifSayisi
FROM dbo.Yayin AS y
LEFT JOIN dbo.Dergi AS d ON d.DergiID = y.DergiID
WHERE y.Baslik COLLATE Latin1_General_CI_AI LIKE N'%' + @Kelime + N'%'
ORDER BY y.AtifSayisi DESC, y.YayinID;
GO

-- ============================================================================
-- SORGU 03 - Bir ülkedeki üniversiteler ve sağlık kuruluşları
-- Amaç      : Seçilen ülkede yayın üreten kurumlardan türü Üniversite veya Sağlık Kuruluşu
--             olanları şehir bilgisiyle listeler.
-- Teknikler : WHERE, IN, INNER JOIN, ORDER BY
-- Parametre : @UlkeKodu = TR  (Ülke)
-- ============================================================================
DECLARE @UlkeKodu CHAR(2) = 'TR';
SELECT k.KurumID, k.KurumAdi, t.TurAdi AS KurumTuru, k.Sehir, k.WebSitesi
FROM dbo.Kurum AS k
INNER JOIN dbo.KurumTuru AS t ON t.KurumTuruID = k.KurumTuruID
WHERE k.UlkeKodu = @UlkeKodu
  AND t.TurAdi IN (N'Üniversite', N'Sağlık Kuruluşu')
ORDER BY t.TurAdi, k.KurumAdi;
GO

-- ============================================================================
-- SORGU 04 - Yayın üreten kurumların bulunduğu şehirler
-- Amaç      : Seçilen ülkede hangi şehirlerde hangi tür kurumların yayın ürettiğini tekrarsız
--             olarak listeler (coğrafi yayılımı görmek için).
-- Teknikler : DISTINCT, WHERE, INNER JOIN, ORDER BY
-- Parametre : @UlkeKodu = TR  (Ülke)
-- ============================================================================
DECLARE @UlkeKodu CHAR(2) = 'TR';
SELECT DISTINCT k.Sehir, t.TurAdi AS KurumTuru
FROM dbo.Kurum AS k
INNER JOIN dbo.KurumTuru AS t ON t.KurumTuruID = k.KurumTuruID
WHERE k.UlkeKodu = @UlkeKodu
  AND k.Sehir IS NOT NULL
ORDER BY k.Sehir, t.TurAdi;
GO

-- ============================================================================
-- SORGU 05 - Bir yılda yayın yapılan farklı dergiler
-- Amaç      : Seçilen yılda Türkiye adresli yayınların çıktığı dergileri, kaynak türü ve
--             yayıncısıyla birlikte tekrarsız listeler.
-- Teknikler : DISTINCT, WHERE, INNER JOIN, LEFT JOIN, ORDER BY
-- Parametre : @Yil = 2025  (Yıl)
-- ============================================================================
DECLARE @Yil SMALLINT = 2025;
SELECT DISTINCT d.DergiAdi, d.KaynakTuru, yc.YayinciAdi
FROM dbo.Yayin AS y
INNER JOIN dbo.Dergi AS d ON d.DergiID = y.DergiID
LEFT JOIN dbo.Yayinci AS yc ON yc.YayinciID = d.YayinciID
WHERE y.YayinYili = @Yil
ORDER BY d.DergiAdi;
GO

-- ============================================================================
-- SORGU 06 - İş birliği yapılan ülkeler ve bölgeleri
-- Amaç      : Türkiye dışından en az bir kurumun katkı verdiği yayınlara göre, iş birliği yapılan
--             ülkeleri bölge ve gelir grubuyla tekrarsız listeler.
-- Teknikler : DISTINCT, WHERE, INNER JOIN, LEFT JOIN, 4 tablo JOIN
-- ============================================================================
SELECT DISTINCT u.UlkeAdi, b.BolgeAdi, u.GelirGrubu
FROM dbo.YayinYazarKurum AS yyk
INNER JOIN dbo.Kurum AS k ON k.KurumID = yyk.KurumID
INNER JOIN dbo.Ulke  AS u ON u.UlkeKodu = k.UlkeKodu
LEFT  JOIN dbo.Bolge AS b ON b.BolgeID = u.BolgeID
WHERE u.UlkeKodu <> 'TR'
ORDER BY b.BolgeAdi, u.UlkeAdi;
GO

/* ----------------------------------------------------------------------------
   4.2  BIRLEŞTIRME (JOIN)  (Sorgu 07 - 11)
   ---------------------------------------------------------------------------- */

-- ============================================================================
-- SORGU 07 - Bir yayıncının dergilerinde çıkan yayınlar
-- Amaç      : Adı verilen yayıncıya (ör. Elsevier) ait dergilerde yayımlanan yayınları dergi
--             adıyla birlikte listeler.
-- Teknikler : INNER JOIN, 3 tablo JOIN, LIKE, WHERE, ORDER BY
-- Parametre : @Yayinci = Elsevier  (Yayıncı adı)
-- ============================================================================
DECLARE @Yayinci NVARCHAR(100) = N'Elsevier';
SELECT yc.YayinciAdi, d.DergiAdi, y.Baslik, y.YayinYili, y.AtifSayisi
FROM dbo.Yayin AS y
INNER JOIN dbo.Dergi   AS d  ON d.DergiID = y.DergiID
INNER JOIN dbo.Yayinci AS yc ON yc.YayinciID = d.YayinciID
WHERE yc.YayinciAdi COLLATE Latin1_General_CI_AI LIKE N'%' + @Yayinci + N'%'
ORDER BY y.AtifSayisi DESC, y.YayinID;
GO

-- ============================================================================
-- SORGU 08 - Bir kurumun yazarları ve yayınları
-- Amaç      : Adı verilen kurum adresiyle yayın yapan yazarları, yayındaki sıralarını ve yayın
--             bilgilerini beş tabloyu birleştirerek listeler.
-- Teknikler : INNER JOIN, 5 tablo JOIN, LIKE, WHERE, ORDER BY
-- Parametre : @Kurum = Hacettepe  (Kurum adı)
-- ============================================================================
DECLARE @Kurum NVARCHAR(100) = N'Hacettepe';
SELECT k.KurumAdi, z.AdSoyad, yy.YazarSirasi, y.Baslik, y.YayinYili, y.AtifSayisi
FROM dbo.Kurum AS k
INNER JOIN dbo.YayinYazarKurum AS yyk ON yyk.KurumID = k.KurumID
INNER JOIN dbo.YayinYazar      AS yy  ON yy.YayinID = yyk.YayinID AND yy.YazarID = yyk.YazarID
INNER JOIN dbo.Yazar           AS z   ON z.YazarID = yy.YazarID
INNER JOIN dbo.Yayin           AS y   ON y.YayinID = yy.YayinID
WHERE k.KurumAdi COLLATE Latin1_General_CI_AI LIKE N'%' + @Kurum + N'%'
ORDER BY y.AtifSayisi DESC, y.YayinID, yy.YazarSirasi;
GO

-- ============================================================================
-- SORGU 09 - Kapalı erişimli yayınlar
-- Amaç      : Açık erişim kaydı bulunmayan (abonelik gerektiren) yayınları bulur. Açık erişime
--             dönüştürülebilecek etkili yayınları belirlemek için kullanılır.
-- Teknikler : LEFT JOIN, IS NULL, WHERE, BETWEEN, ORDER BY
-- Parametre : @BasYil = 2016  (Başlangıç yılı)
-- Parametre : @BitYil = 2025  (Bitiş yılı)
-- ============================================================================
DECLARE @BasYil SMALLINT = 2016, @BitYil SMALLINT = 2025;
SELECT y.YayinID, y.Baslik, y.YayinYili, d.DergiAdi, y.AtifSayisi
FROM dbo.Yayin AS y
LEFT JOIN dbo.AcikErisimBilgisi AS ae ON ae.YayinID = y.YayinID
LEFT JOIN dbo.Dergi             AS d  ON d.DergiID = y.DergiID
WHERE ae.YayinID IS NULL
  AND y.YayinYili BETWEEN @BasYil AND @BitYil
ORDER BY y.AtifSayisi DESC, y.YayinID;
GO

-- ============================================================================
-- SORGU 10 - Yayıncılara göre dergi ve yayın sayıları
-- Amaç      : Her yayıncının kaç dergisi ve bu dergilerde kaç yayın bulunduğunu gösterir; dergisi
--             veya yayını olmayan yayıncılar da (0 ile) listelenir.
-- Teknikler : LEFT JOIN, GROUP BY, COUNT, DISTINCT, ORDER BY
-- ============================================================================
SELECT yc.YayinciAdi,
       COUNT(DISTINCT d.DergiID) AS DergiSayisi,
       COUNT(y.YayinID)          AS YayinSayisi
FROM dbo.Yayinci AS yc
LEFT JOIN dbo.Dergi AS d ON d.YayinciID = yc.YayinciID
LEFT JOIN dbo.Yayin AS y ON y.DergiID = d.DergiID
GROUP BY yc.YayinciID, yc.YayinciAdi
ORDER BY YayinSayisi DESC, yc.YayinciAdi;
GO

-- ============================================================================
-- SORGU 11 - Kurum bağlantısı girilmemiş yazarlıklar
-- Amaç      : Bir yayında yazar olarak yer alıp kurum bilgisi bulunmayan kayıtları bulur
--             (tamamlanması gereken eksik veriler).
-- Teknikler : LEFT JOIN, IS NULL, INNER JOIN, 4 tablo JOIN, ORDER BY
-- ============================================================================
SELECT z.AdSoyad, yy.YazarSirasi, y.Baslik, y.YayinYili
FROM dbo.YayinYazar AS yy
INNER JOIN dbo.Yazar AS z ON z.YazarID = yy.YazarID
INNER JOIN dbo.Yayin AS y ON y.YayinID = yy.YayinID
LEFT  JOIN dbo.YayinYazarKurum AS yyk
       ON yyk.YayinID = yy.YayinID AND yyk.YazarID = yy.YazarID
WHERE yyk.KurumID IS NULL
ORDER BY y.YayinYili DESC, y.YayinID, yy.YazarSirasi;
GO

/* ----------------------------------------------------------------------------
   4.3  GRUPLAMA VE TOPLAMA  (Sorgu 12 - 17)
   ---------------------------------------------------------------------------- */

-- ============================================================================
-- SORGU 12 - Yıllara göre yayın sayısı ve toplam atıf
-- Amaç      : Her yıl için yayın sayısını ve bu yayınların aldığı toplam atıfı verir; yayın
--             üretiminin zaman içindeki seyrini gösterir.
-- Teknikler : GROUP BY, COUNT, SUM, WHERE, BETWEEN, ORDER BY
-- Parametre : @BasYil = 2016  (Başlangıç yılı)
-- Parametre : @BitYil = 2025  (Bitiş yılı)
-- ============================================================================
DECLARE @BasYil SMALLINT = 2016, @BitYil SMALLINT = 2025;
SELECT y.YayinYili,
       COUNT(*)          AS YayinSayisi,
       SUM(y.AtifSayisi) AS ToplamAtif
FROM dbo.Yayin AS y
WHERE y.YayinYili BETWEEN @BasYil AND @BitYil
GROUP BY y.YayinYili
ORDER BY y.YayinYili;
GO

-- ============================================================================
-- SORGU 13 - Alanlara göre atıf istatistikleri
-- Amaç      : Her bilim alanı için yayın sayısı ile atıfların toplamını, ortalamasını, en küçük ve
--             en büyük değerini hesaplar (alanların etki karşılaştırması).
-- Teknikler : GROUP BY, COUNT, SUM, AVG, MIN, MAX, INNER JOIN, 5 tablo JOIN
-- ============================================================================
SELECT a.AlanAdi,
       COUNT(*)          AS YayinSayisi,
       SUM(y.AtifSayisi) AS ToplamAtif,
       CONVERT(DECIMAL(10,2), AVG(CONVERT(DECIMAL(10,2), y.AtifSayisi))) AS OrtalamaAtif,
       MIN(y.AtifSayisi) AS EnDusukAtif,
       MAX(y.AtifSayisi) AS EnYuksekAtif
FROM dbo.Yayin AS y
INNER JOIN dbo.YayinKonu AS yk ON yk.YayinID = y.YayinID AND yk.BirincilMi = 1
INNER JOIN dbo.Konu      AS k  ON k.KonuID = yk.KonuID
INNER JOIN dbo.AltAlan   AS aa ON aa.AltAlanID = k.AltAlanID
INNER JOIN dbo.Alan      AS a  ON a.AlanID = aa.AlanID
GROUP BY a.AlanID, a.AlanAdi
ORDER BY YayinSayisi DESC;
GO

-- ============================================================================
-- SORGU 14 - Belirli sayının üzerinde yayını olan kurumlar
-- Amaç      : Seçilen ülkede, yayın sayısı verilen eşiğin üzerinde olan kurumları toplam
--             atıflarıyla listeler (eşik değer analizi).
-- Teknikler : GROUP BY, HAVING, COUNT, SUM, INNER JOIN, VIEW
-- Parametre : @UlkeKodu = TR  (Ülke)
-- Parametre : @MinYayin = 30  (En az yayın sayısı)
-- ============================================================================
DECLARE @UlkeKodu CHAR(2) = 'TR', @MinYayin INT = 30;
SELECT k.KurumAdi, k.Sehir,
       COUNT(*)          AS YayinSayisi,
       SUM(y.AtifSayisi) AS ToplamAtif
FROM dbo.vw_KurumYayin AS ky
INNER JOIN dbo.Kurum AS k ON k.KurumID = ky.KurumID
INNER JOIN dbo.Yayin AS y ON y.YayinID = ky.YayinID
WHERE k.UlkeKodu = @UlkeKodu
GROUP BY k.KurumID, k.KurumAdi, k.Sehir
HAVING COUNT(*) >= @MinYayin
ORDER BY YayinSayisi DESC;
GO

-- ============================================================================
-- SORGU 15 - Ortalama atıfı yüksek dergiler
-- Amaç      : En az belirli sayıda yayın içeren ve yayın başına ortalama atıfı verilen değerin
--             üzerinde olan dergileri bulur (nitelikli dergi seçimi).
-- Teknikler : GROUP BY, HAVING, AVG, COUNT, MAX, INNER JOIN
-- Parametre : @MinYayin = 3  (En az yayın sayısı)
-- Parametre : @MinOrtalama = 20  (En az ortalama atıf)
-- ============================================================================
DECLARE @MinYayin INT = 3, @MinOrtalama INT = 20;
SELECT d.DergiAdi,
       COUNT(*)          AS YayinSayisi,
       CONVERT(DECIMAL(10,2), AVG(CONVERT(DECIMAL(10,2), y.AtifSayisi))) AS OrtalamaAtif,
       MAX(y.AtifSayisi) AS EnYuksekAtif
FROM dbo.Yayin AS y
INNER JOIN dbo.Dergi AS d ON d.DergiID = y.DergiID
GROUP BY d.DergiID, d.DergiAdi
HAVING COUNT(*) >= @MinYayin
   AND AVG(CONVERT(DECIMAL(10,2), y.AtifSayisi)) >= @MinOrtalama
ORDER BY OrtalamaAtif DESC;
GO

-- ============================================================================
-- SORGU 16 - Çok disiplinli kurumlar
-- Amaç      : Birincil alanı farklı olan en az N alanda yayın üretmiş kurumları bulur; kurumların
--             disiplin çeşitliliğini ölçer.
-- Teknikler : GROUP BY, HAVING, COUNT DISTINCT, INNER JOIN, 6 tablo JOIN
-- Parametre : @MinAlan = 15  (En az farklı alan sayısı)
-- ============================================================================
DECLARE @MinAlan INT = 15;
SELECT kr.KurumAdi,
       COUNT(DISTINCT a.AlanID)   AS FarkliAlanSayisi,
       COUNT(DISTINCT ky.YayinID) AS YayinSayisi
FROM dbo.vw_KurumYayin AS ky
INNER JOIN dbo.Kurum     AS kr ON kr.KurumID = ky.KurumID
INNER JOIN dbo.YayinKonu AS yk ON yk.YayinID = ky.YayinID AND yk.BirincilMi = 1
INNER JOIN dbo.Konu      AS k  ON k.KonuID = yk.KonuID
INNER JOIN dbo.AltAlan   AS aa ON aa.AltAlanID = k.AltAlanID
INNER JOIN dbo.Alan      AS a  ON a.AlanID = aa.AlanID
GROUP BY kr.KurumID, kr.KurumAdi
HAVING COUNT(DISTINCT a.AlanID) >= @MinAlan
ORDER BY FarkliAlanSayisi DESC, YayinSayisi DESC;
GO

-- ============================================================================
-- SORGU 17 - Dil ve yayın türüne göre dağılım
-- Amaç      : Yayınların dil ve tür (makale/derleme) kırılımındaki sayısını ve ortalama atıfını
--             verir; Türkçe ve İngilizce yayınların etkisini karşılaştırır.
-- Teknikler : GROUP BY, COUNT, AVG, INNER JOIN, LEFT JOIN, ORDER BY
-- ============================================================================
SELECT ISNULL(dl.DilAdi, N'(Belirtilmemiş)') AS Dil,
       t.TurAdi                              AS YayinTuru,
       COUNT(*)                              AS YayinSayisi,
       CONVERT(DECIMAL(10,2), AVG(CONVERT(DECIMAL(10,2), y.AtifSayisi))) AS OrtalamaAtif
FROM dbo.Yayin AS y
INNER JOIN dbo.YayinTuru AS t  ON t.YayinTuruID = y.YayinTuruID
LEFT  JOIN dbo.Dil       AS dl ON dl.DilKodu = y.DilKodu
GROUP BY dl.DilAdi, t.TurAdi
ORDER BY YayinSayisi DESC;
GO

/* ----------------------------------------------------------------------------
   4.4  ALT SORGULAR  (Sorgu 18 - 25)
   ---------------------------------------------------------------------------- */

-- ============================================================================
-- SORGU 18 - Genel ortalamanın üzerinde atıf alan yayınlar
-- Amaç      : Seçilen yılda yayımlanıp, tüm yayınların atıf ortalamasından daha fazla atıf almış
--             yayınları listeler.
-- Teknikler : Subquery, AVG, WHERE, ORDER BY
-- Parametre : @Yil = 2025  (Yıl)
-- ============================================================================
DECLARE @Yil SMALLINT = 2025;
SELECT y.YayinID, y.Baslik, y.YayinYili, y.AtifSayisi,
       (SELECT CONVERT(DECIMAL(10,2), AVG(CONVERT(DECIMAL(10,2), AtifSayisi)))
          FROM dbo.Yayin) AS GenelOrtalama
FROM dbo.Yayin AS y
WHERE y.YayinYili = @Yil
  AND y.AtifSayisi > (SELECT AVG(CONVERT(DECIMAL(10,2), AtifSayisi)) FROM dbo.Yayin)
ORDER BY y.AtifSayisi DESC;
GO

-- ============================================================================
-- SORGU 19 - Seçilen ülkeyle ortak yapılan yayınlar
-- Amaç      : Seçilen ülkedeki en az bir kurumun katkı verdiği yayınları bulur (ikili uluslararası
--             iş birliği dökümü).
-- Teknikler : Subquery, IN, INNER JOIN, WHERE, ORDER BY
-- Parametre : @UlkeKodu = US  (Ülke)
-- ============================================================================
DECLARE @UlkeKodu CHAR(2) = 'US';
SELECT y.YayinID, y.Baslik, y.YayinYili, y.AtifSayisi
FROM dbo.Yayin AS y
WHERE y.YayinID IN (SELECT yyk.YayinID
                    FROM dbo.YayinYazarKurum AS yyk
                    INNER JOIN dbo.Kurum AS k ON k.KurumID = yyk.KurumID
                    WHERE k.UlkeKodu = @UlkeKodu)
ORDER BY y.AtifSayisi DESC, y.YayinID;
GO

-- ============================================================================
-- SORGU 20 - Yazarların yayın sayısına göre dağılımı
-- Amaç      : Kaç yazarın 1, 2, 3 ... yayını olduğunu gösterir. Önce yazar başına yayın sayısı
--             hesaplanır (türetilmiş tablo), sonra bu sayılar gruplanır.
-- Teknikler : Subquery (FROM), GROUP BY, COUNT, ORDER BY
-- ============================================================================
SELECT t.YayinSayisi,
       COUNT(*) AS YazarSayisi
FROM (SELECT yy.YazarID, COUNT(*) AS YayinSayisi
      FROM dbo.YayinYazar AS yy
      GROUP BY yy.YazarID) AS t
GROUP BY t.YayinSayisi
ORDER BY t.YayinSayisi;
GO

-- ============================================================================
-- SORGU 21 - Seçilen yılda yayını olmayan Türkiye kurumları
-- Amaç      : Veritabanında kayıtlı olup seçilen yılda hiç yayını bulunmayan Türkiye kurumlarını
--             listeler (o yıl etkin olmayan kurumlar).
-- Teknikler : Subquery, NOT IN, INNER JOIN, WHERE, VIEW
-- Parametre : @Yil = 2025  (Yıl)
-- ============================================================================
DECLARE @Yil SMALLINT = 2025;
SELECT k.KurumID, k.KurumAdi, k.Sehir
FROM dbo.Kurum AS k
WHERE k.UlkeKodu = 'TR'
  AND k.KurumID NOT IN (SELECT ky.KurumID
                        FROM dbo.vw_KurumYayin AS ky
                        INNER JOIN dbo.Yayin AS y ON y.YayinID = ky.YayinID
                        WHERE y.YayinYili = @Yil)
ORDER BY k.KurumAdi;
GO

-- ============================================================================
-- SORGU 22 - Toplam yayın içindeki payı eşiği aşan alanlar
-- Amaç      : Yayın sayısı, toplam yayın sayısının verilen yüzdesinden fazla olan alanları bulur
--             (HAVING içinde alt sorgu).
-- Teknikler : Subquery (HAVING), Subquery (SELECT), GROUP BY, HAVING, COUNT
-- Parametre : @MinPay = 5  (En az pay (%))
-- ============================================================================
DECLARE @MinPay DECIMAL(5,2) = 5;
SELECT v.AlanAdi,
       COUNT(*) AS YayinSayisi,
       CONVERT(DECIMAL(5,2), 100.0 * COUNT(*) / (SELECT COUNT(*) FROM dbo.Yayin)) AS PayYuzde
FROM dbo.vw_YayinDetay AS v
WHERE v.AlanID IS NOT NULL
GROUP BY v.AlanID, v.AlanAdi
HAVING COUNT(*) > (SELECT COUNT(*) FROM dbo.Yayin) * @MinPay / 100.0
ORDER BY YayinSayisi DESC;
GO

-- ============================================================================
-- SORGU 23 - Her alanın en çok atıf alan yayını
-- Amaç      : Her bilim alanında en yüksek atıfı almış yayını bulur. İç sorgu, dış sorgudaki
--             satırın alanına bağlı olarak (ilişkili) çalışır.
-- Teknikler : Correlated Subquery, MAX, INNER JOIN, ORDER BY
-- ============================================================================
SELECT a.AlanAdi, y.Baslik, y.YayinYili, y.AtifSayisi
FROM dbo.Yayin AS y
INNER JOIN dbo.YayinKonu AS yk ON yk.YayinID = y.YayinID AND yk.BirincilMi = 1
INNER JOIN dbo.Konu      AS k  ON k.KonuID = yk.KonuID
INNER JOIN dbo.AltAlan   AS aa ON aa.AltAlanID = k.AltAlanID
INNER JOIN dbo.Alan      AS a  ON a.AlanID = aa.AlanID
WHERE y.AtifSayisi = (SELECT MAX(y2.AtifSayisi)
                      FROM dbo.Yayin AS y2
                      INNER JOIN dbo.YayinKonu AS yk2 ON yk2.YayinID = y2.YayinID AND yk2.BirincilMi = 1
                      INNER JOIN dbo.Konu      AS k2  ON k2.KonuID = yk2.KonuID
                      INNER JOIN dbo.AltAlan   AS aa2 ON aa2.AltAlanID = k2.AltAlanID
                      WHERE aa2.AlanID = a.AlanID)
ORDER BY y.AtifSayisi DESC, a.AlanAdi;
GO

-- ============================================================================
-- SORGU 24 - Dergisinin ortalamasını aşan yayınlar
-- Amaç      : Yayımlandığı derginin (veritabanındaki) atıf ortalamasından daha fazla atıf almış
--             yayınları, dergi ortalamasıyla birlikte listeler.
-- Teknikler : Correlated Subquery, AVG, COUNT, INNER JOIN, WHERE
-- Parametre : @MinYayin = 5  (Dergideki en az yayın sayısı)
-- ============================================================================
DECLARE @MinYayin INT = 5;
SELECT d.DergiAdi, y.Baslik, y.YayinYili, y.AtifSayisi,
       (SELECT CONVERT(DECIMAL(10,2), AVG(CONVERT(DECIMAL(10,2), y2.AtifSayisi)))
          FROM dbo.Yayin AS y2
         WHERE y2.DergiID = y.DergiID) AS DergiOrtalamasi
FROM dbo.Yayin AS y
INNER JOIN dbo.Dergi AS d ON d.DergiID = y.DergiID
WHERE y.AtifSayisi > (SELECT AVG(CONVERT(DECIMAL(10,2), y2.AtifSayisi))
                        FROM dbo.Yayin AS y2
                       WHERE y2.DergiID = y.DergiID)
  AND (SELECT COUNT(*) FROM dbo.Yayin AS y3 WHERE y3.DergiID = y.DergiID) >= @MinYayin
ORDER BY d.DergiAdi, y.AtifSayisi DESC;
GO

-- ============================================================================
-- SORGU 25 - Hem Türkçe hem İngilizce yayın çıkan dergiler
-- Amaç      : Aynı dergide hem Türkçe hem de İngilizce yayını bulunan (iki dilli) dergileri EXISTS
--             ile bulur.
-- Teknikler : Correlated Subquery, EXISTS, WHERE, ORDER BY
-- ============================================================================
SELECT d.DergiID, d.DergiAdi, d.ISSN,
       (SELECT COUNT(*) FROM dbo.Yayin AS y WHERE y.DergiID = d.DergiID) AS YayinSayisi
FROM dbo.Dergi AS d
WHERE EXISTS (SELECT 1 FROM dbo.Yayin AS y WHERE y.DergiID = d.DergiID AND y.DilKodu = 'tr')
  AND EXISTS (SELECT 1 FROM dbo.Yayin AS y WHERE y.DergiID = d.DergiID AND y.DilKodu = 'en')
ORDER BY YayinSayisi DESC, d.DergiAdi;
GO

/* ----------------------------------------------------------------------------
   4.5  CASE WHEN  (Sorgu 26 - 28)
   ---------------------------------------------------------------------------- */

-- ============================================================================
-- SORGU 26 - Yayınların atıf düzeyine göre sınıflandırılması
-- Amaç      : Yayınları aldıkları atıfa göre Atıfsız / Düşük / Orta / Yüksek olarak sınıflandırır
--             ve her sınıfın sayısını ve yüzdesini verir.
-- Teknikler : CASE WHEN, GROUP BY, COUNT, Subquery (FROM), Pencere fonksiyonu
-- Parametre : @BasYil = 2016  (Başlangıç yılı)
-- Parametre : @BitYil = 2025  (Bitiş yılı)
-- ============================================================================
DECLARE @BasYil SMALLINT = 2016, @BitYil SMALLINT = 2025;
SELECT s.AtifDuzeyi,
       COUNT(*) AS YayinSayisi,
       CONVERT(DECIMAL(5,1), 100.0 * COUNT(*) / SUM(COUNT(*)) OVER ()) AS Yuzde
FROM (SELECT CASE WHEN y.AtifSayisi = 0               THEN N'1 - Atıfsız'
                  WHEN y.AtifSayisi BETWEEN 1 AND 9   THEN N'2 - Düşük (1-9)'
                  WHEN y.AtifSayisi BETWEEN 10 AND 49 THEN N'3 - Orta (10-49)'
                  ELSE N'4 - Yüksek (50+)'
             END AS AtifDuzeyi
      FROM dbo.Yayin AS y
      WHERE y.YayinYili BETWEEN @BasYil AND @BitYil) AS s
GROUP BY s.AtifDuzeyi
ORDER BY s.AtifDuzeyi;
GO

-- ============================================================================
-- SORGU 27 - Ekip büyüklüğüne göre atıf ortalaması
-- Amaç      : Yayınları yazar sayısına göre Tek yazarlı / Küçük ekip / Orta ekip / Büyük ekip
--             olarak gruplar; ekip büyüklüğü ile atıf ilişkisini inceler.
-- Teknikler : CASE WHEN, GROUP BY, AVG, COUNT, Subquery (FROM)
-- ============================================================================
SELECT s.EkipTuru,
       COUNT(*) AS YayinSayisi,
       CONVERT(DECIMAL(10,2), AVG(CONVERT(DECIMAL(10,2), s.AtifSayisi))) AS OrtalamaAtif
FROM (SELECT y.AtifSayisi,
             CASE WHEN yz.YazarSayisi = 1             THEN N'1 - Tek yazarlı'
                  WHEN yz.YazarSayisi BETWEEN 2 AND 3 THEN N'2 - Küçük ekip (2-3)'
                  WHEN yz.YazarSayisi BETWEEN 4 AND 6 THEN N'3 - Orta ekip (4-6)'
                  ELSE N'4 - Büyük ekip (7+)'
             END AS EkipTuru
      FROM dbo.Yayin AS y
      INNER JOIN (SELECT YayinID, COUNT(*) AS YazarSayisi
                  FROM dbo.YayinYazar
                  GROUP BY YayinID) AS yz ON yz.YayinID = y.YayinID) AS s
GROUP BY s.EkipTuru
ORDER BY s.EkipTuru;
GO

-- ============================================================================
-- SORGU 28 - Yıllara göre açık / kapalı erişim sayıları
-- Amaç      : Her yıl için açık ve kapalı erişimli yayın sayılarını yan yana (pivot) gösterir ve
--             açık erişim oranını hesaplar.
-- Teknikler : CASE WHEN, SUM, GROUP BY, LEFT JOIN, ORDER BY
-- Parametre : @BasYil = 2016  (Başlangıç yılı)
-- Parametre : @BitYil = 2025  (Bitiş yılı)
-- ============================================================================
DECLARE @BasYil SMALLINT = 2016, @BitYil SMALLINT = 2025;
SELECT y.YayinYili,
       SUM(CASE WHEN ae.YayinID IS NOT NULL THEN 1 ELSE 0 END) AS AcikErisim,
       SUM(CASE WHEN ae.YayinID IS NULL     THEN 1 ELSE 0 END) AS KapaliErisim,
       CONVERT(DECIMAL(5,1),
               100.0 * SUM(CASE WHEN ae.YayinID IS NOT NULL THEN 1 ELSE 0 END) / COUNT(*)) AS AcikErisimOrani
FROM dbo.Yayin AS y
LEFT JOIN dbo.AcikErisimBilgisi AS ae ON ae.YayinID = y.YayinID
WHERE y.YayinYili BETWEEN @BasYil AND @BitYil
GROUP BY y.YayinYili
ORDER BY y.YayinYili;
GO

/* ----------------------------------------------------------------------------
   4.6  GÖRÜNÜMLER (VIEW)  (Sorgu 29 - 32)
   ---------------------------------------------------------------------------- */

-- ============================================================================
-- SORGU 29 - Seçilen alandaki yayınların ayrıntılı listesi
-- Amaç      : vw_YayinDetay görünümünü kullanarak seçilen alan ve yıl aralığındaki yayınları
--             dergi, konu, erişim türü ve yazar sayısıyla listeler.
-- Teknikler : VIEW, WHERE, BETWEEN, ORDER BY
-- Parametre : @AlanID = 17  (Alan)
-- Parametre : @BasYil = 2016  (Başlangıç yılı)
-- Parametre : @BitYil = 2025  (Bitiş yılı)
-- ============================================================================
DECLARE @AlanID SMALLINT = 17, @BasYil SMALLINT = 2016, @BitYil SMALLINT = 2025;
SELECT v.YayinID, v.Baslik, v.YayinYili, v.DergiAdi, v.AltAlanAdi,
       v.ErisimTuru, v.YazarSayisi, v.AtifSayisi
FROM dbo.vw_YayinDetay AS v
WHERE v.AlanID = @AlanID
  AND v.YayinYili BETWEEN @BasYil AND @BitYil
ORDER BY v.AtifSayisi DESC, v.YayinID;
GO

-- ============================================================================
-- SORGU 30 - Ortalama atıfa göre en başarılı kurumlar
-- Amaç      : vw_KurumPerformans görünümünden, seçilen ülkede yeterli sayıda yayını olan kurumları
--             ortalama atıfa göre sıralar.
-- Teknikler : VIEW, WHERE, ORDER BY, TOP
-- Parametre : @UlkeKodu = TR  (Ülke)
-- Parametre : @MinYayin = 20  (En az yayın sayısı)
-- Parametre : @Adet = 20  (Gösterilecek kayıt sayısı)
-- ============================================================================
DECLARE @UlkeKodu CHAR(2) = 'TR', @MinYayin INT = 20, @Adet INT = 20;
SELECT TOP (@Adet)
       p.KurumAdi, p.KurumTuru, p.Sehir, p.YayinSayisi, p.ToplamAtif,
       p.OrtalamaAtif, p.EnYuksekAtif, p.AcikErisimOrani
FROM dbo.vw_KurumPerformans AS p
WHERE p.UlkeKodu = @UlkeKodu
  AND p.YayinSayisi >= @MinYayin
ORDER BY p.OrtalamaAtif DESC;
GO

-- ============================================================================
-- SORGU 31 - En üretken yazarlar
-- Amaç      : vw_YazarPerformans görünümünden en çok yayını olan yazarları, atıf ve etkin olduğu
--             yıllarla birlikte listeler.
-- Teknikler : VIEW, WHERE, ORDER BY, TOP
-- Parametre : @MinYayin = 2  (En az yayın sayısı)
-- Parametre : @Adet = 20  (Gösterilecek kayıt sayısı)
-- ============================================================================
DECLARE @MinYayin INT = 2, @Adet INT = 20;
SELECT TOP (@Adet)
       z.AdSoyad, z.ORCID, z.YayinSayisi, z.ToplamAtif, z.OrtalamaAtif,
       z.IlkYayinYili, z.SonYayinYili, z.SorumluYazarlikSayisi
FROM dbo.vw_YazarPerformans AS z
WHERE z.YayinSayisi >= @MinYayin
ORDER BY z.YayinSayisi DESC, z.ToplamAtif DESC;
GO

-- ============================================================================
-- SORGU 32 - En çok iş birliği yapılan ülkeler
-- Amaç      : vw_UlkeIsBirligi görünümünden, Türkiye ile en çok ortak yayını bulunan ülkeleri
--             bölge ve gelir grubu bilgisiyle sıralar.
-- Teknikler : VIEW, WHERE, ORDER BY, TOP
-- Parametre : @Adet = 20  (Gösterilecek kayıt sayısı)
-- ============================================================================
DECLARE @Adet INT = 20;
SELECT TOP (@Adet)
       i.UlkeAdi, i.BolgeAdi, i.GelirGrubu, i.YayinSayisi AS OrtakYayinSayisi, i.KurumSayisi
FROM dbo.vw_UlkeIsBirligi AS i
WHERE i.UlkeKodu <> 'TR'
  AND i.YayinSayisi > 0
ORDER BY i.YayinSayisi DESC, i.UlkeAdi;
GO

/* ----------------------------------------------------------------------------
   4.7  İLERI DÜZEY ANALIZ  (Sorgu 33 - 53)
   ---------------------------------------------------------------------------- */

-- ============================================================================
-- SORGU 33 - Dönemin en yüksek performanslı 10 kurumu
-- Amaç      : Seçilen dönemde Türkiye kurumlarını toplam atıfa göre sıralar ve ilk 10 kurumu yayın
--             sayısı ve ortalama atıfla birlikte verir.
-- Teknikler : TOP 10, GROUP BY, SUM, AVG, INNER JOIN, BETWEEN, VIEW
-- Parametre : @BasYil = 2016  (Başlangıç yılı)
-- Parametre : @BitYil = 2025  (Bitiş yılı)
-- ============================================================================
DECLARE @BasYil SMALLINT = 2016, @BitYil SMALLINT = 2025;
SELECT TOP (10)
       k.KurumAdi, k.Sehir,
       COUNT(*)          AS YayinSayisi,
       SUM(y.AtifSayisi) AS ToplamAtif,
       CONVERT(DECIMAL(10,2), AVG(CONVERT(DECIMAL(10,2), y.AtifSayisi))) AS OrtalamaAtif
FROM dbo.vw_KurumYayin AS ky
INNER JOIN dbo.Kurum AS k ON k.KurumID = ky.KurumID
INNER JOIN dbo.Yayin AS y ON y.YayinID = ky.YayinID
WHERE k.UlkeKodu = 'TR'
  AND y.YayinYili BETWEEN @BasYil AND @BitYil
GROUP BY k.KurumID, k.KurumAdi, k.Sehir
ORDER BY ToplamAtif DESC, YayinSayisi DESC;
GO

-- ============================================================================
-- SORGU 34 - Alan ortalamasının katlarca üzerindeki yayınlar
-- Amaç      : Her yayını kendi alanının atıf ortalamasıyla karşılaştırır; ortalamanın en az N katı
--             atıf almış (alanında öne çıkan) yayınları bulur.
-- Teknikler : CTE, Pencere fonksiyonu (AVG OVER PARTITION BY), VIEW, WHERE
-- Parametre : @MinKat = 5  (Alan ortalamasının en az kaç katı)
-- ============================================================================
DECLARE @MinKat DECIMAL(6,2) = 5;
WITH AlanYayin AS (
    SELECT v.YayinID, v.Baslik, v.AlanAdi, v.YayinYili, v.AtifSayisi,
           AVG(CONVERT(DECIMAL(12,4), v.AtifSayisi)) OVER (PARTITION BY v.AlanID) AS AlanOrtalamasi
    FROM dbo.vw_YayinDetay AS v
    WHERE v.AlanID IS NOT NULL
)
SELECT AlanAdi, Baslik, YayinYili, AtifSayisi,
       CONVERT(DECIMAL(10,2), AlanOrtalamasi)              AS AlanOrtalamasi,
       CONVERT(DECIMAL(10,1), AtifSayisi / AlanOrtalamasi) AS OrtalamaninKati
FROM AlanYayin
WHERE AlanOrtalamasi > 0
  AND AtifSayisi >= @MinKat * AlanOrtalamasi
ORDER BY OrtalamaninKati DESC;
GO

-- ============================================================================
-- SORGU 35 - Hiç iş birliği yapılmamış ülkeler
-- Amaç      : Ülke listesinde olup hiçbir kurumu Türkiye adresli bir yayında yer almamış ülkeleri
--             bölgeleriyle listeler (iş birliği potansiyeli).
-- Teknikler : NOT EXISTS, Correlated Subquery, LEFT JOIN, ORDER BY
-- ============================================================================
SELECT ISNULL(b.BolgeAdi, N'(Bölge tanımsız)') AS BolgeAdi, u.UlkeAdi, u.GelirGrubu
FROM dbo.Ulke AS u
LEFT JOIN dbo.Bolge AS b ON b.BolgeID = u.BolgeID
WHERE NOT EXISTS (SELECT 1
                  FROM dbo.Kurum AS k
                  INNER JOIN dbo.YayinYazarKurum AS yyk ON yyk.KurumID = k.KurumID
                  WHERE k.UlkeKodu = u.UlkeKodu)
ORDER BY BolgeAdi, u.UlkeAdi;
GO

-- ============================================================================
-- SORGU 36 - Yıllık yayın sayısı değişim oranları
-- Amaç      : Her yılın yayın sayısını bir önceki yılla karşılaştırır; farkı ve yüzde değişimi
--             hesaplar (büyüme hızı analizi).
-- Teknikler : CTE, Pencere fonksiyonu (LAG), GROUP BY, COUNT
-- Parametre : @BasYil = 2016  (Başlangıç yılı)
-- Parametre : @BitYil = 2025  (Bitiş yılı)
-- ============================================================================
DECLARE @BasYil SMALLINT = 2016, @BitYil SMALLINT = 2025;
WITH Yillik AS (
    SELECT y.YayinYili, COUNT(*) AS YayinSayisi, SUM(y.AtifSayisi) AS ToplamAtif
    FROM dbo.Yayin AS y
    WHERE y.YayinYili BETWEEN @BasYil AND @BitYil
    GROUP BY y.YayinYili
)
SELECT YayinYili,
       YayinSayisi,
       LAG(YayinSayisi) OVER (ORDER BY YayinYili)               AS OncekiYil,
       YayinSayisi - LAG(YayinSayisi) OVER (ORDER BY YayinYili) AS Fark,
       CONVERT(DECIMAL(6,1),
               100.0 * (YayinSayisi - LAG(YayinSayisi) OVER (ORDER BY YayinYili))
                     / LAG(YayinSayisi) OVER (ORDER BY YayinYili)) AS DegisimYuzdesi
FROM Yillik
ORDER BY YayinYili;
GO

-- ============================================================================
-- SORGU 37 - Alan bazında en yüksek ve en düşük atıf değerleri
-- Amaç      : Her alan için en yüksek, en düşük ve ortalama atıfı, aradaki farkı ve en çok atıf
--             alan yayının başlığını verir.
-- Teknikler : GROUP BY, MAX, MIN, AVG, Correlated Subquery, TOP 1, VIEW
-- ============================================================================
SELECT v.AlanAdi,
       COUNT(*)          AS YayinSayisi,
       MAX(v.AtifSayisi) AS EnYuksekAtif,
       MIN(v.AtifSayisi) AS EnDusukAtif,
       CONVERT(DECIMAL(10,2), AVG(CONVERT(DECIMAL(10,2), v.AtifSayisi))) AS OrtalamaAtif,
       (SELECT TOP (1) v2.Baslik
          FROM dbo.vw_YayinDetay AS v2
         WHERE v2.AlanID = v.AlanID
         ORDER BY v2.AtifSayisi DESC, v2.YayinID) AS EnCokAtifAlanYayin
FROM dbo.vw_YayinDetay AS v
WHERE v.AlanID IS NOT NULL
GROUP BY v.AlanID, v.AlanAdi
ORDER BY EnYuksekAtif DESC;
GO

-- ============================================================================
-- SORGU 38 - Her alanda en çok yayın yapan ilk 3 kurum
-- Amaç      : Her bilim alanı için Türkiye kurumlarını yayın sayısına göre sıralar ve ilk üçünü
--             verir (alan liderleri).
-- Teknikler : CTE, Pencere fonksiyonu (ROW_NUMBER PARTITION BY), GROUP BY, 7 tablo JOIN
-- ============================================================================
WITH AlanKurum AS (
    SELECT a.AlanAdi, kr.KurumAdi,
           COUNT(*)          AS YayinSayisi,
           SUM(y.AtifSayisi) AS ToplamAtif,
           ROW_NUMBER() OVER (PARTITION BY a.AlanID
                              ORDER BY COUNT(*) DESC, SUM(y.AtifSayisi) DESC, kr.KurumAdi) AS Sira
    FROM dbo.vw_KurumYayin AS ky
    INNER JOIN dbo.Kurum     AS kr ON kr.KurumID = ky.KurumID
    INNER JOIN dbo.Yayin     AS y  ON y.YayinID = ky.YayinID
    INNER JOIN dbo.YayinKonu AS yk ON yk.YayinID = y.YayinID AND yk.BirincilMi = 1
    INNER JOIN dbo.Konu      AS k  ON k.KonuID = yk.KonuID
    INNER JOIN dbo.AltAlan   AS aa ON aa.AltAlanID = k.AltAlanID
    INNER JOIN dbo.Alan      AS a  ON a.AlanID = aa.AlanID
    WHERE kr.UlkeKodu = 'TR'
    GROUP BY a.AlanID, a.AlanAdi, kr.KurumID, kr.KurumAdi
)
SELECT AlanAdi, Sira, KurumAdi, YayinSayisi, ToplamAtif
FROM AlanKurum
WHERE Sira <= 3
ORDER BY AlanAdi, Sira;
GO

-- ============================================================================
-- SORGU 39 - İki dönemin alan bazında karşılaştırılması
-- Amaç      : İki farklı dönemi (ör. 2016-2020 ve 2021-2025) alan bazında yayın sayısı ve ortalama
--             atıf açısından karşılaştırır, değişim yüzdesini hesaplar.
-- Teknikler : CASE WHEN, SUM, GROUP BY, VIEW, NULLIF
-- Parametre : @Donem1Bas = 2016  (1. dönem başlangıç)
-- Parametre : @Donem1Bit = 2020  (1. dönem bitiş)
-- Parametre : @Donem2Bas = 2021  (2. dönem başlangıç)
-- Parametre : @Donem2Bit = 2025  (2. dönem bitiş)
-- ============================================================================
DECLARE @Donem1Bas SMALLINT = 2016, @Donem1Bit SMALLINT = 2020, @Donem2Bas SMALLINT = 2021, @Donem2Bit SMALLINT = 2025;
SELECT o.AlanAdi,
       SUM(CASE WHEN o.YayinYili BETWEEN @Donem1Bas AND @Donem1Bit THEN o.YayinSayisi ELSE 0 END) AS Donem1Yayin,
       SUM(CASE WHEN o.YayinYili BETWEEN @Donem2Bas AND @Donem2Bit THEN o.YayinSayisi ELSE 0 END) AS Donem2Yayin,
       CONVERT(DECIMAL(8,1),
           100.0 * (SUM(CASE WHEN o.YayinYili BETWEEN @Donem2Bas AND @Donem2Bit THEN o.YayinSayisi ELSE 0 END)
                  - SUM(CASE WHEN o.YayinYili BETWEEN @Donem1Bas AND @Donem1Bit THEN o.YayinSayisi ELSE 0 END))
           / NULLIF(SUM(CASE WHEN o.YayinYili BETWEEN @Donem1Bas AND @Donem1Bit THEN o.YayinSayisi ELSE 0 END), 0)
       ) AS DegisimYuzdesi,
       CONVERT(DECIMAL(10,2),
           1.0 * SUM(CASE WHEN o.YayinYili BETWEEN @Donem1Bas AND @Donem1Bit THEN o.ToplamAtif ELSE 0 END)
           / NULLIF(SUM(CASE WHEN o.YayinYili BETWEEN @Donem1Bas AND @Donem1Bit THEN o.YayinSayisi ELSE 0 END), 0)
       ) AS Donem1OrtalamaAtif,
       CONVERT(DECIMAL(10,2),
           1.0 * SUM(CASE WHEN o.YayinYili BETWEEN @Donem2Bas AND @Donem2Bit THEN o.ToplamAtif ELSE 0 END)
           / NULLIF(SUM(CASE WHEN o.YayinYili BETWEEN @Donem2Bas AND @Donem2Bit THEN o.YayinSayisi ELSE 0 END), 0)
       ) AS Donem2OrtalamaAtif
FROM dbo.vw_AlanYilOzet AS o
GROUP BY o.AlanID, o.AlanAdi
ORDER BY Donem2Yayin DESC;
GO

-- ============================================================================
-- SORGU 40 - Uluslararası iş birlikli ama açık erişimli olmayan yayınlar
-- Amaç      : Bir koşulu sağlayıp diğerini sağlamayan kayıtlar: yurt dışından kurum katkısı olan,
--             ancak açık erişim kaydı bulunmayan yayınları bulur.
-- Teknikler : EXISTS, NOT EXISTS, Correlated Subquery, INNER JOIN
-- Parametre : @MinAtif = 10  (En az atıf sayısı)
-- ============================================================================
DECLARE @MinAtif INT = 10;
SELECT y.YayinID, y.Baslik, y.YayinYili, y.AtifSayisi
FROM dbo.Yayin AS y
WHERE y.AtifSayisi >= @MinAtif
  AND EXISTS (SELECT 1
              FROM dbo.YayinYazarKurum AS yyk
              INNER JOIN dbo.Kurum AS k ON k.KurumID = yyk.KurumID
              WHERE yyk.YayinID = y.YayinID AND k.UlkeKodu <> 'TR')
  AND NOT EXISTS (SELECT 1 FROM dbo.AcikErisimBilgisi AS ae WHERE ae.YayinID = y.YayinID)
ORDER BY y.AtifSayisi DESC, y.YayinID;
GO

-- ============================================================================
-- SORGU 41 - Bölgesel iş birliği performansı
-- Amaç      : Dünya bölgelerini, Türkiye ile ortak yayın sayısı, iş birliği yapılan ülke sayısı,
--             ortalama atıf ve toplam uluslararası yayın içindeki pay açısından karşılaştırır.
-- Teknikler : CTE, DISTINCT, GROUP BY, COUNT DISTINCT, AVG, Subquery, 5 tablo JOIN
-- ============================================================================
WITH BolgeYayin AS (
    SELECT DISTINCT b.BolgeAdi, u.UlkeKodu, ky.YayinID
    FROM dbo.vw_KurumYayin AS ky
    INNER JOIN dbo.Kurum AS k ON k.KurumID = ky.KurumID
    INNER JOIN dbo.Ulke  AS u ON u.UlkeKodu = k.UlkeKodu
    INNER JOIN dbo.Bolge AS b ON b.BolgeID = u.BolgeID
    WHERE u.UlkeKodu <> 'TR'
),
BolgeTekil AS (
    SELECT DISTINCT BolgeAdi, YayinID FROM BolgeYayin
)
SELECT t.BolgeAdi,
       (SELECT COUNT(DISTINCT by2.UlkeKodu) FROM BolgeYayin AS by2
         WHERE by2.BolgeAdi = t.BolgeAdi)            AS UlkeSayisi,
       COUNT(*)                                      AS OrtakYayinSayisi,
       SUM(y.AtifSayisi)                             AS ToplamAtif,
       CONVERT(DECIMAL(10,2), AVG(CONVERT(DECIMAL(10,2), y.AtifSayisi))) AS OrtalamaAtif,
       CONVERT(DECIMAL(5,1), 100.0 * COUNT(*)
               / (SELECT COUNT(DISTINCT YayinID) FROM BolgeTekil)) AS UluslararasiYayinIcindekiPay
FROM BolgeTekil AS t
INNER JOIN dbo.Yayin AS y ON y.YayinID = t.YayinID
GROUP BY t.BolgeAdi
ORDER BY OrtakYayinSayisi DESC;
GO

-- ============================================================================
-- SORGU 42 - Türkiye şehirlerinin yayın performansı
-- Amaç      : Şehirleri kurum sayısı, yayın sayısı, ortalama atıf ve açık erişim oranı ile
--             karşılaştırır (yurt içi bölgesel karşılaştırma).
-- Teknikler : CTE, DISTINCT, GROUP BY, HAVING, LEFT JOIN, COUNT, AVG
-- Parametre : @MinYayin = 20  (En az yayın sayısı)
-- ============================================================================
DECLARE @MinYayin INT = 20;
WITH SehirYayin AS (
    SELECT DISTINCT k.Sehir, ky.YayinID
    FROM dbo.vw_KurumYayin AS ky
    INNER JOIN dbo.Kurum AS k ON k.KurumID = ky.KurumID
    WHERE k.UlkeKodu = 'TR' AND k.Sehir IS NOT NULL
)
SELECT s.Sehir,
       (SELECT COUNT(*) FROM dbo.Kurum AS k2
         WHERE k2.UlkeKodu = 'TR' AND k2.Sehir = s.Sehir) AS KurumSayisi,
       COUNT(*)                                           AS YayinSayisi,
       CONVERT(DECIMAL(10,2), AVG(CONVERT(DECIMAL(10,2), y.AtifSayisi))) AS OrtalamaAtif,
       CONVERT(DECIMAL(5,1), 100.0 * COUNT(ae.YayinID) / COUNT(*))       AS AcikErisimOrani
FROM SehirYayin AS s
INNER JOIN dbo.Yayin AS y ON y.YayinID = s.YayinID
LEFT  JOIN dbo.AcikErisimBilgisi AS ae ON ae.YayinID = y.YayinID
GROUP BY s.Sehir
HAVING COUNT(*) >= @MinYayin
ORDER BY YayinSayisi DESC;
GO

-- ============================================================================
-- SORGU 43 - Ar-Ge harcaması ile iş birliği karşılaştırması
-- Amaç      : İki farklı veri kaynağını birleştirir: ülkelerin Dünya Bankası'ndaki en güncel Ar-Ge
--             harcaması (% GSYH) ile OpenAlex'ten gelen Türkiye ortak yayın sayısı ve ortalama
--             atıfı yan yana getirir.
-- Teknikler : CTE, ROW_NUMBER, CASE WHEN, INNER JOIN, Farklı veri kaynakları
-- Parametre : @MinYayin = 10  (En az ortak yayın sayısı)
-- ============================================================================
DECLARE @MinYayin INT = 10;
WITH SonArGe AS (
    SELECT g.UlkeKodu, g.Yil, g.ArGeHarcamaOrani,
           ROW_NUMBER() OVER (PARTITION BY g.UlkeKodu ORDER BY g.Yil DESC) AS Sira
    FROM dbo.UlkeArGeGostergesi AS g
),
UlkeYayin AS (
    SELECT DISTINCT k.UlkeKodu, ky.YayinID
    FROM dbo.vw_KurumYayin AS ky
    INNER JOIN dbo.Kurum AS k ON k.KurumID = ky.KurumID
    WHERE k.UlkeKodu <> 'TR'
)
SELECT u.UlkeAdi,
       s.Yil                                   AS ArGeVeriYili,
       s.ArGeHarcamaOrani                      AS ArGeHarcamasiYuzde,
       CASE WHEN s.ArGeHarcamaOrani >= 2 THEN N'Yüksek (%2 ve üzeri)'
            WHEN s.ArGeHarcamaOrani >= 1 THEN N'Orta (%1 - %2)'
            ELSE N'Düşük (%1 altı)' END        AS ArGeDuzeyi,
       COUNT(*)                                AS OrtakYayinSayisi,
       CONVERT(DECIMAL(10,2), AVG(CONVERT(DECIMAL(10,2), y.AtifSayisi))) AS OrtalamaAtif
FROM UlkeYayin AS uy
INNER JOIN dbo.Yayin AS y ON y.YayinID = uy.YayinID
INNER JOIN dbo.Ulke  AS u ON u.UlkeKodu = uy.UlkeKodu
INNER JOIN SonArGe   AS s ON s.UlkeKodu = uy.UlkeKodu AND s.Sira = 1
GROUP BY u.UlkeAdi, s.Yil, s.ArGeHarcamaOrani
HAVING COUNT(*) >= @MinYayin
ORDER BY OrtakYayinSayisi DESC;
GO

-- ============================================================================
-- SORGU 44 - Veri kalitesi denetimi: eksik ve tekrarlanan kayıtlar
-- Amaç      : Veritabanındaki eksik (DOI, dergi, konu, kurum, ORCID, ISSN) ve olası mükerrer (aynı
--             başlık / aynı ad) kayıtların sayısını tek tabloda raporlar.
-- Teknikler : UNION ALL, NOT EXISTS, GROUP BY, HAVING, Subquery (FROM), IS NULL
-- ============================================================================
SELECT N'Eksik' AS Tur, N'DOI bilgisi olmayan yayın' AS Kontrol, COUNT(*) AS KayitSayisi
  FROM dbo.Yayin WHERE DOI IS NULL
UNION ALL
SELECT N'Eksik', N'Dergisi belirtilmemiş yayın', COUNT(*)
  FROM dbo.Yayin WHERE DergiID IS NULL
UNION ALL
SELECT N'Eksik', N'Konusu atanmamış yayın', COUNT(*)
  FROM dbo.Yayin AS y
 WHERE NOT EXISTS (SELECT 1 FROM dbo.YayinKonu AS yk WHERE yk.YayinID = y.YayinID)
UNION ALL
SELECT N'Eksik', N'Yazarı girilmemiş yayın', COUNT(*)
  FROM dbo.Yayin AS y
 WHERE NOT EXISTS (SELECT 1 FROM dbo.YayinYazar AS yy WHERE yy.YayinID = y.YayinID)
UNION ALL
SELECT N'Eksik', N'Kurum bağlantısı olmayan yazarlık', COUNT(*)
  FROM dbo.YayinYazar AS yy
 WHERE NOT EXISTS (SELECT 1 FROM dbo.YayinYazarKurum AS yyk
                    WHERE yyk.YayinID = yy.YayinID AND yyk.YazarID = yy.YazarID)
UNION ALL
SELECT N'Eksik', N'ORCID bilgisi olmayan yazar', COUNT(*)
  FROM dbo.Yazar WHERE ORCID IS NULL
UNION ALL
SELECT N'Eksik', N'ISSN bilgisi olmayan dergi', COUNT(*)
  FROM dbo.Dergi WHERE ISSN IS NULL
UNION ALL
SELECT N'Tekrar', N'Aynı başlığa sahip yayın grubu', COUNT(*)
  FROM (SELECT Baslik FROM dbo.Yayin GROUP BY Baslik HAVING COUNT(*) > 1) AS t
UNION ALL
SELECT N'Tekrar', N'Aynı ada sahip yazar grubu', COUNT(*)
  FROM (SELECT AdSoyad FROM dbo.Yazar GROUP BY AdSoyad HAVING COUNT(*) > 1) AS t;
GO

-- ============================================================================
-- SORGU 45 - Olası mükerrer yazar kayıtları
-- Amaç      : Aynı ada sahip birden fazla yazar kaydını, kayıt numaraları ve toplam yayın
--             sayılarıyla listeler (birleştirilmesi gerekebilecek kayıtların tespiti).
-- Teknikler : GROUP BY, HAVING, COUNT, STRING_AGG, LEFT JOIN
-- ============================================================================
SELECT z.AdSoyad,
       COUNT(DISTINCT z.YazarID) AS KayitSayisi,
       STRING_AGG(CONVERT(VARCHAR(12), z.YazarID), ', ') AS YazarIDleri,
       SUM(z.YayinSayisi)        AS ToplamYayin
FROM dbo.vw_YazarPerformans AS z
GROUP BY z.AdSoyad
HAVING COUNT(DISTINCT z.YazarID) > 1
ORDER BY KayitSayisi DESC, z.AdSoyad;
GO

-- ============================================================================
-- SORGU 46 - Erişim türlerinin yüzdelik dağılımı
-- Amaç      : Yayınların erişim türlerine (Elmas, Altın, Hibrit, Yeşil, Bronz, Kapalı) göre
--             sayısını, toplam içindeki yüzdesini ve ortalama atıfını verir.
-- Teknikler : Pencere fonksiyonu (SUM OVER), GROUP BY, LEFT JOIN, ISNULL, AVG
-- Parametre : @BasYil = 2016  (Başlangıç yılı)
-- Parametre : @BitYil = 2025  (Bitiş yılı)
-- ============================================================================
DECLARE @BasYil SMALLINT = 2016, @BitYil SMALLINT = 2025;
SELECT ISNULL(ae.ErisimTuru, N'Kapalı') AS ErisimTuru,
       COUNT(*)                         AS YayinSayisi,
       CONVERT(DECIMAL(5,1), 100.0 * COUNT(*) / SUM(COUNT(*)) OVER ()) AS Yuzde,
       CONVERT(DECIMAL(10,2), AVG(CONVERT(DECIMAL(10,2), y.AtifSayisi))) AS OrtalamaAtif,
       CONVERT(DECIMAL(10,2), AVG(ae.MakaleIslemUcretiUSD))             AS OrtalamaUcretUSD
FROM dbo.Yayin AS y
LEFT JOIN dbo.AcikErisimBilgisi AS ae ON ae.YayinID = y.YayinID
WHERE y.YayinYili BETWEEN @BasYil AND @BitYil
GROUP BY ae.ErisimTuru
ORDER BY YayinSayisi DESC;
GO

-- ============================================================================
-- SORGU 47 - En sık birlikte görülen alan çiftleri
-- Amaç      : Aynı yayında birlikte geçen bilim alanı çiftlerini sayar; disiplinler arası
--             çalışmaların hangi alanlar arasında yoğunlaştığını gösterir.
-- Teknikler : CTE, Self JOIN, DISTINCT, GROUP BY, COUNT, TOP
-- Parametre : @Adet = 20  (Gösterilecek kayıt sayısı)
-- ============================================================================
DECLARE @Adet INT = 20;
WITH YayinAlan AS (
    SELECT DISTINCT yk.YayinID, a.AlanID, a.AlanAdi
    FROM dbo.YayinKonu AS yk
    INNER JOIN dbo.Konu    AS k  ON k.KonuID = yk.KonuID
    INNER JOIN dbo.AltAlan AS aa ON aa.AltAlanID = k.AltAlanID
    INNER JOIN dbo.Alan    AS a  ON a.AlanID = aa.AlanID
)
SELECT TOP (@Adet)
       x.AlanAdi AS Alan1,
       z.AlanAdi AS Alan2,
       COUNT(*)  AS BirlikteGorulmeSayisi
FROM YayinAlan AS x
INNER JOIN YayinAlan AS z ON z.YayinID = x.YayinID AND z.AlanID > x.AlanID
GROUP BY x.AlanAdi, z.AlanAdi
ORDER BY BirlikteGorulmeSayisi DESC;
GO

-- ============================================================================
-- SORGU 48 - Geçmiş ortalamasından farklılaşan (yükselen) yayınlar
-- Amaç      : Seçilen yılda aldığı atıf, önceki yıllardaki yıllık atıf ortalamasının en az N katı
--             olan yayınları bulur (ilgisi hızla artan çalışmalar).
-- Teknikler : CTE, CASE WHEN, AVG, SUM, GROUP BY, INNER JOIN, Zaman serisi
-- Parametre : @Yil = 2025  (Yıl)
-- Parametre : @Kat = 2  (Geçmiş ortalamanın en az kaç katı)
-- ============================================================================
DECLARE @Yil SMALLINT = 2025, @Kat DECIMAL(6,2) = 2;
WITH Seri AS (
    SELECT ya.YayinID,
           SUM(CASE WHEN ya.Yil = @Yil THEN ya.AtifSayisi ELSE 0 END)                  AS SecilenYilAtif,
           AVG(CASE WHEN ya.Yil < @Yil THEN CONVERT(DECIMAL(12,4), ya.AtifSayisi) END) AS GecmisOrtalama,
           COUNT(CASE WHEN ya.Yil < @Yil THEN 1 END)                                   AS GecmisYilSayisi
    FROM dbo.YayinYillikAtif AS ya
    WHERE ya.Yil <= @Yil
    GROUP BY ya.YayinID
)
SELECT y.Baslik, y.YayinYili,
       s.SecilenYilAtif,
       CONVERT(DECIMAL(10,2), s.GecmisOrtalama)                    AS GecmisYillikOrtalama,
       CONVERT(DECIMAL(10,1), s.SecilenYilAtif / s.GecmisOrtalama) AS OrtalamaninKati
FROM Seri AS s
INNER JOIN dbo.Yayin AS y ON y.YayinID = s.YayinID
WHERE s.GecmisYilSayisi >= 2
  AND s.SecilenYilAtif >= 5
  AND s.SecilenYilAtif >= @Kat * s.GecmisOrtalama
ORDER BY OrtalamaninKati DESC, s.SecilenYilAtif DESC;
GO

-- ============================================================================
-- SORGU 49 - Alanların toplam içindeki payı ve kümülatif pay
-- Amaç      : Her alanın toplam yayın içindeki payını ve en büyük alandan başlayarak biriken
--             (kümülatif) payı hesaplar (Pareto analizi).
-- Teknikler : CTE, Pencere fonksiyonu (kümülatif SUM OVER), GROUP BY, VIEW
-- ============================================================================
WITH AlanSayim AS (
    SELECT o.AlanAdi, SUM(o.YayinSayisi) AS YayinSayisi
    FROM dbo.vw_AlanYilOzet AS o
    GROUP BY o.AlanID, o.AlanAdi
)
SELECT AlanAdi,
       YayinSayisi,
       CONVERT(DECIMAL(5,2), 100.0 * YayinSayisi / SUM(YayinSayisi) OVER ()) AS PayYuzde,
       CONVERT(DECIMAL(6,2),
               100.0 * SUM(YayinSayisi) OVER (ORDER BY YayinSayisi DESC, AlanAdi
                                              ROWS UNBOUNDED PRECEDING)
                     / SUM(YayinSayisi) OVER ())                             AS KumulatifPayYuzde
FROM AlanSayim
ORDER BY YayinSayisi DESC, AlanAdi;
GO

-- ============================================================================
-- SORGU 50 - Kurumların çok kriterli karşılaştırmalı sıralaması
-- Amaç      : Türkiye kurumlarını dört ölçüte (yayın sayısı, ortalama atıf, açık erişim oranı,
--             uluslararası iş birliği oranı) göre ayrı ayrı sıralar ve sıraların ortalamasıyla
--             bileşik bir başarı sırası üretir.
-- Teknikler : CTE, Pencere fonksiyonu (RANK), LEFT JOIN, GROUP BY, HAVING
-- Parametre : @MinYayin = 30  (En az yayın sayısı)
-- ============================================================================
DECLARE @MinYayin INT = 30;
WITH UluslararasiYayin AS (
    SELECT DISTINCT ky.YayinID
    FROM dbo.vw_KurumYayin AS ky
    INNER JOIN dbo.Kurum AS k ON k.KurumID = ky.KurumID
    WHERE k.UlkeKodu <> 'TR'
),
KurumOlcut AS (
    SELECT kr.KurumID, kr.KurumAdi,
           COUNT(*)                                         AS YayinSayisi,
           AVG(CONVERT(DECIMAL(12,4), y.AtifSayisi))        AS OrtalamaAtif,
           100.0 * COUNT(ae.YayinID) / COUNT(*)             AS AcikErisimOrani,
           100.0 * COUNT(ul.YayinID) / COUNT(*)             AS UluslararasiOran
    FROM dbo.vw_KurumYayin AS ky
    INNER JOIN dbo.Kurum AS kr ON kr.KurumID = ky.KurumID
    INNER JOIN dbo.Yayin AS y  ON y.YayinID = ky.YayinID
    LEFT  JOIN dbo.AcikErisimBilgisi AS ae ON ae.YayinID = y.YayinID
    LEFT  JOIN UluslararasiYayin     AS ul ON ul.YayinID = y.YayinID
    WHERE kr.UlkeKodu = 'TR'
    GROUP BY kr.KurumID, kr.KurumAdi
    HAVING COUNT(*) >= @MinYayin
),
Siralar AS (
    SELECT *,
           RANK() OVER (ORDER BY YayinSayisi DESC)      AS YayinSirasi,
           RANK() OVER (ORDER BY OrtalamaAtif DESC)     AS AtifSirasi,
           RANK() OVER (ORDER BY AcikErisimOrani DESC)  AS AcikErisimSirasi,
           RANK() OVER (ORDER BY UluslararasiOran DESC) AS UluslararasiSirasi
    FROM KurumOlcut
)
SELECT RANK() OVER (ORDER BY (YayinSirasi + AtifSirasi + AcikErisimSirasi + UluslararasiSirasi) / 4.0) AS GenelSira,
       KurumAdi,
       YayinSayisi,
       CONVERT(DECIMAL(10,2), OrtalamaAtif)    AS OrtalamaAtif,
       CONVERT(DECIMAL(5,1), AcikErisimOrani)  AS AcikErisimOrani,
       CONVERT(DECIMAL(5,1), UluslararasiOran) AS UluslararasiOran,
       YayinSirasi, AtifSirasi, AcikErisimSirasi, UluslararasiSirasi,
       CONVERT(DECIMAL(6,2), (YayinSirasi + AtifSirasi + AcikErisimSirasi + UluslararasiSirasi) / 4.0) AS OrtalamaSira
FROM Siralar
ORDER BY GenelSira, KurumAdi;
GO

-- ============================================================================
-- SORGU 51 - Alanların üç yıllık yayın eğilimi
-- Amaç      : Seçilen yıl ve önceki iki yılın yayın sayılarını alan bazında karşılaştırır; sürekli
--             artan, sürekli azalan ve dalgalı alanları etiketler.
-- Teknikler : CTE, Pencere fonksiyonu (LAG PARTITION BY), CASE WHEN, VIEW
-- Parametre : @Yil = 2025  (Yıl)
-- ============================================================================
DECLARE @Yil SMALLINT = 2025;
WITH AlanYil AS (
    SELECT o.AlanAdi, o.YayinYili, o.YayinSayisi,
           LAG(o.YayinSayisi, 1) OVER (PARTITION BY o.AlanID ORDER BY o.YayinYili) AS BirOnceki,
           LAG(o.YayinSayisi, 2) OVER (PARTITION BY o.AlanID ORDER BY o.YayinYili) AS IkiOnceki,
           LAG(o.YayinYili, 2)   OVER (PARTITION BY o.AlanID ORDER BY o.YayinYili) AS IkiOncekiYil
    FROM dbo.vw_AlanYilOzet AS o
    WHERE o.YayinYili BETWEEN @Yil - 2 AND @Yil
)
SELECT AlanAdi,
       IkiOnceki   AS IkiYilOnce,
       BirOnceki   AS BirYilOnce,
       YayinSayisi AS SecilenYil,
       CASE WHEN IkiOnceki < BirOnceki AND BirOnceki < YayinSayisi THEN N'Sürekli artış'
            WHEN IkiOnceki > BirOnceki AND BirOnceki > YayinSayisi THEN N'Sürekli azalış'
            ELSE N'Dalgalı' END AS Egilim,
       CONVERT(DECIMAL(8,1), 100.0 * (YayinSayisi - IkiOnceki) / IkiOnceki) AS IkiYillikDegisimYuzdesi
FROM AlanYil
WHERE YayinYili = @Yil
  AND IkiOncekiYil = @Yil - 2
ORDER BY IkiYillikDegisimYuzdesi DESC;
GO

-- ============================================================================
-- SORGU 52 - Kurumların h-indeksi
-- Amaç      : Bibliyometride kullanılan h-indeksini kurumlar için hesaplar: bir kurumun en az h
--             atıf almış h yayını varsa h-indeksi h'dir.
-- Teknikler : CTE, Pencere fonksiyonu (ROW_NUMBER PARTITION BY), GROUP BY, MAX, VIEW
-- Parametre : @UlkeKodu = TR  (Ülke)
-- Parametre : @Adet = 20  (Gösterilecek kayıt sayısı)
-- ============================================================================
DECLARE @UlkeKodu CHAR(2) = 'TR', @Adet INT = 20;
WITH Sirali AS (
    SELECT ky.KurumID, y.AtifSayisi,
           ROW_NUMBER() OVER (PARTITION BY ky.KurumID ORDER BY y.AtifSayisi DESC) AS Sira
    FROM dbo.vw_KurumYayin AS ky
    INNER JOIN dbo.Yayin AS y ON y.YayinID = ky.YayinID
),
HIndeks AS (
    SELECT KurumID, MAX(Sira) AS HIndeksi
    FROM Sirali
    WHERE AtifSayisi >= Sira
    GROUP BY KurumID
)
SELECT TOP (@Adet)
       p.KurumAdi, p.Sehir, h.HIndeksi, p.YayinSayisi, p.ToplamAtif, p.EnYuksekAtif
FROM HIndeks AS h
INNER JOIN dbo.vw_KurumPerformans AS p ON p.KurumID = h.KurumID
WHERE p.UlkeKodu = @UlkeKodu
ORDER BY h.HIndeksi DESC, p.ToplamAtif DESC;
GO

-- ============================================================================
-- SORGU 53 - Birden fazla kriteri sağlayan yüksek etkili yayınlar
-- Amaç      : Aynı anda dört kriteri sağlayan yayınları bulur: açık erişimli, belirli yıldan sonra
--             yayımlanmış, en az N atıf almış ve en az M yazarlı.
-- Teknikler : VIEW, WHERE (çoklu koşul), AND, ORDER BY
-- Parametre : @BasYil = 2020  (En erken yayın yılı)
-- Parametre : @MinAtif = 30  (En az atıf)
-- Parametre : @MinYazar = 3  (En az yazar sayısı)
-- ============================================================================
DECLARE @BasYil SMALLINT = 2020, @MinAtif INT = 30, @MinYazar INT = 3;
SELECT v.YayinID, v.Baslik, v.YayinYili, v.AlanAdi, v.DergiAdi,
       v.ErisimTuru, v.YazarSayisi, v.AtifSayisi
FROM dbo.vw_YayinDetay AS v
WHERE v.AcikErisimMi = 1
  AND v.YayinYili >= @BasYil
  AND v.AtifSayisi >= @MinAtif
  AND v.YazarSayisi >= @MinYazar
ORDER BY v.AtifSayisi DESC, v.YayinID;
GO
