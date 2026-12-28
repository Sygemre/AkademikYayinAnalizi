"""
rotalar/veri_aktarimi.py - Veri kaynakları, otomatik aktarım ve veri kalitesi.

    GET  /veri-aktarimi            kaynaklar, tablo kayıt sayıları, aktarım günlüğü, kalite özeti
    POST /veri-aktarimi/guncelle   OpenAlex'ten yeni kayıt çeker ve atıfları yeniler

Güncelleme işlemi Scripts/periyodik_guncelleme.py modülünü kullanır; yani
komut satırından çalışan betik ile bu ekrandaki düğme aynı kodu çalıştırır.
"""
import sys
from pathlib import Path

from flask import Blueprint, flash, redirect, render_template, request, url_for

import db
import sorgular
from ortak import tam_sayi

bp = Blueprint("aktarim", __name__, url_prefix="/veri-aktarimi")

SCRIPTS_DIR = Path(__file__).resolve().parent.parent.parent / "Scripts"

SQL_TABLO_SAYILARI = """
SELECT t.name AS Tablo, SUM(p.rows) AS KayitSayisi
FROM sys.tables AS t
INNER JOIN sys.partitions AS p ON p.object_id = t.object_id AND p.index_id IN (0, 1)
GROUP BY t.name
ORDER BY KayitSayisi DESC, t.name;"""

SQL_KAYNAKLAR = """
SELECT k.KaynakAdi, k.KaynakURL, k.Lisans,
       CASE WHEN k.VeriKaynagiID = 2
            THEN CONCAT((SELECT COUNT(*) FROM dbo.Ulke), N' ülke, ',
                        (SELECT COUNT(*) FROM dbo.UlkeArGeGostergesi), N' Ar-Ge göstergesi')
            ELSE CONCAT((SELECT COUNT(*) FROM dbo.Yayin AS y
                          WHERE y.VeriKaynagiID = k.VeriKaynagiID), N' yayın')
       END AS Icerik,
       (SELECT MAX(a.BitisZamani) FROM dbo.VeriAktarimKaydi AS a
         WHERE a.Durum = N'Başarılı'
           AND (a.VeriKaynagiID = k.VeriKaynagiID
                OR a.Aciklama LIKE N'%' + k.KaynakAdi + N'%'))            AS SonAktarim
FROM dbo.VeriKaynagi AS k
ORDER BY k.VeriKaynagiID;"""

SQL_GUNLUK = """
SELECT TOP (25) a.AktarimID, k.KaynakAdi, a.BaslangicZamani, a.BitisZamani,
       DATEDIFF(SECOND, a.BaslangicZamani, a.BitisZamani) AS SureSn,
       a.CekilenKayit, a.EklenenKayit, a.GuncellenenKayit, a.AtlananTekrar, a.HataliKayit,
       a.Durum, a.Aciklama
FROM dbo.VeriAktarimKaydi AS a
INNER JOIN dbo.VeriKaynagi AS k ON k.VeriKaynagiID = a.VeriKaynagiID
ORDER BY a.AktarimID DESC;"""


@bp.route("")
def sayfa():
    kalite_sorgusu = next(s for s in sorgular.SORGULAR if s["ad"].startswith("Veri kalitesi denetimi"))
    tablolar = db.sorgula(SQL_TABLO_SAYILARI)
    return render_template(
        "veri_aktarimi.html",
        kaynaklar=db.sorgula(SQL_KAYNAKLAR),
        tablolar=tablolar,
        toplam_kayit=sum(t["KayitSayisi"] for t in tablolar),
        gunluk=db.sorgula(SQL_GUNLUK),
        kalite=db.sorgula(kalite_sorgusu["sql"]),
        kalite_no=kalite_sorgusu["no"])


@bp.route("/guncelle", methods=["POST"])
def guncelle():
    yeni = tam_sayi(request.form.get("yeni"), 25, 0, 100)
    atif = tam_sayi(request.form.get("atif"), 50, 0, 200)
    if str(SCRIPTS_DIR) not in sys.path:
        sys.path.insert(0, str(SCRIPTS_DIR))
    try:
        import periyodik_guncelleme
        s = periyodik_guncelleme.guncelle(yeni, atif)
        flash(f"Aktarım #{s['aktarim_id']} tamamlandı: OpenAlex'ten {s['cekilen']} yayın çekildi, "
              f"{s['eklenen']} yeni kayıt eklendi, {s['atlanan_tekrar']} kayıt zaten var olduğu için "
              f"atlandı, {s['hatali']} hatalı kayıt elendi; {s['guncellenen']} yayının atıf bilgisi "
              f"yenilendi.", "success")
    except Exception as hata:                       # ağ hatası, API hatası vb.
        flash("Güncelleme tamamlanamadı (internet bağlantısını kontrol edin): "
              f"{str(hata)[:200]}", "danger")
    return redirect(url_for("aktarim.sayfa"))
