# -*- coding: utf-8 -*-
"""
Leaderboard Routes - Liderlik tablosu ve puanlama sistemi
"""
from flask import Blueprint, request, jsonify
from backend.extensions import db
from backend.models.leaderboard import LeaderboardEntry, LeaderboardHistory
from backend.models.user import User, UserStats
from backend.models.event import EventParticipant
from backend.models.hatim import HatimPart
from backend.models.tasbih import UserTasbih
from backend.models.question import Question, QuestionComment
from backend.utils.decorators import token_required
from datetime import datetime, date, timedelta
from sqlalchemy import func, desc
import logging

logger = logging.getLogger(__name__)
leaderboard_bp = Blueprint('leaderboard_bp', __name__, url_prefix='/api')


def calculate_user_points(user):
    """Kullanıcının puanlarını hesapla ve güncelle"""
    try:
        # Mevcut entry'yi al veya oluştur
        # Deadlock'u önlemek için user_id'ye göre sıralı işlem yapıyoruz
        # PostgreSQL için SELECT FOR UPDATE, SQLite için normal query
        try:
            entry = LeaderboardEntry.query.filter_by(user_id=user.id).with_for_update(nowait=False).first()
        except Exception:
            # SQLite veya with_for_update desteklemeyen DB için fallback
            entry = LeaderboardEntry.query.filter_by(user_id=user.id).first()
        
        if not entry:
            entry = LeaderboardEntry(user_id=user.id)
            db.session.add(entry)
        
        # İstatistikleri al
        stats = UserStats.query.filter_by(user_id=user.id).first()
        
        # --- PUAN HESAPLAMA (Scoring Algorithm) ---
        
        # 1. Okuma Puanları (Kuran + Dua)
        # Kuran: Sayfa başı 20 puan
        quran_pages = (stats.quran_pages_read if stats else 0) or 0
        quran_score = quran_pages * 20
        # Dua: Adet başı 15 puan
        dua_count = (stats.total_dua_reads if stats else 0) or 0
        dua_score = dua_count * 15
        
        # Legacy: total_reads (User modelinde) eğer UserStats yoksa fallback
        if not stats and user.total_reads:
             quran_score = (user.total_reads or 0) * 20
             
        entry.reading_points = quran_score + dua_score
        
        # 2. Seri ve Süreklilik Puanları (Streak + Time)
        # Streak: Gün x 5 puan
        streak_val = (user.streak_count or 0)
        streak_score = streak_val * 5
        entry.current_streak = streak_val
        
        # Time Spent: 5 dakikada 1 puan (300 saniye)
        time_spent_seconds = (stats.total_time_spent if stats else 0) or 0
        time_score = time_spent_seconds // 300
        
        entry.streak_points = streak_score + time_score
        
        # 3. Aktivite ve İbadet Puanları (Etkinlik + Namaz + Kaza)
        # Etkinlik: 250 puan
        activities_count = (
            db.session.query(func.count(EventParticipant.id))
            .filter(EventParticipant.user_id == user.id)
            .scalar()
            or 0
        )
        activity_base_score = activities_count * 250
        entry.activities_joined = activities_count
        
        # Namaz: Vakit başı 100 puan (vaktinde)
        namaz_count = (stats.prayers_on_time if stats else 0) or 0
        namaz_score = namaz_count * 100
        
        # Kaza: Vakit başı 50 puan
        kaza_count = (stats.qada_prayers_completed if stats else 0) or 0
        kaza_score = kaza_count * 50
        
        entry.activity_points = activity_base_score + namaz_score + kaza_score
        
        # 4. Hatim Puanları (Cüz başı 500 puan)
        hatim_parts = HatimPart.query.filter_by(
            atanan_kullanici=user.username,
            durum='Okundu'
        ).count()
        entry.hatims_completed = hatim_parts
        entry.hatim_points = hatim_parts * 500
        
        # 5. Forum Puanları (Soru 10, Yorum 15)
        forum_questions_count = Question.query.filter_by(
            user_id=user.id,
            is_deleted=False
        ).count()
        forum_comments_count = QuestionComment.query.filter_by(
            user_id=user.id,
            is_deleted=False
        ).count()
        entry.forum_questions = forum_questions_count
        entry.forum_comments = forum_comments_count
        entry.forum_points = (forum_questions_count * 10) + (forum_comments_count * 15)
        
        # 6. Tesbih Puanları (Zikir başı 0.15 puan -> 33'lük tesbih 5 puan)
        total_tasbih_count = UserTasbih.query.filter_by(user_id=user.id).with_entities(
            db.func.sum(UserTasbih.total_count)
        ).scalar() or 0
        entry.tasbihs_completed = int(total_tasbih_count)
        # 0.15 ile çarp
        entry.tasbih_points = int(float(total_tasbih_count) * 0.15)
        
        # Toplam puanı hesapla (Model metodunu çağırarak)
        entry.calculate_total_points()
        
        # Deneyim puanı güncellemeleri
        entry.experience = entry.total_points
        old_level = entry.level
        entry.calculate_level()
        level_up = entry.level > old_level
        
        entry.last_updated = datetime.utcnow()
        db.session.flush()
        
        return entry, level_up
    except Exception as e:
        logger.error(f"Error calculating points for user {user.id}: {e}")
        # Session'ı rollback et ama exception'ı tekrar fırlatma
        try:
            db.session.rollback()
        except:
            pass
        return None, False


