from flask import Blueprint, request, jsonify
from backend.utils.validators import check_and_assign_badges
from backend.models.hatim import Hatim, HatimPart, HatimJoinRequest, HatimJoinRequest
from backend.extensions import db, decode_token
from backend.models.guest import GuestProfile
from backend.models.user import User, UserStats
from backend.utils.helpers import generate_hatim_id
import jwt
from datetime import datetime, timezone
from backend.config import Config


SECRET_KEY = Config.SECRET_KEY

hatim_bp = Blueprint('hatim_bp', __name__, url_prefix='/api')

@hatim_bp.route("/hatims", methods=["GET"])
def get_hatims():
    try:
        pass

        user_identifier = request.headers.get("X-User-Identifier", "")
        token = request.headers.get("Authorization")

        # Token'dan kullanıcı bilgisini al
        logged_in_username = None
        if token:
            try:
                token_clean = token[7:] if token.startswith("Bearer ") else token
                payload = decode_token(token_clean)
                user_id = int(payload["sub"])
                user = db.session.get(User, user_id)
                if user:
                    logged_in_username = user.username
                    pass
            except:
                pass

        # Misafir kullanıcı kontrolü
        if not token and not user_identifier:
            # Eğer tanımlayıcı yoksa sadece halka açık olanları getir
            hatims = Hatim.query.filter_by(gizli=False).all()
        elif logged_in_username:
            #  GİRİŞ YAPMIŞ KULLANICI İÇİN:
            # 1. Tüm genel (açık) hatimleri getir
            # 2. Kullanıcının kendi oluşturduğu TÜM hatimleri getir (gizli dahil)

            pass

            # Tüm genel (açık) hatimler
            public_hatims = Hatim.query.filter_by(gizli=False).all()

            # Kullanıcının oluşturduğu TÜM hatimler (gizli + açık)
            user_created_hatims = Hatim.query.filter_by(
                olusturan=logged_in_username
            ).all()

            # Birleştir ve unique yap (çünkü kullanıcı hem genel hem kendi hatimlerinde olabilir)
            all_hatims_dict = {}

            for hatim in public_hatims:
                all_hatims_dict[hatim.id] = hatim

            for hatim in user_created_hatims:
                all_hatims_dict[hatim.id] = hatim

            hatims = list(all_hatims_dict.values())

            pass
            pass
            pass

        elif user_identifier:
            #  MİSAFİR KULLANICI İÇİN:
            # 1. Sadece cüz aldığı hatimleri göster
            # 2. Kendi oluşturduğu hatimleri göster
            # 3. Üstüne tüm genel (halka açık) hatimleri de ekle - USER REQUEST
            participated_hatim_ids = (
                db.session.query(HatimPart.hatim_id)
                .filter(HatimPart.atanan_kullanici_id == user_identifier)
                .distinct()
            )

            # Katıldığı hatimler VEYA oluşturduğu hatimler VEYA gizli olmayan (herkese açık) hatimler
            hatims = Hatim.query.filter(
                (Hatim.id.in_(participated_hatim_ids)) | 
                (Hatim.olusturan_identifier == user_identifier) |
                (Hatim.gizli == False)
            ).all()

            pass

        # Verimlilik için boş cüz sayılarını bir kerede hesaplayalım
        empty_counts = {}
        for h in hatims:
            # Not: Relationship olmadığı için manuel query yapıyoruz ama per-hatim query yerine
            # ileride subquery or join kullanılabilir. Şimdilik mevcut mantığı biraz toparlayalım.
            count = db.session.query(db.func.count(HatimPart.id)).filter_by(
                hatim_id=h.id, durum="Boş"
            ).scalar()
            empty_counts[h.id] = count or 0

        # Sadece herkese açık hatimleri sırala
        public_hatims_list = [h for h in hatims if not h.gizli]
        private_hatims_list = [h for h in hatims if h.gizli]
        
        # Herkese açık hatimleri sırala: En az kalan cüz en üstte
        public_hatims_list.sort(
            key=lambda x: (empty_counts.get(x.id, 0), x.olusturulma_tarihi)
        )
        
        # Gizli hatimleri son güncelleme tarihine göre sırala
        private_hatims_list.sort(
            key=lambda x: x.son_guncelleme or x.olusturulma_tarihi, reverse=True
        )
        
        # Birleştir: Önce herkese açık (sıralanmış), sonra gizli
        hatims = public_hatims_list + private_hatims_list

        # JSON'a dönüştür
        result = []
        for hatim in hatims:
            # Cüzleri manuel query ile al (relationship kaldırıldı)
            cuzler = HatimPart.query.filter_by(hatim_id=hatim.id).order_by(HatimPart.cuz_no).all()
            
            # Boş cüz sayısını hesapla (leaderboard için)
            empty_cuz_count = sum(1 for cuz in cuzler if cuz.durum == "Boş")
            
            # Katılımcıları ve cüzleri gizlilik ayarlarına göre filtrele
            from backend.models.user import UserStats
            
            katilimcilar_list = []
            filtered_cuzler = []
            
            for cuz in cuzler:
                cuz_dict = cuz.to_dict()
                
                if cuz.atanan_kullanici:
                    # Kullanıcıyı bul ve gizlilik kontrolü yap
                    user = User.query.filter_by(username=cuz.atanan_kullanici).first()
                    if user:
                        user_stats = UserStats.query.filter_by(user_id=user.id).first()
                        is_private = user.private_profile or (user_stats and user_stats.is_private)
                        if is_private:
                            # Tamamen gizli - sadece "Kullanıcı..." göster
                            cuz_dict['atanan_kullanici'] = f"Kullanıcı{user.id}"
                            if f"Kullanıcı{user.id}" not in katilimcilar_list:
                                katilimcilar_list.append(f"Kullanıcı{user.id}")
                        else:
                            if cuz.atanan_kullanici not in katilimcilar_list:
                                katilimcilar_list.append(cuz.atanan_kullanici)
                
                filtered_cuzler.append(cuz_dict)
            
            hatim_dict = {
                "id": hatim.id,
                "isim": hatim.isim,
                "olusturan": hatim.olusturan,
                "olusturulmaTarihi": hatim.olusturulma_tarihi.isoformat(),
                "sonGuncelleme": (
                    hatim.son_guncelleme.isoformat()
                    if hatim.son_guncelleme
                    else hatim.olusturulma_tarihi.isoformat()
                ),
                "gizli": hatim.gizli,
                "cuzler": filtered_cuzler,
                "katilimcilar": list(set(katilimcilar_list)),
                "emptyCuzCount": empty_cuz_count,  # Leaderboard için
            }
            result.append(hatim_dict)

        return jsonify(result), 200

    except Exception as e:
        return jsonify({"message": "Hatimler yüklenirken hata oluştu"}), 500


