# -*- coding: utf-8 -*-
"""
Survey Routes
Anket ve geri bildirim sistemi için API uç noktaları.
"""

from flask import Blueprint, request, jsonify, g
from datetime import datetime, timedelta
from backend.extensions import db
from backend.utils.decorators import token_required, admin_required
from backend.models.survey import Survey, SurveyResponse, SurveyDismissal
from backend.models.user import User

survey_bp = Blueprint('survey', __name__)

@survey_bp.route('/active', methods=['GET'])
@token_required
def get_active_survey(user):
    """Kullanıcı için gösterilmesi gereken aktif anketi getir."""
    try:
        # Sistemdeki aktif anketleri bul (genelde 1 tane olur)
        active_surveys = Survey.query.filter_by(is_active=True).all()
        
        if not active_surveys:
            return jsonify({'survey': None})
            
        for survey in active_surveys:
            # Kullanıcı bu anketi önceden doldurmuş mu?
            existing_response = SurveyResponse.query.filter_by(
                user_id=user.id, survey_id=survey.id
            ).first()
            
            if existing_response:
                continue # Bu anketi zaten doldurmuş, diğerine geç
                
            # Doldurmamış -> Kontrol et
            
            # include_dismissed parametresi varsa erteleme kontrolünü atla (bildirim listesi için)
            include_dismissed = request.args.get('include_dismissed') == 'true'
            
            if not include_dismissed:
                # Kullanıcı anketi ertelemiş mi?
                dismissal = SurveyDismissal.query.filter_by(
                    user_id=user.id, survey_id=survey.id
                ).first()
                
                if dismissal:
                    # Eğer kalıcı olarak kapatılmışsa ASLA gösterme
                    if dismissal.is_permanent:
                        continue
                        
                    # 24 saat geçmemişse gösterme
                    if datetime.utcnow() - dismissal.dismissed_at < timedelta(hours=24):
                        continue
                    
            # Doldurmamış ve (ertelemişse bile) üzerinden 24 saat geçmiş (veya include_dismissed=true) -> GÖSTER
            # İstemciden gelen "lang" parametresine göre dili ayarla
            lang = request.args.get('lang', 'tr')
            
            return jsonify({
                'survey': survey.to_dict(lang=lang)
            })
            
        # Hiçbir anket bulunamadı veya hepsi doldurulmuş/ertelenmiş
        return jsonify({'survey': None})
        
    except Exception as e:
        import logging
        logging.error(f"[SURVEY] Error getting active survey: {e}")
        return jsonify({'error': 'Bir hata oluştu'}), 500


@survey_bp.route('/<int:survey_id>/submit', methods=['POST'])
@token_required
def submit_survey(user, survey_id):
    """Anketi doldur ve rozet kazan"""
    try:
        survey = Survey.query.get(survey_id)
        if not survey or not survey.is_active:
            return jsonify({'error': 'Anket bulunamadı veya aktif değil'}), 404
            
        # Önceden doldurulmuş mu?
        existing = SurveyResponse.query.filter_by(user_id=user.id, survey_id=survey_id).first()
        if existing:
            return jsonify({'error': 'Bu anketi zaten doldurdunuz'}), 400
            
        data = request.json
        if not data or 'answers' not in data:
            return jsonify({'error': 'Geçersiz veri: answers gerekli'}), 400
            
        answers = data.get('answers', {})
        
        # 1. Yanıtı kaydet
        response = SurveyResponse(
            user_id=user.id,
            survey_id=survey.id,
            answers=answers
        )
        db.session.add(response)
        
        # 2. Anket istatistiklerini güncelle
        survey.total_responses += 1
        
        # 3. Ödülleri ver
        badge_awarded = False
        from backend.utils.gamification import award_badge, award_quran_points
        
        # Rozet ver (Rozet verildiğinde puan da otomatik verilecek)
        if survey.award_badge and survey.badge_name:
            criteria = f"survey_completed_{survey.id}"
            
            from backend.models.user import Badge
            badge = Badge.query.filter_by(criteria=criteria).first()
            if not badge:
                # Rozet oluştururken survey'deki isimleri kullan
                badge = Badge(
                    criteria=criteria,
                    name=survey.badge_name,
                    # Not: Badge modelinde şu an localized name alanları olmayabilir, 
                    # ama survey to_dict/to_admin_dict üzerinden bu isimleri zaten yönetiyoruz.
                    # Eğer Badge modeline de localized alanlar eklenecekse burası güncellenmeli.
                    icon=survey.badge_icon,
                    description=f"{survey.get_title('tr')} anketine katılım rozeti",
                    points=survey.reward_points or 0,
                    category='standard'
                )
                db.session.add(badge)
                db.session.flush()
            else:
                # Mevcut rozet varsa puanını güncelle (0 kalmış olabilir)
                if badge.points != (survey.reward_points or 0):
                    badge.points = survey.reward_points or 0
                
            awarded = award_badge(user, criteria, db)
            if awarded:
                response.badge_awarded = True
                badge_awarded = True
                
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Anket başarıyla gönderildi',
            'badge_awarded': badge_awarded
        })
        
    except Exception as e:
        db.session.rollback()
        import logging
        logging.error(f"[SURVEY] Error submitting survey: {e}")
        return jsonify({'error': 'Bir hata oluştu'}), 500


