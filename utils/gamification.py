import logging
from datetime import datetime, timedelta
from backend.utils.notifier import create_notification, notify_rate_limit_change

logger = logging.getLogger(__name__)

def award_quran_points(user, points, db):
    """
    Kullanıcıya Quran API puanı ekler ve periyodik resetleri kontrol eder.
    Ayrıca toplam, günlük, haftalık ve aylık puanları günceller.
    """
    if not user:
        return
    
    try:
        now = datetime.utcnow()
        
        # 1. PERİYODİK RESET KONTROLLERİ
        
        # Günlük reset (Güne göre)
        if not user.last_quran_daily_reset or user.last_quran_daily_reset.date() < now.date():
            user.quran_points_daily = 0
            user.last_quran_daily_reset = now
            
        # Haftalık reset (Pazartesiye göre)
        if not user.last_quran_weekly_reset:
            user.last_quran_weekly_reset = now
            user.quran_points_weekly = 0
        else:
            last_monday = (user.last_quran_weekly_reset - timedelta(days=user.last_quran_weekly_reset.weekday())).date()
            current_monday = (now - timedelta(days=now.weekday())).date()
            if last_monday < current_monday:
                user.quran_points_weekly = 0
                user.last_quran_weekly_reset = now
            
        # Aylık reset (Aya göre)
        if not user.last_quran_monthly_reset or \
           user.last_quran_monthly_reset.year < now.year or \
           user.last_quran_monthly_reset.month < now.month:
            user.quran_points_monthly = 0
            user.last_quran_monthly_reset = now
            
        # 2. PUANLARI EKLE
        user.quran_points = (user.quran_points or 0) + points
        user.quran_points_daily = (user.quran_points_daily or 0) + points
        user.quran_points_weekly = (user.quran_points_weekly or 0) + points
        user.quran_points_monthly = (user.quran_points_monthly or 0) + points
        
        # 3. LIMIT ARTIŞI KONTROLÜ
        old_points = user.quran_points - points
        
        # Eşik değerleri
        thresholds = [
            (1000, "Kaşif (Explorer)", 250, 2500),
            (5000, "Alim (Scholar)", 1000, 5000),
            (10000, "Üstat (Master)", 0, 0) # 0 = Sınırsız
        ]
        
        for threshold, name, min_limit, hour_limit in thresholds:
            if old_points < threshold <= user.quran_points:
                notify_rate_limit_change(user, min_limit, hour_limit, f"yeni seviye: {name}")
                break

        logger.info(f"🏆 [POINTS] {points} points awarded to {user.username}. Total: {user.quran_points}")
        return True
    except Exception as e:
        logger.error(f"❌ [GAMIFICATION ERROR] Error awarding points: {e}")
        return False

def award_badge(user, criteria, db):
    """
    Kullanıcıya rozet kazandırır.
    """
    from backend.models.user import Badge, UserBadge
    
    try:
        badge = Badge.query.filter_by(criteria=criteria).first()
        if not badge:
            logger.warning(f"⚠️ [BADGE] Badge criteria not found: {criteria}")
            return False
            
        # Zaten kazanılmış mı?
        existing = UserBadge.query.filter_by(user_id=user.id, badge_id=badge.id).first()
        if existing:
            return False
            
        user_badge = UserBadge(user_id=user.id, badge_id=badge.id)
        db.session.add(user_badge)
        
        # 1. Bildirim oluştur
        create_notification(
            user_id=user.id,
            title="🎖️ Yeni Rozet Kazandınız!",
            message=f"Tebrikler! '{badge.name}' rozetini kazandınız. {badge.points} puan hesabınıza eklendi.",
            type='badge',
            data={'badge_id': badge.id, 'badge_name': badge.name}
        )
        
        # Rozet kazanınca ekstra puan (Rozet tanımındaki puanı kullan)
        award_quran_points(user, badge.points or 50, db)
        
        logger.info(f"🎖️ [BADGE] Badge '{badge.name}' awarded to {user.username}")
        return True
    except Exception as e:
        logger.error(f"❌ [GAMIFICATION ERROR] Error awarding badge: {e}")
        return False

