"""
rapor_uret.py - Project_Report.pdf dosyasını üretir.

Rapordaki sayılar, tablo yapıları, veri sözlüğü, sorgu kodları, örnek sorgu
çıktıları, aktarım günlüğü ve test sonuçları elle yazılmaz; rapor üretilirken
veritabanından ve proje dosyalarından okunur:

    veritabanı sistem kataloğu      -> tablo yapıları, ilişkiler, veri sözlüğü, kısıtlar
    SourceCode/sorgular.py          -> SELECT / analiz sorguları (web panelindekiyle aynı)
    Scripts/sql/03_dml_ornekleri.sql-> INSERT / UPDATE / DELETE komutları
    SourceCode/rotalar/is_kurallari -> iş kuralları
    SourceCode/tests/test_sonuclari.json -> test senaryoları ve sonuçları
    Data/temiz/kalite_raporu.json   -> veri temizleme istatistikleri
    Docs/ekran_goruntuleri/*.png    -> ekran görüntüleri
    proje_bilgileri.json            -> hazırlayan(lar), GitHub bağlantısı, görev dağılımı

Kullanım:
    python rapor_uret.py        (önce: er_diyagrami_uret.py, ekran_goruntuleri_al.py, testler)
"""
import html
import json
import re
import sys
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import pyodbc

import ayarlar
import rapor_metinleri as m
import tumkodlar_uret                      # sorgu kataloğunu ve asgari sayı özetini sağlar
from tarayici import pdf_yazdir

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK / "SourceCode"))
import sorgular                            # noqa: E402
from rotalar import is_kurallari           # noqa: E402

e = html.escape
GENISLIK_MM = 176                          # A4 (210 mm) - 2 x 17 mm kenar boşluğu
MM_PIKSEL = GENISLIK_MM / 1440             # ekran görüntüleri 1440 piksel genişliğindedir

STIL = """
@page { size: A4; margin: 17mm 17mm 19mm 17mm;
        @bottom-center { content: counter(page); font: 8.5pt "Segoe UI", Arial, sans-serif; color: #6b7686; } }
@page :first { @bottom-center { content: ""; } }
@page yatay { size: A4 landscape; margin: 10mm; }
* { box-sizing: border-box; }
body { font: 10.3pt/1.5 "Segoe UI", Calibri, Arial, sans-serif; color: #1f2733; margin: 0; }
h1 { font-size: 17pt; color: #0f2540; margin: 0 0 4mm; padding-bottom: 2mm; border-bottom: 1.2pt solid #0f2540;
     break-before: page; break-after: avoid; }
h2 { font-size: 12.5pt; color: #0f2540; margin: 6mm 0 2mm; break-after: avoid; }
h3 { font-size: 10.8pt; color: #1b4f91; margin: 5mm 0 1.5mm; break-after: avoid; }
p { margin: 0 0 2.5mm; text-align: justify; hyphens: auto; }
ul, ol { margin: 0 0 2.5mm; padding-left: 6mm; } li { margin-bottom: 0.8mm; }
code, .kod { font-family: Consolas, "Courier New", monospace; font-size: 0.9em; }
table { border-collapse: collapse; width: 100%; margin: 1.5mm 0 3.5mm; font-size: 8.8pt; line-height: 1.35; }
th { background: #0f2540; color: #fff; text-align: left; font-weight: 600; padding: 1.3mm 1.8mm; }
td { padding: 1.1mm 1.8mm; border-bottom: 0.4pt solid #d5dbe4; vertical-align: top; }
tr { break-inside: avoid; }
thead { display: table-header-group; }
tbody tr:nth-child(even) td { background: #f5f7fa; }
td.s, th.s { text-align: right; white-space: nowrap; }
td.dar { white-space: nowrap; }
.kucuk { font-size: 8.4pt; } .soluk { color: #6b7686; }
pre { font: 7.5pt/1.38 Consolas, "Courier New", monospace; background: #f3f5f8; border: 0.4pt solid #d5dbe4;
      border-left: 2pt solid #1f6fd0; padding: 2mm 2.5mm; margin: 1mm 0 2.5mm; white-space: pre-wrap;
      overflow-wrap: anywhere; }
pre.kisa { break-inside: avoid; }
.sorgu { margin-bottom: 5mm; }
.sorgu-baslik { break-inside: avoid; break-after: avoid; }
.sorgu h3 { margin-bottom: 0.8mm; }
.etiket { display: inline-block; font-size: 7.6pt; background: #e4edf9; color: #1b4f91; border-radius: 1.5mm;
          padding: 0.2mm 1.6mm; margin: 0 0.8mm 0.8mm 0; white-space: nowrap; }
.cikti { font-size: 7.6pt; } .cikti th { background: #5b6472; padding: 0.8mm 1.2mm; } .cikti td { padding: 0.7mm 1.2mm; }
.not { background: #f3f5f8; border-left: 2pt solid #f2a600; padding: 2mm 3mm; margin: 2mm 0 3mm; font-size: 9.4pt; }
.sekil { break-inside: avoid; margin: 0 0 6mm; text-align: center; }
.sekil .cerceve { border: 0.5pt solid #c5ccd8; overflow: hidden; margin: 0 auto; }
.sekil img { display: block; width: 100%; }
.sekil .alt { font-size: 8.8pt; margin-top: 1.5mm; text-align: center; }
.kapak { height: 258mm; display: flex; flex-direction: column; justify-content: space-between; text-align: center; }
.kapak .ust { font-size: 13pt; color: #44536a; line-height: 1.6; padding-top: 10mm; }
.kapak .orta h1 { all: unset; display: block; font-size: 30pt; font-weight: 700; color: #0f2540; line-height: 1.2; }
.kapak .orta .alt-baslik { font-size: 14pt; color: #1b4f91; margin-top: 5mm; }
.kapak .orta .cizgi { width: 40mm; height: 1.2pt; background: #1f6fd0; margin: 9mm auto; }
.kapak table { width: 120mm; margin: 0 auto; font-size: 10.5pt; }
.kapak td { border: 0; background: none !important; padding: 1mm 2mm; text-align: left; }
.kapak td:first-child { color: #6b7686; width: 42mm; }
.icindekiler { columns: 2; column-gap: 10mm; font-size: 10pt; padding-left: 0; list-style: none; counter-reset: b; }
.icindekiler li { counter-increment: b; margin-bottom: 1.6mm; break-inside: avoid; }
.icindekiler li::before { content: counter(b) ". "; color: #1b4f91; font-weight: 600; }
.icindekiler a { color: inherit; text-decoration: none; }
.yatay { page: yatay; break-before: page; break-after: page; }
.yatay svg { width: 100%; height: auto; max-height: 172mm; display: block; }
.iki-sutun { columns: 2; column-gap: 8mm; }
a { color: #1b4f91; }
"""


# ----------------------------------------------------------------------------- yardımcılar
def sayi(deger, ondalik=None) -> str:
    """Sayıyı Türkçe biçimde yazar: 1.234,56"""
    if deger is None:
        return "–"
    if ondalik is None:
        ondalik = 0 if isinstance(deger, int) or float(deger) == int(deger) else 2
    metin = f"{float(deger):,.{ondalik}f}"
    return metin.replace(",", "#").replace(".", ",").replace("#", ".")


def hucre(deger, uzunluk=42) -> str:
    """Sorgu çıktısındaki bir değeri kısa metne çevirir."""
    if deger is None:
        return "–"
    if isinstance(deger, bool):
        return "Evet" if deger else "Hayır"
    if isinstance(deger, (Decimal, float)):
        return sayi(deger, 2)
    if isinstance(deger, datetime):
        return f"{deger:%d.%m.%Y %H:%M}"
    if isinstance(deger, date):
        return f"{deger:%d.%m.%Y}"
    metin = str(deger)
    return metin if len(metin) <= uzunluk else metin[:uzunluk - 1].rstrip() + "…"


def tablo(basliklar, satirlar, sinif="", sayisal=()) -> str:
    """HTML tablo üretir. sayisal: sağa yaslanacak kolon sıraları. Hücreler HTML olarak verilir."""
    p = [f'<table class="{sinif}"><thead><tr>']
    p += [f'<th class="{"s" if i in sayisal else ""}">{b}</th>' for i, b in enumerate(basliklar)]
    p.append("</tr></thead><tbody>")
    for satir in satirlar:
        p.append("<tr>" + "".join(f'<td class="{"s" if i in sayisal else ""}">{h}</td>'
                                  for i, h in enumerate(satir)) + "</tr>")
    p.append("</tbody></table>")
    return "".join(p)


def kod(sql: str) -> str:
    kisa = " kisa" if sql.count("\n") < 34 else ""
    return f'<pre class="sql{kisa}">{e(sql.strip())}</pre>'


class Veri:
    """Rapor için veritabanından okunan her şey."""

    def __init__(self):
        self.c = pyodbc.connect(ayarlar.baglanti_metni())

    def satirlar(self, sql, *prm):
        return self.c.execute(sql, *prm).fetchall()

    def deger(self, sql, *prm):
        return self.c.execute(sql, *prm).fetchval()

    def calistir(self, sorgu) -> tuple[list[str], list]:
        """Katalog sorgusunu varsayılan parametre değerleriyle çalıştırır."""
        degerler = {p["ad"]: p["varsayilan"] for p in sorgu["parametreler"]}
        imlec = self.c.execute(sorgular.bildirim_satiri(sorgu, degerler) + "\n" + sorgu["sql"])
        return [k[0] for k in imlec.description], imlec.fetchall()


# ----------------------------------------------------------------------------- bölümler
def kapak(b) -> str:
    uyeler = "".join(f"<tr><td>{('Hazırlayan' if len(b['uyeler']) == 1 else 'Grup üyeleri') if i == 0 else ''}</td><td><b>{e(u['ad'])}</b> &nbsp;·&nbsp; {e(u['numara'])}</td></tr>"
                     for i, u in enumerate(b["uyeler"]))
    return f"""
<section class="kapak">
  <div class="ust">{e(b['universite'])}<br>{e(b['bolum'])}</div>
  <div class="orta">
    <div class="alt-baslik">{e(b['ders'])} Dersi &nbsp;·&nbsp; Dönem Projesi</div>
    <div class="cizgi"></div>
    <h1>Akademik Yayın Analizi</h1>
    <div class="alt-baslik">Veritabanı Tasarımı ve Web Tabanlı Uygulama Geliştirme<br>Proje Raporu</div>
  </div>
  <table>
    {uyeler}
    <tr><td>Öğretim elemanı</td><td>{e(b['ogretim_elemani'])}</td></tr>
    <tr><td>Dönem</td><td>{e(b['donem'])}</td></tr>
    <tr><td>GitHub deposu</td><td>{e(b['github'])}</td></tr>
    <tr><td>Rapor tarihi</td><td>{date.today():%d.%m.%Y}</td></tr>
  </table>
</section>"""


