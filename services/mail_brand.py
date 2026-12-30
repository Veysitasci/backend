# -*- coding: utf-8 -*-
"""
E-postaların markası.

Aynı backend iki ürüne hizmet eder:
    Dolunay Digital   Kur'an API portalı (FIKIR-Quran-API) ve Telegram botu
    FİKİR             topluluk sitesi (FIKIR-Web-App) ve mobil uygulama (FIKIR-Mobile-App)

Hesap postaları (doğrulama, şifre, giriş kodu) isteği yapan istemcinin markasıyla gider.
Etkinlik, bülten gibi tek bir ürüne ait postalar @uses_brand ile sabitlenir.
"""

import os
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from functools import wraps
from typing import Optional

from flask import has_request_context, request


@dataclass(frozen=True)
class MailBrand:
    name: str      # başlık, konu ve metinlerde
    sender: str    # gelen kutusunda görünen gönderen adı
    tagline: str   # alt bilgi


DOLUNAY = MailBrand("Dolunay Digital", "Dolunay Digital", "Kur'an API")
FIKIR = MailBrand("FİKİR", "FİKİR Topluluğu", "Fırat İlim İrfan ve Kültür Topluluğu")

FIKIR_CLIENTS = {"FIKIR-Web-App", "FIKIR-Mobile-App"}

_fixed: ContextVar[Optional[MailBrand]] = ContextVar("mail_brand", default=None)


def brand_for_client(client: Optional[str]) -> MailBrand:
    return FIKIR if (client or "").strip() in FIKIR_CLIENTS else DOLUNAY


def current_brand() -> MailBrand:
    """Sabitlenmiş marka, yoksa isteği yapan istemcinin markası. Zamanlanmış işler topluluğundur."""
    fixed = _fixed.get()
    if fixed:
        return fixed
    if not has_request_context():
        return FIKIR
    client = request.headers.get("X-App-Client")
    if not client and "fikirogrencitoplulugu" in request.headers.get("Origin", ""):
        return FIKIR
    return brand_for_client(client)


@contextmanager
def use_brand(brand: MailBrand):
    token = _fixed.set(brand)
    try:
        yield brand
    finally:
        _fixed.reset(token)


def uses_brand(brand: MailBrand):
    """Fonksiyonun gönderdiği bütün postaları bu markaya sabitler."""
    def decorate(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            with use_brand(brand):
                return func(*args, **kwargs)
        return wrapper
    return decorate


def get_sender_name() -> str:
    brand = current_brand()
    if brand is DOLUNAY:
        return (os.environ.get("MAIL_SENDER_NAME") or brand.sender).strip()
    return brand.sender


def get_site_url() -> str:
    """Markanın sitesi. FİKİR sitesi yayında değilken (STUDENT_SITE_URL yok) API portalı kullanılır."""
    student = (os.environ.get("STUDENT_SITE_URL") or "").strip() if current_brand() is FIKIR else ""
    return (student or os.environ.get("PORTAL_URL") or "https://api.dolunaydigital.com").strip().rstrip("/")