@hatim_bp.route("/user/hatims", methods=["GET"])
def get_user_hatims():
    try:
        user_identifier = request.headers.get("X-User-Identifier", "")

        if not user_identifier:
            return jsonify({"message": "Kullanıcı kimliği gerekli"}), 400

        # Kullanıcının cüz aldığı hatim ID'lerini bul
        user_hatim_ids = (
            db.session.query(HatimPart.hatim_id)
            .filter(HatimPart.atanan_kullanici == user_identifier)
            .distinct()
        )

        # Bu ID'lere sahip tüm hatimleri getir (gizli olanlar dahil)
        hatims = (
            Hatim.query.filter(Hatim.id.in_(user_hatim_ids))
            .order_by(Hatim.olusturulma_tarihi.desc())
            .all()
        )

        result = []
        for hatim in hatims:
            # Cüzleri manuel query ile al (relationship kaldırıldı)
            cuzler = HatimPart.query.filter_by(hatim_id=hatim.id).order_by(HatimPart.cuz_no).all()
            
            hatim_dict = {
                "id": hatim.id,
                "isim": hatim.isim,
                "olusturan": hatim.olusturan,
                "olusturulmaTarihi": hatim.olusturulma_tarihi.isoformat(),
                "sonGuncelleme": hatim.son_guncelleme.isoformat() if hatim.son_guncelleme else hatim.olusturulma_tarihi.isoformat(),
                "gizli": hatim.gizli,
                "cuzler": [cuz.to_dict() for cuz in cuzler],
                "katilimcilar": list(
                    {
                        cuz.atanan_kullanici
                        for cuz in cuzler
                        if cuz.atanan_kullanici
                    }
                ),
            }
            result.append(hatim_dict)

        return jsonify(result), 200

    except Exception as e:
        pass
        return jsonify({"message": " Hatimler yüklenemedi"}), 500