def grup_bolumu(b) -> str:
    satirlar = [[str(i), e(u["ad"]), e(u["numara"])] for i, u in enumerate(b["uyeler"], start=1)]
    tek = len(b["uyeler"]) == 1
    return (f'<h1 id="grup">{basliklar(b)["grup"]}</h1>' + tablo(["#", "Ad Soyad", "Öğrenci No"], satirlar)
            + ("<p>Proje tek kişi tarafından hazırlanmıştır.</p>" if tek else "")
            + f"<p>Ders: {e(b['ders'])} &nbsp;·&nbsp; Öğretim elemanı: {e(b['ogretim_elemani'])} &nbsp;·&nbsp; {e(b['donem'])}</p>"
            + f"<p>GitHub deposu: <span class='kod'>{e(b['github'])}</span></p>")


def amac_bolumu(v: Veri, o) -> str:
    return f"""
<h1 id="amac">Projenin Amacı ve Kapsamı</h1>
<h2>Amaç</h2>
<p>Bu projenin amacı, Türkiye adresli akademik yayınlara ilişkin açık verileri internetten otomatik olarak
toplayan, bu verileri temizleyip ilişkisel bir veritabanında saklayan ve web tabanlı bir uygulama üzerinden
yönetilmesini, sorgulanmasını ve analiz edilmesini sağlayan bir <b>Akademik Yayın Analiz Platformu</b>
geliştirmektir. Platform; “hangi alanlarda ne kadar yayın yapılıyor, hangi kurumlar öne çıkıyor, yayınların
ne kadarı açık erişimli, hangi ülkelerle iş birliği yapılıyor” gibi sorulara, tamamı SQL sorgularıyla
üretilen göstergeler, grafikler ve raporlarla yanıt verir.</p>
<h2>Kapsam</h2>
<ul>
  <li><b>Veri kapsamı:</b> {ayarlar.YIL_BASLANGIC}–{ayarlar.YIL_BITIS} yılları arasında yayımlanmış, en az bir yazarı
      Türkiye'deki bir kurumda görev yapan <b>makale</b> ve <b>derleme</b> türündeki yayınlar. OpenAlex'teki bu
      kümeden sabit tohumlu (tekrarlanabilir) rastgele bir örneklem alınmış, periyodik güncellemelerle
      genişletilmiştir.</li>
  <li><b>Veri büyüklüğü:</b> Veritabanında şu anda <b>{sayi(o['Yayin'])}</b> yayın, <b>{sayi(o['Yazar'])}</b> yazar,
      <b>{sayi(o['Kurum'])}</b> kurum, <b>{sayi(o['Dergi'])}</b> dergi ve <b>{sayi(o['Ulke'])}</b> ülke kaydı; 24 tabloda toplam
      <b>{sayi(o['toplam'])}</b> satır bulunmaktadır.</li>
  <li><b>İkinci veri kaynağı:</b> Ülkelerin bölge, gelir grubu ve Ar-Ge harcaması bilgileri Dünya Bankası'ndan
      alınmış ve ülke kodu üzerinden yayın verisiyle birleştirilmiştir.</li>
  <li><b>Uygulama kapsamı:</b> Dashboard, kayıt yönetimi (ekleme, güncelleme, silme, listeleme), arama ve
      filtreleme, SQL sorgu ve raporlama paneli, grafiksel analiz, rapor ekranları, iş kurallarının canlı
      gösterimi ve periyodik veri güncelleme.</li>
  <li><b>Kapsam dışı:</b> Yayınların tam metinleri, yayınlar arası atıf ağı (hangi yayın hangisine atıf yaptı)
      ve çok kullanıcılı yetkilendirme bu projenin kapsamı dışındadır.</li>
</ul>"""


def problem_bolumu() -> str:
    return """
<h1 id="problem">Problem Tanımı</h1>
<p>Üniversitelerin araştırma ofisleri, kütüphaneler ve araştırma politikası üzerinde çalışan birimler, yayın
performansını izlemek zorundadır. Ancak yayın bilgisi doğası gereği dağınık ve çok ilişkilidir: bir yayının
birden çok yazarı vardır, bir yazar aynı yayında birden çok kurum beyan edebilir, bir yayın birden çok konu ve
anahtar kelimeyle ilişkilidir, atıflar yıllara yayılır. Bu yapı tek bir tabloda (örneğin bir elektronik
tabloda) tutulduğunda şu sorunlar ortaya çıkar:</p>
<ul>
  <li><b>Veri tekrarı ve tutarsızlık:</b> Aynı yazar, kurum veya dergi adı yüzlerce satırda tekrar yazılır;
      farklı yazımlar (ör. “Hacettepe Univ.” / “Hacettepe University”) analizleri bozar.</li>
  <li><b>Yanlış sayım:</b> Aynı kurumdan üç yazarı olan bir yayın, kurumun yayın sayısına üç kez eklenir.</li>
  <li><b>Tekrarlanan ve hatalı kayıtlar:</b> Aynı yayının iki kez girilmesini, geleceğe ait tarihleri veya
      negatif atıf sayılarını engelleyen bir denetim yoktur.</li>
  <li><b>Güncellik:</b> Atıf sayıları sürekli değişir; verinin elle güncellenmesi sürdürülebilir değildir.</li>
  <li><b>Analiz güçlüğü:</b> “Alan ortalamasının üzerinde atıf alan yayınlar”, “iki dönemin alan bazında
      karşılaştırılması” gibi sorular ilişkisel sorgular gerektirir.</li>
</ul>
<p>Bu proje, sorunu üçüncü normal forma uygun bir ilişkisel veritabanı, veriyi açık kaynaklardan otomatik
toplayan ve temizleyen betikler ve bu veritabanı üzerinde çalışan web tabanlı bir analiz uygulamasıyla çözer.</p>"""


def ihtiyac_bolumu() -> str:
    return """
<h1 id="ihtiyac">İhtiyaç Analizi</h1>
<h2>Kullanıcılar</h2>""" + tablo(["Kullanıcı", "Beklentisi"], [
        ["Araştırma ofisi / kütüphane çalışanı (veri sorumlusu)",
         "Yayın, yazar, kurum, dergi kayıtlarını eklemek, düzeltmek, silmek; verinin internetten güncellenmesini başlatmak; veri kalitesini izlemek."],
        ["Yönetici (dekanlık, rektörlük, araştırma kurulu)",
         "Genel göstergeleri ve eğilimleri bir bakışta görmek; kurum, alan ve dönem raporları almak."],
        ["Araştırmacı / analist",
         "Yayınları ölçütlere göre aramak; hazır analiz sorgularını kendi parametreleriyle çalıştırmak ve sonuçları indirmek."],
    ]) + """
<h2>İşlevsel gereksinimler</h2>
<ol>
  <li>Yayın, yazar, kurum, dergi, yayıncı ve anahtar kelime kayıtları eklenebilmeli, güncellenebilmeli, silinebilmeli ve listelenebilmelidir.</li>
  <li>Bir yayına yazar (sıra ve sorumlu yazar bilgisiyle), yazarın kurumu, anahtar kelime, açık erişim bilgisi ve yıllık atıf kaydı bağlanabilmelidir.</li>
  <li>Yayınlar başlık, yıl aralığı, alan, tür, dil, erişim türü, atıf aralığı, dergi, yazar, kurum, ülke ve şehre göre aranıp filtrelenebilmelidir.</li>
  <li>Dashboard en az beş göstergeyi ve en az beş farklı grafiği veritabanından dinamik olarak göstermeli; filtreler tüm gösterge ve grafikleri etkilemelidir.</li>
  <li>Bütün SELECT ve analiz sorguları numarası, adı, amacı, tekniği ve SQL koduyla listelenmeli; kullanıcı parametre girip sorguyu çalıştırabilmeli, sonuç tablosunu ve kayıt sayısını görebilmelidir.</li>
  <li>Kurum, alan ve dönem bazında raporlar alınabilmeli; liste ve sorgu sonuçları CSV olarak indirilebilmelidir.</li>
  <li>Veriler açık kaynaklardan otomatik çekilmeli, temizlenmeli, birleştirilmeli ve periyodik olarak güncellenebilmelidir.</li>
  <li>Geçersiz girişler, kural ihlalleri ve boş sonuçlar kullanıcıya anlaşılır Türkçe mesajlarla bildirilmelidir.</li>
</ol>
<h2>İşlevsel olmayan gereksinimler</h2>
<ul>
  <li><b>Veri bütünlüğü:</b> Kurallar yalnızca uygulamada değil, veritabanında PRIMARY KEY, FOREIGN KEY, UNIQUE, CHECK, NOT NULL ve DEFAULT kısıtlarıyla uygulanır.</li>
  <li><b>Güvenlik:</b> Kullanıcı girdileri SQL metnine eklenmez; bütün sorgular parametreli çalışır. Kullanıcı serbest SQL yazamaz. Veri değiştiren istekler CSRF belirteciyle korunur. Depoda şifre veya API anahtarı bulunmaz.</li>
  <li><b>İzlenebilirlik:</b> Her kaydın veri kaynağı, kayıt ve güncelleme tarihi; her otomatik aktarımın günlüğü tutulur.</li>
  <li><b>Tekrarlanabilirlik:</b> Kurulum betikleri ve veri aktarımı tekrar çalıştırıldığında mükerrer kayıt oluşturmaz.</li>
  <li><b>Performans:</b> Yabancı anahtarlar ve sık kullanılan filtre kolonları indekslenmiştir.</li>
</ul>"""


