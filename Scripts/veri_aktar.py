"""
veri_aktar.py - ADIM 3: Temizlenmiş veriyi SQL Server veritabanına aktarır.

Yöntem
------
Her tablo için satırlar tek bir JSON parametresi olarak sunucuya gönderilir ve
OPENJSON ile küme tabanlı (set-based) INSERT ... SELECT çalıştırılır. Böylece:
  * tüm değerler PARAMETRE olarak gider (SQL enjeksiyonu riski yoktur),
  * "zaten var mı?" kontrolü veritabanının kendi karşılaştırma kurallarıyla
    (Turkish_CI_AS) yapılır -> tekrarlanan kayıt eklenmez,
  * betik istenildiği kadar tekrar çalıştırılabilir (idempotent).

Aktarım tek bir transaction içinde yapılır; hata olursa tamamı geri alınır ve
VeriAktarimKaydi tablosuna "Hatalı" olarak işlenir.

Kullanım:
    python veri_aktar.py             # Data/temiz/*.csv dosyalarını aktarır
    python veri_aktar.py --sifirla   # önce tüm veriyi siler, sonra aktarır
"""
import json
import sys

import pyodbc

import ayarlar
import sozlukler
from veri_temizle import csv_oku

OPENALEX_KAYNAK_ID = 1


def baglan(otomatik_commit: bool = False) -> pyodbc.Connection:
    return pyodbc.connect(ayarlar.baglanti_metni(), autocommit=otomatik_commit)


def _json(satirlar: list[dict]) -> str:
    return json.dumps(satirlar, ensure_ascii=False)


# ---------------------------------------------------------------------------
# Aktarım SQL'leri. Her birindeki tek "?" parametresi, satırların JSON hâlidir.
# ---------------------------------------------------------------------------
SQL_BOLGE = """
INSERT INTO dbo.Bolge (BolgeAdi)
SELECT j.BolgeAdi
FROM OPENJSON(?) WITH (BolgeAdi NVARCHAR(60)) AS j
WHERE NOT EXISTS (SELECT 1 FROM dbo.Bolge AS b WHERE b.BolgeAdi = j.BolgeAdi);
"""

SQL_ULKE = """
INSERT INTO dbo.Ulke (UlkeKodu, UlkeAdi, BolgeID, GelirGrubu)
SELECT j.UlkeKodu, j.UlkeAdi, b.BolgeID, j.GelirGrubu
FROM OPENJSON(?) WITH (UlkeKodu CHAR(2), UlkeAdi NVARCHAR(80),
                       BolgeAdi NVARCHAR(60), GelirGrubu NVARCHAR(20)) AS j
LEFT JOIN dbo.Bolge AS b ON b.BolgeAdi = j.BolgeAdi
WHERE NOT EXISTS (SELECT 1 FROM dbo.Ulke AS u
                  WHERE u.UlkeKodu = j.UlkeKodu OR u.UlkeAdi = j.UlkeAdi);
"""

SQL_ULKE_ARGE = """
INSERT INTO dbo.UlkeArGeGostergesi (UlkeKodu, Yil, ArGeHarcamaOrani)
SELECT j.UlkeKodu, j.Yil, j.ArGeHarcamaOrani
FROM OPENJSON(?) WITH (UlkeKodu CHAR(2), Yil SMALLINT, ArGeHarcamaOrani DECIMAL(5,2)) AS j
WHERE EXISTS (SELECT 1 FROM dbo.Ulke AS u WHERE u.UlkeKodu = j.UlkeKodu)
  AND NOT EXISTS (SELECT 1 FROM dbo.UlkeArGeGostergesi AS g
                  WHERE g.UlkeKodu = j.UlkeKodu AND g.Yil = j.Yil);
"""

SQL_DIL = """
INSERT INTO dbo.Dil (DilKodu, DilAdi)
SELECT j.DilKodu, j.DilAdi
FROM OPENJSON(?) WITH (DilKodu CHAR(2), DilAdi NVARCHAR(40)) AS j
WHERE NOT EXISTS (SELECT 1 FROM dbo.Dil AS d
                  WHERE d.DilKodu = j.DilKodu OR d.DilAdi = j.DilAdi);
"""