# backend_hatim_bp.py - /api/hatim POST endpoint'i DÜZELTİLMİŞ


@hatim_bp.route("/hatim", methods=["POST"])
def create_hatim():
    try:
        pass

        data = request.get_json()
        if not data:
            pass
            return jsonify({"message": "Geçersiz veri"}), 400

        isim = data.get("isim")
        olusturan = data.get("olusturan")  # Giriş yapmamışlar için isim
        gizli = data.get("gizli", False)

        pass

        if not isim or not olusturan:
            return jsonify({"message": "İsim ve oluşturan gerekli"}), 400

        # Giriş yapmış kullanıcı kontrolü - OPSIYONEL (misafirler de oluşturabilir)
        token = request.headers.get("Authorization")
        olusturan_user_id = None
        
        if token:
            # Giriş yapmış kullanıcı
            try:
                token_clean = token[7:] if token.startswith("Bearer ") else token
                payload = decode_token(token_clean)
                olusturan_user_id = int(payload["sub"])
                # Token'dan username'i de al
                user = db.session.get(User, olusturan_user_id)
                if user:
                    olusturan = user.username  # Token'dan gelen kullanıcı adını kullan
            except Exception as e:
                # Token geçersiz ama yine de misafir olarak devam edebilir
                pass
        
        # Misafir için gizli hatim oluşturulamaz
        if not olusturan_user_id and gizli:
            return jsonify({"message": "Misafir kullanıcılar özel hatim oluşturamaz"}), 403

        #  Otomatik ID oluştur
        hatim_id = generate_hatim_id()
        pass

        # Yeni hatim oluştur
        user_identifier = request.headers.get("X-User-Identifier")
        
        new_hatim = Hatim(
            id=hatim_id,
            isim=isim,
            olusturan=olusturan,
            olusturan_user_id=olusturan_user_id,
            olusturan_identifier=user_identifier if not olusturan_user_id else None,
            gizli=gizli,
            olusturulma_tarihi=now,
            son_guncelleme=now,  #  İlk oluşturulduğunda son_guncelleme = olusturulma_tarihi
        )
        db.session.add(new_hatim)
        db.session.flush()

        pass

        # 30 cüz oluştur
        cuzler = []
        for i in range(1, 31):
            cuz = HatimPart(
                hatim_id=hatim_id, cuz_no=i, durum="Boş", atanan_kullanici=None
            )
            cuzler.append(cuz)

        db.session.bulk_save_objects(cuzler)
        db.session.commit()

        pass

        # Hatim'i tekrar yükle ve cüzleri manuel query ile al
        hatim = db.session.get(Hatim, hatim_id)

        if not hatim:
            pass
            return jsonify({"message": " Hatim oluşturulamadı"}), 500

        result = hatim.to_dict()
        pass
        pass
        pass
        pass

        return jsonify(result), 201

    except Exception as e:
        db.session.rollback()
        return jsonify({"message": " Hatim oluşturulamadı"}), 500


@hatim_bp.route("/hatim/<string:hatim_id>", methods=["GET"])
def get_hatim_detail(hatim_id):
    try:
        hatim = db.session.get(Hatim, hatim_id)
        if not hatim:
            return jsonify({"message": " Hatim bulunamadı"}), 404

        # Misafir kullanıcılar için özel mesaj
        user_identifier = request.headers.get("X-User-Identifier", "")
        if not user_identifier:
            pass

        return jsonify(hatim.to_dict()), 200
    except Exception as e:
        pass
        return jsonify({"message": "Hatim yüklenirken hata oluştu"}), 500


@hatim_bp.route("/hatim/<string:hatim_id>/guest-check", methods=["POST"])
def check_guest_profile(hatim_id):
    """Misafir kullanıcının bu hatimde daha önce kayıt olup olmadığını kontrol eder"""
    try:
        data = request.get_json()
        guest_name = data.get("guestName")
        
        if not guest_name:
            return jsonify({"exists": False}), 200
        
        # Bu hatimde bu isimle daha önce kayıt var mı?
        guest_profile = GuestProfile.query.filter_by(
            hatim_id=hatim_id,
            guest_name=guest_name
        ).first()
        
        if guest_profile:
            # Misafirin cüzlerini bul
            parts = HatimPart.query.filter_by(
                hatim_id=hatim_id,
                atanan_kullanici=guest_name
            ).all()
            
            return jsonify({
                "exists": True,
                "profile": guest_profile.to_dict(),
                "partCount": len(parts),
                "lastActive": guest_profile.last_active.isoformat()
            }), 200
        
        return jsonify({"exists": False}), 200
        
    except Exception as e:
        return jsonify({"exists": False, "error": " Hata oluştu"}), 200


