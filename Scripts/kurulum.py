"""
kurulum.py - Veritabanını sıfırdan kurar ve depodaki temiz veriyi yükler.

Adımlar
-------
1. Scripts/sql/01_sema.sql      : veritabanı, tablolar, kısıtlar, indeksler, tetikleyici
2. Scripts/sql/02_gorunumler.sql: görünümler
3. veri_aktar.py                : Data/temiz/*.csv dosyalarındaki kayıtların aktarılması

Betik tekrar çalıştırılabilir: var olan tablolar yeniden oluşturulmaz, var
olan kayıtlar yeniden eklenmez. İnternet bağlantısı gerekmez (veri depodadır).
Farklı bir sunucu ya da veritabanı adı için AYA_DB_SERVER / AYA_DB_NAME ortam
değişkenleri kullanılır (bkz. ayarlar.py).

Kullanım:
    python kurulum.py
"""
import re
import sys
from pathlib import Path

import pyodbc

import ayarlar
import veri_aktar

SQL_KLASORU = Path(__file__).resolve().parent / "sql"


def sql_dosyasini_calistir(baglanti: pyodbc.Connection, dosya: Path) -> int:
    """SQL dosyasını GO satırlarından toplu işlere bölerek çalıştırır; toplu iş sayısını döner."""
    metin = dosya.read_text(encoding="utf-8")
    if ayarlar.DB_NAME != "AkademikYayinDB":            # farklı bir veritabanı adı istenmişse
        metin = metin.replace("AkademikYayinDB", ayarlar.DB_NAME)
    isler = [b.strip() for b in re.split(r"^\s*GO\s*$", metin, flags=re.M | re.I) if b.strip()]
    imlec = baglanti.cursor()
    for toplu in isler:
        imlec.execute(toplu)
        while imlec.nextset():
            pass
    return len(isler)


def main() -> int:
    try:
        baglanti = pyodbc.connect(ayarlar.baglanti_metni("master"), autocommit=True)
    except pyodbc.Error as hata:
        print(f"SQL Server'a bağlanılamadı ({ayarlar.DB_SERVER}). Sunucu adını ve ODBC sürücüsünü kontrol edin.\n{hata}")
        return 1
    for dosya in ("01_sema.sql", "02_gorunumler.sql"):
        adet = sql_dosyasini_calistir(baglanti, SQL_KLASORU / dosya)
        print(f"{dosya}: {adet} toplu iş çalıştı.")
    baglanti.close()
    print(f"Veritabanı hazır: {ayarlar.DB_SERVER} / {ayarlar.DB_NAME}\n")
    return veri_aktar.main() or 0


if __name__ == "__main__":
    sys.exit(main())
