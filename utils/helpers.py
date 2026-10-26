import secrets
import string
import os

backend_folder = os.path.dirname(os.path.abspath(__file__))
template_folder = os.path.join(backend_folder, "..", "public_html")
template_folder = os.path.abspath(template_folder)
static_folder = os.path.join(template_folder, "static")
static_folder = os.path.abspath(static_folder)


def generate_hatim_id(length=16):
    """16 karakterlik random ID oluştur"""
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))


def is_strong_password(password: str) -> bool:
    """Şifre gücünü kontrol et - en az 8, en fazla 40 karakter, büyük/küçük harf ve rakam (özel karakter opsiyonel)"""
    if not password:
        return False
    
    # Minimum 8, maksimum 40 karakter
    if len(password) < 8:
        return False
    
    if len(password) > 40:
        return False
    
    # En az bir büyük harf
    if not any(c.isupper() for c in password):
        return False
    
    # En az bir küçük harf
    if not any(c.islower() for c in password):
        return False
    
    # En az bir rakam
    if not any(c.isdigit() for c in password):
        return False
    
    # Özel karakter artık zorunlu değil (opsiyonel)
    # Modern şifre politikalarında özel karakter zorunluluğu önerilmiyor
    
    return True


def format_turkish_date(date_obj, include_day=True):
    """Tarihi Türkçe formatta döndür"""
    turkish_months = {
        1: 'Ocak', 2: 'Şubat', 3: 'Mart', 4: 'Nisan',
        5: 'Mayıs', 6: 'Haziran', 7: 'Temmuz', 8: 'Ağustos',
        9: 'Eylül', 10: 'Ekim', 11: 'Kasım', 12: 'Aralık'
    }

    turkish_days = {
        0: 'Pazartesi', 1: 'Salı', 2: 'Çarşamba', 3: 'Perşembe',
        4: 'Cuma', 5: 'Cumartesi', 6: 'Pazar'
    }

    day = date_obj.day
    month = turkish_months[date_obj.month]
    year = date_obj.year

    if include_day:
        weekday = turkish_days[date_obj.weekday()]
        return f"{day} {month} {year}, {weekday}"
    else:
        return f"{day} {month} {year}"