@hatim_bp.route("/hatim/<string:hatim_id>/cuz", methods=["PUT"])
def update_cuz(hatim_id):
    try:
        data = request.get_json()
        cuz_no = data.get("cuzNo")
        action = data.get("action")
        user = data.get("user")

        if not all([cuz_no, action, user]):
            return jsonify({"message": " Eksik bilgi"}), 400

        part = HatimPart.query.filter_by(hatim_id=hatim_id, cuz_no=cuz_no).first()
        if not part:
            return jsonify({"message": " Cüz bulunamadı"}), 404

        # Hatim'i kontrol et
        hatim = db.session.get(Hatim, hatim_id)
        if not hatim:
            return jsonify({"message": "Hatim bulunamadı"}), 404

        now = datetime.now(timezone.utc)
        
        # Token'dan kullanıcı bilgisini al
        token = request.headers.get("Authorization")
        logged_in_username = None
        logged_in_user_id = None
        if token:
            try:
                token_clean = token[7:] if token.startswith("Bearer ") else token
                payload = decode_token(token_clean)
                logged_in_user_id = int(payload["sub"])
                db_user = db.session.get(User, logged_in_user_id)
                if db_user:
                    logged_in_username = db_user.username
            except:
                pass
        
        # Gizli hatim kontrolü - Cüz almak için onaylı olmalı
        if hatim.gizli and action == "take":
            # Oluşturan kişi mi kontrol et
            if logged_in_username != hatim.olusturan:
                # Katılım isteği var mı ve onaylı mı kontrol et
                join_request = HatimJoinRequest.query.filter_by(
                    hatim_id=hatim_id,
                    username=user,
                    status="approved"
                ).first()
                
                if not join_request:
                    return jsonify({
                        "message": "Bu gizli hatime katılmak için önce katılım isteği göndermelisiniz",
                        "requiresJoinRequest": True
                    }), 403
        
        # Misafir kullanıcı profil yönetimi
        user_identifier = request.headers.get("X-User-Identifier")
        
        if not token:  # Kayıtlı kullanıcı değilse, misafir profil oluştur/güncelle
            if not user_identifier:
                return jsonify({"message": "Misafir kullanıcı kimliği (X-User-Identifier) eksik"}), 400
                
            guest_profile = GuestProfile.query.filter_by(
                hatim_id=hatim_id, 
                guest_name=user
            ).first()
            
            if not guest_profile:
                # Yeni misafir profil oluştur - Identifier'ı browser_fingerprint olarak sakla
                guest_profile = GuestProfile(
                    hatim_id=hatim_id,
                    guest_name=user,
                    browser_fingerprint=user_identifier,
                    created_at=now,
                    last_active=now
                )
                db.session.add(guest_profile)
            else:
                # Mevcut profili güncelle - Güvenlik kontrolü: Identifier eşleşmeli
                # Eğer daha önce browser_fingerprint kaydedilmişse ve eşleşmiyorsa hata ver
                if guest_profile.browser_fingerprint and guest_profile.browser_fingerprint != user_identifier:
                    # Bu isim bu hatimde başka bir cihaz/tarayıcı tarafından alınmış
                    return jsonify({"message": "Bu isim bu hatimde başka bir misafir tarafından kullanılmaktadır"}), 403
                
                # Identifier boşsa (eski kayıt) şimdi kaydet
                if not guest_profile.browser_fingerprint:
                    guest_profile.browser_fingerprint = user_identifier
                    
                guest_profile.last_active = now

        if action == "take":
            # Cüz'ün boş olup olmadığını kontrol et
            if part.durum != "Boş":
                return jsonify({"message": "Bu cüz zaten alınmış"}), 400
            part.durum = "Ayrıldı"
            part.atanan_kullanici = user
            part.atanan_kullanici_id = user_identifier if not token else str(request.user_id if hasattr(request, 'user_id') else '')
            part.alinma_tarihi = now

        elif action == "cancel":
            # Güvenlik Kontrolü: Sadece cüzü alan kişi veya hatim sahibi iptal edebilir
            is_authorized = False
            if logged_in_username == hatim.olusturan:
                is_authorized = True
            elif part.atanan_kullanici == user:
                # Misafir ise identifier kontrolü yap
                if not token:
                    guest_profile = GuestProfile.query.filter_by(hatim_id=hatim_id, guest_name=user).first()
                    if guest_profile and guest_profile.browser_fingerprint == user_identifier:
                        is_authorized = True
                else:
                    is_authorized = True
            
            if not is_authorized:
                return jsonify({"message": "Bu cüzü sadece alan kişi veya hatim sahibi iptal edebilir"}), 403
                
            part.durum = "Boş"
            part.atanan_kullanici = None
            part.alinma_tarihi = None
            part.okunma_tarihi = None

        elif action == "complete":
            # Güvenlik Kontrolü: Sadece cüzü alan kişi tamamlayabilir
            is_authorized = False
            if part.atanan_kullanici == user:
                # Misafir ise identifier kontrolü yap
                if not token:
                    guest_profile = GuestProfile.query.filter_by(hatim_id=hatim_id, guest_name=user).first()
                    if guest_profile and guest_profile.browser_fingerprint == user_identifier:
                        is_authorized = True
                else:
                    is_authorized = True
            
            if not is_authorized:
                return jsonify({"message": "Bu cüzü sadece alan kişi tamamlayabilir"}), 403
                
            part.durum = "Okundu"
            part.okunma_tarihi = now

            # İstatistik ve Rozet Güncelleme
            db_user = User.query.filter_by(username=user).first()
            if db_user:
                db_user.total_reads = (db_user.total_reads or 0) + 1
                # YENİ: Rozet kontrolü yap
                check_and_assign_badges(db_user)
                
                # Hatim tamamlanma kontrolü
                from backend.models.user import UserStats
                
                # Tüm cüzler okunmuş mu kontrol et
                all_parts = HatimPart.query.filter_by(hatim_id=hatim_id).all()
                completed_parts = [p for p in all_parts if p.durum == "Okundu"]
                
                if len(completed_parts) == 30:
                    # Hatim tamamlandı! Tüm katılımcıların istatistiklerini güncelle
                    participants = set([p.atanan_kullanici for p in all_parts if p.atanan_kullanici])
                    
                    for participant_username in participants:
                        participant_user = User.query.filter_by(username=participant_username).first()
                        if participant_user:
                            # UserStats tablosunu güncelle
                            user_stats = UserStats.query.filter_by(user_id=participant_user.id).first()
                            if user_stats:
                                user_stats.hatim_completed = (user_stats.hatim_completed or 0) + 1
                            else:
                                # Yeni istatistik kaydı oluştur
                                new_stats = UserStats(
                                    user_id=participant_user.id,
                                    hatim_completed=1
                                )
                                db.session.add(new_stats)

        elif action == "clear":
            # Güvenlik Kontrolü: Sadece hatim sahibi cüzleri boşaltabilir
            is_owner = False
            if logged_in_username == hatim.olusturan:
                is_owner = True
            
            if not is_owner:
                return jsonify({"message": "Sadece hatim sahibi cüzleri boşaltabilir"}), 403
            
            part.durum = "Boş"
            part.atanan_kullanici = None
            part.alinma_tarihi = None
            part.okunma_tarihi = None

        # Hatim'in son_guncelleme zamanını güncelle
        hatim = Hatim.query.get(hatim_id)
        if hatim:
            hatim.son_guncelleme = now
        
        db.session.commit()

        # Hatim'i tekrar yükle (to_dict içinde cüzler manuel query ile alınacak)
        hatim = db.session.get(Hatim, hatim_id)
        return jsonify(hatim.to_dict()), 200

    except Exception as e:
        db.session.rollback()
        import traceback
        traceback.print_exc()
        print(f"❌ Cüz güncelleme hatası: {str(e)}")
        return jsonify({"message": f"Cüz güncellenemedi: {str(e)}"}), 500


