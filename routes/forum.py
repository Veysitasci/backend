# -*- coding: utf-8 -*-
"""
Forum Routes - Soru-Cevap sistemi (Reddit benzeri)
Optimizasyonlar:
- Sadece admin/superadmin yorum yapabilir
- Vote tracking sistemi (QuestionVote/CommentVote)
- Hot scoring algoritması iyileştirildi
- Admin panel endpoint'leri eklendi
"""
from flask import Blueprint, request, jsonify
from backend.extensions import db
from backend.models.question import Question, QuestionComment, QuestionVote, CommentVote, Report
from backend.models.user import User
from backend.utils.decorators import token_required, admin_required
from datetime import datetime, timezone, timedelta
from sqlalchemy import desc, func, or_
import logging

logger = logging.getLogger(__name__)
forum_bp = Blueprint('forum_bp', __name__, url_prefix='/api/forum')


def calculate_hot_score(question):
    """Reddit benzeri hot score hesaplama"""
    score = question.upvotes - question.downvotes
    order = 0.5  # Logarithmic scaling
    
    # Zaman ağırlığı (son 48 saat içindeki sorular daha sıcak)
    now = datetime.now(timezone.utc)
    question_time = question.created_at
    if question_time.tzinfo is None:
        question_time = question_time.replace(tzinfo=timezone.utc)
    
    age_seconds = (now - question_time).total_seconds()
    age_hours = age_seconds / 3600.0
    
    # Reddit hot score formula (simplified)
    # score * order / (age_hours + 2) ^ 1.8
    if age_hours < 0:
        age_hours = 0
    
    hot_score = score * order / pow(age_hours + 2, 1.8)
    
    # Pin'lenmiş sorular en üstte
    if question.is_pinned:
        hot_score += 10000
    
    return hot_score


@forum_bp.route("/questions", methods=["GET"])
def get_questions():
    """Soruları getir (public endpoint - token opsiyonel)"""
    try:
        category = request.args.get('category')
        sort_by = request.args.get('sort', 'hot')  # hot, new, top
        
        # Base query
        query = Question.query.filter(Question.is_deleted == False)
        
        # Category filter
        if category and category != 'all':
            query = query.filter(Question.category == category)
        
        # Get current user if token exists
        current_user_id = None
        token = request.headers.get("Authorization")
        if token:
            try:
                from backend.config import Config
                import jwt
                from flask import current_app
                token_clean = token[7:] if token.startswith("Bearer ") else token
                payload = jwt.decode(token_clean, current_app.config.get('SECRET_KEY', Config.SECRET_KEY), algorithms=["HS256"])
                current_user_id = int(payload["sub"])
            except:
                pass
        
        # Sort
        questions = query.all()
        
        if sort_by == 'new':
            questions.sort(key=lambda x: x.created_at, reverse=True)
        elif sort_by == 'top':
            questions.sort(key=lambda x: (x.upvotes - x.downvotes, x.created_at), reverse=True)
        else:  # hot (default)
            # Hot score hesapla ve sırala
            questions_with_scores = [(q, calculate_hot_score(q)) for q in questions]
            questions_with_scores.sort(key=lambda x: x[1], reverse=True)
            questions = [q for q, _ in questions_with_scores]
        
        questions = questions[:100]  # Limit 100
        
        # Format response
        questions_data = []
        for q in questions:
            q_dict = q.to_dict(include_user=True)
            
            # Add user vote info if logged in
            if current_user_id:
                vote = QuestionVote.query.filter_by(
                    question_id=q.id,
                    user_id=current_user_id
                ).first()
                q_dict['user_vote'] = vote.vote_type if vote else None
            else:
                q_dict['user_vote'] = None
            
            questions_data.append(q_dict)
        
        return jsonify({
            "success": True,
            "questions": questions_data
        }), 200
        
    except Exception as e:
        logger.error(f"❌ Forum questions get error: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return jsonify({
            "success": False,
            "message": "Sorular yüklenemedi",
            "questions": []
        }), 500


