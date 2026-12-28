"""
app.py - Akademik Yayın Analiz Platformu (Flask uygulaması).

Çalıştırma:
    python app.py              ->  http://127.0.0.1:5000

Yapı:
    config.py            ayarlar (veritabanı bağlantısı)
    db.py                veritabanı erişim katmanı (parametreli sorgular, hata çevirisi)
    sorgular.py          SQL sorgu kataloğu (SELECT / analiz sorguları)
    varlik_tanimlari.py  yönetim ekranlarının tanımları
    formlar.py           form doğrulama
    rotalar/             ekranlar (dashboard, yayınlar, yönetim, sorgu paneli,
                         raporlar, iş kuralları, veri aktarımı)
    templates/, static/  arayüz
"""
import hmac
import os
import secrets
from datetime import date, datetime

import pyodbc
from flask import Flask, abort, render_template, request, session, url_for

import config
import db
from rotalar import dashboard, is_kurallari, raporlar, sorgu_paneli, varliklar, veri_aktarimi, yayinlar
from varlik_tanimlari import VARLIKLAR


def uygulama_olustur() -> Flask:
    app = Flask(__name__)
    app.config["SECRET_KEY"] = config.SECRET_KEY
    app.config["JSON_AS_ASCII"] = False
    app.teardown_appcontext(db.kapat)

    for modul in (dashboard, yayinlar, varliklar, sorgu_paneli, raporlar, is_kurallari, veri_aktarimi):
        app.register_blueprint(modul.bp)

    # --- Şablonlarda kullanılan biçimlendirme süzgeçleri -------------------
    @app.template_filter("sayi")
    def sayi(deger, ondalik=0):
        """1234567.5 -> 1.234.567,5 (Türkçe sayı biçimi)."""
        if deger is None:
            return "–"
        try:
            metin = f"{float(deger):,.{ondalik}f}"
        except (TypeError, ValueError):
            return deger
        return metin.replace(",", "X").replace(".", ",").replace("X", ".")

    @app.template_filter("tarih")
    def tarih(deger, saat=False):
        if deger is None:
            return "–"
        if isinstance(deger, datetime):
            return deger.strftime("%d.%m.%Y %H:%M" if saat else "%d.%m.%Y")
        if isinstance(deger, date):
            return deger.strftime("%d.%m.%Y")
        return deger

    @app.template_filter("hucre")
    def hucre(deger):
        """Sorgu sonuç tablosundaki bir hücreyi türüne göre biçimlendirir."""
        if deger is None:
            return "–"
        if isinstance(deger, bool):
            return "Evet" if deger else "Hayır"
        if isinstance(deger, float):
            return sayi(deger, 0 if deger == int(deger) and abs(deger) >= 1000 else 2)
        if isinstance(deger, (datetime, date)):
            return tarih(deger, saat=isinstance(deger, datetime))
        return deger

    @app.context_processor
    def ortak_degiskenler():
        return {"proje_adi": config.PROJE_ADI, "varliklar": VARLIKLAR,
                "veritabani": f"{config.DB_SERVER} / {config.DB_NAME}"}

    # --- Şablon yardımcıları -----------------------------------------------
    def bu_sayfa(**yeni):
        """Geçerli sayfanın adresini, verilen sorgu parametreleri değiştirilmiş olarak üretir
        (sayfalama ve sıralama bağlantılarında filtreler korunur)."""
        args = request.args.to_dict()
        args.update(yeni)
        args = {k: v for k, v in args.items() if v not in (None, "")}
        return url_for(request.endpoint, **(request.view_args or {}), **args)

    def csrf_token():
        """Formlara eklenen tek kullanımlık oturum anahtarı (CSRF koruması)."""
        if "csrf" not in session:
            session["csrf"] = secrets.token_hex(16)
        return session["csrf"]

    app.jinja_env.globals.update(
        bu_sayfa=bu_sayfa, csrf_token=csrf_token,
        # Erişim türlerinin sabit renkleri: renk her ekranda aynı türü gösterir
        erisim_renkleri={"Elmas": "#257de0", "Altın": "#f2a600", "Hibrit": "#6a4ce2",
                         "Yeşil": "#00b894", "Bronz": "#f47230", "Kapalı": "#9aa3af"})

    @app.before_request
    def csrf_denetimi():
        """Veri değiştiren (POST) isteklerde formdaki anahtar oturumdakiyle eşleşmelidir."""
        if request.method == "POST":
            beklenen = session.get("csrf", "")
            gelen = request.form.get("csrf") or request.headers.get("X-CSRF-Token", "")
            if not beklenen or not hmac.compare_digest(beklenen, gelen):
                abort(400)

    # --- Hata sayfaları ----------------------------------------------------
    @app.errorhandler(404)
    def bulunamadi(_hata):
        return render_template("hata.html", kod=404, baslik="Sayfa veya kayıt bulunamadı",
                               mesaj="Aradığınız kayıt silinmiş ya da adres hatalı olabilir."), 404

    @app.errorhandler(400)
    def gecersiz_istek(_hata):
        return render_template("hata.html", kod=400, baslik="Geçersiz istek",
                               mesaj="Gönderilen değerler işlenemedi ya da oturum süresi doldu. Sayfayı yenileyip tekrar deneyin."), 400

    @app.errorhandler(pyodbc.Error)
    def veritabani_hatasi(hata):
        app.logger.error("Veritabanı hatası: %s", hata)
        return render_template("hata.html", kod=500, baslik="Veritabanı hatası",
                               mesaj=db.hata_mesaji(hata)), 500

    @app.errorhandler(500)
    def sunucu_hatasi(_hata):
        return render_template("hata.html", kod=500, baslik="Beklenmeyen bir hata oluştu",
                               mesaj="İşlem tamamlanamadı. Lütfen tekrar deneyin."), 500

    return app


app = uygulama_olustur()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 5000)),
            debug=os.environ.get("AYA_DEBUG") == "1")