SQL_ANA_ALAN = """
INSERT INTO dbo.AnaAlan (AnaAlanID, AnaAlanAdi)
SELECT j.AnaAlanID, j.AnaAlanAdi
FROM OPENJSON(?) WITH (AnaAlanID TINYINT, AnaAlanAdi NVARCHAR(60)) AS j
WHERE NOT EXISTS (SELECT 1 FROM dbo.AnaAlan AS a WHERE a.AnaAlanID = j.AnaAlanID);
"""

SQL_ALAN = """
INSERT INTO dbo.Alan (AlanID, AlanAdi, AnaAlanID)
SELECT j.AlanID, j.AlanAdi, j.AnaAlanID
FROM OPENJSON(?) WITH (AlanID SMALLINT, AlanAdi NVARCHAR(100), AnaAlanID TINYINT) AS j
WHERE NOT EXISTS (SELECT 1 FROM dbo.Alan AS a WHERE a.AlanID = j.AlanID);
"""

SQL_ALT_ALAN = """
INSERT INTO dbo.AltAlan (AltAlanID, AltAlanAdi, AlanID)
SELECT j.AltAlanID, j.AltAlanAdi, j.AlanID
FROM OPENJSON(?) WITH (AltAlanID SMALLINT, AltAlanAdi NVARCHAR(150), AlanID SMALLINT) AS j
WHERE NOT EXISTS (SELECT 1 FROM dbo.AltAlan AS a WHERE a.AltAlanID = j.AltAlanID);
"""

SQL_KONU = """
INSERT INTO dbo.Konu (KonuID, KonuAdi, AltAlanID)
SELECT j.KonuID, j.KonuAdi, j.AltAlanID
FROM OPENJSON(?) WITH (KonuID INT, KonuAdi NVARCHAR(200), AltAlanID SMALLINT) AS j
WHERE NOT EXISTS (SELECT 1 FROM dbo.Konu AS k WHERE k.KonuID = j.KonuID);
"""

# Aynı ada sahip satırlar (büyük/küçük harf farkı dâhil) teke indirilir.
SQL_YAYINCI = """
INSERT INTO dbo.Yayinci (OpenAlexID, YayinciAdi)
SELECT s.OpenAlexID, s.YayinciAdi
FROM (SELECT j.OpenAlexID, j.YayinciAdi,
             ROW_NUMBER() OVER (PARTITION BY j.YayinciAdi ORDER BY j.OpenAlexID) AS Sira
      FROM OPENJSON(?) WITH (OpenAlexID VARCHAR(20), YayinciAdi NVARCHAR(200)) AS j) AS s
WHERE s.Sira = 1
  AND NOT EXISTS (SELECT 1 FROM dbo.Yayinci AS y WHERE y.YayinciAdi = s.YayinciAdi);
"""

SQL_DERGI = """
INSERT INTO dbo.Dergi (OpenAlexID, DergiAdi, ISSN, KaynakTuru, AcikErisimMi, YayinciID)
SELECT j.OpenAlexID, j.DergiAdi, j.ISSN, j.KaynakTuru, j.AcikErisimMi, y.YayinciID
FROM OPENJSON(?) WITH (OpenAlexID VARCHAR(20), DergiAdi NVARCHAR(300), ISSN CHAR(9),
                       KaynakTuru NVARCHAR(20), AcikErisimMi BIT, YayinciAdi NVARCHAR(200)) AS j
LEFT JOIN dbo.Yayinci AS y ON y.YayinciAdi = j.YayinciAdi
WHERE NOT EXISTS (SELECT 1 FROM dbo.Dergi AS d
                  WHERE d.OpenAlexID = j.OpenAlexID OR d.ISSN = j.ISSN);
"""

SQL_KURUM_TURU = """
INSERT INTO dbo.KurumTuru (TurAdi)
SELECT DISTINCT j.KurumTuru
FROM OPENJSON(?) WITH (KurumTuru NVARCHAR(40)) AS j
WHERE j.KurumTuru IS NOT NULL
  AND NOT EXISTS (SELECT 1 FROM dbo.KurumTuru AS t WHERE t.TurAdi = j.KurumTuru);
"""

