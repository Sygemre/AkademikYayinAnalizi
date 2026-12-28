"""
rotalar/is_kurallari.py - İş kuralları ve canlı denemeleri.

    GET  /is-kurallari              kuralların listesi ve nasıl sağlandıkları
    POST /is-kurallari/<no>/dene    kuralı CANLI dener (JSON sonuç döner)

"Canlı Dene" düğmesi, kuralı çiğneyen gerçek bir SQL komutunu veritabanında
çalıştırır ve veritabanının verdiği yanıtı gösterir. Deneme her zaman bir
transaction içinde yapılır ve sonunda ROLLBACK ile geri alınır; yani gerçek
veriler hiçbir zaman değişmez.
"""
import json
import re
from datetime import date, datetime, timedelta

import pyodbc
from flask import Blueprint, Response, abort, render_template

import db

bp = Blueprint("kural", __name__, url_prefix="/is-kurallari")


def _sql_goster(sql: str, params: list) -> str:
    """Parametreli komutu, değerleri yerine yazılmış okunabilir hâle getirir (yalnızca gösterim)."""
    parcalar = sql.split("?")
    metin = parcalar[0]
    for deger, devam in zip(params, parcalar[1:]):
        if deger is None:
            yazi = "NULL"
        elif isinstance(deger, (date, datetime)):
            yazi = f"'{deger.isoformat()}'"
        elif isinstance(deger, str):
            yazi = "N'" + deger.replace("'", "''") + "'"
        else:
            yazi = str(deger)
        metin += yazi + devam
    return metin.strip()


# ---------------------------------------------------------------------------
# Denemeler: her işlev (sql, parametreler) döndürür. "engel" türündeki
# kurallarda bu komutun veritabanı tarafından REDDEDİLMESİ beklenir.
# ---------------------------------------------------------------------------
def _ornek_yayin(cur):
    return cur.execute("""
        SELECT TOP (1) y.YayinID, y.DOI, y.OpenAlexID
        FROM dbo.Yayin AS y
        WHERE y.DOI IS NOT NULL AND y.OpenAlexID IS NOT NULL
          AND EXISTS (SELECT 1 FROM dbo.YayinYazar AS yy WHERE yy.YayinID = y.YayinID)
          AND EXISTS (SELECT 1 FROM dbo.AcikErisimBilgisi AS ae WHERE ae.YayinID = y.YayinID)
          AND EXISTS (SELECT 1 FROM dbo.YayinKonu AS yk WHERE yk.YayinID = y.YayinID AND yk.BirincilMi = 1)
        ORDER BY y.AtifSayisi DESC, y.YayinID;""").fetchone()


def d_tekrar_doi(cur):
    y = _ornek_yayin(cur)
    return ("INSERT INTO dbo.Yayin (Baslik, DOI, YayinTarihi, YayinTuruID)\nVALUES (?, ?, ?, ?);",
            ["Aynı DOI ile ikinci kayıt denemesi", y.DOI, date(2024, 1, 15), 1])


def d_zorunlu_alan(cur):
    return ("INSERT INTO dbo.Yayin (Baslik, YayinTarihi, YayinTuruID)\nVALUES (?, ?, ?);",
            [None, date(2024, 1, 15), 1])


def d_negatif_atif(cur):
    y = _ornek_yayin(cur)
    return ("UPDATE dbo.Yayin\n   SET AtifSayisi = ?\n WHERE YayinID = ?;", [-5, y.YayinID])


def d_gelecek_tarih(cur):
    return ("INSERT INTO dbo.Yayin (Baslik, YayinTarihi, YayinTuruID)\nVALUES (?, ?, ?);",
            ["Gelecek tarihli yayın denemesi", date.today() + timedelta(days=30), 1])


def d_yazar_silme(cur):
    yazar_id = cur.execute("""
        SELECT TOP (1) YazarID FROM dbo.vw_YazarPerformans
        ORDER BY YayinSayisi DESC, YazarID;""").fetchval()
    return ("DELETE FROM dbo.Yazar\n WHERE YazarID = ?;", [yazar_id])


def d_tanimsiz_dergi(cur):
    return ("INSERT INTO dbo.Yayin (Baslik, YayinTarihi, YayinTuruID, DergiID)\nVALUES (?, ?, ?, ?);",
            ["Tanımsız dergi ile yayın denemesi", date(2024, 1, 15), 1, -1])


