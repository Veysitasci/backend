# -*- coding: utf-8 -*-
"""
CAPTCHA Service - Backend CAPTCHA Generator
Backend'de CAPTCHA kodu oluşturma ve doğrulama servisi
"""
import random
import string
import logging
from typing import Dict, Optional
from datetime import datetime, timedelta, timezone

logger = logging.getLogger(__name__)

# CAPTCHA kodları için in-memory cache (Production'da Redis kullanılmalı)
captcha_cache: Dict[str, Dict] = {}


def generate_captcha_code(length: int = 6) -> str:
    """CAPTCHA kodu oluştur (büyük/küçük harf + rakam, karışık karakterler hariç)"""
    # Karışık karakterler hariç: I, l, 1, 0, O
    chars = 'ABCDEFGHJKLMNPQRSTUVWXYZabcdefghjkmnpqrstuvwxyz23456789'
    return ''.join(random.choice(chars) for _ in range(length))


def generate_captcha_image(code: str) -> str:
    """CAPTCHA kodu için görsel oluştur ve base64 olarak dön"""
    from PIL import Image, ImageDraw, ImageFont, ImageFilter
    import io
    import base64

    # Görsel boyutu (240x70 - Küçük ekranlar için optimize edildi)
    width, height = 240, 70
    # Arka plan rengi (açık gri)
    image = Image.new('RGB', (width, height), color=(240, 240, 240))
    draw = ImageDraw.Draw(image)

    # Gürültü (noktalar) ekle
    for _ in range(150):
        x = random.randint(0, width)
        y = random.randint(0, height)
        draw.point((x, y), fill=(random.randint(0, 255), random.randint(0, 255), random.randint(0, 255)))

    # Çizgiler ekle
    for _ in range(5):
        x1 = random.randint(0, width)
        y1 = random.randint(0, height)
        x2 = random.randint(0, width)
        y2 = random.randint(0, height)
        draw.line((x1, y1, x2, y2), fill=(random.randint(0, 150), random.randint(0, 150), random.randint(0, 150)), width=2)

    # Font ayarları (Daha da küçültüldü sığması için)
    font_size = 32
    font = None
    
    # Font adayları
    font_candidates = [
        "arial.ttf", "Arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "segoeui.ttf", "calibri.ttf", "verdana.ttf", "FreeSans.ttf"
    ]
    
    for font_name in font_candidates:
        try:
            font = ImageFont.truetype(font_name, font_size)
            break
        except Exception:
            continue
            
    if not font:
        try:
            font = ImageFont.load_default()
        except:
            pass

    # Karakterleri çiz
    # Kapsayıcı boyutunu küçült (55x55 -> 50x50)
    char_size = (50, 50)
    
    # Karakter aralığı
    char_width = width // (len(code) + 1)
    
    for i, char in enumerate(code):
        char_img = Image.new('RGBA', char_size, (255, 255, 255, 0))
        char_draw = ImageDraw.Draw(char_img)
        
        # Harfi ortala (Ofseti azaltarak sola çek)
        char_draw.text((5, 5), char, font=font, fill=(random.randint(0, 100), random.randint(0, 100), random.randint(0, 100)))
        
        # Dönme efekti
        char_img = char_img.rotate(random.randint(-20, 20), expand=1)
        
        # Ana görsele yapıştır
        y_pos = (height - char_size[1]) // 2
        
        # Yatayda hizala (Biraz daha sağa kaydır dengeli olsun diye)
        x_pos = 10 + i * char_width
        
        image.paste(char_img, (x_pos, y_pos), char_img)

    # Filtre uygula (Hafif yumuşatma)
    image = image.filter(ImageFilter.SMOOTH)

    # Base64'e çevir
    buffered = io.BytesIO()
    image.save(buffered, format="PNG")
    img_str = base64.b64encode(buffered.getvalue()).decode()
    
    return f"data:image/png;base64,{img_str}"


