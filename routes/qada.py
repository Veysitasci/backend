# -*- coding: utf-8 -*-
"""
Qada Prayer Routes - Fixed and Enhanced
Düzeltmeler:
- monthly_data.qada_bpend -> monthly_data.append (typo fixed)
- Better date validation
- Enhanced error messages
"""
from flask import Blueprint, jsonify, request
from backend.extensions import db
from backend.models.user import User, UserQada, UserQadaDaily
import logging
from backend.utils.decorators import token_required
from datetime import datetime, date, timedelta

logger = logging.getLogger(__name__)
qada_bp = Blueprint('qada', __name__)

# Kaza edilen farzların rekat sayısı (vitir dahil)
QADA_RAKATS = {'fajr': 2, 'dhuhr': 4, 'asr': 4, 'maghrib': 3, 'isha': 4, 'witr': 3}


def _is_count(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0


def _count_rakats(daily_data, extra_rakats):
    """
    Günün toplam rekatı. İki biçim kabul edilir:
      {'fajr': 1}                       -> kılınan kaza namazı adedi (mobil uygulama)
      {'fajr': {'completedRakats': 2}}  -> doğrudan rekat
    """
    total = 0
    for prayer, value in daily_data.items():
        if isinstance(value, dict):
            rakats = value.get('completedRakats')
            total += int(rakats) if _is_count(rakats) else 0
        elif _is_count(value):
            total += int(value) * QADA_RAKATS.get(str(prayer).lower(), 0)
    return total + sum(int(v) for v in extra_rakats.values() if _is_count(v))


# ==================== KAZA NAMAZLARI ENDPOINT'LERİ ====================

@qada_bp.route('/api/user/qada/config', methods=['POST'])
@token_required
def save_qada_config(current_user):
    """
    Kaza namazları yapılandırmasını kaydet
    Body: { baluhAge: {year, month}, intervals: [], selectedMode: 'easy|medium|hard', ... }
    """
    try:
        user_id = getattr(request, 'user_id', None)
        data = request.get_json()
        
        if not data:
            return jsonify({'message': 'Veri gönderilmedi'}), 400
        
        # Mevcut kaydı ara
        qada_record = UserQada.query.filter_by(user_id=user_id).first()
        
        if not qada_record:
            qada_record = UserQada(user_id=user_id)
            db.session.add(qada_record)
        
        # Gelen verilerden yapılandırmayı güncelle
        baluh_age = data.get('baluhAge', {})
        qada_record.baluh_year = baluh_age.get('year')
        qada_record.baluh_month = baluh_age.get('month')
        qada_record.intervals = data.get('intervals', [])
        qada_record.selected_mode = data.get('selectedMode', 'medium')
        
        # Hesaplanmış verileri kaydet
        qada_data = data.get('qadaData', {})
        qada_record.total_missed_days = qada_data.get('totalMissedDays', 0)
        qada_record.total_rakats_needed = qada_data.get('totalRakatsNeeded', 0)
        
        completion = data.get('completion', {})
        qada_record.daily_capacity = completion.get('dailyCapacity', 0)
        qada_record.estimated_end_date = completion.get('estimatedEndDate')
        
        db.session.commit()
        
        logger.info(f"Qada config saved for user {user_id}")
        return jsonify({
            'message': 'Kaza namazı yapılandırması kaydedildi',
            'qadaConfig': {
                'baluhYear': qada_record.baluh_year,
                'baluhMonth': qada_record.baluh_month,
                'selectedMode': qada_record.selected_mode,
                'totalRakatsNeeded': qada_record.total_rakats_needed,
                'dailyCapacity': qada_record.daily_capacity,
                'estimatedEndDate': qada_record.estimated_end_date
            }
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Save qada config error: {e}")
        return jsonify({'message': 'Yapılandırma kaydedilemedi', 'error': str(e)}), 500


@qada_bp.route('/api/user/qada/config', methods=['GET'])
@token_required
def get_qada_config(current_user):
    """
    Kullanıcının kaza namazı yapılandırmasını getir
    """
    try:
        user_id = getattr(request, 'user_id', None)
        qada_record = UserQada.query.filter_by(user_id=user_id).first()
        
        if not qada_record:
            return jsonify({
                'message': 'Kaza namazı yapılandırması bulunamadı',
                'hasConfig': False
            }), 404
        
        return jsonify({
            'hasConfig': True,
            'baluhAge': {
                'year': qada_record.baluh_year,
                'month': qada_record.baluh_month
            },
            'intervals': qada_record.intervals or [],
            'selectedMode': qada_record.selected_mode,
            'qadaData': {
                'totalMissedDays': qada_record.total_missed_days,
                'totalRakatsNeeded': qada_record.total_rakats_needed
            },
            'completion': {
                'dailyCapacity': qada_record.daily_capacity,
                'estimatedEndDate': qada_record.estimated_end_date
            }
        }), 200
        
    except Exception as e:
        logger.error(f"Get qada config error: {e}")
        return jsonify({'message': 'Yapılandırma alınamadı', 'error': str(e)}), 500


@qada_bp.route('/api/user/qada/daily/<date_str>', methods=['POST'])
@token_required
def save_daily_qada(current_user, date_str):
    """
    Günlük kaza namazı takibini kaydet
    Path param: date (YYYY-MM-DD)
    Body: { daily_data: {}, extra_rakats: {} }
    """
    try:
        user_id = getattr(request, 'user_id', None)
        data = request.get_json()
        
        # YYYY-MM-DD formatını kontrol et
        try:
            datetime.strptime(date_str, '%Y-%m-%d')
        except ValueError:
            return jsonify({'message': 'Geçersiz tarih formatı. YYYY-MM-DD formatında olmalı (örn: 2024-01-15)'}), 400
        
        # Gelecek tarih kontrolü. Sunucu UTC'de çalışır; Türkiye'de gece yarısından sonra
        # telefonun günü sunucunun bir gün önündedir, bu yüzden bir gün pay bırakılır.
        if datetime.strptime(date_str, '%Y-%m-%d').date() > date.today() + timedelta(days=1):
            return jsonify({'message': 'Gelecek tarih için kayıt yapılamaz'}), 400
        
        data = data if isinstance(data, dict) else {}
        daily_data = data.get('daily_data') or {}
        extra_rakats = data.get('extra_rakats') or {}
        if not isinstance(daily_data, dict) or not isinstance(extra_rakats, dict):
            return jsonify({'message': 'Geçersiz günlük veri'}), 400
        
        # Mevcut kaydı ara
        daily_record = UserQadaDaily.query.filter_by(user_id=user_id, date=date_str).first()
        
        if not daily_record:
            daily_record = UserQadaDaily(user_id=user_id, date=date_str)
            db.session.add(daily_record)
        
        # Günlük verileri güncelle
        daily_record.daily_data = daily_data
        daily_record.extra_rakats = extra_rakats
        daily_record.total_rakats_today = _count_rakats(daily_data, extra_rakats)
        
        db.session.commit()
        
        logger.info(f"Daily qada saved for user {user_id}, date {date_str}")
        return jsonify({
            'message': 'Günlük kaza namazı takibi kaydedildi',
            'date': date_str,
            'totalRakatsToday': daily_record.total_rakats_today
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Save daily qada error: {e}")
        return jsonify({'message': 'Günlük takip kaydedilemedi', 'error': str(e)}), 500


@qada_bp.route('/api/user/qada/daily/<date_str>', methods=['GET'])
@token_required
def get_daily_qada(current_user, date_str):
    """
    Günlük kaza namazı takibini getir
    Path param: date (YYYY-MM-DD)
    """
    try:
        user_id = getattr(request, 'user_id', None)
        
        # Tarih format kontrolü
        try:
            datetime.strptime(date_str, '%Y-%m-%d')
        except ValueError:
            return jsonify({'message': 'Geçersiz tarih formatı'}), 400
        
        daily_record = UserQadaDaily.query.filter_by(user_id=user_id, date=date_str).first()
        
        if not daily_record:
            return jsonify({
                'message': 'Bu tarih için veri bulunamadı',
                'date': date_str,
                'daily_data': {},
                'extra_rakats': {},
                'totalRakatsToday': 0
            }), 200  # 404 yerine 200 dön, boş data ile
        
        return jsonify({
            'date': daily_record.date,
            'daily_data': daily_record.daily_data or {},
            'extra_rakats': daily_record.extra_rakats or {},
            'totalRakatsToday': daily_record.total_rakats_today
        }), 200
        
    except Exception as e:
        logger.error(f"Get daily qada error: {e}")
        return jsonify({'message': 'Günlük takip alınamadı', 'error': str(e)}), 500


@qada_bp.route('/api/user/qada/monthly/<int:year>/<int:month>', methods=['GET'])
@token_required
def get_monthly_qada(current_user, year, month):
    """
    Belirli bir ay için tüm kaza namazı verilerini getir
    Path params: year (YYYY), month (1-12)
    """
    try:
        user_id = getattr(request, 'user_id', None)
        
        # Ay kontrolü
        if month < 1 or month > 12:
            return jsonify({'message': 'Geçersiz ay (1-12 arası olmalı)'}), 400
        
        # Yıl kontrolü
        if year < 1900 or year > 2100:
            return jsonify({'message': 'Geçersiz yıl'}), 400
        
        # İlgili ayın tüm günlerini sorgula
        start_date = date(year, month, 1)
        if month == 12:
            end_date = date(year + 1, 1, 1) - timedelta(days=1)
        else:
            end_date = date(year, month + 1, 1) - timedelta(days=1)
        
        records = UserQadaDaily.query.filter(
            UserQadaDaily.user_id == user_id,
            UserQadaDaily.date >= start_date.isoformat(),
            UserQadaDaily.date <= end_date.isoformat()
        ).order_by(UserQadaDaily.date).all()
        
        monthly_data = []
        total_rakats = 0
        
        for record in records:
            # ✅ FIX: Typo düzeltildi (qada_bpend -> append)
            monthly_data.append({
                'date': record.date,
                'totalRakats': record.total_rakats_today,
                'prayers': record.daily_data or {}
            })
            total_rakats += record.total_rakats_today
        
        return jsonify({
            'year': year,
            'month': month,
            'totalRakats': total_rakats,
            'daysCount': len(monthly_data),
            'days': monthly_data
        }), 200
        
    except Exception as e:
        logger.error(f"Get monthly qada error: {e}")
        return jsonify({'message': 'Aylık veriler alınamadı', 'error': str(e)}), 500


@qada_bp.route('/api/user/qada/stats', methods=['GET'])
@token_required
def get_qada_stats(current_user):
    """
    Kaza namazı istatistiklerini getir
    Query params: days (default: 30) - son X günün verisi
    """
    try:
        user_id = getattr(request, 'user_id', None)
        days = request.args.get('days', 30, type=int)
        
        if days < 1 or days > 365:
            return jsonify({'message': 'Geçersiz gün sayısı (1-365 arası)'}), 400
        
        # Yapılandırmayı al
        qada_config = UserQada.query.filter_by(user_id=user_id).first()
        
        if not qada_config:
            return jsonify({
                'message': 'Kaza namazı yapılandırması bulunamadı',
                'hasConfig': False
            }), 404
        
        # Son X günün verilerini al
        last_n_days = date.today() - timedelta(days=days)
        
        records = UserQadaDaily.query.filter(
            UserQadaDaily.user_id == user_id,
            UserQadaDaily.date >= last_n_days.isoformat()
        ).order_by(UserQadaDaily.date.desc()).all()
        
        total_completed = sum(r.total_rakats_today for r in records)
        days_active = len(records)
        
        # İlerleme hesapla
        progress_percentage = 0
        if qada_config.total_rakats_needed > 0:
            # Toplam tamamlanan rekatları hesapla (tüm zamanlar)
            all_records = UserQadaDaily.query.filter_by(user_id=user_id).all()
            total_completed_all_time = sum(r.total_rakats_today for r in all_records)
            progress_percentage = (total_completed_all_time / qada_config.total_rakats_needed) * 100
        
        return jsonify({
            'config': {
                'totalRakatsNeeded': qada_config.total_rakats_needed,
                'selectedMode': qada_config.selected_mode,
                'dailyCapacity': qada_config.daily_capacity,
                'estimatedEndDate': qada_config.estimated_end_date
            },
            'stats': {
                'period': f'Last {days} days',
                'totalCompletedInPeriod': total_completed,
                'daysActiveInPeriod': days_active,
                'averagePerDay': round(total_completed / days_active, 2) if days_active > 0 else 0,
                'progressPercentage': round(progress_percentage, 2)
            },
            'recentDays': [
                {
                    'date': r.date,
                    'rakats': r.total_rakats_today
                }
                for r in records[:7]  # Son 7 gün
            ]
        }), 200
        
    except Exception as e:
        logger.error(f"Get qada stats error: {e}")
        return jsonify({'message': 'İstatistikler alınamadı', 'error': str(e)}), 500


@qada_bp.route('/api/user/qada/config', methods=['PUT'])
@token_required
def update_qada_config(current_user):
    """
    Kaza namazı yapılandırmasını güncelle (kısmi güncelleme)
    Body: { selectedMode?, intervals?, ... }
    """
    try:
        user_id = getattr(request, 'user_id', None)
        data = request.get_json()
        
        qada_record = UserQada.query.filter_by(user_id=user_id).first()
        
        if not qada_record:
            return jsonify({'message': 'Kaza namazı yapılandırması bulunamadı'}), 404
        
        # Güncellenebilecek alanlar
        if 'selectedMode' in data:
            valid_modes = ['easy', 'medium', 'hard']
            if data['selectedMode'] in valid_modes:
                qada_record.selected_mode = data['selectedMode']
            else:
                return jsonify({'message': f'Geçersiz mod. Geçerli değerler: {", ".join(valid_modes)}'}), 400
        
        if 'intervals' in data:
            qada_record.intervals = data['intervals']
        
        if 'dailyCapacity' in data:
            qada_record.daily_capacity = data['dailyCapacity']
        
        db.session.commit()
        
        logger.info(f"Qada config updated for user {user_id}")
        return jsonify({'message': 'Kaza namazı yapılandırması güncellendi'}), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Update qada config error: {e}")
        return jsonify({'message': 'Yapılandırma güncellenemedi', 'error': str(e)}), 500


@qada_bp.route('/api/user/qada/config', methods=['DELETE'])
@token_required
def delete_qada_config(current_user):
    """
    Kaza namazı yapılandırmasını sil (tüm verilerle birlikte)
    """
    try:
        user_id = getattr(request, 'user_id', None)
        
        # Yapılandırmayı sil
        deleted_config = UserQada.query.filter_by(user_id=user_id).delete()
        
        # İlgili günlük verileri de sil
        deleted_daily = UserQadaDaily.query.filter_by(user_id=user_id).delete()
        
        db.session.commit()
        
        logger.info(f"Qada config and data deleted for user {user_id} (config: {deleted_config}, daily: {deleted_daily})")
        return jsonify({
            'message': 'Kaza namazı yapılandırması ve tüm veriler silindi',
            'deletedConfig': deleted_config,
            'deletedDailyRecords': deleted_daily
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Delete qada config error: {e}")
        return jsonify({'message': 'Yapılandırma silinemedi', 'error': str(e)}), 500


@qada_bp.route('/api/user/qada/calendar/<int:year>/<int:month>', methods=['GET'])
@token_required
def get_qada_calendar(current_user, year, month):
    """
    Belirli bir ay için takvim görünümü (her gün için özet)
    Returns: Ayın her günü için rekat bilgisi
    """
    try:
        user_id = getattr(request, 'user_id', None)
        
        # Validasyon
        if month < 1 or month > 12:
            return jsonify({'message': 'Geçersiz ay'}), 400
        
        # Ayın gün sayısını bul
        if month == 12:
            next_month = date(year + 1, 1, 1)
        else:
            next_month = date(year, month + 1, 1)
        
        last_day = (next_month - timedelta(days=1)).day
        
        # Tüm ayın verilerini çek
        start_date = date(year, month, 1)
        end_date = date(year, month, last_day)
        
        records = UserQadaDaily.query.filter(
            UserQadaDaily.user_id == user_id,
            UserQadaDaily.date >= start_date.isoformat(),
            UserQadaDaily.date <= end_date.isoformat()
        ).all()
        
        # Dictionary'e çevir (date -> record)
        records_dict = {r.date: r for r in records}
        
        # Takvim verisini oluştur
        calendar_data = []
        for day in range(1, last_day + 1):
            date_str = date(year, month, day).isoformat()
            record = records_dict.get(date_str)
            
            calendar_data.append({
                'day': day,
                'date': date_str,
                'rakats': record.total_rakats_today if record else 0,
                'hasData': record is not None
            })
        
        return jsonify({
            'year': year,
            'month': month,
            'calendar': calendar_data
        }), 200
        
    except Exception as e:
        logger.error(f"Get qada calendar error: {e}")
        return jsonify({'message': 'Takvim verisi alınamadı', 'error': str(e)}), 500