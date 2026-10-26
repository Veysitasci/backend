# -*- coding: utf-8 -*-
"""
Dynamic Rendering / Prerendering System for Bots and AI Crawlers
Detects search engine and LLM bots (Googlebot, GPTBot, ClaudeBot, etc.) 
and serves a clean, fast, premium, semantic, and localized HTML page.
"""
import re
from datetime import datetime
from flask import request

# Bot detection patterns (User-Agent based)
BOT_USER_AGENTS = [
    # Search Engines
    r'googlebot', r'bingbot', r'yandexbot', r'duckduckbot', r'baiduspider',
    r'applebot', r'ia_archiver', r'sogou', r'exabot', r'seznambot',
    # AI / LLM Crawlers
    r'gptbot', r'chatgpt-user', r'oai-searchbot',
    r'claudebot', r'claude-web', r'anthropic',
    r'perplexity', r'perplexitybot',
    r'google-extended', r'gemini',
    r'cohere-ai', r'bytespider', r'meta-externalagent',
    # Social Media Crawlers
    r'twitterbot', r'facebookexternalhit', r'facebookbot',
    r'linkedinbot', r'pinterest', r'whatsapp',
    r'telegrambot', r'discordbot', r'slackbot',
    # Other Crawlers
    r'embedly', r'rogersbot', r'showyoubot', r'outbrain',
    r'vkshare', r'w3c_validator', r'feedfetcher',
    r'mediapartners', r'adsbot', r'apis-google',
    r'semrushbot', r'ahrefsbot', r'mj12bot', r'dotbot',
    # Generic bot indicators
    r'bot/', r'crawler', r'spider', r'scraper',
    r'headless', r'phantom', r'selenium',
    r'wget', r'curl', r'python-requests', r'python-urllib',
    r'go-http-client', r'java/', r'apache-httpclient',
    r'node-fetch', r'axios/', r'undici',
]

# SPA routes that should be prerendered for non-browser clients
PRERENDERABLE_ROUTES = {'', 'about', 'doc', 'guidelines', 'support', 'privacy', 'kvkk', 'status', 'calendar'}

def is_bot_request():
    """
    Detects if the incoming request is from a search engine, AI bot, or crawler.
    Uses a two-layer approach:
      1. User-Agent pattern matching (catches known bots)
      2. Heuristic check for non-browser clients on SPA routes
         (catches AI web search tools that use generic UAs)
    """
    ua = (request.headers.get('User-Agent') or '').lower()
    
    # Layer 1: Direct User-Agent matching
    if ua and any(re.search(pattern, ua) for pattern in BOT_USER_AGENTS):
        return True
    
    # Layer 2: Heuristic — if the request is for a known SPA route and
    # the client doesn't look like a real browser, serve prerendered content.
    # Real browsers send complex Accept headers including text/html with quality values.
    # Bots/crawlers typically send simple Accept: */* or text/html only.
    path = request.path.strip('/')
    if path in PRERENDERABLE_ROUTES:
        accept = request.headers.get('Accept', '')
        # Real browsers send: text/html,application/xhtml+xml,application/xml;q=0.9,image/...
        # If Accept header is missing, too simple, or doesn't contain 'xhtml', it's likely a bot
        if not accept or ('text/html' not in accept and '*/*' in accept):
            return True
        # If Accept contains text/html but NOT xhtml+xml, it's a simplified bot request
        if 'text/html' in accept and 'xhtml' not in accept:
            return True
    
    return False

def get_bot_lang():
    """Determines the language for the bot request (tr, en, or ar)."""
    lang = request.args.get('lang')
    if lang in ['tr', 'en', 'ar']:
        return lang
    
    accept_lang = request.headers.get('Accept-Language', '')
    if accept_lang:
        accept_lang = accept_lang.lower()
        if accept_lang.startswith('ar'):
            return 'ar'
        elif accept_lang.startswith('en'):
            return 'en'
    return 'tr'