def teknoloji_bolumu(v: Veri, b) -> str:
    surum = v.deger("SELECT CONVERT(NVARCHAR(100), SERVERPROPERTY('ProductVersion'))")
    yil = re.search(r"SQL Server (\d{4})", v.deger("SELECT @@VERSION")).group(1)
    return '<h1 id="teknoloji">Kullanılan Teknolojiler</h1>' + tablo(["Katman", "Teknoloji", "Kullanım amacı"], [
        ["Veritabanı", f"Microsoft SQL Server {yil} Express ({e(surum)}), T-SQL",
         "İlişkisel veritabanı; tablolar, kısıtlar, indeksler, görünümler, tetikleyici"],
        ["Sunucu tarafı", "Python 3, Flask 3", "Web uygulaması (yönlendirme, form doğrulama, şablonlar)"],
        ["Veritabanı erişimi", "pyodbc, Microsoft ODBC Driver 18", "Parametreli SQL çalıştırma"],
        ["Arayüz", "HTML5, Jinja2 şablonları, Bootstrap 5, Bootstrap Icons", "Duyarlı (responsive) arayüz"],
        ["Grafikler", "Chart.js 4", "Dashboard ve rapor grafikleri"],
        ["Veri toplama", "Python requests, OpenAlex REST API, Dünya Bankası REST API", "Açık verinin otomatik çekilmesi"],
        ["Veri aktarımı", "T-SQL OPENJSON", "Küme tabanlı, tekrar denetimli toplu aktarım"],
        ["Belgeleme", "Microsoft Edge (penceresiz kip)", "ER diyagramı ve raporun PDF'e dönüştürülmesi"],
        ["Sürüm kontrolü", "Git, GitHub", "Kaynak kod yönetimi ve teslim"],
    ]) + (f'<p class="not">{e(b["yapay_zeka_notu"])}</p>' if b.get("yapay_zeka_notu") else "") + """
<h2>Uygulama mimarisi</h2>
<p>Uygulama üç katmandan oluşur. <b>Tarayıcı</b> yalnızca HTML sayfalarını ve grafik verisini (JSON) alır.
<b>Flask uygulaması</b> istekleri karşılar, girdileri doğrular ve SQL sorgularını parametreleriyle veritabanına
gönderir. <b>SQL Server</b> veriyi saklar ve bütün hesaplamaları (sayım, ortalama, sıralama, karşılaştırma)
yapar; Python tarafında istatistik hesaplanmaz. Uygulama kodunda sabit (hard-coded) veri yoktur: açılır
listelerdeki seçenekler dahil ekrandaki bütün bilgiler veritabanından gelir.</p>""" + tablo(
        ["Klasör / dosya", "İçerik"], [
            ["<code>SourceCode/app.py</code>", "Uygulamanın giriş noktası; modüllerin kaydı, hata sayfaları, CSRF denetimi"],
            ["<code>SourceCode/db.py</code>", "Veritabanı bağlantısı, parametreli sorgu yardımcıları, kısıt hatalarının Türkçe mesaja çevrilmesi"],
            ["<code>SourceCode/sorgular.py</code>", "53 SELECT / analiz sorgusunun kataloğu (numara, ad, amaç, teknik, parametre, SQL)"],
            ["<code>SourceCode/rotalar/</code>", "Ekranlar: dashboard, yayınlar, yönetim ekranları, sorgu paneli, raporlar, iş kuralları, veri aktarımı"],
            ["<code>SourceCode/templates/</code>, <code>static/</code>", "HTML şablonları, stil dosyası, grafik ve arayüz betikleri"],
            ["<code>SourceCode/tests/</code>", "Uçtan uca test senaryoları ve sonuç dosyası"],
            ["<code>Scripts/</code>", "Veri çekme, temizleme, aktarma ve periyodik güncelleme betikleri; SQL kurulum dosyaları; belge üreticileri"],
            ["<code>Data/</code>", "Ham (JSON) ve temizlenmiş (CSV) veri dosyaları, veri kalitesi raporu"],
        ])


def kural_bolumu() -> str:
    tur = {"engel": "Canlı deneme: veritabanı kuralı çiğneyen komutu reddeder",
           "gozlem": "Canlı deneme: kuralın etkisi gözlenir",
           "ekran": "İlgili ekrandan gösterilir"}
    satirlar = [[str(k["no"]), f"<b>{e(k['baslik'])}</b><br>{e(k['aciklama'])}", e(k["mekanizma"]), tur[k["tur"]]]
                for k in is_kurallari.KURALLAR]
    return f"""
<h1 id="kurallar">Gereksinimler ve İş Kuralları</h1>
<p>Sistemde {len(satirlar)} iş kuralı tanımlanmıştır. Kuralların büyük bölümü doğrudan veritabanı kısıtlarıyla
uygulanır; böylece kural, veriye hangi yoldan ulaşılırsa ulaşılsın (web formu, toplu aktarım, doğrudan SQL)
geçerlidir. Web uygulamasındaki <b>İş Kuralları</b> ekranında her kural için “Canlı Dene” düğmesi bulunur:
düğme, kuralı çiğneyen gerçek bir SQL komutunu veritabanında çalıştırır, veritabanının verdiği yanıtı gösterir
ve denemeyi geri alır (ROLLBACK).</p>
""" + tablo(["No", "İş kuralı", "Nasıl sağlanıyor?", "Uygulamada gösterimi"], satirlar, "kucuk")