@forum_bp.route("/questions/<int:question_id>", methods=["GET"])
def get_question(question_id):
    """Tek bir soruyu detaylı getir"""
    try:
        question = Question.query.filter_by(id=question_id, is_deleted=False).first()
        
        if not question:
            return jsonify({"success": False, "message": "Soru bulunamadı"}), 404
        
        # Increment views
        question.views += 1
        db.session.commit()
        
        # Get comments
        comments = QuestionComment.query.filter_by(
            question_id=question_id,
            is_deleted=False
        ).order_by(desc(QuestionComment.created_at)).all()
        
        # Get current user if token exists for vote tracking
        current_user_id = None
        token = request.headers.get("Authorization")
        if token:
            try:
                from backend.config import Config
                import jwt
                from flask import current_app
                token_clean = token[7:] if token.startswith("Bearer ") else token
                payload = jwt.decode(token_clean, current_app.config.get('SECRET_KEY', Config.SECRET_KEY), algorithms=["HS256"])
                current_user_id = int(payload["sub"])
            except:
                pass
        
        question_data = question.to_dict(include_user=True)
        
        # Add user vote info for question
        if current_user_id:
            vote = QuestionVote.query.filter_by(
                question_id=question_id,
                user_id=current_user_id
            ).first()
            question_data['user_vote'] = vote.vote_type if vote else None
        else:
            question_data['user_vote'] = None
        
        # Format comments with vote info
        comments_data = []
        for c in comments:
            c_dict = c.to_dict(include_user=True)
            if current_user_id:
                vote = CommentVote.query.filter_by(
                    comment_id=c.id,
                    user_id=current_user_id
                ).first()
                c_dict['user_vote'] = vote.vote_type if vote else None
            else:
                c_dict['user_vote'] = None
            comments_data.append(c_dict)
        
        question_data['comments'] = comments_data
        
        return jsonify({
            "success": True,
            "question": question_data
        }), 200
        
    except Exception as e:
        logger.error(f"❌ Forum question get error: {e}")
        return jsonify({"success": False, "message": "Soru yüklenemedi"}), 500


@forum_bp.route("/questions", methods=["POST"])
@token_required
def create_question(current_user):
    """Yeni soru oluştur"""
    try:
        data = request.get_json()
        user_id = request.user_id
        
        title = data.get('title', '').strip()
        content = data.get('content', '').strip()
        category = data.get('category', 'genel')
        images = data.get('images', [])
        
        if not title or not content:
            return jsonify({"success": False, "message": "Başlık ve içerik gereklidir"}), 400
        
        if len(title) > 500:
            return jsonify({"success": False, "message": "Başlık çok uzun (max 500 karakter)"}), 400
        
        # Create question
        new_question = Question(
            user_id=user_id,
            title=title,
            content=content,
            category=category,
            views=0,
            upvotes=0,
            downvotes=0,
            comment_count=0,
            is_answered=False,
            is_pinned=False,
            is_locked=False,
            is_deleted=False
        )
        
        if images:
            new_question.set_images(images)
        
        db.session.add(new_question)
        db.session.commit()
        
        return jsonify({
            "success": True,
            "message": "Soru başarıyla oluşturuldu",
            "question": new_question.to_dict(include_user=True)
        }), 201
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"❌ Forum question create error: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return jsonify({"success": False, "message": "Soru oluşturulamadı"}), 500