def seed_quran_badges(db):
    """
    Quran API portalı için gerekli rozetleri veritabanına ekler.
    """
    from backend.models.user import Badge
    
    quran_badges = [
        # (criteria, name, icon, desc, points, category)
        ('welcome', 'İlk Adım', '👋', 'FİKİR Quran API portalına ilk kez katıldınız.', 50, 'standard'),
        ('early_bird', 'Erkenci Kuş', '🌅', 'Sisteme kayıt olan ilk 100 kullanıcıdan birisiniz.', 50, 'standard'),
        ('first_request', 'İlk İstek', '🚀', 'Başarıyla ilk API isteğinizi gerçekleştirdiniz.', 50, 'standard'),
        ('daily_explorer', 'Günlük Kaşif', '🔍', 'Bir günde 50 başarılı API isteği yaptınız.', 50, 'standard'),
        ('weekly_scholar', 'Haftalık Alim', '📚', 'Bir haftada 500 başarılı API isteği yaptınız.', 50, 'standard'),
        ('monthly_master', 'Aylık Üstat', '🧙', 'Bir ayda 2000 başarılı API isteği yaptınız.', 50, 'standard'),
        ('bug_hunter', 'Hata Avcısı', '🐛', 'Onaylanmış bir hata raporu ile sisteme katkıda bulundunuz.', 50, 'standard'),
        ('community_helper', 'Topluluk Destekçisi', '🤝', 'Destek talebiniz onaylandı ve sisteme yardımcı oldunuz.', 50, 'standard'),
        ('data_wizard', 'Veri Sihirbazı', '🪄', '10 farklı dilde Kuran verisine eriştiniz.', 50, 'standard'),
        ('night_owl', 'Gece Kuşu', '🦉', 'Gece yarısından sonra başarılı çalışmalar yaptınız.', 50, 'standard'),
        ('performance_king', 'Performans Kralı', '⚡', 'API istekleriniz ortalama 100ms altında tamamlandı.', 50, 'standard'),
        ('loyal_user', 'Sadık Kullanıcı', '💎', '7 gün boyunca her gün sisteme giriş yaptınız.', 50, 'standard'),
        ('steady_learner', 'İstikrarlı Öğrenci', '🐢', '30 gün boyunca her gün en az bir başarılı istek yaptınız.', 50, 'standard'),
        ('pro_developer', 'Pro Geliştirici', '💻', 'Kendi API anahtarınızı başarıyla oluşturdunuz.', 50, 'standard'),
        ('quran_enthusiast', 'Kuran Sevdalısı', '📖', 'Toplamda 10.000 Quran API puanına ulaştınız.', 50, 'standard'),
        
        # --- ORTA DERECE ROZETLER (10 Adet) ---
        ('consistency_king', 'İstikrar Kralı', '🦁', '30 gün boyunca her gün portalı ziyaret ettiniz.', 500, 'medium'),
        ('polyglot_dev', 'Çok Dilli Geliştirici', '🌍', 'Bir günde 5 farklı dilde API verisi kullandınız.', 500, 'medium'),
        ('optimized_dev', 'Optimizasyon Uzmanı', '🏎️', '100 isteğinizin ortalama süresi 80ms altında kaldı.', 500, 'medium'),
        ('active_contributor', 'Aktif Katılımcı', '🏗️', '3 adet onaylanmış hata raporu sundunuz.', 500, 'medium'),
        ('night_watcher', 'Gece Bekçisi', '🌑', 'Gece 00:00 - 05:00 arası 500 başarılı istek yaptınız.', 500, 'medium'),
        ('data_harvester', 'Veri Hasatçısı', '🌾', 'Toplamda 10.000 başarılı API isteğine ulaştınız.', 500, 'medium'),
        ('social_scholar', 'Sosyal Alim', '📢', 'API üzerinden 10 kez ayet paylaşımı gerçekleştirdiniz.', 500, 'medium'),
        ('weekend_warrior', 'Hafta Sonu Savaşçısı', '⚔️', 'Cumartesi ve Pazar günleri toplam 200 istek yaptınız.', 500, 'medium'),
        ('reliable_client', 'Güvenilir İstemci', '🛡️', '1000 istek boyunca hiç hata (4xx/5xx) almadınız.', 500, 'medium'),
        ('feature_tester', 'Özellik Testçisi', '🧪', '3 farklı beta özelliğini başarıyla test ettiniz.', 500, 'medium'),

        # --- EFSANEVİ / ÇOK ZOR ROZETLER (10 Adet) ---
        ('quran_master', 'Kuran Üstadı', '👑', '1.000.000 toplam puana ulaşan efsanevi kullanıcı.', 2000, 'legendary'),
        ('infinite_streak', 'Sonsuz Seri', '♾️', 'Tam 365 gün boyunca kesintisiz giriş yaptınız.', 2000, 'legendary'),
        ('the_librarian', 'Kütüphaneci', '🏛️', 'Tüm Sure ve Ayetlere en az bir kez erişim sağladınız.', 2000, 'legendary'),
        ('server_partner', 'Sunucu Ortağı', '🤝', 'Toplamda 1.000.000 başarılı API isteğine ulaştınız.', 2000, 'legendary'),
        ('elite_contributor', 'Seçkin Katılımcı', '🏅', '10 onaylı hata raporu ve 5 özellik önerisi sundunuz.', 2000, 'legendary'),
        ('global_explorer', 'Küresel Gezgin', '✈️', '10 farklı bölgeden API isteği gerçekleştirdiniz.', 2000, 'legendary'),
        ('speed_demon', 'Hız İblisi', '👺', '1 dakikada limitlere takılmadan 5000 istek yaptınız.', 2000, 'legendary'),
        ('digital_hafiz', 'Dijital Hafız', '💾', 'Tek oturumda tüm Kuran metnini başarıyla indirdiniz.', 2000, 'legendary'),
        ('old_guard', 'Eski Muhafız', '🎖️', '1 yıldan uzun süredir aktif olan efsanevi hesap.', 2000, 'legendary'),
        ('legendary_dev', 'Efsanevi Geliştirici', '🦄', '5 farklı API anahtarıyla 50.000\'den fazla istek yaptınız.', 2000, 'legendary')
    ]
    
    added_count = 0
    updated_count = 0
    for criteria, name, icon, desc, points, category in quran_badges:
        existing = Badge.query.filter_by(criteria=criteria).first()
        if not existing:
            new_badge = Badge(
                criteria=criteria,
                name=name,
                icon=icon,
                description=desc,
                points=points,
                category=category
            )
            db.session.add(new_badge)
            added_count += 1
        else:
            # Mevcut rozetleri güncelle (puan ve kategori için)
            existing.points = points
            existing.category = category
            existing.name = name
            existing.icon = icon
            existing.description = desc
            updated_count += 1
            
    if added_count > 0 or updated_count > 0:
        db.session.commit()
        if added_count > 0:
            logger.info(f"✅ [SEED] {added_count} new Quran badges added.")
        if updated_count > 0:
            logger.info(f"✅ [SEED] {updated_count} existing badges updated with points/category.")
    return added_count + updated_count
