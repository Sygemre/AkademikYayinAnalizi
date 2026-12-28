"""
varlik_tanimlari.py - Yönetim ekranlarında listelenen / düzenlenen varlıklar.

Yazar, Kurum, Dergi, Yayıncı ve Anahtar Kelime ekranları aynı kalıbı izlediği
için tek bir genel CRUD modülü (rotalar/varliklar.py) tarafından yönetilir.
Her varlık için burada şunlar tanımlanır:

    tablo / pk     : INSERT, UPDATE, DELETE yapılacak tablo ve birincil anahtar
    kaynak         : listeleme için kullanılan görünüm (VIEW) veya alt sorgu
    kolonlar       : listede gösterilecek kolonlar (ad, başlık, biçim)
    arama          : serbest metin aramasının yapılacağı kolonlar
    filtreler      : dinamik filtreler (hepsi parametreli sorguya dönüşür)
    alanlar        : ekleme / güncelleme formunun alanları
    iliskili       : ayrıntı sayfasında gösterilecek bağlı kayıt listeleri

Kolon ve tablo adları yalnızca bu dosyadan gelir; kullanıcı girdisi hiçbir
zaman SQL metnine eklenmez.
"""
from formlar import alan

ORCID_DESENI = r"\d{4}-\d{4}-\d{4}-\d{3}[\dXx]"
ISSN_DESENI = r"\d{4}-\d{3}[\dXx]"

