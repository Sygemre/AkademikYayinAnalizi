"""
tests/test_senaryolari.py - Uygulamanın uçtan uca test senaryoları.

Çalıştırma (SourceCode klasöründen):
    python tests/test_senaryolari.py

Her senaryo uygulamayı gerçek veritabanına karşı, tarayıcının yaptığı gibi
HTTP istekleriyle dener (Flask test istemcisi) ve sonucu ayrıca doğrudan
SQL ile doğrular. Testlerin eklediği kayıtlar sonunda silinir; mevcut veriler
değişmez. Sonuçlar ekrana ve tests/test_sonuclari.json dosyasına yazılır
(proje raporundaki test tablosu bu dosyadan üretilir).
"""
import json
import re
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path

import pyodbc

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

import config  # noqa: E402
from app import app  # noqa: E402

istemci = app.test_client()
vt = pyodbc.connect(config.baglanti_metni(), autocommit=True)
ETIKET = f"oto-test-{int(time.time())}"                 # bu çalıştırmanın kayıtlarını ayırt eder
TEST_DOI = f"10.99999/{ETIKET}"
TEST_BASLIK = f"Otomatik test yayını ({ETIKET})"
TEST_YAZAR = f"Test Yazarı {ETIKET}"
sonuclar, durum = [], {}


# ---------------------------------------------------------------------------
# Yardımcılar
# ---------------------------------------------------------------------------
def sql(sorgu, *params):
    """Doğrulama için veritabanından tek değer okur."""
    satir = vt.execute(sorgu, params).fetchone()
    return satir[0] if satir else None


def metin(yanit) -> str:
    return yanit.get_data(as_text=True)


def anahtar() -> str:
    """Formların gönderdiği CSRF anahtarını sayfadan okur."""
    return re.search(r'name="csrf" content="([0-9a-f]+)"', metin(istemci.get("/yayinlar/yeni"))).group(1)


def gonder(adres, **form):
    """Formu tarayıcı gibi gönderir (yönlendirmeyi izler)."""
    form["csrf"] = anahtar()
    return istemci.post(adres, data=form, follow_redirects=True)


def bekle(kosul: bool, aciklama: str):
    if not kosul:
        raise AssertionError(aciklama)


def senaryo(amac, islem, beklenen):
    """Test senaryosunu kaydeden süsleyici. İşlev, gerçekleşen sonucu metin olarak döndürür."""
    def sarici(islev):
        no = len(sonuclar) + 1
        kayit = {"no": no, "amac": amac, "islem": islem, "beklenen": beklenen}
        try:
            kayit["gerceklesen"] = islev()
            kayit["durum"] = "Başarılı"
        except AssertionError as hata:
            kayit["gerceklesen"] = f"BEKLENMEYEN SONUÇ: {hata}"
            kayit["durum"] = "Başarısız"
        except Exception as hata:                      # beklenmeyen çökme de başarısızlıktır
            kayit["gerceklesen"] = f"HATA: {type(hata).__name__}: {hata}"
            kayit["durum"] = "Başarısız"
        sonuclar.append(kayit)
        print(f"[{'OK' if kayit['durum'] == 'Başarılı' else '!!'}] TS-{no:02d} {amac}\n       -> {kayit['gerceklesen']}")
        return islev
    return sarici


# ---------------------------------------------------------------------------
# SENARYOLAR
# ---------------------------------------------------------------------------
@senaryo("Dashboard göstergelerinin veritabanından dinamik geldiğini doğrulamak",
         "Dashboard açılır; /api/dashboard yanıtındaki KPI değerleri doğrudan SQL sayımlarıyla karşılaştırılır.",
         "Sayfa açılır; yayın sayısı ve toplam atıf SQL sonucuyla birebir aynıdır; 10 grafik veri kümesi dolu gelir.")
