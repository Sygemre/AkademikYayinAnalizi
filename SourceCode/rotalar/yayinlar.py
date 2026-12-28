"""
rotalar/yayinlar.py - Yayın yönetimi (sistemin ana ekranı).

    GET  /yayinlar                      listeleme + arama + dinamik filtreleme
    GET  /yayinlar/disa-aktar           filtrelenmiş listeyi CSV indir
    GET  /yayinlar/<id>                 ayrıntı (yazarlar, kurumlar, konular, atıf serisi)
    GET|POST /yayinlar/yeni             yayın ekleme
    GET|POST /yayinlar/<id>/duzenle     yayın güncelleme
    POST /yayinlar/<id>/sil             yayın silme (bağlı kayıtlar basamaklı silinir)
    POST /yayinlar/<id>/yazar-ekle      yayına yazar (ve kurum) bağlama   - çoka çok
    POST /yayinlar/<id>/yazar-sil/<y>   yazar bağlantısını kaldırma
    POST /yayinlar/<id>/kelime-ekle     anahtar kelime bağlama            - çoka çok
    POST /yayinlar/<id>/kelime-sil/<k>  anahtar kelime bağlantısını kaldırma
    POST /yayinlar/<id>/acik-erisim     açık erişim bilgisini kaydetme    - bire bir
    POST /yayinlar/<id>/yillik-atif     yıllık atıf ekleme / güncelleme

Bu dosyadaki SQL_* sabitleri, uygulamanın çalıştırdığı gerçek INSERT / UPDATE /
DELETE komutlarıdır ve "SQL Sorgu Paneli > Veri Değiştirme Kodları" sayfasında
aynen belgelenir.
"""
import pyodbc
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

import db
import formlar
from formlar import alan
from ortak import csv_yanit, sayfalama, tam_sayi

bp = Blueprint("yayinlar", __name__, url_prefix="/yayinlar")

ARAMA = "COLLATE Latin1_General_CI_AI"
ERISIM_TURLERI = ["Elmas", "Altın", "Hibrit", "Yeşil", "Bronz"]

# ---------------------------------------------------------------------------
# VERİ DEĞİŞTİRME KOMUTLARI (INSERT / UPDATE / DELETE)
# ---------------------------------------------------------------------------
SQL_YAYIN_EKLE = """
INSERT INTO dbo.Yayin (Baslik, DOI, YayinTarihi, YayinTuruID, DilKodu, DergiID,
                       AtifSayisi, ReferansSayisi)
VALUES (?, ?, ?, ?, ?, ?, ?, ?);"""

SQL_YAYIN_GUNCELLE = """
UPDATE dbo.Yayin
   SET Baslik = ?, DOI = ?, YayinTarihi = ?, YayinTuruID = ?, DilKodu = ?,
       DergiID = ?, AtifSayisi = ?, ReferansSayisi = ?
 WHERE YayinID = ?;"""

SQL_YAYIN_SIL = """
DELETE FROM dbo.Yayin
 WHERE YayinID = ?;"""

SQL_BIRINCIL_KONU_SIL = """
DELETE FROM dbo.YayinKonu
 WHERE YayinID = ? AND BirincilMi = 1;"""

SQL_BIRINCIL_KONU_EKLE = """
INSERT INTO dbo.YayinKonu (YayinID, KonuID, Skor, BirincilMi)
VALUES (?, ?, 1, 1);"""

SQL_YAZAR_BAGLA = """
INSERT INTO dbo.YayinYazar (YayinID, YazarID, YazarSirasi, SorumluYazarMi)
VALUES (?, ?, ?, ?);"""

SQL_YAZAR_KURUM_BAGLA = """
INSERT INTO dbo.YayinYazarKurum (YayinID, YazarID, KurumID)
VALUES (?, ?, ?);"""

SQL_YAZAR_BAGINI_SIL = """
DELETE FROM dbo.YayinYazar
 WHERE YayinID = ? AND YazarID = ?;"""

SQL_KELIME_EKLE = """
INSERT INTO dbo.AnahtarKelime (Kelime)
SELECT ?
WHERE NOT EXISTS (SELECT 1 FROM dbo.AnahtarKelime WHERE Kelime = ?);"""