def veri_bolumu(v: Veri, o) -> str:
    kalite = json.loads((KOK / "Data" / "temiz" / "kalite_raporu.json").read_text(encoding="utf-8"))
    kaynaklar = tablo(["Kaynak", "Adres", "Alınan veri", "Lisans"], [
        ["OpenAlex", "<span class='kod'>https://api.openalex.org</span><br><span class='kod'>https://openalex.org</span>",
         "Yayınlar, yazarlar, kurumlar, dergiler, yayıncılar, konular, anahtar kelimeler, açık erişim bilgisi, yıllık atıflar",
         "CC0 1.0 (kamu malı)"],
        ["Dünya Bankası Açık Veri", "<span class='kod'>https://api.worldbank.org/v2</span><br><span class='kod'>https://data.worldbank.org</span>",
         "Ülke listesi, bölge, gelir grubu; Ar-Ge harcamasının GSYH'ye oranı (gösterge kodu GB.XPD.RSDV.GD.ZS)",
         "CC BY 4.0"],
    ], "kucuk")
    temizlik = tablo(["Karşılaşılan durum", "Kayıt", "Yapılan işlem"], [
        ["Kaynaktan çekilen ham yayın kaydı", sayi(kalite["ham_kayit"]), "–"],
        ["Tekrarlanan yayın (aynı kimlik / DOI)", sayi(kalite["tekrar_eden_yayin"]), "İlk kayıt tutuldu, tekrarı elendi"],
        ["Temizleme sonrası yayın", sayi(kalite["temiz_yayin"]), "Veritabanına aktarıldı"],
        ["Aynı ORCID'e sahip farklı yazar kaydı", sayi(kalite["orcid_ile_birlestirilen_yazar"]), "Tek yazarda birleştirildi"],
        ["Bir yayında iki kez geçen yazar", sayi(kalite["yayinda_tekrar_eden_yazar"]), "Teke indirildi, sıra numaraları yeniden üretildi"],
        ["Kaynak kimliği olmayan yazar", sayi(kalite["kimliksiz_yazar"]), "Ad üzerinden ayrı yazar kaydı açıldı"],
        ["Adı geçersiz (çok kısa / boş) yazar", sayi(kalite["adi_gecersiz_yazar"]), "Yazarlık kaydı elendi"],
        ["Adı geçersiz dergi", sayi(kalite["adi_gecersiz_dergi"]), "Dergi bilgisi boş (NULL) bırakıldı"],
        ["Dergi bilgisi olmayan yayın", sayi(kalite["dergisi_olmayan_yayin"]), "DergiID boş (NULL) bırakıldı"],
        ["Konusu olmayan yayın", sayi(kalite["konusu_olmayan_yayin"]), "Yayın tutuldu; alan bilgisi boş kaldı"],
        ["Kurum bilgisi olmayan yazarlık", sayi(kalite["kurum_bilgisi_olmayan_yazarlik"]), "Yazar tutuldu; kurum bağlantısı eklenmedi"],
    ], "kucuk", sayisal=(1,))
    gunluk = tablo(["No", "Kaynak", "Başlangıç", "Çekilen", "Eklenen", "Güncellenen", "Atlanan tekrar", "Hatalı", "Durum"],
                   [[str(r.AktarimID), e(r.KaynakAdi), f"{r.BaslangicZamani:%d.%m.%Y %H:%M}", sayi(r.CekilenKayit),
                     sayi(r.EklenenKayit), sayi(r.GuncellenenKayit), sayi(r.AtlananTekrar), sayi(r.HataliKayit), e(r.Durum)]
                    for r in v.satirlar("""
                        SELECT a.AktarimID, k.KaynakAdi, a.BaslangicZamani, a.CekilenKayit, a.EklenenKayit,
                               a.GuncellenenKayit, a.AtlananTekrar, a.HataliKayit, a.Durum
                        FROM dbo.VeriAktarimKaydi AS a
                        INNER JOIN dbo.VeriKaynagi AS k ON k.VeriKaynagiID = a.VeriKaynagiID
                        ORDER BY a.AktarimID;""")], "kucuk", sayisal=(3, 4, 5, 6, 7))
    denetim = next(s for s in sorgular.SORGULAR if s["ad"].startswith("Veri kalitesi denetimi"))
    kolonlar, satirlar = v.calistir(denetim)
    kalite_tablosu = tablo([e(k) for k in kolonlar], [[e(hucre(h, 80)) for h in s] for s in satirlar], "kucuk",
                           sayisal=tuple(i for i, h in enumerate(satirlar[0]) if isinstance(h, (int, Decimal))))
    return f"""
<h1 id="veri">Veri Kaynakları ve Veri Toplama Yöntemi</h1>
<h2>Veri kaynakları</h2>
<p>Projede elle veri girilmemiş, tüm kayıtlar iki açık veri kaynağının herkese açık REST servislerinden
otomatik olarak çekilmiştir. İki servis de API anahtarı gerektirmez.</p>
{kaynaklar}
<p><b>Lisans ve kişisel veri:</b> OpenAlex verisi CC0 ile kamuya açılmıştır; Dünya Bankası verisi CC BY 4.0
lisansı gereği kaynak gösterilerek kullanılmıştır. Veritabanındaki kişi bilgileri yalnızca yayımlanmış
makalelerin yazar adları ve varsa ORCID numaralarıdır; bunlar yazarların kendi yayınlarıyla kamuya açıkladığı
bibliyografik bilgilerdir. E-posta, telefon, kimlik numarası gibi özel nitelikli kişisel veri toplanmamıştır.
Servislere yapılan isteklerde kişisel bilgi gönderilmez.</p>

<h2>Veri toplama süreci</h2>
<p>Süreç dört adımdan oluşur ve <code>Scripts/</code> klasöründeki betiklerle baştan sona tekrarlanabilir:</p>
{tablo(["Adım", "Betik", "Yaptığı iş", "Çıktı"], [
    ["1. Çekme", "<code>veri_cek.py</code>",
     f"OpenAlex'ten kapsam filtresine uyan yayınları sabit tohumlu rastgele örneklemle ({sayi(ayarlar.ORNEKLEM_BOYUTU)} kayıt, sayfa sayfa) "
     "ve bu yayınlarda geçen kurumların ayrıntılarını; Dünya Bankası'ndan ülke listesi ile Ar-Ge göstergesini indirir. "
     "Geçici hatalarda (HTTP 429 / 5xx) bekleyip yeniden dener.", "<code>Data/ham/*.json</code>"],
    ["2. Temizleme", "<code>veri_temizle.py</code>",
     "Ham veriyi doğrular, temizler, iki kaynağı birleştirir ve ilişkisel tablo yapısına dönüştürür.",
     "<code>Data/temiz/*.csv</code>, <code>kalite_raporu.json</code>"],
    ["3. Aktarma", "<code>veri_aktar.py</code>",
     "Temiz veriyi tek bir işlem (transaction) içinde veritabanına aktarır; var olan kayıtları yeniden eklemez.",
     "Veritabanı + aktarım günlüğü"],
    ["4. Güncelleme", "<code>periyodik_guncelleme.py</code>",
     "Yeni yayınları çekip ekler ve en uzun süredir güncellenmemiş yayınların atıf bilgilerini yeniler.",
     "Veritabanı + aktarım günlüğü"],
], "kucuk")}

<h2>Veri temizleme</h2>
<ul>
  <li><b>Tekrarlanan kayıtlar:</b> Aynı OpenAlex kimliğine veya aynı DOI'ye sahip yayınlar teke indirilir.</li>
  <li><b>Eksik zorunlu alanlar:</b> Başlığı veya tarihi olmayan yayınlar elenir; zorunlu olmayan eksik alanlar NULL bırakılır.</li>
  <li><b>Metin temizliği:</b> Başlıklardaki HTML etiketleri ve fazla boşluklar temizlenir; “SOYAD, Ad” biçimindeki yazar adları “Ad SOYAD” biçimine çevrilir.</li>
  <li><b>Biçim doğrulama:</b> DOI, ORCID ve ISSN değerleri desenle denetlenir; desene uymayan değer NULL yapılır.</li>
  <li><b>Kimlik birleştirme:</b> Aynı ORCID'e sahip yazar kayıtları tek yazarda birleştirilir; bir yayında iki kez geçen yazar teke indirilir.</li>
  <li><b>Kaynakların birleştirilmesi:</b> OpenAlex'teki kurum ülke kodları, Dünya Bankası'nın ülke, bölge, gelir grubu ve Ar-Ge verisiyle ISO ülke kodu üzerinden eşleştirilir.</li>
  <li><b>Türkçeleştirme:</b> Ülke, bölge, dil, alan, kurum türü ve erişim türü adları bir sözlük dosyasıyla Türkçeye çevrilir; sözlükte olmayan değer özgün haliyle korunur.</li>
</ul>
<p>İlk toplu çekimde temizleme adımının ürettiği kalite raporu:</p>
{temizlik}

<h2>Veritabanına aktarım ve tekrar denetimi</h2>
<p>Her tablonun satırları sunucuya tek bir JSON parametresi olarak gönderilir ve <code>OPENJSON</code> ile küme
tabanlı <code>INSERT ... SELECT ... WHERE NOT EXISTS</code> komutu çalıştırılır. Böylece değerler SQL metnine
karışmaz, “bu kayıt zaten var mı?” denetimi veritabanının kendisinde yapılır ve betik tekrar çalıştırıldığında
mükerrer kayıt oluşmaz. Aşağıdaki günlükte ikinci aktarımın aynı {sayi(kalite["temiz_yayin"])} kaydı “atlanan tekrar” olarak
saydığı ve hiçbir kayıt eklemediği görülmektedir.</p>
{gunluk}

<h2>Periyodik güncelleme</h2>
<p><code>periyodik_guncelleme.py</code> betiği komut satırından, Windows Görev Zamanlayıcı ile (örneğin haftada
bir) veya web uygulamasındaki <b>Veri Aktarımı</b> ekranından çalıştırılabilir. Her çalıştırmada aynı kapsam
filtresiyle yeni bir yayın grubu çekilir, temizlenir ve eklenir; ayrıca en uzun süredir güncellenmemiş
yayınların toplam ve yıllık atıf sayıları yenilenir. Sonuç aktarım günlüğüne yazılır (yukarıdaki tabloda 3. ve
sonraki satırlar).</p>

<h2>Güncel veri kalitesi denetimi</h2>
<p>Eksik ve olası mükerrer kayıtlar, sorgu panelindeki {denetim['no']} numaralı sorguyla her an izlenebilir.
Raporun üretildiği andaki sonuç:</p>
{kalite_tablosu}"""


def er_bolumu() -> str:
    svg = (KOK / "ER_Diagram.svg").read_text(encoding="utf-8")
    return f"""
<h1 id="er">ER Diyagramı</h1>
<p>Veritabanının varlık-ilişki diyagramı bir sonraki sayfada verilmiştir (ayrıca <code>ER_Diagram.pdf</code>
dosyasında A3 boyutunda bulunur). Diyagram, <code>Scripts/er_diyagrami_uret.py</code> betiğiyle veritabanının
sistem kataloğundan üretilmiştir; dolayısıyla gerçek şemayla birebir aynıdır.</p>
<ul>
  <li><b>Koyu lacivert</b> başlıklı kutular varlık tablolarını, <b>mavi</b> başlıklılar çoka çok ilişkileri çözen
      bağlantı tablolarını, <b>gri</b> başlıklılar sözlük (referans) tablolarını gösterir.</li>
  <li><b>PK</b> birincil anahtarı, <b>FK</b> yabancı anahtarı belirtir; soluk yazılan kolonlar boş bırakılabilir.</li>
  <li>İlişki çizgisinin tek çizgili ucu “bir”, kaz ayaklı ucu “çok” tarafıdır; küçük daire ilişkinin isteğe
      bağlı olduğunu gösterir.</li>
</ul>
<div class="yatay">{svg}</div>"""


def tablo_bolumu(v: Veri, o) -> str:
    kolon_sayisi = {r[0]: r[1] for r in v.satirlar(
        "SELECT t.name, COUNT(*) FROM sys.tables AS t INNER JOIN sys.columns AS c ON c.object_id = t.object_id GROUP BY t.name;")}
    satirlar = [[str(i), f"<code>{ad}</code>", tur, e(aciklama), str(kolon_sayisi[ad]), sayi(o[ad])]
                for i, (ad, tur, aciklama) in enumerate(m.TABLOLAR, start=1)]
    return f"""
<h1 id="tablolar">Tablo Yapıları</h1>
<p>Veritabanı <b>{len(m.TABLOLAR)} tablodan</b> oluşur (en az 10 tablo koşulunun iki katından fazla). Tabloların
görevleri, kolon sayıları ve raporun üretildiği andaki kayıt sayıları aşağıdadır. Toplam kayıt sayısı
<b>{sayi(o['toplam'])}</b> olup en az 1.000 kayıt koşulu yalnızca yayın tablosuyla bile ({sayi(o['Yayin'])} kayıt)
sağlanmaktadır.</p>
""" + tablo(["#", "Tablo", "Türü", "Açıklama", "Kolon", "Kayıt"], satirlar, "kucuk", sayisal=(4, 5)) + """
<p>Tabloların tam tanımları (CREATE TABLE komutları) <code>TumKodlar.sql</code> dosyasının 1. bölümünde, kolon
düzeyindeki ayrıntılar bu raporun Veri Sözlüğü bölümünde yer alır.</p>
<h2>Diğer veritabanı nesneleri</h2>""" + tablo(["Nesne", "Adet", "Açıklama"], [
        ["Görünüm (VIEW)", str(v.deger("SELECT COUNT(*) FROM sys.views")), "Sık kullanılan birleştirme ve özetler"],
        ["Yabancı anahtar", str(v.deger("SELECT COUNT(*) FROM sys.foreign_keys")), "Tablolar arası ilişkiler"],
        ["CHECK kısıtı", str(v.deger("SELECT COUNT(*) FROM sys.check_constraints")), "Değer aralığı, biçim ve liste denetimleri"],
        ["UNIQUE kısıtı / benzersiz indeks",
         str(v.deger("SELECT COUNT(*) FROM sys.indexes AS i INNER JOIN sys.tables AS t ON t.object_id = i.object_id WHERE i.is_unique = 1 AND i.is_primary_key = 0")),
         "Tekrarlanan kayıtların engellenmesi (filtreli benzersiz indeksler dahil)"],
        ["DEFAULT kısıtı", str(v.deger("SELECT COUNT(*) FROM sys.default_constraints")), "Varsayılan değerler"],
        ["Tetikleyici (TRIGGER)", str(v.deger("SELECT COUNT(*) FROM sys.triggers WHERE parent_class = 1")),
         "<code>TR_Yayin_GuncellemeTarihi</code>: yayın güncellendiğinde güncelleme tarihini yazar"],
    ], sayisal=(1,)) + "<h2>Görünümler</h2>" + tablo(
        ["Görünüm", "Amaç", "Kullanıldığı yer"], [[f"<code>{ad}</code>", e(amac), e(yer)] for ad, amac, yer in m.GORUNUMLER], "kucuk")


