# -*- coding: utf-8 -*-
"""
Statistics Routes - Kullanıcı istatistikleri ve aktivite takibi
Optimizasyon: Tek seferde tüm verileri getir, cache-friendly yapı
"""
from flask import Blueprint, request, jsonify, send_file
import io
import logging
from backend.extensions import db
from backend.models.user import User, UserStats, UserActivityLog, UserPrayerDaily, UserQada, UserQadaDaily, ApiRequestLog
from backend.models.question import Question, QuestionComment
from backend.utils.decorators import token_required
from datetime import datetime, timedelta, date
import re
from sqlalchemy import func, text
from backend.services.ai_chat_service import get_spiritual_analysis
from backend.services.email_service import send_email_via_smtp

logger = logging.getLogger(__name__)
statistics_bp = Blueprint('statistics_bp', __name__, url_prefix='/api')


def ensure_user_stats(user_id):
    """UserStats kaydını al veya oluştur"""
    stats = UserStats.query.filter_by(user_id=user_id).first()
    if not stats:
        stats = UserStats(user_id=user_id)
        db.session.add(stats)
        db.session.flush()
    return stats


def get_or_create_activity_log(user_id, date=None):
    """Günlük aktivite kaydını al veya oluştur"""
    if date is None:
        date = datetime.utcnow().date()
    
    log = UserActivityLog.query.filter_by(user_id=user_id, date=date).first()
    if not log:
        log = UserActivityLog(user_id=user_id, date=date)
        db.session.add(log)
        db.session.flush()
    return log


def _build_api_usage_stats(user_id):
    """API kullanım istatistik özetini döndür."""
    now = datetime.utcnow()
    one_minute_ago = now - timedelta(minutes=1)
    one_hour_ago = now - timedelta(hours=1)

    minute_limit = 100
    hour_limit = 1000

    requests_last_minute = ApiRequestLog.query.filter(
        ApiRequestLog.user_id == user_id,
        ApiRequestLog.created_at >= one_minute_ago
    ).count()

    requests_last_hour = ApiRequestLog.query.filter(
        ApiRequestLog.user_id == user_id,
        ApiRequestLog.created_at >= one_hour_ago
    ).count()

    total_requests = ApiRequestLog.query.filter_by(user_id=user_id).count()
    last_request = ApiRequestLog.query.filter_by(user_id=user_id).order_by(
        ApiRequestLog.created_at.desc()
    ).first()

    return {
        'requests_per_minute': {
            'current': requests_last_minute,
            'limit': minute_limit,
            'percentage': min(round((requests_last_minute / minute_limit) * 100), 100)
        },
        'requests_per_hour': {
            'current': requests_last_hour,
            'limit': hour_limit,
            'percentage': min(round((requests_last_hour / hour_limit) * 100), 100)
        },
        'total_requests': total_requests,
        'last_request_at': last_request.created_at.isoformat() if last_request else None
    }


def ensure_quiz_stats_table():
    """Quiz aggregate tablosunu (yoksa) oluştur."""
    try:
        db.session.execute(text("""
            CREATE TABLE IF NOT EXISTS user_quiz_stats (
                user_id INTEGER PRIMARY KEY,
                total_quizzes INTEGER NOT NULL DEFAULT 0,
                total_correct INTEGER NOT NULL DEFAULT 0,
                total_wrong INTEGER NOT NULL DEFAULT 0,
                total_points INTEGER NOT NULL DEFAULT 0,
                daily_quizzes INTEGER NOT NULL DEFAULT 0,
                daily_correct INTEGER NOT NULL DEFAULT 0,
                daily_wrong INTEGER NOT NULL DEFAULT 0,
                daily_points INTEGER NOT NULL DEFAULT 0,
                last_daily_reset DATE,
                updated_at TIMESTAMP
            )
        """))
        db.session.commit()
    except Exception:
        db.session.rollback()


def get_or_create_quiz_stats(user_id):
    """Kullanıcı quiz özetini al, yoksa oluştur; günlük sayaç resetini uygula."""
    ensure_quiz_stats_table()

    now = datetime.utcnow()
    today = now.date().isoformat()

    row = db.session.execute(
        text("""
            SELECT user_id, total_quizzes, total_correct, total_wrong, total_points,
                   daily_quizzes, daily_correct, daily_wrong, daily_points, last_daily_reset
            FROM user_quiz_stats
            WHERE user_id = :user_id
        """),
        {"user_id": user_id}
    ).mappings().first()

    if not row:
        db.session.execute(
            text("""
                INSERT INTO user_quiz_stats (
                    user_id, total_quizzes, total_correct, total_wrong, total_points,
                    daily_quizzes, daily_correct, daily_wrong, daily_points,
                    last_daily_reset, updated_at
                ) VALUES (
                    :user_id, 0, 0, 0, 0,
                    0, 0, 0, 0,
                    :today, :updated_at
                )
            """),
            {"user_id": user_id, "today": today, "updated_at": now}
        )
    else:
        last_reset = row.get('last_daily_reset')
        last_reset_str = str(last_reset)[:10] if last_reset else None
        if last_reset_str != today:
            db.session.execute(
                text("""
                    UPDATE user_quiz_stats
                    SET daily_quizzes = 0,
                        daily_correct = 0,
                        daily_wrong = 0,
                        daily_points = 0,
                        last_daily_reset = :today,
                        updated_at = :updated_at
                    WHERE user_id = :user_id
                """),
                {"user_id": user_id, "today": today, "updated_at": now}
            )

    return db.session.execute(
        text("""
            SELECT user_id, total_quizzes, total_correct, total_wrong, total_points,
                   daily_quizzes, daily_correct, daily_wrong, daily_points, last_daily_reset
            FROM user_quiz_stats
            WHERE user_id = :user_id
        """),
        {"user_id": user_id}
    ).mappings().first()


def _get_unified_prayer_details(user_id, stats):
    """Namaz ve kaza detaylarını birleştir (Helper)"""
    try:
        # Son 30 günün verilerini al (get_prayer_stats logic)
        thirty_days_ago = (datetime.utcnow() - timedelta(days=30)).date().isoformat()
        today = datetime.utcnow().date().isoformat()
        
        records = UserPrayerDaily.query.filter(
            UserPrayerDaily.user_id == user_id,
            UserPrayerDaily.date >= thirty_days_ago,
            UserPrayerDaily.date <= today
        ).all()
        
        total_prayers = 0
        total_qada = 0
        prayers_by_type = {}
        qada_by_type = {}
        
        for record in records:
            prayers_data = record.prayers or {}
            qada_data = record.qada_prayers or {}
            
            for prayer_key, p_data in prayers_data.items():
                if isinstance(p_data, dict) and p_data.get('fard', 0) > 0:
                    total_prayers += 1
                    prayers_by_type[prayer_key] = prayers_by_type.get(prayer_key, 0) + 1
            
            for prayer_key, count in qada_data.items():
                total_qada += count
                qada_by_type[prayer_key] = qada_by_type.get(prayer_key, 0) + count
        
        # Kaza konfigürasyonunu al
        qada_config = UserQada.query.filter_by(user_id=user_id).first()
        qada_daily_records = UserQadaDaily.query.filter_by(user_id=user_id).all()
        total_qada_completed_all_time = sum(r.total_rakats_today or 0 for r in qada_daily_records)

        # Eğer UserPrayerDaily'de kaza verisi yoksa ama UserQadaDaily'de varsa onu kullan
        if not qada_by_type and qada_daily_records:
            qada_by_type = {
                'Fajr': sum(r.fajr_rakats or 0 for r in qada_daily_records),
                'Dhuhr': sum(r.dhuhr_rakats or 0 for r in qada_daily_records),
                'Asr': sum(r.asr_rakats or 0 for r in qada_daily_records),
                'Maghrib': sum(r.maghrib_rakats or 0 for r in qada_daily_records),
                'Isha': sum(r.isha_rakats or 0 for r in qada_daily_records)
            }

        return {
            'totalPrayers': total_prayers or stats.prayers_tracked or 0,
            'prayersOnTime': stats.prayers_on_time or 0,
            'totalQadaRakats': qada_config.total_rakats_needed if qada_config else 0,
            'qadaCompleted': total_qada_completed_all_time or stats.qada_prayers_completed or 0,
            'qadaByType': qada_by_type,
            'prayersByType': prayers_by_type,
            'hasQadaConfig': qada_config is not None
        }
    except Exception as e:
        logger.error(f"Error in _get_unified_prayer_details: {e}")
        return {}