SQL_KELIME_BAGLA = """
INSERT INTO dbo.YayinAnahtarKelime (YayinID, AnahtarKelimeID)
SELECT ?, a.AnahtarKelimeID
FROM dbo.AnahtarKelime AS a
WHERE a.Kelime = ?;"""

SQL_KELIME_BAGINI_SIL = """
DELETE FROM dbo.YayinAnahtarKelime
 WHERE YayinID = ? AND AnahtarKelimeID = ?;"""

SQL_ACIK_ERISIM_GUNCELLE = """
UPDATE dbo.AcikErisimBilgisi
   SET ErisimTuru = ?, ErisimURL = ?, Lisans = ?, MakaleIslemUcretiUSD = ?
 WHERE YayinID = ?;"""

SQL_ACIK_ERISIM_EKLE = """
INSERT INTO dbo.AcikErisimBilgisi (YayinID, ErisimTuru, ErisimURL, Lisans, MakaleIslemUcretiUSD)
VALUES (?, ?, ?, ?, ?);"""

SQL_ACIK_ERISIM_SIL = """
DELETE FROM dbo.AcikErisimBilgisi
 WHERE YayinID = ?;"""

SQL_YILLIK_ATIF_GUNCELLE = """
UPDATE dbo.YayinYillikAtif
   SET AtifSayisi = ?
 WHERE YayinID = ? AND Yil = ?;"""

SQL_YILLIK_ATIF_EKLE = """
INSERT INTO dbo.YayinYillikAtif (YayinID, Yil, AtifSayisi)
VALUES (?, ?, ?);"""

SQL_YILLIK_ATIF_SIL = """
DELETE FROM dbo.YayinYillikAtif
 WHERE YayinID = ? AND Yil = ?;"""


# ---------------------------------------------------------------------------
# Form tanımı
# ---------------------------------------------------------------------------
def _form_alanlari() -> list[dict]:
    alanlar = [
        alan("Baslik", "Başlık", zorunlu=True, azami=500, en_az_uzunluk=5),
        alan("DOI", "DOI", azami=200, desen=r"10\.\S+/\S+",
             desen_mesaji="DOI biçimi geçersiz. Örnek: 10.1234/abcd.2024.001",
             ornek="10.xxxx/xxxxx",
             yardim="İsteğe bağlı. Aynı DOI ikinci kez eklenemez."),
        alan("YayinTarihi", "Yayın tarihi", "tarih", zorunlu=True,
             yardim="Gelecek tarihli yayın eklenemez."),
        alan("YayinTuruID", "Yayın türü", "secim", zorunlu=True, deger_tipi="sayi",
             secenek_sql="SELECT YayinTuruID, TurAdi FROM dbo.YayinTuru ORDER BY YayinTuruID;"),
        alan("DilKodu", "Dil", "secim",
             secenek_sql="SELECT DilKodu, DilAdi FROM dbo.Dil ORDER BY DilAdi;"),
        alan("DergiID", "Dergi", "ara", ara_tur="dergi",
             yardim="Dergi adını yazmaya başlayın ve listeden seçin."),
        alan("KonuID", "Birincil konu", "ara", ara_tur="konu",
             yardim="Yayının alanını belirler (Konu > Alt Alan > Alan > Ana Alan)."),
        alan("AtifSayisi", "Atıf sayısı", "sayi", zorunlu=True, en_az=0, varsayilan=0),
        alan("ReferansSayisi", "Referans sayısı", "sayi", zorunlu=True, en_az=0, varsayilan=0),
    ]
    formlar.secenekleri_yukle(alanlar)
    return alanlar


def _ara_etiketleri(degerler: dict) -> dict:
    """'ara' türündeki alanların seçili kayıtlarının görünen adlarını getirir."""
    etiketler = {}
    if degerler.get("DergiID"):
        etiketler["DergiID"] = db.tek_deger(
            "SELECT DergiAdi FROM dbo.Dergi WHERE DergiID = ?;", [degerler["DergiID"]])
    if degerler.get("KonuID"):
        etiketler["KonuID"] = db.tek_deger(
            "SELECT KonuAdi FROM dbo.Konu WHERE KonuID = ?;", [degerler["KonuID"]])
    return etiketler