@hatim_bp.route("/hatim/<string:hatim_id>", methods=["PUT"])
def update_hatim(hatim_id):
    """Hatim bilgilerini güncelle (sadece oluşturan)"""
    try:
        # Token kontrolü
        token = request.headers.get("Authorization")
        if not token:
            return jsonify({"message": "Yetkisiz işlem"}), 401
        
        try:
            token_clean = token[7:] if token.startswith("Bearer ") else token
            payload = decode_token(token_clean)
            user_id = int(payload["sub"])
            current_user = db.session.get(User, user_id)
            if not current_user:
                return jsonify({"message": "Kullanıcı bulunamadı"}), 404
        except:
            return jsonify({"message": "Geçersiz token"}), 401
            
        hatim = db.session.get(Hatim, hatim_id)
        if not hatim:
            return jsonify({"message": "Hatim bulunamadı"}), 404
            
        # Sadece oluşturan kişi güncelleyebilir
        if current_user.username != hatim.olusturan:
            return jsonify({"message": "Bu hatimi sadece oluşturan kişi güncelleyebilir"}), 403
            
        data = request.get_json()
        if 'isim' in data:
            hatim.isim = data['isim']
        if 'gizli' in data:
            hatim.gizli = data['gizli']
            
        hatim.son_guncelleme = datetime.now(timezone.utc)
        db.session.commit()
        
        return jsonify(hatim.to_dict()), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({"message": f"Hatim güncellenirken hata oluştu: {str(e)}"}), 500


