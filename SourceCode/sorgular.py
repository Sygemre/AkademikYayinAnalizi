"""
sorgular.py - SQL Sorgu Kataloğu

Web uygulamasındaki "SQL Sorgu Paneli"nde listelenen ve çalıştırılan TÜM
SELECT / analiz sorguları burada tanımlıdır. TumKodlar.sql dosyasının sorgu
bölümü de bu katalogdan üretilir (Scripts/tumkodlar_uret.py); yani raporda,
SQL dosyasında ve uygulamada görünen kod birebir aynıdır.

Güvenlik: Kullanıcı yalnızca bu katalogdaki sorguları çalıştırabilir, serbest
SQL yazamaz. Kullanıcıdan alınan değerler sorgu metnine EKLENMEZ; @Parametre
olarak tanımlanır ve veritabanına parametre (?) ile gönderilir.

Her sorgu:
    no        : sıra numarası
    kategori  : sorgunun ait olduğu grup
    ad        : kısa ad
    amac      : çözdüğü iş problemi
    teknikler : kullanılan SQL teknikleri
    parametreler : kullanıcıdan alınan değerler (ad, etiket, tip, sql_tipi, varsayilan)
    sql       : çalıştırılan T-SQL
"""

# --- Parametre tanımı yardımcıları -----------------------------------------
def p_sayi(ad, etiket, varsayilan, en_az=None, en_cok=None, sql_tipi="INT"):
    return {"ad": ad, "etiket": etiket, "tip": "sayi", "sql_tipi": sql_tipi,
            "varsayilan": varsayilan, "en_az": en_az, "en_cok": en_cok}


def p_metin(ad, etiket, varsayilan, uzunluk=100):
    return {"ad": ad, "etiket": etiket, "tip": "metin",
            "sql_tipi": f"NVARCHAR({uzunluk})", "varsayilan": varsayilan}


def p_secim(ad, etiket, varsayilan, secenek_sql, sql_tipi):
    """Seçenekleri veritabanından gelen açılır liste parametresi."""
    return {"ad": ad, "etiket": etiket, "tip": "secim", "sql_tipi": sql_tipi,
            "varsayilan": varsayilan, "secenek_sql": secenek_sql}


P_BAS_YIL = p_sayi("BasYil", "Başlangıç yılı", 2016, 1900, 2100, "SMALLINT")
P_BIT_YIL = p_sayi("BitYil", "Bitiş yılı", 2025, 1900, 2100, "SMALLINT")
P_YIL = p_sayi("Yil", "Yıl", 2025, 1900, 2100, "SMALLINT")
P_ADET = p_sayi("Adet", "Gösterilecek kayıt sayısı", 20, 1, 500)
P_ULKE = p_secim("UlkeKodu", "Ülke", "TR",
                 "SELECT UlkeKodu, UlkeAdi FROM dbo.Ulke ORDER BY UlkeAdi", "CHAR(2)")
P_ALAN = p_secim("AlanID", "Alan", 17,
                 "SELECT AlanID, AlanAdi FROM dbo.Alan ORDER BY AlanAdi", "SMALLINT")

K_TEMEL = "Temel Sorgular"
K_JOIN = "Birleştirme (JOIN)"
K_GRUP = "Gruplama ve Toplama"
K_ALT = "Alt Sorgular"
K_CASE = "CASE WHEN"
K_VIEW = "Görünümler (VIEW)"
K_ILERI = "İleri Düzey Analiz"

KATEGORILER = [K_TEMEL, K_JOIN, K_GRUP, K_ALT, K_CASE, K_VIEW, K_ILERI]

