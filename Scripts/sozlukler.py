"""
sozlukler.py - Kaynak verideki İngilizce kod/adların Türkçe karşılıkları.

Temizleme aşamasında (veri_temizle.py) kullanılır. Sözlükte bulunmayan bir
değer gelirse kaynak sistemdeki özgün ad korunur (veri kaybı olmaz).
"""

# OpenAlex "domain" kimliği -> Ana alan adı
ANA_ALANLAR = {
    1: "Yaşam Bilimleri",
    2: "Sosyal ve Beşeri Bilimler",
    3: "Fen ve Mühendislik Bilimleri",
    4: "Sağlık Bilimleri",
}

# OpenAlex "field" kimliği -> Alan adı
ALANLAR = {
    11: "Tarım ve Biyoloji Bilimleri",
    12: "Sanat ve Beşeri Bilimler",
    13: "Biyokimya, Genetik ve Moleküler Biyoloji",
    14: "İşletme, Yönetim ve Muhasebe",
    15: "Kimya Mühendisliği",
    16: "Kimya",
    17: "Bilgisayar Bilimleri",
    18: "Karar Bilimleri",
    19: "Yer ve Gezegen Bilimleri",
    20: "Ekonomi, Ekonometri ve Finans",
    21: "Enerji",
    22: "Mühendislik",
    23: "Çevre Bilimleri",
    24: "İmmünoloji ve Mikrobiyoloji",
    25: "Malzeme Bilimi",
    26: "Matematik",
    27: "Tıp",
    28: "Sinirbilim",
    29: "Hemşirelik",
    30: "Farmakoloji, Toksikoloji ve Eczacılık",
    31: "Fizik ve Astronomi",
    32: "Psikoloji",
    33: "Sosyal Bilimler",
    34: "Veterinerlik",
    35: "Diş Hekimliği",
    36: "Sağlık Meslekleri",
}

KURUM_TURLERI = {
    "education": "Üniversite",
    "healthcare": "Sağlık Kuruluşu",
    "company": "Şirket",
    "government": "Kamu Kurumu",
    "facility": "Araştırma Tesisi",
    "nonprofit": "Sivil Toplum Kuruluşu",
    "funder": "Fon Sağlayıcı",
    "archive": "Arşiv",
    "other": "Diğer",
}

YAYIN_TURLERI = {
    "article": "Makale",
    "review": "Derleme",
    "proceedings-article": "Bildiri",
    "book-chapter": "Kitap Bölümü",
}

KAYNAK_TURLERI = {
    "journal": "Dergi",
    "conference": "Konferans",
    "book series": "Kitap Serisi",
    "repository": "Depo",
}

ERISIM_TURLERI = {
    "gold": "Altın",
    "green": "Yeşil",
    "hybrid": "Hibrit",
    "bronze": "Bronz",
    "diamond": "Elmas",
}

DILLER = {
    "en": "İngilizce", "tr": "Türkçe", "de": "Almanca", "fr": "Fransızca",
    "es": "İspanyolca", "ru": "Rusça", "ar": "Arapça", "pt": "Portekizce",
    "it": "İtalyanca", "zh": "Çince", "hu": "Macarca", "ku": "Kürtçe",
    "hr": "Hırvatça", "id": "Endonezce", "ja": "Japonca", "ko": "Korece",
    "fa": "Farsça", "pl": "Lehçe", "nl": "Felemenkçe", "uk": "Ukraynaca",
    "az": "Azerbaycanca", "ro": "Rumence", "bg": "Bulgarca", "el": "Yunanca",
    "sv": "İsveççe", "cs": "Çekçe", "sr": "Sırpça", "ms": "Malayca",
    "la": "Latince", "ca": "Katalanca", "bs": "Boşnakça", "sq": "Arnavutça",
    "uz": "Özbekçe", "kk": "Kazakça", "ky": "Kırgızca", "tk": "Türkmence",
}

