"""
dml_belgeleri.py - Uygulamanın çalıştırdığı INSERT / UPDATE / DELETE komutlarının belgesi.

Bu liste, yönetim ekranlarının GERÇEKTEN kullandığı SQL metinlerinden üretilir
(rotalar/yayinlar.py içindeki SQL_* sabitleri ve varlik_tanimlari.py içindeki
komut üreticileri). Böylece belgelenen kod ile çalışan kod her zaman aynıdır.
"""
from rotalar import yayinlar as y
from varlik_tanimlari import VARLIKLAR, ekleme_sql, guncelleme_sql, silme_sql


def dml_belgeleri() -> list[dict]:
    """[{tur, no, ad, amac, ekran, sql}] listesi döndürür."""
    b = []

    def ekle(tur, ad, amac, ekran, sql):
        b.append({"tur": tur, "ad": ad, "amac": amac, "ekran": ekran, "sql": sql.strip()})

    # ------------------------------ INSERT ---------------------------------
    ekle("INSERT", "Yeni yayın ekleme",
         "Formdan girilen yayını ekler. Tarih, DOI, atıf gibi alanlar CHECK ve UNIQUE "
         "kısıtlarıyla denetlenir; veri kaynağı varsayılan olarak 'Manuel Giriş' olur.",
         "Yayınlar > Yeni Yayın", y.SQL_YAYIN_EKLE)
    ekle("INSERT", "Yayına birincil konu atama",
         "Yayının alan hiyerarşisindeki yerini belirleyen birincil konuyu ekler.",
         "Yayınlar > Yeni Yayın / Düzenle", y.SQL_BIRINCIL_KONU_EKLE)
    ekle("INSERT", "Yayına yazar bağlama (çoka çok)",
         "Var olan bir yazarı sıra numarası ve sorumlu yazar bilgisiyle yayına bağlar.",
         "Yayın Ayrıntısı > Yazar Ekle", y.SQL_YAZAR_BAGLA)
    ekle("INSERT", "Yazarın yayındaki kurumunu bağlama",
         "Yazarın o yayındaki kurum bağlantısını (adresini) kaydeder.",
         "Yayın Ayrıntısı > Yazar Ekle", y.SQL_YAZAR_KURUM_BAGLA)
    ekle("INSERT", "Anahtar kelime ekleme (yoksa)",
         "Girilen anahtar kelime sözlükte yoksa ekler; varsa tekrar eklemez.",
         "Yayın Ayrıntısı > Anahtar Kelime Ekle", y.SQL_KELIME_EKLE)
    ekle("INSERT", "Yayına anahtar kelime bağlama (çoka çok)",
         "Anahtar kelimeyi yayına bağlar.",
         "Yayın Ayrıntısı > Anahtar Kelime Ekle", y.SQL_KELIME_BAGLA)
    ekle("INSERT", "Açık erişim bilgisi ekleme (bire bir)",
         "Yayının açık erişim kaydını oluşturur (her yayın için en fazla bir kayıt).",
         "Yayın Ayrıntısı > Açık Erişim", y.SQL_ACIK_ERISIM_EKLE)
    ekle("INSERT", "Yıllık atıf kaydı ekleme",
         "Yayının belirli bir yılda aldığı atıf sayısını zaman serisine ekler.",
         "Yayın Ayrıntısı > Yıllık Atıf", y.SQL_YILLIK_ATIF_EKLE)
    for anahtar, v in VARLIKLAR.items():
        ekle("INSERT", f"Yeni {v['tekil'].lower()} ekleme",
             f"{v['tekil']} formundan girilen kaydı {v['tablo']} tablosuna ekler.",
             f"{v['baslik']} > Yeni {v['tekil']}", ekleme_sql(v))

    # ------------------------------ UPDATE ---------------------------------
    ekle("UPDATE", "Yayın bilgilerini güncelleme",
         "Yayının temel bilgilerini günceller. Güncelleme tarihi TR_Yayin_GuncellemeTarihi "
         "tetikleyicisi tarafından otomatik yazılır.",
         "Yayın Ayrıntısı > Düzenle", y.SQL_YAYIN_GUNCELLE)
    ekle("UPDATE", "Açık erişim bilgisini güncelleme",
         "Yayının erişim türü, bağlantısı, lisansı ve makale işlem ücretini günceller.",
         "Yayın Ayrıntısı > Açık Erişim", y.SQL_ACIK_ERISIM_GUNCELLE)
    ekle("UPDATE", "Yıllık atıf sayısını güncelleme",
         "Yayının belirli bir yıla ait atıf sayısını değiştirir.",
         "Yayın Ayrıntısı > Yıllık Atıf", y.SQL_YILLIK_ATIF_GUNCELLE)
    for anahtar, v in VARLIKLAR.items():
        ekle("UPDATE", f"{v['tekil']} bilgilerini güncelleme",
             f"Seçilen {v['tekil'].lower()} kaydının bilgilerini günceller.",
             f"{v['baslik']} > Düzenle", guncelleme_sql(v))

    # ------------------------------ DELETE ---------------------------------
    ekle("DELETE", "Yayın silme (basamaklı)",
         "Yayını siler. Yazar, kurum, konu, anahtar kelime, açık erişim ve yıllık atıf "
         "bağlantıları ON DELETE CASCADE ile birlikte silinir.",
         "Yayın Ayrıntısı > Sil", y.SQL_YAYIN_SIL)
    ekle("DELETE", "Yayından yazar bağlantısını kaldırma",
         "Yazarı yayından çıkarır (yazar kaydı silinmez; kurum bağlantıları basamaklı silinir).",
         "Yayın Ayrıntısı > Yazarlar", y.SQL_YAZAR_BAGINI_SIL)
    ekle("DELETE", "Yayından anahtar kelime bağlantısını kaldırma",
         "Anahtar kelimeyi yayından çıkarır (sözlükteki kelime silinmez).",
         "Yayın Ayrıntısı > Anahtar Kelimeler", y.SQL_KELIME_BAGINI_SIL)
    ekle("DELETE", "Birincil konuyu kaldırma",
         "Yayının birincil konusu değiştirilirken eski kaydı siler.",
         "Yayın Ayrıntısı > Düzenle", y.SQL_BIRINCIL_KONU_SIL)
    ekle("DELETE", "Açık erişim bilgisini silme",
         "Yayın 'Kapalı' olarak işaretlendiğinde açık erişim kaydını siler.",
         "Yayın Ayrıntısı > Açık Erişim", y.SQL_ACIK_ERISIM_SIL)
    ekle("DELETE", "Yıllık atıf kaydını silme",
         "Atıf sayısı 0 girildiğinde o yıla ait kaydı siler.",
         "Yayın Ayrıntısı > Yıllık Atıf", y.SQL_YILLIK_ATIF_SIL)
    for anahtar, v in VARLIKLAR.items():
        ekle("DELETE", f"{v['tekil']} silme",
             f"Seçilen {v['tekil'].lower()} kaydını siler. Başka kayıtlarca kullanılıyorsa "
             "yabancı anahtar kısıtı silmeyi engeller.",
             f"{v['baslik']} > Sil", silme_sql(v))

    for tur in ("INSERT", "UPDATE", "DELETE"):
        for i, kayit in enumerate([k for k in b if k["tur"] == tur], start=1):
            kayit["no"] = f"{tur[0]}{i:02d}"
    return b
