"""
veri_temizle.py - ADIM 2: Ham JSON verisini temizler, doğrular ve ilişkisel
tablo yapısına (CSV) dönüştürür.

Yapılan işlemler
----------------
* Tekrarlanan kayıtların ayıklanması (aynı OpenAlex kimliği / aynı DOI)
* Eksik veya geçersiz zorunlu alanların elenmesi (başlık, tarih)
* Metin temizliği (HTML etiketleri, fazla boşluk, "SOYAD, Ad" -> "Ad SOYAD")
* Biçim doğrulama (DOI, ORCID, ISSN); hatalı değerler NULL yapılır
* Aynı ORCID'e sahip yazar kayıtlarının tek yazarda birleştirilmesi
* Bir yayında iki kez geçen yazarın teke indirilmesi, sıra numaralarının
  yeniden üretilmesi
* İki farklı kaynağın birleştirilmesi: OpenAlex ülke kodları <-> Dünya Bankası
  ülke / bölge / gelir grubu / Ar-Ge göstergesi
* Kod ve adların Türkçeleştirilmesi (sozlukler.py)

Çıktı: Data/temiz/*.csv  ve  Data/temiz/kalite_raporu.json

Kullanım:  python veri_temizle.py
"""
import csv
import html
import json
import re
import sys
from collections import Counter
from datetime import date

import ayarlar
import sozlukler

DOI_DESENI = re.compile(r"^10\.\S+/\S+$")
ORCID_DESENI = re.compile(r"^\d{4}-\d{4}-\d{4}-\d{3}[\dX]$")
ISSN_DESENI = re.compile(r"^\d{4}-\d{3}[\dX]$")


# --------------------------------------------------------------------------
# Küçük yardımcılar
# --------------------------------------------------------------------------
def kisa_kimlik(url: str | None) -> str | None:
    """'https://openalex.org/W123' -> 'W123'"""
    return url.rsplit("/", 1)[-1] if url else None


def metin_temizle(deger: str | None, azami: int) -> str | None:
    """HTML etiketlerini ve fazla boşlukları temizler, uzunluğu sınırlar."""
    if not deger:
        return None
    deger = html.unescape(deger)
    deger = re.sub(r"<[^>]+>", "", deger)
    deger = re.sub(r"\s+", " ", deger).strip()
    return deger[:azami] or None


def ad_temizle(ad: str | None) -> str | None:
    """Yazar adını düzenler; 'ÇAKIR, Mustafa' biçimini 'Mustafa ÇAKIR' yapar."""
    ad = metin_temizle(ad, 150)
    if ad and ad.count(",") == 1:
        soyad, isim = (p.strip() for p in ad.split(","))
        if soyad and isim:
            ad = f"{isim} {soyad}"
    return ad


def doi_temizle(doi: str | None) -> str | None:
    if not doi:
        return None
    doi = re.sub(r"^https?://(dx\.)?doi\.org/", "", doi.strip(), flags=re.I).lower()
    return doi if DOI_DESENI.match(doi) and len(doi) <= 200 else None


def orcid_temizle(orcid: str | None) -> str | None:
    if not orcid:
        return None
    orcid = orcid.rsplit("/", 1)[-1].upper()
    return orcid if ORCID_DESENI.match(orcid) else None


def issn_temizle(issn: str | None) -> str | None:
    if not issn:
        return None
    issn = issn.strip().upper()
    return issn if ISSN_DESENI.match(issn) else None


def skor(deger) -> float | None:
    if deger is None:
        return None
    return round(min(max(float(deger), 0.0), 1.0), 4)