SQL_KURUM = """
INSERT INTO dbo.Kurum (OpenAlexID, KurumAdi, KurumTuruID, UlkeKodu, Sehir, Enlem, Boylam, RorID, WebSitesi)
SELECT s.OpenAlexID, s.KurumAdi, t.KurumTuruID, s.UlkeKodu, s.Sehir, s.Enlem, s.Boylam, s.RorID, s.WebSitesi
FROM (SELECT j.*,
             ROW_NUMBER() OVER (PARTITION BY j.KurumAdi, j.UlkeKodu ORDER BY j.OpenAlexID) AS Sira
      FROM OPENJSON(?) WITH (OpenAlexID VARCHAR(20), KurumAdi NVARCHAR(200), KurumTuru NVARCHAR(40),
                             UlkeKodu CHAR(2), Sehir NVARCHAR(100), Enlem DECIMAL(9,6),
                             Boylam DECIMAL(9,6), RorID VARCHAR(30), WebSitesi NVARCHAR(300)) AS j) AS s
INNER JOIN dbo.KurumTuru AS t ON t.TurAdi = s.KurumTuru
WHERE s.Sira = 1
  AND NOT EXISTS (SELECT 1 FROM dbo.Kurum AS k WHERE k.OpenAlexID = s.OpenAlexID)
  AND NOT EXISTS (SELECT 1 FROM dbo.Kurum AS k
                  WHERE k.KurumAdi = s.KurumAdi
                    AND (k.UlkeKodu = s.UlkeKodu OR (k.UlkeKodu IS NULL AND s.UlkeKodu IS NULL)));
"""

# Yazar: önce kaynak kimliği, sonra ORCID, kimliği olmayanlarda ad üzerinden
# eşleştirilir; hiçbiri yoksa yeni yazar eklenir.
SQL_YAZAR = """
INSERT INTO dbo.Yazar (OpenAlexID, AdSoyad, ORCID)
SELECT s.OpenAlexID, s.AdSoyad, s.ORCID
FROM (SELECT j.*,
             ROW_NUMBER() OVER (PARTITION BY CASE WHEN j.OpenAlexID IS NULL THEN j.AdSoyad
                                                  ELSE j.OpenAlexID END
                                ORDER BY j.Anahtar) AS Sira
      FROM OPENJSON(?) WITH (Anahtar NVARCHAR(200), OpenAlexID VARCHAR(20),
                             AdSoyad NVARCHAR(150), ORCID CHAR(19)) AS j) AS s
WHERE s.Sira = 1
  AND NOT EXISTS (SELECT 1 FROM dbo.Yazar AS y WHERE y.OpenAlexID = s.OpenAlexID)
  AND NOT EXISTS (SELECT 1 FROM dbo.Yazar AS y WHERE y.ORCID = s.ORCID)
  AND NOT (s.OpenAlexID IS NULL
           AND EXISTS (SELECT 1 FROM dbo.Yazar AS y
                       WHERE y.OpenAlexID IS NULL AND y.AdSoyad = s.AdSoyad));
"""

# Yazar anahtarı -> YazarID eşleme tablosu (ilişki tablolarını doldurmak için)
SQL_YAZAR_ESLEME = """
INSERT INTO #YazarEsleme (Anahtar, YazarID)
SELECT j.Anahtar,
       COALESCE(
         (SELECT MIN(y.YazarID) FROM dbo.Yazar AS y WHERE y.OpenAlexID = j.OpenAlexID),
         (SELECT MIN(y.YazarID) FROM dbo.Yazar AS y WHERE y.ORCID = j.ORCID),
         (SELECT MIN(y.YazarID) FROM dbo.Yazar AS y
           WHERE j.OpenAlexID IS NULL AND y.OpenAlexID IS NULL AND y.AdSoyad = j.AdSoyad))
FROM OPENJSON(?) WITH (Anahtar NVARCHAR(200), OpenAlexID VARCHAR(20),
                       AdSoyad NVARCHAR(150), ORCID CHAR(19)) AS j;
"""

SQL_KURUM_ESLEME = """
INSERT INTO #KurumEsleme (OpenAlexID, KurumID)
SELECT j.OpenAlexID,
       COALESCE(
         (SELECT MIN(k.KurumID) FROM dbo.Kurum AS k WHERE k.OpenAlexID = j.OpenAlexID),
         (SELECT MIN(k.KurumID) FROM dbo.Kurum AS k
           WHERE k.KurumAdi = j.KurumAdi
             AND (k.UlkeKodu = j.UlkeKodu OR (k.UlkeKodu IS NULL AND j.UlkeKodu IS NULL))))
FROM OPENJSON(?) WITH (OpenAlexID VARCHAR(20), KurumAdi NVARCHAR(200), UlkeKodu CHAR(2)) AS j;
"""