def d_yazar_iki_kez(cur):
    y = _ornek_yayin(cur)
    yazar_id = cur.execute(
        "SELECT TOP (1) YazarID FROM dbo.YayinYazar WHERE YayinID = ? ORDER BY YazarSirasi;",
        y.YayinID).fetchval()
    return ("INSERT INTO dbo.YayinYazar (YayinID, YazarID, YazarSirasi)\nVALUES (?, ?, ?);",
            [y.YayinID, yazar_id, 99])


def d_ayni_sira(cur):
    y = _ornek_yayin(cur)
    baska_yazar = cur.execute("""
        SELECT TOP (1) z.YazarID FROM dbo.Yazar AS z
        WHERE NOT EXISTS (SELECT 1 FROM dbo.YayinYazar AS yy
                          WHERE yy.YayinID = ? AND yy.YazarID = z.YazarID)
        ORDER BY z.YazarID;""", y.YayinID).fetchval()
    return ("INSERT INTO dbo.YayinYazar (YayinID, YazarID, YazarSirasi)\nVALUES (?, ?, ?);",
            [y.YayinID, baska_yazar, 1])


def d_orcid_bicimi(cur):
    return ("INSERT INTO dbo.Yazar (AdSoyad, ORCID)\nVALUES (?, ?);",
            ["Deneme Yazar", "ABCD-1234"])


def d_birincil_konu(cur):
    y = _ornek_yayin(cur)
    konu_id = cur.execute("""
        SELECT TOP (1) k.KonuID FROM dbo.Konu AS k
        WHERE NOT EXISTS (SELECT 1 FROM dbo.YayinKonu AS yk
                          WHERE yk.YayinID = ? AND yk.KonuID = k.KonuID)
        ORDER BY k.KonuID;""", y.YayinID).fetchval()
    return ("INSERT INTO dbo.YayinKonu (YayinID, KonuID, Skor, BirincilMi)\nVALUES (?, ?, ?, ?);",
            [y.YayinID, konu_id, 1, 1])


def d_bire_bir(cur):
    y = _ornek_yayin(cur)
    return ("INSERT INTO dbo.AcikErisimBilgisi (YayinID, ErisimTuru)\nVALUES (?, ?);",
            [y.YayinID, "Altın"])


def d_erisim_turu(cur):
    yayin_id = cur.execute("""
        SELECT TOP (1) y.YayinID FROM dbo.Yayin AS y
        WHERE NOT EXISTS (SELECT 1 FROM dbo.AcikErisimBilgisi AS ae WHERE ae.YayinID = y.YayinID)
        ORDER BY y.YayinID;""").fetchval()
    return ("INSERT INTO dbo.AcikErisimBilgisi (YayinID, ErisimTuru)\nVALUES (?, ?);",
            [yayin_id, "Platin"])


def d_kurum_tekrar(cur):
    k = cur.execute("""
        SELECT TOP (1) KurumAdi, KurumTuruID, UlkeKodu FROM dbo.Kurum
        WHERE UlkeKodu = 'TR' ORDER BY KurumID;""").fetchone()
    return ("INSERT INTO dbo.Kurum (KurumAdi, KurumTuruID, UlkeKodu)\nVALUES (?, ?, ?);",
            [k.KurumAdi, k.KurumTuruID, k.UlkeKodu])


def d_internet_tekrar(cur):
    y = _ornek_yayin(cur)
    return ("INSERT INTO dbo.Yayin (OpenAlexID, Baslik, YayinTarihi, YayinTuruID, VeriKaynagiID)\n"
            "VALUES (?, ?, ?, ?, ?);",
            [y.OpenAlexID, "İnternetten ikinci kez gelen kayıt denemesi", date(2024, 1, 15), 1, 1])


# --- Gözlem türündeki denemeler: komut çalışır, etkisi ölçülür, sonra geri alınır
def g_guncelleme_tarihi(cur):
    y = _ornek_yayin(cur)
    once = cur.execute("SELECT GuncellemeTarihi FROM dbo.Yayin WHERE YayinID = ?;", y.YayinID).fetchval()
    sql, params = "UPDATE dbo.Yayin\n   SET AtifSayisi = AtifSayisi + 1\n WHERE YayinID = ?;", [y.YayinID]
    cur.execute(sql, params)
    sonra = cur.execute("SELECT GuncellemeTarihi FROM dbo.Yayin WHERE YayinID = ?;", y.YayinID).fetchval()
    return sql, params, [
        f"Komuttan önce GuncellemeTarihi: {once.strftime('%d.%m.%Y %H:%M:%S') if once else 'NULL (hiç güncellenmemiş)'}",
        f"Komuttan sonra GuncellemeTarihi: {sonra.strftime('%d.%m.%Y %H:%M:%S') if sonra else 'NULL'}",
        "Komutta GuncellemeTarihi yazılmadığı hâlde TR_Yayin_GuncellemeTarihi tetikleyicisi alanı otomatik doldurdu.",
    ], sonra is not None and sonra != once