# --------------------------------------------------------------------------
# Ülke / bölge / Ar-Ge (Dünya Bankası)
# --------------------------------------------------------------------------
def temizle_ulkeler(wb_ulkeler: list[dict], wb_arge: list[dict],
                    kullanilan_kodlar: set[str]) -> dict:
    """Dünya Bankası ülke listesini temizler ve Türkçeleştirir."""
    bolgeler, ulkeler, iso3_iso2 = set(), {}, {}

    for u in wb_ulkeler:
        bolge_en = (u.get("region") or {}).get("value", "").strip()
        if bolge_en == "Aggregates":          # "Dünya", "AB" gibi toplam satırları ülke değildir
            continue
        kod = (u.get("iso2Code") or "").upper()
        if not re.fullmatch(r"[A-Z]{2}", kod):
            continue
        bolge_tr = next((tr for en, tr in sozlukler.BOLGELER.items()
                         if bolge_en.startswith(en)), None)
        if bolge_tr:
            bolgeler.add(bolge_tr)
        gelir = sozlukler.GELIR_GRUPLARI.get((u.get("incomeLevel") or {}).get("value", "").strip())
        ulkeler[kod] = {
            "UlkeKodu": kod,
            "UlkeAdi": sozlukler.ULKE_ADLARI.get(kod, u["name"].strip()),
            "BolgeAdi": bolge_tr,
            "GelirGrubu": gelir,
        }
        iso3_iso2[u["id"]] = kod

    # Dünya Bankası'nda olmayıp yayın verisinde geçen ülkeler
    for kod in sorted(kullanilan_kodlar - ulkeler.keys()):
        ad, bolge, gelir = sozlukler.EK_ULKELER.get(
            kod, (sozlukler.ULKE_ADLARI.get(kod, kod), None, None))
        if bolge:
            bolgeler.add(bolge)
        ulkeler[kod] = {"UlkeKodu": kod, "UlkeAdi": ad, "BolgeAdi": bolge, "GelirGrubu": gelir}

    # Ar-Ge göstergesi: yalnızca değeri olan ve ülkesi tanımlı satırlar
    arge, gorulen = [], set()
    for g in wb_arge:
        kod = iso3_iso2.get(g.get("countryiso3code"))
        if not kod or g.get("value") is None:
            continue
        anahtar = (kod, int(g["date"]))
        if anahtar in gorulen:
            continue
        gorulen.add(anahtar)
        arge.append({"UlkeKodu": kod, "Yil": int(g["date"]),
                     "ArGeHarcamaOrani": round(float(g["value"]), 2)})

    return {
        "bolgeler": [{"BolgeAdi": b} for b in sorted(bolgeler)],
        "ulkeler": sorted(ulkeler.values(), key=lambda x: x["UlkeKodu"]),
        "ulke_arge": sorted(arge, key=lambda x: (x["UlkeKodu"], x["Yil"])),
    }