def iliski_bolumu(v: Veri) -> str:
    fk = v.satirlar("""
        SELECT fk.name AS Ad, OBJECT_NAME(fk.parent_object_id) AS Cocuk, OBJECT_NAME(fk.referenced_object_id) AS Ebeveyn,
               STRING_AGG(COL_NAME(fkc.parent_object_id, fkc.parent_column_id), ', ') WITHIN GROUP (ORDER BY fkc.constraint_column_id) AS Kolonlar,
               fk.delete_referential_action_desc AS Silme,
               CASE WHEN COUNT(*) = (SELECT COUNT(*) FROM sys.indexes AS i
                                     INNER JOIN sys.index_columns AS ic ON ic.object_id = i.object_id AND ic.index_id = i.index_id
                                     WHERE i.is_primary_key = 1 AND i.object_id = fk.parent_object_id)
                     AND COUNT(*) = SUM(CASE WHEN pkc.column_id IS NULL THEN 0 ELSE 1 END) THEN 1 ELSE 0 END AS BireBir
        FROM sys.foreign_keys AS fk
        INNER JOIN sys.foreign_key_columns AS fkc ON fkc.constraint_object_id = fk.object_id
        LEFT JOIN (SELECT ic.object_id, ic.column_id FROM sys.indexes AS i
                   INNER JOIN sys.index_columns AS ic ON ic.object_id = i.object_id AND ic.index_id = i.index_id
                   WHERE i.is_primary_key = 1) AS pkc
               ON pkc.object_id = fkc.parent_object_id AND pkc.column_id = fkc.parent_column_id
        GROUP BY fk.name, fk.parent_object_id, fk.referenced_object_id, fk.delete_referential_action_desc
        ORDER BY Ebeveyn, Cocuk;""")
    satirlar = [[f"<code>{r.Ebeveyn}</code>", f"<code>{r.Cocuk}</code>", "1 : 1" if r.BireBir else "1 : N",
                 f"<code>{r.Kolonlar}</code>", f"<code>{r.Ad}</code>",
                 "Birlikte silinir (CASCADE)" if r.Silme == "CASCADE" else "Silme engellenir"] for r in fk]
    return f"""
<h1 id="iliskiler">Tablolar Arası İlişkiler</h1>
<p>Tablolar {len(fk)} yabancı anahtarla birbirine bağlıdır. Üç ilişki türünün tamamı kullanılmıştır:</p>
<h2>Bire bir (1:1)</h2>
<p><code>Yayin</code> – <code>AcikErisimBilgisi</code>: Her yayının en fazla bir açık erişim kaydı vardır.
<code>AcikErisimBilgisi.YayinID</code> kolonu hem birincil anahtar hem de <code>Yayin</code> tablosuna yabancı
anahtardır; bu nedenle aynı yayın için ikinci bir satır eklenemez. Açık erişim bilgisi yalnızca açık erişimli
yayınlarda bulunduğu için ayrı tabloda tutulmuş, böylece <code>Yayin</code> tablosunda çoğu zaman boş kalacak
kolonlardan kaçınılmıştır.</p>
<h2>Bire çok (1:N)</h2>
<p>Örnekler: bir yayıncının çok dergisi, bir derginin çok yayını, bir ülkenin çok kurumu, bir bölgenin çok
ülkesi vardır. Bilim alanı hiyerarşisi ardışık dört bire çok ilişkiden oluşur:
<code>AnaAlan</code> → <code>Alan</code> → <code>AltAlan</code> → <code>Konu</code>. Zaman serisi tabloları
(<code>YayinYillikAtif</code>, <code>UlkeArGeGostergesi</code>) da ana tablolarına bire çok bağlıdır.</p>
<h2>Çoka çok (M:N)</h2>
""" + tablo(["İlişki", "Bağlantı tablosu", "Bağlantı tablosundaki ek bilgi"], [
        ["Yayin – Yazar", "<code>YayinYazar</code>", "Yazar sırası, sorumlu yazar işareti"],
        ["Yayin – Konu", "<code>YayinKonu</code>", "İlgi skoru, birincil konu işareti"],
        ["Yayin – AnahtarKelime", "<code>YayinAnahtarKelime</code>", "İlgi skoru"],
        ["YayinYazar – Kurum", "<code>YayinYazarKurum</code>",
         "Bir yazar aynı yayında birden çok kurum beyan edebilir; aynı yazar farklı yayınlarda farklı kurumlarda olabilir"],
    ]) + """
<p><code>YayinYazarKurum</code> tablosu, <code>YayinYazar</code> tablosunun bileşik birincil anahtarına
(<code>YayinID, YazarID</code>) bileşik yabancı anahtarla bağlanır. Böylece bir yazara, yazarı olmadığı bir
yayın için kurum atanması veritabanı düzeyinde olanaksızdır.</p>
<h2>Yabancı anahtarların tam listesi</h2>
""" + tablo(["Ana tablo (1)", "Bağlı tablo (N)", "Tür", "Yabancı anahtar kolonu", "Kısıt adı", "Ana kayıt silinirse"],
            satirlar, "kucuk") + """
<p>Silme davranışı bilinçli olarak iki türlüdür. Bir yayına <i>ait</i> olan kayıtlar (yazar bağlantıları, konu
ve anahtar kelime bağlantıları, açık erişim bilgisi, yıllık atıflar) yayınla birlikte silinir. Başka kayıtların
<i>başvurduğu</i> bağımsız varlıklar (yazar, kurum, dergi, yayıncı, ülke, konu ...) ise kullanımdayken
silinemez; veritabanı silme işlemini reddeder ve uygulama bunu kullanıcıya açıklar.</p>"""


def sozluk_bolumu(v: Veri) -> str:
    kolonlar = v.satirlar("""
        SELECT t.name AS Tablo, c.name AS Kolon, c.column_id, ty.name AS Tip, c.max_length, c.precision, c.scale,
               c.is_nullable, c.is_identity, c.is_computed, dc.definition AS Varsayilan,
               CASE WHEN pk.column_id IS NULL THEN 0 ELSE 1 END AS PK,
               (SELECT TOP (1) OBJECT_NAME(fkc.referenced_object_id) FROM sys.foreign_key_columns AS fkc
                 WHERE fkc.parent_object_id = c.object_id AND fkc.parent_column_id = c.column_id) AS FKTablo
        FROM sys.tables AS t
        INNER JOIN sys.columns AS c ON c.object_id = t.object_id
        INNER JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
        LEFT JOIN sys.default_constraints AS dc ON dc.parent_object_id = c.object_id AND dc.parent_column_id = c.column_id
        LEFT JOIN (SELECT ic.object_id, ic.column_id FROM sys.indexes AS i
                   INNER JOIN sys.index_columns AS ic ON ic.object_id = i.object_id AND ic.index_id = i.index_id
                   WHERE i.is_primary_key = 1) AS pk ON pk.object_id = c.object_id AND pk.column_id = c.column_id
        ORDER BY t.name, c.column_id;""")
    checkler = v.satirlar("SELECT OBJECT_NAME(parent_object_id) AS Tablo, name AS Ad, definition AS Tanim FROM sys.check_constraints ORDER BY name;")
    benzersizler = v.satirlar("""
        SELECT t.name AS Tablo, i.name AS Ad, i.filter_definition AS Filtre,
               STRING_AGG(COL_NAME(ic.object_id, ic.column_id), ', ') WITHIN GROUP (ORDER BY ic.key_ordinal) AS Kolonlar
        FROM sys.indexes AS i
        INNER JOIN sys.tables AS t ON t.object_id = i.object_id
        INNER JOIN sys.index_columns AS ic ON ic.object_id = i.object_id AND ic.index_id = i.index_id AND ic.is_included_column = 0
        WHERE i.is_unique = 1 AND i.is_primary_key = 0
        GROUP BY t.name, i.name, i.filter_definition ORDER BY i.name;""")

    def tip(r):
        t = r.Tip.upper()
        if t in ("NVARCHAR", "NCHAR"):
            t += f"({r.max_length // 2})"
        elif t in ("VARCHAR", "CHAR"):
            t += f"({r.max_length})"
        elif t in ("DECIMAL", "NUMERIC"):
            t += f"({r.precision},{r.scale})"
        elif t == "DATETIME2":
            t += f"({r.scale})"
        return t

    def sade(tanim):                       # ([AtifSayisi]>=(0)) -> AtifSayisi>=0
        tanim = re.sub(r"[\[\]]", "", tanim or "")
        tanim = re.sub(r"\((-?\d+(?:\.\d+)?)\)", r"\1", tanim)
        while tanim.startswith("(") and tanim.endswith(")") and tanim.count("(") == tanim.count(")") and _dis_parantez(tanim):
            tanim = tanim[1:-1]
        return tanim

    eksik = [f"{r.Tablo}.{r.Kolon}" for r in kolonlar if f"{r.Tablo}.{r.Kolon}" not in m.KOLONLAR]
    if eksik:
        raise SystemExit("Veri sözlüğünde açıklaması olmayan kolonlar: " + ", ".join(eksik))

    p = [f"""
<h1 id="sozluk">Veri Sözlüğü</h1>
<p>Aşağıda {len(m.TABLOLAR)} tablonun {len(kolonlar)} kolonu veri tipi, boş bırakılabilirlik, anahtar, varsayılan değer ve
açıklamasıyla verilmiştir. Veri tipi ve kısıt bilgileri veritabanının sistem kataloğundan okunmuştur.
Kısaltmalar: <b>PK</b> birincil anahtar, <b>FK</b> yabancı anahtar (başvurduğu tablo ile), <b>Z</b> zorunlu
(NOT NULL), <b>O</b> otomatik artan (IDENTITY).</p>"""]
    for ad, tur, aciklama in m.TABLOLAR:
        satirlar = []
        for r in [k for k in kolonlar if k.Tablo == ad]:
            anahtar = " ".join(filter(None, ["PK" if r.PK else "", f"FK→{r.FKTablo}" if r.FKTablo else ""]))
            ozellik = "".join(["Z" if not r.is_nullable else "", " O" if r.is_identity else ""]).strip() or "–"
            varsayilan = "hesaplanır" if r.is_computed else (sade(r.Varsayilan) if r.Varsayilan else "–")
            satirlar.append([f"<code>{r.Kolon}</code>", f"<span class='kod'>{tip(r)}</span>", ozellik,
                             f"<span class='kod'>{anahtar}</span>" if anahtar else "–",
                             f"<span class='kod'>{e(varsayilan)}</span>", e(m.KOLONLAR[f"{ad}.{r.Kolon}"])])
        p.append(f"<h3><code>{ad}</code> &nbsp;<span class='soluk' style='font-weight:400'>{e(tur)} · {e(aciklama)}</span></h3>")
        p.append(tablo(["Kolon", "Veri tipi", "Özellik", "Anahtar", "Varsayılan", "Açıklama"], satirlar, "kucuk"))
        kisitlar = [f"<code>{b.Ad}</code>: UNIQUE ({b.Kolonlar})" + (f" – yalnızca {e(sade(b.Filtre))} olan satırlarda" if b.Filtre else "")
                    for b in benzersizler if b.Tablo == ad]
        kisitlar += [f"<code>{c.Ad}</code>: CHECK ({e(sade(c.Tanim))})" for c in checkler if c.Tablo == ad]
        if kisitlar:
            p.append('<p class="kucuk" style="text-align:left"><b>Kısıtlar:</b> ' + " &nbsp;•&nbsp; ".join(kisitlar) + "</p>")
    return "".join(p)