@hatim_bp.route("/hatim/<string:hatim_id>", methods=["DELETE"])
def delete_hatim(hatim_id):
    """Hatim sil (sadece oluşturan ve bağımlı verileri temizle)"""
    try:
        # Token kontrolü
        token = request.headers.get("Authorization")
        if not token:
            return jsonify({"message": "Yetkisiz işlem"}), 401
        
        try:
            token_clean = token[7:] if token.startswith("Bearer ") else token
            payload = decode_token(token_clean)
            user_id = int(payload["sub"])
            current_user = db.session.get(User, user_id)
            if not current_user:
                return jsonify({"message": "Kullanıcı bulunamadı"}), 404
        except:
            return jsonify({"message": "Geçersiz token"}), 401

        hatim = db.session.get(Hatim, hatim_id)
        if not hatim:
            return jsonify({"message": "Hatim bulunamadı"}), 404

        # Sadece oluşturan kişi silebilir
        if current_user.username != hatim.olusturan:
            return jsonify({"message": "Bu hatimi sadece oluşturan kişi silebilir"}), 403

        # Bağımlı verileri temizle (Relationship kaldırıldığı için manuel)
        # 1. Cüzleri sil
        HatimPart.query.filter_by(hatim_id=hatim_id).delete()
        
        # 2. Katılım isteklerini sil
        HatimJoinRequest.query.filter_by(hatim_id=hatim_id).delete()
        
        # 3. Misafir profillerini sil
        GuestProfile.query.filter_by(hatim_id=hatim_id).delete()
        
        # 4. Hatimi sil
        db.session.delete(hatim)
        
        db.session.commit()
        return jsonify({"message": "Hatim ve bağlı tüm veriler başarıyla silindi"}), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({"message": f"Hatim silinirken hata oluştu: {str(e)}"}), 500