# --------------------------------------------------------------------------
# Yayınlar ve bağlı tablolar (OpenAlex)
# --------------------------------------------------------------------------
def temizle_yayinlar(ham_yayinlar: list[dict],
                     kurum_ayrintilari: dict[str, dict] | None = None) -> tuple[dict, dict]:
    """Ham OpenAlex yayın listesini tablo satırlarına dönüştürür.

    Dönen değer: (tablolar, kalite_raporu)
    """
    kurum_ayrintilari = kurum_ayrintilari or {}
    rapor = Counter(ham_kayit=len(ham_yayinlar))
    bugun = date.today().isoformat()

    t = {ad: [] for ad in (
        "yayinlar", "acik_erisim", "yayin_yazar", "yayin_yazar_kurum",
        "yayin_konu", "yayin_anahtar_kelime", "yayin_yillik_atif")}
    ana_alanlar, alanlar, alt_alanlar, konular = {}, {}, {}, {}
    diller, yayincilar, dergiler, yazarlar, kurumlar = {}, {}, {}, {}, {}
    gorulen_yayin, gorulen_doi, gorulen_issn = set(), set(), set()
    orcid_sahibi = {}          # ORCID -> yazar anahtarı (birleştirme için)
    yazar_takma = {}           # birleştirilen yazar anahtarı -> asıl anahtar
    kurum_ad_ulke = {}         # (ad, ülke) -> kurum kimliği (tekrar kontrolü)
    kurum_takma = {}

    for y in ham_yayinlar:
        yid = kisa_kimlik(y.get("id"))

        # --- 1) Tekrar ve zorunlu alan kontrolleri -------------------------
        if not yid or yid in gorulen_yayin:
            rapor["tekrar_eden_yayin"] += 1
            continue
        baslik = metin_temizle(y.get("title"), 500)
        if not baslik or len(baslik) < 5:
            rapor["eksik_baslik"] += 1
            continue
        tarih = y.get("publication_date") or ""
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", tarih) or not ("1900-01-01" <= tarih <= bugun):
            rapor["gecersiz_tarih"] += 1
            continue
        doi = doi_temizle(y.get("doi"))
        if y.get("doi") and not doi:
            rapor["gecersiz_doi"] += 1
        if doi and doi in gorulen_doi:
            rapor["tekrar_eden_doi"] += 1
            continue
        gorulen_yayin.add(yid)
        if doi:
            gorulen_doi.add(doi)

        # --- 2) Dergi ve yayıncı -------------------------------------------
        kaynak = (y.get("primary_location") or {}).get("source") or {}
        dergi_id = kisa_kimlik(kaynak.get("id"))
        dergi_adi = metin_temizle(kaynak.get("display_name"), 300)
        if dergi_id and dergi_adi and len(dergi_adi) < 2:
            # Kaynakta adı tek karakter olarak kayıtlı (bozuk) dergi: dergi bilgisi alınmaz
            rapor["adi_gecersiz_dergi"] += 1
            dergi_id = None
        if dergi_id and dergi_adi:
            if dergi_id not in dergiler:
                issn = issn_temizle(kaynak.get("issn_l"))
                if issn and issn in gorulen_issn:      # aynı ISSN ikinci dergide: NULL
                    rapor["tekrar_eden_issn"] += 1
                    issn = None
                if issn:
                    gorulen_issn.add(issn)
                yayinci_adi = metin_temizle(kaynak.get("host_organization_name"), 200)
                if yayinci_adi and len(yayinci_adi) >= 2:
                    yayincilar.setdefault(yayinci_adi.casefold(), {
                        "OpenAlexID": kisa_kimlik(kaynak.get("host_organization")),
                        "YayinciAdi": yayinci_adi})
                    yayinci_adi = yayincilar[yayinci_adi.casefold()]["YayinciAdi"]
                else:
                    yayinci_adi = None
                dergiler[dergi_id] = {
                    "OpenAlexID": dergi_id,
                    "DergiAdi": dergi_adi,
                    "ISSN": issn,
                    "KaynakTuru": sozlukler.KAYNAK_TURLERI.get(kaynak.get("type"), "Diğer"),
                    "AcikErisimMi": 1 if kaynak.get("is_oa") else 0,
                    "YayinciAdi": yayinci_adi,
                }
        else:
            dergi_id = None
            rapor["dergisi_olmayan_yayin"] += 1

        # --- 3) Dil ----------------------------------------------------------
        dil = (y.get("language") or "").lower() or None
        if dil and not re.fullmatch(r"[a-z]{2}", dil):
            dil = None
        if dil:
            diller.setdefault(dil, {"DilKodu": dil,
                                    "DilAdi": sozlukler.DILLER.get(dil, dil.upper())})

        t["yayinlar"].append({
            "OpenAlexID": yid,
            "DOI": doi,
            "Baslik": baslik,
            "YayinTarihi": tarih,
            "YayinTuru": sozlukler.YAYIN_TURLERI.get(y.get("type"), "Diğer"),
            "DilKodu": dil,
            "DergiOpenAlexID": dergi_id,
            "AtifSayisi": max(int(y.get("cited_by_count") or 0), 0),
            "ReferansSayisi": max(int(y.get("referenced_works_count") or 0), 0),
        })

        # --- 4) Açık erişim (bire bir ilişki; yalnızca açık erişimli yayınlar)
        erisim = sozlukler.ERISIM_TURLERI.get((y.get("open_access") or {}).get("oa_status"))
        if erisim:
            ucret = (y.get("apc_paid") or {}).get("value_usd")
            t["acik_erisim"].append({
                "YayinOpenAlexID": yid,
                "ErisimTuru": erisim,
                "ErisimURL": metin_temizle((y.get("open_access") or {}).get("oa_url"), 500),
                "Lisans": metin_temizle((y.get("best_oa_location") or {}).get("license"), 30),
                "MakaleIslemUcretiUSD": float(ucret) if ucret is not None and ucret >= 0 else None,
            })

        # --- 5) Yazarlar ve kurum bağlantıları ---------------------------------
        sira, yayindaki_yazarlar = 0, set()
        for ys in y.get("authorships") or []:
            yazar = ys.get("author") or {}
            ad = ad_temizle(yazar.get("display_name") or ys.get("raw_author_name"))
            if not ad or len(ad) < 3:
                rapor["adi_gecersiz_yazar"] += 1
                continue
            oa_id = kisa_kimlik(yazar.get("id"))
            if not oa_id:
                rapor["kimliksiz_yazar"] += 1
            anahtar = oa_id or "AD:" + ad.casefold()
            orcid = orcid_temizle(yazar.get("orcid"))
            if yazar.get("orcid") and not orcid:
                rapor["gecersiz_orcid"] += 1

            # Aynı ORCID farklı bir yazar kaydında görüldüyse tek yazarda birleştir
            if orcid:
                sahip = orcid_sahibi.setdefault(orcid, anahtar)
                if sahip != anahtar and anahtar not in yazar_takma:
                    yazar_takma[anahtar] = sahip
                    rapor["orcid_ile_birlestirilen_yazar"] += 1
            anahtar = yazar_takma.get(anahtar, anahtar)

            if anahtar in yayindaki_yazarlar:      # aynı yazar yayında ikinci kez
                rapor["yayinda_tekrar_eden_yazar"] += 1
                continue
            yayindaki_yazarlar.add(anahtar)
            yazarlar.setdefault(anahtar, {
                "Anahtar": anahtar,
                "OpenAlexID": oa_id if anahtar == oa_id else None,
                "AdSoyad": ad,
                "ORCID": None,
            })
            # ORCID ilk kayıtta yoksa sonradan görüldüğünde tamamlanır
            if orcid and orcid_sahibi.get(orcid) == anahtar:
                yazarlar[anahtar]["ORCID"] = orcid
            sira += 1
            t["yayin_yazar"].append({
                "YayinOpenAlexID": yid, "YazarAnahtar": anahtar,
                "YazarSirasi": sira,
                "SorumluYazarMi": 1 if ys.get("is_corresponding") else 0,
            })

            baglanan_kurumlar = set()
            for k in ys.get("institutions") or []:
                kid = kisa_kimlik(k.get("id"))
                if not kid:
                    continue
                if kid not in kurumlar and kid not in kurum_takma:
                    ayrinti = kurum_ayrintilari.get(kid, k)
                    geo = ayrinti.get("geo") or {}
                    kurum_adi = metin_temizle(ayrinti.get("display_name"), 200)
                    ulke = (ayrinti.get("country_code") or "").upper() or None
                    if not kurum_adi or len(kurum_adi) < 2:
                        rapor["adi_gecersiz_kurum"] += 1
                        continue
                    ad_ulke = (kurum_adi.casefold(), ulke)
                    if ad_ulke in kurum_ad_ulke:       # aynı ülke + aynı ad: tek kurum
                        kurum_takma[kid] = kurum_ad_ulke[ad_ulke]
                        rapor["birlestirilen_kurum"] += 1
                    else:
                        kurum_ad_ulke[ad_ulke] = kid
                        kurumlar[kid] = {
                            "OpenAlexID": kid,
                            "KurumAdi": kurum_adi,
                            "KurumTuru": sozlukler.KURUM_TURLERI.get(ayrinti.get("type"), "Diğer"),
                            "UlkeKodu": ulke,
                            "Sehir": metin_temizle(geo.get("city"), 100),
                            "Enlem": geo.get("latitude"),
                            "Boylam": geo.get("longitude"),
                            "RorID": kisa_kimlik(ayrinti.get("ror")),
                            "WebSitesi": metin_temizle(ayrinti.get("homepage_url"), 300),
                        }
                kid = kurum_takma.get(kid, kid)
                if kid in kurumlar and kid not in baglanan_kurumlar:
                    baglanan_kurumlar.add(kid)
                    t["yayin_yazar_kurum"].append({
                        "YayinOpenAlexID": yid, "YazarAnahtar": anahtar,
                        "KurumOpenAlexID": kid})
            if not baglanan_kurumlar:
                rapor["kurum_bilgisi_olmayan_yazarlik"] += 1

        # --- 6) Konular (alan hiyerarşisi) ------------------------------------
        konu_listesi = y.get("topics") or []
        if not konu_listesi:
            rapor["konusu_olmayan_yayin"] += 1
        eklenen_konular = set()
        for i, k in enumerate(konu_listesi):
            try:
                konu_id = int(kisa_kimlik(k["id"]).lstrip("T"))
                ana_id = int(kisa_kimlik(k["domain"]["id"]))
                alan_id = int(kisa_kimlik(k["field"]["id"]))
                alt_id = int(kisa_kimlik(k["subfield"]["id"]))
            except (KeyError, TypeError, ValueError, AttributeError):
                rapor["hatali_konu"] += 1
                continue
            if konu_id in eklenen_konular:
                continue
            eklenen_konular.add(konu_id)
            ana_alanlar.setdefault(ana_id, {
                "AnaAlanID": ana_id,
                "AnaAlanAdi": sozlukler.ANA_ALANLAR.get(ana_id, k["domain"]["display_name"])})
            alanlar.setdefault(alan_id, {
                "AlanID": alan_id,
                "AlanAdi": sozlukler.ALANLAR.get(alan_id, k["field"]["display_name"]),
                "AnaAlanID": ana_id})
            alt_alanlar.setdefault(alt_id, {
                "AltAlanID": alt_id,
                "AltAlanAdi": metin_temizle(k["subfield"]["display_name"], 150),
                "AlanID": alan_id})
            konular.setdefault(konu_id, {
                "KonuID": konu_id,
                "KonuAdi": metin_temizle(k["display_name"], 200),
                "AltAlanID": alt_id})
            t["yayin_konu"].append({
                "YayinOpenAlexID": yid, "KonuID": konu_id,
                "Skor": skor(k.get("score")) or 0,
                "BirincilMi": 1 if i == 0 else 0})

        # --- 7) Anahtar kelimeler ------------------------------------------------
        eklenen_kelimeler = set()
        for k in y.get("keywords") or []:
            kelime = metin_temizle(k.get("display_name"), 100)
            if not kelime or len(kelime) < 2:
                continue
            kelime = kelime.lower()
            if kelime in eklenen_kelimeler:
                continue
            eklenen_kelimeler.add(kelime)
            t["yayin_anahtar_kelime"].append({
                "YayinOpenAlexID": yid, "Kelime": kelime, "Skor": skor(k.get("score"))})

        # --- 8) Yıllık atıf zaman serisi ----------------------------------------
        eklenen_yillar = set()
        for c in y.get("counts_by_year") or []:
            yil, adet = c.get("year"), c.get("cited_by_count") or 0
            if not yil or adet <= 0 or yil in eklenen_yillar:
                continue
            eklenen_yillar.add(yil)
            t["yayin_yillik_atif"].append({
                "YayinOpenAlexID": yid, "Yil": int(yil), "AtifSayisi": int(adet)})

    t.update({
        "diller": sorted(diller.values(), key=lambda x: x["DilKodu"]),
        "ana_alanlar": sorted(ana_alanlar.values(), key=lambda x: x["AnaAlanID"]),
        "alanlar": sorted(alanlar.values(), key=lambda x: x["AlanID"]),
        "alt_alanlar": sorted(alt_alanlar.values(), key=lambda x: x["AltAlanID"]),
        "konular": sorted(konular.values(), key=lambda x: x["KonuID"]),
        "yayincilar": list(yayincilar.values()),
        "dergiler": list(dergiler.values()),
        "kurumlar": list(kurumlar.values()),
        "yazarlar": list(yazarlar.values()),
    })
    rapor["temiz_yayin"] = len(t["yayinlar"])
    return t, dict(rapor)