SQL_DERGI_ESLEME = """
INSERT INTO #DergiEsleme (OpenAlexID, DergiID)
SELECT j.OpenAlexID,
       COALESCE(
         (SELECT MIN(d.DergiID) FROM dbo.Dergi AS d WHERE d.OpenAlexID = j.OpenAlexID),
         (SELECT MIN(d.DergiID) FROM dbo.Dergi AS d WHERE d.ISSN = j.ISSN))
FROM OPENJSON(?) WITH (OpenAlexID VARCHAR(20), ISSN CHAR(9)) AS j;
"""

SQL_YAYIN_TURU = """
INSERT INTO dbo.YayinTuru (TurAdi)
SELECT DISTINCT j.YayinTuru
FROM OPENJSON(?) WITH (YayinTuru NVARCHAR(40)) AS j
WHERE j.YayinTuru IS NOT NULL
  AND NOT EXISTS (SELECT 1 FROM dbo.YayinTuru AS t WHERE t.TurAdi = j.YayinTuru);
"""

# Yayın: aynı OpenAlex kimliği veya aynı DOI zaten varsa EKLENMEZ (tekrar kontrolü).
# Yeni eklenen yayınların kimlikleri #YeniYayin tablosuna alınır.
SQL_YAYIN = """
INSERT INTO dbo.Yayin (OpenAlexID, DOI, Baslik, YayinTarihi, YayinTuruID, DilKodu, DergiID,
                       AtifSayisi, ReferansSayisi, VeriKaynagiID)
OUTPUT inserted.OpenAlexID, inserted.YayinID INTO #YeniYayin (OpenAlexID, YayinID)
SELECT j.OpenAlexID, j.DOI, j.Baslik, j.YayinTarihi, t.YayinTuruID, j.DilKodu, e.DergiID,
       j.AtifSayisi, j.ReferansSayisi, ?
FROM OPENJSON(?) WITH (OpenAlexID VARCHAR(20), DOI VARCHAR(200), Baslik NVARCHAR(500),
                       YayinTarihi DATE, YayinTuru NVARCHAR(40), DilKodu CHAR(2),
                       DergiOpenAlexID VARCHAR(20), AtifSayisi INT, ReferansSayisi INT) AS j
INNER JOIN dbo.YayinTuru AS t ON t.TurAdi = j.YayinTuru
LEFT JOIN #DergiEsleme AS e ON e.OpenAlexID = j.DergiOpenAlexID
WHERE NOT EXISTS (SELECT 1 FROM dbo.Yayin AS y
                  WHERE y.OpenAlexID = j.OpenAlexID OR y.DOI = j.DOI);
"""

SQL_ACIK_ERISIM = """
INSERT INTO dbo.AcikErisimBilgisi (YayinID, ErisimTuru, ErisimURL, Lisans, MakaleIslemUcretiUSD)
SELECT n.YayinID, j.ErisimTuru, j.ErisimURL, j.Lisans, j.MakaleIslemUcretiUSD
FROM OPENJSON(?) WITH (YayinOpenAlexID VARCHAR(20), ErisimTuru NVARCHAR(10), ErisimURL NVARCHAR(500),
                       Lisans VARCHAR(30), MakaleIslemUcretiUSD DECIMAL(10,2)) AS j
INNER JOIN #YeniYayin AS n ON n.OpenAlexID = j.YayinOpenAlexID;
"""

SQL_YAYIN_YAZAR = """
INSERT INTO dbo.YayinYazar (YayinID, YazarID, YazarSirasi, SorumluYazarMi)
SELECT n.YayinID, e.YazarID, j.YazarSirasi, j.SorumluYazarMi
FROM OPENJSON(?) WITH (YayinOpenAlexID VARCHAR(20), YazarAnahtar NVARCHAR(200),
                       YazarSirasi SMALLINT, SorumluYazarMi BIT) AS j
INNER JOIN #YeniYayin AS n ON n.OpenAlexID = j.YayinOpenAlexID
INNER JOIN #YazarEsleme AS e ON e.Anahtar = j.YazarAnahtar COLLATE Latin1_General_BIN2
WHERE e.YazarID IS NOT NULL;
"""