@hatim_bp.route("/hatim/<string:hatim_id>/remove-user", methods=["POST"])
def remove_user(hatim_id):
    """Oluşturan kişi katılımcıları çıkartabilir"""
    try:
        # Token kontrolü
        token = request.headers.get("Authorization")
        if not token:
            return jsonify({"message": "Yetkisiz işlem"}), 401
        
        try:
            token_clean = token[7:] if token.startswith("Bearer ") else token
            payload = decode_token(token_clean)
            user_id = int(payload["sub"])
            current_user = db.session.get(User, user_id)
            if not current_user:
                return jsonify({"message": "Kullanıcı bulunamadı"}), 404
        except:
            return jsonify({"message": "Geçersiz token"}), 401
        
        data = request.get_json()
        username = data.get("username")

        if not username:
            return jsonify({"message": "Kullanıcı adı gerekli"}), 400

        # Hatim'i kontrol et
        hatim = db.session.get(Hatim, hatim_id)
        if not hatim:
            return jsonify({"message": "Hatim bulunamadı"}), 404
        
        # Sadece oluşturan kişi çıkartabilir
        if current_user.username != hatim.olusturan:
            return jsonify({"message": "Sadece hatim oluşturan kişi katılımcıları çıkartabilir"}), 403

        # Toplu güncelleme için daha optimize bir yaklaşım
        parts = HatimPart.query.filter_by(
            hatim_id=hatim_id, atanan_kullanici=username
        ).all()

        if not parts:
            return jsonify({"message": "Bu kullanıcıya ait cüz bulunamadı"}), 404

        for p in parts:
            p.durum = "Boş"
            p.atanan_kullanici = None
            p.alinma_tarihi = None
            p.okunma_tarihi = None

        # Katılım isteğini de reddet (varsa)
        join_request = HatimJoinRequest.query.filter_by(
            hatim_id=hatim_id,
            username=username,
            status="approved"
        ).first()
        if join_request:
            join_request.status = "rejected"
            join_request.responded_at = datetime.now(timezone.utc)

        # Hatim'in son_guncelleme zamanını güncelle
        hatim.son_guncelleme = datetime.now(timezone.utc)

        db.session.commit()

        # Hatim'i tekrar yükle (to_dict içinde cüzler manuel query ile alınacak)
        hatim = db.session.get(Hatim, hatim_id)
        return jsonify(hatim.to_dict()), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({"message": "Kullanıcı çıkarılırken hata oluştu"}), 500


@hatim_bp.route("/hatim/<string:hatim_id>/reset", methods=["POST"])
def reset_hatim(hatim_id):
    try:
        pass

        hatim = db.session.get(Hatim, hatim_id)
        if not hatim:
            pass
            return jsonify({"message": " Hatim bulunamadı"}), 404

        # Cüzleri manuel query ile al
        parts = HatimPart.query.filter_by(hatim_id=hatim_id).all()
        count = 0
        for part in parts:
            part.durum = "Boş"
            part.atanan_kullanici = None
            part.alinma_tarihi = None
            part.okunma_tarihi = None
            count += 1

        hatim.son_guncelleme = datetime.now(timezone.utc)
        db.session.commit()
        pass

        return jsonify(hatim.to_dict()), 200

    except Exception as e:
        db.session.rollback()
        pass
        return jsonify({"message": "Hatim sıfırlanırken sunucu hatası oluştu"}), 500