@survey_bp.route('/<int:survey_id>/dismiss', methods=['POST'])
@token_required
def dismiss_survey(user, survey_id):
    """Anketi ertele veya kalıcı olarak kapat"""
    try:
        data = request.get_json() or {}
        is_permanent = data.get('permanent', False)
        
        dismissal = SurveyDismissal.query.filter_by(user_id=user.id, survey_id=survey_id).first()
        
        if dismissal:
            dismissal.dismissed_at = datetime.utcnow()
            dismissal.dismiss_count += 1
            if is_permanent:
                dismissal.is_permanent = True
        else:
            dismissal = SurveyDismissal(
                user_id=user.id,
                survey_id=survey_id,
                is_permanent=is_permanent
            )
            db.session.add(dismissal)
            
        db.session.commit()
        msg = 'Anket kalıcı olarak kapatıldı' if is_permanent else 'Anket ertelendi'
        return jsonify({'success': True, 'message': msg})
        
    except Exception as e:
        db.session.rollback()
        import logging
        logging.error(f"[SURVEY] Error dismissing survey: {e}")
        return jsonify({'error': 'Bir hata oluştu'}), 500

@survey_bp.route('/me', methods=['GET'])
@token_required
def get_my_surveys(user):
    """Kullanıcının katıldığı anketleri getir"""
    try:
        responses = SurveyResponse.query.filter_by(user_id=user.id).all()
        result = []
        for r in responses:
            survey = Survey.query.get(r.survey_id)
            if survey:
                result.append({
                    'id': survey.id,
                    'title': survey.get_title(request.args.get('lang', 'tr')),
                    'submitted_at': r.submitted_at.isoformat() if r.submitted_at else None,
                    'badge_awarded': r.badge_awarded
                })
        return jsonify({'surveys': result})
    except Exception as e:
        import logging
        logging.error(f"[SURVEY] Error getting my surveys: {e}")
        return jsonify({'error': 'Bir hata oluştu'}), 500

# ==================== ADMIN ROUTES ====================

