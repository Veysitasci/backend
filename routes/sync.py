"""
Batch Sync Routes - Toplu Senkronizasyon Endpoint'leri

Bu modül, mobil uygulamadan gelen toplu işlemleri işler.
Performans optimizasyonu için işlemler gruplandırılır ve tek seferde işlenir.
"""

from flask import Blueprint, request, jsonify
from datetime import datetime
import traceback

from backend.extensions import db
from backend.models.user import User, UserStats, UserActivityLog
from backend.models.tasbih import UserTasbih, TasbihSession
from backend.utils.decorators import token_required

sync_bp = Blueprint('sync', __name__)


def get_or_create_user_stats(user_id):
    """Kullanıcı istatistiklerini al veya oluştur"""
    stats = UserStats.query.filter_by(user_id=user_id).first()
    if not stats:
        stats = UserStats(user_id=user_id)
        db.session.add(stats)
    return stats


def get_or_create_daily_log(user_id, date=None):
    """Günlük aktivite logunu al veya oluştur"""
    if date is None:
        date = datetime.utcnow().date()
    
    log = UserActivityLog.query.filter_by(user_id=user_id, date=date).first()
    if not log:
        log = UserActivityLog(user_id=user_id, date=date)
        db.session.add(log)
    return log


@sync_bp.route('/batch', methods=['POST'])
@token_required
def process_batch(current_user):
    """
    Toplu işlem endpoint'i
    
    Request body:
    {
        "operations": [
            {
                "id": "unique-operation-id",
                "type": "track_tasbih",
                "data": {...},
                "timestamp": 1234567890
            },
            ...
        ]
    }
    
    Response:
    {
        "success": true,
        "processed": ["id1", "id2", ...],
        "failed": [{"id": "id3", "error": "..."}, ...],
        "stats": {
            "total": 10,
            "processed": 8,
            "failed": 2
        }
    }
    """
    try:
        data = request.get_json()
        
        if not data or 'operations' not in data:
            return jsonify({'error': 'operations listesi gerekli'}), 400
        
        operations = data['operations']
        
        if not isinstance(operations, list):
            return jsonify({'error': 'operations bir liste olmalı'}), 400
        
        if len(operations) == 0:
            return jsonify({
                'success': True,
                'processed': [],
                'failed': [],
                'stats': {'total': 0, 'processed': 0, 'failed': 0}
            })
        
        print(f"📦 [Batch Sync] Processing {len(operations)} operations for user {current_user.id}")
        
        processed = []
        failed = []
        
        # İstatistikleri bir kere al
        user_stats = get_or_create_user_stats(current_user.id)
        today = datetime.utcnow().date()
        daily_log = get_or_create_daily_log(current_user.id, today)
        
        # Aggregated values - birden fazla aynı tip işlemi birleştir
        aggregated = {
            'time_spent': 0,
            'tasbih_count': 0,
            'tasbih_points': 0,
            'quran_ayahs': 0,
            'quran_points': 0,
            'dua_count': 0,
            'dua_points': 0,
            'prayer_count': 0,
            'prayer_points': 0,
            'app_opens': 0,
        }
        
        # İşlemleri işle
        for op in operations:
            try:
                op_id = op.get('id', 'unknown')
                op_type = op.get('type')
                op_data = op.get('data', {})
                
                if not op_type:
                    failed.append({'id': op_id, 'error': 'type gerekli'})
                    continue
                
                # İşlem tipine göre değerleri topla
                if op_type == 'track_app_open':
                    aggregated['app_opens'] += 1
                
                elif op_type == 'track_time_spent':
                    aggregated['time_spent'] += op_data.get('seconds', 0)
                
                elif op_type == 'track_tasbih' or op_type == 'update_tasbih_count':
                    aggregated['tasbih_count'] += op_data.get('count', 0)
                    aggregated['tasbih_points'] += op_data.get('points', 0)
                    # Bireysel tespih kaydını güncelle
                    process_tasbih_update(op_data, current_user.id)
                
                elif op_type == 'track_quran':
                    aggregated['quran_ayahs'] += op_data.get('ayahCount', 0)
                    aggregated['quran_points'] += op_data.get('points', 0)
                
                elif op_type == 'track_dua':
                    aggregated['dua_count'] += 1
                    aggregated['dua_points'] += op_data.get('points', 0)
                
                elif op_type == 'track_prayer':
                    aggregated['prayer_count'] += 1
                    aggregated['prayer_points'] += op_data.get('points', 0)
                
                elif op_type == 'track_prayer':
                    aggregated['prayer_count'] += 1
                    aggregated['prayer_points'] += op_data.get('points', 0)
                
                elif op_type == 'end_tasbih_session':
                    # Oturum sonu - özel işlem
                    # Bu işlem için ayrı bir handler olabilir
                    pass
                
                elif op_type == 'update_hatim_cuz':
                    # Hatim güncellemesi - yüksek öncelikli, ayrı işle
                    if not process_hatim_update(op_data, current_user):
                        failed.append({'id': op_id, 'error': 'Hatim güncelleme başarısız'})
                        continue

                elif op_type == 'remove_hatim_user':
                    if not process_hatim_remove_user(op_data, current_user):
                        failed.append({'id': op_id, 'error': 'Katılımcı çıkarma başarısız'})
                        continue

                elif op_type == 'update_profile':
                    if not process_profile_update(op_data, current_user):
                        failed.append({'id': op_id, 'error': 'Profil güncelleme başarısız'})
                        continue

                elif op_type == 'update_settings':
                    if not process_settings_update(op_data, current_user):
                        failed.append({'id': op_id, 'error': 'Ayar güncelleme başarısız'})
                        continue
                
                else:
                    failed.append({'id': op_id, 'error': f'Bilinmeyen işlem tipi: {op_type}'})
                    continue
                
                processed.append(op_id)
                
            except Exception as e:
                print(f"❌ [Batch Sync] Error processing operation {op.get('id')}: {str(e)}")
                failed.append({'id': op.get('id', 'unknown'), 'error': str(e)})
        
        # Toplanan değerleri veritabanına yaz
        try:
            # Günlük ve aylık sayaçları sıfırla (gerekirse)
            user_stats.reset_daily_stats_if_needed()
            user_stats.reset_monthly_stats_if_needed()
            
            # UserStats güncelle
            if aggregated['app_opens'] > 0:
                user_stats.total_app_opens = (user_stats.total_app_opens or 0) + aggregated['app_opens']
                user_stats.daily_app_opens = (user_stats.daily_app_opens or 0) + aggregated['app_opens']
                user_stats.monthly_app_opens = (user_stats.monthly_app_opens or 0) + aggregated['app_opens']
            
            if aggregated['time_spent'] > 0:
                user_stats.total_time_spent = (user_stats.total_time_spent or 0) + aggregated['time_spent']
                user_stats.daily_time_spent = (user_stats.daily_time_spent or 0) + aggregated['time_spent']
                user_stats.monthly_time_spent = (user_stats.monthly_time_spent or 0) + aggregated['time_spent']
            
            if aggregated['tasbih_count'] > 0:
                user_stats.total_tasbih_count = (user_stats.total_tasbih_count or 0) + aggregated['tasbih_count']
                user_stats.daily_tasbih_count = (user_stats.daily_tasbih_count or 0) + aggregated['tasbih_count']
                user_stats.monthly_tasbih_count = (user_stats.monthly_tasbih_count or 0) + aggregated['tasbih_count']
                user_stats.total_points = (user_stats.total_points or 0) + aggregated['tasbih_points']
            
            if aggregated['quran_ayahs'] > 0:
                user_stats.quran_pages_read = (user_stats.quran_pages_read or 0) + aggregated['quran_ayahs']
                user_stats.total_quran_reads = (user_stats.total_quran_reads or 0) + aggregated['quran_ayahs']
                user_stats.daily_quran_reads = (user_stats.daily_quran_reads or 0) + aggregated['quran_ayahs']
                user_stats.monthly_quran_reads = (user_stats.monthly_quran_reads or 0) + aggregated['quran_ayahs']
                user_stats.total_points = (user_stats.total_points or 0) + aggregated['quran_points']
            
            if aggregated['dua_count'] > 0:
                user_stats.total_dua_reads = (user_stats.total_dua_reads or 0) + aggregated['dua_count']
                user_stats.daily_dua_reads = (user_stats.daily_dua_reads or 0) + aggregated['dua_count']
                user_stats.total_points = (user_stats.total_points or 0) + aggregated['dua_points']
            
            if aggregated['prayer_count'] > 0:
                user_stats.prayers_tracked = (user_stats.prayers_tracked or 0) + aggregated['prayer_count']
                user_stats.total_points = (user_stats.total_points or 0) + aggregated['prayer_points']
            
            # Daily log güncelle
            if aggregated['app_opens'] > 0:
                daily_log.app_opens = (daily_log.app_opens or 0) + aggregated['app_opens']
            
            if aggregated['time_spent'] > 0:
                daily_log.time_spent = (daily_log.time_spent or 0) + aggregated['time_spent']
            
            if aggregated['tasbih_count'] > 0:
                daily_log.tasbih_count = (daily_log.tasbih_count or 0) + aggregated['tasbih_count']
            
            if aggregated['quran_ayahs'] > 0:
                daily_log.quran_reads = (daily_log.quran_reads or 0) + aggregated['quran_ayahs']
            
            if aggregated['dua_count'] > 0:
                daily_log.dua_reads = (daily_log.dua_reads or 0) + aggregated['dua_count']
            
            if aggregated['prayer_count'] > 0:
                daily_log.prayers_tracked = (daily_log.prayers_tracked or 0) + aggregated['prayer_count']
            
            # Streak kontrolü
            check_and_update_streak(user_stats)
            
            # Değişiklikleri kaydet
            db.session.commit()
            
            print(f"✅ [Batch Sync] Committed aggregated values for user {current_user.id}")
            print(f"   - Time: +{aggregated['time_spent']}s")
            print(f"   - Tasbih: +{aggregated['tasbih_count']}")
            print(f"   - Quran: +{aggregated['quran_ayahs']} ayahs")
            print(f"   - Dua: +{aggregated['dua_count']}")
            print(f"   - Prayer: +{aggregated['prayer_count']}")
            
        except Exception as e:
            db.session.rollback()
            print(f"❌ [Batch Sync] Database commit error: {str(e)}")
            traceback.print_exc()
            # Tüm işlemleri başarısız olarak işaretle
            for op_id in processed:
                if op_id not in [f['id'] for f in failed]:
                    failed.append({'id': op_id, 'error': f'Database error: {str(e)}'})
            processed = []
        
        return jsonify({
            'success': True,
            'processed': processed,
            'failed': failed,
            'stats': {
                'total': len(operations),
                'processed': len(processed),
                'failed': len(failed)
            },
            'aggregated': aggregated  # Debug için
        })
        
    except Exception as e:
        print(f"❌ [Batch Sync] Error: {str(e)}")
        traceback.print_exc()
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