@forum_bp.route("/questions/<int:question_id>", methods=["PUT"])
@token_required
def update_question(current_user, question_id):
    """Soru güncelle (sadece sahibi)"""
    try:
        data = request.get_json()
        user_id = request.user_id
        
        question = Question.query.filter_by(id=question_id, is_deleted=False).first()
        if not question:
            return jsonify({"success": False, "message": "Soru bulunamadı"}), 404
        
        if question.user_id != user_id:
            return jsonify({"success": False, "message": "Bu soruyu güncelleyemezsiniz"}), 403
        
        if 'title' in data:
            question.title = data['title'].strip()
        if 'content' in data:
            question.content = data['content'].strip()
        if 'category' in data:
            question.category = data['category']
        if 'images' in data:
            question.set_images(data['images'])
        
        question.updated_at = datetime.now(timezone.utc)
        db.session.commit()
        
        return jsonify({
            "success": True,
            "message": "Soru güncellendi",
            "question": question.to_dict(include_user=True)
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"❌ Forum question update error: {e}")
        return jsonify({"success": False, "message": "Soru güncellenemedi"}), 500


@forum_bp.route("/questions/<int:question_id>", methods=["DELETE"])
@token_required
def delete_question(current_user, question_id):
    """Soru sil (soft delete)"""
    try:
        user_id = request.user_id
        
        question = Question.query.filter_by(id=question_id, is_deleted=False).first()
        if not question:
            return jsonify({"success": False, "message": "Soru bulunamadı"}), 404
        
        # Check if user is owner or admin
        user = db.session.get(User, user_id)
        is_admin = user and user.is_admin if hasattr(user, 'is_admin') else False
        
        if question.user_id != user_id and not is_admin:
            return jsonify({"success": False, "message": "Bu soruyu silemezsiniz"}), 403
        
        question.is_deleted = True
        question.updated_at = datetime.now(timezone.utc)
        db.session.commit()
        
        return jsonify({"success": True, "message": "Soru silindi"}), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"❌ Forum question delete error: {e}")
        return jsonify({"success": False, "message": "Soru silinemedi"}), 500