def _dis_parantez(metin: str) -> bool:
    """İlk '(' ile son ')' birbirinin eşi mi?"""
    derinlik = 0
    for i, harf in enumerate(metin):
        derinlik += (harf == "(") - (harf == ")")
        if derinlik == 0 and i < len(metin) - 1:
            return False
    return True


def normalizasyon_bolumu() -> str:
    return """
<h1 id="normalizasyon">Normalizasyon</h1>
<p>Tasarım, kaynak verideki iç içe (JSON) yapıdan yola çıkılarak adım adım üçüncü normal forma (3NF)
getirilmiştir. Kaynakta bir yayın kaydı; yazar listesini, her yazarın kurum listesini, konu ve anahtar kelime
listelerini ve yıllık atıf dizisini tek bir nesnenin içinde barındırır.</p>
<h2>Birinci normal form (1NF)</h2>
<p><i>Koşul: her kolon tek (atomik) değer içerir, tekrarlayan gruplar yoktur, her satır bir anahtarla
belirlenir.</i></p>
<ul>
  <li>Yazar listesi, konu listesi, anahtar kelime listesi ve yıllık atıf dizisi <code>Yayin</code> tablosunda
      virgülle ayrılmış metin ya da <code>Yazar1, Yazar2 ...</code> gibi tekrarlayan kolonlar olarak tutulmamış;
      her biri ayrı tabloya (<code>YayinYazar</code>, <code>YayinKonu</code>, <code>YayinAnahtarKelime</code>,
      <code>YayinYillikAtif</code>) satır satır taşınmıştır.</li>
  <li>Bir yazarın aynı yayındaki birden çok kurumu <code>YayinYazarKurum</code> tablosunda ayrı satırlardır.</li>
  <li>Her tablonun birincil anahtarı vardır; bağlantı tablolarında bileşik birincil anahtar kullanılmıştır.</li>
</ul>
<h2>İkinci normal form (2NF)</h2>
<p><i>Koşul: 1NF sağlanır ve anahtar olmayan her kolon, bileşik anahtarın bir parçasına değil tamamına
bağlıdır.</i></p>
<ul>
  <li><code>YayinYazar (YayinID, YazarID)</code>: <code>YazarSirasi</code> ve <code>SorumluYazarMi</code> ancak yayın
      ve yazar birlikte bilindiğinde anlam taşır. Yalnızca yazara bağlı olan ad ve ORCID <code>Yazar</code>
      tablosunda, yalnızca yayına bağlı olan başlık ve tarih <code>Yayin</code> tablosundadır.</li>
  <li><code>YayinKonu (YayinID, KonuID)</code>: <code>Skor</code> ve <code>BirincilMi</code> eşleşmenin kendisine aittir;
      konu adı <code>Konu</code> tablosundadır.</li>
  <li><code>UlkeArGeGostergesi (UlkeKodu, Yil)</code>: oran, ülke ve yıl çiftine bağlıdır; ülke adı burada
      tekrarlanmaz.</li>
</ul>
<h2>Üçüncü normal form (3NF)</h2>
<p><i>Koşul: 2NF sağlanır ve anahtar olmayan kolonlar birbirine (geçişli olarak) bağlı değildir.</i></p>
<ul>
  <li><b>Yayın → Dergi → Yayıncı:</b> Yayıncı adı yayına değil dergiye bağlıdır. <code>Yayin</code> yalnızca
      <code>DergiID</code>, <code>Dergi</code> yalnızca <code>YayinciID</code> tutar.</li>
  <li><b>Kurum → Ülke → Bölge:</b> Bölge ve gelir grubu kuruma değil ülkeye bağlıdır; <code>Kurum</code> yalnızca
      <code>UlkeKodu</code> tutar.</li>
  <li><b>Konu → Alt Alan → Alan → Ana Alan:</b> Bir yayının alanı, birincil konusundan türetilir. Alan adları
      yayın satırında tekrarlanmaz; hiyerarşinin her düzeyi kendi tablosundadır.</li>
  <li><b>Tür, dil, kurum türü, veri kaynağı:</b> Açıklayıcı adlar sözlük tablolarında tutulur; ana tablolarda
      yalnızca anahtarları bulunur. Böylece bir ad tek yerden düzeltilir.</li>
  <li><b>Türetilen değerler saklanmaz:</b> Bir yayının yazar sayısı, bir kurumun yayın sayısı, bir yazarın
      toplam atıfı gibi değerler tablolarda tutulmaz; görünümlerde (<code>vw_KurumPerformans</code>,
      <code>vw_YazarPerformans</code> ...) sorgu anında hesaplanır. <code>Yayin.YayinYili</code> kolonu elle
      girilen bir değer değil, <code>YayinTarihi</code>'nden veritabanının hesapladığı bir kolondur; tarih ile yıl
      arasında tutarsızlık oluşamaz.</li>
</ul>
<p class="not"><b>Bilinçli bir tasarım kararı:</b> <code>Yayin.AtifSayisi</code> (toplam atıf) ile
<code>YayinYillikAtif</code> tablosundaki yıllık değerler aynı bilginin tekrarı değildir. Kaynak, yıllık dökümü
yalnızca son yıllar için verir; daha eski atıflar yalnızca toplamın içindedir. Bu nedenle toplam, yıllık
satırlardan hesaplanamayan bağımsız bir bilgidir ve ayrı kolon olarak tutulmuştur.</p>
<h2>Sonuç</h2>
<p>24 tablonun tamamında anahtar olmayan her kolon yalnızca tablonun anahtarına, anahtarın tamamına ve
anahtardan başka hiçbir şeye bağlıdır. Tasarım 3NF'yi sağlamaktadır; bunun pratik sonucu, hiçbir bilginin
(yazar adı, kurum adı, alan adı ...) birden fazla yerde tutulmaması ve güncelleme, ekleme, silme
anormalliklerinin oluşmamasıdır.</p>"""


def dml_komutlari() -> list[dict]:
    """03_dml_ornekleri.sql dosyasındaki numaralı komutları ayrıştırır."""
    metin = (KOK / "Scripts" / "sql" / "03_dml_ornekleri.sql").read_text(encoding="utf-8")
    parcalar = re.split(r"^-- ([IUD]\d\d) - (.+)$", metin, flags=re.M)
    komutlar = []
    for i in range(1, len(parcalar), 3):
        no, ad, govde = parcalar[i], parcalar[i + 1].strip(), parcalar[i + 2]
        satirlar = govde.strip("\n").split("\n")
        yorum = [s[2:].strip() for s in satirlar if s.startswith("--")]
        ilk_kod = next(k for k, s in enumerate(satirlar) if not s.startswith("--"))
        sql = "\n".join(satirlar[ilk_kod:])
        sql = re.split(r"\n\s*\n(?=/\*|-- |SET @|COMMIT)|\nSET @YayinID", sql)[0].strip()
        komutlar.append({"no": no, "ad": ad, "amac": re.sub(r"^Amaç:\s*", "", " ".join(yorum)), "sql": sql})
    return komutlar