def process_tasbih_update(data, user_id):
    """Bireysel tespih kaydını güncelle veya oluştur"""
    tasbih_id = data.get('tasbihId') or data.get('zikirid')
    count = data.get('count', 0)
    
    if not tasbih_id or count <= 0:
        return False
        
    try:
        # tasbih_id string ise (subhanallah vb.), tasbih_type olarak kullan
        tasbih_type = str(tasbih_id)
        
        # Mevcut kaydı bul
        tasbih_record = UserTasbih.query.filter_by(user_id=user_id, tasbih_type=tasbih_type).first()
        
        if not tasbih_record:
            # Yeni kayıt oluştur (Varsayılan isimleri DEFAULT_TASBIHS'ten veya gelen veriden alabiliriz)
            # Şimdilik id'yi isim olarak kullanalım, frontend'den tasbihName gelirse onu kullanalım
            tasbih_name = data.get('tasbihName') or tasbih_type.capitalize()
            tasbih_record = UserTasbih(
                user_id=user_id,
                tasbih_type=tasbih_type,
                tasbih_name=tasbih_name,
                count=count,
                total_count=count,
                target=data.get('target', 33)
            )
            db.session.add(tasbih_record)
        else:
            # Mevcut kaydı güncelle
            tasbih_record.count += count
            tasbih_record.total_count += count
            if 'target' in data:
                tasbih_record.target = data['target']
            if 'tasbihName' in data:
                tasbih_record.tasbih_name = data['tasbihName']
                
        return True
    except Exception as e:
        print(f"❌ [Tasbih Sync] Error: {str(e)}")
        return False


