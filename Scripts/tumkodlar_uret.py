"""
tumkodlar_uret.py - Teslim edilecek TumKodlar.sql dosyasını üretir ve doğrular.

Dosya dört bölümden oluşur:
    1. Veritabanı, tablolar, kısıtlar, indeksler, tetikleyici  (Scripts/sql/01_sema.sql)
    2. Görünümler (VIEW)                                        (Scripts/sql/02_gorunumler.sql)
    3. INSERT / UPDATE / DELETE komutları                       (Scripts/sql/03_dml_ornekleri.sql)
    4. SELECT ve analiz sorguları                               (SourceCode/sorgular.py kataloğu)

4. bölüm, web uygulamasındaki "SQL Sorgu ve Raporlama Paneli"nin kullandığı
katalogdan üretilir; yani raporda/dosyada görünen sorgu ile uygulamanın
çalıştırdığı sorgu birebir aynıdır. Parametreler, varsayılan değerleriyle
DECLARE satırı olarak yazılır; böylece her sorgu SSMS'te tek başına çalışır.

Kullanım:
    python tumkodlar_uret.py              dosyayı üretir
    python tumkodlar_uret.py --dogrula    üretir ve AkademikYayinDB üzerinde çalıştırır
    python tumkodlar_uret.py --bos-vt     üretir ve geçici, boş bir veritabanında baştan sona dener
"""
import argparse
import re
import sys
import textwrap
from datetime import date
from pathlib import Path

import pyodbc

import ayarlar

KOK = Path(__file__).resolve().parent.parent
SQL_KLASORU = Path(__file__).resolve().parent / "sql"
CIKTI = KOK / "TumKodlar.sql"
sys.path.insert(0, str(KOK / "SourceCode"))

import sorgular  # noqa: E402  (SourceCode/sorgular.py)

# Proje belgesindeki asgari sorgu sayıları: (başlık, istenen, bu etiketlerden birini taşıyan sorgular sayılır)
ASGARI = [
    ("WHERE", 5, lambda t: t.startswith("WHERE")),
    ("ORDER BY", 3, lambda t: t == "ORDER BY"),
    ("DISTINCT", 3, lambda t: "DISTINCT" in t),
    ("LIKE / BETWEEN / IN", 5, lambda t: t in ("LIKE", "BETWEEN", "IN", "NOT IN")),
    ("INNER JOIN", 5, lambda t: t == "INNER JOIN"),
    ("LEFT JOIN", 3, lambda t: t == "LEFT JOIN"),
    ("3 veya daha fazla tablo ile JOIN", 3, lambda t: t.endswith("tablo JOIN")),
    ("GROUP BY", 5, lambda t: t == "GROUP BY"),
    ("HAVING", 3, lambda t: t == "HAVING"),
    ("COUNT", 1, lambda t: t.startswith("COUNT")),
    ("SUM", 1, lambda t: t == "SUM"),
    ("AVG", 1, lambda t: t == "AVG"),
    ("MIN", 1, lambda t: t == "MIN"),
    ("MAX", 1, lambda t: t == "MAX"),
    ("Subquery (alt sorgu)", 5, lambda t: t.startswith("Subquery") or t in ("NOT IN", "EXISTS", "NOT EXISTS")),
    ("Correlated Subquery", 2, lambda t: t == "Correlated Subquery"),
    ("CASE WHEN", 3, lambda t: t == "CASE WHEN"),
    ("VIEW kullanan sorgu", 3, lambda t: t == "VIEW"),
]


def teknik_ozeti() -> list[tuple[str, int, list[int]]]:
    """Her asgari koşul için (başlık, istenen, sağlayan sorgu numaraları) döndürür."""
    ozet = []
    for baslik, istenen, uyar in ASGARI:
        nolar = [s["no"] for s in sorgular.SORGULAR if any(uyar(t) for t in s["teknikler"])]
        ozet.append((baslik, istenen, nolar))
    return ozet


def dml_sayilari() -> dict[str, int]:
    metin = (SQL_KLASORU / "03_dml_ornekleri.sql").read_text(encoding="utf-8")
    return {tur: len(re.findall(rf"^-- {tur[0]}\d\d - ", metin, flags=re.M)) for tur in ("INSERT", "UPDATE", "DELETE")}


def yorum_satirlari(etiket: str, metin: str) -> list[str]:
    """Uzun açıklamayı '-- Etiket   : ...' biçiminde, 100 karakterde kırarak yazar."""
    satirlar = textwrap.wrap(metin, width=84) or [""]
    return [f"-- {etiket:<10}: {satirlar[0]}"] + [f"--             {s}" for s in satirlar[1:]]


