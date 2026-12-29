# -*- coding: utf-8 -*-
"""
Tasbih Routes - Tespih sayıları ve istatistikleri
"""
from flask import Blueprint, request, jsonify
from backend.extensions import db
from backend.models.tasbih import UserTasbih, TasbihSession
from backend.models.user import User
from backend.models.leaderboard import LeaderboardEntry
from backend.utils.decorators import token_required
from datetime import datetime
import logging

logger = logging.getLogger(__name__)
tasbih_bp = Blueprint('tasbih_bp', __name__, url_prefix='/api')


def _body():
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def _is_count(value):
    return isinstance(value, int) and not isinstance(value, bool) and 0 <= value < 2 ** 31


@tasbih_bp.route('/user/tasbih/update', methods=['POST'])
@token_required
def update_tasbih_count(current_user):
    """Tespih sayısını güncelle"""
    try:
        user_id = getattr(request, 'user_id', None)
        if not user_id:
            return jsonify({'message': 'Kullanıcı bilgisi bulunamadı'}), 401
        
        data = _body()
        tasbih_type = data.get('tasbihType')
        tasbih_name = data.get('tasbihName')
        count = data.get('count', 0)
        mode = data.get('mode', 'normal')  # 'normal' veya 'realistic'
        
        if not tasbih_type or not tasbih_name:
            return jsonify({'message': 'Tespih türü ve adı gerekli'}), 400
        if not _is_count(count):
            return jsonify({'message': 'Geçersiz tespih sayısı'}), 400
        
        # Mevcut kaydı bul veya oluştur
        tasbih = UserTasbih.query.filter_by(
            user_id=user_id,
            tasbih_type=tasbih_type
        ).first()
        
        if not tasbih:
            tasbih = UserTasbih(
                user_id=user_id,
                tasbih_type=tasbih_type,
                tasbih_name=tasbih_name,
                count=count,
                total_count=count,
                mode=mode
            )
            db.session.add(tasbih)
        else:
            # Toplam sayıyı güncelle (sadece artır)
            if count > tasbih.count:
                tasbih.total_count += (count - tasbih.count)
            tasbih.count = count
            tasbih.mode = mode
            tasbih.last_updated = datetime.utcnow()
        
        # Gerçek tespih modu ise oturum kaydı oluştur
        if mode == 'realistic':
            session = TasbihSession(
                user_id=user_id,
                tasbih_type=tasbih_type,
                tasbih_name=tasbih_name,
                count=count,
                started_at=datetime.utcnow()
            )
            db.session.add(session)
        
        db.session.commit()
        
        # Leaderboard'u güncelle
        user = db.session.get(User, user_id)
        if user:
            update_tasbih_leaderboard(user)
        
        return jsonify({
            'message': 'Tespih sayısı güncellendi',
            'tasbih': tasbih.to_dict()
        }), 200
        
    except Exception as e:
        logger.error(f"Error updating tasbih count: {e}")
        import traceback
        logger.error(traceback.format_exc())
        db.session.rollback()
        return jsonify({'message': 'Güncelleme başarısız'}), 500


@tasbih_bp.route('/user/tasbih/session/end', methods=['POST'])
@token_required
def end_tasbih_session(current_user):
    """Tespih oturumunu sonlandır"""
    try:
        user_id = getattr(request, 'user_id', None)
        if not user_id:
            return jsonify({'message': 'Kullanıcı bilgisi bulunamadı'}), 401
        
        data = _body()
        session_id = data.get('sessionId')
        final_count = data.get('finalCount', 0)
        duration_seconds = data.get('durationSeconds', 0)
        
        if not session_id:
            return jsonify({'message': 'Oturum ID gerekli'}), 400
        if not _is_count(final_count) or not _is_count(duration_seconds):
            return jsonify({'message': 'Geçersiz oturum bilgisi'}), 400
        try:
            session_id = int(session_id)
        except (TypeError, ValueError):
            return jsonify({'message': 'Oturum bulunamadı'}), 404
        
        session = db.session.get(TasbihSession, session_id)
        if not session or session.user_id != user_id:
            return jsonify({'message': 'Oturum bulunamadı'}), 404
        
        session.count = final_count
        session.duration_seconds = duration_seconds
        session.ended_at = datetime.utcnow()
        
        db.session.commit()
        
        # Leaderboard'u güncelle
        user = db.session.get(User, user_id)
        if user:
            update_tasbih_leaderboard(user)
        
        return jsonify({
            'message': 'Oturum sonlandırıldı',
            'session': session.to_dict()
        }), 200
        
    except Exception as e:
        logger.error(f"Error ending tasbih session: {e}")
        db.session.rollback()
        return jsonify({'message': 'İşlem başarısız'}), 500


@tasbih_bp.route('/user/tasbih/stats', methods=['GET'])
@token_required
def get_tasbih_stats(current_user):
    """Kullanıcının tespih istatistiklerini getir"""
    try:
        user_id = getattr(request, 'user_id', None)
        if not user_id:
            return jsonify({'message': 'Kullanıcı bilgisi bulunamadı'}), 401
        
        tasbihs = UserTasbih.query.filter_by(user_id=user_id).all()
        sessions = TasbihSession.query.filter_by(user_id=user_id).order_by(
            TasbihSession.started_at.desc()
        ).limit(10).all()
        
        total_count = sum(t.total_count for t in tasbihs)
        total_sessions = TasbihSession.query.filter_by(user_id=user_id).count()
        
        return jsonify({
            'tasbihs': [t.to_dict() for t in tasbihs],
            'recentSessions': [s.to_dict() for s in sessions],
            'totalCount': total_count,
            'totalSessions': total_sessions,
        }), 200
        
    except Exception as e:
        logger.error(f"Error getting tasbih stats: {e}")
        return jsonify({'message': 'İstatistikler yüklenemedi'}), 500


def update_tasbih_leaderboard(user):
    """Tespih puanlarını leaderboard'a ekle"""
    try:
        # Kullanıcının toplam tespih sayısını al
        total_tasbih_count = db.session.query(
            db.func.sum(UserTasbih.total_count)
        ).filter_by(user_id=user.id).scalar() or 0
        
        # Leaderboard entry'yi al veya oluştur
        entry = LeaderboardEntry.query.filter_by(user_id=user.id).first()
        if not entry:
            entry = LeaderboardEntry(user_id=user.id)
            db.session.add(entry)
        
        # leaderboard.calculate_user_points ile aynı katsayı; farklı olursa puan her hesapta değişir
        entry.tasbih_points = int(float(total_tasbih_count) * 0.15)
        entry.tasbihs_completed = int(total_tasbih_count)
        
        # Toplam puanı yeniden hesapla
        entry.calculate_total_points()
        
        # Deneyim puanını güncelle
        entry.experience = entry.total_points
        entry.calculate_level()
        
        entry.last_updated = datetime.utcnow()
        db.session.commit()
        
        return entry
    except Exception as e:
        logger.error(f"Error updating tasbih leaderboard for user {user.id}: {e}")
        db.session.rollback()
        return None

