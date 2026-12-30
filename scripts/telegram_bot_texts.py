# -*- coding: utf-8 -*-
"""
Telegram botunun kısa buton yazıları ve Telegram'da görünen kimliği (ad, açıklama, komutlar, logo).
Buton yazıları sadedir: emoji ve teknik ek ("Modal", "MP3") kullanılmaz.
"""
import os

LOGO_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'assets', 'telegram_bot_logo.jpg')

LABELS = {
    "tr": {
        "lang_menu_desc": "Meal, hadis ve botun dilini seçin.",
        "no_linked_account_desc": "Hesabınız bu bota bağlı değil. Bağlarsanız giriş kodlarını ve bildirimleri Telegram'dan alırsınız.",
        "unlink_confirm_desc": "Hesabınızı ayırırsanız bu bottan giriş kodu ve bildirim alamazsınız.",
        "notify_mgmt_desc": "Açmak ya da kapatmak için dokunun.",
        "bot_title": "Dolunay Kur'an Asistanı",
        "welcome_title": "Dolunay Kur'an Asistanı",
        "account_synced": "Hesabınız bu bota bağlı.",
        "unlink_success_desc": "Hesabınız bu bottan ayrıldı.",
        "searching_location": "aranıyor...",
        "hello": "Merhaba",
        "menu_text": "Ne yapmak istersiniz?",
        "b_verse": "Günün ayeti", "b_hadith": "Hadis", "b_prayer": "Namaz vakitleri", "b_surahs": "Sureler",
        "b_search": "Kelime ara", "b_settings": "Ayarlar", "b_site": "Siteyi aç", "b_home": "Ana menü",
        "b_back": "Geri", "b_account": "Hesabım", "b_link": "Hesabı bağla", "b_lang": "Dil", "b_city": "Şehir",
        "b_notify": "Bildirimler", "b_more_verse": "Başka ayet", "b_more_hadith": "Başka hadis",
        "b_listen": "Dinle", "b_listen_meal": "Meali dinle", "b_listen_ar": "Arapça dinle", "b_read": "Sitede oku",
        "b_code": "Telegram ile giriş kodu", "b_test": "Deneme bildirimi", "b_unlink": "Hesabı ayır",
        "b_unlink_yes": "Evet, ayır", "b_cancel": "Vazgeç", "b_city_search": "Başka yer ara",
        "b_change_city": "Şehri değiştir", "b_prev": "Önceki", "b_next": "Sonraki", "b_all_surahs": "Sure listesi",
        "verse": "ayet",
        "surah_list_text": "Bir sure seçin ya da adını yazın.",
        "search_prompt": "Mealde aramak istediğiniz kelimeyi yazın.",
        "ayah_prompt": "Sure ve ayet numarasını yazın. Örnek: 2 255",
        "city_prompt": "Şehir, ilçe ya da köy adını yazın. Örnek: Samsun Bafra",
        "city_text": "Namaz vakitleri için şehrinizi seçin.",
        "results_text": "Açmak için bir ayet seçin.",
        "load_error": "Şu anda yüklenemedi. Biraz sonra tekrar deneyin.",
        "bad_ayah": "Bu surede {count} ayet var.",
        "help_text": "Butonlara dokunarak ilerleyebilirsiniz.\n\nDoğrudan yazabilecekleriniz:\n• Sure adı: Yasin\n• Sure ve ayet: 2 255",
    },
    "en": {
        "lang_menu_desc": "Choose the language for translations, hadith and the bot.",
        "no_linked_account_desc": "Your account is not linked to this bot. Link it to get login codes and notifications in Telegram.",
        "unlink_confirm_desc": "If you unlink, you will no longer get login codes or notifications from this bot.",
        "notify_mgmt_desc": "Tap to turn on or off.",
        "bot_title": "Dolunay Quran Assistant",
        "welcome_title": "Dolunay Quran Assistant",
        "account_synced": "Your account is linked to this bot.",
        "unlink_success_desc": "Your account has been unlinked from this bot.",
        "searching_location": "searching...",
        "hello": "Hello",
        "menu_text": "What would you like to do?",
        "b_verse": "Verse of the day", "b_hadith": "Hadith", "b_prayer": "Prayer times", "b_surahs": "Surahs",
        "b_search": "Search a word", "b_settings": "Settings", "b_site": "Open website", "b_home": "Main menu",
        "b_back": "Back", "b_account": "My account", "b_link": "Link account", "b_lang": "Language", "b_city": "City",
        "b_notify": "Notifications", "b_more_verse": "Another verse", "b_more_hadith": "Another hadith",
        "b_listen": "Listen", "b_listen_meal": "Listen to translation", "b_listen_ar": "Listen in Arabic",
        "b_read": "Read on website",
        "b_code": "Login code via Telegram", "b_test": "Test notification", "b_unlink": "Unlink account",
        "b_unlink_yes": "Yes, unlink", "b_cancel": "Cancel", "b_city_search": "Search another place",
        "b_change_city": "Change city", "b_prev": "Previous", "b_next": "Next", "b_all_surahs": "Surah list",
        "verse": "verses",
        "surah_list_text": "Choose a surah or type its name.",
        "search_prompt": "Type the word you want to find in the translation.",
        "ayah_prompt": "Type the surah and verse number. Example: 2 255",
        "city_prompt": "Type a city, district or village. Example: Berlin",
        "city_text": "Choose your city for prayer times.",
        "results_text": "Choose a verse to open it.",
        "load_error": "This could not be loaded. Please try again shortly.",
        "bad_ayah": "This surah has {count} verses.",
        "help_text": "Tap the buttons to get around.\n\nYou can also type:\n• A surah name: Yasin\n• Surah and verse: 2 255",
    },
    "ar": {
        "lang_menu_desc": "اختر لغة الترجمة والحديث والبوت.",
        "no_linked_account_desc": "حسابك غير مرتبط بهذا البوت. اربطه لتصلك رموز الدخول والإشعارات في تيليجرام.",
        "unlink_confirm_desc": "إذا فصلت الحساب فلن تصلك رموز الدخول أو الإشعارات من هذا البوت.",
        "notify_mgmt_desc": "اضغط للتشغيل أو الإيقاف.",
        "bot_title": "مساعد دولوناي للقرآن",
        "welcome_title": "مساعد دولوناي للقرآن",
        "account_synced": "حسابك مرتبط بهذا البوت.",
        "unlink_success_desc": "تم فصل حسابك عن هذا البوت.",
        "searching_location": "جارٍ البحث...",
        "hello": "مرحبًا",
        "menu_text": "ماذا تريد أن تفعل؟",
        "b_verse": "آية اليوم", "b_hadith": "حديث", "b_prayer": "مواقيت الصلاة", "b_surahs": "السور",
        "b_search": "بحث عن كلمة", "b_settings": "الإعدادات", "b_site": "فتح الموقع", "b_home": "القائمة الرئيسية",
        "b_back": "رجوع", "b_account": "حسابي", "b_link": "ربط الحساب", "b_lang": "اللغة", "b_city": "المدينة",
        "b_notify": "الإشعارات", "b_more_verse": "آية أخرى", "b_more_hadith": "حديث آخر",
        "b_listen": "استماع", "b_listen_meal": "استماع للترجمة", "b_listen_ar": "استماع", "b_read": "القراءة في الموقع",
        "b_code": "رمز الدخول عبر تيليجرام", "b_test": "إشعار تجريبي", "b_unlink": "فصل الحساب",
        "b_unlink_yes": "نعم، افصل", "b_cancel": "إلغاء", "b_city_search": "بحث عن مكان آخر",
        "b_change_city": "تغيير المدينة", "b_prev": "السابق", "b_next": "التالي", "b_all_surahs": "قائمة السور",
        "verse": "آية",
        "surah_list_text": "اختر سورة أو اكتب اسمها.",
        "search_prompt": "اكتب الكلمة التي تريد البحث عنها.",
        "ayah_prompt": "اكتب رقم السورة والآية. مثال: 2 255",
        "city_prompt": "اكتب اسم المدينة أو القرية.",
        "city_text": "اختر مدينتك لمواقيت الصلاة.",
        "results_text": "اختر آية لفتحها.",
        "load_error": "تعذّر التحميل الآن. حاول مرة أخرى بعد قليل.",
        "bad_ayah": "عدد آيات هذه السورة {count}.",
        "help_text": "استخدم الأزرار للتنقل.\n\nيمكنك أيضًا كتابة:\n• اسم السورة\n• رقم السورة والآية: 2 255",
    },
    "ru": {
        "lang_menu_desc": "Выберите язык перевода, хадисов и бота.",
        "no_linked_account_desc": "Ваш аккаунт не привязан к этому боту. Привяжите его, чтобы получать коды входа и уведомления в Telegram.",
        "unlink_confirm_desc": "После отвязки вы не будете получать коды входа и уведомления от этого бота.",
        "notify_mgmt_desc": "Нажмите, чтобы включить или выключить.",
        "bot_title": "Dolunay: помощник по Корану",
        "welcome_title": "Dolunay: помощник по Корану",
        "account_synced": "Ваш аккаунт привязан к этому боту.",
        "unlink_success_desc": "Ваш аккаунт отвязан от этого бота.",
        "searching_location": "идёт поиск...",
        "hello": "Здравствуйте",
        "menu_text": "Что вы хотите сделать?",
        "b_verse": "Аят дня", "b_hadith": "Хадис", "b_prayer": "Время намаза", "b_surahs": "Суры",
        "b_search": "Поиск слова", "b_settings": "Настройки", "b_site": "Открыть сайт", "b_home": "Главное меню",
        "b_back": "Назад", "b_account": "Мой аккаунт", "b_link": "Привязать аккаунт", "b_lang": "Язык", "b_city": "Город",
        "b_notify": "Уведомления", "b_more_verse": "Другой аят", "b_more_hadith": "Другой хадис",
        "b_listen": "Слушать", "b_listen_meal": "Слушать перевод", "b_listen_ar": "Слушать на арабском",
        "b_read": "Читать на сайте",
        "b_code": "Код входа в Telegram", "b_test": "Пробное уведомление", "b_unlink": "Отвязать аккаунт",
        "b_unlink_yes": "Да, отвязать", "b_cancel": "Отмена", "b_city_search": "Найти другое место",
        "b_change_city": "Сменить город", "b_prev": "Назад", "b_next": "Далее", "b_all_surahs": "Список сур",
        "verse": "аятов",
        "surah_list_text": "Выберите суру или напишите её название.",
        "search_prompt": "Напишите слово для поиска в переводе.",
        "ayah_prompt": "Напишите номер суры и аята. Пример: 2 255",
        "city_prompt": "Напишите город, район или село. Пример: Казань",
        "city_text": "Выберите город для времени намаза.",
        "results_text": "Выберите аят, чтобы открыть его.",
        "load_error": "Сейчас не удалось загрузить. Попробуйте чуть позже.",
        "bad_ayah": "Количество аятов в этой суре: {count}.",
        "help_text": "Пользуйтесь кнопками.\n\nМожно также написать:\n• название суры: Yasin\n• суру и аят: 2 255",
    },
    "fr": {
        "lang_menu_desc": "Choisissez la langue des traductions, des hadiths et du bot.",
        "no_linked_account_desc": "Votre compte n'est pas lié à ce bot. Liez-le pour recevoir les codes de connexion et les notifications dans Telegram.",
        "unlink_confirm_desc": "Si vous dissociez le compte, ce bot ne vous enverra plus de codes ni de notifications.",
        "notify_mgmt_desc": "Touchez pour activer ou désactiver.",
        "bot_title": "Dolunay, assistant du Coran",
        "welcome_title": "Dolunay, assistant du Coran",
        "account_synced": "Votre compte est lié à ce bot.",
        "unlink_success_desc": "Votre compte a été dissocié de ce bot.",
        "searching_location": "recherche en cours...",
        "hello": "Bonjour",
        "menu_text": "Que souhaitez-vous faire ?",
        "b_verse": "Verset du jour", "b_hadith": "Hadith", "b_prayer": "Heures de prière", "b_surahs": "Sourates",
        "b_search": "Chercher un mot", "b_settings": "Réglages", "b_site": "Ouvrir le site", "b_home": "Menu principal",
        "b_back": "Retour", "b_account": "Mon compte", "b_link": "Lier le compte", "b_lang": "Langue", "b_city": "Ville",
        "b_notify": "Notifications", "b_more_verse": "Autre verset", "b_more_hadith": "Autre hadith",
        "b_listen": "Écouter", "b_listen_meal": "Écouter la traduction", "b_listen_ar": "Écouter en arabe",
        "b_read": "Lire sur le site",
        "b_code": "Code de connexion Telegram", "b_test": "Notification d'essai", "b_unlink": "Dissocier le compte",
        "b_unlink_yes": "Oui, dissocier", "b_cancel": "Annuler", "b_city_search": "Chercher un autre lieu",
        "b_change_city": "Changer de ville", "b_prev": "Précédent", "b_next": "Suivant", "b_all_surahs": "Liste des sourates",
        "verse": "versets",
        "surah_list_text": "Choisissez une sourate ou écrivez son nom.",
        "search_prompt": "Écrivez le mot à chercher dans la traduction.",
        "ayah_prompt": "Écrivez le numéro de la sourate et du verset. Exemple : 2 255",
        "city_prompt": "Écrivez une ville ou un village. Exemple : Lyon",
        "city_text": "Choisissez votre ville pour les heures de prière.",
        "results_text": "Choisissez un verset pour l'ouvrir.",
        "load_error": "Chargement impossible pour le moment. Réessayez bientôt.",
        "bad_ayah": "Cette sourate compte {count} versets.",
        "help_text": "Utilisez les boutons pour naviguer.\n\nVous pouvez aussi écrire :\n• un nom de sourate : Yasin\n• sourate et verset : 2 255",
    },
}