def update_leaderboard_ranks():
    """Tüm kullanıcıların sıralamasını güncelle"""
    try:
        # Tüm entry'leri toplam puana göre sırala
        # Deadlock'u önlemek için id'ye göre de sırala (deterministic order)
        entries = LeaderboardEntry.query.order_by(
            desc(LeaderboardEntry.total_points),
            LeaderboardEntry.user_id  # Deterministic ordering
        ).all()
        
        for index, entry in enumerate(entries, start=1):
            # None değerlerini 0'a çevir
            if entry.rank is None:
                entry.rank = 0
            if entry.previous_rank is None:
                entry.previous_rank = 0
            
            # Önceki sıralamayı kaydet
            if entry.rank == 0:
                entry.previous_rank = 0
            else:
                entry.previous_rank = entry.rank
            
            # Yeni sıralamayı ata
            entry.rank = index
        
        db.session.commit()
        logger.info(f"Leaderboard ranks updated for {len(entries)} users")
    except Exception as e:
        logger.error(f"Error updating leaderboard ranks: {e}")
        try:
            db.session.rollback()
        except:
            pass


@leaderboard_bp.route('/leaderboard', methods=['GET'])
def get_leaderboard():
    """Liderlik tablosunu getir - Cache ile optimize edildi"""
    max_retries = 3
    retry_count = 0
    
    while retry_count < max_retries:
        try:
            limit = request.args.get('limit', 50, type=int)
            period = request.args.get('period', 'all')  # 'all', 'weekly', 'monthly'
            force_update = request.args.get('force_update', 'false').lower() == 'true'
            
            # Cache kontrolü: Son güncellemeden 5 dakika geçmediyse direkt döndür
            # Bu performansı 10x artırır
            if not force_update:
                # En son güncellenen entry'yi kontrol et
                last_entry = LeaderboardEntry.query.order_by(desc(LeaderboardEntry.last_updated)).first()
                if last_entry and last_entry.last_updated:
                    time_since_update = datetime.utcnow() - last_entry.last_updated
                    # 5 dakikadan az geçtiyse cache'den döndür
                    if time_since_update.total_seconds() < 300:  # 5 dakika
                        logger.info(f"📦 [Leaderboard] Using cache (last updated: {time_since_update.total_seconds():.0f}s ago)")
                        # Direkt leaderboard'u getir, güncelleme yapma
                        query = LeaderboardEntry.query.order_by(desc(LeaderboardEntry.total_points))
                        
                        if period == 'weekly':
                            week_start = date.today() - timedelta(days=date.today().weekday())
                            query = query.filter(LeaderboardEntry.last_updated >= datetime.combine(week_start, datetime.min.time()))
                        elif period == 'monthly':
                            month_start = date.today().replace(day=1)
                            query = query.filter(LeaderboardEntry.last_updated >= datetime.combine(month_start, datetime.min.time()))
                        
                        entries = query.limit(limit).all()
                        
                        # Kullanıcı bilgilerini ekle
                        result = []
                        for entry in entries:
                            user = db.session.get(User, entry.user_id)
                            if not user:
                                continue
                            
                            user_stats = UserStats.query.filter_by(user_id=user.id).first()
                            is_private = user.private_profile or (user_stats and user_stats.is_private)
                            
                            entry_dict = entry.to_dict()
                            if is_private:
                                entry_dict['user'] = {
                                    'id': user.id,
                                    'username': f"Kullanıcı{user.id}",
                                    'firstName': None,
                                    'lastName': None,
                                    'fullName': f"Kullanıcı{user.id}",
                                    'profileImage': None,
                                    'university': None,
                                    'isPrivate': True,
                                }
                            else:
                                entry_dict['user'] = {
                                    'id': user.id,
                                    'username': user.username,
                                    'firstName': user.first_name,
                                    'lastName': user.last_name,
                                    'fullName': f"{user.first_name or ''} {user.last_name or ''}".strip() or user.username,
                                    'profileImage': user.profile_image,
                                    'university': user.university,
                                    'isPrivate': False,
                                }
                            result.append(entry_dict)
                        
                        return jsonify({
                            'leaderboard': result,
                            'total': len(result),
                            'period': period,
                            'cached': True,
                        }), 200
            
            # Cache süresi dolmuş veya force_update=true - Güncelleme yap
            logger.info("🔄 [Leaderboard] Updating all user points...")
            
            # Önce tüm kullanıcıların puanlarını güncelle
            # Deadlock'u önlemek için user_id'ye göre sırala
            users = User.query.filter_by(is_active=True).order_by(User.id).all()
            
            # Batch update: Her 10 kullanıcı için bir commit (daha hızlı)
            batch_size = 10
            for i, user in enumerate(users):
                try:
                    entry, _ = calculate_user_points(user)
                    if not entry:
                        logger.warning(f"Failed to calculate points for user {user.id}, skipping...")
                        continue
                    
                    # Her 10 kullanıcıda bir commit (performans için)
                    if (i + 1) % batch_size == 0:
                        try:
                            db.session.commit()
                            logger.debug(f"Batch commit: {i + 1}/{len(users)} users processed")
                        except Exception as batch_error:
                            db.session.rollback()
                            logger.warning(f"Batch commit error, continuing...: {batch_error}")
                except Exception as user_error:
                    logger.warning(f"Error processing user {user.id}: {user_error}")
                    db.session.rollback()
                    continue
            
            # Son batch'i commit et
            try:
                db.session.commit()
            except Exception as final_error:
                db.session.rollback()
                logger.error(f"Final commit error: {final_error}")
            
            # Sıralamayı güncelle
            update_leaderboard_ranks()
            
            # Liderlik tablosunu getir
            query = LeaderboardEntry.query.order_by(desc(LeaderboardEntry.total_points))
            
            if period == 'weekly':
                # Bu hafta
                week_start = date.today() - timedelta(days=date.today().weekday())
                query = query.filter(LeaderboardEntry.last_updated >= datetime.combine(week_start, datetime.min.time()))
            elif period == 'monthly':
                # Bu ay
                month_start = date.today().replace(day=1)
                query = query.filter(LeaderboardEntry.last_updated >= datetime.combine(month_start, datetime.min.time()))
            
            entries = query.limit(limit).all()
            
            # Kullanıcı bilgilerini ekle
            result = []
            for entry in entries:
                user = db.session.get(User, entry.user_id)
                if not user:
                    continue
                
                # Gizlilik kontrolü - private_profile veya is_private ise sadece "Kullanıcı..." göster
                user_stats = UserStats.query.filter_by(user_id=user.id).first()
                is_private = user.private_profile or (user_stats and user_stats.is_private)
                
                entry_dict = entry.to_dict()
                if is_private:
                    # Tamamen gizli - superadmin bile göremez
                    entry_dict['user'] = {
                        'id': user.id,
                        'username': f"Kullanıcı{user.id}",
                        'firstName': None,
                        'lastName': None,
                        'fullName': f"Kullanıcı{user.id}",
                        'profileImage': None,
                        'university': None,
                        'isPrivate': True,
                    }
                else:
                    entry_dict['user'] = {
                        'id': user.id,
                        'username': user.username,
                        'firstName': user.first_name,
                        'lastName': user.last_name,
                        'fullName': f"{user.first_name or ''} {user.last_name or ''}".strip() or user.username,
                        'profileImage': user.profile_image,
                        'university': user.university,
                        'isPrivate': False,
                    }
                result.append(entry_dict)
            
            return jsonify({
                'leaderboard': result,
                'total': len(result),
                'period': period,
            }), 200
            
        except Exception as e:
            error_str = str(e).lower()
            # Deadlock veya lock timeout hatası ise retry yap
            if ('deadlock' in error_str or 'lock' in error_str or 'timeout' in error_str) and retry_count < max_retries - 1:
                retry_count += 1
                logger.warning(f"Deadlock detected, retrying ({retry_count}/{max_retries})...")
                db.session.rollback()
                import time
                time.sleep(0.1 * retry_count)  # Exponential backoff
                continue
            else:
                logger.error(f"Error getting leaderboard: {e}")
                import traceback
                logger.error(traceback.format_exc())
                db.session.rollback()
                return jsonify({'message': 'Liderlik tablosu yüklenemedi'}), 500
    
    # Max retries exceeded
    logger.error("Max retries exceeded for leaderboard")
    db.session.rollback()
    return jsonify({'message': 'Liderlik tablosu yüklenemedi (deadlock)'}), 500


