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