@forum_bp.route("/questions/<int:question_id>/vote", methods=["POST"])
@token_required
def vote_question(current_user, question_id):
    """Soruyu oyla (upvote/downvote) - Vote tracking ile"""
    try:
        data = request.get_json()
        user_id = request.user_id
        vote_type = data.get('voteType')  # 'upvote' or 'downvote'
        
        if vote_type not in ['upvote', 'downvote']:
            return jsonify({"success": False, "message": "Geçersiz oy tipi"}), 400
        
        question = Question.query.filter_by(id=question_id, is_deleted=False).first()
        if not question:
            return jsonify({"success": False, "message": "Soru bulunamadı"}), 404
        
        # Mevcut oyu kontrol et
        existing_vote = QuestionVote.query.filter_by(
            question_id=question_id,
            user_id=user_id
        ).first()
        
        if existing_vote:
            # Aynı oy ise kaldır
            if existing_vote.vote_type == vote_type:
                if existing_vote.vote_type == 'upvote':
                    question.upvotes -= 1
                else:
                    question.downvotes -= 1
                db.session.delete(existing_vote)
            else:
                # Farklı oy ise değiştir
                if existing_vote.vote_type == 'upvote':
                    question.upvotes -= 1
                    question.downvotes += 1
                else:
                    question.downvotes -= 1
                    question.upvotes += 1
                existing_vote.vote_type = vote_type
        else:
            # Yeni oy ekle
            new_vote = QuestionVote(
                question_id=question_id,
                user_id=user_id,
                vote_type=vote_type
            )
            db.session.add(new_vote)
            if vote_type == 'upvote':
                question.upvotes += 1
            else:
                question.downvotes += 1
        
        db.session.commit()
        
        return jsonify({
            "success": True,
            "message": "Oylama başarılı",
            "question": {**question.to_dict(include_user=True), 'user_vote': vote_type if existing_vote and existing_vote.vote_type == vote_type else (vote_type if not existing_vote else None)}
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"❌ Forum question vote error: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return jsonify({"success": False, "message": "Oylama başarısız"}), 500


@forum_bp.route("/questions/<int:question_id>/comments", methods=["GET"])
def get_question_comments(question_id):
    """Soru yorumlarını getir"""
    try:
        comments = QuestionComment.query.filter_by(
            question_id=question_id,
            is_deleted=False
        ).order_by(desc(QuestionComment.created_at)).all()
        
        comments_data = [c.to_dict(include_user=True) for c in comments]
        
        return jsonify({
            "success": True,
            "comments": comments_data
        }), 200
        
    except Exception as e:
        logger.error(f"❌ Forum comments get error: {e}")
        return jsonify({"success": False, "message": "Yorumlar yüklenemedi", "comments": []}), 500


@forum_bp.route("/questions/<int:question_id>/comments", methods=["POST"])
@token_required
def create_comment(current_user, question_id):
    """Yorum ekle - HERKES yapabilir"""
    try:
        data = request.get_json()
        user_id = request.user_id
        
        content = data.get('content', '').strip()
        parent_id = data.get('parentId')  # For nested comments
        is_answer = data.get('is_answer', False)  # Cevap olarak işaretle (sadece admin/superadmin)
        
        if not content:
            return jsonify({"success": False, "message": "Yorum içeriği gereklidir"}), 400
        
        question = Question.query.filter_by(id=question_id, is_deleted=False).first()
        if not question:
            return jsonify({"success": False, "message": "Soru bulunamadı"}), 404
        
        if question.is_locked:
            return jsonify({"success": False, "message": "Bu soru kilitli, yorum yapılamaz"}), 403
        
        # Cevap işaretleme sadece admin/superadmin için
        user = db.session.get(User, user_id)
        if is_answer and user and user.role not in ['admin', 'super_admin']:
            return jsonify({
                "success": False,
                "message": "Sadece adminler ve super adminler cevap işaretleyebilir"
            }), 403
        
        new_comment = QuestionComment(
            question_id=question_id,
            user_id=user_id,
            content=content,
            parent_id=parent_id,
            upvotes=0,
            downvotes=0,
            is_deleted=False
        )
        
        # Eğer cevap olarak işaretlenmişse, diğer kabul edilmiş cevapları iptal et
        if is_answer and user and user.role in ['admin', 'super_admin']:
            QuestionComment.query.filter_by(
                question_id=question_id,
                is_accepted=True
            ).update({'is_accepted': False})
            new_comment.is_accepted = True
            question.is_answered = True
        
        db.session.add(new_comment)
        
        # Update question comment count
        question.comment_count += 1
        db.session.commit()
        
        return jsonify({
            "success": True,
            "message": "Yorum eklendi",
            "comment": new_comment.to_dict(include_user=True)
        }), 201
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"❌ Forum comment create error: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return jsonify({"success": False, "message": "Yorum eklenemedi"}), 500


@forum_bp.route("/comments/<int:comment_id>/vote", methods=["POST"])
@token_required
def vote_comment(current_user, comment_id):
    """Yorumu oyla - Vote tracking ile"""
    try:
        data = request.get_json()
        user_id = current_user.id
        vote_type = data.get('voteType')
        
        if vote_type not in ['upvote', 'downvote']:
            return jsonify({"success": False, "message": "Geçersiz oy tipi"}), 400
        
        comment = QuestionComment.query.filter_by(id=comment_id, is_deleted=False).first()
        if not comment:
            return jsonify({"success": False, "message": "Yorum bulunamadı"}), 404
        
        # Mevcut oyu kontrol et
        existing_vote = CommentVote.query.filter_by(
            comment_id=comment_id,
            user_id=user_id
        ).first()
        
        if existing_vote:
            # Aynı oy ise kaldır
            if existing_vote.vote_type == vote_type:
                if existing_vote.vote_type == 'upvote':
                    comment.upvotes -= 1
                else:
                    comment.downvotes -= 1
                db.session.delete(existing_vote)
            else:
                # Farklı oy ise değiştir
                if existing_vote.vote_type == 'upvote':
                    comment.upvotes -= 1
                    comment.downvotes += 1
                else:
                    comment.downvotes -= 1
                    comment.upvotes += 1
                existing_vote.vote_type = vote_type
        else:
            # Yeni oy ekle
            new_vote = CommentVote(
                comment_id=comment_id,
                user_id=user_id,
                vote_type=vote_type
            )
            db.session.add(new_vote)
            if vote_type == 'upvote':
                comment.upvotes += 1
            else:
                comment.downvotes += 1
        
        db.session.commit()
        
        return jsonify({
            "success": True,
            "message": "Oylama başarılı",
            "comment": {**comment.to_dict(include_user=True), 'user_vote': vote_type if existing_vote and existing_vote.vote_type == vote_type else (vote_type if not existing_vote else None)}
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"❌ Forum comment vote error: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return jsonify({ "success": False, "message": "Oylama başarısız" }), 500


@forum_bp.route("/comments/<int:comment_id>", methods=["PUT", "DELETE"])
@token_required
def manage_comment(current_user, comment_id):
    """Yorum yönetimi: Güncelle veya Sil"""
    try:
        user_id = request.user_id
        comment = QuestionComment.query.filter_by(id=comment_id, is_deleted=False).first()
        
        if not comment:
            return jsonify({"success": False, "message": "Yorum bulunamadı"}), 404
            
        if request.method == "PUT":
            # Sadece sahibi güncelleyebilir
            if comment.user_id != user_id:
                return jsonify({"success": False, "message": "Bu yorumu düzenleyemezsiniz"}), 403
                
            data = request.get_json()
            content = data.get('content', '').strip()
            if not content:
                return jsonify({"success": False, "message": "Yorum içeriği gereklidir"}), 400
                
            comment.content = content
            comment.updated_at = datetime.now(timezone.utc)
            db.session.commit()
            
            return jsonify({
                "success": True, 
                "message": "Yorum güncellendi",
                "comment": comment.to_dict(include_user=True)
            }), 200
            
        elif request.method == "DELETE":
            # Sahibi veya admin silebilir
            user = db.session.get(User, user_id)
            is_admin = user and user.role in ['admin', 'super_admin']
            
            if comment.user_id != user_id and not is_admin:
                return jsonify({"success": False, "message": "Bu yorumu silemezsiniz"}), 403
                
            comment.is_deleted = True
            
            # Soru yorum sayısını güncelle
            question = Question.query.get(comment.question_id)
            if question:
                question.comment_count = max(0, question.comment_count - 1)
                
            db.session.commit()
            return jsonify({"success": True, "message": "Yorum silindi"}), 200
            
    except Exception as e:
        db.session.rollback()
        logger.error(f"❌ Forum comment management error ({request.method}): {e}")
        return jsonify({"success": False, "message": f"İşlem başarısız ({request.method})"}), 500


@forum_bp.route("/questions/<int:question_id>/comments/<int:comment_id>/accept", methods=["POST"])
@token_required
def accept_comment(current_user, question_id, comment_id):
    """Yorumu en iyi cevap olarak işaretle (sadece admin/superadmin)"""
    try:
        user_id = request.user_id
        
        # Admin kontrolü
        user = db.session.get(User, user_id)
        if not user or user.role not in ['admin', 'super_admin']:
            return jsonify({
                "success": False,
                "message": "Sadece adminler ve super adminler cevap işaretleyebilir"
            }), 403
        
        question = Question.query.filter_by(id=question_id, is_deleted=False).first()
        if not question:
            return jsonify({"success": False, "message": "Soru bulunamadı"}), 404
        
        comment = QuestionComment.query.filter_by(id=comment_id, question_id=question_id, is_deleted=False).first()
        if not comment:
            return jsonify({"success": False, "message": "Yorum bulunamadı"}), 404
        
        # Diğer kabul edilmiş yorumları iptal et (sadece bir cevap kabul edilebilir)
        QuestionComment.query.filter_by(
            question_id=question_id,
            is_accepted=True
        ).update({'is_accepted': False})
        
        # Mark comment as accepted and question as answered
        comment.is_accepted = True
        question.is_answered = True
        db.session.commit()
        
        return jsonify({
            "success": True,
            "message": "Cevap kabul edildi",
            "question": question.to_dict(include_user=True)
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"❌ Forum comment accept error: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return jsonify({"success": False, "message": "İşlem başarısız"}), 500


# ==================== ADMIN PANEL ENDPOINTS ====================

@forum_bp.route("/admin/questions", methods=["GET"])
@admin_required
def admin_get_questions(current_user):
    """Admin: Tüm soruları getir (filtreleme ve sıralama ile)"""
    try:
        category = request.args.get('category')
        status = request.args.get('status', 'all')  # all, answered, unanswered, pinned, locked
        page = int(request.args.get('page', 1))
        per_page = int(request.args.get('per_page', 50))
        
        query = Question.query.filter(Question.is_deleted == False)
        
        if category and category != 'all':
            query = query.filter(Question.category == category)
        
        if status == 'answered':
            query = query.filter(Question.is_answered == True)
        elif status == 'unanswered':
            query = query.filter(Question.is_answered == False)
        elif status == 'pinned':
            query = query.filter(Question.is_pinned == True)
        elif status == 'locked':
            query = query.filter(Question.is_locked == True)
        
        total = query.count()
        questions = query.order_by(desc(Question.created_at)).offset((page - 1) * per_page).limit(per_page).all()
        
        return jsonify({
            "success": True,
            "questions": [q.to_dict(include_user=True) for q in questions],
            "pagination": {
                "page": page,
                "per_page": per_page,
                "total": total,
                "pages": (total + per_page - 1) // per_page
            }
        }), 200
        
    except Exception as e:
        logger.error(f"❌ Admin forum questions get error: {e}")
        return jsonify({"success": False, "message": "Sorular yüklenemedi"}), 500


@forum_bp.route("/admin/questions/<int:question_id>/pin", methods=["POST"])
@admin_required
def admin_pin_question(current_user, question_id):
    """Admin: Soruyu pin'le/unpin yap"""
    try:
        question = Question.query.filter_by(id=question_id, is_deleted=False).first()
        if not question:
            return jsonify({"success": False, "message": "Soru bulunamadı"}), 404
        
        question.is_pinned = not question.is_pinned
        db.session.commit()
        
        pin_message = "pinlendi" if question.is_pinned else "pinden çıkarıldı"
        return jsonify({
            "success": True,
            "message": f"Soru {pin_message}",
            "question": question.to_dict(include_user=True)
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"❌ Admin pin question error: {e}")
        return jsonify({"success": False, "message": "İşlem başarısız"}), 500


@forum_bp.route("/admin/questions/<int:question_id>/lock", methods=["POST"])
@admin_required
def admin_lock_question(current_user, question_id):
    """Admin: Soruyu kilitle/unlock yap"""
    try:
        question = Question.query.filter_by(id=question_id, is_deleted=False).first()
        if not question:
            return jsonify({"success": False, "message": "Soru bulunamadı"}), 404
        
        question.is_locked = not question.is_locked
        db.session.commit()
        
        return jsonify({
            "success": True,
            "message": f"Soru {'kilitlendi' if question.is_locked else 'kilidi açıldı'}",
            "question": question.to_dict(include_user=True)
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"❌ Admin lock question error: {e}")
        return jsonify({"success": False, "message": "İşlem başarısız"}), 500


@forum_bp.route("/admin/questions/<int:question_id>", methods=["DELETE"])
@admin_required
def admin_delete_question(current_user, question_id):
    """Admin: Soruyu sil (soft delete)"""
    try:
        question = Question.query.filter_by(id=question_id, is_deleted=False).first()
        if not question:
            return jsonify({"success": False, "message": "Soru bulunamadı"}), 404
        
        question.is_deleted = True
        question.updated_at = datetime.now(timezone.utc)
        db.session.commit()
        
        return jsonify({
            "success": True,
            "message": "Soru silindi"
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"❌ Admin delete question error: {e}")
        return jsonify({"success": False, "message": "Soru silinemedi"}), 500


@forum_bp.route("/admin/comments/<int:comment_id>", methods=["DELETE"])
@admin_required
def admin_delete_comment(current_user, comment_id):
    """Admin: Yorumu sil (soft delete)"""
    try:
        comment = QuestionComment.query.filter_by(id=comment_id, is_deleted=False).first()
        if not comment:
            return jsonify({"success": False, "message": "Yorum bulunamadı"}), 404
        
        comment.is_deleted = True
        comment.updated_at = datetime.now(timezone.utc)
        db.session.commit()
        
        return jsonify({
            "success": True,
            "message": "Yorum silindi"
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"❌ Admin delete comment error: {e}")
        return jsonify({"success": False, "message": "Yorum silinemedi"}), 500


@forum_bp.route("/admin/stats", methods=["GET"])
@admin_required
def admin_get_stats(current_user):
    """Admin: Forum istatistikleri"""
    try:
        total_questions = Question.query.filter(Question.is_deleted == False).count()
        answered_questions = Question.query.filter(Question.is_answered == True, Question.is_deleted == False).count()
        unanswered_questions = total_questions - answered_questions
        pinned_questions = Question.query.filter(Question.is_pinned == True, Question.is_deleted == False).count()
        locked_questions = Question.query.filter(Question.is_locked == True, Question.is_deleted == False).count()
        total_comments = QuestionComment.query.filter(QuestionComment.is_deleted == False).count()
        
        # Kategori bazlı istatistikler
        categories = db.session.query(
            Question.category,
            func.count(Question.id).label('count')
        ).filter(Question.is_deleted == False).group_by(Question.category).all()
        
        category_stats = {cat: count for cat, count in categories}
        
        return jsonify({
            "success": True,
            "stats": {
                "total_questions": total_questions,
                "answered_questions": answered_questions,
                "unanswered_questions": unanswered_questions,
                "pinned_questions": pinned_questions,
                "locked_questions": locked_questions,
                "total_comments": total_comments,
                "category_stats": category_stats
            }
        }), 200
        
    except Exception as e:
        logger.error(f"❌ Admin forum stats error: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return jsonify({"success": False, "message": "İstatistikler yüklenemedi"}), 500

@forum_bp.route("/report", methods=["POST"])
@token_required
def report_content(current_user):
    """Soru veya yorum raporla"""
    try:
        data = request.get_json()
        user_id = request.user_id
        
        content_type = data.get('contentType')  # 'question' or 'comment'
        content_id = data.get('contentId')
        reason = data.get('reason', '').strip()
        
        if not content_type or not content_id:
            return jsonify({"success": False, "message": "Eksik bilgi"}), 400
            
        if content_type not in ['question', 'comment']:
            return jsonify({"success": False, "message": "Geçersiz içerik tipi"}), 400
            
        # Önceden raporlamış mı kontrol et
        existing_report = Report.query.filter_by(
            reporter_id=user_id,
            content_type=content_type,
            content_id=content_id,
            status='pending'
        ).first()
        
        if existing_report:
            return jsonify({"success": True, "message": "Bu içerik için zaten açık bir raporunuz bulunuyor"}), 200
            
        new_report = Report(
            reporter_id=user_id,
            content_type=content_type,
            content_id=content_id,
            reason=reason
        )
        
        db.session.add(new_report)
        db.session.commit()
        
        return jsonify({
            "success": True,
            "message": "Raporunuz alındı. Teşekkür ederiz."
        }), 201
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"❌ Report content error: {e}")
        return jsonify({"success": False, "message": "Rapor iletilemedi"}), 500


@forum_bp.route("/admin/reports", methods=["GET"])
@admin_required
def admin_get_reports(current_user):
    """Admin: Tüm raporları getir"""
    try:
        status = request.args.get('status', 'pending')
        reports = Report.query.filter_by(status=status).order_by(desc(Report.created_at)).all()
        
        return jsonify({
            "success": True,
            "reports": [r.to_dict(include_details=True) for r in reports]
        }), 200
        
    except Exception as e:
        logger.error(f"❌ Admin get reports error: {e}")
        return jsonify({"success": False, "message": "Raporlar yüklenemedi"}), 500


@forum_bp.route("/admin/reports/<int:report_id>/status", methods=["POST"])
@admin_required
def admin_handle_report(current_user, report_id):
    """Admin: Rapor durumunu güncelle"""
    try:
        data = request.get_json()
        new_status = data.get('status')  # examined, dismissed, resolved
        
        report = Report.query.get(report_id)
        if not report:
            return jsonify({"success": False, "message": "Rapor bulunamadı"}), 404
            
        report.status = new_status
        report.updated_at = datetime.now(timezone.utc)
        db.session.commit()
        
        return jsonify({
            "success": True,
            "message": "Rapor durumu güncellendi"
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"❌ Admin handle report error: {e}")
        return jsonify({"success": False, "message": "İşlem başarısız"}), 500