VARLIKLAR = {
    # ------------------------------------------------------------------ YAZAR
    "yazarlar": {
        "baslik": "Yazarlar", "tekil": "Yazar", "ikon": "bi-people",
        "tablo": "dbo.Yazar", "pk": "YazarID", "ad_kolonu": "AdSoyad",
        "kaynak": "dbo.vw_YazarPerformans",
        "kolonlar": [
            ("AdSoyad", "Ad Soyad", "metin"), ("ORCID", "ORCID", "kod"),
            ("YayinSayisi", "Yayın", "sayi"), ("ToplamAtif", "Toplam Atıf", "sayi"),
            ("OrtalamaAtif", "Ort. Atıf", "ondalik"), ("SonYayinYili", "Son Yayın", "yil"),
        ],
        "arama": ["AdSoyad", "ORCID"],
        "filtreler": [
            {"ad": "min_yayin", "etiket": "En az yayın", "tip": "sayi",
             "kolon": "YayinSayisi", "islec": ">="},
            {"ad": "min_atif", "etiket": "En az toplam atıf", "tip": "sayi",
             "kolon": "ToplamAtif", "islec": ">="},
            {"ad": "orcid", "etiket": "ORCID durumu", "tip": "kosul",
             "secenekler": [("var", "ORCID'i olanlar"), ("yok", "ORCID'i olmayanlar")],
             "kosullar": {"var": "t.ORCID IS NOT NULL", "yok": "t.ORCID IS NULL"}},
        ],
        "varsayilan_sira": ("YayinSayisi", "desc"),
        "alanlar": [
            alan("AdSoyad", "Ad Soyad", zorunlu=True, azami=150, en_az_uzunluk=3,
                 ornek="Örn. Ayşe Yılmaz"),
            alan("ORCID", "ORCID", azami=19, desen=ORCID_DESENI,
                 desen_mesaji="ORCID biçimi geçersiz. Örnek: 0000-0002-1825-0097",
                 ornek="0000-0000-0000-0000",
                 yardim="İsteğe bağlı. Girilirse başka bir yazarda kullanılmamış olmalıdır."),
        ],
        "iliskili": [
            {"baslik": "Yayınları",
             "sql": """
SELECT y.YayinID, y.Baslik, y.YayinYili, yy.YazarSirasi,
       CASE WHEN yy.SorumluYazarMi = 1 THEN N'Evet' ELSE N'Hayır' END AS SorumluYazar,
       y.AtifSayisi
FROM dbo.YayinYazar AS yy
INNER JOIN dbo.Yayin AS y ON y.YayinID = yy.YayinID
WHERE yy.YazarID = ?
ORDER BY y.YayinTarihi DESC;""",
             "kolonlar": [("Baslik", "Başlık"), ("YayinYili", "Yıl"), ("YazarSirasi", "Sıra"),
                          ("SorumluYazar", "Sorumlu"), ("AtifSayisi", "Atıf")],
             "baglanti": ("yayinlar.detay", "YayinID", "Baslik")},
            {"baslik": "Yayın yaptığı kurumlar",
             "sql": """
SELECT k.KurumID, k.KurumAdi, u.UlkeAdi, COUNT(DISTINCT yyk.YayinID) AS YayinSayisi
FROM dbo.YayinYazarKurum AS yyk
INNER JOIN dbo.Kurum AS k ON k.KurumID = yyk.KurumID
LEFT  JOIN dbo.Ulke  AS u ON u.UlkeKodu = k.UlkeKodu
WHERE yyk.YazarID = ?
GROUP BY k.KurumID, k.KurumAdi, u.UlkeAdi
ORDER BY YayinSayisi DESC;""",
             "kolonlar": [("KurumAdi", "Kurum"), ("UlkeAdi", "Ülke"), ("YayinSayisi", "Yayın")],
             "baglanti": ("varlik.detay", "KurumID", "KurumAdi", "kurumlar")},
        ],
    },

    # ------------------------------------------------------------------ KURUM
    "kurumlar": {
        "baslik": "Kurumlar", "tekil": "Kurum", "ikon": "bi-building",
        "tablo": "dbo.Kurum", "pk": "KurumID", "ad_kolonu": "KurumAdi",
        "kaynak": "dbo.vw_KurumPerformans",
        "kolonlar": [
            ("KurumAdi", "Kurum", "metin"), ("KurumTuru", "Tür", "metin"),
            ("UlkeAdi", "Ülke", "metin"), ("Sehir", "Şehir", "metin"),
            ("YayinSayisi", "Yayın", "sayi"), ("ToplamAtif", "Toplam Atıf", "sayi"),
            ("OrtalamaAtif", "Ort. Atıf", "ondalik"), ("AcikErisimOrani", "Açık Erişim %", "ondalik"),
        ],
        "arama": ["KurumAdi", "Sehir"],
        "filtreler": [
            {"ad": "ulke", "etiket": "Ülke", "tip": "secim", "kolon": "UlkeKodu", "islec": "=",
             "secenek_sql": """
SELECT DISTINCT u.UlkeKodu, u.UlkeAdi
FROM dbo.Ulke AS u
INNER JOIN dbo.Kurum AS k ON k.UlkeKodu = u.UlkeKodu
ORDER BY u.UlkeAdi;"""},
            {"ad": "tur", "etiket": "Kurum türü", "tip": "secim", "kolon": "KurumTuru", "islec": "=",
             "secenek_sql": "SELECT TurAdi, TurAdi AS Etiket FROM dbo.KurumTuru ORDER BY 1;"},
            {"ad": "sehir", "etiket": "Şehir", "tip": "metin", "kolon": "Sehir", "islec": "LIKE"},
            {"ad": "min_yayin", "etiket": "En az yayın", "tip": "sayi",
             "kolon": "YayinSayisi", "islec": ">="},
        ],
        "varsayilan_sira": ("YayinSayisi", "desc"),
        "alanlar": [
            alan("KurumAdi", "Kurum adı", zorunlu=True, azami=200, en_az_uzunluk=2),
            alan("KurumTuruID", "Kurum türü", "secim", zorunlu=True, deger_tipi="sayi",
                 secenek_sql="SELECT KurumTuruID, TurAdi FROM dbo.KurumTuru ORDER BY TurAdi;"),
            alan("UlkeKodu", "Ülke", "secim",
                 secenek_sql="SELECT UlkeKodu, UlkeAdi FROM dbo.Ulke ORDER BY UlkeAdi;",
                 yardim="Aynı ülkede aynı adla ikinci bir kurum eklenemez."),
            alan("Sehir", "Şehir", azami=100),
            alan("Enlem", "Enlem", "ondalik", en_az=-90, en_cok=90, ornek="39.9334"),
            alan("Boylam", "Boylam", "ondalik", en_az=-180, en_cok=180, ornek="32.8597"),
            alan("WebSitesi", "Web sitesi", azami=300, ornek="https://"),
        ],
        "iliskili": [
            {"baslik": "En çok atıf alan yayınları (ilk 25)",
             "sql": """
SELECT TOP (25) y.YayinID, y.Baslik, y.YayinYili, y.AtifSayisi
FROM dbo.vw_KurumYayin AS ky
INNER JOIN dbo.Yayin AS y ON y.YayinID = ky.YayinID
WHERE ky.KurumID = ?
ORDER BY y.AtifSayisi DESC, y.YayinID;""",
             "kolonlar": [("Baslik", "Başlık"), ("YayinYili", "Yıl"), ("AtifSayisi", "Atıf")],
             "baglanti": ("yayinlar.detay", "YayinID", "Baslik")},
            {"baslik": "En çok yayını olan yazarları (ilk 25)",
             "sql": """
SELECT TOP (25) z.YazarID, z.AdSoyad, COUNT(DISTINCT yyk.YayinID) AS YayinSayisi
FROM dbo.YayinYazarKurum AS yyk
INNER JOIN dbo.Yazar AS z ON z.YazarID = yyk.YazarID
WHERE yyk.KurumID = ?
GROUP BY z.YazarID, z.AdSoyad
ORDER BY YayinSayisi DESC, z.AdSoyad;""",
             "kolonlar": [("AdSoyad", "Yazar"), ("YayinSayisi", "Yayın")],
             "baglanti": ("varlik.detay", "YazarID", "AdSoyad", "yazarlar")},
        ],
    },

    # ------------------------------------------------------------------ DERGİ
    "dergiler": {
        "baslik": "Dergiler", "tekil": "Dergi", "ikon": "bi-journal-text",
        "tablo": "dbo.Dergi", "pk": "DergiID", "ad_kolonu": "DergiAdi",
        "kaynak": "dbo.vw_DergiOzet",
        "kolonlar": [
            ("DergiAdi", "Dergi", "metin"), ("ISSN", "ISSN", "kod"),
            ("KaynakTuru", "Tür", "metin"), ("AcikErisim", "Açık Erişim", "metin"),
            ("YayinciAdi", "Yayıncı", "metin"), ("YayinSayisi", "Yayın", "sayi"),
            ("OrtalamaAtif", "Ort. Atıf", "ondalik"),
        ],
        "arama": ["DergiAdi", "ISSN"],
        "filtreler": [
            {"ad": "tur", "etiket": "Kaynak türü", "tip": "secim", "kolon": "KaynakTuru", "islec": "=",
             "secenekler": [(t, t) for t in ("Dergi", "Konferans", "Kitap Serisi", "Depo", "Diğer")]},
            {"ad": "erisim", "etiket": "Açık erişim", "tip": "secim", "kolon": "AcikErisim", "islec": "=",
             "secenekler": [("Evet", "Açık erişimli"), ("Hayır", "Açık erişimli değil")]},
            {"ad": "yayinci", "etiket": "Yayıncı", "tip": "metin", "kolon": "YayinciAdi", "islec": "LIKE"},
            {"ad": "min_yayin", "etiket": "En az yayın", "tip": "sayi",
             "kolon": "YayinSayisi", "islec": ">="},
        ],
        "varsayilan_sira": ("YayinSayisi", "desc"),
        "alanlar": [
            alan("DergiAdi", "Dergi adı", zorunlu=True, azami=300, en_az_uzunluk=2),
            alan("ISSN", "ISSN", azami=9, desen=ISSN_DESENI,
                 desen_mesaji="ISSN biçimi geçersiz. Örnek: 1234-567X", ornek="0000-0000"),
            alan("KaynakTuru", "Kaynak türü", "secim", zorunlu=True,
                 secenekler=[(t, t) for t in ("Dergi", "Konferans", "Kitap Serisi", "Depo", "Diğer")],
                 varsayilan="Dergi"),
            alan("YayinciID", "Yayıncı", "secim", deger_tipi="sayi",
                 secenek_sql="SELECT YayinciID, YayinciAdi FROM dbo.Yayinci ORDER BY YayinciAdi;"),
            alan("AcikErisimMi", "Açık erişimli dergi", "onay"),
        ],
        "iliskili": [
            {"baslik": "Bu dergideki yayınlar (ilk 50)",
             "sql": """
SELECT TOP (50) y.YayinID, y.Baslik, y.YayinYili, y.AtifSayisi
FROM dbo.Yayin AS y
WHERE y.DergiID = ?
ORDER BY y.AtifSayisi DESC, y.YayinID;""",
             "kolonlar": [("Baslik", "Başlık"), ("YayinYili", "Yıl"), ("AtifSayisi", "Atıf")],
             "baglanti": ("yayinlar.detay", "YayinID", "Baslik")},
        ],
    },

    # ---------------------------------------------------------------- YAYINCI
    "yayincilar": {
        "baslik": "Yayıncılar", "tekil": "Yayıncı", "ikon": "bi-bank",
        "tablo": "dbo.Yayinci", "pk": "YayinciID", "ad_kolonu": "YayinciAdi",
        "kaynak": """(
    SELECT yc.YayinciID, yc.YayinciAdi,
           COUNT(DISTINCT d.DergiID) AS DergiSayisi,
           COUNT(y.YayinID)          AS YayinSayisi
    FROM dbo.Yayinci AS yc
    LEFT JOIN dbo.Dergi AS d ON d.YayinciID = yc.YayinciID
    LEFT JOIN dbo.Yayin AS y ON y.DergiID = d.DergiID
    GROUP BY yc.YayinciID, yc.YayinciAdi)""",
        "kolonlar": [
            ("YayinciAdi", "Yayıncı", "metin"), ("DergiSayisi", "Dergi", "sayi"),
            ("YayinSayisi", "Yayın", "sayi"),
        ],
        "arama": ["YayinciAdi"],
        "filtreler": [
            {"ad": "min_dergi", "etiket": "En az dergi", "tip": "sayi",
             "kolon": "DergiSayisi", "islec": ">="},
            {"ad": "min_yayin", "etiket": "En az yayın", "tip": "sayi",
             "kolon": "YayinSayisi", "islec": ">="},
        ],
        "varsayilan_sira": ("YayinSayisi", "desc"),
        "alanlar": [
            alan("YayinciAdi", "Yayıncı adı", zorunlu=True, azami=200, en_az_uzunluk=2),
        ],
        "iliskili": [
            {"baslik": "Dergileri",
             "sql": """
SELECT d.DergiID, d.DergiAdi, d.ISSN, d.YayinSayisi, d.OrtalamaAtif
FROM dbo.vw_DergiOzet AS d
WHERE d.YayinciID = ?
ORDER BY d.YayinSayisi DESC, d.DergiAdi;""",
             "kolonlar": [("DergiAdi", "Dergi"), ("ISSN", "ISSN"), ("YayinSayisi", "Yayın"),
                          ("OrtalamaAtif", "Ort. Atıf")],
             "baglanti": ("varlik.detay", "DergiID", "DergiAdi", "dergiler")},
        ],
    },

    # --------------------------------------------------------- ANAHTAR KELİME
    "anahtar-kelimeler": {
        "baslik": "Anahtar Kelimeler", "tekil": "Anahtar Kelime", "ikon": "bi-tags",
        "tablo": "dbo.AnahtarKelime", "pk": "AnahtarKelimeID", "ad_kolonu": "Kelime",
        "kaynak": """(
    SELECT a.AnahtarKelimeID, a.Kelime, COUNT(yak.YayinID) AS YayinSayisi
    FROM dbo.AnahtarKelime AS a
    LEFT JOIN dbo.YayinAnahtarKelime AS yak ON yak.AnahtarKelimeID = a.AnahtarKelimeID
    GROUP BY a.AnahtarKelimeID, a.Kelime)""",
        "kolonlar": [("Kelime", "Anahtar Kelime", "metin"), ("YayinSayisi", "Yayın", "sayi")],
        "arama": ["Kelime"],
        "filtreler": [
            {"ad": "min_yayin", "etiket": "En az yayın", "tip": "sayi",
             "kolon": "YayinSayisi", "islec": ">="},
        ],
        "varsayilan_sira": ("YayinSayisi", "desc"),
        "alanlar": [
            alan("Kelime", "Anahtar kelime", zorunlu=True, azami=100, en_az_uzunluk=2),
        ],
        "iliskili": [
            {"baslik": "Bu anahtar kelimeyi içeren yayınlar (ilk 50)",
             "sql": """
SELECT TOP (50) y.YayinID, y.Baslik, y.YayinYili, y.AtifSayisi
FROM dbo.YayinAnahtarKelime AS yak
INNER JOIN dbo.Yayin AS y ON y.YayinID = yak.YayinID
WHERE yak.AnahtarKelimeID = ?
ORDER BY y.AtifSayisi DESC, y.YayinID;""",
             "kolonlar": [("Baslik", "Başlık"), ("YayinYili", "Yıl"), ("AtifSayisi", "Atıf")],
             "baglanti": ("yayinlar.detay", "YayinID", "Baslik")},
        ],
    },
}


# ---------------------------------------------------------------------------
# INSERT / UPDATE / DELETE komut üreticileri
# Tablo ve kolon adları yukarıdaki tanımlardan gelir; değerler "?" ile
# parametre olarak gönderilir.
# ---------------------------------------------------------------------------
def ekleme_sql(v: dict) -> str:
    kolonlar = [a["ad"] for a in v["alanlar"]]
    return (f"INSERT INTO {v['tablo']} ({', '.join(kolonlar)})\n"
            f"VALUES ({', '.join('?' for _ in kolonlar)});")


def guncelleme_sql(v: dict) -> str:
    atamalar = ",\n       ".join(f"{a['ad']} = ?" for a in v["alanlar"])
    return f"UPDATE {v['tablo']}\n   SET {atamalar}\n WHERE {v['pk']} = ?;"


def silme_sql(v: dict) -> str:
    return f"DELETE FROM {v['tablo']}\n WHERE {v['pk']} = ?;"