SQL_YAYIN_YAZAR_KURUM = """
INSERT INTO dbo.YayinYazarKurum (YayinID, YazarID, KurumID)
SELECT DISTINCT n.YayinID, e.YazarID, k.KurumID
FROM OPENJSON(?) WITH (YayinOpenAlexID VARCHAR(20), YazarAnahtar NVARCHAR(200),
                       KurumOpenAlexID VARCHAR(20)) AS j
INNER JOIN #YeniYayin AS n ON n.OpenAlexID = j.YayinOpenAlexID
INNER JOIN #YazarEsleme AS e ON e.Anahtar = j.YazarAnahtar COLLATE Latin1_General_BIN2
INNER JOIN #KurumEsleme AS k ON k.OpenAlexID = j.KurumOpenAlexID
WHERE k.KurumID IS NOT NULL
  AND EXISTS (SELECT 1 FROM dbo.YayinYazar AS yy
              WHERE yy.YayinID = n.YayinID AND yy.YazarID = e.YazarID);
"""

SQL_YAYIN_KONU = """
INSERT INTO dbo.YayinKonu (YayinID, KonuID, Skor, BirincilMi)
SELECT n.YayinID, j.KonuID, j.Skor, j.BirincilMi
FROM OPENJSON(?) WITH (YayinOpenAlexID VARCHAR(20), KonuID INT, Skor DECIMAL(5,4), BirincilMi BIT) AS j
INNER JOIN #YeniYayin AS n ON n.OpenAlexID = j.YayinOpenAlexID;
"""

SQL_ANAHTAR_KELIME = """
INSERT INTO dbo.AnahtarKelime (Kelime)
SELECT s.Kelime
FROM (SELECT j.Kelime, ROW_NUMBER() OVER (PARTITION BY j.Kelime ORDER BY j.Kelime) AS Sira
      FROM OPENJSON(?) WITH (Kelime NVARCHAR(100)) AS j) AS s
WHERE s.Sira = 1
  AND NOT EXISTS (SELECT 1 FROM dbo.AnahtarKelime AS a WHERE a.Kelime = s.Kelime);
"""

SQL_YAYIN_ANAHTAR_KELIME = """
INSERT INTO dbo.YayinAnahtarKelime (YayinID, AnahtarKelimeID, Skor)
SELECT n.YayinID, a.AnahtarKelimeID, MAX(j.Skor)
FROM OPENJSON(?) WITH (YayinOpenAlexID VARCHAR(20), Kelime NVARCHAR(100), Skor DECIMAL(5,4)) AS j
INNER JOIN #YeniYayin AS n ON n.OpenAlexID = j.YayinOpenAlexID
INNER JOIN dbo.AnahtarKelime AS a ON a.Kelime = j.Kelime
GROUP BY n.YayinID, a.AnahtarKelimeID;
"""

SQL_YILLIK_ATIF = """
INSERT INTO dbo.YayinYillikAtif (YayinID, Yil, AtifSayisi)
SELECT n.YayinID, j.Yil, j.AtifSayisi
FROM OPENJSON(?) WITH (YayinOpenAlexID VARCHAR(20), Yil SMALLINT, AtifSayisi INT) AS j
INNER JOIN #YeniYayin AS n ON n.OpenAlexID = j.YayinOpenAlexID;
"""

SQL_GECICI_TABLOLAR = """
IF OBJECT_ID('tempdb..#YeniYayin')   IS NOT NULL DROP TABLE #YeniYayin;
IF OBJECT_ID('tempdb..#YazarEsleme') IS NOT NULL DROP TABLE #YazarEsleme;
IF OBJECT_ID('tempdb..#KurumEsleme') IS NOT NULL DROP TABLE #KurumEsleme;
IF OBJECT_ID('tempdb..#DergiEsleme') IS NOT NULL DROP TABLE #DergiEsleme;
CREATE TABLE #YeniYayin   (OpenAlexID VARCHAR(20) COLLATE DATABASE_DEFAULT PRIMARY KEY, YayinID INT NOT NULL);
CREATE TABLE #YazarEsleme (Anahtar NVARCHAR(200) COLLATE Latin1_General_BIN2 PRIMARY KEY, YazarID INT NULL);
CREATE TABLE #KurumEsleme (OpenAlexID VARCHAR(20) COLLATE DATABASE_DEFAULT PRIMARY KEY, KurumID INT NULL);
CREATE TABLE #DergiEsleme (OpenAlexID VARCHAR(20) COLLATE DATABASE_DEFAULT PRIMARY KEY, DergiID INT NULL);
"""