def g_basamakli_silme(cur):
    y = _ornek_yayin(cur)
    say = """
        SELECT (SELECT COUNT(*) FROM dbo.YayinYazar         WHERE YayinID = ?) +
               (SELECT COUNT(*) FROM dbo.YayinYazarKurum    WHERE YayinID = ?) +
               (SELECT COUNT(*) FROM dbo.YayinKonu          WHERE YayinID = ?) +
               (SELECT COUNT(*) FROM dbo.YayinAnahtarKelime WHERE YayinID = ?) +
               (SELECT COUNT(*) FROM dbo.YayinYillikAtif    WHERE YayinID = ?) +
               (SELECT COUNT(*) FROM dbo.AcikErisimBilgisi  WHERE YayinID = ?);"""
    once = cur.execute(say, [y.YayinID] * 6).fetchval()
    sql, params = "DELETE FROM dbo.Yayin\n WHERE YayinID = ?;", [y.YayinID]
    cur.execute(sql, params)
    sonra = cur.execute(say, [y.YayinID] * 6).fetchval()
    return sql, params, [
        f"Silmeden önce bu yayına bağlı kayıt sayısı (yazar, kurum, konu, anahtar kelime, atıf, açık erişim): {once}",
        f"Silmeden sonra bağlı kayıt sayısı: {sonra}",
        "Bağlı kayıtlar ON DELETE CASCADE ile birlikte silindi; sahipsiz (yetim) kayıt kalmadı.",
    ], once > 0 and sonra == 0