# Dünya Bankası bölge adı (baş kısmı) -> Türkçe
BOLGELER = {
    "Europe & Central Asia": "Avrupa ve Orta Asya",
    "Sub-Saharan Africa": "Sahra Altı Afrika",
    "Latin America & Caribbean": "Latin Amerika ve Karayipler",
    "East Asia & Pacific": "Doğu Asya ve Pasifik",
    "Middle East": "Orta Doğu ve Kuzey Afrika",
    "South Asia": "Güney Asya",
    "North America": "Kuzey Amerika",
}

GELIR_GRUPLARI = {
    "High income": "Yüksek",
    "Upper middle income": "Üst-orta",
    "Lower middle income": "Alt-orta",
    "Low income": "Düşük",
}

# Dünya Bankası listesinde yer almayan, ancak yayın verisinde geçen ülke kodları
EK_ULKELER = {
    "TW": ("Tayvan", "Doğu Asya ve Pasifik", "Yüksek"),
}

# ISO 3166-1 alpha-2 -> Türkçe ülke adı
ULKE_ADLARI = {
    "AD": "Andorra", "AE": "Birleşik Arap Emirlikleri", "AF": "Afganistan",
    "AG": "Antigua ve Barbuda", "AL": "Arnavutluk", "AM": "Ermenistan",
    "AO": "Angola", "AR": "Arjantin", "AS": "Amerikan Samoası", "AT": "Avusturya",
    "AU": "Avustralya", "AW": "Aruba", "AZ": "Azerbaycan", "BA": "Bosna-Hersek",
    "BB": "Barbados", "BD": "Bangladeş", "BE": "Belçika", "BF": "Burkina Faso",
    "BG": "Bulgaristan", "BH": "Bahreyn", "BI": "Burundi", "BJ": "Benin",
    "BM": "Bermuda", "BN": "Brunei", "BO": "Bolivya", "BR": "Brezilya",
    "BS": "Bahamalar", "BT": "Butan", "BW": "Botsvana", "BY": "Belarus",
    "BZ": "Belize", "CA": "Kanada", "CD": "Kongo Demokratik Cumhuriyeti",
    "CF": "Orta Afrika Cumhuriyeti", "CG": "Kongo Cumhuriyeti", "CH": "İsviçre",
    "CI": "Fildişi Sahili", "CL": "Şili", "CM": "Kamerun", "CN": "Çin",
    "CO": "Kolombiya", "CR": "Kosta Rika", "CU": "Küba", "CV": "Yeşil Burun Adaları",
    "CW": "Curaçao", "CY": "Kıbrıs", "CZ": "Çekya", "DE": "Almanya",
    "DJ": "Cibuti", "DK": "Danimarka", "DM": "Dominika", "DO": "Dominik Cumhuriyeti",
    "DZ": "Cezayir", "EC": "Ekvador", "EE": "Estonya", "EG": "Mısır",
    "ER": "Eritre", "ES": "İspanya", "ET": "Etiyopya", "FI": "Finlandiya",
    "FJ": "Fiji", "FM": "Mikronezya", "FO": "Faroe Adaları", "FR": "Fransa",
    "GA": "Gabon", "GB": "Birleşik Krallık", "GD": "Grenada", "GE": "Gürcistan",
    "GH": "Gana", "GI": "Cebelitarık", "GL": "Grönland", "GM": "Gambiya",
    "GN": "Gine", "GQ": "Ekvator Ginesi", "GR": "Yunanistan", "GT": "Guatemala",
    "GU": "Guam", "GW": "Gine-Bissau", "GY": "Guyana", "HK": "Hong Kong",
    "HN": "Honduras", "HR": "Hırvatistan", "HT": "Haiti", "HU": "Macaristan",
    "ID": "Endonezya", "IE": "İrlanda", "IL": "İsrail", "IM": "Man Adası",
    "IN": "Hindistan", "IQ": "Irak", "IR": "İran", "IS": "İzlanda",
    "IT": "İtalya", "JM": "Jamaika", "JO": "Ürdün", "JP": "Japonya",
    "KE": "Kenya", "KG": "Kırgızistan", "KH": "Kamboçya", "KI": "Kiribati",
    "KM": "Komorlar", "KN": "Saint Kitts ve Nevis", "KP": "Kuzey Kore",
    "KR": "Güney Kore", "KW": "Kuveyt", "KY": "Cayman Adaları", "KZ": "Kazakistan",
    "LA": "Laos", "LB": "Lübnan", "LC": "Saint Lucia", "LI": "Lihtenştayn",
    "LK": "Sri Lanka", "LR": "Liberya", "LS": "Lesotho", "LT": "Litvanya",
    "LU": "Lüksemburg", "LV": "Letonya", "LY": "Libya", "MA": "Fas",
    "MC": "Monako", "MD": "Moldova", "ME": "Karadağ", "MF": "Saint Martin",
    "MG": "Madagaskar", "MH": "Marshall Adaları", "MK": "Kuzey Makedonya",
    "ML": "Mali", "MM": "Myanmar", "MN": "Moğolistan", "MO": "Makao",
    "MP": "Kuzey Mariana Adaları", "MR": "Moritanya", "MT": "Malta",
    "MU": "Mauritius", "MV": "Maldivler", "MW": "Malavi", "MX": "Meksika",
    "MY": "Malezya", "MZ": "Mozambik", "NA": "Namibya", "NC": "Yeni Kaledonya",
    "NE": "Nijer", "NG": "Nijerya", "NI": "Nikaragua", "NL": "Hollanda",
    "NO": "Norveç", "NP": "Nepal", "NR": "Nauru", "NZ": "Yeni Zelanda",
    "OM": "Umman", "PA": "Panama", "PE": "Peru", "PF": "Fransız Polinezyası",
    "PG": "Papua Yeni Gine", "PH": "Filipinler", "PK": "Pakistan", "PL": "Polonya",
    "PR": "Porto Riko", "PS": "Filistin", "PT": "Portekiz", "PW": "Palau",
    "PY": "Paraguay", "QA": "Katar", "RO": "Romanya", "RS": "Sırbistan",
    "RU": "Rusya", "RW": "Ruanda", "SA": "Suudi Arabistan", "SB": "Solomon Adaları",
    "SC": "Seyşeller", "SD": "Sudan", "SE": "İsveç", "SG": "Singapur",
    "SI": "Slovenya", "SK": "Slovakya", "SL": "Sierra Leone", "SM": "San Marino",
    "SN": "Senegal", "SO": "Somali", "SR": "Surinam", "SS": "Güney Sudan",
    "ST": "Sao Tome ve Principe", "SV": "El Salvador", "SX": "Sint Maarten",
    "SY": "Suriye", "SZ": "Esvatini", "TC": "Turks ve Caicos Adaları",
    "TD": "Çad", "TG": "Togo", "TH": "Tayland", "TJ": "Tacikistan",
    "TL": "Doğu Timor", "TM": "Türkmenistan", "TN": "Tunus", "TO": "Tonga",
    "TR": "Türkiye", "TT": "Trinidad ve Tobago", "TV": "Tuvalu", "TZ": "Tanzanya",
    "UA": "Ukrayna", "UG": "Uganda", "US": "Amerika Birleşik Devletleri",
    "UY": "Uruguay", "UZ": "Özbekistan", "VC": "Saint Vincent ve Grenadinler",
    "VE": "Venezuela", "VG": "Britanya Virjin Adaları", "VI": "ABD Virjin Adaları",
    "VN": "Vietnam", "VU": "Vanuatu", "WS": "Samoa", "XK": "Kosova",
    "YE": "Yemen", "ZA": "Güney Afrika", "ZM": "Zambiya", "ZW": "Zimbabve",
}
