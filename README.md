# Akademik Yayın Analizi

**İstanbul Gedik Üniversitesi – Veritabanı Yönetim Sistemleri Dersi – Dönem Projesi**
Veritabanı Tasarımı ve Web Tabanlı Uygulama Geliştirme

Türkiye adresli akademik yayınlara ait açık verileri internetten otomatik toplayan, temizleyip ilişkisel bir
veritabanında saklayan ve web tabanlı bir uygulama üzerinden yönetilmesini, sorgulanmasını ve analiz
edilmesini sağlayan bir platform.

![Dashboard](Docs/ekran_goruntuleri/02_dashboard_filtreli.png)

## Grup Üyeleri

| Ad Soyad | Öğrenci No |
|---|---|
| Emre Saygı | 221041061 |
| Parsa Dehghani | 241041004 |

İstanbul Gedik Üniversitesi · Bilgisayar Mühendisliği Bölümü
Dersin öğretim elemanı: Dr. Öğr. Üyesi Burcu BEKTAŞ GÜNEŞ

**GitHub deposu:** <https://github.com/Sygemre/AkademikYayinAnalizi>

## Projenin Özeti

| | |
|---|---|
| Veritabanı | 24 tablo (1:1, 1:N ve M:N ilişkiler), 7 görünüm, 23 yabancı anahtar, 29 CHECK kısıtı, 1 tetikleyici; 3NF |
| Veri | 3.048 yayın, 9.943 yazar, 1.515 kurum, 2.092 dergi; 24 tabloda toplam 108.936 satır (yedekteki durum) |
| SQL | 53 SELECT / analiz sorgusu (21'i ileri düzey analiz), 31 INSERT / UPDATE / DELETE komutu |
| Uygulama | Dashboard (9 gösterge, 10 grafik), kayıt yönetimi, arama ve filtreleme, SQL sorgu paneli, raporlar, iş kurallarının canlı gösterimi, periyodik veri güncelleme |
| Test | 19 otomatik uçtan uca senaryo |

## Teslim Dosyaları

| Dosya / klasör | İçerik |
|---|---|
| [`Project_Report.pdf`](Project_Report.pdf) | Proje raporu |
| [`ER_Diagram.pdf`](ER_Diagram.pdf) | Varlık-ilişki (ER) diyagramı |
| [`TumKodlar.sql`](TumKodlar.sql) | Veritabanı, tablolar, kısıtlar, görünümler, INSERT / UPDATE / DELETE komutları ve tüm sorgular (numaralı ve açıklamalı) |
| `Database.bak` | Verileriyle birlikte veritabanı yedeği (SQL Server 2025) |
| [`SourceCode/`](SourceCode) | Web uygulamasının kaynak kodları ve testler |
| [`Data/`](Data) | Ham (`ham/*.json`) ve temizlenmiş (`temiz/*.csv`) veri dosyaları, veri kalitesi raporu |
| [`Scripts/`](Scripts) | Veri çekme, temizleme, aktarma ve güncelleme betikleri; SQL kurulum dosyaları; belge üreticileri |
| [`Docs/ekran_goruntuleri/`](Docs/ekran_goruntuleri) | Uygulama ekran görüntüleri |

## Kullanılan Teknolojiler

- **Veritabanı:** Microsoft SQL Server (Express), T-SQL
- **Sunucu tarafı:** Python 3, Flask 3, pyodbc (Microsoft ODBC Driver 18)
- **Arayüz:** HTML, Jinja2, Bootstrap 5, Bootstrap Icons, Chart.js 4 (kütüphaneler `SourceCode/static/vendor` altındadır; internet bağlantısı gerekmez)
- **Veri toplama:** Python `requests`, OpenAlex REST API, Dünya Bankası REST API
- **Sürüm kontrolü:** Git, GitHub

## Veri Kaynakları

| Kaynak | Bağlantı | Alınan veri | Lisans |
|---|---|---|---|
| OpenAlex | <https://openalex.org> · API: <https://api.openalex.org> · Belgeler: <https://docs.openalex.org> | Yayınlar, yazarlar, kurumlar, dergiler, yayıncılar, konular, anahtar kelimeler, açık erişim bilgisi, yıllık atıflar | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| Dünya Bankası Açık Veri | <https://data.worldbank.org> · API: <https://api.worldbank.org/v2> · Gösterge: [GB.XPD.RSDV.GD.ZS](https://data.worldbank.org/indicator/GB.XPD.RSDV.GD.ZS) | Ülke listesi, bölge, gelir grubu, Ar-Ge harcamasının GSYH'ye oranı | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |

**Kapsam:** 2016–2025 yıllarında yayımlanmış, en az bir yazarı Türkiye'deki bir kurumda görev yapan makale ve
derlemeler (OpenAlex'ten sabit tohumlu rastgele örneklem; periyodik güncellemeyle genişletilir).

**Veri işleme:** Veriler elle girilmemiştir. `Scripts/` altındaki betikler veriyi API'lerden çeker
(`veri_cek.py`), temizler ve iki kaynağı ülke kodu üzerinden birleştirir (`veri_temizle.py`), tekrar denetimiyle
veritabanına aktarır (`veri_aktar.py`) ve periyodik olarak günceller (`periyodik_guncelleme.py`). Eksik, hatalı
ve tekrarlanan kayıtlar için uygulanan kurallar ve sayılar raporun “Veri Kaynakları ve Veri Toplama Yöntemi”
bölümündedir.

**Kişisel veri:** Veritabanında yalnızca yayımlanmış makalelerin yazar adları ve varsa ORCID numaraları
(kamuya açık bibliyografik bilgi) bulunur. Depoda şifre, API anahtarı veya özel nitelikli kişisel veri yoktur;
her iki API de anahtar gerektirmez.

## Kurulum

### Gereksinimler

- Windows + **SQL Server 2019 veya üzeri** (Express sürümü yeterlidir)
- **Python 3.10 veya üzeri**
- **Microsoft ODBC Driver 18 for SQL Server** ([indirme sayfası](https://learn.microsoft.com/sql/connect/odbc/download-odbc-driver-for-sql-server))

### Adımlar

Depoyu indirin ve depo klasöründe bir PowerShell penceresi açın.

1. Sanal ortamı oluşturun ve paketleri kurun:

   ```powershell
   python -m venv .venv
   ```

   ```powershell
   .venv\Scripts\Activate.ps1
   ```

   ```powershell
   pip install -r SourceCode\requirements.txt
   ```

2. Veritabanını kurun ve veriyi yükleyin (internet gerekmez; yaklaşık yarım dakika sürer):

   ```powershell
   python Scripts\kurulum.py
   ```

   Bu betik `AkademikYayinDB` veritabanını, tabloları, kısıtları ve görünümleri oluşturur, ardından
   `Data/temiz` altındaki kayıtları aktarır. Tekrar çalıştırılırsa mükerrer kayıt oluşturmaz.
   İlk toplu çekimdeki 2.998 yayın yüklenir; `Database.bak` yedeğindeki ek 50 yayın sonraki periyodik
   güncellemelerle gelmiştir ([Veriyi güncelleme](#veriyi-güncelleme) adımıyla siz de yeni kayıt çekebilirsiniz).

Varsayılan ayarlar yerel `localhost\SQLEXPRESS` sunucusuna **Windows kimlik doğrulaması** ile bağlanır; şifre
gerekmez. Farklı bir sunucu, veritabanı adı veya SQL Server kullanıcısı için ortam değişkenleri kullanılır
(örnekler [`SourceCode/.env.example`](SourceCode/.env.example) dosyasındadır):

```powershell
$env:AYA_DB_SERVER = "SUNUCUADI\ORNEK"
```

### Kurulumun diğer yolları

- **Yedekten geri yükleme:** `Database.bak` dosyası SQL Server Management Studio'da *Databases → Restore
  Database* ile geri yüklenebilir. Yedek SQL Server 2025'te alınmıştır; daha eski bir sürüme geri yüklenemez,
  o durumda yukarıdaki `kurulum.py` yolunu kullanın.
- **Yalnızca SQL ile:** `TumKodlar.sql` dosyası SSMS'te açılıp çalıştırıldığında veritabanı, tablolar ve
  görünümler oluşur (veri için yine `python Scripts\veri_aktar.py` gerekir). Komut satırından:

  ```powershell
  sqlcmd -S localhost\SQLEXPRESS -E -I -f 65001 -i TumKodlar.sql
  ```

## Çalıştırma

```powershell
python SourceCode\app.py
```

Tarayıcıda <http://127.0.0.1:5000> adresini açın.

| Ekran | Adres | İçerik |
|---|---|---|
| Dashboard | `/` | Göstergeler, grafikler, filtreler; her grafiğin tablo görünümü ve SQL kodu |
| Yayınlar | `/yayinlar` | Arama, filtreleme, ekleme, güncelleme, silme, CSV dışa aktarma |
| Yazarlar, Kurumlar, Dergiler, Yayıncılar, Anahtar Kelimeler | `/yonetim/...` | Kayıt yönetimi ekranları |
| SQL Sorgu Paneli | `/sorgular` | 53 sorgu: kodu gör, parametre gir, çalıştır, sonucu indir |
| Veri Değiştirme Kodları | `/sorgular/veri-degistirme` | Ekranların çalıştırdığı INSERT / UPDATE / DELETE komutları |
| Raporlar | `/raporlar` | Kurum karnesi, dönem karşılaştırma, alan raporu |
| İş Kuralları | `/is-kurallari` | 19 iş kuralı ve canlı denemeleri |
| Veri Aktarımı | `/veri-aktarimi` | Veri kaynakları, kalite denetimi, aktarım günlüğü, güncelleme |

### Veriyi güncelleme

İnternetten yeni yayın çekmek ve atıf sayılarını yenilemek için (uygulamadaki *Veri Aktarımı* ekranından da
yapılabilir):

```powershell
python Scripts\periyodik_guncelleme.py --yeni 50 --atif 100
```

Veriyi en baştan, kaynağından yeniden üretmek için sırasıyla `veri_cek.py`, `veri_temizle.py` ve
`veri_aktar.py --sifirla` çalıştırılır.

### Testler

```powershell
cd SourceCode
```

```powershell
python tests\test_senaryolari.py
```

19 senaryo çalışır, sonuçlar ekrana ve `SourceCode/tests/test_sonuclari.json` dosyasına yazılır. Testler
kendi oluşturduğu kayıtları siler.

## Ekran Görüntüleri

| | |
|---|---|
| ![Dashboard](Docs/ekran_goruntuleri/01_dashboard.png) | ![Yayın ayrıntısı](Docs/ekran_goruntuleri/04_yayin_ayrintisi.png) |
| *Dashboard: göstergeler ve grafikler* | *Yayın ayrıntısı: yazarlar, kurumlar, anahtar kelimeler, açık erişim, yıllık atıf* |
| ![Yayın listesi](Docs/ekran_goruntuleri/03_yayin_listesi.png) | ![Sorgu paneli](Docs/ekran_goruntuleri/08_sorgu_paneli.png) |
| *Yayınlar: arama ve filtreleme* | *SQL Sorgu ve Raporlama Paneli* |
| ![Sorgu çalıştırma](Docs/ekran_goruntuleri/09_sorgu_calistirma.png) | ![İş kuralları](Docs/ekran_goruntuleri/14_is_kurallari.png) |
| *Sorgu çalıştırma: kod, parametreler, sonuç tablosu, kayıt sayısı* | *İş kurallarının canlı denemesi* |
| ![Kurum karnesi](Docs/ekran_goruntuleri/11_rapor_kurum_karnesi.png) | ![Veri aktarımı](Docs/ekran_goruntuleri/15_veri_aktarimi.png) |
| *Rapor: Kurum Karnesi* | *Veri aktarımı ve periyodik güncelleme* |

Diğer ekran görüntüleri [`Docs/ekran_goruntuleri`](Docs/ekran_goruntuleri) klasöründe ve raporda yer alır.

## Klasör Yapısı

```text
├── README.md
├── Project_Report.pdf          Proje raporu
├── ER_Diagram.pdf / .svg       ER diyagramı
├── TumKodlar.sql               Tüm SQL kodları
├── Database.bak                Veritabanı yedeği
├── proje_bilgileri.json        Grup üyeleri, GitHub bağlantısı, görev dağılımı (rapor buradan okur)
├── SourceCode/
│   ├── app.py                  Uygulamanın giriş noktası
│   ├── config.py, db.py        Ayarlar, veritabanı erişimi (parametreli sorgular)
│   ├── sorgular.py             53 sorgunun kataloğu
│   ├── varlik_tanimlari.py     Yönetim ekranlarının tanımları
│   ├── rotalar/                Ekranlar (dashboard, yayınlar, sorgu paneli, raporlar ...)
│   ├── templates/, static/     HTML şablonları, stil ve betik dosyaları
│   └── tests/                  Test senaryoları ve sonuçları
├── Scripts/
│   ├── kurulum.py              Veritabanını kurar ve veriyi yükler
│   ├── veri_cek.py             1. adım: API'lerden ham veriyi çeker
│   ├── veri_temizle.py         2. adım: temizler, doğrular, birleştirir
│   ├── veri_aktar.py           3. adım: veritabanına aktarır
│   ├── periyodik_guncelleme.py 4. adım: periyodik güncelleme
│   ├── sql/                    Şema, görünümler, veri işleme komutları
│   └── *_uret.py               TumKodlar.sql, ER diyagramı ve rapor üreticileri
├── Data/
│   ├── ham/                    API'lerden gelen ham JSON dosyaları
│   └── temiz/                  Temizlenmiş CSV dosyaları ve kalite raporu
└── Docs/ekran_goruntuleri/     Ekran görüntüleri
```

## Belgelerin Yeniden Üretilmesi

`TumKodlar.sql`, `ER_Diagram.pdf` ve `Project_Report.pdf` elle yazılmamış, veritabanından ve kaynak koddan
üretilmiştir. Kapak bilgileri (`proje_bilgileri.json`) veya veri değiştiğinde yeniden üretmek için uygulama
çalışırken `Scripts` klasöründe sırasıyla:

```powershell
python tumkodlar_uret.py --dogrula
```

```powershell
python er_diyagrami_uret.py
```

```powershell
python ekran_goruntuleri_al.py
```

```powershell
python rapor_uret.py
```

PDF üretimi için bilgisayarda Microsoft Edge veya Google Chrome kurulu olmalıdır.