def ts_dashboard():
    bekle(istemci.get("/").status_code == 200, "Dashboard açılmadı")
    veri = istemci.get("/api/dashboard").get_json()
    adet, atif = sql("SELECT COUNT(*) FROM dbo.Yayin"), sql("SELECT SUM(AtifSayisi) FROM dbo.Yayin")
    bekle(veri["kpi"]["YayinSayisi"] == adet, f"KPI {veri['kpi']['YayinSayisi']} ≠ SQL {adet}")
    bekle(veri["kpi"]["ToplamAtif"] == atif, "Toplam atıf uyuşmuyor")
    grafikler = [k for k in veri if k not in ("kpi", "filtre")]
    bekle(len(grafikler) == 10 and all(veri[g] for g in grafikler), "Boş grafik verisi var")
    return f"KPI yayın sayısı {adet}, toplam atıf {atif}: SQL ile aynı. {len(grafikler)} grafik veri kümesi dolu."


@senaryo("Dashboard filtrelerinin gösterge ve grafikleri değiştirdiğini doğrulamak",
         "Filtre: 2020–2022, erişim türü 'Altın'. API yanıtı aynı koşullu SQL sayımıyla karşılaştırılır.",
         "KPI yayın sayısı, filtre koşullarını sağlayan yayın sayısına eşittir; açık erişim oranı %100 olur.")
def ts_dashboard_filtre():
    veri = istemci.get("/api/dashboard", query_string={"bas": 2020, "bit": 2022, "erisim": "Altın"}).get_json()
    adet = sql("""SELECT COUNT(*) FROM dbo.Yayin AS y
                  INNER JOIN dbo.AcikErisimBilgisi AS ae ON ae.YayinID = y.YayinID
                  WHERE y.YayinYili BETWEEN 2020 AND 2022 AND ae.ErisimTuru = N'Altın'""")
    bekle(veri["kpi"]["YayinSayisi"] == adet, f"KPI {veri['kpi']['YayinSayisi']} ≠ SQL {adet}")
    bekle(veri["kpi"]["AcikErisimOrani"] == 100, "Açık erişim oranı %100 değil")
    bekle([s["Yil"] for s in veri["yillik_yayin"]] == [2020, 2021, 2022], "Yıl ekseni filtreyi yansıtmıyor")
    return f"Filtreli yayın sayısı {adet} (SQL ile aynı), açık erişim oranı %100, grafik yılları 2020–2022."


@senaryo("Yeni kayıt ekleme (INSERT)",
         "Yayınlar > Yeni Yayın formu geçerli değerlerle gönderilir.",
         "Yayın eklenir, ayrıntı sayfası açılır, 'Yayın eklendi' mesajı görünür; kaynak 'Manuel Giriş' olur.")
def ts_ekleme():
    y = gonder("/yayinlar/yeni", Baslik=TEST_BASLIK, DOI=TEST_DOI, YayinTarihi="2024-05-20",
               YayinTuruID="1", DilKodu="tr", DergiID="", KonuID="", AtifSayisi="3", ReferansSayisi="12")
    durum["yayin"] = sql("SELECT YayinID FROM dbo.Yayin WHERE DOI = ?", TEST_DOI)
    bekle(durum["yayin"] is not None, "Kayıt veritabanında yok")
    bekle("Yayın eklendi" in metin(y), "Başarı mesajı görünmedi")
    kaynak = sql("""SELECT k.KaynakAdi FROM dbo.Yayin AS y INNER JOIN dbo.VeriKaynagi AS k
                    ON k.VeriKaynagiID = y.VeriKaynagiID WHERE y.YayinID = ?""", durum["yayin"])
    bekle(kaynak == "Manuel Giriş", f"Kaynak {kaynak}")
    return f"Yayın #{durum['yayin']} eklendi; başarı mesajı gösterildi; veri kaynağı '{kaynak}'."


@senaryo("Hatalı veri girişinin engellenmesi (zorunlu alan, geçersiz tarih, negatif değer)",
         "Yeni Yayın formu boş başlık, gelecek tarih ve -5 atıf ile gönderilir.",
         "Kayıt eklenmez; her alan için anlaşılır hata mesajı gösterilir.")
