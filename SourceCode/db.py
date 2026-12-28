"""
db.py - Veritabanı erişim katmanı.

Uygulamadaki TÜM SQL komutları buradaki yardımcılar üzerinden ve PARAMETRELİ
olarak (?) çalıştırılır; kullanıcıdan gelen hiçbir değer SQL metnine
birleştirilmez. Her HTTP isteği için tek bir bağlantı açılır ve istek
bitince kapatılır.
"""
import re
from datetime import date, datetime
from decimal import Decimal

import pyodbc
from flask import g

import config


# ---------------------------------------------------------------------------
# Bağlantı yönetimi
# ---------------------------------------------------------------------------
def baglanti() -> pyodbc.Connection:
    """İsteğe ait bağlantıyı döndürür (yoksa açar)."""
    if "db" not in g:
        g.db = pyodbc.connect(config.baglanti_metni(), autocommit=False, timeout=10)
    return g.db


def kapat(_hata=None) -> None:
    """İstek sonunda bağlantıyı kapatır (yarım kalan işlem geri alınır)."""
    db = g.pop("db", None)
    if db is not None:
        try:
            db.rollback()
        finally:
            db.close()


# ---------------------------------------------------------------------------
# Sorgu yardımcıları
# ---------------------------------------------------------------------------
def _duzelt(deger):
    """Decimal değerleri float'a çevirir (şablon ve JSON için)."""
    return float(deger) if isinstance(deger, Decimal) else deger


def sorgula(sql: str, params=()) -> list[dict]:
    """SELECT çalıştırır; satırları sözlük listesi olarak döndürür."""
    cur = baglanti().cursor()
    cur.execute(sql, params)
    kolonlar = [k[0] for k in cur.description]
    return [dict(zip(kolonlar, map(_duzelt, satir))) for satir in cur.fetchall()]


def sorgula_tablo(sql: str, params=()) -> tuple[list[str], list[list]]:
    """SELECT çalıştırır; (kolon adları, satırlar) döndürür."""
    cur = baglanti().cursor()
    cur.execute(sql, params)
    kolonlar = [k[0] for k in cur.description]
    return kolonlar, [list(map(_duzelt, satir)) for satir in cur.fetchall()]


def tek_satir(sql: str, params=()) -> dict | None:
    satirlar = sorgula(sql, params)
    return satirlar[0] if satirlar else None


def tek_deger(sql: str, params=()):
    cur = baglanti().cursor()
    cur.execute(sql, params)
    satir = cur.fetchone()
    return _duzelt(satir[0]) if satir else None


def calistir(sql: str, params=()) -> int:
    """INSERT / UPDATE / DELETE çalıştırır (commit ETMEZ); etkilenen satır sayısını döndürür."""
    cur = baglanti().cursor()
    cur.execute(sql, params)
    return cur.rowcount


def ekle(sql: str, params=()) -> int:
    """INSERT çalıştırır ve üretilen IDENTITY değerini döndürür (commit ETMEZ)."""
    cur = baglanti().cursor()
    cur.execute("SET NOCOUNT ON;\n" + sql + "\nSELECT CONVERT(INT, SCOPE_IDENTITY());", params)
    return cur.fetchone()[0]


def onayla() -> None:
    baglanti().commit()


def geri_al() -> None:
    baglanti().rollback()


def json_degeri(deger):
    """JSON'a çevrilemeyen türleri (tarih vb.) metne dönüştürür."""
    if isinstance(deger, (datetime, date)):
        return deger.isoformat()
    if isinstance(deger, Decimal):
        return float(deger)
    return str(deger)


