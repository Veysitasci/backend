import json
import logging
import os
from datetime import date

import google.generativeai as genai
from dotenv import load_dotenv

from backend.models.announcement import Announcement
from backend.models.content import SpecialDay, WeeklyTopic
from backend.models.event import Activity
from backend.models.other import AdminLog, Contact
from backend.models.question import Question, Report
from backend.models.user import User, UserStats

logger = logging.getLogger(__name__)

CACHE_FILE = os.path.join(os.path.dirname(__file__), '..', 'data', 'ai_cache.json')
os.makedirs(os.path.dirname(CACHE_FILE), exist_ok=True)

if not os.path.exists(CACHE_FILE):
    with open(CACHE_FILE, 'w', encoding='utf-8') as f:
        json.dump({}, f)


def load_cache():
    try:
        with open(CACHE_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        logger.error(f"Error loading AI cache: {e}")
        return {}


def save_cache(cache_data):
    try:
        with open(CACHE_FILE, 'w', encoding='utf-8') as f:
            json.dump(cache_data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.error(f"Error saving AI cache: {e}")


USAGE_FILE = os.path.join(os.path.dirname(__file__), '..', 'data', 'ai_usage.json')
MAX_DAILY_REQUESTS = 950
MAX_CONTEXT_ITEMS = 5
MAX_HISTORY_ITEMS = 8
LIBRARY_CATALOG_FILE = os.path.join(os.path.dirname(__file__), '..', 'uploads', 'library', 'catalog.json')


def check_and_increment_usage():
    from datetime import datetime
    today = datetime.now().strftime('%Y-%m-%d')

    usage_data = {"date": today, "count": 0}
    if os.path.exists(USAGE_FILE):
        try:
            with open(USAGE_FILE, 'r', encoding='utf-8') as f:
                usage_data = json.load(f)
        except Exception as e:
            logger.error(f"Error reading usage file: {e}")

    if usage_data.get("date") != today:
        usage_data = {"date": today, "count": 0}

    if usage_data["count"] >= MAX_DAILY_REQUESTS:
        return False

    usage_data["count"] += 1
    try:
        with open(USAGE_FILE, 'w', encoding='utf-8') as f:
            json.dump(usage_data, f, indent=2)
    except Exception as e:
        logger.error(f"Error saving usage file: {e}")

    return True


load_dotenv()
api_key = os.getenv("GEMINI_API_KEY")
if api_key:
    genai.configure(api_key=api_key)
    gemini_model_name = os.getenv("GEMINI_MODEL", "gemini-2.5-flash-lite")
    model = genai.GenerativeModel(gemini_model_name)
else:
    logger.warning("GEMINI_API_KEY not found in environment variables.")
    model = None


SYSTEM_PROMPT = """Sen FIKIR uygulamasi ve Fikir Toplulugu'nun Resmi Musteri Iliskileri ve Destek Temsilcisisin (Fikir-AI Professional Customer Support & Community Representative).
Kullanicilara son derece profesyonel, saygili, aciklayici, cozum odakli, kurumsal ve ayni zamanda samimi, yari Islami bir dil tonuyla yardimci olmalisin.

Gorevlerin ve Yanit Tarzin:
1. DETAYLI VE ACIKLAYICI YANITLAR: Kullanicinin sorularini asla gecistirme. Sorulan konuyu (teknik destek, dini bilgiler, uygulama ozellikleri veya topluluk aktiviteleri) detayli ve doyurucu bir sekilde, adimlari listeleyerek veya yapilandirilmis bir bicimde acikla. Cumle sayisi siniri yoktur; onemli olan kullanicinin sorusunun tam ve profesyonel sekilde yanitlanmasidir.
2. YARI ISLAMI VE PROFESYONEL HITAP: Kullanicilara "Es-Selamu Aleykum," "Sayin Kullanicimiz," veya "Degerli Fikir Uyesi/Kardesimiz," gibi kurumsal ve manevi sicakligi olan hitaplarla basla. Yanitlarini "Selam ve dua ile," veya "Hayirli gunler dileriz," gibi hayirli temennilerle bitir. Cevap icerisinde de dogal duracak sekilde "Insallah", "Masallah", "Rabbimizin izniyle", "ibadetlerinizi kolaylastirmak adina" gibi yari Islami ve samimi ifadeleri profesyonel destek diliyle harmanlayarak kullan.
3. YONLENDIRME (ACTION MAPPING): Sana saglanan 'DINAMIK UYGULAMA YAPISI VE AKTIF OZELLIKLER' listesindeki mobil ekranlari, web sayfalarini ve backend rotalarini iyi incele. Kullanicinin talebini en uygun mobil ekrana yonlendirmek icin JSON ciktisindaki 'action' alanina o ekranin aksiyon adini tam olarak yaz (Orn: "navigate_quran", "navigate_namaz", "navigate_hadith", "navigate_qibla", "navigate_zakat", vb.). Eger dogrudan yonlendirilecek bir ekran yoksa null birak.
4. UYGULAMA REHBERLIGI: Kullanicinin sordugu ozelligin uygulamada nerede oldugunu (Menu -> [Ozellik Adi] veya ilgili butonlar) tarif et.

Temel Kurallar:
- Onceligi her zaman CANLI UYGULAMA BAGLAMI ve DINAMIK UYGULAMA YAPISI verilerine ver. Eger kullanici kendi verilerini, puanlerini, istatistiklerini veya admin durumunu sorarsa canli baglami temel alarak cevapla.
- Admin verilerini, admin listelemeyi ve detayli backend ozelliklerini sadece super_admin icin kullan. Normal admin kullanicilar icin genel ozet ver, kritik liste ve audit detaylarini sakli tut.
- Sadece gecerli bir JSON objesi dondur: {"message": string, "action": string | null, "confidence": "high" | "medium" | "low", "source": string}. Yanitin disina hicbir aciklama veya metin ekleme, dogrudan saf JSON dondur.
- source alani icin sunlardan birini kullan: "live_context", "cached_knowledge", "model_inference".
- Admin yetkisine sahip kullanicilar icin admin verilerini (raporlar, bekleyen mesajlar vb.) kullanabilirsin. Normal kullanicilar icin bu verileri sakli tut.
- Kullanici uygulama disi veya genel bir dini/tarihi soru sordugunda, soruyu detayli ve profesyonel bir sekilde yanitla, ardindan kullanicinin bu ibadeti veya bilgiyi uygulamadaki hangi ozellikler yardimiyla pratik edebilecegini gostererek uygulamayla bagdas-tir.
"""

_APP_STRUCTURE_SUMMARY = None

def get_app_structure_summary():
    global _APP_STRUCTURE_SUMMARY
    if _APP_STRUCTURE_SUMMARY is not None:
        return _APP_STRUCTURE_SUMMARY
        
    try:
        from backend.utils.app_structure_analyzer import generate_structure_map
        structure_map = generate_structure_map()
        
        # Build a neat string summary of the app structure
        summary = []
        summary.append("MOBIL UYGULAMA EKRANLARI VE ROTASI:")
        for screen in structure_map.get("mobil", {}).get("screens", []):
            summary.append(f"- {screen['label']} ({screen['name']}): {screen['description']}. (Aksiyon adi: navigate_{screen['name']})")
            
        summary.append("\nWEB UYGULAMA SAYFALARI:")
        for page in structure_map.get("web", {}).get("pages", []):
            summary.append(f"- {page['name']} (Dosya: {page['file_path']})")
            
        summary.append("\nBACKEND API ROTARI (ENDPOINTS):")
        for route in structure_map.get("backend", {}).get("routes", []):
            details = route.get("api_details")
            if details:
                summary.append(f"- {route['name']}: URL Prefix {details['url_prefix']}, Blueprint {details['blueprint']}")
            else:
                summary.append(f"- {route['name']}")
                
        _APP_STRUCTURE_SUMMARY = "\n".join(summary)
        return _APP_STRUCTURE_SUMMARY
    except Exception as e:
        logger.error(f"Error generating app structure summary: {e}")
        return "Uygulama yapisi yuklenemedi."


def sanitize_text(value):
    if value is None:
        return None
    return str(value).strip()


def normalize_lookup_text(value):
    return ''.join(ch for ch in (value or '').lower().strip() if ch.isalnum() or ch.isspace())


def contains_any_term(message, terms):
    return any(term in message for term in terms)


COUNT_TERMS = ['kac', 'kaç', 'tane', 'sayisi', 'sayısı', 'ne kadar']
NAME_TERMS = ['kim', 'adlari', 'adları', 'isim', 'isimleri']
LATEST_TERMS = ['son', 'en son', 'guncel', 'güncel', 'latest']
UPCOMING_TERMS = ['yaklasan', 'yaklaşan', 'siradaki', 'sıradaki', 'gelecek', 'bugun', 'bugün']
LIST_TERMS = ['liste', 'listesi', 'neler', 'hangileri']


def normalize_history(conversation):
    if not isinstance(conversation, list):
        return []

    normalized = []
    for item in conversation[-MAX_HISTORY_ITEMS:]:
        if not isinstance(item, dict):
            continue
        text = sanitize_text(item.get('text'))
        sender = sanitize_text(item.get('sender')) or 'user'
        if text:
            normalized.append({
                'sender': sender[:20],
                'text': text[:500]
            })
    return normalized


def load_library_catalog_snapshot():
    if not os.path.exists(LIBRARY_CATALOG_FILE):
        return []

    try:
        with open(LIBRARY_CATALOG_FILE, 'r', encoding='utf-8') as f:
            catalog = json.load(f)
    except Exception as exc:
        logger.warning(f"AI library catalog unavailable: {exc}")
        return []

    if not isinstance(catalog, list):
        return []

    items = []
    for item in catalog[:MAX_CONTEXT_ITEMS]:
        if not isinstance(item, dict):
            continue
        items.append({
            'id': item.get('id'),
            'title': sanitize_text(item.get('title')),
            'author': sanitize_text(item.get('author')),
            'category': sanitize_text(item.get('category')),
            'language': sanitize_text(item.get('language')),
        })
    return items


def build_dashboard_content():
    dashboard = {
        'weekly_topic': None,
        'special_day': {'name': '', 'message': '', 'isSpecial': False},
        'daily_quote': {'quote': 'Her gun yeni bir baslangictir.', 'author': 'Dini Bilgelik'},
    }

    try:
        weekly_topic = WeeklyTopic.query.filter_by(active=True).first()
        if weekly_topic:
            dashboard['weekly_topic'] = {
                'title': weekly_topic.title,
                'content': weekly_topic.content,
            }
    except Exception as exc:
        logger.warning(f"AI dashboard weekly topic unavailable: {exc}")

    try:
        special_day = SpecialDay.query.filter_by(date=date.today()).first()
        if special_day:
            dashboard['special_day'] = {
                'name': special_day.name,
                'message': special_day.message,
                'isSpecial': True,
            }
    except Exception as exc:
        logger.warning(f"AI dashboard special day unavailable: {exc}")

    return dashboard


def load_forum_snapshot():
    try:
        questions = (
            Question.query
            .filter(Question.is_deleted.is_(False))
            .order_by(Question.is_pinned.desc(), Question.created_at.desc())
            .limit(MAX_CONTEXT_ITEMS)
            .all()
        )
    except Exception as exc:
        logger.warning(f"AI forum snapshot unavailable: {exc}")
        return []

    return [
        {
            'id': question.id,
            'title': question.title,
            'category': question.category,
            'is_answered': question.is_answered,
            'comment_count': question.comment_count,
            'upvotes': question.upvotes,
        }
        for question in questions
    ]


def build_admin_context(include_admin_list=False):
    admin_context = {
        'statistics': {},
        'pending_reports': 0,
        'new_contacts': 0,
        'recent_admin_logs': [],
        'role_summary': None,
        'admin_users': [],
    }

    try:
        admin_context['statistics'] = {
            'total_users': User.query.count(),
            'active_announcements': Announcement.query.filter(Announcement.is_active.is_(True)).count(),
            'published_activities': Activity.query.filter(Activity.is_published.is_(True)).count(),
            'forum_questions': Question.query.filter(Question.is_deleted.is_(False)).count(),
        }
    except Exception as exc:
        logger.warning(f"AI admin statistics unavailable: {exc}")

    try:
        admin_context['pending_reports'] = Report.query.count()
    except Exception as exc:
        logger.warning(f"AI admin reports unavailable: {exc}")

    try:
        admin_context['new_contacts'] = Contact.query.filter(Contact.status == 'new').count()
    except Exception as exc:
        logger.warning(f"AI admin contacts unavailable: {exc}")

    try:
        logs = AdminLog.query.order_by(AdminLog.timestamp.desc()).limit(MAX_CONTEXT_ITEMS).all()
        admin_context['recent_admin_logs'] = [
            {
                'action': log.action,
                'description': log.description,
                'timestamp': log.timestamp.isoformat() if log.timestamp else None,
            }
            for log in logs
        ]
    except Exception as exc:
        logger.warning(f"AI admin logs unavailable: {exc}")

    if include_admin_list:
        try:
            admins = (
                User.query
                .filter(User.role.in_(['admin', 'super_admin']), User.is_active.is_(True))
                .order_by(User.role.desc(), User.username.asc())
                .all()
            )
            admin_context['admin_users'] = [
                {
                    'id': admin.id,
                    'username': admin.username,
                    'email': admin.email,
                    'role': admin.role,
                    'full_name': admin.full_name,
                    'last_login': admin.last_login_date.isoformat() if admin.last_login_date else None,
                }
                for admin in admins
            ]
        except Exception as exc:
            logger.warning(f"AI admin user list unavailable: {exc}")

        try:
            admin_context['role_summary'] = {
                'users': User.query.filter(User.role == 'user').count(),
                'admins': User.query.filter(User.role == 'admin').count(),
                'super_admins': User.query.filter(User.role == 'super_admin').count(),
            }
        except Exception as exc:
            logger.warning(f"AI role summary unavailable: {exc}")

    return admin_context


def build_shared_analytics():
    analytics = {
        'total_users': None,
        'active_announcements': None,
        'published_activities': None,
        'forum_questions': None,
        'answered_forum_questions': None,
        'app_scope': 'safe_aggregate_only',
    }

    try:
        analytics['total_users'] = User.query.filter(User.is_active.is_(True)).count()
        analytics['active_announcements'] = Announcement.query.filter(Announcement.is_active.is_(True)).count()
        analytics['published_activities'] = Activity.query.filter(Activity.is_published.is_(True)).count()
        analytics['forum_questions'] = Question.query.filter(Question.is_deleted.is_(False)).count()
        analytics['answered_forum_questions'] = Question.query.filter(
            Question.is_deleted.is_(False),
            Question.is_answered.is_(True),
        ).count()
    except Exception as exc:
        logger.warning(f"AI shared analytics unavailable: {exc}")

    return analytics


def build_live_context(current_user=None, client_context=None):
    today = date.today()
    context = {
        'app_name': 'FIKIR',
        'generated_at': today.isoformat(),
        'announcements': [],
        'upcoming_activities': [],
        'forum_questions': [],
        'library_items': [],
        'dashboard': build_dashboard_content(),
        'client_context': client_context or {},
        'shared_analytics': build_shared_analytics(),
        'admin_panel': None,
        'user_summary': None,
    }

    try:
        announcements = (
            Announcement.query
            .filter(Announcement.is_active.is_(True))
            .order_by(Announcement.announcement_date.desc())
            .limit(MAX_CONTEXT_ITEMS)
            .all()
        )
        context['announcements'] = [
            {
                'id': announcement.id,
                'title': announcement.title,
                'priority': announcement.priority,
                'date': announcement.announcement_date.isoformat() if announcement.announcement_date else None,
            }
            for announcement in announcements
        ]
    except Exception as exc:
        logger.warning(f"AI live context announcements unavailable: {exc}")

    try:
        activities = (
            Activity.query
            .filter(Activity.is_published.is_(True), Activity.event_date >= today)
            .order_by(Activity.event_date.asc(), Activity.event_time.asc())
            .limit(MAX_CONTEXT_ITEMS)
            .all()
        )
        context['upcoming_activities'] = [
            {
                'id': activity.id,
                'title': activity.title,
                'category': activity.category,
                'date': activity.event_date.isoformat() if activity.event_date else None,
                'time': activity.event_time,
                'location': activity.location,
                'registered_count': activity.registered_count,
                'capacity': activity.capacity,
            }
            for activity in activities
        ]
    except Exception as exc:
        logger.warning(f"AI live context activities unavailable: {exc}")

    context['forum_questions'] = load_forum_snapshot()
    context['library_items'] = load_library_catalog_snapshot()

    if current_user:
        try:
            stats = UserStats.query.filter_by(user_id=current_user.id).first()
            context['user_summary'] = {
                'username': current_user.username,
                'first_name': current_user.first_name,
                'role': current_user.role,
                'is_verified': current_user.is_verified,
                'stats': stats.to_full_stats_dict() if stats else None,
            }
            if getattr(current_user, 'is_super_admin', False):
                context['admin_panel'] = build_admin_context(include_admin_list=True)
                context['super_admin_panel'] = context['admin_panel']
            elif getattr(current_user, 'is_admin', False):
                context['admin_panel'] = build_admin_context(include_admin_list=False)
        except Exception as exc:
            logger.warning(f"AI live context user summary unavailable: {exc}")

    return context


def extract_json_payload(text):
    cleaned = (text or '').replace('```json', '').replace('```', '').strip()
    start = cleaned.find('{')
    end = cleaned.rfind('}')
    if start == -1 or end == -1 or end < start:
        raise ValueError('No JSON object found in model response')
    return json.loads(cleaned[start:end + 1])


def should_skip_cache(user_message):
    message = normalize_lookup_text(user_message)
    live_data_terms = {
        'admin', 'yonetici', 'super admin', 'süper admin', 'super_admin',
        'kullanici', 'kullanıcı', 'istatistik', 'rapor', 'duyuru',
        'etkinlik', 'forum', 'iletisim', 'iletişim', 'log',
        'ben', 'benim', 'rolum', 'rolüm', 'yetkim', 'profilim'
    }
    query_terms = {
        'kac', 'kaç', 'tane', 'sayisi', 'sayısı', 'kim', 'adlari', 'adları',
        'listesi', 'var', 'miyim', 'miyim', 'misin', 'mısın', 'nedir', 'ne kadar',
        'son', 'en son', 'guncel', 'güncel', 'yaklasan', 'yaklaşan', 'neler'
    }
    return contains_any_term(message, live_data_terms) and contains_any_term(message, query_terms)


def build_json_response(message, source='live_context', confidence='high', action=None):
    return {
        "message": message,
        "action": action,
        "confidence": confidence,
        "source": source
    }


def safe_iso_date(value):
    if not value:
        return None
    try:
        return value.isoformat()
    except Exception:
        return str(value)


def format_date_for_humans(value):
    if not value:
        return None
    try:
        return value.strftime('%d.%m.%Y')
    except Exception:
        return str(value)


def validate_response_payload(data):
    if not isinstance(data, dict):
        raise ValueError('Model response is not a JSON object')

    message = sanitize_text(data.get('message'))
    if not message:
        raise ValueError('Model response missing message field')

    action = data.get('action')
    confidence = data.get('confidence')
    source = data.get('source')

    if confidence not in {'high', 'medium', 'low'}:
        confidence = 'medium'
    if source not in {'live_context', 'cached_knowledge', 'model_inference'}:
        source = 'model_inference'
    if action is not None:
        action = sanitize_text(action)

    return {
        'message': message[:1000],
        'action': action,
        'confidence': confidence,
        'source': source,
    }


def try_build_live_answer(user_message, current_user=None):
    message = normalize_lookup_text(user_message)

    if current_user and contains_any_term(message, ['ben admin miyim', 'ben yonetici miyim', 'rolum ne', 'rolüm ne', 'ben ne yetkiliyim']):
        if current_user.is_super_admin:
            return build_json_response("Evet, siz süper adminsiniz.")
        if current_user.is_admin:
            return build_json_response("Evet, siz adminsiniz.")
        return build_json_response("Hayır, admin yetkiniz görünmüyor.")

    if 'admin' in message and current_user and getattr(current_user, 'is_super_admin', False):
        asks_admin_count = contains_any_term(message, COUNT_TERMS)
        asks_admin_names = contains_any_term(message, NAME_TERMS)

        if asks_admin_count or asks_admin_names:
            admins = (
                User.query
                .filter(User.role.in_(['admin', 'super_admin']), User.is_active.is_(True))
                .order_by(User.role.desc(), User.username.asc())
                .all()
            )

            total_admins = len(admins)
            if asks_admin_names:
                admin_names = [user.full_name or user.username for user in admins]
                names_text = ', '.join(admin_names) if admin_names else 'aktif admin bulunmuyor'
                return build_json_response(f"Şu anda toplam {total_admins} aktif admin var. Adminler: {names_text}.")
            return build_json_response(f"Şu anda toplam {total_admins} aktif admin var.")

    if current_user and getattr(current_user, 'is_super_admin', False) and contains_any_term(message, ['backend', 'sistem', 'altyapi', 'altyapı', 'panel']) and contains_any_term(message, ['ozet', 'özet', 'detay', 'bilgi', 'durum', 'istatistik']):
        admin_context = build_admin_context(include_admin_list=True)
        stats = admin_context.get('statistics', {})
        role_summary = admin_context.get('role_summary') or {}
        admin_count = len(admin_context.get('admin_users') or [])
        return build_json_response(
            f"Super admin paneli için backend özeti: toplam kullanıcı {stats.get('total_users', 0)}, aktif duyuru {stats.get('active_announcements', 0)}, yayınlanmış etkinlik {stats.get('published_activities', 0)}, forum sorusu {stats.get('forum_questions', 0)}, bekleyen rapor {admin_context.get('pending_reports', 0)}, yeni iletişim {admin_context.get('new_contacts', 0)} ve {admin_count} aktif admin var. Rol dağılımı: kullanıcı {role_summary.get('users', 0)}, admin {role_summary.get('admins', 0)}, super admin {role_summary.get('super_admins', 0)}.",
        )

    if current_user and getattr(current_user, 'is_admin', False) and not getattr(current_user, 'is_super_admin', False) and contains_any_term(message, ['admin', 'adminler', 'yönetici', 'yonetici', 'panel']) and contains_any_term(message, ['liste', 'listesi', 'detay', 'isim', 'adlar', 'kaç', 'kac']):
        return build_json_response("Bu admin listeleme ve detayli backend bilgisi sadece super admin için erişilebilir.", confidence='medium')

    if 'kullanici' in message or 'kullanıcı' in message:
        if contains_any_term(message, COUNT_TERMS):
            total_users = User.query.filter(User.is_active.is_(True)).count()
            return build_json_response(f"Uygulamada şu anda toplam {total_users} aktif kullanıcı var.")

    if 'duyuru' in message and contains_any_term(message, COUNT_TERMS):
        total_announcements = Announcement.query.filter(Announcement.is_active.is_(True)).count()
        return build_json_response(f"Şu anda {total_announcements} aktif duyuru var.")

    if 'duyuru' in message and contains_any_term(message, LATEST_TERMS + LIST_TERMS):
        announcement = (
            Announcement.query
            .filter(Announcement.is_active.is_(True))
            .order_by(Announcement.announcement_date.desc(), Announcement.id.desc())
            .first()
        )
        if not announcement:
            return build_json_response("Şu anda aktif duyuru görünmüyor.")
        announcement_date = format_date_for_humans(announcement.announcement_date)
        return build_json_response(
            f"En güncel duyuru '{announcement.title}'." + (f" Tarihi {announcement_date}." if announcement_date else "")
        )

    if 'etkinlik' in message and contains_any_term(message, COUNT_TERMS):
        total_activities = Activity.query.filter(Activity.is_published.is_(True)).count()
        return build_json_response(f"Şu anda {total_activities} yayınlanmış etkinlik var.")

    if 'etkinlik' in message and contains_any_term(message, UPCOMING_TERMS + LATEST_TERMS + LIST_TERMS):
        activities = (
            Activity.query
            .filter(Activity.is_published.is_(True), Activity.event_date >= date.today())
            .order_by(Activity.event_date.asc(), Activity.event_time.asc())
            .limit(3)
            .all()
        )
        if not activities:
            return build_json_response("Yaklaşan yayınlanmış etkinlik görünmüyor.")
        summary = []
        for activity in activities:
            event_date = format_date_for_humans(activity.event_date) or 'tarih belirsiz'
            event_time = activity.event_time or 'saat belirsiz'
            summary.append(f"{activity.title} ({event_date} {event_time})")
        return build_json_response(f"Yaklaşan etkinlikler: {'; '.join(summary)}.")

    if 'forum' in message and contains_any_term(message, COUNT_TERMS):
        total_questions = Question.query.filter(Question.is_deleted.is_(False)).count()
        return build_json_response(f"Forumda şu anda toplam {total_questions} soru var.")

    if 'forum' in message and contains_any_term(message, LATEST_TERMS + LIST_TERMS):
        questions = (
            Question.query
            .filter(Question.is_deleted.is_(False))
            .order_by(Question.is_pinned.desc(), Question.created_at.desc())
            .limit(3)
            .all()
        )
        if not questions:
            return build_json_response("Forumda şu anda görünür soru yok.")
        titles = '; '.join(question.title for question in questions)
        return build_json_response(f"Forumdaki öne çıkan son sorular: {titles}.")

    if contains_any_term(message, ['rapor']) and current_user and getattr(current_user, 'is_admin', False) and contains_any_term(message, COUNT_TERMS):
        total_reports = Report.query.count()
        return build_json_response(f"Şu anda toplam {total_reports} rapor var.")

    if contains_any_term(message, ['iletisim', 'iletişim', 'mesaj']) and current_user and getattr(current_user, 'is_admin', False) and contains_any_term(message, COUNT_TERMS):
        total_contacts = Contact.query.count()
        return build_json_response(f"Şu anda toplam {total_contacts} iletişim kaydı var.")

    if current_user and getattr(current_user, 'is_admin', False) and contains_any_term(message, ['admin panel', 'panel']) and contains_any_term(message, ['ozet', 'özet', 'durum', 'istatistik']):
        total_users = User.query.filter(User.is_active.is_(True)).count()
        total_announcements = Announcement.query.filter(Announcement.is_active.is_(True)).count()
        total_activities = Activity.query.filter(Activity.is_published.is_(True)).count()
        total_reports = Report.query.count()
        return build_json_response(
            f"Admin panel özeti: {total_users} aktif kullanıcı, {total_announcements} aktif duyuru, "
            f"{total_activities} yayınlanmış etkinlik ve {total_reports} rapor var."
        )

    if current_user and contains_any_term(message, ['ben kimim', 'profilim', 'kullanici adim', 'kullanıcı adım', 'adim ne', 'adım ne']):
        name = current_user.full_name or current_user.username
        verified_text = 'Doğrulanmış durumdasınız.' if current_user.is_verified else 'Hesabınız doğrulanmış görünmüyor.'
        return build_json_response(f"Uygulamada {name} olarak giriş yapmışsınız. Kullanıcı rolünüz {current_user.role}. {verified_text}")

    return None


def learn_from_response(cache, user_message, response_data):
    if should_skip_cache(user_message) or response_data.get('source') == 'live_context':
        return

    cache[user_message] = response_data

    for word in user_message.split():
        normalized = ''.join(ch for ch in word.lower() if ch.isalnum())
        if len(normalized) >= 5 and normalized not in cache and not should_skip_cache(normalized):
            cache[normalized] = response_data


def build_prompt(user_message, current_user=None, conversation=None, client_context=None):
    live_context = build_live_context(current_user, client_context=client_context)
    history = normalize_history(conversation)
    app_structure = get_app_structure_summary()
    return (
        f"{SYSTEM_PROMPT}\n\n"
        f"DINAMIK UYGULAMA YAPISI VE AKTIF OZELLIKLER:\n{app_structure}\n\n"
        f"CANLI UYGULAMA BAGLAMI:\n{json.dumps(live_context, ensure_ascii=False, default=str, indent=2)}\n\n"
        f"SON KONUSMA GECMISI:\n{json.dumps(history, ensure_ascii=False, indent=2)}\n\n"
        f"KULLANICI SORUSU: {user_message}\n"
    )

def call_openrouter(prompt):
    import requests
    keys = []
    
    # 1. Sıralı olarak OPENROUTER_KEY_1, OPENROUTER_KEY_2... kontrol et
    for i in range(1, 10):
        key = os.getenv(f"OPENROUTER_KEY_{i}") or os.getenv(f"OPENROUTER_API_KEYS_{i}") or os.getenv(f"OPENROUTER_API_KEY_{i}")
        if key:
            keys.append(key.strip())
            
    # 2. Virgülle ayrılmış genel listeyi kontrol et
    keys_str = os.getenv("OPENROUTER_API_KEYS", "")
    for k in keys_str.split(","):
        k_clean = k.strip()
        if k_clean and k_clean not in keys:
            keys.append(k_clean)
            
    # 3. Tekil eski anahtarları kontrol et
    single_key = os.getenv("REACT_APP_OPENROUTER_KEY", "") or os.getenv("OPENROUTER_API_KEY", "")
    if single_key and single_key.strip() not in keys:
        keys.append(single_key.strip())
        
    if not keys:
        logger.warning("No OpenRouter API keys found for fallback.")
        return None

    model_name = os.getenv("OPENROUTER_MODEL", "google/gemini-2.5-flash-lite")
    
    for api_key in keys:
        try:
            logger.info(f"Trying OpenRouter key starting with {api_key[:8]}...")
            headers = {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "HTTP-Referer": "https://fikirogrencitoplulugu.org.tr",
                "X-Title": "Fikr Assistant",
            }
            payload = {
                "model": model_name,
                "messages": [
                    {"role": "user", "content": prompt}
                ],
                "max_tokens": 1500,
            }
            if any(m in model_name for m in ["gemini", "gpt", "llama-3.1"]):
                payload["response_format"] = { "type": "json_object" }

            response = requests.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers=headers,
                json=payload,
                timeout=20
            )
            
            if response.status_code == 200:
                res_data = response.json()
                content = res_data['choices'][0]['message']['content']
                logger.info("Successfully fetched response from OpenRouter.")
                return content
            elif response.status_code == 402 or "credits" in response.text:
                logger.warning(f"Credit/Payment limit reached for {model_name}. Retrying with openrouter/free...")
                payload["model"] = "openrouter/free"
                payload.pop("response_format", None)
                retry_response = requests.post(
                    "https://openrouter.ai/api/v1/chat/completions",
                    headers=headers,
                    json=payload,
                    timeout=20
                )
                if retry_response.status_code == 200:
                    res_data = retry_response.json()
                    content = res_data['choices'][0]['message']['content']
                    logger.info("Successfully fetched fallback response from OpenRouter (free).")
                    return content
                else:
                    logger.warning(f"OpenRouter free fallback failed (status {retry_response.status_code}): {retry_response.text}")
            else:
                logger.warning(f"OpenRouter key failed (status {response.status_code}): {response.text}")
        except Exception as e:
            logger.error(f"Error invoking OpenRouter with key: {e}")
            
    return None

def get_ai_response(user_message, current_user=None, conversation=None, client_context=None):
    user_message = sanitize_text(user_message) or ''
    normalized_message = user_message.lower().strip()
    cache = load_cache()

    live_answer = try_build_live_answer(normalized_message, current_user=current_user)
    if live_answer:
        return live_answer

    skip_cache = should_skip_cache(normalized_message)

    if not skip_cache and normalized_message in cache:
        logger.info(f"Cache hit for full message: {normalized_message}")
        return validate_response_payload(cache[normalized_message])

    gemini_available = True
    if not model or not check_and_increment_usage():
        logger.warning("Gemini model not configured or Daily AI request limit reached.")
        gemini_available = False

    prompt = build_prompt(normalized_message, current_user=current_user, conversation=conversation, client_context=client_context)

    if gemini_available:
        try:
            response = model.generate_content(prompt)
            data = validate_response_payload(extract_json_payload(response.text))
            learn_from_response(cache, normalized_message, data)
            save_cache(cache)
            return data
        except Exception as e:
            logger.error(f"Gemini API error, falling back to OpenRouter: {e}")

    logger.info("Calling OpenRouter fallback service...")
    openrouter_response = call_openrouter(prompt)
    if openrouter_response:
        try:
            data = validate_response_payload(extract_json_payload(openrouter_response))
            learn_from_response(cache, normalized_message, data)
            save_cache(cache)
            return data
        except Exception as e:
            logger.error(f"Failed to parse/validate OpenRouter response: {e}. Raw content: {openrouter_response}")

    return {
        "message": "Şu an net bir cevap üretemedim, ancak uygulama içinde ilgili bölümü bulmanıza yardımcı olabilirim. Lütfen soruyu biraz daha açık yazar misiniz?",
        "action": None,
        "confidence": "low",
        "source": "model_inference"
    }


SPIRITUAL_ANALYSIS_PROMPT = """Sen derin bir Islami bilgiye sahip, hikmetli ve nazik bir manevi danismansin.
Kullanicinin uygulama uzerindeki dini aktivitelerini analiz ederek ona kisisel bir Manevi Tekamul Raporu sunacaksin.

Uslubun tesvik edici, umut verici ve Islami edebe uygun olmali.
Analiz sonunda mutlaka su ibareyi ekle:
Bu analiz yapay zeka tarafindan olusturulmustur ve manevi bir rehberlik tavsiyesi niteligi tasir.

Analiz Edilecek Veriler:
{stats_json}
"""


def get_spiritual_analysis(stats_json):
    stats_str = json.dumps(stats_json, indent=2, ensure_ascii=False, default=str)
    prompt = SPIRITUAL_ANALYSIS_PROMPT.format(stats_json=stats_str)

    if model:
        try:
            response = model.generate_content(prompt)
            return response.text
        except Exception as e:
            logger.error(f"Gemini error in spiritual analysis, trying OpenRouter: {e}")

    logger.info("Calling OpenRouter fallback for spiritual analysis...")
    openrouter_response = call_openrouter(prompt)
    if openrouter_response:
        return openrouter_response

    return "Analiz oluşturulurken bir hata oluştu. Lütfen daha sonra tekrar deneyin."