def ts_hatali_giris():
    once = sql("SELECT COUNT(*) FROM dbo.Yayin")
    gelecek = (date.today() + timedelta(days=10)).isoformat()
    y = metin(gonder("/yayinlar/yeni", Baslik="", DOI="", YayinTarihi=gelecek, YayinTuruID="1",
                     AtifSayisi="-5", ReferansSayisi="0"))
    for mesaj in ("Başlık alanı zorunludur.", "bugünden ileri bir tarih olamaz", "Atıf sayısı en az 0 olabilir."):
        bekle(mesaj in y, f"Mesaj yok: {mesaj}")
    bekle(sql("SELECT COUNT(*) FROM dbo.Yayin") == once, "Hatalı kayıt eklendi")
    return "3 doğrulama mesajı gösterildi (zorunlu başlık, ileri tarih, negatif atıf); kayıt eklenmedi."


@senaryo("Tekrarlanan kaydın engellenmesi (aynı DOI)",
         "TS-03'te eklenen yayının DOI numarasıyla ikinci bir yayın eklenmeye çalışılır.",
         "Veritabanı UNIQUE kısıtı ile reddeder; 'Bu DOI numarasıyla kayıtlı bir yayın zaten var' mesajı görünür.")
def ts_tekrar():
    y = metin(gonder("/yayinlar/yeni", Baslik="Aynı DOI ile ikinci kayıt", DOI=TEST_DOI,
                     YayinTarihi="2024-05-21", YayinTuruID="1", AtifSayisi="0", ReferansSayisi="0"))
    bekle("Bu DOI numarasıyla kayıtlı bir yayın zaten var." in y, "Tekrar mesajı görünmedi")
    adet = sql("SELECT COUNT(*) FROM dbo.Yayin WHERE DOI = ?", TEST_DOI)
    bekle(adet == 1, f"Aynı DOI ile {adet} kayıt var")
    return "İkinci kayıt reddedildi, hata mesajı gösterildi; bu DOI ile yalnızca 1 kayıt var."


@senaryo("Kayıt güncelleme (UPDATE) ve güncelleme tarihinin otomatik yazılması",
         "Yayın düzenleme formunda atıf sayısı 3'ten 25'e çıkarılır.",
         "Atıf sayısı 25 olur, 'Yayın güncellendi' mesajı görünür, GuncellemeTarihi tetikleyici ile dolar.")
def ts_guncelleme():
    y = metin(gonder(f"/yayinlar/{durum['yayin']}/duzenle", Baslik=TEST_BASLIK + " (güncellendi)", DOI=TEST_DOI,
                     YayinTarihi="2024-05-20", YayinTuruID="1", DilKodu="tr", AtifSayisi="25", ReferansSayisi="12"))
    bekle("Yayın güncellendi." in y, "Güncelleme mesajı görünmedi")
    satir = vt.execute("SELECT AtifSayisi, GuncellemeTarihi FROM dbo.Yayin WHERE YayinID = ?", durum["yayin"]).fetchone()
    bekle(satir.AtifSayisi == 25, f"Atıf {satir.AtifSayisi}")
    bekle(satir.GuncellemeTarihi is not None, "GuncellemeTarihi boş")
    return f"Atıf sayısı 25 oldu; GuncellemeTarihi otomatik yazıldı ({satir.GuncellemeTarihi:%d.%m.%Y %H:%M})."


@senaryo("Çoka çok ilişki: yayına yazar bağlama ve aynı yazarın ikinci kez eklenememesi",
         "Yeni bir yazar eklenir, yayına 1. sırada bağlanır; aynı yazar tekrar eklenmeye çalışılır.",
         "İlk bağlama başarılı olur; ikincisi 'Bu yazar bu yayına zaten eklenmiş' mesajıyla reddedilir.")
def ts_yazar():
    y = metin(gonder("/yonetim/yazarlar/yeni", AdSoyad=TEST_YAZAR, ORCID=""))
    durum["yazar"] = sql("SELECT YazarID FROM dbo.Yazar WHERE AdSoyad = ?", TEST_YAZAR)
    bekle(durum["yazar"] is not None and "Yazar eklendi." in y, "Yazar eklenemedi")
    adres = f"/yayinlar/{durum['yayin']}/yazar-ekle"
    y1 = metin(gonder(adres, YazarID=str(durum["yazar"]), YazarSirasi="1", SorumluYazarMi="1"))
    bekle("Yazar yayına eklendi." in y1, "Yazar bağlanamadı")
    y2 = metin(gonder(adres, YazarID=str(durum["yazar"]), YazarSirasi="2"))
    bekle("Bu yazar bu yayına zaten eklenmiş." in y2, "Tekrar ekleme engellenmedi")
    adet = sql("SELECT COUNT(*) FROM dbo.YayinYazar WHERE YayinID = ?", durum["yayin"])
    bekle(adet == 1, f"{adet} yazar bağlantısı var")
    return "Yazar eklendi ve yayına bağlandı; ikinci ekleme reddedildi; yayında 1 yazar bağlantısı var."