# ---------------------------------------------------------------------------
# Dinamik filtreleme
# ---------------------------------------------------------------------------
SIRALAMALAR = {
    "tarih": ("v.YayinTarihi", "Yayın tarihi"),
    "atif": ("v.AtifSayisi", "Atıf sayısı"),
    "baslik": ("v.Baslik", "Başlık"),
    "yazar": ("v.YazarSayisi", "Yazar sayısı"),
}


def _kosullar() -> tuple[str, list, dict]:
    """İstekteki filtre değerlerinden parametreli WHERE koşullarını üretir."""
    a = request.args
    kosullar, params, etkin = [], [], {}

    def ekle(ad, kosul, *degerler):
        kosullar.append(kosul)
        params.extend(degerler)
        etkin[ad] = a.get(ad, "").strip()

    q = a.get("q", "").strip()
    if q:
        ekle("q", f"(v.Baslik {ARAMA} LIKE ? OR v.DOI LIKE ?)", f"%{q}%", f"%{q}%")
    if tam_sayi(a.get("yil_bas")) is not None:
        ekle("yil_bas", "v.YayinYili >= ?", tam_sayi(a.get("yil_bas")))
    if tam_sayi(a.get("yil_bit")) is not None:
        ekle("yil_bit", "v.YayinYili <= ?", tam_sayi(a.get("yil_bit")))
    if tam_sayi(a.get("alan")) is not None:
        ekle("alan", "v.AlanID = ?", tam_sayi(a.get("alan")))
    if a.get("tur", "").strip():
        ekle("tur", "v.YayinTuru = ?", a["tur"].strip())
    if a.get("dil", "").strip():
        ekle("dil", "v.Dil = ?", a["dil"].strip())
    erisim = a.get("erisim", "").strip()
    if erisim == "Açık":
        ekle("erisim", "v.AcikErisimMi = 1")
    elif erisim:
        ekle("erisim", "v.ErisimTuru = ?", erisim)
    if tam_sayi(a.get("atif_min")) is not None:
        ekle("atif_min", "v.AtifSayisi >= ?", tam_sayi(a.get("atif_min")))
    if tam_sayi(a.get("atif_max")) is not None:
        ekle("atif_max", "v.AtifSayisi <= ?", tam_sayi(a.get("atif_max")))
    if a.get("dergi", "").strip():
        ekle("dergi", f"v.DergiAdi {ARAMA} LIKE ?", f"%{a['dergi'].strip()}%")
    if a.get("yazar", "").strip():
        ekle("yazar", f"""EXISTS (SELECT 1 FROM dbo.YayinYazar AS yy
                 INNER JOIN dbo.Yazar AS z ON z.YazarID = yy.YazarID
                 WHERE yy.YayinID = v.YayinID AND z.AdSoyad {ARAMA} LIKE ?)""",
             f"%{a['yazar'].strip()}%")
    if a.get("kurum", "").strip():
        ekle("kurum", f"""EXISTS (SELECT 1 FROM dbo.YayinYazarKurum AS yyk
                 INNER JOIN dbo.Kurum AS k ON k.KurumID = yyk.KurumID
                 WHERE yyk.YayinID = v.YayinID AND k.KurumAdi {ARAMA} LIKE ?)""",
             f"%{a['kurum'].strip()}%")
    if a.get("ulke", "").strip():
        ekle("ulke", """EXISTS (SELECT 1 FROM dbo.YayinYazarKurum AS yyk
                 INNER JOIN dbo.Kurum AS k ON k.KurumID = yyk.KurumID
                 WHERE yyk.YayinID = v.YayinID AND k.UlkeKodu = ?)""",
             a["ulke"].strip())
    if a.get("sehir", "").strip():
        ekle("sehir", f"""EXISTS (SELECT 1 FROM dbo.YayinYazarKurum AS yyk
                 INNER JOIN dbo.Kurum AS k ON k.KurumID = yyk.KurumID
                 WHERE yyk.YayinID = v.YayinID AND k.Sehir {ARAMA} LIKE ?)""",
             f"%{a['sehir'].strip()}%")

    where = ("WHERE " + "\n  AND ".join(kosullar)) if kosullar else ""
    return where, params, etkin