# Katılım isteği endpoint'leri
@hatim_bp.route("/hatim/<string:hatim_id>/join-request", methods=["POST"])
def request_join_hatim(hatim_id):
    """Gizli hatime katılım isteği gönder"""
    try:
        token = request.headers.get("Authorization")
        if not token:
            return jsonify({"message": "Katılım isteği göndermek için giriş yapmalısınız"}), 401
        
        try:
            token_clean = token[7:] if token.startswith("Bearer ") else token
            payload = decode_token(token_clean)
            user_id = int(payload["sub"])
            user = db.session.get(User, user_id)
            if not user:
                return jsonify({"message": "Kullanıcı bulunamadı"}), 404
        except:
            return jsonify({"message": "Geçersiz token"}), 401
        
        hatim = db.session.get(Hatim, hatim_id)
        if not hatim:
            return jsonify({"message": "Hatim bulunamadı"}), 404
        
        # Sadece gizli hatimler için katılım isteği gerekli
        if not hatim.gizli:
            return jsonify({"message": "Bu hatim herkese açık, doğrudan katılabilirsiniz"}), 400
        
        # Oluşturan kişi kendi hatimine katılım isteği gönderemez
        if user.username == hatim.olusturan:
            return jsonify({"message": "Kendi hatiminize katılım isteği gönderemezsiniz"}), 400
        
        # Zaten onaylı istek var mı kontrol et
        existing_approved = HatimJoinRequest.query.filter_by(
            hatim_id=hatim_id,
            username=user.username,
            status="approved"
        ).first()
        
        if existing_approved:
            return jsonify({"message": "Zaten bu hatime katılım izniniz var"}), 400
        
        # Bekleyen istek var mı kontrol et
        existing_pending = HatimJoinRequest.query.filter_by(
            hatim_id=hatim_id,
            username=user.username,
            status="pending"
        ).first()
        
        if existing_pending:
            return jsonify({"message": "Zaten bekleyen bir katılım isteğiniz var"}), 400
        
        # Yeni katılım isteği oluştur
        join_request = HatimJoinRequest(
            hatim_id=hatim_id,
            user_id=user.id,
            username=user.username,
            status="pending"
        )
        db.session.add(join_request)
        db.session.commit()
        
        return jsonify({
            "message": "Katılım isteği gönderildi",
            "request": join_request.to_dict()
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({"message": "Katılım isteği gönderilemedi"}), 500


@hatim_bp.route("/hatim/<string:hatim_id>/join-requests", methods=["GET"])
def get_join_requests(hatim_id):
    """Hatim için katılım isteklerini getir (sadece oluşturan)"""
    try:
        token = request.headers.get("Authorization")
        if not token:
            return jsonify({"message": "Yetkisiz işlem"}), 401
        
        try:
            token_clean = token[7:] if token.startswith("Bearer ") else token
            payload = decode_token(token_clean)
            user_id = int(payload["sub"])
            user = db.session.get(User, user_id)
            if not user:
                return jsonify({"message": "Kullanıcı bulunamadı"}), 404
        except:
            return jsonify({"message": "Geçersiz token"}), 401
        
        hatim = db.session.get(Hatim, hatim_id)
        if not hatim:
            return jsonify({"message": "Hatim bulunamadı"}), 404
        
        # Sadece oluşturan kişi istekleri görebilir
        if user.username != hatim.olusturan:
            return jsonify({"message": "Sadece hatim oluşturan kişi katılım isteklerini görebilir"}), 403
        
        requests = HatimJoinRequest.query.filter_by(hatim_id=hatim_id).order_by(
            HatimJoinRequest.created_at.desc()
        ).all()
        
        return jsonify({
            "requests": [r.to_dict() for r in requests]
        }), 200
        
    except Exception as e:
        return jsonify({"message": "Katılım istekleri yüklenemedi"}), 500


@hatim_bp.route("/hatim/<string:hatim_id>/join-request/<int:request_id>/respond", methods=["POST"])
def respond_to_join_request(hatim_id, request_id):
    """Katılım isteğine yanıt ver (onayla/reddet) - sadece oluşturan"""
    try:
        token = request.headers.get("Authorization")
        if not token:
            return jsonify({"message": "Yetkisiz işlem"}), 401
        
        try:
            token_clean = token[7:] if token.startswith("Bearer ") else token
            payload = decode_token(token_clean)
            user_id = int(payload["sub"])
            user = db.session.get(User, user_id)
            if not user:
                return jsonify({"message": "Kullanıcı bulunamadı"}), 404
        except:
            return jsonify({"message": "Geçersiz token"}), 401
        
        data = request.get_json()
        action = data.get("action")  # "approve" or "reject"
        
        if action not in ["approve", "reject"]:
            return jsonify({"message": "Geçersiz işlem"}), 400
        
        hatim = db.session.get(Hatim, hatim_id)
        if not hatim:
            return jsonify({"message": "Hatim bulunamadı"}), 404
        
        # Sadece oluşturan kişi yanıt verebilir
        if user.username != hatim.olusturan:
            return jsonify({"message": "Sadece hatim oluşturan kişi katılım isteklerine yanıt verebilir"}), 403
        
        join_request = db.session.get(HatimJoinRequest, request_id)
        if not join_request or join_request.hatim_id != hatim_id:
            return jsonify({"message": "Katılım isteği bulunamadı"}), 404
        
        if join_request.status != "pending":
            return jsonify({"message": "Bu istek zaten yanıtlanmış"}), 400
        
        join_request.status = "approved" if action == "approve" else "rejected"
        join_request.responded_at = datetime.now(timezone.utc)
        
        db.session.commit()
        
        return jsonify({
            "message": f"Katılım isteği {action == 'approve' and 'onaylandı' or 'reddedildi'}",
            "request": join_request.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({"message": "İşlem başarısız"}), 500


@hatim_bp.route("/hatim/<int:hatim_id>/access", methods=["GET"])
def get_hatim_by_id(hatim_id):
    """Gizli hatimlere doğrudan ID ile erişim sağlar"""
    try:
        hatim = db.session.get(Hatim, str(hatim_id))
        if not hatim:
            return jsonify({"message": " Hatim bulunamadı"}), 404

        #  Gizli olsa bile ID ile erişime izin ver
        return jsonify(hatim.to_dict()), 200

    except Exception as e:
        pass
        return jsonify({"message": "Hatim yüklenirken hata oluştu"}), 500