# ---------------------------------------------------------------------------
# Veritabanı hatalarını kullanıcıya anlaşılır Türkçe mesaja çevirme
# ---------------------------------------------------------------------------
KISIT_MESAJLARI = {
    # Tekrarlanan kayıtlar
    "UX_Yayin_DOI": "Bu DOI numarasıyla kayıtlı bir yayın zaten var.",
    "UX_Yayin_OpenAlexID": "Bu kaynak kimliğiyle (OpenAlex) kayıtlı bir yayın zaten var.",
    "UX_Yazar_ORCID": "Bu ORCID numarası başka bir yazara ait.",
    "UX_Yazar_OpenAlexID": "Bu kaynak kimliğiyle kayıtlı bir yazar zaten var.",
    "UX_Kurum_OpenAlexID": "Bu kaynak kimliğiyle kayıtlı bir kurum zaten var.",
    "UX_Dergi_ISSN": "Bu ISSN numarasıyla kayıtlı bir dergi zaten var.",
    "UX_Dergi_OpenAlexID": "Bu kaynak kimliğiyle kayıtlı bir dergi zaten var.",
    "UQ_Kurum_Ad_Ulke": "Aynı ülkede bu adla kayıtlı bir kurum zaten var.",
    "UQ_Yayinci_YayinciAdi": "Bu adla kayıtlı bir yayıncı zaten var.",
    "UQ_AnahtarKelime_Kelime": "Bu anahtar kelime zaten kayıtlı.",
    "PK_YayinYazar": "Bu yazar bu yayına zaten eklenmiş.",
    "UQ_YayinYazar_Sira": "Bu yayında aynı yazar sırasında başka bir yazar var.",
    "PK_YayinYazarKurum": "Bu kurum bağlantısı zaten kayıtlı.",
    "PK_YayinAnahtarKelime": "Bu anahtar kelime bu yayına zaten eklenmiş.",
    "PK_YayinKonu": "Bu konu bu yayına zaten eklenmiş.",
    "UX_YayinKonu_Birincil": "Bir yayının yalnızca bir birincil konusu olabilir.",
    "PK_AcikErisimBilgisi": "Bu yayının açık erişim kaydı zaten var (bire bir ilişki).",
    "PK_YayinYillikAtif": "Bu yayın için bu yıla ait atıf kaydı zaten var.",
    "UQ_Ulke_UlkeAdi": "Bu adla kayıtlı bir ülke zaten var.",
    "PK_Ulke": "Bu ülke kodu zaten kayıtlı.",
    # Değer kontrolleri (CHECK)
    "CK_Yayin_Baslik": "Yayın başlığı en az 5 karakter olmalıdır.",
    "CK_Yayin_DOI": "DOI biçimi geçersiz. Örnek: 10.1234/abcd.2024.001",
    "CK_Yayin_YayinTarihi": "Yayın tarihi 01.01.1900'den önce veya bugünden sonra olamaz.",
    "CK_Yayin_AtifSayisi": "Atıf sayısı negatif olamaz.",
    "CK_Yayin_ReferansSayisi": "Referans sayısı negatif olamaz.",
    "CK_Yazar_AdSoyad": "Yazar adı en az 3 karakter olmalıdır.",
    "CK_Yazar_ORCID": "ORCID biçimi geçersiz. Örnek: 0000-0002-1825-0097",
    "CK_Kurum_KurumAdi": "Kurum adı en az 2 karakter olmalıdır.",
    "CK_Kurum_Enlem": "Enlem -90 ile 90 arasında olmalıdır.",
    "CK_Kurum_Boylam": "Boylam -180 ile 180 arasında olmalıdır.",
    "CK_Dergi_DergiAdi": "Dergi adı en az 2 karakter olmalıdır.",
    "CK_Dergi_ISSN": "ISSN biçimi geçersiz. Örnek: 1234-567X",
    "CK_Dergi_KaynakTuru": "Kaynak türü listedeki değerlerden biri olmalıdır.",
    "CK_Yayinci_YayinciAdi": "Yayıncı adı en az 2 karakter olmalıdır.",
    "CK_AnahtarKelime_Kelime": "Anahtar kelime en az 2 karakter olmalıdır.",
    "CK_YayinYazar_Sira": "Yazar sırası 1 veya daha büyük olmalıdır.",
    "CK_YayinKonu_Skor": "Konu skoru 0 ile 1 arasında olmalıdır.",
    "CK_AcikErisim_ErisimTuru": "Erişim türü Altın, Yeşil, Hibrit, Bronz veya Elmas olmalıdır.",
    "CK_AcikErisim_Ucret": "Makale işlem ücreti negatif olamaz.",
    "CK_YillikAtif_Yil": "Yıl 1900 ile 2100 arasında olmalıdır.",
    "CK_YillikAtif_AtifSayisi": "Yıllık atıf sayısı negatif olamaz.",
    "CK_Ulke_UlkeKodu": "Ülke kodu iki büyük harften oluşmalıdır (ör. TR).",
}

