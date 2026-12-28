"""
ortak.py - Birden çok ekranın kullandığı küçük yardımcılar
(sayfalama, CSV dışa aktarma, güvenli sayı okuma).
"""
import csv
import io
from datetime import date, datetime

from flask import Response, request

import config


def tam_sayi(deger, varsayilan=None, en_az=None, en_cok=None):
    """Metni tam sayıya çevirir; çevrilemezse varsayılanı döndürür."""
    try:
        sayi = int(str(deger).strip())
    except (TypeError, ValueError):
        return varsayilan
    if en_az is not None:
        sayi = max(sayi, en_az)
    if en_cok is not None:
        sayi = min(sayi, en_cok)
    return sayi


def sayfalama(toplam: int) -> dict:
    """İstekteki ?sayfa= değerine göre sayfalama bilgisini hesaplar."""
    boyut = config.SAYFA_BOYUTU
    sayfa_sayisi = max(1, -(-toplam // boyut))
    sayfa = tam_sayi(request.args.get("sayfa"), 1, 1, sayfa_sayisi)
    return {
        "sayfa": sayfa,
        "sayfa_sayisi": sayfa_sayisi,
        "toplam": toplam,
        "atla": (sayfa - 1) * boyut,
        "boyut": boyut,
        "ilk": (sayfa - 1) * boyut + 1 if toplam else 0,
        "son": min(sayfa * boyut, toplam),
    }


def csv_yanit(kolonlar: list[str], satirlar: list, dosya_adi: str) -> Response:
    """Sorgu sonucunu Excel ile uyumlu (UTF-8 BOM, ';' ayraçlı) CSV olarak indirir."""
    tampon = io.StringIO()
    yazici = csv.writer(tampon, delimiter=";")
    yazici.writerow(kolonlar)
    for satir in satirlar:
        yazici.writerow([_csv_degeri(d) for d in satir])
    return Response(
        "﻿" + tampon.getvalue(),
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{dosya_adi}.csv"'},
    )


def _csv_degeri(deger):
    if deger is None:
        return ""
    if isinstance(deger, float):
        return str(deger).replace(".", ",")          # Türkçe Excel ondalık ayracı
    if isinstance(deger, (datetime, date)):
        return deger.isoformat(sep=" ") if isinstance(deger, datetime) else deger.isoformat()
    return deger