def _siralama() -> tuple[str, str, str]:
    anahtar = request.args.get("sira", "tarih")
    if anahtar not in SIRALAMALAR:
        anahtar = "tarih"
    yon = "asc" if request.args.get("yon") == "asc" else "desc"
    return anahtar, SIRALAMALAR[anahtar][0], yon


LISTE_KOLONLARI = """v.YayinID, v.Baslik, v.YayinYili, v.YayinTuru, v.DergiAdi, v.AlanAdi,
       v.ErisimTuru, v.YazarSayisi, v.AtifSayisi"""


# ---------------------------------------------------------------------------
# LİSTELEME
# ---------------------------------------------------------------------------
@bp.route("")
def liste():
    where, params, etkin = _kosullar()
    anahtar, kolon, yon = _siralama()

    toplam = db.tek_deger(f"SELECT COUNT(*) FROM dbo.vw_YayinDetay AS v {where};", params)
    s = sayfalama(toplam)
    satirlar = db.sorgula(
        f"SELECT {LISTE_KOLONLARI}\nFROM dbo.vw_YayinDetay AS v\n{where}\n"
        f"ORDER BY {kolon} {yon}, v.YayinID DESC\n"
        f"OFFSET ? ROWS FETCH NEXT ? ROWS ONLY;",
        params + [s["atla"], s["boyut"]])

    secenekler = {
        "alanlar": db.sorgula("SELECT AlanID, AlanAdi FROM dbo.Alan ORDER BY AlanAdi;"),
        "turler": db.sorgula("SELECT TurAdi FROM dbo.YayinTuru ORDER BY YayinTuruID;"),
        "diller": db.sorgula("""
            SELECT d.DilAdi FROM dbo.Dil AS d
            WHERE EXISTS (SELECT 1 FROM dbo.Yayin AS y WHERE y.DilKodu = d.DilKodu)
            ORDER BY d.DilAdi;"""),
        "ulkeler": db.sorgula("""
            SELECT DISTINCT u.UlkeKodu, u.UlkeAdi
            FROM dbo.Ulke AS u INNER JOIN dbo.Kurum AS k ON k.UlkeKodu = u.UlkeKodu
            ORDER BY u.UlkeAdi;"""),
        "erisimler": ["Açık", "Kapalı"] + ERISIM_TURLERI,
    }
    return render_template("yayin_liste.html", satirlar=satirlar, s=s, etkin=etkin,
                           secenekler=secenekler, sira=anahtar, yon=yon,
                           siralamalar=SIRALAMALAR)


@bp.route("/disa-aktar")
def disa_aktar():
    where, params, _ = _kosullar()
    _, kolon, yon = _siralama()
    kolonlar, satirlar = db.sorgula_tablo(
        f"SELECT {LISTE_KOLONLARI}, v.DOI, v.Dil, v.AnaAlanAdi\nFROM dbo.vw_YayinDetay AS v\n{where}\n"
        f"ORDER BY {kolon} {yon}, v.YayinID DESC;", params)
    return csv_yanit(kolonlar, satirlar, "yayinlar")


# ---------------------------------------------------------------------------
# AYRINTI
# ---------------------------------------------------------------------------
def _yayin_getir(kimlik: int) -> dict:
    yayin = db.tek_satir("SELECT v.* FROM dbo.vw_YayinDetay AS v WHERE v.YayinID = ?;", [kimlik])
    if not yayin:
        abort(404)
    return yayin