def process_hatim_update(data, current_user=None):
    """
    Hatim güncelleme işlemini işle
    
    Bu fonksiyon buffered hatim işlemlerini backend'de uygular.
    Mobil tarafta optimistik güncelleme yapıldığı için burada sadece
    veritabanı güncellemesi yapılır.
    """
    from backend.models.hatim import Hatim, HatimPart
    from backend.models.user import User, UserStats
    
    hatim_id = data.get('hatimId')
    cuz_no = data.get('cuzNo')
    action = data.get('action')
    username = data.get('username')
    
    if not all([hatim_id, cuz_no, action, username]):
        print(f"❌ [Hatim Sync] Eksik veri: hatim_id={hatim_id}, cuz_no={cuz_no}, action={action}, username={username}")
        return False
    
    try:
        # Hatim'i bul
        hatim = db.session.get(Hatim, hatim_id)
        if not hatim:
            print(f"❌ [Hatim Sync] Hatim bulunamadı: {hatim_id}")
            return False
        
        # Cüz'ü bul
        part = HatimPart.query.filter_by(hatim_id=hatim_id, cuz_no=cuz_no).first()
        if not part:
            print(f"❌ [Hatim Sync] Cüz bulunamadı: hatim={hatim_id}, cuz={cuz_no}")
            return False
        
        now = datetime.utcnow()
        
        if action == "take":
            # Cüz'ün hala boş olup olmadığını kontrol et
            if part.durum != "Boş":
                print(f"⚠️ [Hatim Sync] Cüz zaten alınmış: hatim={hatim_id}, cuz={cuz_no}, durum={part.durum}")
                # Aynı kullanıcı mı kontrol et
                if part.atanan_kullanici == username:
                    return True  # Zaten bu kullanıcıya ait, sorun yok
                return False
            
            part.durum = "Ayrıldı"
            part.atanan_kullanici = username
            part.alinma_tarihi = now
            
        elif action == "cancel":
            # Kullanıcı kontrolü
            if part.atanan_kullanici != username:
                print(f"⚠️ [Hatim Sync] Yetkisiz iptal: hatim={hatim_id}, cuz={cuz_no}, owner={part.atanan_kullanici}, requester={username}")
                return False
            
            part.durum = "Boş"
            part.atanan_kullanici = None
            part.alinma_tarihi = None
            part.okunma_tarihi = None
            
        elif action == "complete":
            # Kullanıcı kontrolü
            if part.atanan_kullanici != username:
                print(f"⚠️ [Hatim Sync] Yetkisiz tamamlama: hatim={hatim_id}, cuz={cuz_no}, owner={part.atanan_kullanici}, requester={username}")
                return False
            
            part.durum = "Okundu"
            part.okunma_tarihi = now
            
            # Kullanıcı istatistiklerini güncelle
            db_user = User.query.filter_by(username=username).first()
            if db_user:
                db_user.total_reads = (db_user.total_reads or 0) + 1
                
                # Hatim tamamlanma kontrolü
                all_parts = HatimPart.query.filter_by(hatim_id=hatim_id).all()
                completed_parts = [p for p in all_parts if p.durum == "Okundu"]
                
                if len(completed_parts) == 30:
                    # Hatim tamamlandı!
                    participants = set([p.atanan_kullanici for p in all_parts if p.atanan_kullanici])
                    if participants:
                        users = User.query.filter(User.username.in_(participants)).all()
                        user_map = {u.username: u for u in users}
                        user_ids = [u.id for u in users]
                        
                        stats_list = UserStats.query.filter(UserStats.user_id.in_(user_ids)).all() if user_ids else []
                        stats_map = {s.user_id: s for s in stats_list}
                        
                        for participant_username in participants:
                            participant_user = user_map.get(participant_username)
                            if participant_user:
                                user_stats = stats_map.get(participant_user.id)
                                if user_stats:
                                    user_stats.hatim_completed = (user_stats.hatim_completed or 0) + 1
                                else:
                                    new_stats = UserStats(user_id=participant_user.id, hatim_completed=1)
                                    db.session.add(new_stats)
                    
                    print(f"🎉 [Hatim Sync] Hatim tamamlandı: {hatim_id}")

        elif action == "clear":
            # Clear: Hatim sahibi cüzü boşaltıyor
            # Sync'te yetki kontrolü current_user üzerinden yapılır
            if current_user:
                hatim_obj = db.session.get(Hatim, hatim_id)
                if hatim_obj and current_user.username != hatim_obj.olusturan:
                    print(f"⚠️ [Hatim Sync] Yetkisiz clear: hatim={hatim_id}, owner={hatim_obj.olusturan}, requester={current_user.username}")
                    return False
            
            part.durum = "Boş"
            part.atanan_kullanici = None
            part.alinma_tarihi = None
            part.okunma_tarihi = None
        else:
            print(f"❌ [Hatim Sync] Bilinmeyen action: {action}")
            return False
        
        # Hatim'in son_guncelleme zamanını güncelle
        hatim.son_guncelleme = now
        
        # NOT: Commit burada yapılmıyor, batch işleminin sonunda yapılacak
        print(f"✅ [Hatim Sync] İşlem başarılı: hatim={hatim_id}, cuz={cuz_no}, action={action}, user={username}")
        return True
        
    except Exception as e:
        print(f"❌ [Hatim Sync] Hata: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


def process_hatim_remove_user(data, current_user=None):
    """Hatim katılımcısını çıkart"""
    from backend.models.hatim import Hatim, HatimPart, HatimJoinRequest

    hatim_id = data.get('hatimId')
    username = data.get('username')

    if not hatim_id or not username:
        print(f"❌ [Hatim Sync] remove-user eksik veri: hatim_id={hatim_id}, username={username}")
        return False

    try:
        hatim = db.session.get(Hatim, hatim_id)
        if not hatim:
            print(f"❌ [Hatim Sync] Hatim bulunamadı: {hatim_id}")
            return False

        # Yetki kontrolü: sadece oluşturan
        if current_user and current_user.username != hatim.olusturan:
            print(f"⚠️ [Hatim Sync] Yetkisiz çıkarma: owner={hatim.olusturan}, requester={current_user.username}")
            return False

        parts = HatimPart.query.filter_by(hatim_id=hatim_id, atanan_kullanici=username).all()
        if not parts:
            print(f"⚠️ [Hatim Sync] Kullanıcıya ait cüz yok: {username}")
            return False

        for p in parts:
            p.durum = "Boş"
            p.atanan_kullanici = None
            p.alinma_tarihi = None
            p.okunma_tarihi = None

        # Katılım isteğini reddet (varsa)
        join_request = HatimJoinRequest.query.filter_by(
            hatim_id=hatim_id,
            username=username,
            status="approved"
        ).first()
        if join_request:
            join_request.status = "rejected"
            join_request.responded_at = datetime.utcnow()

        hatim.son_guncelleme = datetime.utcnow()
        print(f"✅ [Hatim Sync] Katılımcı çıkarıldı: {username} from {hatim_id}")
        return True
    except Exception as e:
        print(f"❌ [Hatim Sync] remove-user hata: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


def process_profile_update(data, current_user=None):
    """Profil alanlarını güncelle"""
    from backend.models.user import User, UserStats
    from datetime import date

    if not current_user:
        print("❌ [Profile Sync] current_user yok")
        return False

    profile = data.get('profile') or {}
    try:
        # Basit alan setleri (varsa güncelle)
        field_map = {
            'firstName': 'first_name',
            'lastName': 'last_name',
            'bio': 'bio',
            'location': 'location',
            'username': 'username',
            'email': 'email',
            'university': 'university',
            'faculty': 'faculty',
            'department': 'department',
            'studentNo': 'student_no',
            'classYear': 'class_year',
            'privateProfile': 'private_profile',
            'emailNotificationsEnabled': 'email_notifications_enabled',
            'profileImageColor': 'profile_image_color',
        }

        # UserStats güncellemesi gerekecek mi?
        privacy_changed = 'privateProfile' in profile
        
        for key, column in field_map.items():
            if key in profile:
                setattr(current_user, column, profile[key])

        # Eğer gizlilik değiştiyse UserStats.is_private'i de güncelle
        if privacy_changed:
            user_stats = UserStats.query.filter_by(user_id=current_user.id).first()
            if user_stats:
                user_stats.is_private = bool(profile['privateProfile'])
                # İstatistiki gizlilik ayarlarını da ana profile göre güncelle (isteğe bağlı)
                # user_stats.is_name_visible = not user_stats.is_private
                print(f"✅ [Profile Sync] UserStats.is_private senkronize edildi: {user_stats.is_private}")

        # Tarih parse
        if profile.get('birthDate'):
            try:
                current_user.birth_date = date.fromisoformat(profile['birthDate'][:10])
            except Exception:
                pass

        current_user.updated_at = datetime.utcnow()
        print(f"✅ [Profile Sync] Profil güncellendi: user={current_user.id}")
        return True
    except Exception as e:
        print(f"❌ [Profile Sync] Hata: {str(e)}")
        traceback.print_exc()
        return False


def process_settings_update(data, current_user=None):
    """Ayar güncelle"""
    if not current_user:
        print("❌ [Settings Sync] current_user yok")
        return False

    settings = data.get('settings') or {}
    try:
        if 'emailNotificationsEnabled' in settings:
            current_user.email_notifications_enabled = settings['emailNotificationsEnabled']

        current_user.updated_at = datetime.utcnow()
        print(f"✅ [Settings Sync] Ayarlar güncellendi: user={current_user.id}")
        return True
    except Exception as e:
        print(f"❌ [Settings Sync] Hata: {str(e)}")
        traceback.print_exc()
        return False


def check_and_update_streak(user_stats):
    """Streak (seri) kontrolü yap ve güncelle"""
    today = datetime.utcnow().date()
    
    if user_stats.last_activity_date:
        last_date = user_stats.last_activity_date
        if isinstance(last_date, datetime):
            last_date = last_date.date()
        
        days_diff = (today - last_date).days
        
        if days_diff == 1:
            # Ardışık gün - streak'i artır
            user_stats.current_streak = (user_stats.current_streak or 0) + 1
        elif days_diff > 1:
            # Streak kırıldı
            user_stats.current_streak = 1
        # days_diff == 0: Aynı gün, değişiklik yapma
    else:
        user_stats.current_streak = 1
    
    # Max streak güncelle (longest_streak olarak)
    if (user_stats.current_streak or 0) > (user_stats.longest_streak or 0):
        user_stats.longest_streak = user_stats.current_streak
    
    user_stats.last_activity_date = today


@sync_bp.route('/status', methods=['GET'])
@token_required
def get_sync_status(current_user):
    """Senkronizasyon durumunu döndür"""
    user_stats = get_or_create_user_stats(current_user.id)
    
    return jsonify({
        'success': True,
        'lastActivity': user_stats.last_activity_date.isoformat() if user_stats.last_activity_date else None,
        'totalPoints': user_stats.total_points or 0,
        'currentStreak': user_stats.current_streak or 0,
    })