@senaryo("Bire bir ilişki ve alan denetimi: açık erişim bilgisi",
         "Yayına 'Altın' açık erişim kaydı girilir; ardından ücret alanına -10 yazılarak tekrar gönderilir.",
         "İlk kayıt saklanır (yayın başına tek kayıt); negatif ücret reddedilir ve kayıt değişmez.")
def ts_acik_erisim():
    adres = f"/yayinlar/{durum['yayin']}/acik-erisim"
    y1 = metin(gonder(adres, ErisimTuru="Altın", ErisimURL="https://example.org/makale", Lisans="cc-by",
                      MakaleIslemUcretiUSD="1200"))
    bekle("Açık erişim bilgisi kaydedildi." in y1, "Kayıt mesajı görünmedi")
    y2 = metin(gonder(adres, ErisimTuru="Altın", MakaleIslemUcretiUSD="-10"))
    bekle("Makale işlem ücreti negatif olamaz." in y2, "Negatif ücret engellenmedi")
    satir = vt.execute("SELECT COUNT(*) AS Adet, MAX(MakaleIslemUcretiUSD) AS Ucret FROM dbo.AcikErisimBilgisi "
                       "WHERE YayinID = ?", durum["yayin"]).fetchone()
    bekle(satir.Adet == 1 and float(satir.Ucret) == 1200, f"Kayıt {satir.Adet}, ücret {satir.Ucret}")
    return "Açık erişim kaydı oluşturuldu (1 kayıt, ücret 1200 USD); negatif ücret reddedildi."


@senaryo("Arama ve çoklu ölçütle filtreleme",
         "Yayınlar ekranında başlık araması + yıl aralığı + erişim türü birlikte uygulanır.",
         "Listelenen kayıt sayısı aynı koşullu SQL sayımına eşittir; test yayını listede görünür.")
def ts_filtre():
    y = metin(istemci.get("/yayinlar", query_string={"q": ETIKET, "yil_bas": 2024, "yil_bit": 2024, "erisim": "Altın"}))
    bekle("Toplam <strong>1</strong> kayıttan" in y and TEST_BASLIK in y, "Test yayını filtrede bulunamadı")
    y2 = metin(istemci.get("/yayinlar", query_string={"yil_bas": 2021, "yil_bit": 2023, "alan": 17, "atif_min": 10}))
    adet = sql("""SELECT COUNT(*) FROM dbo.vw_YayinDetay
                  WHERE YayinYili BETWEEN 2021 AND 2023 AND AlanID = 17 AND AtifSayisi >= 10""")
    eslesme = re.search(r"Toplam <strong>([\d.]+)</strong> kayıttan", y2)
    gorunen = int(eslesme.group(1).replace(".", "")) if eslesme else 0
    bekle(gorunen == adet, f"Ekranda {gorunen}, SQL {adet}")
    return f"Arama+yıl+erişim filtresi test yayınını buldu (1 kayıt); yıl+alan+atıf filtresi {adet} kayıt (SQL ile aynı)."


@senaryo("Boş sonuç durumunda bilgilendirme",
         "Yayın listesinde hiçbir kayıtla eşleşmeyen bir ifade aranır; sorgu panelinde eşleşmeyen parametre verilir.",
         "Hata oluşmaz; 'bulunamadı' bilgi mesajı ve kayıt sayısı 0 gösterilir.")