# --------------------------------------------------------------------------
# CSV okuma / yazma
# --------------------------------------------------------------------------
def csv_yaz(tablolar: dict) -> None:
    ayarlar.TEMIZ_DIR.mkdir(parents=True, exist_ok=True)
    for ad, satirlar in tablolar.items():
        if not satirlar:
            continue
        with open(ayarlar.TEMIZ_DIR / f"{ad}.csv", "w", newline="", encoding="utf-8-sig") as f:
            yazici = csv.DictWriter(f, fieldnames=list(satirlar[0].keys()))
            yazici.writeheader()
            yazici.writerows(satirlar)


def csv_oku() -> dict:
    """Temizlenmiş CSV dosyalarını okur; boş hücreleri None yapar."""
    tablolar = {}
    for yol in sorted(ayarlar.TEMIZ_DIR.glob("*.csv")):
        with open(yol, newline="", encoding="utf-8-sig") as f:
            tablolar[yol.stem] = [
                {k: (v if v != "" else None) for k, v in satir.items()}
                for satir in csv.DictReader(f)]
    return tablolar


def json_oku(dosya_adi: str):
    with open(ayarlar.HAM_DIR / dosya_adi, encoding="utf-8") as f:
        return json.load(f)


def main():
    ham_yayinlar = []
    for yol in sorted(ayarlar.HAM_DIR.glob("openalex_yayinlar_s*.json")):
        with open(yol, encoding="utf-8") as f:
            ham_yayinlar.extend(json.load(f))
    kurum_ayrintilari = {kisa_kimlik(k["id"]): k for k in json_oku("openalex_kurumlar.json")}

    tablolar, rapor = temizle_yayinlar(ham_yayinlar, kurum_ayrintilari)

    kullanilan_kodlar = {k["UlkeKodu"] for k in tablolar["kurumlar"] if k["UlkeKodu"]}
    tablolar.update(temizle_ulkeler(json_oku("dunyabankasi_ulkeler.json"),
                                    json_oku("dunyabankasi_arge.json"),
                                    kullanilan_kodlar))
    csv_yaz(tablolar)

    rapor["tablo_satir_sayilari"] = {ad: len(s) for ad, s in sorted(tablolar.items())}
    rapor["toplam_satir"] = sum(rapor["tablo_satir_sayilari"].values())
    with open(ayarlar.TEMIZ_DIR / "kalite_raporu.json", "w", encoding="utf-8") as f:
        json.dump(rapor, f, ensure_ascii=False, indent=2)

    print("Veri kalitesi raporu")
    print("-" * 44)
    for anahtar, deger in rapor.items():
        if isinstance(deger, dict):
            for ad, adet in deger.items():
                print(f"  {ad:<28}{adet:>10}")
        else:
            print(f"{anahtar:<30}{deger:>10}")
    print("Temiz dosyalar:", ayarlar.TEMIZ_DIR)


if __name__ == "__main__":
    sys.exit(main())