def sql_bolumu(v: Veri) -> str:
    p = ["""
<h1 id="sql">SQL Sorguları ve Açıklamaları</h1>
<p>Projedeki bütün SQL kodları <code>TumKodlar.sql</code> dosyasında, numaralandırılmış ve amaçları yorum olarak
yazılmış biçimde yer alır. SELECT ve analiz sorguları web uygulamasındaki <b>SQL Sorgu ve Raporlama
Paneli</b>nde aynı numaralarla listelenir; her sorgunun kodu görülebilir, parametreleri girilebilir ve
“Çalıştır” düğmesiyle sonuç tablosu ile kayıt sayısı alınabilir. Kullanıcı serbest SQL yazamaz; yalnızca
katalogdaki sorgular, girilen değerler parametre olarak bağlanarak çalıştırılır.</p>
<h2>Asgari sorgu sayılarının karşılanması</h2>"""]
    d = tumkodlar_uret.dml_sayilari()
    satirlar = [[e(baslik), str(istenen), f"<b>{len(nolar)}</b>",
                 ", ".join(str(n) for n in nolar[:14]) + (" …" if len(nolar) > 14 else "")]
                for baslik, istenen, nolar in tumkodlar_uret.teknik_ozeti()]
    for tur in ("INSERT", "UPDATE", "DELETE"):
        satirlar.insert(("INSERT", "UPDATE", "DELETE").index(tur),
                        [tur, "5", f"<b>{d[tur]}</b>", f"{tur[0]}01 – {tur[0]}{d[tur]:02d} (ayrıca yönetim ekranlarının komutları)"])
    satirlar.append(["VIEW tanımı", "3", f"<b>{len(m.GORUNUMLER)}</b>", ", ".join(g[0] for g in m.GORUNUMLER)])
    ileri = [s["no"] for s in sorgular.SORGULAR if s["kategori"] == "İleri Düzey Analiz"]
    satirlar.append(["İleri düzey analiz problemi", "10", f"<b>{len(ileri)}</b>", f"{ileri[0]} – {ileri[-1]}"])
    p.append(tablo(["SQL konusu", "İstenen", "Yapılan", "Sorgu / komut numaraları"], satirlar, "kucuk", sayisal=(1, 2)))

    # --- INSERT / UPDATE / DELETE ---
    p.append("""
<h2>Veri ekleme, güncelleme ve silme komutları</h2>
<p>INSERT, UPDATE ve DELETE işlemleri web uygulamasının yönetim ekranlarından yapılır; ekranların çalıştırdığı
parametreli komutlar uygulamada <b>Veri Değiştirme Kodları</b> sayfasında, hangi ekrandan çalıştıklarıyla
birlikte listelenir. Aşağıdaki komutlar aynı işlemlerin <code>TumKodlar.sql</code> dosyasındaki (3. bölüm)
doğrudan çalıştırılabilir halleridir. Komutlar bir senaryo izler: örnek kayıtlar eklenir, güncellenir ve
sonunda silinir; bölümün tamamı tek bir işlem (transaction) içindedir ve gerçek veriyi değiştirmez.</p>""")
    for k in dml_komutlari():
        p.append(f'<div class="sorgu"><div class="sorgu-baslik"><h3>{k["no"]} – {e(k["ad"])}</h3>'
                 f'<p class="kucuk" style="margin-bottom:1mm"><b>Amaç:</b> {e(k["amac"])}</p></div>{kod(k["sql"])}</div>')

    # --- SELECT ve analiz sorguları ---
    p.append("""
<h2>SELECT ve analiz sorguları</h2>
<p>Her sorgu için numarası, adı, amacı, kullandığı SQL teknikleri, parametreleri (varsayılan değerleriyle),
kodu ve raporun üretildiği anda varsayılan parametrelerle döndürdüğü kayıt sayısı verilmiştir. İleri düzey
analiz sorgularında ayrıca sonucun ilk satırları örnek çıktı olarak gösterilmiştir.</p>""")
    for kategori in sorgular.KATEGORILER:
        grup = [s for s in sorgular.SORGULAR if s["kategori"] == kategori]
        p.append(f"<h2>{e(kategori)} (Sorgu {grup[0]['no']} – {grup[-1]['no']})</h2>")
        if kategori == "İleri Düzey Analiz":
            p.append("<p>Bu bölümdeki sorgular, tek bir temel sorguyla yanıtlanamayan iş problemlerini çözer: "
                     "ortak tablo ifadeleri (CTE), pencere fonksiyonları, ilişkili alt sorgular, koşullu toplama ve "
                     "birden çok veri kaynağının birleştirilmesi gibi teknikler birlikte kullanılmıştır.</p>")
        for s in grup:
            kolonlar, sonuc = v.calistir(s)
            etiketler = "".join(f'<span class="etiket">{e(t)}</span>' for t in s["teknikler"])
            prm = "; ".join(f"@{x['ad']} = {x['varsayilan']} ({x['etiket']})" for x in s["parametreler"])
            degerler = {x["ad"]: x["varsayilan"] for x in s["parametreler"]}
            tam_sql = "\n".join(filter(None, [sorgular.bildirim_satiri(s, degerler), s["sql"].strip()]))
            p.append(f'<div class="sorgu"><div class="sorgu-baslik"><h3>Sorgu {s["no"]} – {e(s["ad"])}</h3>'
                     f'<p class="kucuk" style="margin-bottom:1mm"><b>Amaç:</b> {e(s["amac"])}</p>'
                     f'<div>{etiketler}</div>'
                     + (f'<p class="kucuk soluk" style="margin:0.5mm 0 0;text-align:left"><b>Parametreler:</b> {e(prm)}</p>' if prm else "")
                     + f"</div>{kod(tam_sql)}")
            p.append(f'<p class="kucuk soluk" style="margin:-1mm 0 1mm">Sonuç: <b>{sayi(len(sonuc))}</b> kayıt'
                     + (f", {len(kolonlar)} kolon" if sonuc else " (bu parametrelerle eşleşen kayıt yok)") + ".</p>")
            if kategori == "İleri Düzey Analiz" and sonuc:
                goster = kolonlar[:8]
                p.append(tablo([e(k) for k in goster], [[e(hucre(h, 34)) for h in satir[:8]] for satir in sonuc[:5]],
                               "cikti", sayisal=tuple(i for i, h in enumerate(sonuc[0][:8])
                                                      if isinstance(h, (int, Decimal, float)) and not isinstance(h, bool))))
            p.append("</div>")
    return "".join(p)


def uygulama_bolumu() -> str:
    p = ["""
<h1 id="uygulama">Web Uygulaması ve Ekran Görüntüleri</h1>
<p>Uygulama, sol menüden ulaşılan dört grup ekrandan oluşur: <b>Dashboard</b>; <b>kayıt yönetimi</b> (yayınlar,
yazarlar, kurumlar, dergiler, yayıncılar, anahtar kelimeler); <b>sorgulama ve analiz</b> (SQL sorgu paneli,
veri değiştirme kodları, raporlar) ve <b>sistem</b> (iş kuralları, veri aktarımı). Ekrandaki bütün veriler
veritabanından dinamik olarak gelir.</p>
<h2>Dashboard göstergeleri ve grafikleri</h2>
<p>Dashboard'daki dokuz gösterge ve on grafik, sayfadaki filtreler (yıl aralığı, ana alan, erişim türü, yayın
türü) her değiştiğinde SQL sorgularıyla yeniden hesaplanır. Filtre değerleri sorgulara parametre olarak
bağlanır; her grafiğin arkasındaki SQL kodu kartın üzerindeki “SQL” düğmesiyle görülebilir.</p>
<div class="iki-sutun">"""]
    p.append(tablo(["Gösterge (KPI)", "Hesaplanışı"], [[e(a), e(b)] for a, b in m.KPI_LISTESI], "kucuk"))
    p.append(tablo(["Grafik", "Türü"], [[e(a), e(b)] for a, b in m.GRAFIK_LISTESI], "kucuk"))
    p.append("""</div>
<h2>Hata ve bilgilendirme mesajları</h2>
<ul>
  <li><b>Form doğrulama:</b> Zorunlu alan, sayı aralığı, tarih ve biçim (DOI, ORCID, ISSN) hataları formun üzerinde, alan adlarıyla birlikte gösterilir; girilen değerler korunur.</li>
  <li><b>Veritabanı kısıtları:</b> UNIQUE, CHECK ve FOREIGN KEY ihlalleri kısıt adına göre anlaşılır Türkçe mesaja çevrilir (ör. “Bu DOI numarasıyla kayıtlı bir yayın zaten var.”).</li>
  <li><b>Başarı bildirimleri:</b> Ekleme, güncelleme ve silme işlemlerinden sonra yeşil bilgi mesajı gösterilir.</li>
  <li><b>Boş sonuç:</b> Arama veya sorgu kayıt döndürmediğinde kullanıcı bilgilendirilir ve filtreleri temizleme bağlantısı sunulur.</li>
  <li><b>Onay:</b> Silme işlemleri kullanıcı onayı alınmadan yapılmaz.</li>
  <li><b>Hata sayfaları:</b> Bulunamayan kayıt (404), geçersiz istek (400) ve veritabanı bağlantı hataları için açıklayıcı sayfalar gösterilir.</li>
</ul>
<h2>Ekran görüntüleri</h2>""")
    for i, (dosya, baslik, aciklama, dilimler) in enumerate(m.EKRANLAR, start=1):
        yol = KOK / "Docs" / "ekran_goruntuleri" / dosya
        if not yol.exists():
            raise SystemExit(f"Ekran görüntüsü bulunamadı: {yol} (önce ekran_goruntuleri_al.py çalıştırın)")
        if dilimler:
            bas, bit = dilimler[0]
            cerceve = (f'<div class="cerceve" style="height:{(bit - bas) * MM_PIKSEL:.1f}mm">'
                       f'<img src="{yol.as_uri()}" style="margin-top:-{bas * MM_PIKSEL:.1f}mm"></div>')
        else:
            cerceve = f'<div class="cerceve"><img src="{yol.as_uri()}"></div>'
        p.append(f'<div class="sekil">{cerceve}<div class="alt"><b>Şekil {i}.</b> {e(baslik)}. '
                 f'<span class="soluk">{e(aciklama)}</span></div></div>')
    return "".join(p)


def test_bolumu() -> str:
    t = json.loads((KOK / "SourceCode" / "tests" / "test_sonuclari.json").read_text(encoding="utf-8"))
    satirlar = [[str(s["no"]), e(s["amac"]), e(s["islem"]), e(s["beklenen"]), e(s["gerceklesen"]),
                 f"<b>{e(s['durum'])}</b>"] for s in t["senaryolar"]]
    return f"""
<h1 id="test">Test Senaryoları</h1>
<p>Uygulama {t['toplam']} uçtan uca senaryoyla test edilmiştir. Senaryolar
<code>SourceCode/tests/test_senaryolari.py</code> dosyasında otomatikleştirilmiştir: her senaryo uygulamaya
gerçek bir istek gönderir (form gönderimi, filtreleme, sorgu çalıştırma ...), ardından sonucu doğrudan
veritabanına sorarak doğrular. Testler kendi oluşturduğu kayıtları sonunda siler. Son çalıştırma
({e(t['tarih'])}): <b>{t['toplam']} senaryodan {t['basarili']} tanesi başarılı</b>.</p>
<p>Senaryolar; ekleme, güncelleme, silme, listeleme, filtreleme, sorgulama, raporlama, hatalı veri girişi, boş
sonuç, iş kuralı ihlali ve güvenlik (SQL enjeksiyonu denemesi, CSRF) durumlarını kapsar.</p>
""" + tablo(["No", "Amaç", "Yapılan işlem", "Beklenen sonuç", "Gerçekleşen sonuç", "Durum"], satirlar, "kucuk") + """
<p class="kucuk soluk">Testleri yeniden çalıştırmak için: <code>cd SourceCode</code> &nbsp;→&nbsp;
<code>python tests/test_senaryolari.py</code></p>"""


