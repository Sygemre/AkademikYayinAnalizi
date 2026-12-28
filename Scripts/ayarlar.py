"""
ayarlar.py - Veri toplama / temizleme / aktarım betiklerinin ortak ayarları.

Şifre veya API anahtarı İÇERMEZ. Veritabanı bağlantısı Windows kimlik
doğrulaması (Trusted_Connection) ile yapılır; farklı bir sunucu kullanılacaksa
ortam değişkenleri (AYA_DB_SERVER, AYA_DB_NAME, ...) ile değiştirilebilir.
"""
import os
from pathlib import Path

# --- Klasörler -------------------------------------------------------------
PROJE_KOK = Path(__file__).resolve().parent.parent
DATA_DIR = PROJE_KOK / "Data"
HAM_DIR = DATA_DIR / "ham"        # API'den gelen ham JSON dosyaları
TEMIZ_DIR = DATA_DIR / "temiz"    # temizlenmiş, tablo bazlı CSV dosyaları

# --- Veri kaynakları -------------------------------------------------------
OPENALEX_API = "https://api.openalex.org"
DUNYA_BANKASI_API = "https://api.worldbank.org/v2"
# Kişisel bilgi içermeyen genel bir istemci adı kullanılır.
USER_AGENT = "AkademikYayinAnalizi-DonemProjesi/1.0"

# --- Veri seti kapsamı (iş kuralı: sistem kapsamı) -------------------------
ULKE_FILTRESI = "TR"           # en az bir yazarı Türkiye adresli yayınlar
YIL_BASLANGIC = 2016
YIL_BITIS = 2025
YAYIN_TURLERI = "article|review"
EN_FAZLA_YAZAR = 20            # yazar listesi kesilmiş dev iş birlikleri hariç
ORNEKLEM_BOYUTU = 3000         # rastgele örneklem büyüklüğü
ORNEKLEM_TOHUMU = 42           # tekrarlanabilirlik için sabit tohum (seed)
SAYFA_BOYUTU = 200

# OpenAlex'ten istenen alanlar (gereksiz veri indirmemek için)
WORKS_SELECT = ",".join([
    "id", "doi", "title", "publication_date", "type", "language",
    "cited_by_count", "referenced_works_count", "is_retracted",
    "open_access", "apc_paid", "primary_location", "best_oa_location",
    "authorships", "topics", "keywords", "counts_by_year",
])

# --- Veritabanı ------------------------------------------------------------
DB_DRIVER = os.environ.get("AYA_DB_DRIVER", "ODBC Driver 18 for SQL Server")
DB_SERVER = os.environ.get("AYA_DB_SERVER", r"localhost\SQLEXPRESS")
DB_NAME = os.environ.get("AYA_DB_NAME", "AkademikYayinDB")
DB_USER = os.environ.get("AYA_DB_USER", "")        # boş ise Windows kimliği
DB_PASSWORD = os.environ.get("AYA_DB_PASSWORD", "")


def baglanti_metni(veritabani: str | None = None) -> str:
    """pyodbc için bağlantı metnini üretir."""
    parcalar = [
        f"DRIVER={{{DB_DRIVER}}}",
        f"SERVER={DB_SERVER}",
        f"DATABASE={veritabani or DB_NAME}",
        "TrustServerCertificate=yes",
    ]
    if DB_USER:
        parcalar += [f"UID={DB_USER}", f"PWD={DB_PASSWORD}"]
    else:
        parcalar.append("Trusted_Connection=yes")
    return ";".join(parcalar)