# Translation resources for bots
CONTENT = {
    'tr': {
        'site_title': 'FİKİR Kuran API Geliştirici Portalı',
        'site_tagline': 'İlahi Hikmet ile İnşa Edin',
        'nav_home': 'Ana Sayfa',
        'nav_about': 'Hakkımızda',
        'nav_doc': 'Dökümantasyon',
        'nav_guidelines': 'Kılavuzlar',
        'nav_support': 'Destek & İletişim',
        'nav_privacy': 'Gizlilik Politikası',
        'nav_kvkk': 'KVKK Aydınlatma Metni',
        'nav_status': 'Sistem Durumu',
        
        # Home
        'home_title': 'İlahi Hikmet ile İnşa Edin',
        'home_desc': 'FİKİR Kuran API, geliştiricilere Kuran metinleri, sesli kıraatler ve interaktif içerikler için yüksek performanslı uç noktalar sunar. Güvenli, ölçeklenebilir ve gelecek için inşa edildi.',
        'home_why_title': 'Neden FİKİR Kuran API?',
        'home_why_desc': 'Mevcut Kuran API\'larının çoğundaki katı kota sınırlamaları ve yüksek maliyetler geliştiricilerin önünü kapatıyor. Biz bu engelleri kaldırarak, ilahi kelamın dijital dünyada ücretsiz ve sınırsızca yayılmasını sağlıyoruz.',
        'home_feature_1': '48+ Dil Desteği ve Yüzlerce Edisyon',
        'home_feature_2': 'Yüksek İstek Limitleri (Dakikada 100, saatte 1000 istek)',
        'home_feature_3': 'Güvenilir ve Hızlı Alt Yapı',
        
        # About
        'about_title': 'Hakkımızda',
        'about_desc': 'Kur\'an-ı Kerim verilerini modern teknolojiyle buluşturan, geliştiriciler için tasarlanmış şeffaf ve açık bir platform.',
        'about_vision_title': 'Vizyonumuz',
        'about_vision_desc': 'Fikir öğrencileri topluluğu olarak, dijital dünyadaki dini verilerin sadece bir "metin" değil, geliştiricilerin kolayca işleyebileceği canlı bir "değer" olması gerektiğine inanıyoruz. Amacımız, geleceğin İslami projelerine yüksek teknolojili, reklamsız ve tamamen ücretsiz bir altyapı sunarak temel oluşturmaktır.',
        'about_stats_title': 'Sayılarla Fikir Quran API',
        'about_stat_1': '48+ Dil ve 120+ Meal Edisyonu',
        'about_stat_2': '25 Farklı Okuyucudan Sesli Kıraat',
        'about_stat_3': '60+ Hadis Dili & 12 Muteber Hadis Koleksiyonu',
        
        # Doc
        'doc_title': 'API Dökümantasyonu',
        'doc_intro': 'FİKİR API ile projelerinize Kuran ve İslam verilerini entegre etmek son derece kolaydır. API uç noktalarımız HTTPS üzerinden güvenli JSON formatında hizmet vermektedir.',
        'doc_auth_title': 'Kimlik Doğrulama',
        'doc_auth_desc': 'API uç noktalarımız güvenli olup "Authorization: Bearer <TOKEN>" veya "X-Fikir-Token: <KEY>" başlığı ile erişim gerektirir.',
        'doc_endpoints_title': 'Uç Noktalar (Endpoints)',
        
        # Guidelines
        'guidelines_title': 'API Kullanım Kılavuzları',
        'guidelines_intro': 'API\'mizi en verimli şekilde kullanmak ve sunucu kaynaklarını korumak için lütfen aşağıdaki kuralları takip edin.',
        'guidelines_rate_title': 'Hız Sınırları (Rate Limits)',
        'guidelines_rate_desc': 'Standart bir API anahtarı dakikada 100, saatte 1000 istek limitine sahiptir. Daha yüksek kapasite ihtiyaçları için destek ekibimizle iletişime geçebilirsiniz.',
        'guidelines_cache_title': 'Önbellekleme (Caching)',
        'guidelines_cache_desc': 'Verileri yerel olarak cacheleyerek uygulamanızı hızlandırın ve sunucu yükünü azaltın. Statik verileri (meal, ses yolları vb.) her istekte tekrar çekmek yerine önbelleğe almalısınız.',
        'guidelines_ethical_title': 'Etik ve Saygılı Kullanım',
        'guidelines_ethical_desc': 'API\'nin Kuran-ı Kerim\'in hürmetine uygun, etik projelerde kullanılması esastır. Gayriahlaki veya dinin özüne aykırı mecralarda kullanımı yasaktır.',
        
        # Support
        'support_title': 'Destek ve İletişim',
        'support_desc': 'Teknik destek, işbirlikleri ve soru bildirimleri için aşağıdaki kanalları kullanabilirsiniz.',
        'support_email': 'E-posta: destek@fikirogrencitoplulugu.org.tr',
        'support_github': 'GitHub: github.com/fikir-ogrenci-toplulugu',
        'support_discord': 'Discord Geliştirici Topluluğu: discord.gg/fikir',
        
        # Status
        'status_title': 'Sistem Durumu',
        'status_desc': 'FİKİR Quran API servislerinin anlık durumlarını, gecikme sürelerini ve operasyonel geçmişini takip edin.',
        'status_operational': 'Tüm Servisler Aktif ve Operasyonel',
        
        # Calendar
        'calendar_title': 'İslami Takvim',
        'calendar_desc': 'Hicri takvim, önemli İslami günler, kandiller ve dini bayramlar. Namaz vakitleri entegrasyonu ile günlük ibadet takibi.',
        'calendar_feature_1': 'Hicri-Miladi Takvim Dönüşümü',
        'calendar_feature_2': 'Önemli İslami Günler ve Kandiller',
        'calendar_feature_3': 'Namaz Vakitleri Entegrasyonu',
        
        # Footer
        'rights': 'FİKİR Öğrenci Topluluğu. Tüm hakları saklıdır.',
    },
    'en': {
        'site_title': 'FİKİR Quran API Developer Portal',
        'site_tagline': 'Build with Divine Wisdom',
        'nav_home': 'Home',
        'nav_about': 'About Us',
        'nav_doc': 'Documentation',
        'nav_guidelines': 'Guidelines',
        'nav_support': 'Support',
        'nav_privacy': 'Privacy Policy',
        'nav_kvkk': 'KVKK Terms',
        'nav_status': 'System Status',
        
        # Home
        'home_title': 'Build with Divine Wisdom',
        'home_desc': 'The FİKİR Quran API provides developers with high-performance endpoints for Quranic texts, audio recitations, and interactive content. Secure, scalable, and built for the future.',
        'home_why_title': 'Why FİKİR Quran API?',
        'home_why_desc': 'Strict rate limits and high costs of existing Quran APIs hinder developers. By removing these barriers, we aim to spread the divine word in the digital space freely.',
        'home_feature_1': '48+ Languages and Hundreds of Editions',
        'home_feature_2': 'High Rate Limits (100 req/min, 1000 req/hour)',
        'home_feature_3': 'Reliable and Fast Infrastructure',
        
        # About
        'about_title': 'About Us',
        'about_desc': 'A transparent and open platform designed for developers, bringing Quranic data together with modern technology.',
        'about_vision_title': 'Our Vision',
        'about_vision_desc': 'As the FİKİR Student Community, we believe digital religious data should be a live "value" for developers rather than just text. Our goal is to provide a high-tech, ad-free, and free infrastructure for future Islamic projects.',
        'about_stats_title': 'Fikir Quran API in Numbers',
        'about_stat_1': '48+ Languages and 120+ Translation Editions',
        'about_stat_2': 'High-quality Audio Recitations from 25 Qaris',
        'about_stat_3': '60+ Hadith Languages & 12 Authentic Hadith Collections',
        
        # Doc
        'doc_title': 'API Documentation',
        'doc_intro': 'Integrating Quranic and Islamic data into your projects is simple with FİKİR API. Our endpoints deliver secure JSON payloads over HTTPS.',
        'doc_auth_title': 'Authentication',
        'doc_auth_desc': 'Our API endpoints are secured and require access via the "Authorization: Bearer <TOKEN>" or "X-Fikir-Token: <KEY>" headers.',
        'doc_endpoints_title': 'API Endpoints',
        
        # Guidelines
        'guidelines_title': 'API Usage Guidelines',
        'guidelines_intro': 'Please review the following rules and recommendations to use our API efficiently and respect server resources.',
        'guidelines_rate_title': 'Rate Limiting',
        'guidelines_rate_desc': 'A standard API key allows 100 requests per minute and 1000 requests per hour. For higher limits, contact our support team.',
        'guidelines_cache_title': 'Caching',
        'guidelines_cache_desc': 'Speed up your app and reduce server load by caching static data locally instead of making network requests every time.',
        'guidelines_ethical_title': 'Ethical Use',
        'guidelines_ethical_desc': 'It is essential to use the API in ethical projects that respect the Quran. Use in unethical or inappropriate contexts is prohibited.',
        
        # Support
        'support_title': 'Support & Contact',
        'support_desc': 'You can reach us through the following channels for technical support, collaborations, or questions.',
        'support_email': 'Email: destek@fikirogrencitoplulugu.org.tr',
        'support_github': 'GitHub: github.com/fikir-ogrenci-toplulugu',
        'support_discord': 'Discord Developer Community: discord.gg/fikir',
        
        # Status
        'status_title': 'System Status',
        'status_desc': 'Track real-time status, latencies, and operational history of FİKİR Quran API services.',
        'status_operational': 'All Services Operational',
        
        # Calendar
        'calendar_title': 'Islamic Calendar',
        'calendar_desc': 'Hijri calendar, important Islamic dates, holy nights, and religious holidays. Daily worship tracking with prayer times integration.',
        'calendar_feature_1': 'Hijri-Gregorian Calendar Conversion',
        'calendar_feature_2': 'Important Islamic Dates and Holy Nights',
        'calendar_feature_3': 'Prayer Times Integration',
        
        # Footer
        'rights': 'FİKİR Student Community. All rights reserved.',
    },
    'ar': {
        'site_title': 'بوابة مطوري FİKİR Quran API',
        'site_tagline': 'ابنِ بالحكمة الإلهية',
        'nav_home': 'الرئيسية',
        'nav_about': 'من نحن',
        'nav_doc': 'التوثيق',
        'nav_guidelines': 'الإرشادات',
        'nav_support': 'الدعم والاتصال',
        'nav_privacy': 'سياسة الخصوصية',
        'nav_kvkk': 'شروط KVKK',
        'nav_status': 'حالة النظام',
        
        # Home
        'home_title': 'ابنِ بالحكمة الإلهية',
        'home_desc': 'يوفر واجهة برمجة تطبيقات القرآن من فكر للمطورين نقاط نهاية عالية الأداء للنصوص القرآنية والتلاوات الصوتية والمحتوى التفاعلي. آمن وموثوق ومبني للمستقبل.',
        'home_why_title': 'لماذا FİKİR Quran API؟',
        'home_why_desc': 'الحدود الصارمة والتكاليف المرتفعة لواجهات برمجة تطبيقات القرآن الحالية تعيق المطورين. نهدف إلى نشر الكلمة الإلهية مجانًا ودون حدود.',
        'home_feature_1': 'أكثر من 48 لغة ومئات الإصدارات',
        'home_feature_2': 'حدود طلب عالية (100 طلب/دقيقة، 1000 طلب/ساعة)',
        'home_feature_3': 'بنية تحتية موثوقة وسريعة',
        
        # About
        'about_title': 'من نحن',
        'about_desc': 'منصة شفافة ومفتوحة مصممة للمطورين، تجمع بين البيانات القرآنية والتكنولوجيا الحديثة.',
        'about_vision_title': 'رؤيتنا',
        'about_vision_desc': 'كمجتمع طلاب فكر، نؤمن بأن البيانات الدينية الرقمية يجب أن تكون قيمة حية للمطورين. هدفنا هو توفير بنية تحتية مجانية تمامًا للمشاريع الإسلامية المستقبلية.',
        'about_stats_title': 'Fikir Quran API بالأرقام',
        'about_stat_1': '48+ لغة و 120+ طبعة وترجمة',
        'about_stat_2': 'تلاوات صوتية عالية الجودة من 25 قارئًا',
        'about_stat_3': '60+ لغة للحديث و 12 مجموعة حديث معتمدة',
        
        # Doc
        'doc_title': 'توثيق واجهة API',
        'doc_intro': 'تكامل بيانات القرآن والحديث في مشاريعك أمر بسيط للغاية مع واجهة فكر. توفر نقاط النهاية لدينا استجابات JSON آمنة عبر HTTPS.',
        'doc_auth_title': 'المصادقة والترخيص',
        'doc_auth_desc': 'نقاط نهاية API مؤمنة وتتطلب الوصول عبر رأس "Authorization: Bearer <TOKEN>" أو "X-Fikir-Token: <KEY>".',
        'doc_endpoints_title': 'نقاط نهاية API',
        
        # Guidelines
        'guidelines_title': 'إرشادات الاستخدام',
        'guidelines_intro': 'يرجى مراجعة القواعد والتوصيات التالية لاستخدام واجهة API بكفاءة وحماية موارد الخادم.',
        'guidelines_rate_title': 'حدود معدل الاستخدام',
        'guidelines_rate_desc': 'يسمح مفتاح API القياسي بـ 100 طلب في الدقيقة و 1000 طلب في الساعة. لمزيد من الحدود تواصل معنا.',
        'guidelines_cache_title': 'التخزين المؤقت (Caching)',
        'guidelines_cache_desc': 'قم بتسريع تطبيقك وتقليل حمل الخادم عن طريق تخزين البيانات الثابتة محليًا بدلاً من طلبها في كل مرة.',
        'guidelines_ethical_title': 'الاستخدام الأخلاقي',
        'guidelines_ethical_desc': 'من الضروري استخدام واجهة API في مشاريع أخلاقية تحترم القرآن الكريم. يمنع استخدامها في سياقات غير مناسبة.',
        
        # Support
        'support_title': 'الدعم الفني والاتصال',
        'support_desc': 'يمكنكم التواصل معنا عبر القنوات التالية للدعم الفني، التعاون والمقترحات.',
        'support_email': 'البريد الإلكتروني: destek@fikirogrencitoplulugu.org.tr',
        'support_github': 'GitHub: github.com/fikir-ogrenci-toplulugu',
        'support_discord': 'مجتمع المطورين على ديسكورد: discord.gg/fikir',
        
        # Status
        'status_title': 'حالة النظام',
        'status_desc': 'تتبع حالة واجهة برمجة تطبيقات فكر في الوقت الفعلي وأوقات الاستجابة وسجل العمليات.',
        'status_operational': 'جميع الخدمات تعمل بشكل طبيعي',
        
        # Calendar
        'calendar_title': 'التقويم الإسلامي',
        'calendar_desc': 'التقويم الهجري، المناسبات الإسلامية الهامة، الليالي المباركة والأعياد الدينية. تتبع العبادة اليومية مع أوقات الصلاة.',
        'calendar_feature_1': 'تحويل التقويم الهجري-الميلادي',
        'calendar_feature_2': 'المناسبات الإسلامية الهامة والليالي المباركة',
        'calendar_feature_3': 'تكامل أوقات الصلاة',
        
        # Footer
        'rights': 'مجتمع طلاب فكر. جميع الحقوق محفوظة.',
    }
}

