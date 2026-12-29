# -*- coding: utf-8 -*-
"""
Pet Routes - Yoldaşın cihazlar arası eşitlenmesi

GET  /api/user/pet  -> {pet, version, recentWrites}   (kayıt yoksa pet: null, version: 0)
PUT  /api/user/pet  <- {pet, baseVersion, writeId}

Yazma, istemcinin gördüğü son sürüme dayanır. Arada başka bir cihaz yazmışsa 409 ile
güncel kayıt döner; istemci birleştirip yeniden gönderir. Böylece hiçbir cihaz diğerini ezmez.
"""
import json
import logging
from datetime import datetime

from flask import Blueprint, jsonify, request
from sqlalchemy.exc import IntegrityError

from backend.extensions import db
from backend.models.pet import UserPet
from backend.models.user import User  # noqa: F401  (yabancı anahtarın tablosu)
from backend.utils.decorators import token_required

logger = logging.getLogger(__name__)
pet_bp = Blueprint('pet', __name__)

MAX_BYTES = 16 * 1024
KEEP_WRITES = 20
ANIMALS = ('cat', 'bird')
NEEDS = ('hunger', 'thirst', 'affection')
FIELDS = ('activeAnimal', 'animals', 'hasene', 'lastOpenedAt')


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and abs(value) < 1e15


def _is_id_list(value):
    return isinstance(value, list) and len(value) <= 100 and all(isinstance(v, str) and len(v) <= 80 for v in value)


def _clean(pet):
    """Biçimi denetler, bilinmeyen üst alanları atar. Geçersizse None."""
    if not isinstance(pet, dict) or pet.get('activeAnimal') not in ANIMALS:
        return None
    animals, hasene = pet.get('animals'), pet.get('hasene')
    if not isinstance(animals, dict) or not isinstance(hasene, dict) or not _is_number(pet.get('lastOpenedAt')):
        return None
    if not _is_number(hasene.get('total')) or hasene['total'] < 0:
        return None
    for name in ANIMALS:
        animal = animals.get(name)
        if not isinstance(animal, dict) or not _is_number(animal.get('needsUpdatedAt')):
            return None
        if not isinstance(animal.get('name'), str) or len(animal['name']) > 60:
            return None
        if not all(_is_id_list(animal.get(k)) for k in ('unlockedMoves', 'unlockedItems', 'equippedItems')):
            return None
        needs = animal.get('needs')
        if not isinstance(needs, dict) or not all(_is_number(needs.get(k)) and 0 <= needs[k] <= 100 for k in NEEDS):
            return None
    clean = {k: pet[k] for k in FIELDS}
    clean['animals'] = {name: animals[name] for name in ANIMALS}
    return clean


def _payload(user_id):
    row = db.session.query(UserPet.data, UserPet.version, UserPet.recent_writes).filter_by(user_id=user_id).first()
    if not row:
        return {'pet': None, 'version': 0, 'recentWrites': []}
    return {'pet': json.loads(row.data), 'version': row.version, 'recentWrites': json.loads(row.recent_writes)}


@pet_bp.route('/api/user/pet', methods=['GET'])
@token_required
def get_pet(current_user):
    try:
        return jsonify(_payload(request.user_id)), 200
    except Exception as e:
        db.session.rollback()
        logger.error(f"Get pet error: {e}")
        return jsonify({'message': 'Yoldaş kaydı alınamadı'}), 500


@pet_bp.route('/api/user/pet', methods=['PUT'])
@token_required
def save_pet(current_user):
    user_id = request.user_id
    if (request.content_length or 0) > MAX_BYTES:
        return jsonify({'message': 'Yoldaş kaydı çok büyük'}), 413
    body = request.get_json(silent=True)
    body = body if isinstance(body, dict) else {}
    pet, base, write_id = _clean(body.get('pet')), body.get('baseVersion'), body.get('writeId')
    if pet is None or not isinstance(base, int) or isinstance(base, bool) or base < 0 \
            or not isinstance(write_id, str) or not 0 < len(write_id) <= 64:
        return jsonify({'message': 'Geçersiz yoldaş kaydı'}), 400

    try:
        current = _payload(user_id)
        if write_id in current['recentWrites']:
            # Aynı yazma yeniden geldi (yanıtı kaybolmuş); ikinci kez işlenmez
            return jsonify(current), 200

        data = json.dumps(pet, ensure_ascii=False)
        writes = json.dumps((current['recentWrites'] + [write_id])[-KEEP_WRITES:])
        saved = False
        if base == current['version']:
            if base == 0:
                try:
                    db.session.add(UserPet(user_id=user_id, data=data, version=1, recent_writes=writes))
                    db.session.commit()
                    saved = True
                except IntegrityError:
                    db.session.rollback()             # başka cihaz ilk kaydı az önce açtı
            else:
                # Sürüm koşulu veritabanında denetlenir; aynı anda gelen iki yazmadan biri kazanır
                saved = UserPet.query.filter_by(user_id=user_id, version=base).update(
                    {'data': data, 'version': base + 1, 'recent_writes': writes, 'updated_at': datetime.utcnow()},
                    synchronize_session=False) == 1
                db.session.commit()
        return jsonify(_payload(user_id)), 200 if saved else 409
    except Exception as e:
        db.session.rollback()
        logger.error(f"Save pet error: {e}")
        return jsonify({'message': 'Yoldaş kaydedilemedi'}), 500
