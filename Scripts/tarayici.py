"""
tarayici.py - HTML'den PDF ve ekran görüntüsü üretmek için ortak yardımcı.

Bilgisayarda kurulu Microsoft Edge (veya Chrome) "headless" (penceresiz)
kipte çalıştırılır; ek bir kütüphane gerekmez. ER diyagramı, proje raporu ve
ekran görüntüleri bu yardımcıyla üretilir.
"""
import subprocess
import tempfile
import time
from pathlib import Path

ADAYLAR = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
]


def tarayici_yolu() -> str | None:
    return next((t for t in ADAYLAR if Path(t).exists()), None)


def _calistir(secenekler: list[str], adres: str, cikti: Path, bekleme: int) -> bool:
    """Tarayıcıyı çalıştırır ve çıktı dosyası yazılıp boyutu sabitlenene kadar bekler."""
    tarayici = tarayici_yolu()
    if not tarayici:
        print("Edge/Chrome bulunamadı; çıktı üretilemedi:", cikti.name)
        return False
    if cikti.exists():
        cikti.unlink()
    profil = Path(tempfile.gettempdir()) / "aya-tarayici-profili"      # açık tarayıcı penceresinden bağımsız çalışır
    subprocess.run([tarayici, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
                    f"--user-data-dir={profil}", *secenekler, adres],
                   capture_output=True, timeout=bekleme + 60)
    onceki = -1
    for _ in range(bekleme * 2):                     # tarayıcı dosyayı arka planda yazabilir
        if cikti.exists():
            boyut = cikti.stat().st_size
            if boyut > 0 and boyut == onceki:
                return True
            onceki = boyut
        time.sleep(0.5)
    return cikti.exists()


def pdf_yazdir(kaynak: Path | str, pdf: Path, bekleme: int = 60) -> bool:
    """HTML dosyasını (veya adresini) PDF olarak yazdırır. Sayfa boyutu HTML'deki @page kuralından gelir."""
    adres = kaynak if isinstance(kaynak, str) else Path(kaynak).resolve().as_uri()
    return _calistir(["--no-pdf-header-footer", "--virtual-time-budget=8000", f"--print-to-pdf={pdf}"],
                     adres, pdf, bekleme)


def ekran_goruntusu(adres: str, png: Path, genislik: int = 1440, yukseklik: int = 900, bekleme: int = 40) -> bool:
    """Verilen adresin ekran görüntüsünü PNG olarak kaydeder (grafiklerin çizilmesi için kısa süre bekler)."""
    return _calistir([f"--window-size={genislik},{yukseklik}", "--virtual-time-budget=6000",
                      "--force-device-scale-factor=1", f"--screenshot={png}"], adres, png, bekleme)
