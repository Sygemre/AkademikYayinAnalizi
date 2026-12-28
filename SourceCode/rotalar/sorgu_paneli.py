"""
rotalar/sorgu_paneli.py - SQL Sorgulama ve Raporlama Paneli.

    GET /sorgular                    tüm SELECT / analiz sorgularının listesi
    GET /sorgular/<no>               sorgu ayrıntısı: amaç, teknik, SQL kodu, parametreler
    GET /sorgular/<no>?calistir=1    sorguyu çalıştırır: sonuç tablosu + kayıt sayısı
    GET /sorgular/<no>/csv           sonucu CSV olarak indirir
    GET /sorgular/veri-degistirme    INSERT / UPDATE / DELETE kodlarının belgesi

Kullanıcı SQL YAZAMAZ; yalnızca katalogdaki (sorgular.py) sorgular numarasıyla
çalıştırılır. Parametre değerleri türüne çevrilip sınırları denetlendikten
sonra veritabanına "?" ile gönderilir (kontrolsüz SQL çalıştırılmaz).
"""
import time
from collections import Counter

import pyodbc
from flask import Blueprint, abort, flash, render_template, request

import config
import db
import sorgular
from dml_belgeleri import dml_belgeleri
from ortak import csv_yanit

bp = Blueprint("sorgu", __name__, url_prefix="/sorgular")


def _parametre_degerleri(sorgu: dict) -> tuple[list, dict, list[str]]:
    """İstekten parametreleri okur, türüne çevirir ve doğrular.

    Dönen değer: (sıralı değer listesi, {ad: değer}, hata mesajları)
    """
    degerler, sozluk, hatalar = [], {}, []
    for p in sorgu["parametreler"]:
        ham = request.args.get(p["ad"])
        ham = str(p["varsayilan"]) if ham is None else ham.strip()
        deger = ham
        try:
            if p["tip"] == "sayi":
                deger = float(ham.replace(",", ".")) if "DECIMAL" in p["sql_tipi"] else int(ham)
                if p.get("en_az") is not None and deger < p["en_az"]:
                    hatalar.append(f"{p['etiket']}: en az {p['en_az']} olabilir.")
                if p.get("en_cok") is not None and deger > p["en_cok"]:
                    hatalar.append(f"{p['etiket']}: en çok {p['en_cok']} olabilir.")
            elif p["tip"] == "secim":
                gecerli = {str(s[0]) for s in p.get("secenekler", [])}
                if ham not in gecerli:
                    hatalar.append(f"{p['etiket']}: listeden bir değer seçin.")
                elif p["sql_tipi"] in ("SMALLINT", "INT", "TINYINT"):
                    deger = int(ham)
            else:
                if not ham:
                    hatalar.append(f"{p['etiket']}: boş bırakılamaz.")
                elif len(ham) > 100:
                    hatalar.append(f"{p['etiket']}: en çok 100 karakter olabilir.")
        except ValueError:
            hatalar.append(f"{p['etiket']}: geçerli bir sayı girin.")
        degerler.append(deger)
        sozluk[p["ad"]] = deger
    return degerler, sozluk, hatalar


def _secenekleri_yukle(sorgu: dict) -> None:
    for p in sorgu["parametreler"]:
        if p["tip"] == "secim":
            _, satirlar = db.sorgula_tablo(p["secenek_sql"])
            p["secenekler"] = [(s[0], s[1]) for s in satirlar]


def _calistir(sorgu: dict, degerler: list) -> tuple[list[str], list[list], float]:
    """Katalog sorgusunu parametreleriyle çalıştırır; süreyi milisaniye olarak ölçer."""
    sql = sorgular.bildirim_satiri(sorgu) + "\n" + sorgu["sql"]
    baslangic = time.perf_counter()
    kolonlar, satirlar = db.sorgula_tablo(sql, degerler)
    return kolonlar, satirlar, (time.perf_counter() - baslangic) * 1000


@bp.route("")
def liste():
    teknik_sayilari = Counter(t for s in sorgular.SORGULAR for t in s["teknikler"])
    return render_template("sorgu_liste.html", sorgular=sorgular.SORGULAR,
                           kategoriler=sorgular.KATEGORILER,
                           teknik_sayilari=sorted(teknik_sayilari.items(), key=lambda t: (-t[1], t[0])))


@bp.route("/<int:no>")
def detay(no):
    sorgu = sorgular.sorgu_getir(no)
    if not sorgu:
        abort(404)
    sorgu = {**sorgu, "parametreler": [dict(p) for p in sorgu["parametreler"]]}
    _secenekleri_yukle(sorgu)
    degerler, sozluk, hatalar = _parametre_degerleri(sorgu)

    sonuc = None
    if request.args.get("calistir"):
        if hatalar:
            for h in hatalar:
                flash(h, "danger")
        else:
            try:
                kolonlar, satirlar, sure = _calistir(sorgu, degerler)
                sonuc = {"kolonlar": kolonlar,
                         "satirlar": satirlar[:config.SORGU_SATIR_SINIRI],
                         "kayit_sayisi": len(satirlar),
                         "kesildi": len(satirlar) > config.SORGU_SATIR_SINIRI,
                         "sure": sure}
                if not satirlar:
                    flash("Sorgu çalıştı ancak bu parametrelerle eşleşen kayıt bulunamadı.", "info")
            except pyodbc.Error as hata:
                db.geri_al()
                flash("Sorgu çalıştırılamadı: " + db.hata_mesaji(hata), "danger")

    return render_template("sorgu_detay.html", sorgu=sorgu, degerler=sozluk, sonuc=sonuc,
                           bildirim=sorgular.bildirim_satiri(sorgu, sozluk),
                           onceki=sorgular.sorgu_getir(no - 1), sonraki=sorgular.sorgu_getir(no + 1),
                           satir_siniri=config.SORGU_SATIR_SINIRI)


@bp.route("/<int:no>/csv")
def csv_indir(no):
    sorgu = sorgular.sorgu_getir(no)
    if not sorgu:
        abort(404)
    sorgu = {**sorgu, "parametreler": [dict(p) for p in sorgu["parametreler"]]}
    _secenekleri_yukle(sorgu)
    degerler, _, hatalar = _parametre_degerleri(sorgu)
    if hatalar:
        abort(400)
    kolonlar, satirlar, _ = _calistir(sorgu, degerler)
    return csv_yanit(kolonlar, satirlar, f"sorgu_{no:02d}")


@bp.route("/veri-degistirme")
def veri_degistirme():
    return render_template("sorgu_dml.html", belgeler=dml_belgeleri())
