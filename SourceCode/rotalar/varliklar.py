"""
rotalar/varliklar.py - Genel yönetim ekranları (CRUD).

Yazar, Kurum, Dergi, Yayıncı ve Anahtar Kelime için:
    GET  /yonetim/<varlik>                  listeleme + arama + filtreleme + sıralama
    GET  /yonetim/<varlik>/disa-aktar       filtrelenmiş listeyi CSV indir
    GET  /yonetim/<varlik>/<id>             ayrıntı ve bağlı kayıtlar
    GET|POST /yonetim/<varlik>/yeni         ekleme   (INSERT)
    GET|POST /yonetim/<varlik>/<id>/duzenle güncelleme (UPDATE)
    POST /yonetim/<varlik>/<id>/sil         silme    (DELETE)
"""
import copy

import pyodbc
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

import db
import formlar
from ortak import csv_yanit, sayfalama, tam_sayi
from varlik_tanimlari import VARLIKLAR, ekleme_sql, guncelleme_sql, silme_sql

bp = Blueprint("varlik", __name__, url_prefix="/yonetim")

ARAMA_HARMANLAMA = "COLLATE Latin1_General_CI_AI"   # büyük/küçük harf ve aksan duyarsız arama


def _varlik(anahtar: str) -> dict:
    if anahtar not in VARLIKLAR:
        abort(404)
    v = copy.deepcopy(VARLIKLAR[anahtar])
    v["anahtar"] = anahtar
    return v


def _kosullar(v: dict) -> tuple[str, list, dict]:
    """İstekteki arama ve filtre değerlerinden parametreli WHERE üretir."""
    kosullar, params, etkin = [], [], {}

    q = request.args.get("q", "").strip()
    if q:
        kosullar.append("(" + " OR ".join(
            f"t.{k} {ARAMA_HARMANLAMA} LIKE ?" for k in v["arama"]) + ")")
        params += [f"%{q}%"] * len(v["arama"])
        etkin["q"] = q

    for f in v["filtreler"]:
        deger = request.args.get(f["ad"], "").strip()
        if not deger:
            continue
        if f["tip"] == "kosul":                       # hazır koşul seçenekleri
            if deger in f["kosullar"]:
                kosullar.append(f["kosullar"][deger])
                etkin[f["ad"]] = deger
        elif f["tip"] == "sayi":
            sayi = tam_sayi(deger)
            if sayi is not None:
                kosullar.append(f"t.{f['kolon']} {f['islec']} ?")
                params.append(sayi)
                etkin[f["ad"]] = sayi
        elif f["islec"] == "LIKE":
            kosullar.append(f"t.{f['kolon']} {ARAMA_HARMANLAMA} LIKE ?")
            params.append(f"%{deger}%")
            etkin[f["ad"]] = deger
        else:
            kosullar.append(f"t.{f['kolon']} = ?")
            params.append(deger)
            etkin[f["ad"]] = deger

    where = ("WHERE " + " AND ".join(kosullar)) if kosullar else ""
    return where, params, etkin


def _siralama(v: dict) -> tuple[str, str]:
    """Sıralama kolonunu yalnızca tanımlı kolonlar arasından seçer (beyaz liste)."""
    izinli = [k[0] for k in v["kolonlar"]]
    kolon, yon = v["varsayilan_sira"]
    istenen = request.args.get("sira", "")
    if istenen in izinli:
        kolon = istenen
        yon = "asc" if request.args.get("yon") == "asc" else "desc"
    return kolon, yon


def _filtre_seceneklerini_yukle(v: dict) -> None:
    for f in v["filtreler"]:
        if f.get("secenek_sql"):
            _, satirlar = db.sorgula_tablo(f["secenek_sql"])
            f["secenekler"] = [(s[0], s[1]) for s in satirlar]


# ---------------------------------------------------------------------------
# LİSTELEME
# ---------------------------------------------------------------------------
@bp.route("/<varlik>")
def liste(varlik):
    v = _varlik(varlik)
    where, params, etkin = _kosullar(v)
    kolon, yon = _siralama(v)

    toplam = db.tek_deger(f"SELECT COUNT(*) FROM {v['kaynak']} AS t {where};", params)
    s = sayfalama(toplam)
    kolon_listesi = ", ".join(f"t.{k[0]}" for k in v["kolonlar"])
    satirlar = db.sorgula(
        f"SELECT t.{v['pk']}, {kolon_listesi}\n"
        f"FROM {v['kaynak']} AS t\n{where}\n"
        f"ORDER BY t.{kolon} {yon}, t.{v['pk']}\n"
        f"OFFSET ? ROWS FETCH NEXT ? ROWS ONLY;",
        params + [s["atla"], s["boyut"]])

    _filtre_seceneklerini_yukle(v)
    return render_template("varlik_liste.html", v=v, satirlar=satirlar, s=s,
                           etkin=etkin, sira=kolon, yon=yon)