@statistics_bp.route('/user/statistics', methods=['GET'])
@token_required
def get_user_statistics(current_user):
    """
    Kullanıcının tüm istatistiklerini getir
    Optimizasyon: Tek endpoint'te tüm veriler
    Returns: {
        summary: {...},      // Özet istatistikler
        app_usage: {...},    // Uygulama kullanımı
        tasbih: {...},       // Tespih istatistikleri
        quran: {...},        // Kuran istatistikleri
        activities: {...},   // Aktivite istatistikleri
        streak: {...},       // Seri bilgileri
        chart_data: [...]    // Son 30 gün grafik verisi
    }
    """
    try:
        user_id = current_user.id
        user = current_user
        if not user:
            return jsonify({'message': 'Kullanıcı bulunamadı'}), 404
        
        # UserStats'ı al ve günlük/aylık sıfırlamaları yap
        stats = ensure_user_stats(user_id)
        stats.reset_daily_stats_if_needed()
        stats.reset_monthly_stats_if_needed()
        
        # Liderlik tablosundaki güncel puanları hesapla ve stats.total_points'e yaz
        try:
            from backend.routes.leaderboard import calculate_user_points
            entry, _ = calculate_user_points(user)
            if entry:
                stats.total_points = entry.total_points or 0
        except Exception as pe:
            logger.error(f"Error updating stats total points from leaderboard: {pe}")
            
        db.session.commit()
        
        # Detaylı istatistikleri al
        full_stats = stats.to_full_stats_dict()
        
        # Son 30 günlük grafik verisi
        thirty_days_ago = datetime.utcnow().date() - timedelta(days=30)
        activity_logs = UserActivityLog.query.filter(
            UserActivityLog.user_id == user_id,
            UserActivityLog.date >= thirty_days_ago
        ).order_by(UserActivityLog.date.asc()).all()
        
        chart_data = [log.to_dict() for log in activity_logs]
        
        # Son 7 günün ortalamaları
        seven_days_ago = datetime.utcnow().date() - timedelta(days=7)
        weekly_logs = [log for log in activity_logs if log.date >= seven_days_ago]
        
        if weekly_logs:
            weekly_avg = {
                'avg_time_minutes': sum(log.time_spent or 0 for log in weekly_logs) // (60 * len(weekly_logs)),
                'avg_tasbih': sum(log.tasbih_count or 0 for log in weekly_logs) // len(weekly_logs),
                'avg_quran': sum(log.quran_reads or 0 for log in weekly_logs) // len(weekly_logs),
            }
        else:
            weekly_avg = {'avg_time_minutes': 0, 'avg_tasbih': 0, 'avg_quran': 0}
        
        # Quiz istatistikleri (ayrı tabloda tutulur)
        quiz_stats = get_or_create_quiz_stats(user_id)
        db.session.commit()

        # Kitap istatistikleri (UserBook'tan)
        from backend.models.user import UserBook
        total_books_read = UserBook.query.filter_by(user_id=user_id, status='completed').count()

        # Özet istatistikler
        summary = {
            'total_points': stats.total_points or 0,
            'current_streak': stats.current_streak or 0,
            'longest_streak': stats.longest_streak or 0,
            'total_activities': (stats.activities_joined or 0) + (stats.activities_created or 0),
            'total_books_read': total_books_read,
            'member_since_days': (datetime.utcnow().date() - user.join_date.date()).days if user.join_date else 0,
            'ai_analysis_remaining': max(0, 2 - (stats.daily_ai_analysis_count or 0))
        }
        
        return jsonify({
            'summary': {
                'totalPoints': summary['total_points'],
                'currentStreak': summary['current_streak'],
                'longestStreak': summary['longest_streak'],
                'totalActivities': summary['total_activities'],
                'totalBooksRead': summary['total_books_read'],
                'memberSinceDays': summary['member_since_days'],
                'aiAnalysisRemaining': summary['ai_analysis_remaining']
            },
            'appUsage': {
                'totalOpens': full_stats['app_usage']['total_opens'],
                'dailyOpens': full_stats['app_usage']['daily_opens'],
                'monthlyOpens': full_stats['app_usage']['monthly_opens'],
                'totalTimeMinutes': full_stats['app_usage']['total_time_minutes'],
                'dailyTimeMinutes': full_stats['app_usage']['daily_time_minutes'],
                'monthlyTimeMinutes': full_stats['app_usage']['monthly_time_minutes']
            },
            'tasbih': {
                'totalCount': full_stats['tasbih']['total_count'],
                'dailyCount': full_stats['tasbih']['daily_count'],
                'monthlyCount': full_stats['tasbih']['monthly_count'],
                'sessions': full_stats['tasbih']['sessions'],
                'timeSpentMinutes': full_stats['tasbih']['time_spent_minutes']
            },
            'quran': {
                'totalReads': full_stats['quran']['total_reads'],
                'dailyReads': full_stats['quran']['daily_reads'],
                'monthlyReads': full_stats['quran']['monthly_reads'],
                'timeSpentMinutes': full_stats['quran']['time_spent_minutes'],
                'pagesRead': full_stats['quran']['pages_read'],
                'surahsRead': full_stats['quran']['surahs_read']
            },
            'dua': {
                'totalReads': full_stats['dua']['total_reads'],
                'dailyReads': full_stats['dua']['daily_reads'],
                'monthlyReads': full_stats['dua']['monthly_reads']
            },
            'quiz': {
                'totalQuizzes': int(quiz_stats['total_quizzes'] or 0),
                'totalCorrect': int(quiz_stats['total_correct'] or 0),
                'totalWrong': int(quiz_stats['total_wrong'] or 0),
                'totalPoints': int(quiz_stats['total_points'] or 0),
                'dailyQuizzes': int(quiz_stats['daily_quizzes'] or 0),
                'dailyCorrect': int(quiz_stats['daily_correct'] or 0),
                'dailyWrong': int(quiz_stats['daily_wrong'] or 0),
                'dailyPoints': int(quiz_stats['daily_points'] or 0),
                'accuracy': (
                    round(
                        (int(quiz_stats['total_correct'] or 0) /
                         max(1, int((quiz_stats['total_correct'] or 0) + (quiz_stats['total_wrong'] or 0)))) * 100,
                        1
                    )
                )
            },
            'prayers': {
                'tracked': full_stats['prayers']['tracked'],
                'onTime': full_stats['prayers']['on_time']
            },
            'activities': {
                'joined': stats.activities_joined or 0,
                'created': stats.activities_created or 0,
                'hatimCompleted': stats.hatim_completed or 0,
                'pagesRead': stats.pages_read or 0,
                'qadaCompleted': stats.qada_prayers_completed or 0
            },
            'prayerDetails': _get_unified_prayer_details(user_id, stats),
            'forum': {
                'totalQuestions': Question.query.filter_by(user_id=user_id, is_deleted=False).count(),
                'totalComments': QuestionComment.query.filter_by(user_id=user_id, is_deleted=False).count()
            },
            'streak': {
                'current': full_stats['streak']['current'],
                'longest': full_stats['streak']['longest'],
                'lastActivity': full_stats['streak']['last_activity']
            },
            'weeklyAverage': {
                'avgTimeMinutes': weekly_avg['avg_time_minutes'],
                'avgTasbih': weekly_avg['avg_tasbih'],
                'avgQuran': weekly_avg['avg_quran']
            },
            'chartData': chart_data
        }), 200
        
    except Exception as e:
        logger.error(f"Error getting user statistics: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return jsonify({'message': 'İstatistikler yüklenemedi'}), 500


@statistics_bp.route('/user/statistics/track-open', methods=['POST'])
@token_required
def track_app_open(current_user):
    """Uygulama açılışını takip et"""
    try:
        user_id = current_user.id
        
        stats = ensure_user_stats(user_id)
        stats.reset_daily_stats_if_needed()
        stats.reset_monthly_stats_if_needed()
        
        # Sayaçları artır
        stats.total_app_opens = (stats.total_app_opens or 0) + 1
        stats.daily_app_opens = (stats.daily_app_opens or 0) + 1
        stats.monthly_app_opens = (stats.monthly_app_opens or 0) + 1
        
        # Günlük log'u güncelle
        log = get_or_create_activity_log(user_id)
        log.app_opens = (log.app_opens or 0) + 1
        
        # Seriyi güncelle (aktivite var)
        stats.update_streak()
        
        db.session.commit()
        
        return jsonify({
            'message': 'Açılış kaydedildi',
            'daily_opens': stats.daily_app_opens,
            'total_opens': stats.total_app_opens,
            'current_streak': stats.current_streak,
        }), 200
        
    except Exception as e:
        logger.error(f"Error tracking app open: {e}")
        db.session.rollback()
        return jsonify({'message': 'Kayıt başarısız'}), 500


@statistics_bp.route('/user/statistics/track-quiz', methods=['POST'])
@token_required
def track_quiz(current_user):
    """Quiz sonuçlarını doğru/yanlış/puan bazında kaydet."""
    try:
        user_id = current_user.id
        data = request.get_json() or {}

        correct_answers = int(data.get('correctAnswers', 0) or 0)
        wrong_answers = int(data.get('wrongAnswers', 0) or 0)
        points_earned = int(data.get('points', 0) or 0)
        quiz_count = int(data.get('quizCount', 1) or 1)

        if correct_answers < 0 or wrong_answers < 0 or points_earned < 0 or quiz_count < 1:
            return jsonify({'message': 'Geçersiz quiz verisi'}), 400

        # Genel puan/streak entegrasyonu (mevcut sistemle uyumlu)
        stats = ensure_user_stats(user_id)
        stats.total_points = (stats.total_points or 0) + points_earned
        stats.update_streak()

        # Quiz aggregate tablosunu güncelle
        get_or_create_quiz_stats(user_id)
        now = datetime.utcnow()
        db.session.execute(
            text("""
                UPDATE user_quiz_stats
                SET total_quizzes = total_quizzes + :quiz_count,
                    total_correct = total_correct + :correct_answers,
                    total_wrong = total_wrong + :wrong_answers,
                    total_points = total_points + :points_earned,
                    daily_quizzes = daily_quizzes + :quiz_count,
                    daily_correct = daily_correct + :correct_answers,
                    daily_wrong = daily_wrong + :wrong_answers,
                    daily_points = daily_points + :points_earned,
                    updated_at = :updated_at
                WHERE user_id = :user_id
            """),
            {
                'user_id': user_id,
                'quiz_count': quiz_count,
                'correct_answers': correct_answers,
                'wrong_answers': wrong_answers,
                'points_earned': points_earned,
                'updated_at': now,
            }
        )

        db.session.commit()

        updated = db.session.execute(
            text("""
                SELECT user_id, total_quizzes, total_correct, total_wrong, total_points,
                       daily_quizzes, daily_correct, daily_wrong, daily_points
                FROM user_quiz_stats
                WHERE user_id = :user_id
            """),
            {'user_id': user_id}
        ).mappings().first()

        return jsonify({
            'message': 'Quiz kaydedildi',
            'quiz': {
                'totalQuizzes': int(updated['total_quizzes'] or 0),
                'totalCorrect': int(updated['total_correct'] or 0),
                'totalWrong': int(updated['total_wrong'] or 0),
                'totalPoints': int(updated['total_points'] or 0),
                'dailyQuizzes': int(updated['daily_quizzes'] or 0),
                'dailyCorrect': int(updated['daily_correct'] or 0),
                'dailyWrong': int(updated['daily_wrong'] or 0),
                'dailyPoints': int(updated['daily_points'] or 0),
            }
        }), 200
    except ValueError:
        return jsonify({'message': 'Sayısal alanlar hatalı'}), 400
    except Exception as e:
        logger.error(f"Error tracking quiz: {e}")
        db.session.rollback()
        return jsonify({'message': 'Quiz kaydı başarısız'}), 500


@statistics_bp.route('/user/statistics/track-time', methods=['POST'])
@token_required
def track_time_spent(current_user):
    """Uygulama kullanım süresini takip et"""
    try:
        user_id = current_user.id
        
        data = request.get_json()
        seconds = data.get('seconds', 0)
        
        if not isinstance(seconds, int) or seconds < 0:
            return jsonify({'message': 'Geçersiz süre'}), 400
        
        # Maksimum 1 saatlik artış kontrolü (kötüye kullanımı önle)
        if seconds > 3600:
            seconds = 3600
        
        stats = ensure_user_stats(user_id)
        stats.reset_daily_stats_if_needed()
        stats.reset_monthly_stats_if_needed()
        
        # Süreleri artır
        stats.total_time_spent = (stats.total_time_spent or 0) + seconds
        stats.daily_time_spent = (stats.daily_time_spent or 0) + seconds
        stats.monthly_time_spent = (stats.monthly_time_spent or 0) + seconds
        
        # Günlük log'u güncelle
        log = get_or_create_activity_log(user_id)
        log.time_spent = (log.time_spent or 0) + seconds
        
        db.session.commit()
        
        return jsonify({
            'message': 'Süre kaydedildi',
            'daily_time_minutes': stats.daily_time_spent // 60,
            'total_time_minutes': stats.total_time_spent // 60,
        }), 200
        
    except Exception as e:
        logger.error(f"Error tracking time spent: {e}")
        db.session.rollback()
        return jsonify({'message': 'Kayıt başarısız'}), 500


@statistics_bp.route('/user/statistics/track-tasbih', methods=['POST'])
@token_required
def track_tasbih(current_user):
    """Tespih istatistiğini kaydet"""
    try:
        user_id = current_user.id
        
        data = request.get_json()
        count = data.get('count', 0)
        time_seconds = data.get('timeSeconds', 0)
        is_session_end = data.get('isSessionEnd', False)
        
        if not isinstance(count, int) or count < 0:
            return jsonify({'message': 'Geçersiz sayı'}), 400
        
        stats = ensure_user_stats(user_id)
        stats.reset_daily_stats_if_needed()
        stats.reset_monthly_stats_if_needed()
        
        # Tespih sayılarını artır
        stats.total_tasbih_count = (stats.total_tasbih_count or 0) + count
        stats.daily_tasbih_count = (stats.daily_tasbih_count or 0) + count
        stats.monthly_tasbih_count = (stats.monthly_tasbih_count or 0) + count
        
        if is_session_end:
            stats.tasbih_sessions = (stats.tasbih_sessions or 0) + 1
        
        if time_seconds > 0:
            stats.tasbih_time_spent = (stats.tasbih_time_spent or 0) + time_seconds
        
        # Puan ekle (her 10 tespih = 1 puan)
        points_earned = count // 10
        stats.total_points = (stats.total_points or 0) + points_earned
        
        # Günlük log'u güncelle
        log = get_or_create_activity_log(user_id)
        log.tasbih_count = (log.tasbih_count or 0) + count
        
        # Seriyi güncelle
        stats.update_streak()
        
        db.session.commit()
        
        return jsonify({
            'message': 'Tespih kaydedildi',
            'daily_count': stats.daily_tasbih_count,
            'total_count': stats.total_tasbih_count,
            'points_earned': points_earned,
        }), 200
        
    except Exception as e:
        logger.error(f"Error tracking tasbih: {e}")
        db.session.rollback()
        return jsonify({'message': 'Kayıt başarısız'}), 500


@statistics_bp.route('/user/statistics/track-quran', methods=['POST'])
@token_required
def track_quran(current_user):
    """Kuran okuma istatistiğini kaydet"""
    try:
        user_id = current_user.id
        
        data = request.get_json()
        pages = data.get('pages', 0)
        surahs = data.get('surahs', 0)
        time_seconds = data.get('timeSeconds', 0)
        
        stats = ensure_user_stats(user_id)
        stats.reset_daily_stats_if_needed()
        stats.reset_monthly_stats_if_needed()
        
        read_count = pages + surahs
        
        # Kuran sayılarını artır
        stats.total_quran_reads = (stats.total_quran_reads or 0) + read_count
        stats.daily_quran_reads = (stats.daily_quran_reads or 0) + read_count
        stats.monthly_quran_reads = (stats.monthly_quran_reads or 0) + read_count
        stats.quran_pages_read = (stats.quran_pages_read or 0) + pages
        stats.quran_surahs_read = (stats.quran_surahs_read or 0) + surahs
        
        if time_seconds > 0:
            stats.quran_time_spent = (stats.quran_time_spent or 0) + time_seconds
        
        # Puan ekle (her sayfa/sure = 5 puan)
        points_earned = read_count * 5
        stats.total_points = (stats.total_points or 0) + points_earned
        
        # Günlük log'u güncelle
        log = get_or_create_activity_log(user_id)
        log.quran_reads = (log.quran_reads or 0) + read_count
        
        # Seriyi güncelle
        stats.update_streak()
        
        db.session.commit()
        
        return jsonify({
            'message': 'Kuran okuma kaydedildi',
            'daily_reads': stats.daily_quran_reads,
            'total_reads': stats.total_quran_reads,
            'points_earned': points_earned,
        }), 200
        
    except Exception as e:
        logger.error(f"Error tracking quran read: {e}")
        db.session.rollback()
        return jsonify({'message': 'Kayıt başarısız'}), 500


@statistics_bp.route('/user/statistics/track-dua', methods=['POST'])
@token_required
def track_dua(current_user):
    """Dua okuma istatistiğini kaydet"""
    try:
        user_id = current_user.id
        
        data = request.get_json()
        count = data.get('count', 1)
        
        stats = ensure_user_stats(user_id)
        stats.reset_daily_stats_if_needed()
        stats.reset_monthly_stats_if_needed()
        
        # Dua sayılarını artır
        stats.total_dua_reads = (stats.total_dua_reads or 0) + count
        stats.daily_dua_reads = (stats.daily_dua_reads or 0) + count
        
        # Puan ekle (her dua = 2 puan)
        points_earned = count * 2
        stats.total_points = (stats.total_points or 0) + points_earned
        
        # Günlük log'u güncelle
        log = get_or_create_activity_log(user_id)
        log.dua_reads = (log.dua_reads or 0) + count
        
        # Seriyi güncelle
        stats.update_streak()
        
        db.session.commit()
        
        return jsonify({
            'message': 'Dua kaydedildi',
            'daily_reads': stats.daily_dua_reads,
            'total_reads': stats.total_dua_reads,
            'points_earned': points_earned,
        }), 200
        
    except Exception as e:
        logger.error(f"Error tracking dua read: {e}")
        db.session.rollback()
        return jsonify({'message': 'Kayıt başarısız'}), 500


@statistics_bp.route('/user/statistics/track-prayer', methods=['POST'])
@token_required
def track_prayer(current_user):
    """Namaz takibini kaydet (eski endpoint - geriye dönük uyumluluk için)"""
    try:
        user_id = current_user.id
        
        data = request.get_json()
        on_time = data.get('onTime', False)
        
        stats = ensure_user_stats(user_id)
        
        # Namaz takibini artır
        stats.prayers_tracked = (stats.prayers_tracked or 0) + 1
        
        if on_time:
            stats.prayers_on_time = (stats.prayers_on_time or 0) + 1
            # Vaktinde namaz için ekstra puan
            stats.total_points = (stats.total_points or 0) + 10
        else:
            stats.total_points = (stats.total_points or 0) + 5
        
        # Günlük log'u güncelle
        log = get_or_create_activity_log(user_id)
        log.prayers_tracked = (log.prayers_tracked or 0) + 1
        
        # Seriyi güncelle
        stats.update_streak()
        
        db.session.commit()
        
        return jsonify({
            'message': 'Namaz kaydedildi',
            'prayers_tracked': stats.prayers_tracked,
            'prayers_on_time': stats.prayers_on_time,
        }), 200
        
    except Exception as e:
        logger.error(f"Error tracking prayer: {e}")
        db.session.rollback()
        return jsonify({'message': 'Kayıt başarısız'}), 500


@statistics_bp.route('/user/statistics/prayer-daily', methods=['POST'])
@token_required
def save_daily_prayer(current_user):
    """
    Günlük namaz takibini kaydet
    Body: {
        date: "YYYY-MM-DD",
        prayerKey: "Fajr" | "Dhuhr" | "Asr" | "Maghrib" | "Isha",
        sunnahBefore: int,
        fard: int,
        sunnahAfter: int,
        isQada: bool (opsiyonel - kılmadıysa true)
    }
    """
    try:
        user_id = current_user.id
        data = request.get_json()
        
        date_str = data.get('date')
        if not date_str:
            date_str = datetime.utcnow().date().isoformat()
        
        # Tarih formatını kontrol et
        try:
            prayer_date = datetime.strptime(date_str, '%Y-%m-%d').date()
        except ValueError:
            return jsonify({'message': 'Geçersiz tarih formatı. YYYY-MM-DD formatında olmalı'}), 400
        
        # Gelecek tarih kontrolü
        today = datetime.utcnow().date()
        if prayer_date > today:
            return jsonify({'message': 'Gelecek tarih için kayıt yapılamaz'}), 400
        
        prayer_key = data.get('prayerKey')
        if prayer_key not in ['Fajr', 'Dhuhr', 'Asr', 'Maghrib', 'Isha']:
            return jsonify({'message': 'Geçersiz namaz anahtarı'}), 400
        
        # Rekat sayılarını doğrula
        sunnah_before = data.get('sunnahBefore', 0)
        fard = data.get('fard', 0)
        sunnah_after = data.get('sunnahAfter', 0)
        
        if fard < 0 or sunnah_before < 0 or sunnah_after < 0:
            return jsonify({'message': 'Rekat sayıları negatif olamaz'}), 400
        
        if fard == 0 and not is_qada:
            return jsonify({'message': 'Farz namazı en az 1 rekat olmalıdır'}), 400
        
        # Günlük kaydı al veya oluştur
        daily_record = UserPrayerDaily.query.filter_by(user_id=user_id, date=date_str).first()
        if not daily_record:
            daily_record = UserPrayerDaily(user_id=user_id, date=date_str)
            db.session.add(daily_record)
        
        prayers = daily_record.prayers or {}
        qada_prayers = daily_record.qada_prayers or {}
        
        is_qada = data.get('isQada', False)
        
        # Aynı namaz zaten kaydedilmiş mi kontrol et (normal namaz için)
        if not is_qada and prayer_key in prayers:
            # Mevcut kaydı güncelle (üzerine yaz)
            logger.info(f"Prayer {prayer_key} already exists for date {date_str}, updating...")
        
        if is_qada:
            # Kaza namazı - sadece farz kaydedilir
            fard_count = data.get('fard', 0)
            if prayer_key not in qada_prayers:
                qada_prayers[prayer_key] = 0
            qada_prayers[prayer_key] += fard_count
            daily_record.qada_prayers = qada_prayers
            
            # Kaza namazı istatistiğini güncelle
            stats = ensure_user_stats(user_id)
            stats.qada_prayers_completed = (stats.qada_prayers_completed or 0) + fard_count
        else:
            # Normal namaz - sünnet, farz, son sünnet ayrı ayrı
            prayers[prayer_key] = {
                'sunnah_before': data.get('sunnahBefore', 0),
                'fard': data.get('fard', 0),
                'sunnah_after': data.get('sunnahAfter', 0),
            }
            daily_record.prayers = prayers
            
            # İstatistikleri güncelle
            stats = ensure_user_stats(user_id)
            stats.prayers_tracked = (stats.prayers_tracked or 0) + 1
            
            # Vaktinde mi kontrol et (basit kontrol - vakit geçmişse kaza sayılabilir)
            prayer_time = data.get('prayerTime')
            if prayer_time:
                try:
                    prayer_dt = datetime.strptime(f"{date_str} {prayer_time}", "%Y-%m-%d %H:%M")
                    now = datetime.utcnow()
                    # Vakit geçmişse kazaya kaydet
                    if now > prayer_dt:
                        # Sadece farzı kazaya ekle
                        if prayer_key not in qada_prayers:
                            qada_prayers[prayer_key] = 0
                        qada_prayers[prayer_key] += data.get('fard', 0)
                        daily_record.qada_prayers = qada_prayers
                        stats.qada_prayers_completed = (stats.qada_prayers_completed or 0) + data.get('fard', 0)
                    else:
                        stats.prayers_on_time = (stats.prayers_on_time or 0) + 1
                        stats.total_points = (stats.total_points or 0) + 10
                except:
                    pass
        
        # Günlük log'u güncelle
        log = get_or_create_activity_log(user_id, datetime.strptime(date_str, '%Y-%m-%d').date())
        log.prayers_tracked = (log.prayers_tracked or 0) + 1
        
        # Seriyi güncelle
        stats.update_streak()
        
        db.session.commit()
        
        return jsonify({
            'message': 'Namaz kaydedildi',
            'prayers': daily_record.prayers,
            'qadaPrayers': daily_record.qada_prayers,
            'stats': {
                'prayersTracked': stats.prayers_tracked or 0,
                'prayersOnTime': stats.prayers_on_time or 0,
                'qadaCompleted': stats.qada_prayers_completed or 0,
                'totalPoints': stats.total_points or 0,
            }
        }), 200
        
    except Exception as e:
        logger.error(f"Error saving daily prayer: {e}")
        db.session.rollback()
        return jsonify({'message': 'Kayıt başarısız', 'error': str(e)}), 500


@statistics_bp.route('/user/statistics/prayer-daily/batch', methods=['POST'])
@token_required
def save_daily_prayers_batch(current_user):
    """
    Toplu namaz kaydı - Birden fazla namazı tek seferde kaydet
    Body: {
        date: "YYYY-MM-DD",
        prayers: [
            { prayerKey: "Fajr", sunnahBefore: 2, fard: 2, sunnahAfter: 0, isQada: false, prayerTime: "05:00" },
            ...
        ]
    }
    """
    try:
        user_id = current_user.id
        data = request.get_json()
        
        date_str = data.get('date')
        if not date_str:
            date_str = datetime.utcnow().date().isoformat()
        
        # Tarih formatını kontrol et
        try:
            prayer_date = datetime.strptime(date_str, '%Y-%m-%d').date()
        except ValueError:
            return jsonify({'message': 'Geçersiz tarih formatı. YYYY-MM-DD formatında olmalı'}), 400
        
        # Gelecek tarih kontrolü
        today = datetime.utcnow().date()
        if prayer_date > today:
            return jsonify({'message': 'Gelecek tarih için kayıt yapılamaz'}), 400
        
        prayers_data = data.get('prayers', [])
        if not isinstance(prayers_data, list) or len(prayers_data) == 0:
            return jsonify({'message': 'prayers listesi gerekli ve boş olamaz'}), 400
        
        # Günlük kaydı al veya oluştur
        daily_record = UserPrayerDaily.query.filter_by(user_id=user_id, date=date_str).first()
        if not daily_record:
            daily_record = UserPrayerDaily(user_id=user_id, date=date_str)
            db.session.add(daily_record)
        
        prayers = daily_record.prayers or {}
        qada_prayers = daily_record.qada_prayers or {}
        stats = ensure_user_stats(user_id)
        saved_count = 0
        
        for prayer_data in prayers_data:
            prayer_key = prayer_data.get('prayerKey')
            if prayer_key not in ['Fajr', 'Dhuhr', 'Asr', 'Maghrib', 'Isha']:
                continue  # Geçersiz namaz anahtarı, atla
            
            is_qada = prayer_data.get('isQada', False)
            fard = prayer_data.get('fard', 0)
            sunnah_before = prayer_data.get('sunnahBefore', 0)
            sunnah_after = prayer_data.get('sunnahAfter', 0)
            
            # Rekat doğrulama
            if fard < 0 or sunnah_before < 0 or sunnah_after < 0:
                continue
            
            if is_qada:
                # Kaza namazı - sadece farz
                if prayer_key not in qada_prayers:
                    qada_prayers[prayer_key] = 0
                qada_prayers[prayer_key] += fard
                stats.qada_prayers_completed = (stats.qada_prayers_completed or 0) + fard
            else:
                # Normal namaz
                prayers[prayer_key] = {
                    'sunnah_before': sunnah_before,
                    'fard': fard,
                    'sunnah_after': sunnah_after,
                }
                stats.prayers_tracked = (stats.prayers_tracked or 0) + 1
                
                # Vaktinde mi kontrol et
                prayer_time = prayer_data.get('prayerTime')
                if prayer_time:
                    try:
                        prayer_dt = datetime.strptime(f"{date_str} {prayer_time}", "%Y-%m-%d %H:%M")
                        now = datetime.utcnow()
                        if now > prayer_dt:
                            # Vakit geçmişse kazaya ekle
                            if prayer_key not in qada_prayers:
                                qada_prayers[prayer_key] = 0
                            qada_prayers[prayer_key] += fard
                            stats.qada_prayers_completed = (stats.qada_prayers_completed or 0) + fard
                        else:
                            stats.prayers_on_time = (stats.prayers_on_time or 0) + 1
                            stats.total_points = (stats.total_points or 0) + 10
                    except:
                        pass
            
            saved_count += 1
        
        daily_record.prayers = prayers
        daily_record.qada_prayers = qada_prayers
        
        # Günlük log'u güncelle
        log = get_or_create_activity_log(user_id, prayer_date)
        log.prayers_tracked = (log.prayers_tracked or 0) + saved_count
        
        # Seriyi güncelle
        stats.update_streak()
        
        db.session.commit()
        
        return jsonify({
            'message': f'{saved_count} namaz kaydedildi',
            'prayers': daily_record.prayers,
            'qadaPrayers': daily_record.qada_prayers,
            'stats': {
                'prayersTracked': stats.prayers_tracked or 0,
                'prayersOnTime': stats.prayers_on_time or 0,
                'qadaCompleted': stats.qada_prayers_completed or 0,
                'totalPoints': stats.total_points or 0,
            }
        }), 200
        
    except Exception as e:
        logger.error(f"Error saving batch prayers: {e}")
        db.session.rollback()
        return jsonify({'message': 'Toplu kayıt başarısız', 'error': str(e)}), 500


@statistics_bp.route('/user/statistics/prayer-daily/<date_str>', methods=['GET'])
@token_required
def get_daily_prayer(current_user, date_str):
    """Günlük namaz takibini getir"""
    try:
        user_id = current_user.id
        
        # Tarih formatını kontrol et
        try:
            datetime.strptime(date_str, '%Y-%m-%d')
        except ValueError:
            return jsonify({'message': 'Geçersiz tarih formatı. YYYY-MM-DD formatında olmalı'}), 400
        
        daily_record = UserPrayerDaily.query.filter_by(user_id=user_id, date=date_str).first()
        
        if not daily_record:
            return jsonify({
                'date': date_str,
                'prayers': {},
                'qadaPrayers': {},
            }), 200
        
        return jsonify(daily_record.to_dict()), 200
        
    except Exception as e:
        logger.error(f"Error getting daily prayer: {e}")
        return jsonify({'message': 'Veri alınamadı'}), 500


@statistics_bp.route('/user/statistics/prayer-stats', methods=['GET'])
@token_required
def get_prayer_stats(current_user):
    """Namaz istatistiklerini getir (kaza dahil)"""
    try:
        user_id = current_user.id
        
        # Son 30 günün verilerini al
        thirty_days_ago = (datetime.utcnow() - timedelta(days=30)).date().isoformat()
        today = datetime.utcnow().date().isoformat()
        
        records = UserPrayerDaily.query.filter(
            UserPrayerDaily.user_id == user_id,
            UserPrayerDaily.date >= thirty_days_ago,
            UserPrayerDaily.date <= today
        ).all()
        
        total_prayers = 0
        total_qada = 0
        prayers_by_type = {}
        qada_by_type = {}
        
        for record in records:
            prayers = record.prayers or {}
            qada = record.qada_prayers or {}
            
            for prayer_key, prayer_data in prayers.items():
                if isinstance(prayer_data, dict):
                    if prayer_data.get('fard', 0) > 0:
                        total_prayers += 1
                        if prayer_key not in prayers_by_type:
                            prayers_by_type[prayer_key] = 0
                        prayers_by_type[prayer_key] += 1
            
            for prayer_key, count in qada.items():
                total_qada += count
                if prayer_key not in qada_by_type:
                    qada_by_type[prayer_key] = 0
                qada_by_type[prayer_key] += count
        
        stats = ensure_user_stats(user_id)
        
        return jsonify({
            'totalPrayers': total_prayers,
            'totalQada': total_qada,
            'prayersByType': prayers_by_type,
            'qadaByType': qada_by_type,
            'prayersTracked': stats.prayers_tracked or 0,
            'prayersOnTime': stats.prayers_on_time or 0,
            'qadaCompleted': stats.qada_prayers_completed or 0,
        }), 200
        
    except Exception as e:
        logger.error(f"Error getting prayer stats: {e}")
        return jsonify({'message': 'İstatistikler alınamadı'}), 500


@statistics_bp.route('/user/statistics/chart/<period>', methods=['GET'])
@token_required
def get_chart_data(current_user, period):
    """
    Grafik verilerini getir
    period: 'week', 'month', 'year'
    """
    try:
        user_id = current_user.id
        
        today = datetime.utcnow().date()
        
        if period == 'week':
            start_date = today - timedelta(days=7)
        elif period == 'month':
            start_date = today - timedelta(days=30)
        elif period == 'year':
            start_date = today - timedelta(days=365)
        else:
            return jsonify({'message': 'Geçersiz periyot'}), 400
        
        logs = UserActivityLog.query.filter(
            UserActivityLog.user_id == user_id,
            UserActivityLog.date >= start_date
        ).order_by(UserActivityLog.date.asc()).all()
        
        chart_data = [log.to_dict() for log in logs]
        
        # Özet istatistikler
        total_time = sum(log.time_spent or 0 for log in logs)
        total_tasbih = sum(log.tasbih_count or 0 for log in logs)
        total_quran = sum(log.quran_reads or 0 for log in logs)
        active_days = len(logs)
        
        return jsonify({
            'period': period,
            'start_date': start_date.isoformat(),
            'end_date': today.isoformat(),
            'data': chart_data,
            'summary': {
                'total_time_minutes': total_time // 60,
                'total_tasbih': total_tasbih,
                'total_quran': total_quran,
                'active_days': active_days,
            }
        }), 200
        
    except Exception as e:
        logger.error(f"Error getting chart data: {e}")
        return jsonify({'message': 'Grafik verileri yüklenemedi'}), 500


@statistics_bp.route('/user/api-stats', methods=['GET'])
@token_required
def get_user_api_usage_stats(current_user):
    """
    /api/user/api-stats için uyumluluk endpoint'i.
    Bu endpoint, user.py içindeki route eksik/deploy edilmemiş olsa bile
    profil sayfasının API kullanım kartını çalışır tutar.
    """
    try:
        user = current_user
        if not user:
            return jsonify({'message': 'Kullanıcı bulunamadı'}), 404

        stats = _build_api_usage_stats(user.id)

        return jsonify({
            'success': True,
            'stats': stats
        }), 200
    except Exception as e:
        logger.error(f"Get API stats (statistics_bp) error: {e}")
        return jsonify({
            'success': False,
            'message': 'API istatistikleri alınırken hata oluştu'
        }), 500


@statistics_bp.route('/user/fikir-statistics', methods=['GET'])
@token_required
def get_fikir_api_statistics(current_user):
    """
    Kullanıcının FİKİR Developer API kullanım istatistiklerini getirir.
    Headers: Authorization: Bearer <token>
    """
    try:
        user_id = current_user.id
        
        # Son 14 günü hesapla
        fourteen_days_ago = datetime.utcnow() - timedelta(days=14)
        
        # Kullanıcının tüm API loglarını al
        recent_logs = ApiRequestLog.query.filter(
            ApiRequestLog.user_id == user_id,
        ).order_by(ApiRequestLog.created_at.desc()).limit(15).all()
        
        # Başarı oranı ve gecikme hesabı için son 14 günün verilerini çek
        stats_query = db.session.query(
            func.count(ApiRequestLog.id).label('total_requests'),
            func.avg(ApiRequestLog.response_time_ms).label('avg_latency'),
            func.sum(db.case(
                (ApiRequestLog.status_code.in_([200, 201, 204]), 1),
                else_=0
            )).label('success_count')
        ).filter(
            ApiRequestLog.user_id == user_id,
        ).first()

        total_requests = stats_query.total_requests or 0
        avg_latency = int(stats_query.avg_latency or 0)
        success_count = stats_query.success_count or 0
        success_rate = (success_count / total_requests * 100) if total_requests > 0 else 100.0

        # Grafik verisi için günlük gruplama (Son 14 gün)
        daily_stats = db.session.query(
            db.func.date(ApiRequestLog.created_at).label('date'),
            func.count(ApiRequestLog.id).label('count')
        ).filter(
            ApiRequestLog.user_id == user_id,
            ApiRequestLog.created_at >= fourteen_days_ago
        ).group_by(
            db.func.date(ApiRequestLog.created_at)
        ).order_by(
            db.func.date(ApiRequestLog.created_at).asc()
        ).all()
        
        # Günleri doldur (Boş günlerde 0 göstersin)
        chart_data = []
        
        # Windows / Linux Locale fallback is unreliable, using a manual Turkish dict
        tr_months = {
            1: 'Oca', 2: 'Şub', 3: 'Mar', 4: 'Nis', 5: 'May', 6: 'Haz',
            7: 'Tem', 8: 'Ağu', 9: 'Eyl', 10: 'Eki', 11: 'Kas', 12: 'Ara'
        }
            
        logs_map = {str(item.date): item.count for item in daily_stats}
        curr_date = fourteen_days_ago.date()
        today = datetime.utcnow().date()
        
        while curr_date <= today:
            date_str = str(curr_date)
            # Use dictionary mapping: "15 Şub" instead of "15 Feb"
            formatted_date = f"{curr_date.day} {tr_months[curr_date.month]}"
            chart_data.append({
                "date": formatted_date,
                "requests": logs_map.get(date_str, 0)
            })
            curr_date += timedelta(days=1)
            
        return jsonify({
            "totalRequests": total_requests,
            "successRate": round(success_rate, 1),
            "avgLatency": avg_latency,
            "chartData": chart_data,
            "logs": [{
                "id": str(log.id),
                "date": log.created_at.strftime('%d.%m.%Y'),
                "time": log.created_at.strftime('%H:%M:%S'),
                "method": log.method,
                "endpoint": log.endpoint,
                "status": log.status_code,
                "duration": f"{log.response_time_ms}ms"
            } for log in recent_logs]
        }), 200
        
    except Exception as e:
        logger.error(f"Get fikir statistics error: {e}")
        return jsonify({"message": "API İstatistikleri getirilemedi."}), 500


@statistics_bp.route('/user/fikir-statistics/endpoints', methods=['GET'])
@token_required
def get_fikir_endpoint_statistics(current_user):
    """
    Belirli bir API endpoint'ine ait istatistikleri getirir.
    Query Params:
      - path: Endpoint path (örn: /fikir/quran/v2/languages)
      - timeframe: daily | weekly | monthly | yearly
    """
    try:
        user_id = current_user.id
        endpoint_path = request.args.get('path', '').strip()
        timeframe = request.args.get('timeframe', 'daily')

        if timeframe not in ('daily', 'weekly', 'monthly', 'yearly'):
            timeframe = 'daily'

        now = datetime.utcnow()

        # Zaman aralığını belirle
        if timeframe == 'daily':
            since = now - timedelta(hours=24)
        elif timeframe == 'weekly':
            since = now - timedelta(days=7)
        elif timeframe == 'monthly':
            since = now - timedelta(days=30)
        else:  # yearly
            since = now - timedelta(days=365)

        # Temel sorgu filtresi
        # Kullanıcının talebi üzerine: GLOBAL veriler gösterilir (user_id filtresi kaldırıldı)
        # Ancak @token_required olduğu için sadece giriş yapmış kullanıcılar erişebilir.
        base_filter = [
            ApiRequestLog.created_at >= since,
        ]
            
        if endpoint_path:
            base_filter.append(ApiRequestLog.endpoint.ilike(f'%{endpoint_path}%'))

        # Genel istatistikler
        stats_q = db.session.query(
            func.count(ApiRequestLog.id).label('total'),
            func.avg(ApiRequestLog.response_time_ms).label('avg_latency'),
            func.sum(db.case(
                (ApiRequestLog.status_code.in_([200, 201, 204]), 1),
                else_=0
            )).label('success_count'),
            func.sum(db.case(
                (ApiRequestLog.status_code.between(400, 499), 1),
                else_=0
            )).label('client_err_count'),
            func.sum(db.case(
                (ApiRequestLog.status_code.between(500, 599), 1),
                else_=0
            )).label('server_err_count'),
        ).filter(*base_filter).first()

        total = stats_q.total or 0
        avg_latency = int(stats_q.avg_latency or 0)
        success_count = stats_q.success_count or 0
        client_err_count = stats_q.client_err_count or 0
        server_err_count = stats_q.server_err_count or 0
        success_rate = round((success_count / total * 100), 2) if total > 0 else 100.0

        # Peak hour hesapla
        peak_hour_q = db.session.query(
            func.extract('hour', ApiRequestLog.created_at).label('hour'),
            func.count(ApiRequestLog.id).label('cnt')
        ).filter(*base_filter).group_by(
            func.extract('hour', ApiRequestLog.created_at)
        ).order_by(func.count(ApiRequestLog.id).desc()).first()

        peak_hour = '—'
        if peak_hour_q and peak_hour_q.hour is not None:
            h = int(peak_hour_q.hour)
            peak_hour = f'{h:02d}:00 - {(h+1)%24:02d}:00'

        # Grafik verisi — zaman dilimine göre gruplama
        if timeframe == 'daily':
            # Saatlik gruplama (son 24 saat)
            time_label = func.to_char(ApiRequestLog.created_at, 'HH24":00"')
        elif timeframe == 'weekly':
            # Günlük gruplama (son 7 gün)
            time_label = func.to_char(ApiRequestLog.created_at, 'DD Mon')
        elif timeframe == 'monthly':
            # Günlük gruplama (son 30 gün)
            time_label = func.to_char(ApiRequestLog.created_at, 'DD')
        else:
            # Aylık gruplama (son 12 ay)
            time_label = func.to_char(ApiRequestLog.created_at, 'Mon YYYY')

        chart_rows = db.session.query(
            time_label.label('period'),
            func.count(ApiRequestLog.id).label('count')
        ).filter(*base_filter).group_by(time_label).order_by(time_label).all()

        chart_data = [{'time': r.period, 'requests': r.count} for r in chart_rows]

        # Son 10 log
        recent_logs_q = ApiRequestLog.query.filter(*base_filter)\
            .order_by(ApiRequestLog.created_at.desc()).limit(10).all()

        logs = [{
            'id': str(log.id),
            'date': log.created_at.isoformat(),
            'status': log.status_code,
            'duration': log.response_time_ms or 0,
        } for log in recent_logs_q]

        return jsonify({
            'success': True,
            'totalReqs': total,
            'successRate': str(success_rate),
            'avgLatency': avg_latency,
            'peakHour': peak_hour,
            'chartData': chart_data,
            'pieData': {
                '2xx': success_count,
                '4xx': client_err_count,
                '5xx': server_err_count,
            },
            'logs': logs,
        }), 200

    except Exception as e:
        logger.error(f"Get fikir endpoint statistics error: {e}")
        return jsonify({'success': False, 'message': 'Endpoint istatistikleri alınamadı.'}), 500



@statistics_bp.route('/user/statistics/spiritual-analysis', methods=['POST'])
@token_required
def get_spiritual_analysis_route(current_user):
    """Kullanıcının manevi analizini yap ve rapor döndür"""
    try:
        user_id = current_user.id
        stats = ensure_user_stats(user_id)
        stats.reset_daily_stats_if_needed()
        
        # Günlük limit kontrolü (2 analiz)
        analysis_count = stats.daily_ai_analysis_count or 0
        if analysis_count >= 2:
            return jsonify({
                'message': 'Günde 2 defa manevi analiz hakkınız bulunmaktadır. Bugünlük limitinizi doldurdunuz. Gece yarısından sonra (00:00) yeni bir analizle yolculuğunuza devam edebilirsiniz. ✨',
                'remaining': 0,
                'count': analysis_count
            }), 429
            
        # Kullanıcı verilerini topla
        full_stats = stats.to_full_stats_dict()
        
        # Son 30 günlük namaz detaylarını da ekle
        full_stats['prayer_details'] = _get_unified_prayer_details(user_id, stats)
        
        # Quiz istatistiklerini ekle
        quiz_stats = get_or_create_quiz_stats(user_id)
        full_stats['quiz'] = dict(quiz_stats)
        
        # AI Analizi oluştur
        analysis_markdown = get_spiritual_analysis(full_stats)
        
        # Sayacı artır ve metni kaydet
        stats.daily_ai_analysis_count = (stats.daily_ai_analysis_count or 0) + 1
        stats.last_ai_analysis_date = datetime.utcnow().date()
        stats.last_ai_analysis_text = analysis_markdown
        db.session.commit()
        
        return jsonify({
            'analysis': analysis_markdown,
            'remaining': 2 - stats.daily_ai_analysis_count,
            'count': stats.daily_ai_analysis_count
        }), 200
        
    except Exception as e:
        logger.error(f"Error in spiritual analysis route: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return jsonify({'message': 'Analiz oluşturulurken bir hata oluştu'}), 500


@statistics_bp.route('/user/statistics/spiritual-report/download', methods=['GET'])
@token_required
def download_spiritual_report_route(current_user):
    """Son manevi analizi dosya olarak indir"""
    try:
        user_id = current_user.id
        stats = ensure_user_stats(user_id)
        
        if not stats.last_ai_analysis_text:
            return jsonify({'message': 'İndirilecek analiz bulunamadı. Önce bir analiz oluşturun.'}), 404
            
        # Dosya içeriği
        content = f"FİKİR UYGULAMASI - MANEVİ TEKAMÜL RAPORU\n"
        content += f"Tarih: {stats.last_ai_analysis_date or datetime.utcnow().date()}\n"
        content += "="*40 + "\n\n"
        content += stats.last_ai_analysis_text
        
        # Dosya olarak gönder (Text formatında)
        buffer = io.BytesIO()
        buffer.write(content.encode('utf-8'))
        buffer.seek(0)
        
        return send_file(
            buffer,
            as_attachment=True,
            download_name=f"manevi_analiz_{datetime.now().strftime('%Y%m%d')}.txt",
            mimetype='text/plain'
        )
        
    except Exception as e:
        logger.error(f"Error in download spiritual report route: {e}")
        return jsonify({'message': 'Rapor indirilirken bir hata oluştu'}), 500


@statistics_bp.route('/user/statistics/spiritual-report/email', methods=['POST'])
@token_required
def email_spiritual_report_route(current_user):
    """Son manevi analizi e-posta olarak gönder"""
    try:
        user_id = current_user.id
        stats = ensure_user_stats(user_id)
        
        if not stats.last_ai_analysis_text:
            return jsonify({'message': 'Paylaşılacak analiz bulunamadı. Önce bir analiz oluşturun.'}), 404
            
        # E-posta içeriği (Premium Tasarım)
        subject = f"FİKİR Manevi Tekamül Raporu - {datetime.now().strftime('%d.%m.%Y')}"
        
        # markdown-to-html dönüşümleri (Regex ile daha güvenli)
        def markdown_to_html(text):
            # Önce satır bazlı işlemleri yap (Headerlar)
            lines = text.split('\n')
            processed_lines = []
            
            in_list = False
            for line in lines:
                original_line = line.strip()
                if not original_line:
                    if in_list:
                        processed_lines.append('</ul>')
                        in_list = False
                    processed_lines.append('<br>')
                    continue
                
                # Headerlar
                if original_line.startswith('### '):
                    line = f'<h3 style="color: #2e7d32; margin-top: 15px; margin-bottom: 8px;">{original_line[4:]}</h3>'
                elif original_line.startswith('## '):
                    line = f'<h2 style="color: #1b5e20; border-bottom: 2px solid #e8f5e9; padding-bottom: 5px; margin-top: 20px; margin-bottom: 10px;">{original_line[3:]}</h2>'
                elif original_line.startswith('# '):
                    line = f'<h1 style="color: #1b5e20; text-align: center; margin-bottom: 15px;">{original_line[2:]}</h1>'
                
                # Listeler
                elif original_line.startswith('- ') or original_line.startswith('* '):
                    if not in_list:
                        processed_lines.append('<ul style="padding-left: 20px; margin-bottom: 10px;">')
                        in_list = True
                    line = f'<li style="margin-bottom: 5px;">{original_line[2:]}</li>'
                else:
                    if in_list:
                        processed_lines.append('</ul>')
                        in_list = False
                    line = original_line
                
                # Satır içi elementler (Bold)
                # **text** -> <strong>text</strong> (üst üste binmeyi önlemek için tek seferde regex ile)
                line = re.sub(r'\*\*(.*?)\*\*', r'<strong>\1</strong>', line)
                
                processed_lines.append(line)
            
            if in_list:
                processed_lines.append('</ul>')
                
            return ''.join(processed_lines)

        content_html = markdown_to_html(stats.last_ai_analysis_text)

        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="utf-8">
            <style>
                body {{ font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; line-height: 1.7; color: #333; background-color: #f4f7f6; margin: 0; padding: 0; }}
                .container {{ max-width: 650px; margin: 30px auto; background-color: #ffffff; border-radius: 12px; overflow: hidden; box-shadow: 0 4px 15px rgba(0,0,0,0.08); border: 1px solid #eee; }}
                .header {{ background-color: #10b981; background: linear-gradient(135deg, #10b981 0%, #059669 100%); padding: 35px 20px; text-align: center; color: white; }}
                .header h1 {{ margin: 0; font-size: 26px; font-weight: 700; text-shadow: 0 2px 4px rgba(0,0,0,0.1); }}
                .header p {{ margin: 8px 0 0; opacity: 0.9; font-size: 15px; }}
                .content {{ padding: 35px; background-color: #ffffff; }}
                .report-box {{ background-color: #fff; border-radius: 10px; padding: 5px; color: #2d3748; }}
                .footer {{ padding: 25px; text-align: center; background-color: #fafafa; border-top: 1px solid #f0f0f0; color: #718096; font-size: 13px; }}
                .badge {{ display: inline-block; padding: 5px 14px; background-color: #eefdf5; color: #065f46; border-radius: 20px; font-size: 11px; font-weight: 700; text-transform: uppercase; margin-bottom: 25px; letter-spacing: 0.5px; border: 1px solid #d1fae5; }}
                .quote-box {{ margin-top: 30px; text-align: center; background-color: #f9fafb; padding: 20px; border-radius: 8px; border: 1px dashed #cbd5e0; }}
                .quote {{ font-style: italic; color: #4a5568; font-size: 15px; }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <h1>Sana Özel Manevi Tekamül Raporu</h1>
                    <p>FİKİR Akıllı Analiz Sistemi</p>
                </div>
                <div class="content">
                    <div style="text-align: center;"><div class="badge">Kişiselleştirilmiş Analiz</div></div>
                    <div class="report-box">
                        {content_html}
                    </div>
                    <div class="quote-box">
                        <div class="quote">"İki günü bir olan ziyandadır."</div>
                    </div>
                </div>
                <div class="footer">
                    <p>Bu rapor <strong>{datetime.now().strftime('%d %B %Y')}</strong> tarihinde yapay zeka tarafından senin için özel olarak hazırlanmıştır.</p>
                    <p>&copy; {datetime.now().year} Fikir Öğrenci Topluluğu. Tüm hakları saklıdır.</p>
                    <p style="font-size: 11px; margin-top: 10px; opacity: 0.8;">Lütfen bu e-postayı cevaplamayın. Destek için uygulama üzerinden bize ulaşabilirsiniz.</p>
                </div>
            </div>
        </body>
        </html>
        """
        
        # E-postayı gönder
        success = send_email_via_smtp(current_user.email, subject, html_content)
        
        if success:
            logger.info(f"Spiritual report emailed to {current_user.email}")
            return jsonify({
                'success': True,
                'message': f'Rapor başarıyla {current_user.email} adresine gönderildi.'
            }), 200
        else:
            return jsonify({
                'success': False,
                'message': 'E-posta gönderilirken bir hata oluştu.'
            }), 500
            
    except Exception as e:
        logger.error(f"Error in email spiritual report route: {e}")
        return jsonify({'message': 'E-posta gönderilirken bir hata oluştu'}), 500


# ═══════════════════════════════════════════════════════════════════════════════
# OYUN İSTATİSTİKLERİ - YENİ OYUNLAR İÇİN BACKEND ENTEGRASYONU
# ═══════════════════════════════════════════════════════════════════════════════

def ensure_game_stats_table():
    """Oyun istatistikleri tablosunu (yoksa) oluştur."""
    try:
        is_sqlite = 'sqlite' in str(db.engine.url)
        id_col = "id INTEGER PRIMARY KEY AUTOINCREMENT" if is_sqlite else "id SERIAL PRIMARY KEY"
        db.session.execute(text(f"""
            CREATE TABLE IF NOT EXISTS user_game_stats (
                {id_col},
                user_id INTEGER NOT NULL,
                game_id VARCHAR(50) NOT NULL,
                total_plays INTEGER NOT NULL DEFAULT 0,
                best_score INTEGER NOT NULL DEFAULT 0,
                total_score INTEGER NOT NULL DEFAULT 0,
                daily_plays INTEGER NOT NULL DEFAULT 0,
                daily_best_score INTEGER NOT NULL DEFAULT 0,
                last_daily_reset DATE,
                last_played_at TIMESTAMP,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP,
                UNIQUE(user_id, game_id)
            )
        """))
        db.session.commit()
    except Exception:
        db.session.rollback()


def get_or_create_game_stats(user_id, game_id):
    """Kullanıcı oyun istatistiğini al veya oluştur."""
    ensure_game_stats_table()
    
    now = datetime.utcnow()
    today = now.date().isoformat()
    
    row = db.session.execute(
        text("""
            SELECT id, user_id, game_id, total_plays, best_score, total_score,
                   daily_plays, daily_best_score, last_daily_reset, last_played_at
            FROM user_game_stats
            WHERE user_id = :user_id AND game_id = :game_id
        """),
        {"user_id": user_id, "game_id": game_id}
    ).mappings().first()
    
    if not row:
        db.session.execute(
            text("""
                INSERT INTO user_game_stats (
                    user_id, game_id, total_plays, best_score, total_score,
                    daily_plays, daily_best_score, last_daily_reset, last_played_at, updated_at
                ) VALUES (
                    :user_id, :game_id, 0, 0, 0, 0, 0, :today, :now, :now
                )
            """),
            {"user_id": user_id, "game_id": game_id, "today": today, "now": now}
        )
    else:
        # Günlük reset kontrolü
        last_reset = row.get('last_daily_reset')
        last_reset_str = str(last_reset)[:10] if last_reset else None
        if last_reset_str != today:
            db.session.execute(
                text("""
                    UPDATE user_game_stats
                    SET daily_plays = 0,
                        daily_best_score = 0,
                        last_daily_reset = :today,
                        updated_at = :now
                    WHERE user_id = :user_id AND game_id = :game_id
                """),
                {"user_id": user_id, "game_id": game_id, "today": today, "now": now}
            )
    
    return db.session.execute(
        text("""
            SELECT id, user_id, game_id, total_plays, best_score, total_score,
                   daily_plays, daily_best_score, last_daily_reset, last_played_at
            FROM user_game_stats
            WHERE user_id = :user_id AND game_id = :game_id
        """),
        {"user_id": user_id, "game_id": game_id}
    ).mappings().first()


@statistics_bp.route('/user/statistics/track-game', methods=['POST'])
@token_required
def track_game(current_user):
    """
    Oyun sonuçlarını kaydet (Tüm oyunlar için genel endpoint)
    Body: {
        gameId: string,        // 'dua-match', 'surah-puzzle', 'esma-match', 'arabic-race', 'wudu-order', 'memory-3d'
        score: number,
        completed: boolean,
        level?: number,
        timeSeconds?: number
    }
    """
    try:
        user_id = current_user.id
        data = request.get_json() or {}
        
        game_id = data.get('gameId')
        score = int(data.get('score', 0) or 0)
        completed = data.get('completed', True)
        level = int(data.get('level', 1) or 1)
        time_seconds = int(data.get('timeSeconds', 0) or 0)
        
        # Valid oyun ID'leri
        valid_games = ['dua-match', 'surah-puzzle', 'esma-match', 'arabic-race', 'wudu-order', 'memory-3d', 'quiz']
        if game_id not in valid_games:
            return jsonify({'message': f'Geçersiz oyun ID. Geçerli oyunlar: {", ".join(valid_games)}'}), 400
        
        if score < 0:
            return jsonify({'message': 'Skor negatif olamaz'}), 400
        
        # Genel puan/streak entegrasyonu
        stats = ensure_user_stats(user_id)
        points_earned = score // 10  # Her 10 skor puanı = 1 genel puan
        stats.total_points = (stats.total_points or 0) + points_earned
        stats.update_streak()
        
        # Oyun istatistiklerini güncelle
        game_stats = get_or_create_game_stats(user_id, game_id)
        now = datetime.utcnow()
        
        new_best_score = max(game_stats['best_score'] or 0, score)
        new_daily_best = max(game_stats['daily_best_score'] or 0, score)
        
        db.session.execute(
            text("""
                UPDATE user_game_stats
                SET total_plays = total_plays + 1,
                    best_score = :new_best_score,
                    total_score = total_score + :score,
                    daily_plays = daily_plays + 1,
                    daily_best_score = :new_daily_best,
                    last_played_at = :now,
                    updated_at = :now
                WHERE user_id = :user_id AND game_id = :game_id
            """),
            {
                'user_id': user_id,
                'game_id': game_id,
                'new_best_score': new_best_score,
                'score': score,
                'new_daily_best': new_daily_best,
                'now': now,
            }
        )
        
        db.session.commit()
        
        updated = db.session.execute(
            text("""
                SELECT user_id, game_id, total_plays, best_score, total_score,
                       daily_plays, daily_best_score, last_played_at
                FROM user_game_stats
                WHERE user_id = :user_id AND game_id = :game_id
            """),
            {'user_id': user_id, 'game_id': game_id}
        ).mappings().first()
        
        return jsonify({
            'message': f'{game_id} oyunu kaydedildi',
            'game': {
                'gameId': updated['game_id'],
                'totalPlays': int(updated['total_plays'] or 0),
                'bestScore': int(updated['best_score'] or 0),
                'totalScore': int(updated['total_score'] or 0),
                'dailyPlays': int(updated['daily_plays'] or 0),
                'dailyBestScore': int(updated['daily_best_score'] or 0),
                'lastPlayedAt': updated['last_played_at'].isoformat() if updated['last_played_at'] else None,
            },
            'pointsEarned': points_earned,
            'totalUserPoints': stats.total_points
        }), 200
        
    except ValueError as e:
        return jsonify({'message': 'Sayısal alanlar hatalı'}), 400
    except Exception as e:
        logger.error(f"Error tracking game: {e}")
        db.session.rollback()
        return jsonify({'message': 'Oyun kaydı başarısız'}), 500


@statistics_bp.route('/user/statistics/games', methods=['GET'])
@token_required
def get_user_game_statistics(current_user):
    """
    Kullanıcının tüm oyun istatistiklerini getir
    Returns: {
        games: [
            {gameId, totalPlays, bestScore, totalScore, dailyPlays, dailyBestScore, lastPlayedAt},
            ...
        ],
        summary: {
            totalGamesPlayed: number,
            totalScoreAllGames: number,
            bestGame: string,
            favoriteGame: string
        }
    }
    """
    try:
        user_id = current_user.id
        
        ensure_game_stats_table()
        
        rows = db.session.execute(
            text("""
                SELECT game_id, total_plays, best_score, total_score,
                       daily_plays, daily_best_score, last_played_at
                FROM user_game_stats
                WHERE user_id = :user_id
                ORDER BY total_plays DESC
            """),
            {'user_id': user_id}
        ).mappings().all()
        
        games = []
        total_plays_all = 0
        total_score_all = 0
        best_game = None
        best_score = 0
        favorite_game = None
        max_plays = 0
        
        for row in rows:
            game_data = {
                'gameId': row['game_id'],
                'totalPlays': int(row['total_plays'] or 0),
                'bestScore': int(row['best_score'] or 0),
                'totalScore': int(row['total_score'] or 0),
                'dailyPlays': int(row['daily_plays'] or 0),
                'dailyBestScore': int(row['daily_best_score'] or 0),
                'lastPlayedAt': row['last_played_at'].isoformat() if row['last_played_at'] else None,
            }
            games.append(game_data)
            
            total_plays_all += game_data['totalPlays']
            total_score_all += game_data['totalScore']
            
            if game_data['bestScore'] > best_score:
                best_score = game_data['bestScore']
                best_game = game_data['gameId']
            
            if game_data['totalPlays'] > max_plays:
                max_plays = game_data['totalPlays']
                favorite_game = game_data['gameId']
        
        return jsonify({
            'games': games,
            'summary': {
                'totalGamesPlayed': total_plays_all,
                'totalScoreAllGames': total_score_all,
                'bestGame': best_game,
                'bestScore': best_score,
                'favoriteGame': favorite_game,
                'favoriteGamePlays': max_plays
            }
        }), 200
        
    except Exception as e:
        logger.error(f"Error getting game statistics: {e}")
        return jsonify({'message': 'Oyun istatistikleri yüklenemedi'}), 500


# Her oyun için kolaylık sağlayıcı shortcut endpoint'ler
@statistics_bp.route('/user/statistics/track-game/dua-match', methods=['POST'])
@token_required
def track_dua_match(current_user):
    """Dua Kartları oyunu sonuçlarını kaydet"""
    return _track_specific_game(current_user, 'dua-match')

@statistics_bp.route('/user/statistics/track-game/surah-puzzle', methods=['POST'])
@token_required
def track_surah_puzzle(current_user):
    """Sure Ezberle oyunu sonuçlarını kaydet"""
    return _track_specific_game(current_user, 'surah-puzzle')

@statistics_bp.route('/user/statistics/track-game/esma-match', methods=['POST'])
@token_required
def track_esma_match(current_user):
    """Esma-ül Hüsna Quiz oyunu sonuçlarını kaydet"""
    return _track_specific_game(current_user, 'esma-match')

@statistics_bp.route('/user/statistics/track-game/arabic-race', methods=['POST'])
@token_required
def track_arabic_race(current_user):
    """Arapça Harf Yarışı oyunu sonuçlarını kaydet"""
    return _track_specific_game(current_user, 'arabic-race')

@statistics_bp.route('/user/statistics/track-game/wudu-order', methods=['POST'])
@token_required
def track_wudu_order(current_user):
    """Abdest Sıralama oyunu sonuçlarını kaydet"""
    return _track_specific_game(current_user, 'wudu-order')

@statistics_bp.route('/user/statistics/track-game/memory-3d', methods=['POST'])
@token_required
def track_memory_3d(current_user):
    """3D Hafıza Atölyesi oyunu sonuçlarını kaydet"""
    return _track_specific_game(current_user, 'memory-3d')

@statistics_bp.route('/user/statistics/track-game/sudoku', methods=['POST'])
@token_required
def track_sudoku(current_user):
    """Sudoku oyunu sonuçlarını kaydet"""
    return _track_specific_game(current_user, 'sudoku')

@statistics_bp.route('/user/statistics/track-game/word-guess', methods=['POST'])
@token_required
def track_word_guess(current_user):
    """Kelime Bulmaca oyunu sonuçlarını kaydet"""
    return _track_specific_game(current_user, 'word-guess')

@statistics_bp.route('/user/statistics/track-game/quran-race', methods=['POST'])
@token_required
def track_quran_race(current_user):
    """Kuran Yarışı oyunu sonuçlarını kaydet"""
    return _track_specific_game(current_user, 'quran-race')



def _track_specific_game(current_user, game_id):
    """Belirli bir oyun için sonuç kaydet (Yardımcı fonksiyon)"""
    try:
        user_id = current_user.id
        data = request.get_json() or {}
        
        score = int(data.get('score', 0) or 0)
        level = int(data.get('level', 1) or 1)
        completed = data.get('completed', True)
        
        if score < 0:
            return jsonify({'message': 'Skor negatif olamaz'}), 400
        
        # Genel puan/streak entegrasyonu
        stats = ensure_user_stats(user_id)
        points_earned = max(1, score // 10)  # En az 1 puan
        stats.total_points = (stats.total_points or 0) + points_earned
        stats.update_streak()
        
        # Oyun istatistiklerini güncelle
        game_stats = get_or_create_game_stats(user_id, game_id)
        now = datetime.utcnow()
        
        new_best_score = max(game_stats['best_score'] or 0, score)
        new_daily_best = max(game_stats['daily_best_score'] or 0, score)
        
        db.session.execute(
            text("""
                UPDATE user_game_stats
                SET total_plays = total_plays + 1,
                    best_score = :new_best_score,
                    total_score = total_score + :score,
                    daily_plays = daily_plays + 1,
                    daily_best_score = :new_daily_best,
                    last_played_at = :now,
                    updated_at = :now
                WHERE user_id = :user_id AND game_id = :game_id
            """),
            {
                'user_id': user_id,
                'game_id': game_id,
                'new_best_score': new_best_score,
                'score': score,
                'new_daily_best': new_daily_best,
                'now': now,
            }
        )
        
        db.session.commit()
        
        return jsonify({
            'message': f'{game_id} kaydedildi',
            'gameId': game_id,
            'score': score,
            'bestScore': new_best_score,
            'pointsEarned': points_earned,
            'totalUserPoints': stats.total_points
        }), 200
        
    except ValueError:
        return jsonify({'message': 'Sayısal alanlar hatalı'}), 400
    except Exception as e:
        logger.error(f"Error tracking {game_id}: {e}")
        db.session.rollback()
        return jsonify({'message': 'Oyun kaydı başarısız'}), 500
@statistics_bp.route('/public/health', methods=['GET'])
def public_health_check():
    """Status sayfası için public health check"""
    from backend.app import health_check
    return health_check()

@statistics_bp.route('/public/stats', methods=['GET'])
def public_general_stats():
    """Status sayfası için genel sistem istatistikleri"""
    try:
        now = datetime.utcnow()
        last_24h = now - timedelta(hours=24)
        
        total_requests = ApiRequestLog.query.filter(ApiRequestLog.created_at >= last_24h).count()
        success_requests = ApiRequestLog.query.filter(
            ApiRequestLog.created_at >= last_24h,
            ApiRequestLog.status_code.between(200, 299)
        ).count()
        
        avg_latency = db.session.query(func.avg(ApiRequestLog.response_time_ms)).filter(
            ApiRequestLog.created_at >= last_24h
        ).scalar() or 0
        
        return jsonify({
            'success': True,
            'total_requests_24h': total_requests,
            'success_rate': round((success_requests / total_requests * 100), 2) if total_requests > 0 else 100,
            'avg_latency_ms': int(avg_latency),
            'timestamp': now.isoformat()
        }), 200
    except Exception as e:
        logger.error(f"Public stats error: {e}")
        return jsonify({'success': False, 'message': 'İstatistikler alınamadı'}), 500
