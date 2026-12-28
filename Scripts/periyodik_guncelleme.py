"""
periyodik_guncelleme.py - ADIM 4: Veritabanını internetten periyodik günceller.

İki iş yapar:
  1) ÖRNEKLEMİ GENİŞLETME : OpenAlex'ten aynı kapsam filtresiyle yeni bir
     rastgele yayın grubu çeker, temizler ve aktarır. Veritabanında zaten
     bulunan yayınlar (aynı OpenAlex kimliği / DOI) eklenmez, "tekrar" olarak
     sayılır.
  2) ATIF YENİLEME : En uzun süredir güncellenmemiş yayınların güncel atıf
     sayılarını ve yıllık atıf serilerini OpenAlex'ten alıp günceller.

Her çalıştırma VeriAktarimKaydi tablosuna işlenir. Web uygulamasındaki
"Veri Aktarımı" ekranı da bu modülü kullanır.

Kullanım:
    python periyodik_guncelleme.py                    # 50 yeni yayın, 100 atıf yenileme
    python periyodik_guncelleme.py --yeni 200 --atif 500

Zamanlama (Windows Görev Zamanlayıcı, her pazartesi 03:00):
    schtasks /Create /SC WEEKLY /D MON /ST 03:00 /TN "AkademikYayinGuncelle" ^
             /TR "python C:\\...\\Scripts\\periyodik_guncelleme.py"
"""
import argparse
import json
import random
import sys

import ayarlar
import veri_aktar
import veri_cek
import veri_temizle

SQL_ATIF_GUNCELLE = """
UPDATE y
   SET y.AtifSayisi = j.AtifSayisi
  FROM dbo.Yayin AS y
  INNER JOIN OPENJSON(?) WITH (OpenAlexID VARCHAR(20), AtifSayisi INT) AS j
          ON j.OpenAlexID = y.OpenAlexID;
"""

SQL_YILLIK_ATIF_GUNCELLE = """
MERGE dbo.YayinYillikAtif AS hedef
USING (SELECT y.YayinID, j.Yil, j.AtifSayisi
       FROM OPENJSON(?) WITH (OpenAlexID VARCHAR(20), Yil SMALLINT, AtifSayisi INT) AS j
       INNER JOIN dbo.Yayin AS y ON y.OpenAlexID = j.OpenAlexID) AS kaynak
   ON hedef.YayinID = kaynak.YayinID AND hedef.Yil = kaynak.Yil
WHEN MATCHED AND hedef.AtifSayisi <> kaynak.AtifSayisi THEN
    UPDATE SET AtifSayisi = kaynak.AtifSayisi
WHEN NOT MATCHED BY TARGET THEN
    INSERT (YayinID, Yil, AtifSayisi) VALUES (kaynak.YayinID, kaynak.Yil, kaynak.AtifSayisi);
"""


def yeni_yayinlari_cek(adet: int) -> list[dict]:
    """Kapsam filtresine uyan yeni bir rastgele yayın grubu indirir."""
    adet = max(1, min(int(adet), 200))
    veri = veri_cek.getir(f"{ayarlar.OPENALEX_API}/works", {
        "filter": veri_cek.yayin_filtresi(),
        "sample": adet,
        "seed": random.randint(1, 10_000_000),     # her çalıştırmada farklı örnek
        "select": ayarlar.WORKS_SELECT,
        "per-page": adet,
    })
    return veri.get("results", [])


def kurum_ayrintilarini_cek(conn, ham_yayinlar: list[dict]) -> dict[str, dict]:
    """Veritabanında bulunmayan kurumların şehir/koordinat ayrıntılarını çeker."""
    idler = {veri_temizle.kisa_kimlik(k.get("id"))
             for y in ham_yayinlar for ys in (y.get("authorships") or [])
             for k in (ys.get("institutions") or []) if k.get("id")}
    mevcut = {s[0] for s in conn.cursor().execute(
        "SELECT OpenAlexID FROM dbo.Kurum WHERE OpenAlexID IS NOT NULL;")}
    eksik = sorted(idler - mevcut)
    ayrintilar = {}
    for i in range(0, len(eksik), 100):
        veri = veri_cek.getir(f"{ayarlar.OPENALEX_API}/institutions", {
            "filter": "openalex:" + "|".join(eksik[i:i + 100]),
            "select": "id,display_name,ror,country_code,type,homepage_url,geo",
            "per-page": 100,
        })
        for k in veri.get("results", []):
            ayrintilar[veri_temizle.kisa_kimlik(k["id"])] = k
    return ayrintilar