@survey_bp.route('/admin', methods=['GET'])
@admin_required
def admin_get_surveys(admin_user):
    """Tüm anketleri getir"""
    try:
        surveys = Survey.query.order_by(Survey.created_at.desc()).all()
        return jsonify([s.to_admin_dict() for s in surveys])
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@survey_bp.route('/admin', methods=['POST'])
@admin_required
def admin_create_survey(admin_user):
    """Yeni anket oluştur"""
    try:
        data = request.json
        
        survey = Survey(
            title=data.get('title'),
            title_en=data.get('title_en'),
            title_ar=data.get('title_ar'),
            description=data.get('description'),
            description_en=data.get('description_en'),
            description_ar=data.get('description_ar'),
            is_active=data.get('is_active', True),
            award_badge=data.get('award_badge', True),
            badge_name=data.get('badge_name', 'Anket Katılımcısı'),
            badge_name_en=data.get('badge_name_en', 'Survey Participant'),
            badge_name_ar=data.get('badge_name_ar', 'مشارك في الاستطلاع'),
            badge_icon=data.get('badge_icon', '📊'),
            reward_points=data.get('reward_points', 50),
            questions=data.get('questions', []),
            created_by=admin_user.id
        )
        
        db.session.add(survey)
        db.session.commit()
        
        return jsonify(survey.to_admin_dict())
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@survey_bp.route('/admin/<int:survey_id>', methods=['PUT'])
@admin_required
def admin_update_survey(admin_user, survey_id):
    """Anketi güncelle"""
    try:
        survey = Survey.query.get(survey_id)
        if not survey:
            return jsonify({'error': 'Anket bulunamadı'}), 404
            
        data = request.json
        
        if 'title' in data: survey.title = data['title']
        if 'title_en' in data: survey.title_en = data['title_en']
        if 'title_ar' in data: survey.title_ar = data['title_ar']
        if 'description' in data: survey.description = data['description']
        if 'description_en' in data: survey.description_en = data['description_en']
        if 'description_ar' in data: survey.description_ar = data['description_ar']
        if 'is_active' in data: survey.is_active = data['is_active']
        if 'award_badge' in data: survey.award_badge = data['award_badge']
        if 'badge_name' in data: survey.badge_name = data['badge_name']
        if 'badge_name_en' in data: survey.badge_name_en = data['badge_name_en']
        if 'badge_name_ar' in data: survey.badge_name_ar = data['badge_name_ar']
        if 'badge_icon' in data: survey.badge_icon = data['badge_icon']
        if 'reward_points' in data: survey.reward_points = data['reward_points']
        if 'questions' in data: survey.questions = data['questions']
        
        db.session.commit()
        
        return jsonify(survey.to_admin_dict())
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@survey_bp.route('/admin/<int:survey_id>', methods=['DELETE'])
@admin_required
def admin_delete_survey(admin_user, survey_id):
    """Anketi sil"""
    try:
        survey = Survey.query.get(survey_id)
        if not survey:
            return jsonify({'error': 'Anket bulunamadı'}), 404
            
        # İlişkili kayıtları da temizle (veya soft-delete kullan)
        SurveyResponse.query.filter_by(survey_id=survey_id).delete()
        SurveyDismissal.query.filter_by(survey_id=survey_id).delete()
        
        db.session.delete(survey)
        db.session.commit()
        
        return jsonify({'success': True})
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@survey_bp.route('/admin/<int:survey_id>/results', methods=['GET'])
@admin_required
def admin_survey_results(admin_user, survey_id):
    """Anket sonuçlarını hesapla ve getir"""
    try:
        survey = Survey.query.get(survey_id)
        if not survey:
            return jsonify({'error': 'Anket bulunamadı'}), 404
            
        responses = SurveyResponse.query.filter_by(survey_id=survey_id).all()
        
        # Basit istatistik hesaplama (Sorular 0-10 arası olduğu varsayımıyla)
        results = {}
        for r in responses:
            for q_id, val in r.answers.items():
                if q_id not in results:
                    results[q_id] = {'total': 0, 'count': 0, 'distribution': {str(i): 0 for i in range(11)}}
                
                try:
                    num_val = int(val)
                    results[q_id]['total'] += num_val
                    results[q_id]['count'] += 1
                    dist_key = str(num_val)
                    if dist_key in results[q_id]['distribution']:
                        results[q_id]['distribution'][dist_key] += 1
                except:
                    pass
                    
        # Ortalamaları hesapla
        summary = []
        for q in survey.questions:
            q_id = str(q.get('id'))
            if q_id in results and results[q_id]['count'] > 0:
                avg = results[q_id]['total'] / results[q_id]['count']
                summary.append({
                    'question': q,
                    'average': round(avg, 2),
                    'responses': results[q_id]['count'],
                    'distribution': results[q_id]['distribution']
                })
            else:
                summary.append({
                    'question': q,
                    'average': 0,
                    'responses': 0,
                    'distribution': {}
                })
                
        return jsonify({
            'total_participants': len(responses),
            'results': summary
        })
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500