KURALLAR = [
    {"baslik": "Tekrarlanan yayın kaydı engellenir",
     "aciklama": "Aynı DOI numarasına sahip ikinci bir yayın eklenemez.",
     "mekanizma": "Filtreli UNIQUE indeks: UX_Yayin_DOI",
     "deneme": "Veritabanındaki bir yayının DOI'si ile yeni bir yayın eklenmeye çalışılır.",
     "tur": "engel", "islev": d_tekrar_doi},
    {"baslik": "Zorunlu alanlar boş bırakılamaz",
     "aciklama": "Başlık, yayın tarihi ve yayın türü olmadan yayın kaydedilemez.",
     "mekanizma": "NOT NULL kısıtı (Yayin.Baslik) + form doğrulaması",
     "deneme": "Başlığı boş (NULL) bir yayın eklenmeye çalışılır.",
     "tur": "engel", "islev": d_zorunlu_alan},
    {"baslik": "Negatif olmaması gereken değerler denetlenir",
     "aciklama": "Atıf sayısı, referans sayısı ve ücret gibi değerler sıfırdan küçük olamaz.",
     "mekanizma": "CHECK kısıtı: CK_Yayin_AtifSayisi",
     "deneme": "Bir yayının atıf sayısı -5 yapılmaya çalışılır.",
     "tur": "engel", "islev": d_negatif_atif},
    {"baslik": "Geçersiz tarih girişi engellenir",
     "aciklama": "Yayın tarihi 01.01.1900'den önce veya bugünden sonra olamaz.",
     "mekanizma": "CHECK kısıtı: CK_Yayin_YayinTarihi",
     "deneme": "Bugünden 30 gün sonrasına tarihli bir yayın eklenmeye çalışılır.",
     "tur": "engel", "islev": d_gelecek_tarih},
    {"baslik": "İlişkili kayıtların bütünlüğü korunur (silme)",
     "aciklama": "Yayını bulunan bir yazar silinemez; önce yayın bağlantıları kaldırılmalıdır.",
     "mekanizma": "FOREIGN KEY: FK_YayinYazar_Yazar",
     "deneme": "En çok yayını olan yazar silinmeye çalışılır.",
     "tur": "engel", "islev": d_yazar_silme},
    {"baslik": "İlişkili kayıtların bütünlüğü korunur (ekleme)",
     "aciklama": "Tanımlı olmayan bir dergi, tür, dil veya konu ile kayıt oluşturulamaz.",
     "mekanizma": "FOREIGN KEY: FK_Yayin_Dergi",
     "deneme": "Var olmayan bir dergi numarası (-1) ile yayın eklenmeye çalışılır.",
     "tur": "engel", "islev": d_tanimsiz_dergi},
    {"baslik": "Bir yazar aynı yayına iki kez eklenemez",
     "aciklama": "Yayın-yazar eşleşmesi tekildir (çoka çok ilişkide tekrar olmaz).",
     "mekanizma": "Bileşik PRIMARY KEY: PK_YayinYazar (YayinID, YazarID)",
     "deneme": "Bir yayının mevcut yazarı aynı yayına yeniden eklenmeye çalışılır.",
     "tur": "engel", "islev": d_yazar_iki_kez},
    {"baslik": "Bir yayında aynı yazar sırası iki kez kullanılamaz",
     "aciklama": "Her yazarın yayındaki sırası benzersizdir (iki tane 1. yazar olamaz).",
     "mekanizma": "UNIQUE kısıtı: UQ_YayinYazar_Sira (YayinID, YazarSirasi)",
     "deneme": "Bir yayına, 1. sırada ikinci bir yazar eklenmeye çalışılır.",
     "tur": "engel", "islev": d_ayni_sira},
    {"baslik": "Kimlik numaralarının biçimi denetlenir",
     "aciklama": "ORCID (0000-0000-0000-0000), ISSN (0000-0000) ve DOI (10.xxxx/yyy) "
                 "biçimine uymayan değerler kabul edilmez.",
     "mekanizma": "CHECK kısıtı: CK_Yazar_ORCID (LIKE deseni)",
     "deneme": "ORCID değeri 'ABCD-1234' olan bir yazar eklenmeye çalışılır.",
     "tur": "engel", "islev": d_orcid_bicimi},
    {"baslik": "Bir yayının yalnızca bir birincil konusu olabilir",
     "aciklama": "Yayının alanını belirleyen birincil konu tektir; ikinci bir birincil konu atanamaz.",
     "mekanizma": "Filtreli UNIQUE indeks: UX_YayinKonu_Birincil (WHERE BirincilMi = 1)",
     "deneme": "Birincil konusu olan bir yayına ikinci bir birincil konu eklenmeye çalışılır.",
     "tur": "engel", "islev": d_birincil_konu},
    {"baslik": "Bir yayının en fazla bir açık erişim kaydı olabilir (bire bir)",
     "aciklama": "Yayın ile açık erişim bilgisi arasında bire bir ilişki vardır.",
     "mekanizma": "PRIMARY KEY = FOREIGN KEY: PK_AcikErisimBilgisi (YayinID)",
     "deneme": "Açık erişim kaydı olan bir yayına ikinci bir kayıt eklenmeye çalışılır.",
     "tur": "engel", "islev": d_bire_bir},
    {"baslik": "Yalnızca tanımlı erişim türleri kullanılabilir",
     "aciklama": "Erişim türü Altın, Yeşil, Hibrit, Bronz veya Elmas olmalıdır.",
     "mekanizma": "CHECK kısıtı: CK_AcikErisim_ErisimTuru (IN listesi)",
     "deneme": "Erişim türü 'Platin' olan bir kayıt eklenmeye çalışılır.",
     "tur": "engel", "islev": d_erisim_turu},
    {"baslik": "Aynı ülkede aynı adlı iki kurum olamaz",
     "aciklama": "Kurum adı ve ülke birlikte benzersizdir.",
     "mekanizma": "UNIQUE kısıtı: UQ_Kurum_Ad_Ulke (KurumAdi, UlkeKodu)",
     "deneme": "Türkiye'de kayıtlı bir kurum aynı adla yeniden eklenmeye çalışılır.",
     "tur": "engel", "islev": d_kurum_tekrar},
    {"baslik": "İnternetten alınan veriler tekrar kontrolünden geçer",
     "aciklama": "OpenAlex'ten gelen bir yayın veritabanında zaten varsa (aynı kaynak kimliği "
                 "veya DOI) yeniden eklenmez; aktarım günlüğüne 'atlanan tekrar' olarak yazılır.",
     "mekanizma": "Filtreli UNIQUE indeks: UX_Yayin_OpenAlexID + aktarımda NOT EXISTS kontrolü",
     "deneme": "Veritabanındaki bir yayının OpenAlex kimliği ile ikinci bir kayıt eklenmeye çalışılır.",
     "tur": "engel", "islev": d_internet_tekrar,
     "ekran": ("aktarim.sayfa", "Aktarım günlüğünü gör")},
    {"baslik": "Kaynak ve güncelleme tarihleri saklanır",
     "aciklama": "Her yayının veri kaynağı ve kayıt tarihi tutulur; kayıt değiştiğinde güncelleme "
                 "tarihi otomatik yazılır.",
     "mekanizma": "DEFAULT (SYSDATETIME()) + tetikleyici: TR_Yayin_GuncellemeTarihi",
     "deneme": "Bir yayının atıf sayısı güncellenir ve güncelleme tarihinin kendiliğinden "
               "değiştiği gözlenir.",
     "tur": "gozlem", "islev": g_guncelleme_tarihi},
    {"baslik": "Yayın silindiğinde bağlı kayıtlar da silinir",
     "aciklama": "Silinen yayının yazar, kurum, konu, anahtar kelime, atıf ve açık erişim "
                 "bağlantıları veritabanında sahipsiz kalmaz.",
     "mekanizma": "FOREIGN KEY ... ON DELETE CASCADE",
     "deneme": "Bir yayın silinir; bağlı kayıt sayısı silmeden önce ve sonra sayılır.",
     "tur": "gozlem", "islev": g_basamakli_silme},
    {"baslik": "Kayıtlar kriterlere göre filtrelenebilir",
     "aciklama": "Yayınlar yıl aralığı, alan, tür, dil, erişim türü, atıf aralığı, dergi, yazar, "
                 "kurum, ülke ve şehir ölçütleriyle birlikte filtrelenebilir.",
     "mekanizma": "Parametreli dinamik WHERE (rotalar/yayinlar.py)",
     "tur": "ekran", "ekran": ("yayinlar.liste", "Filtreleme ekranına git")},
    {"baslik": "Koşulları sağlayan kayıtlar raporlanır",
     "aciklama": "Eşik değer, çoklu kriter ve ortalama üstü gibi koşulları sağlayan kayıtlar "
                 "SQL Sorgu Paneli'nden parametre verilerek raporlanır ve CSV olarak indirilir.",
     "mekanizma": "Sorgu kataloğu (sorgular.py) + CSV dışa aktarma",
     "tur": "ekran", "ekran": ("sorgu.liste", "Sorgu paneline git")},
    {"baslik": "Alan ve dönem karşılaştırmaları yapılır",
     "aciklama": "İki farklı dönem, alan bazında yayın sayısı ve ortalama atıf açısından "
                 "karşılaştırılır.",
     "mekanizma": "Dönem Karşılaştırma Raporu (CASE WHEN ile koşullu toplama)",
     "tur": "ekran", "ekran": ("rapor.donem", "Dönem raporuna git")},
]
for _i, _k in enumerate(KURALLAR, start=1):
    _k["no"] = _i