def atiflari_yenile(conn, adet: int) -> int:
    """En eski güncellenen yayınların atıf bilgilerini yeniler; güncellenen sayıyı döner."""
    adet = max(0, min(int(adet), 1000))
    if not adet:
        return 0
    cur = conn.cursor()
    idler = [s[0] for s in cur.execute(
        "SELECT TOP (?) OpenAlexID FROM dbo.Yayin WHERE OpenAlexID IS NOT NULL "
        "ORDER BY ISNULL(GuncellemeTarihi, KayitTarihi), YayinID;", adet)]
    toplam, yillik = [], []
    for i in range(0, len(idler), 100):
        veri = veri_cek.getir(f"{ayarlar.OPENALEX_API}/works", {
            "filter": "openalex:" + "|".join(idler[i:i + 100]),
            "select": "id,cited_by_count,counts_by_year",
            "per-page": 100,
        })
        for y in veri.get("results", []):
            yid = veri_temizle.kisa_kimlik(y["id"])
            toplam.append({"OpenAlexID": yid, "AtifSayisi": max(int(y.get("cited_by_count") or 0), 0)})
            for c in y.get("counts_by_year") or []:
                if c.get("year") and (c.get("cited_by_count") or 0) > 0:
                    yillik.append({"OpenAlexID": yid, "Yil": int(c["year"]),
                                   "AtifSayisi": int(c["cited_by_count"])})
    if toplam:
        cur.execute(SQL_ATIF_GUNCELLE, json.dumps(toplam))
        if yillik:
            cur.execute(SQL_YILLIK_ATIF_GUNCELLE, json.dumps(yillik))
        conn.commit()
    return len(toplam)


def guncelle(yeni_adet: int = 50, atif_adet: int = 100) -> dict:
    """Tam güncelleme döngüsü. Sonuç istatistiklerini sözlük olarak döner."""
    conn = veri_aktar.baglan()
    try:
        ham = yeni_yayinlari_cek(yeni_adet) if yeni_adet else []
        ayrintilar = kurum_ayrintilarini_cek(conn, ham) if ham else {}
        tablolar, rapor = veri_temizle.temizle_yayinlar(ham, ayrintilar)
        hatali = len(ham) - len(tablolar["yayinlar"])

        sonuc = veri_aktar.aktar(
            conn, tablolar, hatali_kayit=hatali,
            aciklama=f"Periyodik güncelleme: {len(ham)} yeni kayıt denendi, "
                     f"{atif_adet} yayının atıfları yenilendi")

        guncellenen = atiflari_yenile(conn, atif_adet)
        conn.cursor().execute(
            "UPDATE dbo.VeriAktarimKaydi SET GuncellenenKayit = ?, BitisZamani = SYSDATETIME() "
            "WHERE AktarimID = ?;", guncellenen, sonuc["aktarim_id"])
        conn.commit()
        sonuc["guncellenen"] = guncellenen
        sonuc["kalite"] = rapor
        return sonuc
    finally:
        conn.close()


def main():
    p = argparse.ArgumentParser(description="Akademik yayın veritabanını günceller.")
    p.add_argument("--yeni", type=int, default=50, help="çekilecek yeni yayın sayısı (en çok 200)")
    p.add_argument("--atif", type=int, default=100, help="atıfı yenilenecek yayın sayısı")
    a = p.parse_args()
    s = guncelle(a.yeni, a.atif)
    print(f"Aktarım #{s['aktarim_id']}: {s['cekilen']} yayın çekildi, {s['eklenen']} eklendi, "
          f"{s['atlanan_tekrar']} tekrar atlandı, {s['hatali']} hatalı elendi, "
          f"{s['guncellenen']} yayının atıf bilgisi yenilendi.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
