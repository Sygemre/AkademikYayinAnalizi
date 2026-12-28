"""
config.py - Web uygulamasının ayarları.

Şifre / API anahtarı içermez. Varsayılan olarak yerel SQL Server Express'e
Windows kimlik doğrulaması ile bağlanır. Farklı bir sunucu için ortam
değişkenleri kullanılır (bkz. .env.example ve README.md).
"""
import os
import secrets

DB_DRIVER = os.environ.get("AYA_DB_DRIVER", "ODBC Driver 18 for SQL Server")
DB_SERVER = os.environ.get("AYA_DB_SERVER", r"localhost\SQLEXPRESS")
DB_NAME = os.environ.get("AYA_DB_NAME", "AkademikYayinDB")
DB_USER = os.environ.get("AYA_DB_USER", "")          # boş ise Windows kimliği kullanılır
DB_PASSWORD = os.environ.get("AYA_DB_PASSWORD", "")

# Oturum çerezlerini (bilgilendirme mesajları ve CSRF belirteci) imzalayan anahtar. Depoda sabit bir anahtar
# tutulmaz: ortam değişkeni verilmemişse uygulama her açılışta rastgele bir anahtar üretir.
SECRET_KEY = os.environ.get("AYA_SECRET_KEY") or secrets.token_hex(32)

SAYFA_BOYUTU = 25            # listelerde sayfa başına kayıt
SORGU_SATIR_SINIRI = 1000    # sorgu panelinde ekranda gösterilecek en fazla satır
PROJE_ADI = "Akademik Yayın Analiz Platformu"


def baglanti_metni() -> str:
    """pyodbc bağlantı metnini üretir."""
    parcalar = [
        f"DRIVER={{{DB_DRIVER}}}",
        f"SERVER={DB_SERVER}",
        f"DATABASE={DB_NAME}",
        "TrustServerCertificate=yes",
    ]
    if DB_USER:
        parcalar += [f"UID={DB_USER}", f"PWD={DB_PASSWORD}"]
    else:
        parcalar.append("Trusted_Connection=yes")
    return ";".join(parcalar)
