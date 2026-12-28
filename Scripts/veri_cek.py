"""
veri_cek.py - ADIM 1: Açık veri kaynaklarından ham veriyi otomatik çeker.

Kaynaklar
---------
1) OpenAlex REST API (https://api.openalex.org, lisans: CC0)
   - /works        : Türkiye adresli makaleler (rastgele, tohumlu örneklem)
   - /institutions : yayınlarda geçen kurumların ayrıntıları (şehir, koordinat)
2) Dünya Bankası REST API (https://api.worldbank.org/v2, lisans: CC BY 4.0)
   - /country                                  : ülke, bölge, gelir grubu
   - /country/all/indicator/GB.XPD.RSDV.GD.ZS  : Ar-Ge harcaması (% GSYH)

Çıktı: Data/ham/ altında JSON dosyaları. API anahtarı gerekmez.

Kullanım:  python veri_cek.py
"""
import json
import sys
import time

import requests

import ayarlar

oturum = requests.Session()
oturum.headers.update({"User-Agent": ayarlar.USER_AGENT})


def getir(url: str, params: dict | None = None, deneme: int = 5):
    """GET isteği atar; geçici hatalarda (429/5xx) bekleyip yeniden dener."""
    for i in range(1, deneme + 1):
        try:
            yanit = oturum.get(url, params=params, timeout=60)
            if yanit.status_code == 200:
                return yanit.json()
            if yanit.status_code in (429, 500, 502, 503, 504):
                bekle = 2 ** i
                print(f"  ! HTTP {yanit.status_code}, {bekle} sn sonra tekrar denenecek")
                time.sleep(bekle)
                continue
            yanit.raise_for_status()
        except requests.RequestException as hata:
            print(f"  ! Bağlantı hatası ({hata}); deneme {i}/{deneme}")
            time.sleep(2 ** i)
    raise RuntimeError(f"İstek başarısız: {url}")


def kaydet(veri, dosya_adi: str):
    ayarlar.HAM_DIR.mkdir(parents=True, exist_ok=True)
    yol = ayarlar.HAM_DIR / dosya_adi
    with open(yol, "w", encoding="utf-8") as f:
        json.dump(veri, f, ensure_ascii=False)
    return yol


def yayin_filtresi() -> str:
    """Veri setinin kapsamını belirleyen OpenAlex filtresi."""
    return ",".join([
        f"institutions.country_code:{ayarlar.ULKE_FILTRESI}",
        f"publication_year:{ayarlar.YIL_BASLANGIC}-{ayarlar.YIL_BITIS}",
        f"type:{ayarlar.YAYIN_TURLERI}",
        "has_doi:true",
        "is_retracted:false",
        "is_paratext:false",
        f"authors_count:<{ayarlar.EN_FAZLA_YAZAR + 1}",
    ])


def openalex_yayinlari_cek() -> list[dict]:
    """Rastgele (tohumlu) örneklemi sayfa sayfa indirir."""
    toplam_sayfa = -(-ayarlar.ORNEKLEM_BOYUTU // ayarlar.SAYFA_BOYUTU)
    tum_yayinlar = []
    for sayfa in range(1, toplam_sayfa + 1):
        veri = getir(f"{ayarlar.OPENALEX_API}/works", {
            "filter": yayin_filtresi(),
            "sample": ayarlar.ORNEKLEM_BOYUTU,
            "seed": ayarlar.ORNEKLEM_TOHUMU,
            "select": ayarlar.WORKS_SELECT,
            "per-page": ayarlar.SAYFA_BOYUTU,
            "page": sayfa,
        })
        sonuc = veri.get("results", [])
        kaydet(sonuc, f"openalex_yayinlar_s{sayfa:02d}.json")
        tum_yayinlar.extend(sonuc)
        print(f"  yayınlar: sayfa {sayfa}/{toplam_sayfa} -> {len(sonuc)} kayıt")
        if not sonuc:
            break
        time.sleep(0.4)
    return tum_yayinlar


def openalex_kurumlari_cek(yayinlar: list[dict]) -> int:
    """Yayınlarda geçen kurumların ayrıntılarını 100'erli gruplar hâlinde çeker."""
    kurum_idleri = set()
    for y in yayinlar:
        for ys in y.get("authorships") or []:
            for k in ys.get("institutions") or []:
                if k.get("id"):
                    kurum_idleri.add(k["id"].rsplit("/", 1)[-1])
    kurum_idleri = sorted(kurum_idleri)
    kurumlar = []
    for i in range(0, len(kurum_idleri), 100):
        grup = kurum_idleri[i:i + 100]
        veri = getir(f"{ayarlar.OPENALEX_API}/institutions", {
            "filter": "openalex:" + "|".join(grup),
            "select": "id,display_name,ror,country_code,type,homepage_url,geo",
            "per-page": 100,
        })
        kurumlar.extend(veri.get("results", []))
        print(f"  kurumlar: {min(i + 100, len(kurum_idleri))}/{len(kurum_idleri)}")
        time.sleep(0.4)
    kaydet(kurumlar, "openalex_kurumlar.json")
    return len(kurumlar)


def dunya_bankasi_cek() -> tuple[int, int]:
    """Ülke listesi ve Ar-Ge harcaması göstergesini çeker."""
    ulkeler = getir(f"{ayarlar.DUNYA_BANKASI_API}/country",
                    {"format": "json", "per_page": 400})
    kaydet(ulkeler[1], "dunyabankasi_ulkeler.json")

    gosterge, sayfa = [], 1
    while True:
        veri = getir(
            f"{ayarlar.DUNYA_BANKASI_API}/country/all/indicator/GB.XPD.RSDV.GD.ZS",
            {"format": "json", "per_page": 5000, "date": "2015:2024", "page": sayfa})
        gosterge.extend(veri[1] or [])
        if sayfa >= veri[0].get("pages", 1):
            break
        sayfa += 1
    kaydet(gosterge, "dunyabankasi_arge.json")
    return len(ulkeler[1]), len(gosterge)


def main():
    print("1) OpenAlex yayınları çekiliyor...")
    yayinlar = openalex_yayinlari_cek()
    print(f"   toplam {len(yayinlar)} ham yayın kaydı")

    print("2) OpenAlex kurum ayrıntıları çekiliyor...")
    print(f"   toplam {openalex_kurumlari_cek(yayinlar)} kurum")

    print("3) Dünya Bankası ülke ve Ar-Ge verileri çekiliyor...")
    u, g = dunya_bankasi_cek()
    print(f"   {u} ülke/bölge satırı, {g} gösterge satırı")
    print("Bitti. Ham dosyalar:", ayarlar.HAM_DIR)


if __name__ == "__main__":
    sys.exit(main())