API_ENDPOINTS = [
    {"method": "GET", "path": "/fikir/quran/v2/languages", "desc_tr": "Mevcut dil listesini döner", "desc_en": "Returns available languages", "desc_ar": "يعود بقائمة اللغات المتاحة", "example": "https://api.fikirogrencitoplulugu.org.tr/quran/v2/languages"},
    {"method": "GET", "path": "/fikir/quran/v2/editions", "desc_tr": "Tüm edisyonları listeler", "desc_en": "Lists all editions", "desc_ar": "يسرد جميع الإصدارات", "example": "https://api.fikirogrencitoplulugu.org.tr/quran/v2/editions"},
    {"method": "GET", "path": "/fikir/quran/v2/editions/{lang}", "desc_tr": "Belirli dildeki edisyonlar", "desc_en": "Editions for a specific language", "desc_ar": "إصدارات لغة معينة", "example": "https://api.fikirogrencitoplulugu.org.tr/quran/v2/editions/tr"},
    {"method": "GET", "path": "/fikir/quran/v2/{lang}/{edition}/surahs", "desc_tr": "Sure listesi (114 adet)", "desc_en": "List of surahs (114)", "desc_ar": "قائمة السور (114)", "example": "https://api.fikirogrencitoplulugu.org.tr/quran/v2/tr/diyanet/surahs"},
    {"method": "GET", "path": "/fikir/quran/v2/{lang}/{edition}/surah/{no}", "desc_tr": "Tam bir sureyi getirir", "desc_en": "Returns a full surah", "desc_ar": "يجلب سورة كاملة", "example": "https://api.fikirogrencitoplulugu.org.tr/quran/v2/ar/jalalayn/surah/1"},
    {"method": "GET", "path": "/fikir/quran/v2/{lang}/{edition}/surah/{surah}/{ayah}", "desc_tr": "Tek bir ayet getirir", "desc_en": "Returns a single ayah", "desc_ar": "يجلب آية واحدة", "example": "https://api.fikirogrencitoplulugu.org.tr/quran/v2/tr/diyanet/surah/2/255"},
    {"method": "GET", "path": "/fikir/quran/v2/{lang}/{edition}/juz/{no}", "desc_tr": "Cüz getirir (1-30)", "desc_en": "Get juz (1-30)", "desc_ar": "يجلب الجزء (1-30)", "example": "https://api.fikirogrencitoplulugu.org.tr/quran/v2/tr/diyanet/juz/1"},
    {"method": "GET", "path": "/fikir/quran/v2/{lang}/{edition}/page/{no}", "desc_tr": "Mushaf sayfası (1-604)", "desc_en": "Mushaf page (1-604)", "desc_ar": "صفحة المصحف (1-604)", "example": "https://api.fikirogrencitoplulugu.org.tr/quran/v2/ar/quran-uthmani/page/1"},
    {"method": "GET", "path": "/fikir/quran/v2/{lang}/{edition}/search?q=...", "desc_tr": "Metin araması", "desc_en": "Text search", "desc_ar": "البحث في النص", "example": "https://api.fikirogrencitoplulugu.org.tr/quran/v2/tr/diyanet/search?q=sabır"},
    {"method": "GET", "path": "/fikir/quran/v2/multi-edition/{surah}/{ayah}", "desc_tr": "Aynı ayeti birden fazla edisyondan getirir", "desc_en": "Same ayah from multiple editions", "desc_ar": "نفس الآية من إصدارات متعددة", "example": "https://api.fikirogrencitoplulugu.org.tr/quran/v2/multi-edition/1/4?editions=ar.jalalayn,tr.diyanet"},
]