@leaderboard_bp.route('/leaderboard/user/<int:user_id>', methods=['GET'])
def get_user_leaderboard(user_id):
    """Belirli bir kullanıcının liderlik tablosu bilgilerini getir - Optimize edildi"""
    try:
        user = db.session.get(User, user_id)
        if not user:
            return jsonify({'message': 'Kullanıcı bulunamadı'}), 404
        
        force_update = request.args.get('force_update', 'false').lower() == 'true'
        
        # Mevcut entry'yi kontrol et
        entry = LeaderboardEntry.query.filter_by(user_id=user_id).first()
        
        # Cache kontrolü: Entry varsa ve 2 dakikadan az geçtiyse direkt döndür
        if entry and entry.last_updated and not force_update:
            time_since_update = datetime.utcnow() - entry.last_updated
            if time_since_update.total_seconds() < 120:  # 2 dakika
                logger.info(f"📦 [User Leaderboard] Using cache for user {user_id}")
                # Rank'ı hesapla (sadece bu kullanıcı için - hızlı)
                # Kaç kişinin daha yüksek puanı var sayarak rank hesapla
                higher_count = LeaderboardEntry.query.filter(
                    LeaderboardEntry.total_points > entry.total_points
                ).count()
                entry.rank = higher_count + 1
                level_up = False
            else:
                # Cache süresi dolmuş - sadece bu kullanıcıyı güncelle
                logger.info(f"🔄 [User Leaderboard] Updating user {user_id} points...")
                entry, level_up = calculate_user_points(user)
                if not entry:
                    return jsonify({'message': 'Puan hesaplanamadı'}), 500
                # Tek kullanıcı için commit
                try:
                    db.session.commit()
                except Exception as commit_error:
                    db.session.rollback()
                    logger.error(f"Error committing user leaderboard: {commit_error}")
                    return jsonify({'message': 'Güncelleme başarısız'}), 500
                # Rank'ı hesapla (tüm leaderboard'u güncellemeden)
                higher_count = LeaderboardEntry.query.filter(
                    LeaderboardEntry.total_points > entry.total_points
                ).count()
                entry.rank = higher_count + 1
                db.session.commit()
        else:
            # Entry yok veya force_update - Hesapla
            logger.info(f"🔄 [User Leaderboard] Calculating points for new user {user_id}...")
            entry, level_up = calculate_user_points(user)
            if not entry:
                return jsonify({'message': 'Puan hesaplanamadı'}), 500
            # Tek kullanıcı için commit
            try:
                db.session.commit()
            except Exception as commit_error:
                db.session.rollback()
                logger.error(f"Error committing user leaderboard: {commit_error}")
                return jsonify({'message': 'Güncelleme başarısız'}), 500
            # Rank'ı hesapla (tüm leaderboard'u güncellemeden - çok daha hızlı)
            higher_count = LeaderboardEntry.query.filter(
                LeaderboardEntry.total_points > entry.total_points
            ).count()
            entry.rank = higher_count + 1
            db.session.commit()
        
        # Entry zaten elimizde, tekrar almaya gerek yok
        
        # Gizlilik kontrolü
        user_stats = UserStats.query.filter_by(user_id=user_id).first()
        is_private = user.private_profile or (user_stats and user_stats.is_private)
        
        entry_dict = entry.to_dict()
        if is_private:
            # Tamamen gizli - superadmin bile göremez
            entry_dict['user'] = {
                'id': user.id,
                'username': f"Kullanıcı{user.id}",
                'firstName': None,
                'lastName': None,
                'fullName': f"Kullanıcı{user.id}",
                'profileImage': None,
                'isPrivate': True,
            }
        else:
            entry_dict['user'] = {
                'id': user.id,
                'username': user.username,
                'firstName': user.first_name,
                'lastName': user.last_name,
                'fullName': f"{user.first_name or ''} {user.last_name or ''}".strip() or user.username,
                'profileImage': user.profile_image,
                'isPrivate': False,
            }
        entry_dict['levelUp'] = level_up
        
        return jsonify(entry_dict), 200
        
    except Exception as e:
        logger.error(f"Error getting user leaderboard: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return jsonify({'message': 'Kullanıcı liderlik bilgisi yüklenemedi'}), 500


@leaderboard_bp.route('/leaderboard/update', methods=['POST'])
@token_required
def update_user_leaderboard(current_user):
    """Kullanıcının liderlik tablosu bilgilerini güncelle (otomatik çağrılır)"""
    try:
        user_id = getattr(request, 'user_id', None)
        if not user_id:
            return jsonify({'message': 'Kullanıcı bilgisi bulunamadı'}), 401
        
        user = db.session.get(User, user_id)
        if not user:
            return jsonify({'message': 'Kullanıcı bulunamadı'}), 404
        
        # Puanları hesapla
        entry, level_up = calculate_user_points(user)
        if not entry:
            return jsonify({'message': 'Puan hesaplanamadı'}), 500
        
        # Sıralamayı güncelle
        update_leaderboard_ranks()
        
        # Güncel entry'yi tekrar al
        entry = LeaderboardEntry.query.filter_by(user_id=user_id).first()
        
        return jsonify({
            'message': 'Liderlik tablosu güncellendi',
            'entry': entry.to_dict(),
            'levelUp': level_up,
        }), 200
        
    except Exception as e:
        logger.error(f"Error updating user leaderboard: {e}")
        import traceback
        logger.error(traceback.format_exc())
        db.session.rollback()
        return jsonify({'message': 'Güncelleme başarısız'}), 500


@leaderboard_bp.route('/leaderboard/history', methods=['GET'])
def get_leaderboard_history():
    """Liderlik tablosu geçmişini getir"""
    try:
        period_type = request.args.get('period', 'weekly')  # 'weekly', 'monthly', 'yearly'
        limit = request.args.get('limit', 10, type=int)
        
        # Son N dönemin geçmişini getir
        history = LeaderboardHistory.query.filter_by(
            period_type=period_type
        ).order_by(desc(LeaderboardHistory.period_start)).limit(limit).all()
        
        result = [h.to_dict() for h in history]
        
        return jsonify({
            'history': result,
            'periodType': period_type,
        }), 200
        
    except Exception as e:
        logger.error(f"Error getting leaderboard history: {e}")
        return jsonify({'message': 'Geçmiş yüklenemedi'}), 500