def sorgu_bolumu() -> str:
    p = ["""/* ============================================================================
   BÖLÜM 4 - SELECT VE ANALİZ SORGULARI
   ----------------------------------------------------------------------------
   Aşağıdaki sorgular web uygulamasındaki "SQL Sorgu ve Raporlama Paneli"nde
   aynı numaralarla listelenir ve "Çalıştır" düğmesiyle çalıştırılır.
   Kullanıcının girdiği filtre değerleri sorguya @Parametre olarak bağlanır
   (parametreli SQL); bu dosyada her parametre varsayılan değeriyle DECLARE
   edilmiştir, değerleri değiştirerek sorguyu yeniden çalıştırabilirsiniz.

   Asgari sorgu sayılarının karşılandığı sorgular:
"""]
    for baslik, istenen, nolar in teknik_ozeti():
        p.append(f"     {baslik:<34} en az {istenen:>2} | {len(nolar):>2} sorgu: "
                 + ", ".join(f"{n:02d}" for n in nolar[:12]) + (" ..." if len(nolar) > 12 else "") + "\n")
    d = dml_sayilari()
    p.append(f"     {'INSERT / UPDATE / DELETE':<34} en az  5 | {d['INSERT']} / {d['UPDATE']} / {d['DELETE']} komut (Bölüm 3)\n")
    p.append("     VIEW tanımı                        en az  3 |  7 görünüm (Bölüm 2)\n")
    ileri = [s["no"] for s in sorgular.SORGULAR if s["kategori"] == "İleri Düzey Analiz"]
    p.append(f"     İleri düzey analiz problemi        en az 10 | {len(ileri)} sorgu: {ileri[0]:02d} - {ileri[-1]:02d}\n")
    p.append("   ============================================================================ */\n"
             "USE AkademikYayinDB;\nGO\n")

    for kategori in sorgular.KATEGORILER:
        grup = [s for s in sorgular.SORGULAR if s["kategori"] == kategori]
        p.append(f"\n/* {'-' * 76}\n   4.{sorgular.KATEGORILER.index(kategori) + 1}  {kategori.upper()}  "
                 f"(Sorgu {grup[0]['no']:02d} - {grup[-1]['no']:02d})\n   {'-' * 76} */\n")
        for s in grup:
            p.append(f"\n-- {'=' * 76}\n-- SORGU {s['no']:02d} - {s['ad']}\n")
            p.append("\n".join(yorum_satirlari("Amaç", s["amac"])) + "\n")
            p.append("\n".join(yorum_satirlari("Teknikler", ", ".join(s["teknikler"]))) + "\n")
            for prm in s["parametreler"]:
                deger = "NULL (tümü)" if prm["varsayilan"] in (None, "") else prm["varsayilan"]
                p.append(f"-- Parametre : @{prm['ad']} = {deger}  ({prm['etiket']})\n")
            p.append(f"-- {'=' * 76}\n")
            degerler = {prm["ad"]: prm["varsayilan"] for prm in s["parametreler"]}
            bildirim = sorgular.bildirim_satiri(s, degerler)
            if bildirim:
                p.append(bildirim + "\n")
            p.append(s["sql"].strip() + "\nGO\n")
    return "".join(p)


def uret() -> str:
    baslik = f"""/* ############################################################################
   TumKodlar.sql
   Proje        : Akademik Yayın Analizi
   Ders         : Veritabanı Yönetim Sistemleri - Dönem Projesi
   VTYS         : Microsoft SQL Server (T-SQL)
   Veritabanı   : AkademikYayinDB
   Üretim tarihi: {date.today():%d.%m.%Y}

   İÇİNDEKİLER
     Bölüm 1 - Veritabanı, tablolar, kısıtlar, indeksler ve tetikleyici
     Bölüm 2 - Görünümler (VIEW)
     Bölüm 3 - INSERT / UPDATE / DELETE komutları
     Bölüm 4 - SELECT ve analiz sorguları ({len(sorgular.SORGULAR)} sorgu)

   ÇALIŞTIRMA
     Dosya baştan sona tekrar tekrar çalıştırılabilir: tablolar yalnızca yoksa
     oluşturulur, 3. bölümdeki örnek kayıtlar bölümün sonunda silinir.
     Gerçek veriler (yaklaşık 3.000 yayın) Scripts/kurulum.py betiğiyle
     ya da Database.bak yedeği geri yüklenerek gelir; veri yüklenmeden
     çalıştırıldığında 4. bölümdeki sorgular boş sonuç döndürür.
     sqlcmd ile:  sqlcmd -S localhost\\SQLEXPRESS -E -I -f 65001 -i TumKodlar.sql
   ############################################################################ */

"""
    parcalar = [baslik]
    for dosya in ("01_sema.sql", "02_gorunumler.sql", "03_dml_ornekleri.sql"):
        parcalar.append((SQL_KLASORU / dosya).read_text(encoding="utf-8").strip() + "\n\n")
    parcalar.append(sorgu_bolumu())
    metin = "".join(parcalar)
    CIKTI.write_text(metin, encoding="utf-8-sig")       # BOM: SSMS Türkçe karakterleri doğru okusun
    return metin