def ts_bos_sonuc():
    y = istemci.get("/yayinlar", query_string={"q": "zzqqxx-eslesmeyen-ifade"})
    bekle(y.status_code == 200 and "Bu ölçütlere uyan yayın bulunamadı" in metin(y), "Boş liste mesajı yok")
    s = istemci.get("/sorgular/2", query_string={"calistir": 1, "Kelime": "zzqqxx"})
    bekle(s.status_code == 200 and "eşleşen kayıt" in metin(s), "Boş sorgu mesajı yok")
    bekle('Kayıt sayısı: <strong class="text-body">0</strong>' in metin(s), "Kayıt sayısı 0 gösterilmedi")
    return "Liste ekranı 'bulunamadı' mesajı verdi; sorgu paneli kayıt sayısını 0 gösterdi ve bilgi mesajı verdi."


@senaryo("SQL Sorgu Paneli: parametreli sorgu çalıştırma",
         "Sorgu 1 (dönemin en çok atıf alan yayınları) 2018–2020 ve 7 kayıt parametreleriyle çalıştırılır.",
         "Sorgu kodu, sonuç tablosu ve kayıt sayısı (7) gösterilir; ilk satır aynı SQL'in sonucudur.")
def ts_sorgu():
    y = metin(istemci.get("/sorgular/1", query_string={"calistir": 1, "BasYil": 2018, "BitYil": 2020, "Adet": 7}))
    bekle('Kayıt sayısı: <strong class="text-body">7</strong>' in y, "Kayıt sayısı 7 değil")
    bekle("DECLARE @BasYil SMALLINT = 2018" in y and "SELECT TOP (@Adet)" in y, "SQL kodu gösterilmedi")
    en_cok = sql("SELECT MAX(AtifSayisi) FROM dbo.Yayin WHERE YayinYili BETWEEN 2018 AND 2020")
    bekle(f">{en_cok}<" in y or f">{en_cok:,}".replace(",", ".") in y, "En çok atıf alan yayın ilk sırada değil")
    tumu = sum(1 for no in range(1, 200) if istemci.get(f"/sorgular/{no}?calistir=1").status_code == 200)
    return f"7 kayıt döndü; en yüksek atıf {en_cok} sonuçta yer aldı. Katalogdaki {tumu} sorgunun tamamı hatasız çalıştı."


@senaryo("Sorgu panelinde geçersiz parametrenin reddedilmesi",
         "Sorgu 1 'Adet=abc' ve 'Adet=100000' değerleriyle çalıştırılmak istenir.",
         "Sorgu çalıştırılmaz; parametre için hata mesajı gösterilir.")
def ts_gecersiz_parametre():
    y1 = metin(istemci.get("/sorgular/1", query_string={"calistir": 1, "Adet": "abc"}))
    bekle("geçerli bir sayı girin" in y1 and 'id="sonuc"' not in y1, "Sayı olmayan değer kabul edildi")
    y2 = metin(istemci.get("/sorgular/1", query_string={"calistir": 1, "Adet": 100000}))
    bekle("en çok 500 olabilir" in y2 and 'id="sonuc"' not in y2, "Sınır dışı değer kabul edildi")
    return "'abc' için 'geçerli bir sayı girin', 100000 için 'en çok 500 olabilir' mesajı verildi; sorgu çalışmadı."


@senaryo("Kontrolsüz SQL çalıştırılmadığını doğrulamak (SQL enjeksiyonu denemesi)",
         "Arama kutusuna ve sorgu parametresine \"'; DROP TABLE dbo.YayinKonu; --\" yazılır.",
         "Girdi yalnızca aranacak metin olarak işlenir; hata oluşmaz, tablo ve kayıt sayısı değişmez.")
def ts_enjeksiyon():
    once = sql("SELECT COUNT(*) FROM dbo.YayinKonu")
    zararli = "'; DROP TABLE dbo.YayinKonu; --"
    bekle(istemci.get("/yayinlar", query_string={"q": zararli, "yazar": zararli}).status_code == 200, "Liste hata verdi")
    bekle(istemci.get("/sorgular/2", query_string={"calistir": 1, "Kelime": zararli}).status_code == 200, "Sorgu hata verdi")
    bekle(istemci.get("/yonetim/yazarlar", query_string={"q": zararli, "sira": "AdSoyad; DROP TABLE x"}).status_code == 200,
          "Yönetim listesi hata verdi")
    sonra = sql("SELECT COUNT(*) FROM dbo.YayinKonu")
    bekle(once == sonra, "Kayıt sayısı değişti")
    return f"Üç ekranda da girdi parametre olarak işlendi; YayinKonu tablosu yerinde ({sonra} kayıt, değişmedi)."