SORGULAR = [
    # =====================================================================
    # TEMEL SORGULAR  (WHERE, ORDER BY, DISTINCT, LIKE, BETWEEN, IN)
    # =====================================================================
    {
        "kategori": K_TEMEL,
        "ad": "Dönemin en çok atıf alan yayınları",
        "amac": "Seçilen yıl aralığında yayımlanmış ve en çok atıf almış yayınları listeler; "
                "dönemin en etkili çalışmalarını bulmak için kullanılır.",
        "teknikler": ["WHERE", "BETWEEN", "INNER JOIN", "ORDER BY", "TOP"],
        "parametreler": [P_BAS_YIL, P_BIT_YIL, P_ADET],
        "sql": """
SELECT TOP (@Adet)
       y.YayinID, y.Baslik, y.YayinYili, t.TurAdi AS YayinTuru, y.AtifSayisi
FROM dbo.Yayin AS y
INNER JOIN dbo.YayinTuru AS t ON t.YayinTuruID = y.YayinTuruID
WHERE y.YayinYili BETWEEN @BasYil AND @BitYil
ORDER BY y.AtifSayisi DESC, y.YayinTarihi DESC;
""",
    },
    {
        "kategori": K_TEMEL,
        "ad": "Başlığında anahtar kelime geçen yayınlar",
        "amac": "Başlığında aranan ifade geçen yayınları bulur (büyük/küçük harf ve Türkçe "
                "karakter farkı gözetmez). Konu taraması yapmak için kullanılır.",
        "teknikler": ["WHERE", "LIKE", "LEFT JOIN", "ORDER BY"],
        "parametreler": [p_metin("Kelime", "Aranacak ifade", "covid")],
        "sql": """
SELECT y.YayinID, y.Baslik, y.YayinYili, d.DergiAdi, y.AtifSayisi
FROM dbo.Yayin AS y
LEFT JOIN dbo.Dergi AS d ON d.DergiID = y.DergiID
WHERE y.Baslik COLLATE Latin1_General_CI_AI LIKE N'%' + @Kelime + N'%'
ORDER BY y.AtifSayisi DESC, y.YayinID;
""",
    },
    {
        "kategori": K_TEMEL,
        "ad": "Bir ülkedeki üniversiteler ve sağlık kuruluşları",
        "amac": "Seçilen ülkede yayın üreten kurumlardan türü Üniversite veya Sağlık "
                "Kuruluşu olanları şehir bilgisiyle listeler.",
        "teknikler": ["WHERE", "IN", "INNER JOIN", "ORDER BY"],
        "parametreler": [P_ULKE],
        "sql": """
SELECT k.KurumID, k.KurumAdi, t.TurAdi AS KurumTuru, k.Sehir, k.WebSitesi
FROM dbo.Kurum AS k
INNER JOIN dbo.KurumTuru AS t ON t.KurumTuruID = k.KurumTuruID
WHERE k.UlkeKodu = @UlkeKodu
  AND t.TurAdi IN (N'Üniversite', N'Sağlık Kuruluşu')
ORDER BY t.TurAdi, k.KurumAdi;
""",
    },
    {
        "kategori": K_TEMEL,
        "ad": "Yayın üreten kurumların bulunduğu şehirler",
        "amac": "Seçilen ülkede hangi şehirlerde hangi tür kurumların yayın ürettiğini "
                "tekrarsız olarak listeler (coğrafi yayılımı görmek için).",
        "teknikler": ["DISTINCT", "WHERE", "INNER JOIN", "ORDER BY"],
        "parametreler": [P_ULKE],
        "sql": """
SELECT DISTINCT k.Sehir, t.TurAdi AS KurumTuru
FROM dbo.Kurum AS k
INNER JOIN dbo.KurumTuru AS t ON t.KurumTuruID = k.KurumTuruID
WHERE k.UlkeKodu = @UlkeKodu
  AND k.Sehir IS NOT NULL
ORDER BY k.Sehir, t.TurAdi;
""",
    },
    {
        "kategori": K_TEMEL,
        "ad": "Bir yılda yayın yapılan farklı dergiler",
        "amac": "Seçilen yılda Türkiye adresli yayınların çıktığı dergileri, kaynak türü ve "
                "yayıncısıyla birlikte tekrarsız listeler.",
        "teknikler": ["DISTINCT", "WHERE", "INNER JOIN", "LEFT JOIN", "ORDER BY"],
        "parametreler": [P_YIL],
        "sql": """
SELECT DISTINCT d.DergiAdi, d.KaynakTuru, yc.YayinciAdi
FROM dbo.Yayin AS y
INNER JOIN dbo.Dergi AS d ON d.DergiID = y.DergiID
LEFT JOIN dbo.Yayinci AS yc ON yc.YayinciID = d.YayinciID
WHERE y.YayinYili = @Yil
ORDER BY d.DergiAdi;
""",
    },
    {
        "kategori": K_TEMEL,
        "ad": "İş birliği yapılan ülkeler ve bölgeleri",
        "amac": "Türkiye dışından en az bir kurumun katkı verdiği yayınlara göre, iş birliği "
                "yapılan ülkeleri bölge ve gelir grubuyla tekrarsız listeler.",
        "teknikler": ["DISTINCT", "WHERE", "INNER JOIN", "LEFT JOIN", "4 tablo JOIN"],
        "parametreler": [],
        "sql": """
SELECT DISTINCT u.UlkeAdi, b.BolgeAdi, u.GelirGrubu
FROM dbo.YayinYazarKurum AS yyk
INNER JOIN dbo.Kurum AS k ON k.KurumID = yyk.KurumID
INNER JOIN dbo.Ulke  AS u ON u.UlkeKodu = k.UlkeKodu
LEFT  JOIN dbo.Bolge AS b ON b.BolgeID = u.BolgeID
WHERE u.UlkeKodu <> 'TR'
ORDER BY b.BolgeAdi, u.UlkeAdi;
""",
    },

    # =====================================================================
    # BİRLEŞTİRME (INNER JOIN, LEFT JOIN, 3+ tablo)
    # =====================================================================
    {
        "kategori": K_JOIN,
        "ad": "Bir yayıncının dergilerinde çıkan yayınlar",
        "amac": "Adı verilen yayıncıya (ör. Elsevier) ait dergilerde yayımlanan yayınları "
                "dergi adıyla birlikte listeler.",
        "teknikler": ["INNER JOIN", "3 tablo JOIN", "LIKE", "WHERE", "ORDER BY"],
        "parametreler": [p_metin("Yayinci", "Yayıncı adı", "Elsevier")],
        "sql": """
SELECT yc.YayinciAdi, d.DergiAdi, y.Baslik, y.YayinYili, y.AtifSayisi
FROM dbo.Yayin AS y
INNER JOIN dbo.Dergi   AS d  ON d.DergiID = y.DergiID
INNER JOIN dbo.Yayinci AS yc ON yc.YayinciID = d.YayinciID
WHERE yc.YayinciAdi COLLATE Latin1_General_CI_AI LIKE N'%' + @Yayinci + N'%'
ORDER BY y.AtifSayisi DESC, y.YayinID;
""",
    },
    {
        "kategori": K_JOIN,
        "ad": "Bir kurumun yazarları ve yayınları",
        "amac": "Adı verilen kurum adresiyle yayın yapan yazarları, yayındaki sıralarını ve "
                "yayın bilgilerini beş tabloyu birleştirerek listeler.",
        "teknikler": ["INNER JOIN", "5 tablo JOIN", "LIKE", "WHERE", "ORDER BY"],
        "parametreler": [p_metin("Kurum", "Kurum adı", "Hacettepe")],
        "sql": """
SELECT k.KurumAdi, z.AdSoyad, yy.YazarSirasi, y.Baslik, y.YayinYili, y.AtifSayisi
FROM dbo.Kurum AS k
INNER JOIN dbo.YayinYazarKurum AS yyk ON yyk.KurumID = k.KurumID
INNER JOIN dbo.YayinYazar      AS yy  ON yy.YayinID = yyk.YayinID AND yy.YazarID = yyk.YazarID
INNER JOIN dbo.Yazar           AS z   ON z.YazarID = yy.YazarID
INNER JOIN dbo.Yayin           AS y   ON y.YayinID = yy.YayinID
WHERE k.KurumAdi COLLATE Latin1_General_CI_AI LIKE N'%' + @Kurum + N'%'
ORDER BY y.AtifSayisi DESC, y.YayinID, yy.YazarSirasi;
""",
    },
    {
        "kategori": K_JOIN,
        "ad": "Kapalı erişimli yayınlar",
        "amac": "Açık erişim kaydı bulunmayan (abonelik gerektiren) yayınları bulur. "
                "Açık erişime dönüştürülebilecek etkili yayınları belirlemek için kullanılır.",
        "teknikler": ["LEFT JOIN", "IS NULL", "WHERE", "BETWEEN", "ORDER BY"],
        "parametreler": [P_BAS_YIL, P_BIT_YIL],
        "sql": """
SELECT y.YayinID, y.Baslik, y.YayinYili, d.DergiAdi, y.AtifSayisi
FROM dbo.Yayin AS y
LEFT JOIN dbo.AcikErisimBilgisi AS ae ON ae.YayinID = y.YayinID
LEFT JOIN dbo.Dergi             AS d  ON d.DergiID = y.DergiID
WHERE ae.YayinID IS NULL
  AND y.YayinYili BETWEEN @BasYil AND @BitYil
ORDER BY y.AtifSayisi DESC, y.YayinID;
""",
    },
    {
        "kategori": K_JOIN,
        "ad": "Yayıncılara göre dergi ve yayın sayıları",
        "amac": "Her yayıncının kaç dergisi ve bu dergilerde kaç yayın bulunduğunu gösterir; "
                "dergisi veya yayını olmayan yayıncılar da (0 ile) listelenir.",
        "teknikler": ["LEFT JOIN", "GROUP BY", "COUNT", "DISTINCT", "ORDER BY"],
        "parametreler": [],
        "sql": """
SELECT yc.YayinciAdi,
       COUNT(DISTINCT d.DergiID) AS DergiSayisi,
       COUNT(y.YayinID)          AS YayinSayisi
FROM dbo.Yayinci AS yc
LEFT JOIN dbo.Dergi AS d ON d.YayinciID = yc.YayinciID
LEFT JOIN dbo.Yayin AS y ON y.DergiID = d.DergiID
GROUP BY yc.YayinciID, yc.YayinciAdi
ORDER BY YayinSayisi DESC, yc.YayinciAdi;
""",
    },
    {
        "kategori": K_JOIN,
        "ad": "Kurum bağlantısı girilmemiş yazarlıklar",
        "amac": "Bir yayında yazar olarak yer alıp kurum bilgisi bulunmayan kayıtları bulur "
                "(tamamlanması gereken eksik veriler).",
        "teknikler": ["LEFT JOIN", "IS NULL", "INNER JOIN", "4 tablo JOIN", "ORDER BY"],
        "parametreler": [],
        "sql": """
SELECT z.AdSoyad, yy.YazarSirasi, y.Baslik, y.YayinYili
FROM dbo.YayinYazar AS yy
INNER JOIN dbo.Yazar AS z ON z.YazarID = yy.YazarID
INNER JOIN dbo.Yayin AS y ON y.YayinID = yy.YayinID
LEFT  JOIN dbo.YayinYazarKurum AS yyk
       ON yyk.YayinID = yy.YayinID AND yyk.YazarID = yy.YazarID
WHERE yyk.KurumID IS NULL
ORDER BY y.YayinYili DESC, y.YayinID, yy.YazarSirasi;
""",
    },

    # =====================================================================
    # GRUPLAMA VE TOPLAMA (GROUP BY, HAVING, COUNT, SUM, AVG, MIN, MAX)
    # =====================================================================
    {
        "kategori": K_GRUP,
        "ad": "Yıllara göre yayın sayısı ve toplam atıf",
        "amac": "Her yıl için yayın sayısını ve bu yayınların aldığı toplam atıfı verir; "
                "yayın üretiminin zaman içindeki seyrini gösterir.",
        "teknikler": ["GROUP BY", "COUNT", "SUM", "WHERE", "BETWEEN", "ORDER BY"],
        "parametreler": [P_BAS_YIL, P_BIT_YIL],
        "sql": """
SELECT y.YayinYili,
       COUNT(*)          AS YayinSayisi,
       SUM(y.AtifSayisi) AS ToplamAtif
FROM dbo.Yayin AS y
WHERE y.YayinYili BETWEEN @BasYil AND @BitYil
GROUP BY y.YayinYili
ORDER BY y.YayinYili;
""",
    },
    {
        "kategori": K_GRUP,
        "ad": "Alanlara göre atıf istatistikleri",
        "amac": "Her bilim alanı için yayın sayısı ile atıfların toplamını, ortalamasını, en "
                "küçük ve en büyük değerini hesaplar (alanların etki karşılaştırması).",
        "teknikler": ["GROUP BY", "COUNT", "SUM", "AVG", "MIN", "MAX", "INNER JOIN", "5 tablo JOIN"],
        "parametreler": [],
        "sql": """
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
""",
    },
    {
        "kategori": K_GRUP,
        "ad": "Belirli sayının üzerinde yayını olan kurumlar",
        "amac": "Seçilen ülkede, yayın sayısı verilen eşiğin üzerinde olan kurumları toplam "
                "atıflarıyla listeler (eşik değer analizi).",
        "teknikler": ["GROUP BY", "HAVING", "COUNT", "SUM", "INNER JOIN", "VIEW"],
        "parametreler": [P_ULKE, p_sayi("MinYayin", "En az yayın sayısı", 30, 1, 10000)],
        "sql": """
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
""",
    },
    {
        "kategori": K_GRUP,
        "ad": "Ortalama atıfı yüksek dergiler",
        "amac": "En az belirli sayıda yayın içeren ve yayın başına ortalama atıfı verilen "
                "değerin üzerinde olan dergileri bulur (nitelikli dergi seçimi).",
        "teknikler": ["GROUP BY", "HAVING", "AVG", "COUNT", "MAX", "INNER JOIN"],
        "parametreler": [p_sayi("MinYayin", "En az yayın sayısı", 3, 1, 1000),
                         p_sayi("MinOrtalama", "En az ortalama atıf", 20, 0, 100000)],
        "sql": """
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
""",
    },
    {
        "kategori": K_GRUP,
        "ad": "Çok disiplinli kurumlar",
        "amac": "Birincil alanı farklı olan en az N alanda yayın üretmiş kurumları bulur; "
                "kurumların disiplin çeşitliliğini ölçer.",
        "teknikler": ["GROUP BY", "HAVING", "COUNT DISTINCT", "INNER JOIN", "6 tablo JOIN"],
        "parametreler": [p_sayi("MinAlan", "En az farklı alan sayısı", 15, 1, 26)],
        "sql": """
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
""",
    },
    {
        "kategori": K_GRUP,
        "ad": "Dil ve yayın türüne göre dağılım",
        "amac": "Yayınların dil ve tür (makale/derleme) kırılımındaki sayısını ve ortalama "
                "atıfını verir; Türkçe ve İngilizce yayınların etkisini karşılaştırır.",
        "teknikler": ["GROUP BY", "COUNT", "AVG", "INNER JOIN", "LEFT JOIN", "ORDER BY"],
        "parametreler": [],
        "sql": """
SELECT ISNULL(dl.DilAdi, N'(Belirtilmemiş)') AS Dil,
       t.TurAdi                              AS YayinTuru,
       COUNT(*)                              AS YayinSayisi,
       CONVERT(DECIMAL(10,2), AVG(CONVERT(DECIMAL(10,2), y.AtifSayisi))) AS OrtalamaAtif
FROM dbo.Yayin AS y
INNER JOIN dbo.YayinTuru AS t  ON t.YayinTuruID = y.YayinTuruID
LEFT  JOIN dbo.Dil       AS dl ON dl.DilKodu = y.DilKodu
GROUP BY dl.DilAdi, t.TurAdi
ORDER BY YayinSayisi DESC;
""",
    },

    # =====================================================================
    # ALT SORGULAR (Subquery, Correlated Subquery)
    # =====================================================================
    {
        "kategori": K_ALT,
        "ad": "Genel ortalamanın üzerinde atıf alan yayınlar",
        "amac": "Seçilen yılda yayımlanıp, tüm yayınların atıf ortalamasından daha fazla "
                "atıf almış yayınları listeler.",
        "teknikler": ["Subquery", "AVG", "WHERE", "ORDER BY"],
        "parametreler": [P_YIL],
        "sql": """
SELECT y.YayinID, y.Baslik, y.YayinYili, y.AtifSayisi,
       (SELECT CONVERT(DECIMAL(10,2), AVG(CONVERT(DECIMAL(10,2), AtifSayisi)))
          FROM dbo.Yayin) AS GenelOrtalama
FROM dbo.Yayin AS y
WHERE y.YayinYili = @Yil
  AND y.AtifSayisi > (SELECT AVG(CONVERT(DECIMAL(10,2), AtifSayisi)) FROM dbo.Yayin)
ORDER BY y.AtifSayisi DESC;
""",
    },
    {
        "kategori": K_ALT,
        "ad": "Seçilen ülkeyle ortak yapılan yayınlar",
        "amac": "Seçilen ülkedeki en az bir kurumun katkı verdiği yayınları bulur "
                "(ikili uluslararası iş birliği dökümü).",
        "teknikler": ["Subquery", "IN", "INNER JOIN", "WHERE", "ORDER BY"],
        "parametreler": [p_secim("UlkeKodu", "Ülke", "US",
                                 "SELECT UlkeKodu, UlkeAdi FROM dbo.Ulke ORDER BY UlkeAdi", "CHAR(2)")],
        "sql": """
SELECT y.YayinID, y.Baslik, y.YayinYili, y.AtifSayisi
FROM dbo.Yayin AS y
WHERE y.YayinID IN (SELECT yyk.YayinID
                    FROM dbo.YayinYazarKurum AS yyk
                    INNER JOIN dbo.Kurum AS k ON k.KurumID = yyk.KurumID
                    WHERE k.UlkeKodu = @UlkeKodu)
ORDER BY y.AtifSayisi DESC, y.YayinID;
""",
    },
    {
        "kategori": K_ALT,
        "ad": "Yazarların yayın sayısına göre dağılımı",
        "amac": "Kaç yazarın 1, 2, 3 ... yayını olduğunu gösterir. Önce yazar başına yayın "
                "sayısı hesaplanır (türetilmiş tablo), sonra bu sayılar gruplanır.",
        "teknikler": ["Subquery (FROM)", "GROUP BY", "COUNT", "ORDER BY"],
        "parametreler": [],
        "sql": """
SELECT t.YayinSayisi,
       COUNT(*) AS YazarSayisi
FROM (SELECT yy.YazarID, COUNT(*) AS YayinSayisi
      FROM dbo.YayinYazar AS yy
      GROUP BY yy.YazarID) AS t
GROUP BY t.YayinSayisi
ORDER BY t.YayinSayisi;
""",
    },
    {
        "kategori": K_ALT,
        "ad": "Seçilen yılda yayını olmayan Türkiye kurumları",
        "amac": "Veritabanında kayıtlı olup seçilen yılda hiç yayını bulunmayan Türkiye "
                "kurumlarını listeler (o yıl etkin olmayan kurumlar).",
        "teknikler": ["Subquery", "NOT IN", "INNER JOIN", "WHERE", "VIEW"],
        "parametreler": [P_YIL],
        "sql": """
SELECT k.KurumID, k.KurumAdi, k.Sehir
FROM dbo.Kurum AS k
WHERE k.UlkeKodu = 'TR'
  AND k.KurumID NOT IN (SELECT ky.KurumID
                        FROM dbo.vw_KurumYayin AS ky
                        INNER JOIN dbo.Yayin AS y ON y.YayinID = ky.YayinID
                        WHERE y.YayinYili = @Yil)
ORDER BY k.KurumAdi;
""",
    },
    {
        "kategori": K_ALT,
        "ad": "Toplam yayın içindeki payı eşiği aşan alanlar",
        "amac": "Yayın sayısı, toplam yayın sayısının verilen yüzdesinden fazla olan alanları "
                "bulur (HAVING içinde alt sorgu).",
        "teknikler": ["Subquery (HAVING)", "Subquery (SELECT)", "GROUP BY", "HAVING", "COUNT"],
        "parametreler": [p_sayi("MinPay", "En az pay (%)", 5, 0, 100, "DECIMAL(5,2)")],
        "sql": """
SELECT v.AlanAdi,
       COUNT(*) AS YayinSayisi,
       CONVERT(DECIMAL(5,2), 100.0 * COUNT(*) / (SELECT COUNT(*) FROM dbo.Yayin)) AS PayYuzde
FROM dbo.vw_YayinDetay AS v
WHERE v.AlanID IS NOT NULL
GROUP BY v.AlanID, v.AlanAdi
HAVING COUNT(*) > (SELECT COUNT(*) FROM dbo.Yayin) * @MinPay / 100.0
ORDER BY YayinSayisi DESC;
""",
    },
    {
        "kategori": K_ALT,
        "ad": "Her alanın en çok atıf alan yayını",
        "amac": "Her bilim alanında en yüksek atıfı almış yayını bulur. İç sorgu, dış "
                "sorgudaki satırın alanına bağlı olarak (ilişkili) çalışır.",
        "teknikler": ["Correlated Subquery", "MAX", "INNER JOIN", "ORDER BY"],
        "parametreler": [],
        "sql": """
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
""",
    },
    {
        "kategori": K_ALT,
        "ad": "Dergisinin ortalamasını aşan yayınlar",
        "amac": "Yayımlandığı derginin (veritabanındaki) atıf ortalamasından daha fazla atıf "
                "almış yayınları, dergi ortalamasıyla birlikte listeler.",
        "teknikler": ["Correlated Subquery", "AVG", "COUNT", "INNER JOIN", "WHERE"],
        "parametreler": [p_sayi("MinYayin", "Dergideki en az yayın sayısı", 5, 1, 1000)],
        "sql": """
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
""",
    },
    {
        "kategori": K_ALT,
        "ad": "Hem Türkçe hem İngilizce yayın çıkan dergiler",
        "amac": "Aynı dergide hem Türkçe hem de İngilizce yayını bulunan (iki dilli) dergileri "
                "EXISTS ile bulur.",
        "teknikler": ["Correlated Subquery", "EXISTS", "WHERE", "ORDER BY"],
        "parametreler": [],
        "sql": """
SELECT d.DergiID, d.DergiAdi, d.ISSN,
       (SELECT COUNT(*) FROM dbo.Yayin AS y WHERE y.DergiID = d.DergiID) AS YayinSayisi
FROM dbo.Dergi AS d
WHERE EXISTS (SELECT 1 FROM dbo.Yayin AS y WHERE y.DergiID = d.DergiID AND y.DilKodu = 'tr')
  AND EXISTS (SELECT 1 FROM dbo.Yayin AS y WHERE y.DergiID = d.DergiID AND y.DilKodu = 'en')
ORDER BY YayinSayisi DESC, d.DergiAdi;
""",
    },

    # =====================================================================
    # CASE WHEN
    # =====================================================================
    {
        "kategori": K_CASE,
        "ad": "Yayınların atıf düzeyine göre sınıflandırılması",
        "amac": "Yayınları aldıkları atıfa göre Atıfsız / Düşük / Orta / Yüksek olarak "
                "sınıflandırır ve her sınıfın sayısını ve yüzdesini verir.",
        "teknikler": ["CASE WHEN", "GROUP BY", "COUNT", "Subquery (FROM)", "Pencere fonksiyonu"],
        "parametreler": [P_BAS_YIL, P_BIT_YIL],
        "sql": """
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
""",
    },
    {
        "kategori": K_CASE,
        "ad": "Ekip büyüklüğüne göre atıf ortalaması",
        "amac": "Yayınları yazar sayısına göre Tek yazarlı / Küçük ekip / Orta ekip / Büyük "
                "ekip olarak gruplar; ekip büyüklüğü ile atıf ilişkisini inceler.",
        "teknikler": ["CASE WHEN", "GROUP BY", "AVG", "COUNT", "Subquery (FROM)"],
        "parametreler": [],
        "sql": """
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
""",
    },
    {
        "kategori": K_CASE,
        "ad": "Yıllara göre açık / kapalı erişim sayıları",
        "amac": "Her yıl için açık ve kapalı erişimli yayın sayılarını yan yana (pivot) "
                "gösterir ve açık erişim oranını hesaplar.",
        "teknikler": ["CASE WHEN", "SUM", "GROUP BY", "LEFT JOIN", "ORDER BY"],
        "parametreler": [P_BAS_YIL, P_BIT_YIL],
        "sql": """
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
""",
    },

    # =====================================================================
    # GÖRÜNÜMLER (VIEW)
    # =====================================================================
    {
        "kategori": K_VIEW,
        "ad": "Seçilen alandaki yayınların ayrıntılı listesi",
        "amac": "vw_YayinDetay görünümünü kullanarak seçilen alan ve yıl aralığındaki "
                "yayınları dergi, konu, erişim türü ve yazar sayısıyla listeler.",
        "teknikler": ["VIEW", "WHERE", "BETWEEN", "ORDER BY"],
        "parametreler": [P_ALAN, P_BAS_YIL, P_BIT_YIL],
        "sql": """
SELECT v.YayinID, v.Baslik, v.YayinYili, v.DergiAdi, v.AltAlanAdi,
       v.ErisimTuru, v.YazarSayisi, v.AtifSayisi
FROM dbo.vw_YayinDetay AS v
WHERE v.AlanID = @AlanID
  AND v.YayinYili BETWEEN @BasYil AND @BitYil
ORDER BY v.AtifSayisi DESC, v.YayinID;
""",
    },
    {
        "kategori": K_VIEW,
        "ad": "Ortalama atıfa göre en başarılı kurumlar",
        "amac": "vw_KurumPerformans görünümünden, seçilen ülkede yeterli sayıda yayını olan "
                "kurumları ortalama atıfa göre sıralar.",
        "teknikler": ["VIEW", "WHERE", "ORDER BY", "TOP"],
        "parametreler": [P_ULKE, p_sayi("MinYayin", "En az yayın sayısı", 20, 1, 10000), P_ADET],
        "sql": """
SELECT TOP (@Adet)
       p.KurumAdi, p.KurumTuru, p.Sehir, p.YayinSayisi, p.ToplamAtif,
       p.OrtalamaAtif, p.EnYuksekAtif, p.AcikErisimOrani
FROM dbo.vw_KurumPerformans AS p
WHERE p.UlkeKodu = @UlkeKodu
  AND p.YayinSayisi >= @MinYayin
ORDER BY p.OrtalamaAtif DESC;
""",
    },
    {
        "kategori": K_VIEW,
        "ad": "En üretken yazarlar",
        "amac": "vw_YazarPerformans görünümünden en çok yayını olan yazarları, atıf ve etkin "
                "olduğu yıllarla birlikte listeler.",
        "teknikler": ["VIEW", "WHERE", "ORDER BY", "TOP"],
        "parametreler": [p_sayi("MinYayin", "En az yayın sayısı", 2, 1, 1000), P_ADET],
        "sql": """
SELECT TOP (@Adet)
       z.AdSoyad, z.ORCID, z.YayinSayisi, z.ToplamAtif, z.OrtalamaAtif,
       z.IlkYayinYili, z.SonYayinYili, z.SorumluYazarlikSayisi
FROM dbo.vw_YazarPerformans AS z
WHERE z.YayinSayisi >= @MinYayin
ORDER BY z.YayinSayisi DESC, z.ToplamAtif DESC;
""",
    },
    {
        "kategori": K_VIEW,
        "ad": "En çok iş birliği yapılan ülkeler",
        "amac": "vw_UlkeIsBirligi görünümünden, Türkiye ile en çok ortak yayını bulunan "
                "ülkeleri bölge ve gelir grubu bilgisiyle sıralar.",
        "teknikler": ["VIEW", "WHERE", "ORDER BY", "TOP"],
        "parametreler": [P_ADET],
        "sql": """
SELECT TOP (@Adet)
       i.UlkeAdi, i.BolgeAdi, i.GelirGrubu, i.YayinSayisi AS OrtakYayinSayisi, i.KurumSayisi
FROM dbo.vw_UlkeIsBirligi AS i
WHERE i.UlkeKodu <> 'TR'
  AND i.YayinSayisi > 0
ORDER BY i.YayinSayisi DESC, i.UlkeAdi;
""",
    },

    # =====================================================================
    # İLERİ DÜZEY ANALİZ
    # =====================================================================
    {
        "kategori": K_ILERI,
        "ad": "Dönemin en yüksek performanslı 10 kurumu",
        "amac": "Seçilen dönemde Türkiye kurumlarını toplam atıfa göre sıralar ve ilk 10 "
                "kurumu yayın sayısı ve ortalama atıfla birlikte verir.",
        "teknikler": ["TOP 10", "GROUP BY", "SUM", "AVG", "INNER JOIN", "BETWEEN", "VIEW"],
        "parametreler": [P_BAS_YIL, P_BIT_YIL],
        "sql": """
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
""",
    },
    {
        "kategori": K_ILERI,
        "ad": "Alan ortalamasının katlarca üzerindeki yayınlar",
        "amac": "Her yayını kendi alanının atıf ortalamasıyla karşılaştırır; ortalamanın "
                "en az N katı atıf almış (alanında öne çıkan) yayınları bulur.",
        "teknikler": ["CTE", "Pencere fonksiyonu (AVG OVER PARTITION BY)", "VIEW", "WHERE"],
        "parametreler": [p_sayi("MinKat", "Alan ortalamasının en az kaç katı", 5, 1, 1000, "DECIMAL(6,2)")],
        "sql": """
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
""",
    },
    {
        "kategori": K_ILERI,
        "ad": "Hiç iş birliği yapılmamış ülkeler",
        "amac": "Ülke listesinde olup hiçbir kurumu Türkiye adresli bir yayında yer almamış "
                "ülkeleri bölgeleriyle listeler (iş birliği potansiyeli).",
        "teknikler": ["NOT EXISTS", "Correlated Subquery", "LEFT JOIN", "ORDER BY"],
        "parametreler": [],
        "sql": """
SELECT ISNULL(b.BolgeAdi, N'(Bölge tanımsız)') AS BolgeAdi, u.UlkeAdi, u.GelirGrubu
FROM dbo.Ulke AS u
LEFT JOIN dbo.Bolge AS b ON b.BolgeID = u.BolgeID
WHERE NOT EXISTS (SELECT 1
                  FROM dbo.Kurum AS k
                  INNER JOIN dbo.YayinYazarKurum AS yyk ON yyk.KurumID = k.KurumID
                  WHERE k.UlkeKodu = u.UlkeKodu)
ORDER BY BolgeAdi, u.UlkeAdi;
""",
    },
    {
        "kategori": K_ILERI,
        "ad": "Yıllık yayın sayısı değişim oranları",
        "amac": "Her yılın yayın sayısını bir önceki yılla karşılaştırır; farkı ve yüzde "
                "değişimi hesaplar (büyüme hızı analizi).",
        "teknikler": ["CTE", "Pencere fonksiyonu (LAG)", "GROUP BY", "COUNT"],
        "parametreler": [P_BAS_YIL, P_BIT_YIL],
        "sql": """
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
""",
    },
    {
        "kategori": K_ILERI,
        "ad": "Alan bazında en yüksek ve en düşük atıf değerleri",
        "amac": "Her alan için en yüksek, en düşük ve ortalama atıfı, aradaki farkı ve en çok "
                "atıf alan yayının başlığını verir.",
        "teknikler": ["GROUP BY", "MAX", "MIN", "AVG", "Correlated Subquery", "TOP 1", "VIEW"],
        "parametreler": [],
        "sql": """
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
""",
    },
    {
        "kategori": K_ILERI,
        "ad": "Her alanda en çok yayın yapan ilk 3 kurum",
        "amac": "Her bilim alanı için Türkiye kurumlarını yayın sayısına göre sıralar ve ilk "
                "üçünü verir (alan liderleri).",
        "teknikler": ["CTE", "Pencere fonksiyonu (ROW_NUMBER PARTITION BY)", "GROUP BY", "7 tablo JOIN"],
        "parametreler": [],
        "sql": """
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
""",
    },
    {
        "kategori": K_ILERI,
        "ad": "İki dönemin alan bazında karşılaştırılması",
        "amac": "İki farklı dönemi (ör. 2016-2020 ve 2021-2025) alan bazında yayın sayısı ve "
                "ortalama atıf açısından karşılaştırır, değişim yüzdesini hesaplar.",
        "teknikler": ["CASE WHEN", "SUM", "GROUP BY", "VIEW", "NULLIF"],
        "parametreler": [p_sayi("Donem1Bas", "1. dönem başlangıç", 2016, 1900, 2100, "SMALLINT"),
                         p_sayi("Donem1Bit", "1. dönem bitiş", 2020, 1900, 2100, "SMALLINT"),
                         p_sayi("Donem2Bas", "2. dönem başlangıç", 2021, 1900, 2100, "SMALLINT"),
                         p_sayi("Donem2Bit", "2. dönem bitiş", 2025, 1900, 2100, "SMALLINT")],
        "sql": """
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
""",
    },
    {
        "kategori": K_ILERI,
        "ad": "Uluslararası iş birlikli ama açık erişimli olmayan yayınlar",
        "amac": "Bir koşulu sağlayıp diğerini sağlamayan kayıtlar: yurt dışından kurum katkısı "
                "olan, ancak açık erişim kaydı bulunmayan yayınları bulur.",
        "teknikler": ["EXISTS", "NOT EXISTS", "Correlated Subquery", "INNER JOIN"],
        "parametreler": [p_sayi("MinAtif", "En az atıf sayısı", 10, 0, 100000)],
        "sql": """
SELECT y.YayinID, y.Baslik, y.YayinYili, y.AtifSayisi
FROM dbo.Yayin AS y
WHERE y.AtifSayisi >= @MinAtif
  AND EXISTS (SELECT 1
              FROM dbo.YayinYazarKurum AS yyk
              INNER JOIN dbo.Kurum AS k ON k.KurumID = yyk.KurumID
              WHERE yyk.YayinID = y.YayinID AND k.UlkeKodu <> 'TR')
  AND NOT EXISTS (SELECT 1 FROM dbo.AcikErisimBilgisi AS ae WHERE ae.YayinID = y.YayinID)
ORDER BY y.AtifSayisi DESC, y.YayinID;
""",
    },
    {
        "kategori": K_ILERI,
        "ad": "Bölgesel iş birliği performansı",
        "amac": "Dünya bölgelerini, Türkiye ile ortak yayın sayısı, iş birliği yapılan ülke "
                "sayısı, ortalama atıf ve toplam uluslararası yayın içindeki pay açısından "
                "karşılaştırır.",
        "teknikler": ["CTE", "DISTINCT", "GROUP BY", "COUNT DISTINCT", "AVG", "Subquery", "5 tablo JOIN"],
        "parametreler": [],
        "sql": """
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
""",
    },
    {
        "kategori": K_ILERI,
        "ad": "Türkiye şehirlerinin yayın performansı",
        "amac": "Şehirleri kurum sayısı, yayın sayısı, ortalama atıf ve açık erişim oranı ile "
                "karşılaştırır (yurt içi bölgesel karşılaştırma).",
        "teknikler": ["CTE", "DISTINCT", "GROUP BY", "HAVING", "LEFT JOIN", "COUNT", "AVG"],
        "parametreler": [p_sayi("MinYayin", "En az yayın sayısı", 20, 1, 100000)],
        "sql": """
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
""",
    },
    {
        "kategori": K_ILERI,
        "ad": "Ar-Ge harcaması ile iş birliği karşılaştırması",
        "amac": "İki farklı veri kaynağını birleştirir: ülkelerin Dünya Bankası'ndaki en güncel "
                "Ar-Ge harcaması (% GSYH) ile OpenAlex'ten gelen Türkiye ortak yayın sayısı ve "
                "ortalama atıfı yan yana getirir.",
        "teknikler": ["CTE", "ROW_NUMBER", "CASE WHEN", "INNER JOIN", "Farklı veri kaynakları"],
        "parametreler": [p_sayi("MinYayin", "En az ortak yayın sayısı", 10, 1, 100000)],
        "sql": """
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
""",
    },
    {
        "kategori": K_ILERI,
        "ad": "Veri kalitesi denetimi: eksik ve tekrarlanan kayıtlar",
        "amac": "Veritabanındaki eksik (DOI, dergi, konu, kurum, ORCID, ISSN) ve olası "
                "mükerrer (aynı başlık / aynı ad) kayıtların sayısını tek tabloda raporlar.",
        "teknikler": ["UNION ALL", "NOT EXISTS", "GROUP BY", "HAVING", "Subquery (FROM)", "IS NULL"],
        "parametreler": [],
        "sql": """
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
""",
    },
    {
        "kategori": K_ILERI,
        "ad": "Olası mükerrer yazar kayıtları",
        "amac": "Aynı ada sahip birden fazla yazar kaydını, kayıt numaraları ve toplam yayın "
                "sayılarıyla listeler (birleştirilmesi gerekebilecek kayıtların tespiti).",
        "teknikler": ["GROUP BY", "HAVING", "COUNT", "STRING_AGG", "LEFT JOIN"],
        "parametreler": [],
        "sql": """
SELECT z.AdSoyad,
       COUNT(DISTINCT z.YazarID) AS KayitSayisi,
       STRING_AGG(CONVERT(VARCHAR(12), z.YazarID), ', ') AS YazarIDleri,
       SUM(z.YayinSayisi)        AS ToplamYayin
FROM dbo.vw_YazarPerformans AS z
GROUP BY z.AdSoyad
HAVING COUNT(DISTINCT z.YazarID) > 1
ORDER BY KayitSayisi DESC, z.AdSoyad;
""",
    },
    {
        "kategori": K_ILERI,
        "ad": "Erişim türlerinin yüzdelik dağılımı",
        "amac": "Yayınların erişim türlerine (Elmas, Altın, Hibrit, Yeşil, Bronz, Kapalı) göre "
                "sayısını, toplam içindeki yüzdesini ve ortalama atıfını verir.",
        "teknikler": ["Pencere fonksiyonu (SUM OVER)", "GROUP BY", "LEFT JOIN", "ISNULL", "AVG"],
        "parametreler": [P_BAS_YIL, P_BIT_YIL],
        "sql": """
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
""",
    },
    {
        "kategori": K_ILERI,
        "ad": "En sık birlikte görülen alan çiftleri",
        "amac": "Aynı yayında birlikte geçen bilim alanı çiftlerini sayar; disiplinler arası "
                "çalışmaların hangi alanlar arasında yoğunlaştığını gösterir.",
        "teknikler": ["CTE", "Self JOIN", "DISTINCT", "GROUP BY", "COUNT", "TOP"],
        "parametreler": [P_ADET],
        "sql": """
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
""",
    },
    {
        "kategori": K_ILERI,
        "ad": "Geçmiş ortalamasından farklılaşan (yükselen) yayınlar",
        "amac": "Seçilen yılda aldığı atıf, önceki yıllardaki yıllık atıf ortalamasının en az "
                "N katı olan yayınları bulur (ilgisi hızla artan çalışmalar).",
        "teknikler": ["CTE", "CASE WHEN", "AVG", "SUM", "GROUP BY", "INNER JOIN", "Zaman serisi"],
        "parametreler": [P_YIL, p_sayi("Kat", "Geçmiş ortalamanın en az kaç katı", 2, 1, 100, "DECIMAL(6,2)")],
        "sql": """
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
""",
    },
    {
        "kategori": K_ILERI,
        "ad": "Alanların toplam içindeki payı ve kümülatif pay",
        "amac": "Her alanın toplam yayın içindeki payını ve en büyük alandan başlayarak "
                "biriken (kümülatif) payı hesaplar (Pareto analizi).",
        "teknikler": ["CTE", "Pencere fonksiyonu (kümülatif SUM OVER)", "GROUP BY", "VIEW"],
        "parametreler": [],
        "sql": """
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
""",
    },
    {
        "kategori": K_ILERI,
        "ad": "Kurumların çok kriterli karşılaştırmalı sıralaması",
        "amac": "Türkiye kurumlarını dört ölçüte (yayın sayısı, ortalama atıf, açık erişim "
                "oranı, uluslararası iş birliği oranı) göre ayrı ayrı sıralar ve sıraların "
                "ortalamasıyla bileşik bir başarı sırası üretir.",
        "teknikler": ["CTE", "Pencere fonksiyonu (RANK)", "LEFT JOIN", "GROUP BY", "HAVING"],
        "parametreler": [p_sayi("MinYayin", "En az yayın sayısı", 30, 1, 100000)],
        "sql": """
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
""",
    },
    {
        "kategori": K_ILERI,
        "ad": "Alanların üç yıllık yayın eğilimi",
        "amac": "Seçilen yıl ve önceki iki yılın yayın sayılarını alan bazında karşılaştırır; "
                "sürekli artan, sürekli azalan ve dalgalı alanları etiketler.",
        "teknikler": ["CTE", "Pencere fonksiyonu (LAG PARTITION BY)", "CASE WHEN", "VIEW"],
        "parametreler": [P_YIL],
        "sql": """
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
""",
    },
    {
        "kategori": K_ILERI,
        "ad": "Kurumların h-indeksi",
        "amac": "Bibliyometride kullanılan h-indeksini kurumlar için hesaplar: bir kurumun en "
                "az h atıf almış h yayını varsa h-indeksi h'dir.",
        "teknikler": ["CTE", "Pencere fonksiyonu (ROW_NUMBER PARTITION BY)", "GROUP BY", "MAX", "VIEW"],
        "parametreler": [P_ULKE, P_ADET],
        "sql": """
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
""",
    },
    {
        "kategori": K_ILERI,
        "ad": "Birden fazla kriteri sağlayan yüksek etkili yayınlar",
        "amac": "Aynı anda dört kriteri sağlayan yayınları bulur: açık erişimli, belirli yıldan "
                "sonra yayımlanmış, en az N atıf almış ve en az M yazarlı.",
        "teknikler": ["VIEW", "WHERE (çoklu koşul)", "AND", "ORDER BY"],
        "parametreler": [p_sayi("BasYil", "En erken yayın yılı", 2020, 1900, 2100, "SMALLINT"),
                         p_sayi("MinAtif", "En az atıf", 30, 0, 100000),
                         p_sayi("MinYazar", "En az yazar sayısı", 3, 1, 100)],
        "sql": """
SELECT v.YayinID, v.Baslik, v.YayinYili, v.AlanAdi, v.DergiAdi,
       v.ErisimTuru, v.YazarSayisi, v.AtifSayisi
FROM dbo.vw_YayinDetay AS v
WHERE v.AcikErisimMi = 1
  AND v.YayinYili >= @BasYil
  AND v.AtifSayisi >= @MinAtif
  AND v.YazarSayisi >= @MinYazar
ORDER BY v.AtifSayisi DESC, v.YayinID;
""",
    },
]