def toplu_isler(metin: str) -> list[str]:
    """Betiği GO satırlarından bölerek toplu işlere (batch) ayırır."""
    return [b.strip() for b in re.split(r"^\s*GO\s*$", metin, flags=re.M | re.I) if b.strip()]


def calistir(metin: str, veritabani: str | None = None) -> None:
    """Betiğin tamamını çalıştırır; her SELECT'in satır sayısını toplar, hata olursa durur."""
    if veritabani:                                    # deneme için başka bir veritabanı adı kullan
        metin = metin.replace("AkademikYayinDB", veritabani)
    baglanti = pyodbc.connect(ayarlar.baglanti_metni("master"),
                              autocommit=True)
    imlec = baglanti.cursor()
    sonuc_kumesi = satir = 0
    isler = toplu_isler(metin)
    for sira, toplu in enumerate(isler, start=1):
        try:
            imlec.execute(toplu)
            while True:
                if imlec.description:
                    sonuc_kumesi += 1
                    satir += len(imlec.fetchall())
                if not imlec.nextset():
                    break
        except pyodbc.Error as hata:
            ilk = next((s for s in toplu.splitlines() if s.strip()), "")
            raise SystemExit(f"HATA - {sira}. toplu iş ({ilk[:90]}):\n{hata}")
    print(f"{len(isler)} toplu iş hatasız çalıştı; {sonuc_kumesi} sonuç kümesi, toplam {satir} satır döndü"
          + (f" (veritabanı: {veritabani})." if veritabani else "."))
    baglanti.close()


def bos_veritabaninda_dene(metin: str) -> None:
    """Betiği sıfırdan, geçici bir veritabanında çalıştırır ve sonra o veritabanını siler."""
    ad = "AkademikYayinDB_KurulumDenemesi"
    baglanti = pyodbc.connect(ayarlar.baglanti_metni("master"),
                              autocommit=True)
    if baglanti.execute("SELECT DB_ID(?)", ad).fetchval() is not None:
        raise SystemExit(f"{ad} adlı veritabanı zaten var; deneme yapılmadı.")
    try:
        calistir(metin, ad)
        tablo = baglanti.execute(f"SELECT COUNT(*) FROM [{ad}].sys.tables").fetchval()
        gorunum = baglanti.execute(f"SELECT COUNT(*) FROM [{ad}].sys.views").fetchval()
        print(f"Boş veritabanında kurulum: {tablo} tablo, {gorunum} görünüm oluştu.")
    finally:
        if baglanti.execute("SELECT DB_ID(?)", ad).fetchval() is not None:
            baglanti.execute(f"ALTER DATABASE [{ad}] SET SINGLE_USER WITH ROLLBACK IMMEDIATE; DROP DATABASE [{ad}];")
        baglanti.close()


if __name__ == "__main__":
    secenek = argparse.ArgumentParser(description="TumKodlar.sql dosyasını üretir.")
    secenek.add_argument("--dogrula", action="store_true", help="dosyayı AkademikYayinDB üzerinde çalıştırır")
    secenek.add_argument("--bos-vt", action="store_true", help="dosyayı geçici boş bir veritabanında dener")
    a = secenek.parse_args()

    icerik = uret()
    print(f"{CIKTI.name} yazıldı: {len(icerik.splitlines())} satır, {len(sorgular.SORGULAR)} sorgu.")
    eksik = [(b, i, len(n)) for b, i, n in teknik_ozeti() if len(n) < i]
    for b, i, n in eksik:
        print(f"UYARI: '{b}' için en az {i} sorgu gerekli, {n} var.")
    if a.bos_vt:
        bos_veritabaninda_dene(icerik)
    if a.dogrula:
        calistir(icerik)
    sys.exit(1 if eksik else 0)