@bp.route("")
def liste():
    return render_template("is_kurallari.html", kurallar=KURALLAR)


@bp.route("/<int:no>/dene", methods=["POST"])
def dene(no):
    kural = next((k for k in KURALLAR if k["no"] == no), None)
    if not kural or kural["tur"] == "ekran":
        abort(404)

    conn = db.baglanti()
    cur = conn.cursor()
    sonuc = {"no": no, "tur": kural["tur"]}
    try:
        if kural["tur"] == "engel":
            sql, params = kural["islev"](cur)
            sonuc["sql"] = _sql_goster(sql, params)
            try:
                cur.execute(sql, params)
                sonuc.update(basarili=False, engellendi=False,
                             mesaj="Komut reddedilmedi: kural çalışmıyor!")
            except pyodbc.Error as hata:
                sonuc.update(basarili=True, engellendi=True,
                             mesaj=db.hata_mesaji(hata), teknik=_teknik_mesaj(hata))
        else:
            sql, params, gozlemler, basarili = kural["islev"](cur)
            sonuc.update(sql=_sql_goster(sql, params), basarili=basarili, engellendi=False,
                         gozlemler=gozlemler,
                         mesaj="Kural beklendiği gibi çalıştı." if basarili else "Beklenen etki gözlenmedi!")
    finally:
        conn.rollback()          # deneme HER ZAMAN geri alınır
    sonuc["geri_alindi"] = True
    return Response(json.dumps(sonuc, ensure_ascii=False), mimetype="application/json")


def _teknik_mesaj(hata: Exception) -> str:
    """SQL Server'ın özgün hata metnini sadeleştirir (sürücü öneklerini ve kodlarını atar)."""
    metin = str(hata).replace("\\'", "'")
    bas = metin.find("[SQL Server]")
    if bas >= 0:
        metin = metin[bas + len("[SQL Server]"):]
    metin = re.split(r"\s*\(\d+\)\s*\(SQL\w+\)|; \[", metin)[0]
    return metin.strip(" ')\"")[:400]