# Sıra numaralarını ata (1'den başlar) ve SQL metinlerini düzenle
for _i, _s in enumerate(SORGULAR, start=1):
    _s["no"] = _i
    _s["sql"] = _s["sql"].strip()


def sorgu_getir(no: int) -> dict | None:
    """Numarası verilen sorguyu döndürür."""
    return next((s for s in SORGULAR if s["no"] == no), None)


def bildirim_satiri(sorgu: dict, degerler: dict | None = None) -> str:
    """Sorgunun parametrelerini tanımlayan DECLARE satırını üretir.

    degerler verilmezse her parametre için "?" yer tutucusu konur (uygulama bu
    hâliyle çalıştırır); verilirse değerler yazılır (TumKodlar.sql için).
    """
    if not sorgu["parametreler"]:
        return ""
    parcalar = []
    for p in sorgu["parametreler"]:
        if degerler is None:
            deger = "?"
        else:
            d = degerler.get(p["ad"], p["varsayilan"])
            if p["sql_tipi"].startswith("NVARCHAR"):
                deger = "N'" + str(d).replace("'", "''") + "'"
            elif p["sql_tipi"].startswith("CHAR"):
                deger = "'" + str(d).replace("'", "''") + "'"
            else:
                deger = str(d)
        parcalar.append(f"@{p['ad']} {p['sql_tipi']} = {deger}")
    return "DECLARE " + ", ".join(parcalar) + ";"
