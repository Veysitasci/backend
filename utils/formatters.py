# -*- coding: utf-8 -*-
"""formatters.py"""

import re
def clean_translation_response(text):
    """Çeviri response'unu temizle"""
    if not text:
        return ""

    # HTML tag'leri temizle
    text = re.sub(r"<[^>]+>", "", text)

    # Özel pattern'leri temizle
    patterns_to_remove = [
        r"^<s>\s*",
        r"^\[OUT\]\s*",
        r"^\"",
        r"\"$",
        r"^'",
        r"'$",
        r"^Turkish:\s*",
        r"^Çeviri:\s*",
        r"^Translation Result:\s*",
        r"^Here is the translated text:\s*",
        r"^The translation is as follows:\s*",
        r"[/OUT]\s*$",
        r"^Translated Text:\s*",
    ]

    for pattern in patterns_to_remove:
        text = re.sub(pattern, "", text)

    return text.strip()

def format_tr_date_month_year(date_obj):
    """Tarih objesini 'Ocak 2025' formatına çevirir"""
    if not date_obj:
        return ""
    months = [
        "",
        "Ocak",
        "Şubat",
        "Mart",
        "Nisan",
        "Mayıs",
        "Haziran",
        "Temmuz",
        "Ağustos",
        "Eylül",
        "Ekim",
        "Kasım",
        "Aralık",
    ]
    try:
        return f"{months[date_obj.month]} {date_obj.year}"
    except:
        return ""