# Silme sırası yabancı anahtar bağımlılıklarına göredir (önce çocuk tablolar).
SIFIRLAMA_SIRASI = [
    "YayinYillikAtif", "YayinAnahtarKelime", "YayinKonu", "YayinYazarKurum", "YayinYazar",
    "AcikErisimBilgisi", "Yayin", "AnahtarKelime", "Yazar", "Dergi", "Yayinci", "Kurum",
    "Konu", "AltAlan", "Alan", "AnaAlan", "UlkeArGeGostergesi", "Ulke", "Bolge",
    "VeriAktarimKaydi",
]


def sifirla(conn: pyodbc.Connection) -> None:
    """Referans listeleri dışındaki tüm veriyi siler ve sayaçları sıfırlar."""
    cur = conn.cursor()
    for tablo in SIFIRLAMA_SIRASI:
        cur.execute(f"DELETE FROM dbo.{tablo};")
        cur.execute(
            "IF EXISTS (SELECT 1 FROM sys.identity_columns WHERE object_id = OBJECT_ID(?)) "
            "DBCC CHECKIDENT (?, RESEED, 0) WITH NO_INFOMSGS;", f"dbo.{tablo}", f"dbo.{tablo}")
    conn.commit()


def _eksik_ulkeler(cur, kurumlar: list[dict]) -> list[dict]:
    """Kurumlarda geçen ama Ulke tablosunda olmayan ülke kodlarını hazırlar."""
    mevcut = {satir[0] for satir in cur.execute("SELECT UlkeKodu FROM dbo.Ulke;")}
    eksik = {k["UlkeKodu"] for k in kurumlar if k.get("UlkeKodu")} - mevcut
    return [{"UlkeKodu": kod, "UlkeAdi": sozlukler.ULKE_ADLARI.get(kod, kod),
             "BolgeAdi": None, "GelirGrubu": None} for kod in sorted(eksik)]


