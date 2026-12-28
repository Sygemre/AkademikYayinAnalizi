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