def render_bot_page(path, lang):
    """Generates the static, semantic HTML for the crawler bot."""
    # Normalize paths
    path = path.strip('/')
    if not path:
        page = 'home'
    elif path in ['about', 'doc', 'guidelines', 'support', 'privacy', 'kvkk', 'status', 'calendar']:
        page = path
    else:
        page = 'home'
        
    t = CONTENT[lang]
    direction = "rtl" if lang == "ar" else "ltr"
    
    # CSS Theme variable injection
    # Default is dark (Midnight Focus)
    theme_css = """
        :root {
            --bg-color: #050508;
            --panel-bg: rgba(255, 255, 255, 0.02);
            --border-color: rgba(255, 255, 255, 0.08);
            --text-color: #e2e8f0;
            --text-muted: #94a3b8;
            --accent-color: #10b981;
            --accent-glow: rgba(16, 185, 129, 0.15);
            --header-bg: rgba(5, 5, 8, 0.7);
        }
    """
    
    # HTML Shell with embedded semantic details, layout, and language support
    html = f"""<!DOCTYPE html>
<html lang="{lang}" dir="{direction}">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{t.get(page + '_title', t['site_title'])} | {t['site_title']}</title>
    <meta name="description" content="{t.get(page + '_desc', t['home_desc'])}">
    <meta name="robots" content="index, follow">
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Cairo:wght@300;400;600;700;900&family=Outfit:wght@300;400;500;600;700;900&display=swap" rel="stylesheet">
    
    <script type="application/ld+json">
    {{
        "@context": "https://schema.org",
        "@type": "SoftwareApplication",
        "name": "FİKİR - Kuran API",
        "applicationCategory": "DeveloperApplication",
        "operatingSystem": "Web",
        "url": "https://api.fikirogrencitoplulugu.org.tr",
        "description": "{t.get(page + '_desc', t['home_desc'])}",
        "author": {{
            "@type": "Organization",
            "name": "FİKİR Öğrenci Topluluğu",
            "url": "https://fikirogrencitoplulugu.org.tr"
        }}
    }}
    </script>
    <script type="application/ld+json">
    {{
        "@context": "https://schema.org",
        "@type": "Organization",
        "name": "FİKİR Öğrenci Topluluğu",
        "url": "https://fikirogrencitoplulugu.org.tr",
        "sameAs": [
            "https://github.com/fikirogt",
            "https://github.com/Veysitasci/fikir-islamic-api"
        ]
    }}
    </script>
    <style>
        {theme_css}
        * {{
            box-sizing: border-box;
            margin: 0;
            padding: 0;
        }}
        body {{
            background-color: var(--bg-color);
            color: var(--text-color);
            font-family: 'Outfit', 'Cairo', sans-serif;
            line-height: 1.6;
            padding-top: 80px;
            display: flex;
            flex-direction: column;
            min-height: 100vh;
        }}
        a {{
            color: var(--accent-color);
            text-decoration: none;
            transition: color 0.3s;
        }}
        a:hover {{
            text-decoration: underline;
        }}
        
        /* Header & Navigation */
        header {{
            position: fixed;
            top: 0;
            left: 0;
            right: 0;
            height: 80px;
            background-color: var(--header-bg);
            backdrop-filter: blur(12px);
            -webkit-backdrop-filter: blur(12px);
            border-bottom: 1px solid var(--border-color);
            z-index: 1000;
            display: flex;
            align-items: center;
            justify-content: space-between;
            padding: 0 5%;
        }}
        .logo {{
            font-weight: 900;
            font-size: 1.5rem;
            letter-spacing: -0.05em;
            color: #fff;
            display: flex;
            align-items: center;
            gap: 8px;
        }}
        .logo span {{
            color: var(--accent-color);
        }}
        nav {{
            display: flex;
            gap: 20px;
            align-items: center;
        }}
        nav a {{
            color: var(--text-muted);
            font-size: 0.9rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.05em;
        }}
        nav a.active {{
            color: var(--accent-color);
        }}
        
        /* Language Selector */
        .lang-selector {{
            display: flex;
            gap: 10px;
        }}
        .lang-btn {{
            font-size: 0.8rem;
            font-weight: 700;
            padding: 4px 8px;
            border-radius: 6px;
            border: 1px solid var(--border-color);
            background: transparent;
            color: var(--text-muted);
            cursor: pointer;
        }}
        .lang-btn.active {{
            background: var(--accent-glow);
            color: var(--accent-color);
            border-color: var(--accent-color);
        }}
        
        /* Main Container */
        main {{
            flex: 1;
            max-width: 1000px;
            margin: 40px auto;
            padding: 0 20px;
            width: 100%;
        }}
        
        /* Premium Card Layout */
        .card {{
            background: var(--panel-bg);
            border: 1px solid var(--border-color);
            border-radius: 24px;
            padding: 40px;
            margin-bottom: 30px;
            box-shadow: 0 10px 30px rgba(0,0,0,0.2);
            position: relative;
            overflow: hidden;
        }}
        .card::before {{
            content: '';
            position: absolute;
            top: 0;
            left: 0;
            width: 4px;
            height: 100%%;
            background: var(--accent-color);
        }}
        
        h1 {{
            font-size: 2.8rem;
            font-weight: 900;
            margin-bottom: 20px;
            color: #fff;
            line-height: 1.1;
        }}
        h2 {{
            font-size: 1.8rem;
            font-weight: 800;
            margin: 30px 0 15px 0;
            color: #fff;
        }}
        p {{
            color: var(--text-muted);
            font-size: 1.1rem;
            margin-bottom: 20px;
        }}
        
        /* Grid Layout */
        .grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
            gap: 20px;
            margin: 30px 0;
        }}
        .grid-item {{
            background: rgba(255,255,255,0.01);
            border: 1px solid var(--border-color);
            padding: 24px;
            border-radius: 16px;
            transition: border-color 0.3s;
        }}
        .grid-item:hover {{
            border-color: var(--accent-color);
        }}
        .grid-item h3 {{
            color: #fff;
            margin-bottom: 10px;
            font-size: 1.2rem;
            font-weight: 700;
        }}
        
        /* Endpoints list */
        .endpoint-row {{
            background: rgba(255,255,255,0.01);
            border: 1px solid var(--border-color);
            border-radius: 12px;
            padding: 16px;
            margin-bottom: 12px;
            display: flex;
            flex-direction: column;
            gap: 8px;
        }}
        .endpoint-badge {{
            display: inline-block;
            font-size: 0.75rem;
            font-weight: 900;
            padding: 4px 8px;
            border-radius: 6px;
            background: var(--accent-color);
            color: #000;
            width: fit-content;
        }}
        .endpoint-path {{
            font-family: monospace;
            font-weight: 700;
            color: #fff;
            word-break: break-all;
        }}
        .endpoint-desc {{
            color: var(--text-muted);
            font-size: 0.9rem;
        }}
        
        /* Footer */
        footer {{
            border-top: 1px solid var(--border-color);
            padding: 30px 0;
            text-align: center;
            background-color: rgba(0,0,0,0.2);
        }}
        
        /* Responsive adjustments */
        @media (max-width: 768px) {{
            header {{
                flex-direction: column;
                height: auto;
                padding: 15px;
                gap: 15px;
            }}
            body {{
                padding-top: 150px;
            }}
            h1 {{
                font-size: 2rem;
            }}
        }}
    </style>
</head>
<body>
    <header>
        <div class="logo">
            <span>FİKİR</span> QURAN API
        </div>
        <nav>
            <a href="/?lang={lang}" class="{"active" if page == 'home' else ''}">{t['nav_home']}</a>
            <a href="/about?lang={lang}" class="{"active" if page == 'about' else ''}">{t['nav_about']}</a>
            <a href="/doc?lang={lang}" class="{"active" if page == 'doc' else ''}">{t['nav_doc']}</a>
            <a href="/guidelines?lang={lang}" class="{"active" if page == 'guidelines' else ''}">{t['nav_guidelines']}</a>
            <a href="/support?lang={lang}" class="{"active" if page == 'support' else ''}">{t['nav_support']}</a>
        </nav>
        <div class="lang-selector">
            <a href="/{path}?lang=tr" class="lang-btn {"active" if lang == 'tr' else ''}">TR</a>
            <a href="/{path}?lang=en" class="lang-btn {"active" if lang == 'en' else ''}">EN</a>
            <a href="/{path}?lang=ar" class="lang-btn {"active" if lang == 'ar' else ''}">AR</a>
        </div>
    </header>

    <main>
        <div class="card">
    """
    
    # Page contents injection
    if page == 'home':
        html += f"""
            <h1>{t['home_title']}</h1>
            <p>{t['home_desc']}</p>
            
            <h2>{t['home_why_title']}</h2>
            <p>{t['home_why_desc']}</p>
            
            <div class="grid">
                <div class="grid-item">
                    <h3>{t['home_feature_1']}</h3>
                </div>
                <div class="grid-item">
                    <h3>{t['home_feature_2']}</h3>
                </div>
                <div class="grid-item">
                    <h3>{t['home_feature_3']}</h3>
                </div>
            </div>
        """
    elif page == 'about':
        html += f"""
            <h1>{t['about_title']}</h1>
            <p>{t['about_desc']}</p>
            
            <h2>{t['about_vision_title']}</h2>
            <p>{t['about_vision_desc']}</p>
            
            <h2>{t['about_stats_title']}</h2>
            <div class="grid">
                <div class="grid-item">
                    <h3>{t['about_stat_1']}</h3>
                </div>
                <div class="grid-item">
                    <h3>{t['about_stat_2']}</h3>
                </div>
                <div class="grid-item">
                    <h3>{t['about_stat_3']}</h3>
                </div>
            </div>
        """
    elif page == 'doc':
        html += f"""
            <h1>{t['doc_title']}</h1>
            <p>{t['doc_intro']}</p>
            
            <h2>{t['doc_auth_title']}</h2>
            <p>{t['doc_auth_desc']}</p>
            
            <h2>{t['doc_endpoints_title']}</h2>
            <div style="margin-top: 20px;">
        """
        for ep in API_ENDPOINTS:
            desc = ep['desc_' + lang]
            html += f"""
                <div class="endpoint-row">
                    <div class="endpoint-badge">{ep['method']}</div>
                    <div class="endpoint-path">{ep['path']}</div>
                    <div class="endpoint-desc">{desc}</div>
                    <div style="font-size: 0.8rem; color: var(--accent-color); font-family: monospace;">{ep['example']}</div>
                </div>
            """
        html += """
            </div>
        """
    elif page == 'guidelines':
        html += f"""
            <h1>{t['guidelines_title']}</h1>
            <p>{t['guidelines_intro']}</p>
            
            <h2>{t['guidelines_rate_title']}</h2>
            <p>{t['guidelines_rate_desc']}</p>
            
            <h2>{t['guidelines_cache_title']}</h2>
            <p>{t['guidelines_cache_desc']}</p>
            
            <h2>{t['guidelines_ethical_title']}</h2>
            <p>{t['guidelines_ethical_desc']}</p>
        """
    elif page == 'support':
        html += f"""
            <h1>{t['support_title']}</h1>
            <p>{t['support_desc']}</p>
            
            <div class="grid" style="grid-template-columns: 1fr;">
                <div class="grid-item">
                    <p style="font-weight: 700; color: #fff; margin-bottom: 10px;">{t['support_email']}</p>
                    <p style="font-weight: 700; color: #fff; margin-bottom: 10px;">{t['support_github']}</p>
                    <p style="font-weight: 700; color: #fff; margin-bottom: 0;">{t['support_discord']}</p>
                </div>
            </div>
        """
    elif page in ['privacy', 'kvkk']:
        title_key = page + '_title'
        # KVKK / Privacy content details
        html += f"""
            <h1>{t.get(title_key, page.upper())}</h1>
            <p>{t['rights']}</p>
            <p>FİKİR platformu KVKK ve GDPR uyumlu veri politikalarına sahiptir.</p>
        """
    elif page == 'status':
        html += f"""
            <h1>{t['status_title']}</h1>
            <p>{t['status_desc']}</p>
            <div class="grid-item" style="border-color: var(--accent-color); background: var(--accent-glow);">
                <h3 style="color: var(--accent-color);">{t['status_operational']}</h3>
            </div>
        """
    elif page == 'calendar':
        html += f"""
            <h1>{t['calendar_title']}</h1>
            <p>{t['calendar_desc']}</p>
            
            <div class="grid">
                <div class="grid-item">
                    <h3>{t['calendar_feature_1']}</h3>
                </div>
                <div class="grid-item">
                    <h3>{t['calendar_feature_2']}</h3>
                </div>
                <div class="grid-item">
                    <h3>{t['calendar_feature_3']}</h3>
                </div>
            </div>
        """
        
    html += f"""
        </div>
    </main>

    <footer>
        <p>&copy; {datetime.now().year} {t['rights']}</p>
            <a href="/privacy?lang={lang}">{t['nav_privacy']}</a> | 
            <a href="/kvkk?lang={lang}">{t['nav_kvkk']}</a> | 
            <a href="/status?lang={lang}">{t['nav_status']}</a> | 
            <a href="https://github.com/Veysitasci/fikir-islamic-api" target="_blank" rel="noopener noreferrer">GitHub</a>
        </div>
    </footer>
</body>
</html>
"""
    return html