# Telegram sınırları: ad 64, kısa açıklama 120, açıklama 512 karakter
ABOUT = {
    "tr": {
        "short": "Kur'an meali, hadis ve namaz vakitleri. Dolunay Digital'in ücretsiz botu.",
        "long": (
            "Kur'an-ı Kerim'i Telegram'da okuyun ve dinleyin.\n\n"
            "• Sureler ve ayetler, Arapça metin ve mealiyle\n"
            "• Sesli tilavet\n"
            "• Hadisler\n"
            "• Bulunduğunuz yerin namaz vakitleri\n"
            "• Mealde kelime arama\n\n"
            "Başlamak için aşağıdaki Başlat düğmesine dokunun."
        ),
    },
    "en": {
        "short": "Quran translations, hadith and prayer times. A free bot by Dolunay Digital.",
        "long": (
            "Read and listen to the Quran in Telegram.\n\n"
            "• Surahs and verses in Arabic with translation\n"
            "• Audio recitation\n"
            "• Hadith\n"
            "• Prayer times for your location\n"
            "• Word search in translations\n\n"
            "Tap Start below to begin."
        ),
    },
    "ar": {
        "short": "القرآن وترجماته والأحاديث ومواقيت الصلاة. بوت مجاني من Dolunay Digital.",
        "long": (
            "اقرأ القرآن الكريم واستمع إليه في تيليجرام.\n\n"
            "• السور والآيات مع الترجمة\n"
            "• تلاوة صوتية\n"
            "• أحاديث\n"
            "• مواقيت الصلاة حسب موقعك\n"
            "• البحث عن كلمة\n\n"
            "اضغط على زر البدء أدناه."
        ),
    },
    "ru": {
        "short": "Переводы Корана, хадисы и время намаза. Бесплатный бот Dolunay Digital.",
        "long": (
            "Читайте и слушайте Коран в Telegram.\n\n"
            "• Суры и аяты на арабском с переводом\n"
            "• Чтение вслух\n"
            "• Хадисы\n"
            "• Время намаза для вашего места\n"
            "• Поиск слова в переводе\n\n"
            "Нажмите кнопку запуска ниже."
        ),
    },
    "fr": {
        "short": "Traductions du Coran, hadiths et heures de prière. Bot gratuit de Dolunay Digital.",
        "long": (
            "Lisez et écoutez le Coran dans Telegram.\n\n"
            "• Sourates et versets en arabe avec traduction\n"
            "• Récitation audio\n"
            "• Hadiths\n"
            "• Heures de prière de votre ville\n"
            "• Recherche d'un mot dans la traduction\n\n"
            "Touchez Démarrer ci-dessous."
        ),
    },
}