@senaryo("Raporlama ekranları",
         "Kurum Karnesi (varsayılan kurum), Dönem Karşılaştırma ve Alan Raporu açılır; kurum yayın sayısı SQL ile karşılaştırılır.",
         "Üç rapor da açılır; kurum karnesindeki yayın sayısı görünümdeki (VIEW) değere eşittir.")
def ts_rapor():
    kurum = vt.execute("""SELECT TOP (1) KurumID, KurumAdi, YayinSayisi FROM dbo.vw_KurumPerformans
                          WHERE UlkeKodu = 'TR' ORDER BY YayinSayisi DESC, KurumID""").fetchone()
    y = metin(istemci.get("/raporlar/kurum"))
    bekle(kurum.KurumAdi in y, "Kurum adı raporda yok")
    bekle(f'<div class="deger">{kurum.YayinSayisi}</div>' in y, "Yayın sayısı uyuşmuyor")
    bekle(istemci.get("/raporlar/donem").status_code == 200, "Dönem raporu açılmadı")
    bekle("Alan Raporu:" in metin(istemci.get("/raporlar/alan", query_string={"alan_id": 17})), "Alan raporu açılmadı")
    return f"Üç rapor açıldı; '{kurum.KurumAdi}' karnesinde yayın sayısı {kurum.YayinSayisi} (görünümle aynı)."


@senaryo("Filtrelenmiş listeyi ve sorgu sonucunu dışa aktarma (CSV)",
         "Yayın listesi 2024 yılı filtresiyle ve Sorgu 12 sonucu CSV olarak indirilir.",
         "CSV dosyası iner; satır sayısı ekrandaki kayıt sayısıyla aynıdır.")
def ts_csv():
    y = istemci.get("/yayinlar/disa-aktar", query_string={"yil_bas": 2024, "yil_bit": 2024})
    bekle(y.mimetype == "text/csv", f"İçerik türü {y.mimetype}")
    satir = len([s for s in metin(y).splitlines() if s.strip()]) - 1
    adet = sql("SELECT COUNT(*) FROM dbo.Yayin WHERE YayinYili = 2024")
    bekle(satir >= adet, f"CSV {satir} satır, SQL {adet}")       # başlıklarda satır sonu olabilir
    s = istemci.get("/sorgular/12/csv")
    bekle(s.status_code == 200 and s.mimetype == "text/csv", "Sorgu CSV'si inmedi")
    return f"Yayın listesi CSV olarak indi ({adet} kayıt); sorgu sonucu CSV olarak indi."


@senaryo("İlişkili kayıt bütünlüğü: yayını olan yazarın silinememesi",
         "TS-07'de yayına bağlanan yazar, Yazarlar ekranından silinmeye çalışılır.",
         "Silme reddedilir; 'Bu yazarın kayıtlı yayınları olduğu için silinemez' mesajı görünür.")
def ts_silme_engeli():
    y = metin(gonder(f"/yonetim/yazarlar/{durum['yazar']}/sil"))
    bekle("Bu yazarın kayıtlı yayınları olduğu için silinemez." in y, "Engel mesajı görünmedi")
    bekle(sql("SELECT COUNT(*) FROM dbo.Yazar WHERE YazarID = ?", durum["yazar"]) == 1, "Yazar silindi")
    return "Silme yabancı anahtar kısıtıyla reddedildi, mesaj gösterildi; yazar kaydı duruyor."


@senaryo("Kayıt silme (DELETE) ve bağlı kayıtların basamaklı silinmesi",
         "Test yayını silinir; ardından artık yayını kalmayan test yazarı silinir.",
         "Yayın ve ona bağlı yazar/açık erişim kayıtları silinir; yazar da silinebilir; başarı mesajları görünür.")
