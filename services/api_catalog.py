"""
API listesi: hangi adres herkese açık, hangisi API anahtarı, hangisi kullanıcı oturumu ister.

/api adresinde gösterilir. Tarayıcıya sayfa, programlara JSON döner.
Yönetim ve sistem içi adresler bilerek listelenmez.
Erişim bilgisi app.py içindeki security_check ile aynı olmalıdır; tests/test_api_catalog.py bunu denetler.
"""

from html import escape

OPEN = "open"
KEY = "api_key"
LOGIN = "login"

ACCESS_INFO = {
    OPEN: {
        "title": "Açık",
        "description": "Anahtar gerekmez, doğrudan çağrılabilir.",
    },
    KEY: {
        "title": "API anahtarı ister",
        "description": "Ücretsiz anahtarınızı X-Fikir-Token başlığıyla gönderin.",
    },
    LOGIN: {
        "title": "Kullanıcı oturumu ister",
        "description": "Yalnızca site ve mobil uygulama içinden, giriş yapmış kullanıcıyla çalışır.",
    },
}

_Q = "/api/fikir/quran/v2"
_QE = _Q + "/{lang}/{edition}"
_E = "/api/fikir/esmahusna"
_P = "/api/fikir/prayer"
_C = "/api/fikir/calendar"
_H = "/api/hadith"

# (erişim, konu, yöntem, adres, açıklama)
ENDPOINTS = [
    (OPEN, "Genel", "GET", "/api", "Bu liste"),
    (OPEN, "Genel", "GET", "/api/health", "Sunucu durumu"),
    (OPEN, "Genel", "GET", "/api/fikir", "İslami içerik API'sinin özeti"),
    (OPEN, "Genel", "GET", "/api/notification-sounds", "Bildirim sesleri"),

    (KEY, "Kur'an", "GET", _Q + "/languages", "Diller"),
    (KEY, "Kur'an", "GET", _Q + "/editions", "Tüm mealler ve baskılar"),
    (KEY, "Kur'an", "GET", _Q + "/editions/{lang}", "Bir dildeki mealler"),
    (KEY, "Kur'an", "GET", _Q + "/stats", "Veri özeti"),
    (KEY, "Kur'an", "GET", _QE + "/surahs", "Sure listesi"),
    (KEY, "Kur'an", "GET", _QE + "/surah/{surah_no}", "Bir sure"),
    (KEY, "Kur'an", "GET", _QE + "/surah/{surah_no}/{ayah_no}", "Bir ayet"),
    (KEY, "Kur'an", "GET", _QE + "/juz/{juz_no}", "Bir cüz"),
    (KEY, "Kur'an", "GET", _QE + "/page/{page_no}", "Mushaf sayfası"),
    (KEY, "Kur'an", "GET", _QE + "/search", "Metinde arama"),
    (KEY, "Kur'an", "GET", _QE + "/random", "Rastgele ayet"),
    (KEY, "Kur'an", "POST", _QE + "/batch", "Birden çok ayet"),
    (KEY, "Kur'an", "GET", _Q + "/multi-edition/{surah_no}/{ayah_no}", "Bir ayeti meallerde karşılaştırma"),
    (KEY, "Kur'an", "GET", "/api/quran/tafsir/{surah}/{ayah}", "Tefsir"),
    (KEY, "Kur'an", "GET", "/api/quran/word-by-word/{surah}/{ayah}", "Kelime kelime anlam"),
    (KEY, "Kur'an", "GET", "/api/quran/audio/timings/{surah}", "Ses zamanlaması"),

    (KEY, "Kur'an sesleri", "GET", "/api/audio/quran/reciters", "Kâriler"),
    (KEY, "Kur'an sesleri", "GET", "/api/audio/quran/ayet/{sure_no}/{ayet_no}", "Ayet sesi (MP3)"),
    (KEY, "Kur'an sesleri", "GET", "/api/audio/quran/sure/{sure_no}/list", "Bir surenin sesleri"),

    (KEY, "Hadis", "GET", _H + "/languages", "Diller"),
    (KEY, "Hadis", "GET", _H + "/collections/{lang}", "Hadis kitapları"),
    (KEY, "Hadis", "GET", _H + "/{lang}/{collection}", "Bir kitaptaki hadisler"),
    (KEY, "Hadis", "GET", _H + "/{lang}/{collection}/{hadith_id}", "Bir hadis"),
    (KEY, "Hadis", "GET", _H + "/{lang}/{collection}/random", "Bir kitaptan rastgele hadis"),
    (KEY, "Hadis", "GET", _H + "/random", "Rastgele hadis"),
    (KEY, "Hadis", "GET", _H + "/search", "Hadislerde arama"),

    (KEY, "Esmaül Hüsna", "GET", _E + "/languages", "Diller"),
    (KEY, "Esmaül Hüsna", "GET", _E + "/{lang}", "99 isim"),
    (KEY, "Esmaül Hüsna", "GET", _E + "/{lang}/{no}", "Bir isim"),
    (KEY, "Esmaül Hüsna", "GET", _E + "/{lang}/categories", "Konular"),
    (KEY, "Esmaül Hüsna", "GET", _E + "/{lang}/random", "Rastgele isim"),
    (KEY, "Esmaül Hüsna", "GET", _E + "/audio-sources", "Ses kaynakları"),
    (KEY, "Esmaül Hüsna", "GET", _E + "/audio/{filename}", "İsim sesi (MP3)"),

    (KEY, "Namaz vakitleri", "GET", _P + "/turkey", "Türkiye vakitleri"),
    (KEY, "Namaz vakitleri", "GET", _P + "/global", "Koordinata göre vakitler"),
    (KEY, "Namaz vakitleri", "GET", _P + "/methods", "Hesaplama yöntemleri"),
    (KEY, "Namaz vakitleri", "GET", _P + "/cities", "Türkiye il ve ilçeleri"),
    (KEY, "Namaz vakitleri", "GET", _P + "/geocode", "Koordinattan şehir bulma"),
    (KEY, "Namaz vakitleri", "GET", _P + "/global-cities", "Dünya şehirleri"),

    (KEY, "Takvim", "GET", _C + "/today", "Bugünün hicri ve miladi tarihi"),
    (KEY, "Takvim", "GET", _C + "/special-days", "Dini günler"),
    (KEY, "Takvim", "GET", _C + "/next-special-day", "Sıradaki dini gün"),
    (KEY, "Takvim", "GET", _C + "/hijri-to-gregorian", "Hicriden miladiye"),
    (KEY, "Takvim", "GET", _C + "/gregorian-to-hijri", "Miladiden hicriye"),
    (KEY, "Takvim", "GET", _C + "/month", "Aylık takvim"),

    (KEY, "Tarih ve günlük içerik", "GET", "/api/fikir/history/eras", "İslam tarihi dönemleri"),
    (KEY, "Tarih ve günlük içerik", "GET", "/api/fikir/history/events", "İslam tarihi olayları"),
    (KEY, "Tarih ve günlük içerik", "GET", "/api/fikir/daily-reflections", "Günün ayeti, hadisi ve ismi"),

    (KEY, "Durum", "GET", "/api/fikir/status/health", "API durumu"),
    (KEY, "Durum", "GET", "/api/fikir/statistics", "Kullanım özeti"),

    (LOGIN, "Hesap", "GET", "/api/user/me", "Profil bilgisi"),
    (LOGIN, "Hesap", "POST", "/api/user/api-key", "API anahtarı oluşturma"),
    (LOGIN, "Hesap", "GET", "/api/user/api-stats", "Anahtarın kullanım özeti"),
    (LOGIN, "Hesap", "GET", "/api/sessions", "Açık oturumlar"),
]