def aktar(conn: pyodbc.Connection, tablolar: dict, kaynak_id: int = OPENALEX_KAYNAK_ID,
          hatali_kayit: int = 0, aciklama: str | None = None) -> dict:
    """Temizlenmiş tabloları veritabanına aktarır ve aktarımı günlüğe yazar.

    Dönen sözlük: çekilen / eklenen / atlanan (tekrar) yayın sayıları.
    """
    al = lambda ad: tablolar.get(ad) or []          # noqa: E731
    cekilen = len(al("yayinlar"))
    cur = conn.cursor()

    # 1) Aktarım günlüğünü aç (ayrı commit: hata olsa da kayıt kalsın)
    cur.execute("INSERT INTO dbo.VeriAktarimKaydi (VeriKaynagiID, CekilenKayit, HataliKayit, Aciklama) "
                "VALUES (?, ?, ?, ?);", kaynak_id, cekilen, hatali_kayit, aciklama)
    aktarim_id = cur.execute("SELECT CONVERT(INT, SCOPE_IDENTITY());").fetchval()
    if aktarim_id is None:
        aktarim_id = cur.execute("SELECT MAX(AktarimID) FROM dbo.VeriAktarimKaydi;").fetchval()
    conn.commit()

    try:
        cur.execute(SQL_GECICI_TABLOLAR)

        # 2) Referans ve ana tablolar (ebeveynler önce)
        for sql, ad in [(SQL_BOLGE, "bolgeler"), (SQL_ULKE, "ulkeler"),
                        (SQL_ULKE_ARGE, "ulke_arge"), (SQL_DIL, "diller"),
                        (SQL_ANA_ALAN, "ana_alanlar"), (SQL_ALAN, "alanlar"),
                        (SQL_ALT_ALAN, "alt_alanlar"), (SQL_KONU, "konular"),
                        (SQL_YAYINCI, "yayincilar"), (SQL_DERGI, "dergiler")]:
            if al(ad):
                cur.execute(sql, _json(al(ad)))

        eksik = _eksik_ulkeler(cur, al("kurumlar"))
        if eksik:
            cur.execute(SQL_ULKE, _json(eksik))
        if al("kurumlar"):
            cur.execute(SQL_KURUM_TURU, _json(al("kurumlar")))
            cur.execute(SQL_KURUM, _json(al("kurumlar")))
            cur.execute(SQL_KURUM_ESLEME, _json(al("kurumlar")))
        if al("yazarlar"):
            cur.execute(SQL_YAZAR, _json(al("yazarlar")))
            cur.execute(SQL_YAZAR_ESLEME, _json(al("yazarlar")))
        if al("dergiler"):
            cur.execute(SQL_DERGI_ESLEME, _json(al("dergiler")))

        # 3) Yayınlar ve bağlı tablolar (yalnızca yeni eklenen yayınlar için)
        eklenen = 0
        if cekilen:
            cur.execute(SQL_YAYIN_TURU, _json(al("yayinlar")))
            cur.execute(SQL_YAYIN, kaynak_id, _json(al("yayinlar")))
            eklenen = cur.execute("SELECT COUNT(*) FROM #YeniYayin;").fetchval()
            for sql, ad in [(SQL_ACIK_ERISIM, "acik_erisim"),
                            (SQL_YAYIN_YAZAR, "yayin_yazar"),
                            (SQL_YAYIN_YAZAR_KURUM, "yayin_yazar_kurum"),
                            (SQL_YAYIN_KONU, "yayin_konu"),
                            (SQL_ANAHTAR_KELIME, "yayin_anahtar_kelime"),
                            (SQL_YAYIN_ANAHTAR_KELIME, "yayin_anahtar_kelime"),
                            (SQL_YILLIK_ATIF, "yayin_yillik_atif")]:
                if al(ad):
                    cur.execute(sql, _json(al(ad)))

        # 4) Günlüğü kapat
        cur.execute("UPDATE dbo.VeriAktarimKaydi "
                    "SET BitisZamani = SYSDATETIME(), EklenenKayit = ?, AtlananTekrar = ?, "
                    "    Durum = N'Başarılı' WHERE AktarimID = ?;",
                    eklenen, cekilen - eklenen, aktarim_id)
        conn.commit()
        return {"aktarim_id": aktarim_id, "cekilen": cekilen, "eklenen": eklenen,
                "atlanan_tekrar": cekilen - eklenen, "hatali": hatali_kayit}

    except Exception as hata:
        conn.rollback()
        cur.execute("UPDATE dbo.VeriAktarimKaydi "
                    "SET BitisZamani = SYSDATETIME(), Durum = N'Hatalı', Aciklama = ? "
                    "WHERE AktarimID = ?;", str(hata)[:500], aktarim_id)
        conn.commit()
        raise


def main():
    conn = baglan()
    if "--sifirla" in sys.argv:
        print("Mevcut veriler siliniyor...")
        sifirla(conn)

    tablolar = csv_oku()
    if not tablolar.get("yayinlar"):
        print("Data/temiz altında veri bulunamadı. Önce veri_temizle.py çalıştırın.")
        return 1

    try:
        with open(ayarlar.TEMIZ_DIR / "kalite_raporu.json", encoding="utf-8") as f:
            rapor = json.load(f)
        hatali = sum(v for k, v in rapor.items()
                     if k in ("eksik_baslik", "gecersiz_tarih", "tekrar_eden_yayin", "tekrar_eden_doi"))
    except FileNotFoundError:
        hatali = 0

    sonuc = aktar(conn, tablolar, hatali_kayit=hatali,
                  aciklama="Toplu aktarım: Data/temiz/*.csv (OpenAlex + Dünya Bankası)")
    print(f"Aktarım #{sonuc['aktarim_id']} tamamlandı: "
          f"{sonuc['cekilen']} yayın okundu, {sonuc['eklenen']} eklendi, "
          f"{sonuc['atlanan_tekrar']} tekrar olduğu için atlandı.")

    cur = conn.cursor()
    print("\nTablo satır sayıları")
    print("-" * 36)
    toplam = 0
    for tablo, adet in cur.execute(
            "SELECT t.name, SUM(p.rows) FROM sys.tables AS t "
            "JOIN sys.partitions AS p ON p.object_id = t.object_id AND p.index_id IN (0, 1) "
            "GROUP BY t.name ORDER BY t.name;"):
        print(f"{tablo:<24}{adet:>10}")
        toplam += adet
    print(f"{'TOPLAM':<24}{toplam:>10}")
    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