def create_captcha(session_id: Optional[str] = None) -> Dict[str, str]:
    """
    CAPTCHA oluştur ve cache'e kaydet
    
    Args:
        session_id: Oturum ID'si (opsiyonel)
    
    Returns:
        {"image": "data:image...", "sessionId": "xxx"} - Görsel ve sessionId
    """
    code = generate_captcha_code()
    session_id = session_id or f"captcha_{datetime.now(timezone.utc).timestamp()}_{random.randint(1000, 9999)}"
    
    # 10 dakika geçerli
    expiry = datetime.now(timezone.utc) + timedelta(minutes=10)
    
    # Veritabanına kaydet (verify_captcha buradan okuyor)
    store_captcha(session_id, code)
    
    logger.debug(f'[CAPTCHA] Kod oluşturuldu - Session: {session_id[:20]}..., Süre: 10 dakika')
    
    # Görseli oluştur
    image_data = generate_captcha_image(code)
    
    return {
        "sessionId": session_id,
        "image": image_data,
        "expiresIn": 600  # 10 dakika (saniye)
    }

# 2FA kodu için in-memory cache (Artık veritabanı kullanılıyor)
# captcha_cache = {}  # Deprecated

def store_captcha(session_id: str, code: str) -> None:
    """CAPTCHA kodunu kaydet (10 dakika geçerli)"""
    from backend.models.user import TemporaryCode
    from backend.extensions import db
    
    # Eski varsa sil
    TemporaryCode.query.filter_by(identifier=session_id, type='captcha').delete()
    
    expiry = datetime.now(timezone.utc) + timedelta(minutes=10)
    new_code = TemporaryCode(
        identifier=session_id,
        code=code,
        type='captcha',
        expires_at=expiry
    )
    db.session.add(new_code)
    db.session.commit()
    logger.debug(f'[CAPTCHA DEBUG] DBye kaydedildi: {session_id[:15]}...')
    
    logger.info(f'[CAPTCHA] Kod oluşturuldu - Session: {session_id[:20]}..., Süre: 10 dakika')

def verify_captcha(session_id: str, user_input: str) -> bool:
    """CAPTCHA kodunu doğrula"""
    from backend.models.user import TemporaryCode
    from backend.extensions import db
    
    if not session_id or not user_input:
        logger.warning(f'[CAPTCHA] Eksik parametre - Session: {session_id}, Input: {bool(user_input)}')
        return False
    
    # Veritabanından kodu bul
    all_codes = TemporaryCode.query.filter_by(type='captcha').all()
    logger.debug(f'[CAPTCHA DEBUG] DBdeki toplam captcha sayısı: {len(all_codes)}')
    if len(all_codes) > 0:
        logger.debug(f'[CAPTCHA DEBUG] Mevcut IDler: {[c.identifier[:15] for c in all_codes[:5]]}')

    cached = TemporaryCode.query.filter_by(identifier=session_id, type='captcha').first()
    
    if not cached:
        logger.warning(f'[CAPTCHA] Kod bulunamadı - Session: {session_id[:20]}...')
        return False
    
    if cached.is_expired():
        db.session.delete(cached)
        db.session.commit()
        logger.warning(f'[CAPTCHA] Kod süresi dolmuş - Session: {session_id[:20]}...')
        return False
    
    # Case-insensitive karşılaştırma
    expected = cached.code.lower().strip()
    received = user_input.lower().strip()
    is_valid = expected == received
    
    if is_valid:
        db.session.delete(cached)
        db.session.commit()
        logger.info(f'[CAPTCHA] Kod doğrulandı - Session: {session_id[:20]}...')
    else:
        logger.warning(f'[CAPTCHA] Kod yanlış - Beklenen: "{expected}", Alınan: "{received}" - Session: {session_id[:20]}...')
    
    return is_valid


def get_captcha_info(session_id: str) -> Optional[Dict]:
    """CAPTCHA bilgilerini al (debug için)"""
    cached = captcha_cache.get(session_id)
    if not cached:
        return None
    
    if datetime.now(timezone.utc) > cached['expiry']:
        captcha_cache.pop(session_id, None)
        return None
    
    return {
        "expiresAt": cached['expiry'].isoformat(),
        "isValid": True
    }

