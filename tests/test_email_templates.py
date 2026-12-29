# -*- coding: utf-8 -*-
"""
Gönderilen her e-postayı gerçek gönderim kodundan geçirip yakalar ve ortak kuralları denetler.
Hiçbir e-posta gönderilmez; ağ kapalıdır ve veritabanı bellektedir.
"""
import colorsys
import inspect
import os
import re
import socket
import sys
import types
import unittest
from datetime import date, datetime, timedelta
from html.parser import HTMLParser
from types import SimpleNamespace as Obj
from unittest import mock

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)
if 'backend' not in sys.modules:
    package = types.ModuleType('backend')
    package.__path__ = [BACKEND_DIR]
    sys.modules['backend'] = package


def _no_network(*args, **kwargs):
    raise OSError('Testte ağ kapalı')


socket.create_connection = _no_network
socket.socket.connect = _no_network

from flask import Flask
from backend.extensions import db
from backend.models.event import ActivityParticipant
from backend.models.feedback import Feedback
from backend.models.user import User
from backend.routes import admin, auth, feedback, newsletter, statistics, user as user_routes
from backend.services import (
    email_service, email_templates as t, event_reminder_service, routine_reminder_service,
    scheduler_service, two_factor_service,
)

SENDERS = (email_service, admin, auth, feedback, newsletter, statistics, user_routes,
           event_reminder_service, routine_reminder_service, scheduler_service, two_factor_service)
DEAD_DOMAIN = 'fikirogrencitoplulugu.org.tr'
VOID = {'meta', 'br', 'img', 'link', 'hr', 'input'}
REPORT = """# Genel durum
Bu hafta **namaz takibiniz** güçlendi. <script>alert(1)</script>
## Öneriler
- Sabah namazı için alarm kurun
- **Günde bir sayfa** Kur'an okuyun
1. Önce niyet edin
2. Sonra başlayın
---
Devamı gelecek."""


class Balance(HTMLParser):
    """Açılıp kapanmayan etiketleri bulur; Outlook bozuk tabloyu affetmez."""
    def __init__(self):
        super().__init__()
        self.stack, self.errors = [], []

    def handle_starttag(self, tag, attrs):
        if tag not in VOID:
            self.stack.append(tag)

    def handle_startendtag(self, tag, attrs):
        pass

    def handle_endtag(self, tag):
        if not self.stack or self.stack.pop() != tag:
            self.errors.append(tag)


def make_app():
    app = Flask(__name__)
    app.config.update(SECRET_KEY='yalnizca-test-anahtari-0123456789abcdef', TESTING=True,
                      SQLALCHEMY_DATABASE_URI='sqlite:///:memory:')
    db.init_app(app)
    return app


