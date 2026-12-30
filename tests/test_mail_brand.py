# -*- coding: utf-8 -*-
"""Postanın markası isteği yapan istemciye göre seçilir."""

from unittest.mock import patch

import pytest
from flask import Flask

from backend.services import email_service as es
from backend.services import two_factor_service as tf
from backend.services.mail_brand import DOLUNAY, FIKIR, current_brand, use_brand

app = Flask(__name__)


def send(func, *args, client=None, **headers):
    """Postayı istemciden gelen bir istek içinde üretir; (gönderen, konu, html) döner."""
    if client:
        headers["X-App-Client"] = client
    sent = []

    def fake(to, subject, html, *a, **k):
        sent.append((es.get_sender_name(), subject, html))
        return True

    with app.test_request_context(headers=headers), \
            patch.object(es, "send_email_via_smtp", fake), patch.object(tf, "send_email_via_smtp", fake):
        assert func(*args)
    return sent[0]


ACCOUNT_MAILS = [
    (es.send_verification_email, ("a@example.com", "123456")),
    (es.send_verification_link_email, ("a@example.com", "t")),
    (es.send_password_reset_email, ("a@example.com", "t")),
    (es.send_password_change_verification_email, ("a@example.com", "Ayşe", "123456")),
    (tf.send_2fa_email, ("a@example.com", "Ayşe", "123456")),
]


@pytest.mark.parametrize("func,args", ACCOUNT_MAILS)
def test_portal_mail_never_says_fikir(func, args):
    sender, subject, html = send(func, *args, client="FIKIR-Quran-API")
    assert sender == "Dolunay Digital"
    assert "Dolunay Digital" in subject and "Dolunay Digital" in html
    assert "FİKİR" not in subject + html and "Fırat İlim" not in html


@pytest.mark.parametrize("client", ["FIKIR-Web-App", "FIKIR-Mobile-App"])
@pytest.mark.parametrize("func,args", ACCOUNT_MAILS)
def test_community_mail_is_fikir(func, args, client):
    sender, subject, html = send(func, *args, client=client)
    assert sender == "FİKİR Topluluğu"
    assert "FİKİR" in subject and "Fırat İlim" in html
    assert "Dolunay Digital" not in subject + html


def test_fixed_brands_ignore_the_client():
    _, subject, html = send(es.send_welcome_email, "a@example.com", "Ayşe", 1, client="FIKIR-Quran-API")
    assert "FİKİR" in subject and "Dolunay Digital" not in html
    _, subject, html = send(
        es.send_rate_limit_notification_email, "a@example.com", "ayse", 1, 60, 0, "x", client="FIKIR-Mobile-App")
    assert "Dolunay Digital" in subject and "FİKİR" not in html


def test_client_detection():
    assert current_brand() is FIKIR  # zamanlanmış işler
    for headers, brand in [
        ({}, DOLUNAY),
        ({"Origin": "https://fikirogrencitoplulugu.org.tr"}, FIKIR),
        ({"Origin": "https://api.dolunaydigital.com"}, DOLUNAY),
        ({"X-App-Client": "FIKIR-Telegram-Bot"}, DOLUNAY),
    ]:
        with app.test_request_context(headers=headers):
            assert current_brand() is brand


def test_brand_is_restored():
    with app.test_request_context(headers={"X-App-Client": "FIKIR-Quran-API"}):
        with pytest.raises(ValueError), use_brand(FIKIR):
            raise ValueError
        assert current_brand() is DOLUNAY


def test_new_device_mail_keeps_brand_in_background_thread():
    from types import SimpleNamespace as NS
    import threading
    from flask import current_app
    from backend.extensions import db
    from backend.routes import auth

    seen, done = [], threading.Event()

    def fake(**kwargs):
        seen.append(current_brand())
        done.set()
        return False

    user = NS(email="a@example.com", full_name="Ayşe", username="ayse", id=1, email_notifications_enabled=True)
    session = NS(id=1, device_name="Pixel", client_type="web")
    for client, brand in [("FIKIR-Quran-API", DOLUNAY), ("FIKIR-Web-App", FIKIR)]:
        done.clear()
        with patch.object(es, "send_new_device_login_email", fake), \
                patch.object(db, "session", NS(get=lambda *a: user)), \
                app.test_request_context(headers={"X-App-Client": client}):
            auth.trigger_new_device_login_email_async(current_app, user, session, {}, {}, True, [], "1.2.3.4")
            assert done.wait(10)
        assert seen[-1] is brand