def kapanis_bolumu(b, o) -> str:
    gorev = "".join(f"<h3>{e(u['ad'])} &nbsp;·&nbsp; {e(u['numara'])}</h3><ul>" + "".join(f"<li>{e(g)}</li>" for g in u["gorevler"]) + "</ul>"
                    for u in b["uyeler"])
    return f"""
<h1 id="gorev">{basliklar(b)["gorev"]}</h1>
{"<p>Proje tek kişi tarafından hazırlandığı için aşağıdaki görevlerin tamamı aynı kişi tarafından yerine getirilmiştir.</p>" if len(b["uyeler"]) == 1 else ""}
{gorev}
{f"<p>{e(b['ortak_gorevler'])}</p>" if b.get("ortak_gorevler") else ""}

<h1 id="sonuc">Sonuç</h1>
<p>Bu projede, Türkiye adresli akademik yayınları konu alan bir veritabanı tasarlanmış, açık kaynaklardan
otomatik olarak toplanan gerçek verilerle doldurulmuş ve bu veritabanı üzerinde çalışan web tabanlı bir analiz
platformu geliştirilmiştir. Ulaşılan sonuçlar:</p>
<ul>
  <li>Üçüncü normal forma uygun, bire bir, bire çok ve çoka çok ilişkileri içeren <b>24 tabloluk</b> bir
      veritabanı kurulmuş; iş kuralları PRIMARY KEY, FOREIGN KEY, UNIQUE, CHECK, NOT NULL ve DEFAULT
      kısıtlarıyla veritabanı düzeyinde güvence altına alınmıştır.</li>
  <li>İki açık veri kaynağından (OpenAlex ve Dünya Bankası) otomatik çekilen, temizlenen ve birleştirilen
      <b>{sayi(o['Yayin'])} yayın</b> ve bunlara bağlı toplam <b>{sayi(o['toplam'])} kayıt</b> veritabanına aktarılmış;
      veri, tekrar denetimli bir betikle periyodik olarak güncellenebilir hale getirilmiştir.</li>
  <li>Temel sorgulardan pencere fonksiyonlarına uzanan <b>{len(sorgular.SORGULAR)} SELECT / analiz sorgusu</b>, 7 görünüm
      ve ekleme, güncelleme, silme komutları yazılmış; tamamı çalıştırılarak doğrulanmıştır.</li>
  <li>Dashboard, kayıt yönetimi, arama ve filtreleme, SQL sorgu paneli, raporlar ve iş kurallarının canlı
      gösterimini içeren, verilerin tamamını veritabanından dinamik olarak alan bir web uygulaması
      geliştirilmiş ve uçtan uca senaryolarla test edilmiştir.</li>
</ul>
<p>Proje sürecinde ilişkisel tasarımın en çok fark yarattığı nokta, çoka çok ilişkilerin doğru modellenmesi
olmuştur: bir kurumun yayın sayısını doğru saymak, ancak yazar-kurum bağlantıları ayrı tablolarda tutulup
tekil sayım yapıldığında mümkündür. İkinci önemli kazanım, kuralların uygulama koduna değil veritabanı
kısıtlarına yazılmasının veri kalitesini hangi giriş yolundan bağımsız olarak koruduğunu görmek olmuştur.</p>
<h2>Geliştirilebilecek yönler</h2>
<ul>
  <li>Kullanıcı girişi ve rol tabanlı yetkilendirme (yalnızca okuyabilen / kayıt değiştirebilen kullanıcılar).</li>
  <li>Kurum ve konu adlarının tamamının Türkçeleştirilmesi (şu anda kaynak sistemdeki adlarıyla tutulmaktadır).</li>
  <li>Yayınlar arası atıf ilişkilerinin (atıf ağı) veritabanına eklenmesi.</li>
  <li>Örneklem yerine kapsamdaki tüm yayınların aktarılması ve güncellemenin zamanlanmış görev olarak sunucuda çalıştırılması.</li>
</ul>

<h1 id="github">GitHub Bağlantısı</h1>
<p>Projenin kaynak kodları, SQL dosyaları, veri dosyaları ve belgeleri aşağıdaki depoda bulunmaktadır:</p>
<p class="kod" style="font-size:11pt">{e(b['github'])}</p>
{tablo(["Depodaki dosya / klasör", "İçerik"], [
    ["<code>README.md</code>", "Proje tanıtımı, kurulum ve çalıştırma adımları"],
    ["<code>Project_Report.pdf</code>", "Bu rapor"],
    ["<code>ER_Diagram.pdf</code>", "Varlık-ilişki diyagramı"],
    ["<code>TumKodlar.sql</code>", "Veritabanı, tablolar, kısıtlar, görünümler, veri işleme komutları ve tüm sorgular"],
    ["<code>Database.bak</code>", "Verileriyle birlikte veritabanı yedeği"],
    ["<code>SourceCode/</code>", "Web uygulamasının kaynak kodları ve testler"],
    ["<code>Data/</code>", "Ham ve temizlenmiş veri dosyaları"],
    ["<code>Scripts/</code>", "Veri toplama, temizleme, aktarma, güncelleme betikleri ve SQL kurulum dosyaları"],
])}

<h1 id="kaynakca">Kaynakça</h1>
<ol>
  <li>OpenAlex. <i>OpenAlex API Documentation.</i> https://docs.openalex.org (Veri: https://api.openalex.org, lisans CC0 1.0).</li>
  <li>Priem, J., Piwowar, H., &amp; Orr, R. (2022). <i>OpenAlex: A fully-open index of scholarly works, authors, venues, institutions, and concepts.</i> arXiv:2205.01833.</li>
  <li>World Bank. <i>World Development Indicators – Research and development expenditure (% of GDP), GB.XPD.RSDV.GD.ZS.</i> https://data.worldbank.org/indicator/GB.XPD.RSDV.GD.ZS (lisans CC BY 4.0).</li>
  <li>World Bank. <i>World Bank Open Data API.</i> https://datahelpdesk.worldbank.org/knowledgebase/topics/125589</li>
  <li>Microsoft. <i>SQL Server Technical Documentation – Transact-SQL Reference.</i> https://learn.microsoft.com/sql/t-sql</li>
  <li>Pallets Projects. <i>Flask Documentation.</i> https://flask.palletsprojects.com</li>
  <li>pyodbc. <i>pyodbc Wiki.</i> https://github.com/mkleehammer/pyodbc/wiki</li>
  <li>Chart.js. <i>Chart.js Documentation.</i> https://www.chartjs.org/docs</li>
  <li>Bootstrap. <i>Bootstrap 5 Documentation.</i> https://getbootstrap.com/docs</li>
  <li>Elmasri, R., &amp; Navathe, S. B. (2016). <i>Fundamentals of Database Systems</i> (7. baskı). Pearson.</li>
  <li>Silberschatz, A., Korth, H. F., &amp; Sudarshan, S. (2019). <i>Database System Concepts</i> (7. baskı). McGraw-Hill.</li>
</ol>"""


ICINDEKILER = [
    ("grup", "Grup Üyeleri"), ("amac", "Projenin Amacı ve Kapsamı"), ("problem", "Problem Tanımı"),
    ("ihtiyac", "İhtiyaç Analizi"), ("teknoloji", "Kullanılan Teknolojiler"),
    ("kurallar", "Gereksinimler ve İş Kuralları"), ("veri", "Veri Kaynakları ve Veri Toplama Yöntemi"),
    ("er", "ER Diyagramı"), ("tablolar", "Tablo Yapıları"), ("iliskiler", "Tablolar Arası İlişkiler"),
    ("sozluk", "Veri Sözlüğü"), ("normalizasyon", "Normalizasyon"), ("sql", "SQL Sorguları ve Açıklamaları"),
    ("uygulama", "Web Uygulaması ve Ekran Görüntüleri"), ("test", "Test Senaryoları"),
    ("gorev", "Grup Üyelerinin Görev Dağılımı"), ("sonuc", "Sonuç"), ("github", "GitHub Bağlantısı"),
    ("kaynakca", "Kaynakça"),
]


def basliklar(b) -> dict:
    """Üye sayısına göre değişen bölüm başlıkları (tek kişilik projede 'grup' denmez)."""
    if len(b["uyeler"]) == 1:
        return {"grup": "Projeyi Hazırlayan", "gorev": "Görev Dağılımı"}
    return {"grup": "Grup Üyeleri", "gorev": "Grup Üyelerinin Görev Dağılımı"}


def uret() -> Path:
    b = json.loads((KOK / "proje_bilgileri.json").read_text(encoding="utf-8"))
    v = Veri()
    o = {ad: v.deger(f"SELECT COUNT(*) FROM dbo.[{ad}];") for ad, _, _ in m.TABLOLAR}
    katalog = {r[0] for r in v.satirlar("SELECT name FROM sys.tables;")}
    if katalog != set(o):
        raise SystemExit(f"rapor_metinleri.TABLOLAR ile veritabanı uyuşmuyor: {katalog ^ set(o)}")
    o["toplam"] = sum(o.values())

    icindekiler = ('<h1 style="break-before:auto">İçindekiler</h1><ol class="icindekiler">'
                   + "".join(f'<li><a href="#{k}">{e(ad)}</a></li>' for k, ad in [(k, basliklar(b).get(k, ad)) for k, ad in ICINDEKILER]) + "</ol>")
    govde = "".join([
        kapak(b), '<div style="break-before:page"></div>', icindekiler, grup_bolumu(b), amac_bolumu(v, o),
        problem_bolumu(), ihtiyac_bolumu(), teknoloji_bolumu(v, b), kural_bolumu(), veri_bolumu(v, o), er_bolumu(),
        tablo_bolumu(v, o), iliski_bolumu(v), sozluk_bolumu(v), normalizasyon_bolumu(), sql_bolumu(v),
        uygulama_bolumu(), test_bolumu(), kapanis_bolumu(b, o),
    ])
    sayfa = (f'<!doctype html><html lang="tr"><head><meta charset="utf-8"><title>Akademik Yayın Analizi - Proje Raporu</title>'
             f"<style>{STIL}</style></head><body>{govde}</body></html>")
    gecici = KOK / "Project_Report.html"
    gecici.write_text(sayfa, encoding="utf-8")
    pdf = KOK / "Project_Report.pdf"
    if not pdf_yazdir(gecici, pdf, bekleme=180):
        raise SystemExit("PDF üretilemedi; Project_Report.html dosyasını tarayıcıdan PDF olarak yazdırabilirsiniz.")
    gecici.unlink()
    return pdf


if __name__ == "__main__":
    yol = uret()
    print(f"{yol.name} üretildi ({yol.stat().st_size / 1024 / 1024:.1f} MB).")