@bp.route("/<int:kimlik>")
def detay(kimlik):
    yayin = _yayin_getir(kimlik)
    yazarlar = db.sorgula("""
        SELECT yy.YazarSirasi, z.YazarID, z.AdSoyad, z.ORCID, yy.SorumluYazarMi,
               (SELECT STRING_AGG(k.KurumAdi, N'; ')
                  FROM dbo.YayinYazarKurum AS yyk
                  INNER JOIN dbo.Kurum AS k ON k.KurumID = yyk.KurumID
                 WHERE yyk.YayinID = yy.YayinID AND yyk.YazarID = yy.YazarID) AS Kurumlar
        FROM dbo.YayinYazar AS yy
        INNER JOIN dbo.Yazar AS z ON z.YazarID = yy.YazarID
        WHERE yy.YayinID = ?
        ORDER BY yy.YazarSirasi;""", [kimlik])
    konular = db.sorgula("""
        SELECT k.KonuAdi, aa.AltAlanAdi, a.AlanAdi, yk.Skor, yk.BirincilMi
        FROM dbo.YayinKonu AS yk
        INNER JOIN dbo.Konu    AS k  ON k.KonuID = yk.KonuID
        INNER JOIN dbo.AltAlan AS aa ON aa.AltAlanID = k.AltAlanID
        INNER JOIN dbo.Alan    AS a  ON a.AlanID = aa.AlanID
        WHERE yk.YayinID = ?
        ORDER BY yk.BirincilMi DESC, yk.Skor DESC;""", [kimlik])
    kelimeler = db.sorgula("""
        SELECT a.AnahtarKelimeID, a.Kelime
        FROM dbo.YayinAnahtarKelime AS yak
        INNER JOIN dbo.AnahtarKelime AS a ON a.AnahtarKelimeID = yak.AnahtarKelimeID
        WHERE yak.YayinID = ?
        ORDER BY yak.Skor DESC, a.Kelime;""", [kimlik])
    acik_erisim = db.tek_satir(
        "SELECT ErisimTuru, ErisimURL, Lisans, MakaleIslemUcretiUSD "
        "FROM dbo.AcikErisimBilgisi WHERE YayinID = ?;", [kimlik])
    yillik_atif = db.sorgula(
        "SELECT Yil, AtifSayisi FROM dbo.YayinYillikAtif WHERE YayinID = ? ORDER BY Yil;", [kimlik])
    sonraki_sira = db.tek_deger(
        "SELECT ISNULL(MAX(YazarSirasi), 0) + 1 FROM dbo.YayinYazar WHERE YayinID = ?;", [kimlik])
    return render_template("yayin_detay.html", yayin=yayin, yazarlar=yazarlar, konular=konular,
                           kelimeler=kelimeler, acik_erisim=acik_erisim, yillik_atif=yillik_atif,
                           sonraki_sira=sonraki_sira, erisim_turleri=ERISIM_TURLERI)


# ---------------------------------------------------------------------------
# EKLEME / GÜNCELLEME
# ---------------------------------------------------------------------------
@bp.route("/yeni", methods=["GET", "POST"])
def yeni():
    return _form(None)


@bp.route("/<int:kimlik>/duzenle", methods=["GET", "POST"])
def duzenle(kimlik):
    return _form(kimlik)