# Komut -> açıklamasının geldiği buton yazısı
COMMANDS = [
    ("start", "b_home"), ("gununayeti", "b_verse"), ("hadis", "b_hadith"), ("namaz", "b_prayer"),
    ("sure", "b_surahs"), ("ara", "b_search"), ("ayarlar", "b_settings"),
]


def apply_profile(tg_request, upload_file):
    """
    Botun Telegram'daki adını, açıklamasını, komut listesini ve logosunu ayarlar.
    Yalnızca farklı olanı gönderir; her açılışta Telegram sınırlarına takılmaz.
    """
    def read(method, data=None):
        return (tg_request(method, data or {"language_code": ""}, timeout=15) or {}).get("result")

    me = read("getMe")
    if not me:
        return False

    first_time = (read("getMyShortDescription") or {}).get("short_description") != ABOUT["tr"]["short"]
    photos = read("getUserProfilePhotos", {"user_id": me["id"], "limit": 1})
    if os.path.exists(LOGO_FILE) and (first_time or (photos is not None and not photos.get("total_count"))):
        upload_file("setMyProfilePhoto", LOGO_FILE, "logo",
                    {"photo": '{"type":"static","photo":"attach://logo"}'}, 60, "image/jpeg")

    # Boş dil kodu, listede olmayan diller içindir
    for code, lang in [("", "tr")] + [(lang, lang) for lang in ABOUT]:
        labels, about, target = LABELS[lang], ABOUT[lang], {"language_code": code}
        commands = [{"command": name, "description": labels[key]} for name, key in COMMANDS]
        if (read("getMyName", target) or {}).get("name") != labels["bot_title"]:
            tg_request("setMyName", {**target, "name": labels["bot_title"]}, timeout=15)
        if (read("getMyDescription", target) or {}).get("description") != about["long"]:
            tg_request("setMyDescription", {**target, "description": about["long"]}, timeout=15)
        if read("getMyCommands", target) != commands:
            tg_request("setMyCommands", {**target, "commands": commands}, timeout=15)
        if (read("getMyShortDescription", target) or {}).get("short_description") != about["short"]:
            tg_request("setMyShortDescription", {**target, "short_description": about["short"]}, timeout=15)
    return True