def collect(app):
    """{ad: (konu, html)} döndürür."""
    mails, name = {}, ['']

    def capture(to_email=None, subject=None, html_content=None, *args, **kwargs):
        mails[name[0]] = (subject, html_content)
        return True

    def run(label, func, *args, **kwargs):
        name[0] = label
        result = func(*args, **kwargs)
        if label not in mails:
            raise AssertionError(f'{label} e-posta üretmedi: {result}')

    patches = [mock.patch.object(m, 'send_email_via_smtp', capture) for m in SENDERS
               if hasattr(m, 'send_email_via_smtp')]
    for p in patches:
        p.start()
    try:
        with app.app_context():
            db.create_all()
            person = User(username='ayse', email='ayse@example.test', is_active=True, is_verified=True)
            person.first_name, person.last_name = 'Ayşe', 'Yılmaz'
            person.api_key = 'deneme'
            person.set_password('Yalnizca-Test-1!')
            db.session.add(person)
            db.session.commit()
            uid, to, who = person.id, person.email, 'Ayşe Yılmaz'
            event, place = "Risale-i Nur Okuma Atölyesi", 'Fırat Üniversitesi, Konferans Salonu'
            e = email_service

            run('hosgeldin', e.send_welcome_email, to, who, uid)
            run('dogrulama-kodu', e.send_verification_email, to, '482913')
            run('dogrulama-baglantisi', e.send_verification_link_email, to, 'jeton123')
            run('sifre-sifirlama', e.send_password_reset_email, to, 'jeton123')
            run('sifre-degistirme', e.send_password_change_verification_email, to, who, '739204')
            run('iki-adimli-giris', two_factor_service.send_2fa_email, to, who, '105938')
            run('etkinlik-onay', e.send_activity_approved_email, to, who, event, '4 Ocak 2027, 18.00', place, uid)
            run('etkinlik-erteleme', e.send_activity_postponed_email, to, who, event, 'Salon tadilatta.',
                '4 Ocak 2027', '18.00', '11 Ocak 2027', '19.00', place, uid)
            run('etkinlik-iptal', e.send_activity_cancelled_email, to, who, event, '4 Ocak 2027', '18.00', place,
                'Konuşmacımız rahatsızlandı.', 'Yönetim', uid)
            run('katilim-iptal', e.send_participant_removed_email, to, who, event, 'Kontenjan aşıldı.', uid)
            device = {'device_type': 'desktop', 'browser': 'Chrome', 'browser_version': '131', 'os': 'Windows', 'os_version': '11'}
            run('yeni-cihaz', e.send_new_device_login_email, to, who, uid, 'Chrome · Windows', 'web', '88.230.14.7',
                'Elazığ, Türkiye', device, None, True, 2)
            run('ilk-giris', e.send_new_device_login_email, to, who, uid, 'Pixel 9', 'mobile', '88.230.14.7',
                'Elazığ, Türkiye', device, None, True, 0)
            run('api-kesinti', e.send_mass_incident_email, 'Kur’an API yavaş yanıt veriyor',
                'Bazı istekler 5 saniyeden uzun sürüyor. Çalışıyoruz.', 'outage')
            run('api-limit', e.send_rate_limit_notification_email, to, 'ayse', uid, 120, 3000, 'Düzenli kullanım')
            run('bulten-hosgeldin', newsletter.send_newsletter_welcome, to)

            with mock.patch.object(newsletter, 'NewsletterSubscriber') as subs:
                subs.query.filter_by.return_value.all.return_value = [Obj(email=to)]
                issue = Obj(id=7, title='Ocak bülteni', created_at=datetime(2027, 1, 2), author='Yayın ekibi',
                            category='Topluluk', content='Bu ay üç yeni atölye başlıyor. ' * 20)
                run('bulten', newsletter.notify_all_subscribers, issue)

            tomorrow = date.today() + timedelta(days=1)
            activity = Obj(id=3, title=event, event_date=tomorrow, event_time='18.00', location=place,
                           description='Birlikte okuyup konuşacağız.')
            guest = Obj(name=who, guest_name=None, email=to, user_id=uid)
            with mock.patch.object(scheduler_service, 'ActivityParticipant') as people:
                people.query.filter_by.return_value.all.return_value = [guest]
                run('etkinlik-hatirlatma', scheduler_service.send_activity_reminder, activity)
            with mock.patch('backend.models.event.ActivityParticipant') as people:
                people.query.filter_by.return_value.all.return_value = [guest]
                run('etkinlik-24-saat', event_reminder_service.send_event_reminder_emails, activity, 24)
            with mock.patch.object(routine_reminder_service, 'Routine') as routines, \
                    mock.patch.object(routine_reminder_service, 'RoutineParticipant') as people:
                routines.query.filter_by.return_value.all.return_value = [Obj(
                    id=1, title='Sabah namazı buluşması', start_time='06.30', end_time='07.15',
                    location=None, is_online=False)]
                people.query.filter_by.return_value.all.return_value = [Obj(
                    is_guest=True, guest_email=to, guest_name='Ayşe', guest_surname='Yılmaz', user_id=None)]
                run('rutin-hatirlatma', routine_reminder_service.send_routine_reminder_emails, app)

            with app.test_request_context(json={'email': to}):
                run('yonetici-testi', inspect.unwrap(admin.test_email), person)
            with app.test_request_context(json={}):
                run('veri-raporu', inspect.unwrap(user_routes.email_export_user_data), person)
            with app.test_request_context(json={}), mock.patch.object(
                    statistics, 'ensure_user_stats', return_value=Obj(last_ai_analysis_text=REPORT)):
                run('manevi-rapor', inspect.unwrap(statistics.email_spiritual_report_route), person)
            note = Feedback(name=who, email=to, subject='Öneri', message='Koyu tema olsa', user_id=None)
            db.session.add(note)
            db.session.commit()
            with app.test_request_context(json={'response': 'Teşekkürler, sıradaki sürümde ekliyoruz.', 'message_type': 'feedback'}):
                run('geri-bildirim', inspect.unwrap(feedback.respond_to_message), person, note.id)
            person.telegram_otp, person.telegram_otp_expires_at = 'jeton', datetime.utcnow() + timedelta(minutes=5)
            person.api_permissions = {'telegram_link_draft': {'ip': '88.230.14.7', 'ua': 'Windows NT 10.0'}}
            db.session.commit()
            with app.test_request_context(json={'token': 'jeton', 'tg_id': '1'}, headers={
                    'User-Agent': 'iPhone', 'X-Forwarded-For': '5.44.80.12'}), \
                    mock.patch('backend.services.geolocation_service.GeolocationService.get_location_from_ip', return_value={}), \
                    mock.patch.object(user_routes, 'send_telegram_message', create=True), \
                    mock.patch.object(email_service, 'send_email_via_smtp', capture):
                run('telegram-engellendi', user_routes.verify_telegram_device)
            db.session.remove()
            db.drop_all()
    finally:
        for p in patches:
            p.stop()
    return mails


def visible(html):
    """Koyu tema kuralları dışında, e-postada görünen satır içi stiller."""
    return html[html.index('<body'):]


def hues(html):
    found = set()
    for value in re.findall(r'#([0-9A-Fa-f]{6})\b', visible(html)):
        r, g, b = (int(value[i:i + 2], 16) / 255 for i in (0, 2, 4))
        if colorsys.rgb_to_hsv(r, g, b)[1] > 0.15:
            found.add('#' + value.upper())
    return found


class EmailTemplateTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        env = {k: v for k, v in os.environ.items()
               if k not in ('STUDENT_SITE_URL', 'MAIL_SUPPORT_ADDRESS', 'RENDER_EXTERNAL_URL', 'FRONTEND_URL')}
        with mock.patch.dict(os.environ, env, clear=True):
            cls.mails = collect(make_app())

    def each(self):
        for name, (subject, html) in self.mails.items():
            with self.subTest(name):
                yield name, subject, html

    def test_every_sender_is_covered(self):
        self.assertEqual(len(self.mails), 24)

    def test_one_accent_color_per_email(self):
        for _, _, html in self.each():
            self.assertEqual(len(hues(html)), 1, hues(html))
            self.assertLessEqual(hues(html), {t.COLOR_BLUE, t.COLOR_YELLOW, t.COLOR_RED})

    def test_no_link_to_closed_domain(self):
        for _, _, html in self.each():
            self.assertNotIn(DEAD_DOMAIN, html)

    def test_markup_is_balanced_and_small(self):
        for _, _, html in self.each():
            parser = Balance()
            parser.feed(html)
            self.assertEqual((parser.errors, parser.stack), ([], []))
            self.assertLess(len(html.encode('utf-8')), 60_000)     # Gmail 102 KB üstünü keser

    def test_only_widely_supported_markup(self):
        for _, _, html in self.each():
            for banned in ('display:flex', 'display:grid', 'position:', '<svg', 'url(http', '<script', 'box-shadow', 'var(--'):
                self.assertNotIn(banned, visible(html))

    def test_plain_text_part(self):
        for name, _, html in self.each():
            text = email_service._html_to_plain_text(html)
            self.assertGreater(len(text), 80)
            self.assertNotRegex(text, r'</?(td|tr|table|div|p|span|h1)\b|mso|v:oval|&nbsp;')
        self.assertIn('482913', email_service._html_to_plain_text(self.mails['dogrulama-kodu'][1]))

    def test_text_contrast(self):
        def lum(c):
            v = [int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)]
            v = [x / 12.92 if x <= .03928 else ((x + .055) / 1.055) ** 2.4 for x in v]
            return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]
        for fg, bg in ((t.COLOR_TEXT, t.COLOR_PAPER), (t.COLOR_MUTED, t.COLOR_CANVAS), (t.COLOR_MUTED, t.COLOR_PAPER),
                       (t.COLOR_TEXT, t.COLOR_PANEL), (t.COLOR_PAPER, t.COLOR_INK)):
            a, b = sorted((lum(fg), lum(bg)), reverse=True)
            self.assertGreaterEqual((a + .05) / (b + .05), 4.5, (fg, bg))

    def test_user_text_is_escaped(self):
        html = t.render_email_layout(
            title='<img src=x>', subtitle='<b>', badge='<i>', preheader='<u>', primary_action=('<a>', 'https://x.test/?a=1&b="'),
            body_blocks=[t.email_paragraph('<script>'), t.email_quote_box('<script>', label='<script>'),
                         t.email_key_value_table([('<script>', '<script>')]), t.email_markdown('**<script>**\n# <script>')])
        for raw in ('<script>', '<img', '<u>', 'b=""'):
            self.assertNotIn(raw, html)

    def test_markdown_report(self):
        html = self.mails['manevi-rapor'][1]
        self.assertIn('>Günde bir sayfa</strong>', html)
        self.assertEqual((html.count('<ul'), html.count('<ol')), (1, 1))
        self.assertNotIn('**', html)

    def test_student_site_and_support_come_from_settings(self):
        self.assertNotIn('Etkinliklerimi görüntüle', self.mails['etkinlik-onay'][1])
        with mock.patch.dict(os.environ, {'STUDENT_SITE_URL': 'https://site.test/', 'MAIL_SUPPORT_ADDRESS': 'yardim@site.test'}):
            self.assertEqual(email_service.student_site_action('Aç', '/a'), ('Aç', 'https://site.test/a'))
            self.assertIn('mailto:yardim@site.test', t.render_email_layout(title='x', body_blocks=[], support_email='eski@x.test'))

    def test_newsletter_is_not_cut_without_a_page_to_open(self):
        body = self.mails['bulten'][1].split('<h1', 1)[1]
        self.assertEqual(body.count('yeni atölye başlıyor'), 20)

    def test_reset_link_cannot_be_redirected(self):
        self.assertTrue(auth._is_local_origin('http://localhost:3000'))
        for origin in ('https://localhost.kotu.test', 'https://kotu.test/?localhost', '', 'https://127.0.0.1.kotu.test'):
            self.assertFalse(auth._is_local_origin(origin), origin)
        self.assertIn('https://backend-ayqe.onrender.com/reset-password?token=', self.mails['sifre-sifirlama'][1])


if __name__ == '__main__':
    unittest.main()
