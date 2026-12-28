"""
ekran_goruntuleri_al.py - Rapor ve README için uygulama ekran görüntülerini alır.

Uygulama çalışırken (python SourceCode/app.py) çağrılır; her sayfa penceresiz
tarayıcıda açılır ve Docs/ekran_goruntuleri/ klasörüne PNG olarak kaydedilir.

Kullanım:
    python ekran_goruntuleri_al.py [http://127.0.0.1:5000]
"""
import sys
from pathlib import Path

from tarayici import ekran_goruntusu

HEDEF = Path(__file__).resolve().parent.parent / "Docs" / "ekran_goruntuleri"

# (dosya adı, adres, pencere yüksekliği)
SAYFALAR = [
    ("01_dashboard", "/", 3250),
    ("02_dashboard_filtreli", "/?ana_alan=4&erisim=Alt%C4%B1n&bas=2020", 1150),
    ("03_yayin_listesi", "/yayinlar?q=cancer&sira=atif", 1250),
    ("04_yayin_ayrintisi", "/yayinlar/{yayin}", 1330),
    ("05_yayin_formu", "/yayinlar/yeni", 760),
    ("06_kurum_listesi", "/yonetim/kurumlar?ulke=TR", 1150),
    ("07_yazar_ayrintisi", "/yonetim/yazarlar/{yazar}", 720),
    ("08_sorgu_paneli", "/sorgular", 1500),
    ("09_sorgu_calistirma", "/sorgular/38?calistir=1", 1060),
    ("10_veri_isleme_komutlari", "/sorgular/veri-degistirme", 1400),
    ("11_rapor_kurum_karnesi", "/raporlar/kurum", 1620),
    ("12_rapor_donem_karsilastirma", "/raporlar/donem", 1500),
    ("13_rapor_alan", "/raporlar/alan", 1640),
    ("14_is_kurallari", "/is-kurallari#tumunu-dene", 2300),
    ("15_veri_aktarimi", "/veri-aktarimi", 1120),
    ("16_bos_sonuc", "/yayinlar?q=zzzyokboylebirkayit", 520),
]

if __name__ == "__main__":
    kok = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:5000").rstrip("/")
    ornek = {a.split("=")[0].lstrip("-"): a.split("=")[1] for a in sys.argv[2:] if "=" in a}
    HEDEF.mkdir(parents=True, exist_ok=True)
    for ad, yol, yukseklik in SAYFALAR:
        adres = kok + yol.format(yayin=ornek.get("yayin", "1"), yazar=ornek.get("yazar", "1"))
        tamam = ekran_goruntusu(adres, HEDEF / f"{ad}.png", 1440, yukseklik)
        print(("tamam  " if tamam else "ALINAMADI  ") + f"{ad}.png  <-  {adres}")
