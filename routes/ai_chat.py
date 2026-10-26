import json
import logging
import os
from datetime import datetime

from flask import Blueprint, jsonify, request

from backend.extensions import db
from backend.models.user import UserStats
from backend.services.ai_chat_service import get_ai_response

try:
    from utils.decorators import token_optional
except ImportError:
    from backend.utils.decorators import token_optional

logger = logging.getLogger(__name__)
ai_chat_bp = Blueprint('ai_chat', __name__, url_prefix='/api/ai')

GUEST_USAGE_FILE = os.path.join(os.path.dirname(__file__), '..', 'data', 'ai_guest_usage.json')


def get_guest_usage(identifier):
    if not os.path.exists(GUEST_USAGE_FILE):
        return 0, None
    try:
        with open(GUEST_USAGE_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
            today = datetime.utcnow().date().isoformat()
            user_data = data.get(identifier, {})
            if user_data.get('last_date') == today:
                return user_data.get('count', 0), today
            return 0, today
    except Exception:
        return 0, datetime.utcnow().date().isoformat()


def increment_guest_usage(identifier):
    os.makedirs(os.path.dirname(GUEST_USAGE_FILE), exist_ok=True)
    data = {}
    if os.path.exists(GUEST_USAGE_FILE):
        try:
            with open(GUEST_USAGE_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
        except Exception:
            pass

    today = datetime.utcnow().date().isoformat()
    user_data = data.get(identifier, {})
    if user_data.get('last_date') == today:
        user_data['count'] = user_data.get('count', 0) + 1
    else:
        user_data['count'] = 1
        user_data['last_date'] = today

    data[identifier] = user_data
    with open(GUEST_USAGE_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False)


@ai_chat_bp.route('/chat', methods=['POST'])
@token_optional
def chat(current_user):
    data = request.get_json() or {}
    if 'message' not in data:
        return jsonify({"error": "Bad Request", "message": "Mesaj icerigi bulunamadi."}), 400

    user_message = data['message']
    conversation = data.get('conversation', [])
    client_context = data.get('client_context', {})
    identifier = request.headers.get('X-User-Identifier', request.remote_addr)

    if current_user:
        stats = UserStats.query.filter_by(user_id=current_user.id).first()
        if not stats:
            stats = UserStats(user_id=current_user.id)
            db.session.add(stats)
            db.session.commit()

        stats.reset_daily_stats_if_needed()
        
        # Limit control (doubled from 10 to 20 requests per day)
        daily_chat_limit = int(os.getenv("DAILY_AI_CHAT_LIMIT", 20))
        chat_count = getattr(stats, 'daily_ai_chat_count', None)
        if chat_count is None:
            chat_count = stats.daily_ai_analysis_count or 0

        if chat_count >= daily_chat_limit:
            return jsonify({
                "error": "Too Many Requests",
                "message": f"Günlük Fikir-AI kullanım sınırınıza ({daily_chat_limit} adet) ulaştınız. Yarın tekrar görüşmek üzere! ✨",
                "status": 429
            }), 429

        # Increment chat count safely
        if hasattr(stats, 'daily_ai_chat_count'):
            stats.daily_ai_chat_count = (stats.daily_ai_chat_count or 0) + 1
        else:
            stats.daily_ai_analysis_count = (stats.daily_ai_analysis_count or 0) + 1

        stats.last_ai_analysis_date = datetime.utcnow().date()
        stats.last_ai_analysis_text = user_message[:500]
        db.session.commit()
        username = current_user.username
    else:
        # Limit control for guest users (doubled from 5 to 10 requests per day)
        guest_limit = int(os.getenv("DAILY_AI_GUEST_LIMIT", 10))
        guest_count, _ = get_guest_usage(identifier)
        if guest_count >= guest_limit:
            return jsonify({
                "error": "Too Many Requests",
                "message": f"Misafir kullanıcılar için günlük kullanım sınırınıza ({guest_limit} adet) ulaştınız. Üye girişi yaparak limitinizi artırabilirsiniz! ✨",
                "status": 429
            }), 429

        increment_guest_usage(identifier)
        username = f"Guest({identifier[:8]})"

    logger.info(f"AI Request from {username}: {user_message}")
    response = get_ai_response(user_message, current_user=current_user, conversation=conversation, client_context=client_context)
    return jsonify(response)