def _form(kimlik: int | None):
    alanlar = _form_alanlari()
    hatalar = {}

    if kimlik is None:
        degerler = {a["ad"]: a.get("varsayilan") for a in alanlar}
    else:
        degerler = db.tek_satir("""
            SELECT y.Baslik, y.DOI, y.YayinTarihi, y.YayinTuruID, y.DilKodu, y.DergiID,
                   (SELECT yk.KonuID FROM dbo.YayinKonu AS yk
                     WHERE yk.YayinID = y.YayinID AND yk.BirincilMi = 1) AS KonuID,
                   y.AtifSayisi, y.ReferansSayisi
            FROM dbo.Yayin AS y WHERE y.YayinID = ?;""", [kimlik])
        if not degerler:
            abort(404)

    if request.method == "POST":
        degerler, hatalar = formlar.dogrula(alanlar, request.form)
        if degerler.get("DOI"):
            degerler["DOI"] = degerler["DOI"].lower()
        if not hatalar:
            d = degerler
            yayin_params = [d["Baslik"], d["DOI"], d["YayinTarihi"], d["YayinTuruID"], d["DilKodu"],
                            d["DergiID"], d["AtifSayisi"], d["ReferansSayisi"]]
            try:
                if kimlik is None:
                    kimlik = db.ekle(SQL_YAYIN_EKLE, yayin_params)                 # INSERT
                    mesaj = "Yayın eklendi. Şimdi yazarlarını ve anahtar kelimelerini ekleyebilirsiniz."
                else:
                    db.calistir(SQL_YAYIN_GUNCELLE, yayin_params + [kimlik])       # UPDATE
                    mesaj = "Yayın güncellendi."
                # Birincil konu: önce eskisi kaldırılır, sonra yenisi eklenir (tek işlem içinde)
                mevcut = db.tek_deger(
                    "SELECT KonuID FROM dbo.YayinKonu WHERE YayinID = ? AND BirincilMi = 1;", [kimlik])
                if mevcut != d["KonuID"]:
                    db.calistir(SQL_BIRINCIL_KONU_SIL, [kimlik])                   # DELETE
                    if d["KonuID"]:
                        db.calistir("DELETE FROM dbo.YayinKonu WHERE YayinID = ? AND KonuID = ?;",
                                    [kimlik, d["KonuID"]])
                        db.calistir(SQL_BIRINCIL_KONU_EKLE, [kimlik, d["KonuID"]])  # INSERT
                db.onayla()
                flash(mesaj, "success")
                return redirect(url_for("yayinlar.detay", kimlik=kimlik))
            except pyodbc.Error as hata:
                db.geri_al()
                if kimlik is not None and not db.tek_deger(
                        "SELECT 1 FROM dbo.Yayin WHERE YayinID = ?;", [kimlik]):
                    kimlik = None            # ekleme geri alındı
                flash(db.hata_mesaji(hata), "danger")
        else:
            flash("Form gönderilemedi: lütfen işaretli alanları düzeltin.", "danger")

    return render_template("yayin_form.html", alanlar=alanlar, degerler=degerler, hatalar=hatalar,
                           kimlik=kimlik, ara_etiketleri=_ara_etiketleri(degerler))


# ---------------------------------------------------------------------------
# SİLME
# ---------------------------------------------------------------------------
@bp.route("/<int:kimlik>/sil", methods=["POST"])
def sil(kimlik):
    try:
        silinen = db.calistir(SQL_YAYIN_SIL, [kimlik])                             # DELETE
        db.onayla()
        flash("Yayın ve ona bağlı yazar, konu, anahtar kelime, açık erişim ve atıf kayıtları silindi."
              if silinen else "Silinecek yayın bulunamadı.", "success" if silinen else "warning")
    except pyodbc.Error as hata:
        db.geri_al()
        flash(db.hata_mesaji(hata), "danger")
        return redirect(url_for("yayinlar.detay", kimlik=kimlik))
    return redirect(url_for("yayinlar.liste"))


# ---------------------------------------------------------------------------
# BAĞLI KAYIT İŞLEMLERİ (ayrıntı sayfasındaki küçük formlar)
# ---------------------------------------------------------------------------
def _islem(kimlik: int, islev, basari_mesaji: str):
    """Bağlı kayıt işlemini çalıştırır, hata olursa geri alıp Türkçe mesaj gösterir."""
    _yayin_getir(kimlik)
    try:
        sonuc = islev()
        db.onayla()
        flash(sonuc if isinstance(sonuc, str) else basari_mesaji, "success")
    except ValueError as hata:
        db.geri_al()
        flash(str(hata), "danger")
    except pyodbc.Error as hata:
        db.geri_al()
        flash(db.hata_mesaji(hata), "danger")
    return redirect(url_for("yayinlar.detay", kimlik=kimlik))


@bp.route("/<int:kimlik>/yazar-ekle", methods=["POST"])
def yazar_ekle(kimlik):
    def islev():
        yazar_id = tam_sayi(request.form.get("YazarID"))
        sira = tam_sayi(request.form.get("YazarSirasi"))
        kurum_id = tam_sayi(request.form.get("KurumID"))
        if not yazar_id:
            raise ValueError("Lütfen listeden bir yazar seçin.")
        if not sira or sira < 1:
            raise ValueError("Yazar sırası 1 veya daha büyük bir sayı olmalıdır.")
        sorumlu = 1 if request.form.get("SorumluYazarMi") else 0
        db.calistir(SQL_YAZAR_BAGLA, [kimlik, yazar_id, sira, sorumlu])            # INSERT
        if kurum_id:
            db.calistir(SQL_YAZAR_KURUM_BAGLA, [kimlik, yazar_id, kurum_id])       # INSERT
    return _islem(kimlik, islev, "Yazar yayına eklendi.")