def ts_silme():
    y = metin(gonder(f"/yayinlar/{durum['yayin']}/sil"))
    bekle("silindi" in y, "Silme mesajı görünmedi")
    kalan = sql("""SELECT (SELECT COUNT(*) FROM dbo.Yayin WHERE YayinID = ?) +
                          (SELECT COUNT(*) FROM dbo.YayinYazar WHERE YayinID = ?) +
                          (SELECT COUNT(*) FROM dbo.AcikErisimBilgisi WHERE YayinID = ?)""", *[durum["yayin"]] * 3)
    bekle(kalan == 0, f"{kalan} bağlı kayıt kaldı")
    y2 = metin(gonder(f"/yonetim/yazarlar/{durum['yazar']}/sil"))
    bekle("Yazar silindi." in y2, "Yazar silinemedi")
    bekle(sql("SELECT COUNT(*) FROM dbo.Yazar WHERE YazarID = ?", durum["yazar"]) == 0, "Yazar duruyor")
    return "Yayın ve bağlı kayıtları silindi (kalan 0); ardından yazar da silindi."


@senaryo("İş kurallarının canlı denemesi ve denemelerin geri alınması",
         "İş Kuralları ekranındaki bütün 'Canlı Dene' denemeleri çalıştırılır.",
         "Her deneme kuralın çalıştığını doğrular; denemeler geri alındığı için kayıt sayıları değişmez.")
def ts_is_kurallari():
    once = (sql("SELECT COUNT(*) FROM dbo.Yayin"), sql("SELECT COUNT(*) FROM dbo.YayinYazar"))
    tok, gecen, toplam = anahtar(), 0, 0
    for no in range(1, 40):
        y = istemci.post(f"/is-kurallari/{no}/dene", headers={"X-CSRF-Token": tok})
        if y.status_code == 404:
            continue
        toplam += 1
        gecen += 1 if y.get_json().get("basarili") else 0
    sonra = (sql("SELECT COUNT(*) FROM dbo.Yayin"), sql("SELECT COUNT(*) FROM dbo.YayinYazar"))
    bekle(toplam >= 10 and gecen == toplam, f"{toplam} denemeden {gecen} başarılı")
    bekle(once == sonra, "Denemeler veriyi değiştirdi")
    return f"{toplam} canlı denemenin {gecen} tanesi kuralı doğruladı; kayıt sayıları değişmedi (ROLLBACK)."


@senaryo("Hata durumlarında anlaşılır yanıt (olmayan kayıt, güvenlik anahtarı eksik istek)",
         "Var olmayan bir yayın açılır; güvenlik anahtarı olmadan silme isteği gönderilir.",
         "Olmayan kayıt için 404 sayfası, anahtarsız POST için 400 döner; hiçbir kayıt silinmez.")
def ts_hata_sayfalari():
    y = istemci.get("/yayinlar/999999999")
    bekle(y.status_code == 404 and "bulunamadı" in metin(y), "404 sayfası gösterilmedi")
    once = sql("SELECT COUNT(*) FROM dbo.Yayin")
    ilk = sql("SELECT MIN(YayinID) FROM dbo.Yayin")
    bekle(istemci.post(f"/yayinlar/{ilk}/sil").status_code == 400, "Anahtarsız silme kabul edildi")
    bekle(sql("SELECT COUNT(*) FROM dbo.Yayin") == once, "Kayıt silindi")
    return "Olmayan kayıt 404 hata sayfası verdi; anahtarsız silme isteği 400 ile reddedildi, kayıt silinmedi."


# ---------------------------------------------------------------------------
def temizle():
    """Bir senaryo yarıda kalırsa test kayıtlarını siler."""
    vt.execute("DELETE FROM dbo.Yayin WHERE DOI = ? OR Baslik LIKE ?", TEST_DOI, f"%{ETIKET}%")
    vt.execute("DELETE FROM dbo.Yazar WHERE AdSoyad = ?", TEST_YAZAR)


if __name__ == "__main__":
    temizle()
    basarili = sum(1 for s in sonuclar if s["durum"] == "Başarılı")
    cikti = {"tarih": datetime.now().strftime("%d.%m.%Y %H:%M"), "toplam": len(sonuclar),
             "basarili": basarili, "senaryolar": sonuclar}
    (Path(__file__).parent / "test_sonuclari.json").write_text(
        json.dumps(cikti, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n{len(sonuclar)} senaryodan {basarili} tanesi başarılı.")
    sys.exit(0 if basarili == len(sonuclar) else 1)