def catalog():
    """Erişim türüne göre gruplanmış liste."""
    groups = {
        access: {**info, "count": 0, "endpoints": []}
        for access, info in ACCESS_INFO.items()
    }
    for access, topic, method, path, desc in ENDPOINTS:
        groups[access]["endpoints"].append(
            {"method": method, "path": path, "topic": topic, "description": desc}
        )
        groups[access]["count"] += 1
    return groups


def render_html(portal_url: str) -> str:
    """Aynı listenin tarayıcıda okunan hali."""
    portal = escape(portal_url, quote=True)
    sections = []
    for access, group in catalog().items():
        rows, last_topic = [], None
        for item in group["endpoints"]:
            if item["topic"] != last_topic:
                last_topic = item["topic"]
                rows.append(f'<tr><th colspan="3" scope="colgroup">{escape(last_topic)}</th></tr>')
            rows.append(
                f'<tr><td>{item["method"]}</td><td><code>{escape(item["path"])}</code></td>'
                f'<td>{escape(item["description"])}</td></tr>'
            )
        sections.append(
            f'<section class="{access}"><h2>{escape(group["title"])} <span>{group["count"]} adres</span></h2>'
            f'<p>{escape(group["description"])}</p>'
            f'<div class="kaydir"><table>{"".join(rows)}</table></div></section>'
        )

    return f"""<!doctype html>
<html lang="tr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<title>API adresleri | Dolunay Digital</title>
<style>
:root {{ color-scheme: light dark; --zemin:#fff; --yazi:#14204a; --soluk:#56608a; --cizgi:#d5dbee; --bag:#1d3faa; --acik:#18794e; --anahtar:#9a5b00; --oturum:#b3261e; }}
@media (prefers-color-scheme: dark) {{ :root {{ --zemin:#101735; --yazi:#eef1fb; --soluk:#aab3d6; --cizgi:#2c3765; --bag:#9db4ff; --acik:#63d29b; --anahtar:#f7c62b; --oturum:#ff9c91; }} }}
body {{ margin:0; background:var(--zemin); color:var(--yazi); font:16px/1.55 system-ui,sans-serif; }}
main {{ max-width:60rem; margin:0 auto; padding:2.5rem 1.25rem 4rem; }}
h1 {{ font-size:2rem; line-height:1.2; margin:0 0 .5rem; }}
h2 {{ font-size:1.3rem; margin:2.75rem 0 .25rem; padding-left:.75rem; border-left:.35rem solid var(--renk); }}
h2 span {{ font-weight:400; font-size:1rem; color:var(--soluk); }}
p {{ margin:.25rem 0 1rem; max-width:65ch; color:var(--soluk); }}
a {{ color:var(--bag); }}
.open {{ --renk:var(--acik); }} .api_key {{ --renk:var(--anahtar); }} .login {{ --renk:var(--oturum); }}
.kaydir {{ overflow-x:auto; }}
table {{ border-collapse:collapse; width:100%; }}
th {{ text-align:left; padding:1.1rem .75rem .35rem 0; }}
td {{ padding:.4rem .75rem .4rem 0; border-top:1px solid var(--cizgi); vertical-align:top; }}
td:first-child {{ color:var(--soluk); width:3.5rem; }}
code {{ font:.92em/1.5 ui-monospace,Consolas,monospace; white-space:nowrap; }}
</style>
</head>
<body><main>
<h1>API adresleri</h1>
<p>Hangi adresin açık olduğunu, hangisinin anahtar istediğini gösterir. Örnekler ve ücretsiz anahtar için <a href="{portal}/doc">belgelere</a> veya <a href="{portal}/">siteye</a> gidin.</p>
{"".join(sections)}
</main></body>
</html>"""