# İlişkisel bütünlük (FOREIGN KEY): aynı kısıt iki yönde ihlal edilebilir.
#   silme  : bağlı kayıtları olan üst kayıt silinmek isteniyor
#   ekleme : var olmayan bir üst kayda bağlı kayıt eklenmek / güncellenmek isteniyor
YABANCI_ANAHTAR_MESAJLARI = {
    "FK_YayinYazar_Yazar": ("Bu yazarın kayıtlı yayınları olduğu için silinemez. Önce yayın bağlantılarını kaldırın.",
                            "Seçilen yazar tanımlı değil."),
    "FK_YYK_Kurum": ("Bu kurum yayınlarda kullanıldığı için silinemez.", "Seçilen kurum tanımlı değil."),
    "FK_Yayin_Dergi": ("Bu dergide kayıtlı yayınlar olduğu için silinemez.", "Seçilen dergi tanımlı değil."),
    "FK_Dergi_Yayinci": ("Bu yayıncıya bağlı dergiler olduğu için silinemez.", "Seçilen yayıncı tanımlı değil."),
    "FK_YAK_AnahtarKelime": ("Bu anahtar kelime yayınlarda kullanıldığı için silinemez.",
                             "Seçilen anahtar kelime tanımlı değil."),
    "FK_Kurum_Ulke": ("Bu ülkeye bağlı kurumlar olduğu için silinemez.", "Seçilen ülke tanımlı değil."),
    "FK_Kurum_KurumTuru": ("Bu türde kurumlar olduğu için silinemez.", "Seçilen kurum türü tanımlı değil."),
    "FK_Yayin_YayinTuru": ("Bu türde yayınlar olduğu için silinemez.", "Seçilen yayın türü tanımlı değil."),
    "FK_Yayin_Dil": ("Bu dilde yayınlar olduğu için silinemez.", "Seçilen dil tanımlı değil."),
    "FK_YayinKonu_Konu": ("Bu konu yayınlarda kullanıldığı için silinemez.", "Seçilen konu tanımlı değil."),
}

ALAN_ETIKETLERI = {
    "Baslik": "Başlık", "YayinTarihi": "Yayın tarihi", "YayinTuruID": "Yayın türü",
    "AdSoyad": "Ad soyad", "KurumAdi": "Kurum adı", "KurumTuruID": "Kurum türü",
    "DergiAdi": "Dergi adı", "YayinciAdi": "Yayıncı adı", "Kelime": "Anahtar kelime",
    "ErisimTuru": "Erişim türü", "YazarSirasi": "Yazar sırası",
}


def hata_mesaji(hata: Exception) -> str:
    """pyodbc hatasını kullanıcıya gösterilecek Türkçe mesaja çevirir."""
    metin = str(hata)

    # 1) Adı bilinen bir kısıt (PK / UNIQUE / CHECK / FK) ihlali
    for kisit in re.findall(r"""constraint ["']([\w]+)["']|index ["']([\w]+)["']""", metin):
        ad = kisit[0] or kisit[1]
        if ad in KISIT_MESAJLARI:
            return KISIT_MESAJLARI[ad]
        if ad in YABANCI_ANAHTAR_MESAJLARI:
            silme, ekleme = YABANCI_ANAHTAR_MESAJLARI[ad]
            return silme if "REFERENCE constraint" in metin else ekleme

    # 2) Zorunlu alan boş (NOT NULL) - hata 515
    eslesme = re.search(r"Cannot insert the value NULL into column '(\w+)'", metin)
    if eslesme:
        alan = ALAN_ETIKETLERI.get(eslesme.group(1), eslesme.group(1))
        return f"Zorunlu alan boş bırakılamaz: {alan}."

    # 3) Genel sınıflar
    if "(2627)" in metin or "(2601)" in metin:
        return "Bu kayıt zaten mevcut (tekrarlanan kayıt engellendi)."
    if "REFERENCE constraint" in metin:
        return "Bu kayıt başka kayıtlar tarafından kullanıldığı için silinemez."
    if "FOREIGN KEY constraint" in metin:
        return "İlişkili kayıt bulunamadı (geçersiz seçim)."
    if "CHECK constraint" in metin:
        return "Girilen değer izin verilen aralığın dışında."
    if "Conversion failed" in metin or "(241)" in metin or "(242)" in metin:
        return "Girilen değerin biçimi geçersiz (tarih veya sayı)."
    if "(8152)" in metin or "(2628)" in metin or "truncated" in metin:
        return "Girilen metin izin verilen uzunluğu aşıyor."
    if "08001" in metin or "Login failed" in metin or "(53)" in metin:
        return "Veritabanına bağlanılamadı. Sunucu ayarlarını kontrol edin."
    return "İşlem veritabanı tarafından reddedildi."