@bp.route("/<int:kimlik>/yazar-sil/<int:yazar_id>", methods=["POST"])
def yazar_sil(kimlik, yazar_id):
    return _islem(kimlik, lambda: db.calistir(SQL_YAZAR_BAGINI_SIL, [kimlik, yazar_id]),  # DELETE
                  "Yazar bağlantısı kaldırıldı.")


@bp.route("/<int:kimlik>/kelime-ekle", methods=["POST"])
def kelime_ekle(kimlik):
    def islev():
        kelime = " ".join((request.form.get("Kelime") or "").split()).lower()
        if len(kelime) < 2:
            raise ValueError("Anahtar kelime en az 2 karakter olmalıdır.")
        if len(kelime) > 100:
            raise ValueError("Anahtar kelime en çok 100 karakter olabilir.")
        db.calistir(SQL_KELIME_EKLE, [kelime, kelime])                             # INSERT (yoksa)
        db.calistir(SQL_KELIME_BAGLA, [kimlik, kelime])                            # INSERT
    return _islem(kimlik, islev, "Anahtar kelime eklendi.")


@bp.route("/<int:kimlik>/kelime-sil/<int:kelime_id>", methods=["POST"])
def kelime_sil(kimlik, kelime_id):
    return _islem(kimlik, lambda: db.calistir(SQL_KELIME_BAGINI_SIL, [kimlik, kelime_id]),  # DELETE
                  "Anahtar kelime bağlantısı kaldırıldı.")


@bp.route("/<int:kimlik>/acik-erisim", methods=["POST"])
def acik_erisim(kimlik):
    def islev():
        tur = (request.form.get("ErisimTuru") or "").strip()
        if not tur:                                     # "Kapalı" seçildi: kayıt silinir
            db.calistir(SQL_ACIK_ERISIM_SIL, [kimlik])                             # DELETE
            return "Yayın kapalı erişimli olarak işaretlendi."
        if tur not in ERISIM_TURLERI:
            raise ValueError("Geçersiz erişim türü.")
        url = (request.form.get("ErisimURL") or "").strip() or None
        lisans = (request.form.get("Lisans") or "").strip() or None
        ucret_metni = (request.form.get("MakaleIslemUcretiUSD") or "").strip().replace(",", ".")
        try:
            ucret = float(ucret_metni) if ucret_metni else None
        except ValueError:
            raise ValueError("Makale işlem ücreti sayı olmalıdır.")
        if ucret is not None and ucret < 0:
            raise ValueError("Makale işlem ücreti negatif olamaz.")
        guncellenen = db.calistir(SQL_ACIK_ERISIM_GUNCELLE, [tur, url, lisans, ucret, kimlik])  # UPDATE
        if not guncellenen:
            db.calistir(SQL_ACIK_ERISIM_EKLE, [kimlik, tur, url, lisans, ucret])   # INSERT
        return "Açık erişim bilgisi kaydedildi."
    return _islem(kimlik, islev, "")


@bp.route("/<int:kimlik>/yillik-atif", methods=["POST"])
def yillik_atif(kimlik):
    def islev():
        yil = tam_sayi(request.form.get("Yil"))
        adet = tam_sayi(request.form.get("AtifSayisi"))
        if yil is None or not (1900 <= yil <= 2100):
            raise ValueError("Yıl 1900 ile 2100 arasında olmalıdır.")
        if adet is None or adet < 0:
            raise ValueError("Atıf sayısı negatif olamaz.")
        if adet == 0:
            db.calistir(SQL_YILLIK_ATIF_SIL, [kimlik, yil])                        # DELETE
            return f"{yil} yılı atıf kaydı silindi."
        guncellenen = db.calistir(SQL_YILLIK_ATIF_GUNCELLE, [adet, kimlik, yil])   # UPDATE
        if not guncellenen:
            db.calistir(SQL_YILLIK_ATIF_EKLE, [kimlik, yil, adet])                 # INSERT
        return f"{yil} yılı atıf sayısı kaydedildi."
    return _islem(kimlik, islev, "")