@bp.route("/<varlik>/disa-aktar")
def disa_aktar(varlik):
    v = _varlik(varlik)
    where, params, _ = _kosullar(v)
    kolon, yon = _siralama(v)
    kolon_listesi = ", ".join(f"t.{k[0]}" for k in v["kolonlar"])
    _, satirlar = db.sorgula_tablo(
        f"SELECT {kolon_listesi} FROM {v['kaynak']} AS t {where} "
        f"ORDER BY t.{kolon} {yon}, t.{v['pk']};", params)
    return csv_yanit([k[1] for k in v["kolonlar"]], satirlar, varlik)


# ---------------------------------------------------------------------------
# AYRINTI
# ---------------------------------------------------------------------------
@bp.route("/<varlik>/<int:kimlik>")
def detay(varlik, kimlik):
    v = _varlik(varlik)
    kayit = db.tek_satir(f"SELECT t.* FROM {v['kaynak']} AS t WHERE t.{v['pk']} = ?;", [kimlik])
    if not kayit:
        abort(404)
    for bolum in v["iliskili"]:
        bolum["satirlar"] = db.sorgula(bolum["sql"], [kimlik])
    return render_template("varlik_detay.html", v=v, kayit=kayit, kimlik=kimlik)


# ---------------------------------------------------------------------------
# EKLEME / GÜNCELLEME
# ---------------------------------------------------------------------------
@bp.route("/<varlik>/yeni", methods=["GET", "POST"])
def yeni(varlik):
    return _form(_varlik(varlik), None)


@bp.route("/<varlik>/<int:kimlik>/duzenle", methods=["GET", "POST"])
def duzenle(varlik, kimlik):
    return _form(_varlik(varlik), kimlik)


def _form(v: dict, kimlik: int | None):
    alanlar = v["alanlar"]
    formlar.secenekleri_yukle(alanlar)
    hatalar = {}

    if kimlik is None:
        degerler = {a["ad"]: a.get("varsayilan") for a in alanlar}
    else:
        kolonlar = ", ".join(a["ad"] for a in alanlar)
        degerler = db.tek_satir(
            f"SELECT {kolonlar} FROM {v['tablo']} WHERE {v['pk']} = ?;", [kimlik])
        if not degerler:
            abort(404)

    if request.method == "POST":
        degerler, hatalar = formlar.dogrula(alanlar, request.form)
        if not hatalar:
            params = [degerler[a["ad"]] for a in alanlar]
            try:
                if kimlik is None:
                    kimlik = db.ekle(ekleme_sql(v), params)                 # INSERT
                    mesaj = f"{v['tekil']} eklendi."
                else:
                    db.calistir(guncelleme_sql(v), params + [kimlik])       # UPDATE
                    mesaj = f"{v['tekil']} güncellendi."
                db.onayla()
                flash(mesaj, "success")
                return redirect(url_for("varlik.detay", varlik=v["anahtar"], kimlik=kimlik))
            except pyodbc.Error as hata:
                db.geri_al()
                flash(db.hata_mesaji(hata), "danger")
        else:
            flash("Form gönderilemedi: lütfen işaretli alanları düzeltin.", "danger")

    return render_template("varlik_form.html", v=v, alanlar=alanlar, degerler=degerler,
                           hatalar=hatalar, kimlik=kimlik)


# ---------------------------------------------------------------------------
# SİLME
# ---------------------------------------------------------------------------
@bp.route("/<varlik>/<int:kimlik>/sil", methods=["POST"])
def sil(varlik, kimlik):
    v = _varlik(varlik)
    try:
        silinen = db.calistir(silme_sql(v), [kimlik])                       # DELETE
        db.onayla()
        if silinen:
            flash(f"{v['tekil']} silindi.", "success")
        else:
            flash("Silinecek kayıt bulunamadı.", "warning")
    except pyodbc.Error as hata:
        db.geri_al()
        flash(db.hata_mesaji(hata), "danger")
        return redirect(url_for("varlik.detay", varlik=varlik, kimlik=kimlik))
    return redirect(url_for("varlik.liste", varlik=varlik))
