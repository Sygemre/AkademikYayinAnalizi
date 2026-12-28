"""
formlar.py - Form alanı tanımları ve sunucu tarafı doğrulama.

Yönetim ekranlarındaki her form, alan tanımlarından (sözlük listesi) oluşur.
dogrula() kullanıcıdan gelen değerleri temizler, türüne çevirir ve iş
kurallarına göre denetler. Buradan geçen değerler veritabanına yine
parametreli sorgularla gönderilir; veritabanındaki kısıtlar (NOT NULL,
CHECK, UNIQUE, FK) son savunma hattıdır.

Alan türleri:
    metin   : tek satır metin          sayi   : tam sayı
    ondalik : ondalıklı sayı           tarih  : YYYY-AA-GG
    secim   : açılır liste             onay   : onay kutusu (1/0)
    ara     : yazarak aranan kayıt seçimi (gizli alanda kimlik taşınır)
"""
import re
from datetime import date

import db


def alan(ad, etiket, tip="metin", **ek) -> dict:
    """Form alanı tanımı üretir."""
    return {"ad": ad, "etiket": etiket, "tip": tip, **ek}


def secenekleri_yukle(alanlar: list[dict]) -> None:
    """'secim' türündeki alanların seçeneklerini veritabanından doldurur."""
    for a in alanlar:
        if a["tip"] == "secim" and a.get("secenek_sql"):
            kolonlar, satirlar = db.sorgula_tablo(a["secenek_sql"])
            a["secenekler"] = [(s[0], s[1]) for s in satirlar]


def dogrula(alanlar: list[dict], form) -> tuple[dict, dict]:
    """Form verisini doğrular.

    Dönen değer: (degerler, hatalar)
        degerler : {alan adı: temizlenmiş değer}  (boş alanlar None)
        hatalar  : {alan adı: hata mesajı}
    """
    degerler, hatalar = {}, {}
    for a in alanlar:
        ad, etiket, tip = a["ad"], a["etiket"], a["tip"]
        ham = (form.get(ad) or "").strip()

        if tip == "onay":
            degerler[ad] = 1 if ham in ("1", "on", "true") else 0
            continue

        if ham == "":
            degerler[ad] = None
            if a.get("zorunlu"):
                hatalar[ad] = f"{etiket} alanı zorunludur."
            continue

        try:
            if tip in ("sayi", "ara") or (tip == "secim" and a.get("deger_tipi") == "sayi"):
                deger = int(ham)
            elif tip == "ondalik":
                deger = float(ham.replace(",", "."))
            elif tip == "tarih":
                deger = date.fromisoformat(ham)
            else:
                deger = re.sub(r"\s+", " ", ham)
        except ValueError:
            hatalar[ad] = f"{etiket} için geçerli bir değer girin."
            degerler[ad] = ham
            continue

        if tip in ("sayi", "ondalik"):
            if a.get("en_az") is not None and deger < a["en_az"]:
                hatalar[ad] = f"{etiket} en az {a['en_az']} olabilir."
            elif a.get("en_cok") is not None and deger > a["en_cok"]:
                hatalar[ad] = f"{etiket} en çok {a['en_cok']} olabilir."
        elif tip == "tarih":
            if deger > date.today():
                hatalar[ad] = f"{etiket} bugünden ileri bir tarih olamaz."
            elif deger < date(1900, 1, 1):
                hatalar[ad] = f"{etiket} 01.01.1900'den önce olamaz."
        elif tip == "metin":
            if a.get("azami") and len(deger) > a["azami"]:
                hatalar[ad] = f"{etiket} en çok {a['azami']} karakter olabilir."
            elif a.get("en_az_uzunluk") and len(deger) < a["en_az_uzunluk"]:
                hatalar[ad] = f"{etiket} en az {a['en_az_uzunluk']} karakter olmalıdır."
            elif a.get("desen") and not re.fullmatch(a["desen"], deger):
                hatalar[ad] = a.get("desen_mesaji", f"{etiket} biçimi geçersiz.")
        elif tip == "secim" and a.get("secenekler") is not None:
            if str(deger) not in {str(s[0]) for s in a["secenekler"]}:
                hatalar[ad] = f"{etiket} için listeden bir değer seçin."

        degerler[ad] = deger
    return degerler, hatalar
